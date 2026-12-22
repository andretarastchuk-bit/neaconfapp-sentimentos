"""
O banco vem antes do modelo.

Lição do Pulso: a segunda consulta de Cálice não podia pagar de novo. Aqui é
igual. Cada documento entra uma vez, com uma chave estável, e só vai para o
modelo se ainda não tiver análise daquele leitor. Rodar a análise duas vezes
não gasta nada na segunda.

A tabela de sentimentos grava a família ao lado do termo, de propósito: é o
que permite perguntar "quanto medo a Vale transmitiu no 2º trimestre" sem o
banco conhecer Plutchik.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS documentos (
    id          TEXT PRIMARY KEY,
    ticker      TEXT NOT NULL,
    fonte       TEXT NOT NULL,          -- 'cvm' ou 'noticia'
    categoria   TEXT,                   -- Fato Relevante, Comunicado ao Mercado, Press-release, Notícia
    tipo        TEXT,
    titulo      TEXT,
    data        TEXT NOT NULL,          -- AAAA-MM-DD
    publicado_em TEXT,                  -- instante em UTC, quando a fonte informa (manchetes)
    url         TEXT,
    veiculo     TEXT,
    texto       TEXT,
    truncado    INTEGER DEFAULT 0,      -- 1 se só parte do PDF foi lida
    erro        TEXT,                   -- falha de download ou extração
    coletado_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_doc_ticker ON documentos(ticker, data);

CREATE TABLE IF NOT EXISTS analises (
    doc_id       TEXT NOT NULL REFERENCES documentos(id),
    leitor       TEXT NOT NULL,         -- provedor:modelo, p.ex. claude:claude-opus-5-5
    protocolar   INTEGER NOT NULL,      -- 1 = documento burocrático, sem carga emocional
    resumo       TEXT,
    descartados  TEXT,                  -- termos fora do vocabulário, em JSON
    bruto        TEXT,                  -- resposta original, para auditoria
    analisado_em TEXT NOT NULL,
    PRIMARY KEY (doc_id, leitor)
);

CREATE TABLE IF NOT EXISTS sentimentos (
    doc_id      TEXT NOT NULL,
    leitor      TEXT NOT NULL,
    termo       TEXT NOT NULL,
    familia     TEXT NOT NULL,
    grau        INTEGER NOT NULL,
    intensidade REAL NOT NULL,
    porque      TEXT,
    FOREIGN KEY (doc_id, leitor) REFERENCES analises(doc_id, leitor)
);
CREATE INDEX IF NOT EXISTS ix_sent ON sentimentos(doc_id, leitor);
"""


ESQUEMA_PRECOS = """
CREATE TABLE IF NOT EXISTS precos (
    ticker     TEXT NOT NULL,          -- PETR4, ..., e IBOV para o índice
    data       TEXT NOT NULL,
    fechamento REAL NOT NULL,          -- fechamento bruto
    ajustado   REAL NOT NULL,          -- ajustado por proventos e desdobramentos
    PRIMARY KEY (ticker, data)
);
"""


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def chave(*partes: str) -> str:
    return hashlib.sha1("|".join(partes).encode("utf-8")).hexdigest()[:20]


def abre(caminho: str | Path) -> sqlite3.Connection:
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(caminho))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(ESQUEMA)
    colunas = {r["name"] for r in con.execute("PRAGMA table_info(documentos)")}
    if "publicado_em" not in colunas:  # bancos criados antes do estudo de evento
        con.execute("ALTER TABLE documentos ADD COLUMN publicado_em TEXT")
    con.executescript(ESQUEMA_PRECOS)
    return con


@contextmanager
def lote(con: sqlite3.Connection):
    """
    Uma transação só, mesmo quando um lote chama funções que abrem o seu:
    quem está por fora é que grava. Milhares de leituras saem em segundos.
    """
    if con.in_transaction:
        yield con
        return
    con.execute("BEGIN")
    with con:
        yield con


def guarda_documento(con: sqlite3.Connection, doc: dict) -> bool:
    """Insere se for novo. Devolve True quando inseriu."""
    cur = con.execute(
        """INSERT OR IGNORE INTO documentos
           (id, ticker, fonte, categoria, tipo, titulo, data, publicado_em, url, veiculo, texto, truncado, erro, coletado_em)
           VALUES (:id, :ticker, :fonte, :categoria, :tipo, :titulo, :data, :publicado_em, :url, :veiculo, :texto, :truncado, :erro, :coletado_em)""",
        {"categoria": None, "tipo": None, "titulo": None, "url": None, "veiculo": None, "publicado_em": None,
         "texto": None, "truncado": 0, "erro": None, "coletado_em": agora(), **doc},
    )
    return cur.rowcount > 0


def ja_tem(con: sqlite3.Connection, doc_id: str) -> bool:
    return con.execute("SELECT 1 FROM documentos WHERE id = ?", (doc_id,)).fetchone() is not None


def pendentes(con: sqlite3.Connection, leitor: str, tickers=None, limite=None):
    """Documentos com texto e sem análise deste leitor. É aqui que o dinheiro é poupado."""
    sql = """SELECT d.* FROM documentos d
             LEFT JOIN analises a ON a.doc_id = d.id AND a.leitor = ?
             WHERE a.doc_id IS NULL AND d.texto IS NOT NULL AND d.texto != ''"""
    args: list = [leitor]
    if tickers:
        sql += f" AND d.ticker IN ({','.join('?' * len(tickers))})"
        args += list(tickers)
    sql += " ORDER BY d.data"
    if limite:
        sql += " LIMIT ?"
        args.append(int(limite))
    return con.execute(sql, args).fetchall()


def guarda_analise(con: sqlite3.Connection, doc_id: str, leitor: str, leitura: dict, bruto) -> None:
    from .plutchik import localiza

    with lote(con):
        con.execute(
            "INSERT OR REPLACE INTO analises VALUES (?, ?, ?, ?, ?, ?, ?)",
            (doc_id, leitor, int(leitura["protocolar"]), leitura.get("resumo", ""),
             json.dumps(leitura.get("descartados", []), ensure_ascii=False),
             json.dumps(bruto, ensure_ascii=False) if not isinstance(bruto, str) else bruto,
             agora()),
        )
        con.execute("DELETE FROM sentimentos WHERE doc_id = ? AND leitor = ?", (doc_id, leitor))
        for s in leitura["sentimentos"]:
            familia, grau = localiza(s["termo"])
            con.execute(
                "INSERT INTO sentimentos VALUES (?, ?, ?, ?, ?, ?, ?)",
                (doc_id, leitor, s["termo"], familia["id"], grau, s["intensidade"], s.get("porque", "")),
            )
