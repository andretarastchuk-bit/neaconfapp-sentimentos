"""
A roda de Robert Plutchik, a mesma do Pulso.

Oito famílias em ângulo fixo, três graus cada, díades entre vizinhas. Tudo
aqui é determinístico: dado o mesmo conjunto de termos, sai sempre o mesmo
agrupamento, a mesma díade e o mesmo índice de humor. O modelo de linguagem
só escolhe termos. Quem decide o que fazer com eles é este arquivo.

As cores não são as canônicas do diagrama original (ver o diário do Pulso):
passam no piso de visão normal, e o que a cor não separa para quem tem
daltonismo é coberto por posição fixa, rótulo sempre visível e um rosto por
família.
"""

from __future__ import annotations

import unicodedata

FAMILIAS = [
    {"id": "alegria", "nome": "alegria", "angulo": 0, "clara": "#d9a017", "escura": "#dca523",
     "graus": ["serenidade", "alegria", "êxtase"]},
    {"id": "confianca", "nome": "confiança", "angulo": 45, "clara": "#4f9e2f", "escura": "#56a636",
     "graus": ["aceitação", "confiança", "admiração"]},
    {"id": "medo", "nome": "medo", "angulo": 90, "clara": "#0d7458", "escura": "#108068",
     "graus": ["apreensão", "medo", "terror"]},
    {"id": "surpresa", "nome": "surpresa", "angulo": 135, "clara": "#3aa3d0", "escura": "#3fabd8",
     "graus": ["distração", "surpresa", "assombro"]},
    {"id": "tristeza", "nome": "tristeza", "angulo": 180, "clara": "#2a4fb5", "escura": "#3559c0",
     "graus": ["melancolia", "tristeza", "desolação"]},
    {"id": "nojo", "nome": "nojo", "angulo": 225, "clara": "#9b4fc4", "escura": "#a557cc",
     "graus": ["tédio", "nojo", "repulsa"]},
    {"id": "raiva", "nome": "raiva", "angulo": 270, "clara": "#c7352a", "escura": "#d03e2f",
     "graus": ["irritação", "raiva", "fúria"]},
    {"id": "antecipacao", "nome": "antecipação", "angulo": 315, "clara": "#e07a1f", "escura": "#e4832a",
     "graus": ["interesse", "antecipação", "vigilância"]},
]

IDS = [f["id"] for f in FAMILIAS]
POR_ID = {f["id"]: f for f in FAMILIAS}

DIADES = [
    {"par": ("alegria", "confianca"), "nome": "amor", "frase": "alegria com confiança vira amor"},
    {"par": ("confianca", "medo"), "nome": "submissão", "frase": "confiança com medo vira submissão"},
    {"par": ("medo", "surpresa"), "nome": "pavor", "frase": "medo com surpresa vira pavor"},
    {"par": ("surpresa", "tristeza"), "nome": "decepção", "frase": "surpresa com tristeza vira decepção"},
    {"par": ("tristeza", "nojo"), "nome": "remorso", "frase": "tristeza com nojo vira remorso"},
    {"par": ("nojo", "raiva"), "nome": "desprezo", "frase": "nojo com raiva vira desprezo"},
    {"par": ("raiva", "antecipacao"), "nome": "agressividade", "frase": "raiva com antecipação vira agressividade"},
    {"par": ("antecipacao", "alegria"), "nome": "otimismo", "frase": "antecipação com alegria vira otimismo"},
]

# Os 24 termos, na ordem em que entram no prompt.
VOCABULARIO = [t for f in FAMILIAS for t in f["graus"]]

# Índice de humor: uma regra, não um modelo. Alegria e confiança somam;
# medo, tristeza, nojo e raiva subtraem. Surpresa e antecipação ficam de fora
# de propósito: num fato relevante, "surpresa" pode ser boa ou ruim, e
# "antecipação" é atenção, não juízo. Elas aparecem na roda, não no saldo.
POSITIVAS = ("alegria", "confianca")
NEGATIVAS = ("medo", "tristeza", "nojo", "raiva")


def normaliza(texto: str) -> str:
    """Tira acento e caixa, porque o modelo escorrega nisso."""
    t = unicodedata.normalize("NFD", str(texto or "").strip().lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


_POR_TERMO = {}
for _f in FAMILIAS:
    for _grau, _termo in enumerate(_f["graus"]):
        _POR_TERMO[normaliza(_termo)] = (_f, _grau)


def localiza(termo: str):
    """(família, grau) para um termo do vocabulário; None para qualquer outro."""
    return _POR_TERMO.get(normaliza(termo))


def agrupa(sentimentos) -> dict:
    """
    Junta os termos por família e fica com o mais intenso de cada uma.
    Devolve {familia_id: {"termo", "grau", "intensidade", "porque"}}.
    """
    por_familia: dict = {}
    for s in sentimentos or []:
        achado = localiza(s.get("termo"))
        if not achado:
            continue
        familia, grau = achado
        atual = por_familia.get(familia["id"])
        if atual is None or s["intensidade"] > atual["intensidade"]:
            por_familia[familia["id"]] = {
                "termo": familia["graus"][grau],
                "grau": grau,
                "intensidade": float(s["intensidade"]),
                "porque": s.get("porque", ""),
            }
    return por_familia


def vetor(por_familia: dict) -> dict:
    """As oito famílias sempre presentes, ausência vale zero."""
    return {fid: (por_familia[fid]["intensidade"] if fid in por_familia else 0.0) for fid in IDS}


def diade(v: dict):
    """A díade viva é a do par vizinho mais forte, quando os dois passam do meio."""
    melhor = None
    for d in DIADES:
        a, b = v.get(d["par"][0], 0.0), v.get(d["par"][1], 0.0)
        if a < 0.5 or b < 0.5:
            continue
        if melhor is None or a + b > melhor["soma"]:
            melhor = {**d, "soma": round(a + b, 4)}
    return melhor


def humor(v: dict) -> float:
    """Saldo entre famílias positivas e negativas, preso entre -1 e 1."""
    saldo = sum(v.get(f, 0.0) for f in POSITIVAS) - sum(v.get(f, 0.0) for f in NEGATIVAS)
    return max(-1.0, min(1.0, saldo / 2))
