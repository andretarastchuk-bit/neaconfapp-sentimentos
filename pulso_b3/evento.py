"""
Notícia boa vira alta? Um estudo de evento, do jeito clássico.

1. Retorno anormal. Para cada ação, um modelo de mercado estimado em 2024,
   antes do período estudado: r_acao = alfa + beta * r_Ibovespa. O retorno
   anormal de um dia é o que sobra depois de descontar o que o Ibovespa
   explicaria. Se o mercado inteiro subiu 2%, a Vale subir 2% não é notícia.

2. Dia do evento. Manchete publicada depois das 17h de Brasília, ou em dia
   sem pregão, conta para o pregão seguinte. Documento da CVM só tem data, e
   fato relevante costuma sair depois do fechamento: por isso a janela
   [0, +1] é a principal para a CVM.

3. Sinal do dia. Para cada empresa e pregão, a média do saldo de humor dos
   documentos com emoção (protocolares ficam de fora). Dia bom: média >= +limiar.
   Dia ruim: média <= -limiar. O resto é neutro.

4. Janela de -5 a +20 pregões. Os cinco pregões ANTES do evento são o teste
   de honestidade: se o preço já tinha subido antes da notícia boa, a notícia
   está descrevendo o movimento, não causando.

5. Erro padrão agrupado por data: dez empresas no mesmo dia ruim do mercado não
   são dez observações independentes. Janelas longas da mesma empresa se
   sobrepõem (Petrobras tem manchete quase todo dia), então os intervalos de
   uma semana e de um mês são indicativos, não prova.

Nada aqui chama modelo. Dado o mesmo banco, o resultado é sempre o mesmo.
"""

from __future__ import annotations

import bisect
import math
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from .plutchik import IDS, humor, normaliza

JANELA = (-5, 20)
JANELAS_RESUMO = [
    ("antes", "5 pregões antes", -5, -1),
    ("dia", "no dia", 0, 0),
    ("d1", "dia e seguinte", 0, 1),
    ("semana", "uma semana", 0, 5),
    ("mes", "um mês", 0, 20),
]
GRUPOS = ("bom", "neutro", "ruim")

# Manchete que narra o próprio preço: o sentimento dela é efeito do retorno,
# não causa. Lista conservadora: na dúvida, sai.
NARRA_PRECO = re.compile(
    r"\b(sobe|sobem|subiu|subiram|cai|caem|caiu|cairam|dispara|disparam|disparou|despenca|despencam|despencou|"
    r"recua|recuam|recuou|avanca|avancam|avancou|salta|saltam|saltou|derrete|derretem|desaba|desabam|tomba|tombam|"
    r"valoriza|valorizam|desvaloriza|maxima|minima|ibovespa|bolsa|pregao|em alta|em queda|lidera|lideram|"
    r"cotacao|cotacoes|preco-alvo|preco alvo)\b|%"
)

VARIANTES = {
    "noticia": "todas as manchetes",
    "noticia_limpa": "manchetes que não narram o preço",
    "cvm": "documentos da CVM",
}


# --------------------------------------------------------------------------
# preços e retornos anormais
# --------------------------------------------------------------------------

def series(con) -> dict:
    s = defaultdict(dict)
    for r in con.execute("SELECT ticker, data, ajustado FROM precos ORDER BY data"):
        s[r["ticker"]][r["data"]] = r["ajustado"]
    return s


def retornos(precos: dict, calendario: list[str]) -> dict:
    """Retorno simples de um pregão do calendário para o anterior; falta vira None."""
    out = {}
    for a, b in zip(calendario, calendario[1:]):
        p0, p1 = precos.get(a), precos.get(b)
        out[b] = (p1 / p0 - 1) if p0 and p1 else None
    return out


def modelo_mercado(r_acao: dict, r_ibov: dict, inicio: str, fim: str):
    pares = [(r_ibov[d], r_acao[d]) for d in r_acao
             if inicio <= d <= fim and r_acao[d] is not None and r_ibov.get(d) is not None]
    if len(pares) < 120:
        return None
    mx = sum(x for x, _ in pares) / len(pares)
    my = sum(y for _, y in pares) / len(pares)
    vx = sum((x - mx) ** 2 for x, _ in pares)
    beta = sum((x - mx) * (y - my) for x, y in pares) / vx
    return {"alfa": my - beta * mx, "beta": beta, "n": len(pares)}


# --------------------------------------------------------------------------
# eventos
# --------------------------------------------------------------------------

def dia_do_evento(doc, calendario: list[str], corte_hora: int) -> str | None:
    """Primeiro pregão em que o mercado pôde reagir ao documento."""
    data = doc["data"]
    if doc["publicado_em"]:
        local = datetime.fromisoformat(doc["publicado_em"]).astimezone(timezone.utc) - timedelta(hours=3)
        data = local.date().isoformat()
        if local.hour >= corte_hora:
            data = (local.date() + timedelta(days=1)).isoformat()
    i = bisect.bisect_left(calendario, data)
    return calendario[i] if i < len(calendario) else None


def sinais(con, leitor: str, calendario: list[str], corte_hora: int, periodo: tuple[str, str]) -> tuple[dict, int]:
    """{variante: {(ticker, dia): [humores]}} dos eventos do período, e quantas manchetes narram o preço."""
    vetores = defaultdict(lambda: {f: 0.0 for f in IDS})
    for s in con.execute("SELECT doc_id, familia, intensidade FROM sentimentos WHERE leitor = ?", (leitor,)):
        v = vetores[s["doc_id"]]
        v[s["familia"]] = max(v[s["familia"]], s["intensidade"])

    saida = {k: defaultdict(list) for k in VARIANTES}
    excluidas = 0
    for d in con.execute(
            """SELECT d.id, d.ticker, d.fonte, d.data, d.publicado_em, d.titulo FROM documentos d
               JOIN analises a ON a.doc_id = d.id AND a.leitor = ? WHERE a.protocolar = 0""", (leitor,)):
        dia = dia_do_evento(d, calendario, corte_hora)
        if dia is None or not periodo[0] <= dia <= periodo[1]:
            continue
        h = humor(vetores[d["id"]])
        if d["fonte"] == "cvm":
            saida["cvm"][(d["ticker"], dia)].append(h)
            continue
        saida["noticia"][(d["ticker"], dia)].append(h)
        if NARRA_PRECO.search(normaliza(d["titulo"])):
            excluidas += 1
        else:
            saida["noticia_limpa"][(d["ticker"], dia)].append(h)
    return saida, excluidas


# --------------------------------------------------------------------------
# estatística
# --------------------------------------------------------------------------

def _erro_agrupado(somas_por_data) -> float | None:
    """
    Erro padrão agrupado: os desvios de um mesmo pregão são somados antes de
    ir ao quadrado, então o que as empresas têm em comum naquele dia não conta
    como informação nova. É a fórmula da regressão com erro agrupado, com a
    correção G/(G-1) para o número de datas.
    """
    g = len(somas_por_data)
    if g < 2:
        return None
    return math.sqrt(g / (g - 1) * sum(s * s for s in somas_por_data))


def media_agrupada(valores_por_data: dict) -> dict:
    """Média geral e erro padrão com observações agrupadas por data do evento."""
    n = sum(len(vs) for vs in valores_por_data.values())
    if n == 0:
        return {"m": None, "ep": None, "t": None, "n": 0, "datas": 0}
    m = sum(v for vs in valores_por_data.values() for v in vs) / n
    ep = _erro_agrupado([sum(v - m for v in vs) / n for vs in valores_por_data.values()])
    return {"m": m, "ep": ep, "t": (m / ep) if ep else None, "n": n, "datas": len(valores_por_data)}


def diferenca(a: dict, b: dict) -> dict:
    """
    Média de a menos média de b, a partir dos valores por data. O mesmo pregão
    pode ter empresa com notícia boa e empresa com notícia ruim: os dois lados
    andam juntos naquele dia, e somar as variâncias como se fossem
    independentes erraria o erro padrão.
    """
    ma, mb = media_agrupada(a), media_agrupada(b)
    if ma["m"] is None or mb["m"] is None or not ma["ep"] or not mb["ep"]:
        return {"m": None, "ep": None, "t": None}
    ep = _erro_agrupado([sum(v - ma["m"] for v in a.get(d, ())) / ma["n"]
                         - sum(v - mb["m"] for v in b.get(d, ())) / mb["n"] for d in sorted({*a, *b})])
    dif = ma["m"] - mb["m"]
    return {"m": dif, "ep": ep, "t": (dif / ep) if ep else None}


def grupo(h: float, limiar: float) -> str:
    return "bom" if h >= limiar else "ruim" if h <= -limiar else "neutro"


def estuda(con, leitor: str, empresas: list[dict], limiar: float = 0.15, corte_hora: int = 17,
           estimacao=("2024-01-01", "2024-12-31"), periodo=("2025-01-01", "2025-12-31")) -> dict | None:
    s = series(con)
    if "IBOV" not in s:
        return None
    calendario = sorted(s["IBOV"])
    pos = {d: i for i, d in enumerate(calendario)}
    r_ibov = retornos(s["IBOV"], calendario)

    ar, modelos = {}, {}
    for e in empresas:
        t = e["ticker"]
        if t not in s:
            continue
        r = retornos(s[t], calendario)
        mm = modelo_mercado(r, r_ibov, *estimacao)
        if not mm:
            continue
        modelos[t] = mm
        ar[t] = {d: (r[d] - mm["alfa"] - mm["beta"] * r_ibov[d]) if r[d] is not None and r_ibov[d] is not None else None
                 for d in r}

    por_variante, excluidas = sinais(con, leitor, calendario, corte_hora, periodo)
    k0, k1 = JANELA
    resultado = {}
    for var, dias in por_variante.items():
        eventos = []
        for (t, dia), hs in dias.items():
            if t not in ar:
                continue
            i = pos[dia]
            if i + k0 < 1 or i + k1 >= len(calendario):
                continue
            caminho = [ar[t].get(calendario[i + k]) for k in range(k0, k1 + 1)]
            if any(x is None for x in caminho):
                continue
            h = sum(hs) / len(hs)
            eventos.append({"t": t, "dia": dia, "h": h, "g": grupo(h, limiar), "ar": caminho, "n_docs": len(hs)})

        grupos = {}
        for g in GRUPOS:
            evs = [ev for ev in eventos if ev["g"] == g]
            # CAR acumulado a partir de -5, com banda de 95% agrupada por data
            car, lo, hi = [], [], []
            for j in range(k1 - k0 + 1):
                por_data = defaultdict(list)
                for ev in evs:
                    por_data[ev["dia"]].append(sum(ev["ar"][: j + 1]))
                st = media_agrupada(por_data)
                car.append(st["m"])
                lo.append(st["m"] - 1.96 * st["ep"] if st["ep"] else None)
                hi.append(st["m"] + 1.96 * st["ep"] if st["ep"] else None)
            positivos = sum(1 for ev in evs if ev["ar"][-k0] > 0)
            grupos[g] = {"n": len(evs), "car": car, "lo": lo, "hi": hi,
                         "pct_alta_no_dia": (positivos / len(evs)) if evs else None}

        janelas = []
        for jid, nome, a, b in JANELAS_RESUMO:
            linha = {"id": jid, "nome": nome, "de": a, "ate": b}
            por_data = {g: defaultdict(list) for g in GRUPOS}
            for ev in eventos:
                por_data[ev["g"]][ev["dia"]].append(sum(ev["ar"][a - k0: b - k0 + 1]))
            for g in GRUPOS:
                linha[g] = media_agrupada(por_data[g])
            linha["dif"] = diferenca(por_data["bom"], por_data["ruim"])
            janelas.append(linha)

        por_empresa = []
        for e in empresas:
            linha = {"ticker": e["ticker"], "nome": e["nome"], "beta": round(modelos[e["ticker"]]["beta"], 2) if e["ticker"] in modelos else None}
            for g in ("bom", "ruim"):
                evs = [ev for ev in eventos if ev["t"] == e["ticker"] and ev["g"] == g]
                linha[g] = {"n": len(evs), "car01": (sum(ev["ar"][-k0] + ev["ar"][-k0 + 1] for ev in evs) / len(evs)) if evs else None}
            por_empresa.append(linha)

        resultado[var] = {"nome": VARIANTES[var], "n_eventos": len(eventos), "grupos": grupos,
                          "janelas": janelas, "empresas": por_empresa}

    return {"leitor": leitor, "limiar": limiar, "corte_hora": corte_hora, "janela": list(JANELA),
            "estimacao": list(estimacao), "periodo": list(periodo),
            "manchetes_que_narram_preco": excluidas, "variantes": resultado}
