"""
Leitura feita fora da API: por uma pessoa ou pelo Claude numa conversa.

`exportar` separa o próximo lote do que falta ler e mostra os textos numerados.
`importar` recebe uma linha por item e grava a leitura pela mesma validação
usada para as respostas da API (vocabulário fechado, 0 a 1, um termo por família).

Formato da resposta, uma linha por item:

    12 P                                   protocolar, sem emoção
    13 confianca=.55 alegria=.40           termos e intensidades
    14 apreensao=.35 | resumo opcional     texto depois da barra vira o resumo

Item sem linha, ou com uma linha sem nenhum termo válido, fica pendente e volta
no próximo lote.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import banco
from .leitor import valida

TRECHO_CVM = 1200


def _texto(doc) -> str:
    t = re.sub(r"\s+", " ", doc["texto"] or "").strip()
    if doc["fonte"] == "cvm":
        return t[:TRECHO_CVM] + (" […]" if len(t) > TRECHO_CVM else "")
    return t


def exporta(con, leitor: str, destino: Path, fonte: str, tamanho: int, tickers=None) -> str:
    docs = [d for d in banco.pendentes(con, leitor, tickers) if d["fonte"] == fonte]
    docs.sort(key=lambda d: (d["ticker"], d["data"] or ""))
    lote = docs[:tamanho]
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps({"leitor": leitor, "ids": [d["id"] for d in lote]}), encoding="utf-8")
    linhas = [f"# {len(lote)} de {len(docs)} pendentes ({fonte})"]
    atual = None
    for n, d in enumerate(lote, 1):
        if d["ticker"] != atual:
            atual = d["ticker"]
            linhas.append(f"## {atual}")
        if fonte == "cvm":
            linhas.append(f"{n} [{d['data']}] {d['categoria']} · {d['tipo'] or ''} · {d['titulo']}\n   {_texto(d)}")
        else:
            linhas.append(f"{n} {d['data']} {_texto(d)}")
    return "\n".join(linhas)


LINHA = re.compile(r"^\s*(\d+)\s+(.*)$")


def importa(con, mapa: Path, respostas: str) -> dict:
    cfg = json.loads(mapa.read_text(encoding="utf-8"))
    ids, leitor = cfg["ids"], cfg["leitor"]
    feitos, ruins, descartados = 0, [], 0
    for bruta in respostas.splitlines():
        m = LINHA.match(bruta)
        if not m:
            continue
        n, resto = int(m.group(1)), m.group(2)
        if not 1 <= n <= len(ids):
            ruins.append(bruta)
            continue
        corpo, _, resumo = resto.partition("|")
        corpo = corpo.strip()
        if corpo.upper() == "P":
            dados = {"protocolar": True, "resumo": resumo.strip(), "sentimentos": []}
        else:
            sents = []
            for par in corpo.split():
                termo, _, v = par.partition("=")
                sents.append({"termo": termo, "intensidade": v, "porque": ""})
            dados = {"protocolar": False, "resumo": resumo.strip(), "sentimentos": sents}
        leitura = valida(dados)
        descartados += len(leitura["descartados"])
        if not leitura["protocolar"] and not leitura["sentimentos"]:
            # Só erro de digitação chega aqui (rotina se marca com P). Gravar daria
            # humor zero a um documento que ninguém leu: melhor voltar no próximo lote.
            ruins.append(bruta)
            continue
        banco.guarda_analise(con, ids[n - 1], leitor, leitura, bruta.strip())
        feitos += 1
    return {"gravados": feitos, "linhas_invalidas": ruins, "termos_descartados": descartados,
            "pendentes_do_lote": len(ids) - feitos}
