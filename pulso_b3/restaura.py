"""
Refazer o banco a partir do que está em resultados/, sem coletar nem pagar de novo.

O banco (dados/) não vai para o repositório, mas a leitura do Claude só existe
nele e em resultados/leitura-claude-sessao.csv. `guarda` grava esse CSV e
`restaura` faz o caminho de volta: com ele e com `precos`, qualquer pessoa
refaz o estudo de evento, os logits e o site a partir de um clone.

O texto dos PDFs da CVM não vai para o CSV e por isso não volta: o léxico não
lê a CVM num banco restaurado. Manchete sem hora conta para o pregão da
própria data.
"""

from __future__ import annotations

import csv
from pathlib import Path

from . import banco
from .leitor import LeitorLexico, valida

LEITOR_SESSAO = "claude:sessao"
COLUNAS = ("doc_id", "ticker", "fonte", "data", "publicado_em", "veiculo", "categoria", "titulo", "url",
           "truncado", "protocolar", "termos", "resumo", "erro")


def _le(caminho: Path):
    with open(caminho, encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def _termos(texto: str) -> list[dict]:
    """'medo=0.50 tristeza=0.40' vira a lista que a validação espera."""
    pares = (p.partition("=") for p in (texto or "").split())
    return [{"termo": t, "intensidade": v, "porque": ""} for t, _, v in pares]


def guarda(con, pasta: Path, leitor: str = LEITOR_SESSAO) -> int:
    """
    A leitura inteira de um leitor, uma linha por documento, na forma que
    `restaura` lê. O que não pôde ser baixado vai junto, com o erro: o painel
    conta essas falhas.
    """
    termos: dict = {}
    for s in con.execute("SELECT doc_id, termo, intensidade FROM sentimentos WHERE leitor = ? "
                         "ORDER BY doc_id, intensidade DESC, termo", (leitor,)):
        termos.setdefault(s["doc_id"], []).append(f"{s['termo']}={s['intensidade']:.2f}")
    docs = con.execute(
        """SELECT d.*, d.id doc_id, a.protocolar, a.resumo FROM documentos d
           LEFT JOIN analises a ON a.doc_id = d.id AND a.leitor = ?
           WHERE a.doc_id IS NOT NULL OR d.erro IS NOT NULL
           ORDER BY d.ticker, d.fonte DESC, d.data, d.id""", (leitor,)).fetchall()
    pasta.mkdir(parents=True, exist_ok=True)
    with open(pasta / f"leitura-{leitor.replace(':', '-')}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLUNAS)
        for d in docs:
            w.writerow([" ".join(termos.get(d["doc_id"], [])) if c == "termos" else d[c] for c in COLUNAS])
    return sum(d["protocolar"] is not None for d in docs)


def restaura(con, pasta: Path, avisa=print) -> dict:
    if con.execute("SELECT 1 FROM documentos LIMIT 1").fetchone():
        raise SystemExit("o banco já tem documentos: restaurar só funciona num banco vazio (use --banco outro.db)")
    contagem = {"leituras": 0, "manchetes_sem_leitura": 0, "lexico": 0}

    ja_vieram = set()
    with banco.lote(con):
        for r in _le(pasta / "leitura-claude-sessao.csv"):
            noticia = r["fonte"] == "noticia"
            banco.guarda_documento(con, {
                "id": r["doc_id"], "ticker": r["ticker"], "fonte": r["fonte"], "categoria": r["categoria"],
                "titulo": r["titulo"], "data": r["data"], "url": r["url"],
                "veiculo": r.get("veiculo") or (None if noticia else "CVM/RAD"),
                "publicado_em": r.get("publicado_em") or None, "truncado": int(r.get("truncado") or 0),
                "texto": r["titulo"] if noticia else None, "erro": r.get("erro") or None})
            if r.get("erro"):
                continue
            leitura = valida({"protocolar": r["protocolar"] == "1", "resumo": r["resumo"],
                              "sentimentos": _termos(r["termos"])})
            banco.guarda_analise(con, r["doc_id"], LEITOR_SESSAO, leitura, r["termos"] or "P")
            contagem["leituras"] += 1
            if noticia:
                ja_vieram.add((r["ticker"], r["data"], r["titulo"]))
        # O que o Claude leu já veio acima, com a chave original.
        for r in _le(pasta / "manchetes.csv"):
            if (r["ticker"], r["data"], r["titulo"]) in ja_vieram:
                continue
            contagem["manchetes_sem_leitura"] += banco.guarda_documento(con, {
                "id": banco.chave("restaurada", r["ticker"], r["data"], r["titulo"]), "ticker": r["ticker"],
                "fonte": "noticia", "categoria": "Notícia", "titulo": r["titulo"], "data": r["data"],
                "texto": r["titulo"]})
    avisa(f"  {contagem['leituras']} leituras do Claude e {contagem['manchetes_sem_leitura']} manchetes que ele não leu")

    # O léxico é de graça e é a régua do logit pequeno: relê tudo na versão atual.
    lx = LeitorLexico()
    with banco.lote(con):
        for doc_id, (leitura, bruto) in lx.le(banco.pendentes(con, lx.id), {}).items():
            banco.guarda_analise(con, doc_id, lx.id, leitura, bruto)
            contagem["lexico"] += 1
    avisa(f"  {contagem['lexico']} manchetes lidas pelo léxico ({lx.id})")
    return contagem
