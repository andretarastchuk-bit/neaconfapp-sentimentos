"""
Cotações diárias pelo endpoint de gráfico do Yahoo Finance.

Usamos o fechamento ajustado: dividendos, JCP e desdobramentos já descontados.
Com o fechamento bruto, o dia ex-dividendo da Petrobras apareceria como uma
queda de 3% a 5% e seria creditado à notícia daquele dia.

O Ibovespa (^BVSP) entra como IBOV e é a referência de mercado.
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import requests

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{simbolo}"
CABECALHO = {"User-Agent": "Mozilla/5.0 (pulso-b3; analise academica)"}


def simbolo(ticker: str) -> str:
    return "^BVSP" if ticker == "IBOV" else f"{ticker}.SA"


def baixa(ticker: str, inicio: str, fim: str) -> list[tuple[str, float, float]]:
    def ts(d):
        return int(datetime.fromisoformat(d).replace(tzinfo=timezone.utc).timestamp())

    r = requests.get(URL.format(simbolo=simbolo(ticker)), headers=CABECALHO, timeout=30,
                     params={"period1": ts(inicio), "period2": ts(fim), "interval": "1d", "events": "div,splits"})
    if r.status_code != 200:
        raise RuntimeError(f"Yahoo respondeu {r.status_code} para {ticker}: {r.text[:200]}")
    res = r.json()["chart"]["result"][0]
    fech = res["indicators"]["quote"][0]["close"]
    ajus = res["indicators"]["adjclose"][0]["adjclose"]
    linhas = []
    for t, c, a in zip(res["timestamp"], fech, ajus):
        if c is None or a is None:
            continue
        # O carimbo é a abertura do pregão em UTC; a data que vale é a de Brasília.
        data = (datetime.fromtimestamp(t, timezone.utc) - timedelta(hours=3)).date().isoformat()
        linhas.append((data, float(c), float(a)))
    return linhas


def coleta(con, tickers: list[str], inicio: str = "2024-01-01", fim: str = "2026-03-01", avisa=print) -> dict:
    """Baixa tudo de novo e substitui: o ajuste muda a série inteira a cada provento novo."""
    contagem = {}
    for t in ["IBOV", *tickers]:
        linhas = baixa(t, inicio, fim)
        with con:
            con.execute("DELETE FROM precos WHERE ticker = ?", (t,))
            con.executemany("INSERT OR REPLACE INTO precos VALUES (?, ?, ?, ?)", [(t, *l) for l in linhas])
        contagem[t] = len(linhas)
        avisa(f"  {t}: {len(linhas)} pregões, {linhas[0][0]} a {linhas[-1][0]}")
        time.sleep(0.5)
    return contagem
