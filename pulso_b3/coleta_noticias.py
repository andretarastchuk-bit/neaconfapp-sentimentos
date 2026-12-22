"""
Manchetes pelo RSS de busca do Google News.

Só a manchete e o veículo, nunca o corpo da matéria: o texto pertence ao
jornal (é a mesma regra do Pulso com as letras, que não reproduzia a canção).
Uma manchete basta para dizer o tom com que o mercado falou da empresa naquele
dia, e é exatamente o que um investidor lê de passagem.

O RSS devolve no máximo 100 itens por consulta, então a busca é feita mês a
mês. Para empresa muito citada um mês passa de 100, e o que sobra é a escolha
do Google, não o mês inteiro. A coleta avisa quando bate no teto; com
dividir=True (`coletar --completo`), parte o período ao meio até caber.
"""

from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET
from datetime import date, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests

from . import banco

URL = "https://news.google.com/rss/search"
TETO_RSS = 100
CABECALHO = {"User-Agent": "pulso-b3/0.1 (analise de sentimento; uso academico)"}


def consulta(empresa: dict) -> str:
    return f'({empresa["busca"]}) OR {empresa["ticker"]}'


def limites_do_mes(ano: int, mes: int) -> tuple[date, date]:
    """Do dia 1 ao dia 1 do mês seguinte: o "before:" do Google é exclusivo."""
    return date(ano, mes, 1), date(ano + (mes == 12), mes % 12 + 1, 1)


def busca_tudo(empresa: dict, inicio: date, fim: date, pausa: float = 2.0) -> tuple[list[dict], bool]:
    """Parte o período ao meio enquanto a consulta bater no teto. O segundo valor diz se ainda bateu."""
    itens = busca(empresa, inicio, fim)
    dias = (fim - inicio).days
    if len(itens) < TETO_RSS or dias <= 1:
        return itens, len(itens) >= TETO_RSS
    meio = inicio + timedelta(days=dias // 2)
    time.sleep(pausa)
    a, teto_a = busca_tudo(empresa, inicio, meio, pausa)
    time.sleep(pausa)
    b, teto_b = busca_tudo(empresa, meio, fim, pausa)
    unicos = {it["guid"]: it for it in itens + a + b}
    return list(unicos.values()), teto_a or teto_b


def busca(empresa: dict, inicio: date, fim: date) -> list[dict]:
    q = f"{consulta(empresa)} after:{inicio} before:{fim}"
    for tentativa in range(4):
        r = requests.get(URL, params={"q": q, "hl": "pt-BR", "gl": "BR", "ceid": "BR:pt-419"},
                         headers=CABECALHO, timeout=30)
        # 429 e 503 são o Google pedindo calma: espera cada vez mais e tenta de novo.
        if r.status_code not in (429, 503):
            break
        time.sleep(20 * (tentativa + 1))
    if r.status_code != 200:
        raise RuntimeError(f"Google News respondeu {r.status_code} depois de 4 tentativas: {r.text[:120]}")
    itens = []
    for item in ET.fromstring(r.content).findall("./channel/item"):
        titulo = (item.findtext("title") or "").strip()
        fonte = item.find("source")
        veiculo = (fonte.text or "").strip() if fonte is not None else ""
        # O Google acrescenta " - Veículo" ao fim da manchete.
        if veiculo and titulo.endswith(f" - {veiculo}"):
            titulo = titulo[: -len(veiculo) - 3].strip()
        try:
            instante = parsedate_to_datetime(item.findtext("pubDate"))
        except Exception:
            continue
        # A data do documento é a de Brasília (UTC-3, sem horário de verão desde 2019).
        data = (instante - timedelta(hours=3)).date().isoformat()
        itens.append({"guid": item.findtext("guid") or item.findtext("link"), "titulo": titulo,
                      "veiculo": veiculo, "data": data, "url": item.findtext("link"),
                      "publicado_em": instante.astimezone(timezone.utc).isoformat(timespec="minutes")})
    return itens


def menciona(empresa: dict, titulo: str) -> bool:
    """
    A busca do Google é generosa: "Vale" traz "vale a pena". Fica só a
    manchete que cita o ticker ou o nome da empresa com inicial maiúscula.
    """
    raiz = re.escape(empresa["ticker"][:4])
    if re.search(rf"\b{raiz}\d{{1,2}}\b", titulo, re.IGNORECASE):  # VALE3, ITUB4, BPAC11
        return True
    nomes = [n.strip() for n in empresa["busca"].replace("(", "").replace(")", "").split(" OR ")]
    nomes.append(empresa["nome"].split(" (")[0])
    # Sensível a maiúscula e com borda de palavra: "Vale" sim, "vale a pena" e "Valeu" não.
    return any(re.search(rf"\b{re.escape(n)}\b", titulo) for n in nomes)


def coleta(con, empresas: list[dict], ano: int, meses=range(1, 13), pausa: float = 2.0, avisa=print,
           dividir: bool = False) -> dict:
    contagem = {"vistos": 0, "novos": 0, "descartados": 0, "falhas": 0, "consultas_no_teto": 0}
    for e in empresas:
        vistos_titulos: set = set()
        for mes in meses:
            try:
                inicio, fim = limites_do_mes(ano, mes)
                if dividir:
                    itens, no_teto = busca_tudo(e, inicio, fim, pausa)
                else:
                    itens = busca(e, inicio, fim)
                    no_teto = len(itens) >= TETO_RSS
            except Exception as erro:
                contagem["falhas"] += 1
                avisa(f"  {e['ticker']} {ano}-{mes:02d}: falhou ({erro})")
                continue
            novos = 0
            for it in itens:
                contagem["vistos"] += 1
                # A mesma manchete republicada por vários portais conta uma vez.
                chave_titulo = " ".join(it["titulo"].lower().split())
                if not menciona(e, it["titulo"]) or chave_titulo in vistos_titulos:
                    contagem["descartados"] += 1
                    continue
                vistos_titulos.add(chave_titulo)
                doc = {"id": banco.chave("noticia", e["ticker"], it["guid"]), "ticker": e["ticker"],
                       "fonte": "noticia", "categoria": "Notícia", "titulo": it["titulo"],
                       "data": it["data"], "publicado_em": it["publicado_em"], "url": it["url"],
                       "veiculo": it["veiculo"], "texto": it["titulo"]}
                with con:
                    if banco.guarda_documento(con, doc):
                        novos += 1
                    else:  # já existia: completa o horário, que as versões antigas não guardavam
                        con.execute("UPDATE documentos SET publicado_em = ?, data = ? WHERE id = ? AND publicado_em IS NULL",
                                    (doc["publicado_em"], doc["data"], doc["id"]))
            contagem["novos"] += novos
            contagem["consultas_no_teto"] += no_teto
            avisa(f"  {e['ticker']} {ano}-{mes:02d}: {len(itens)} manchetes, {novos} novas"
                  + (" (no teto do RSS: há mais do que isso)" if no_teto else ""))
            time.sleep(pausa)
    return contagem
