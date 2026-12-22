"""
De leituras soltas a um retrato por empresa. Nada aqui chama modelo.

Regras, todas fixas:
- Cada documento vira um vetor de oito famílias (o termo mais forte de cada).
- Documento protocolar conta na cobertura, mas fica fora das médias: senão
  cem convocações de assembleia diluem um fato relevante sobre um desastre.
- A roda de uma empresa é a média dos vetores. Família ausente num documento
  vale zero nele, então a roda mede ao mesmo tempo frequência e força.
- A díade de uma empresa é a que mais disparou documento a documento, não a
  díade da média (médias raramente passam de 0,5 e a díade nunca apareceria).
- O humor é o saldo de Plutchik.humor, médio por mês e por fonte.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict

from .plutchik import DIADES, FAMILIAS, IDS, diade, humor

FONTES = ("todas", "cvm", "noticia")
LIMIAR_ENCHIMENTO = 0.6  # família presente em mais de 60% dos documentos merece suspeita


def carrega(con, leitor: str, periodo: str):
    """Os documentos do ano que este leitor leu. O banco guarda outros anos, para o logit."""
    docs = {r["id"]: dict(r) for r in con.execute(
        """SELECT d.id, d.ticker, d.fonte, d.categoria, d.titulo, d.data, d.url, d.veiculo, d.truncado,
                  a.protocolar, a.resumo, a.descartados
           FROM documentos d JOIN analises a ON a.doc_id = d.id AND a.leitor = ?
           WHERE substr(d.data, 1, 4) = ?""", (leitor, periodo))}
    for d in docs.values():
        d["vetor"] = {f: 0.0 for f in IDS}
        d["sent"] = []
    for s in con.execute("SELECT * FROM sentimentos WHERE leitor = ? ORDER BY intensidade DESC", (leitor,)):
        d = docs.get(s["doc_id"])
        if d is None:
            continue
        if s["intensidade"] > d["vetor"][s["familia"]]:
            d["vetor"][s["familia"]] = s["intensidade"]
        d["sent"].append([s["termo"], s["familia"], round(s["intensidade"], 2), s["porque"] or ""])
    for d in docs.values():
        d["humor"] = round(humor(d["vetor"]), 3)
        dd = diade(d["vetor"])
        d["diade"] = dd["nome"] if dd else None
    return list(docs.values())


def resume(docs) -> dict:
    ativos = [d for d in docs if not d["protocolar"]]
    n = len(ativos)
    if not n:
        return {"n": 0, "n_prot": len(docs), "vetor": {f: 0 for f in IDS}, "presenca": {f: 0 for f in IDS},
                "humor": None, "dominante": None, "diade": None}
    vetor = {f: round(sum(d["vetor"][f] for d in ativos) / n, 3) for f in IDS}
    presenca = {f: round(sum(1 for d in ativos if d["vetor"][f] > 0) / n, 3) for f in IDS}
    contagem = Counter(d["diade"] for d in ativos if d["diade"])
    dd = None
    if contagem:
        nome, vezes = contagem.most_common(1)[0]
        dd = {**next(x for x in DIADES if x["nome"] == nome), "n": vezes}
        dd["par"] = list(dd["par"])
    dominante = max(IDS, key=lambda f: vetor[f]) if any(vetor.values()) else None
    return {"n": n, "n_prot": len(docs) - n, "vetor": vetor, "presenca": presenca,
            "humor": round(sum(d["humor"] for d in ativos) / n, 3), "dominante": dominante, "diade": dd}


def mensal(docs) -> list:
    grupos = defaultdict(list)
    for d in docs:
        if not d["protocolar"]:
            grupos[d["data"][:7]].append(d["humor"])
    return [{"mes": m, "humor": round(sum(v) / len(v), 3), "n": len(v)} for m, v in sorted(grupos.items())]


def destaques(docs, limite_noticias: int = 40) -> list:
    """Toda a CVM não protocolar, e as manchetes de leitura mais forte."""
    def forca(d):
        return max(d["vetor"].values())

    cvm = [d for d in docs if d["fonte"] == "cvm" and not d["protocolar"]]
    noticias = sorted((d for d in docs if d["fonte"] == "noticia" and not d["protocolar"]), key=forca, reverse=True)
    escolhidos = sorted(cvm + noticias[:limite_noticias], key=lambda d: d["data"], reverse=True)
    return [{"data": d["data"], "fonte": d["fonte"], "categoria": d["categoria"], "titulo": d["titulo"],
             "url": d["url"], "veiculo": d["veiculo"], "resumo": d["resumo"], "humor": d["humor"],
             "diade": d["diade"], "truncado": bool(d["truncado"]), "sent": d["sent"]} for d in escolhidos]


def cobertura(con, leitor: str, periodo: str) -> dict:
    saida = {}
    for fonte in ("cvm", "noticia"):
        r = con.execute(
            """SELECT COUNT(*) total,
                      SUM(CASE WHEN erro IS NOT NULL THEN 1 ELSE 0 END) falhas,
                      SUM(CASE WHEN EXISTS (SELECT 1 FROM analises a WHERE a.doc_id = d.id AND a.leitor = ?)
                               THEN 1 ELSE 0 END) lidos
               FROM documentos d WHERE fonte = ? AND substr(d.data, 1, 4) = ?""", (leitor, fonte, periodo)).fetchone()
        saida[fonte] = {k: r[k] or 0 for k in ("total", "falhas", "lidos")}
    return saida


def vieses(docs) -> dict:
    """O painel do que ficou aberto: famílias que aparecem demais e termos jogados fora."""
    saida = {}
    for fonte in FONTES:
        ds = [d for d in docs if fonte == "todas" or d["fonte"] == fonte]
        ativos = [d for d in ds if not d["protocolar"]]
        n = len(ativos)
        presenca = {f: round(sum(1 for d in ativos if d["vetor"][f] > 0) / n, 3) if n else 0 for f in IDS}
        saida[fonte] = {
            "n": len(ds), "n_ativos": n,
            "protocolar": round(1 - n / len(ds), 3) if ds else 0,
            "presenca": presenca,
            "suspeitas": [f for f in IDS if presenca[f] > LIMIAR_ENCHIMENTO],
            "descartados": sum(len(json.loads(d["descartados"] or "[]")) for d in ds),
        }
    return saida


def monta(con, leitor: str, empresas: list[dict], periodo: str) -> dict:
    docs = carrega(con, leitor, periodo)
    por_ticker = defaultdict(list)
    for d in docs:
        por_ticker[d["ticker"]].append(d)

    saida_empresas = []
    for e in empresas:
        ds = por_ticker.get(e["ticker"], [])
        saida_empresas.append({
            "ticker": e["ticker"], "nome": e["nome"],
            "fontes": {f: resume([d for d in ds if f == "todas" or d["fonte"] == f]) for f in FONTES},
            "mensal": {f: mensal([d for d in ds if d["fonte"] == f]) for f in ("cvm", "noticia")},
            "docs": destaques(ds),
        })

    # Uma régua por filtro de fonte, a mesma para as dez empresas: comparar formas
    # exige a mesma escala, mas a régua das manchetes não pode encolher a da CVM.
    def regua(fontes):
        maior = max((v for e in saida_empresas for f in fontes for v in e["fontes"][f]["vetor"].values()), default=0)
        return max(0.2, round((int(maior * 20) + 1) / 20, 2))

    escala = {f: regua([f]) for f in FONTES}
    escala["comparacao"] = regua(["cvm", "noticia"])  # as duas rodas lado a lado

    return {
        "leitor": leitor, "periodo": periodo, "escala": escala,
        "familias": [{k: f[k] for k in ("id", "nome", "angulo", "clara", "escura", "graus")} for f in FAMILIAS],
        "empresas": saida_empresas,
        "vieses": vieses(docs),
        "cobertura": cobertura(con, leitor, periodo),
        "limiar_enchimento": LIMIAR_ENCHIMENTO,
    }
