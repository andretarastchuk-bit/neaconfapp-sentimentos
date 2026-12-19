"""
Documentos de RI pela porta oficial: o cadastro IPE da CVM.

Em vez de raspar onze sites de RI, cada um com um layout, este coletor lê o
arquivo aberto em que a CVM lista todo documento eventual entregue pelas
companhias (fatos relevantes, comunicados, releases), com o link do PDF no
sistema RAD. É a mesma fonte para as dez empresas, com o mesmo formato.

  https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_AAAA.zip
"""

from __future__ import annotations

import csv
import io
import time
import zipfile
from pathlib import Path

import requests

from . import banco

URL_IPE = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{ano}.zip"
CABECALHO = {"User-Agent": "pulso-b3/0.1 (analise de sentimento; uso academico)"}

# O que entra por padrão. "Apresentações a analistas" fica de fora: são
# decks de dezenas de slides, mais propaganda do que comunicação, e caros de ler.
CATEGORIAS = {
    ("Fato Relevante", None),
    ("Comunicado ao Mercado", None),
    ("Dados Econômico-Financeiros", "Press-release"),
}
TIPOS_EXCLUIDOS = {"Apresentações a analistas/agentes do mercado"}

MAX_BYTES = 15 * 1024 * 1024
MAX_PAGINAS = 8
MAX_CARACTERES = 20_000


def baixa_ipe(ano: int, pasta_cache: Path) -> Path:
    pasta_cache.mkdir(parents=True, exist_ok=True)
    destino = pasta_cache / f"ipe_cia_aberta_{ano}.zip"
    if not destino.exists():
        r = requests.get(URL_IPE.format(ano=ano), headers=CABECALHO, timeout=120)
        if r.status_code != 200:
            raise RuntimeError(f"CVM respondeu {r.status_code} para o IPE {ano}: {r.text[:300]}")
        destino.write_bytes(r.content)
    return destino


def le_ipe(zip_path: Path):
    with zipfile.ZipFile(zip_path) as z:
        nome = next(n for n in z.namelist() if n.endswith(".csv"))
        with z.open(nome) as f:
            yield from csv.DictReader(io.TextIOWrapper(f, encoding="latin1"), delimiter=";")


def selecionados(linhas, cnpjs: dict, inicio: str, fim: str):
    """
    Filtra por empresa, categoria e data de entrega, e fica só com a última
    versão de cada protocolo (reapresentações substituem a original).
    """
    ultimos: dict = {}
    for l in linhas:
        ticker = cnpjs.get(l["CNPJ_Companhia"])
        if not ticker:
            continue
        cat, tipo = l["Categoria"], l["Tipo"]
        if (cat, None) not in CATEGORIAS and (cat, tipo) not in CATEGORIAS:
            continue
        if tipo in TIPOS_EXCLUIDOS:
            continue
        if not (inicio <= l["Data_Entrega"] <= fim):
            continue
        protocolo = l["Protocolo_Entrega"]
        if protocolo not in ultimos or int(l["Versao"] or 0) > int(ultimos[protocolo]["Versao"] or 0):
            ultimos[protocolo] = {**l, "ticker": ticker}
    return sorted(ultimos.values(), key=lambda x: (x["ticker"], x["Data_Entrega"]))


def extrai_texto(conteudo: bytes) -> tuple[str, bool]:
    """Texto das primeiras páginas do PDF. O segundo valor diz se cortou."""
    import pdfplumber

    with pdfplumber.open(io.BytesIO(conteudo)) as pdf:
        paginas = pdf.pages
        texto = "\n".join((p.extract_text() or "") for p in paginas[:MAX_PAGINAS])
        truncado = len(paginas) > MAX_PAGINAS
    texto = " ".join(texto.split())  # PDF quebra linha no meio da frase
    if len(texto) > MAX_CARACTERES:
        texto, truncado = texto[:MAX_CARACTERES], True
    return texto, truncado


def baixa_documento(url: str) -> bytes:
    with requests.get(url, headers=CABECALHO, timeout=90, stream=True) as r:
        if r.status_code != 200:
            raise RuntimeError(f"RAD respondeu {r.status_code}")
        partes, total = [], 0
        for bloco in r.iter_content(64 * 1024):
            partes.append(bloco)
            total += len(bloco)
            if total > MAX_BYTES:
                raise RuntimeError(f"arquivo maior que {MAX_BYTES // 2**20} MB, pulado")
    conteudo = b"".join(partes)
    if not conteudo.startswith(b"%PDF"):
        raise RuntimeError("o RAD não devolveu um PDF")
    return conteudo


def coleta(con, empresas: list[dict], ano: int, pasta_cache: Path, inicio=None, fim=None,
           pausa: float = 0.4, avisa=print) -> dict:
    inicio = inicio or f"{ano}-01-01"
    fim = fim or f"{ano}-12-31"
    cnpjs = {e["cnpj"]: e["ticker"] for e in empresas}
    linhas = selecionados(le_ipe(baixa_ipe(ano, pasta_cache)), cnpjs, inicio, fim)

    contagem = {"vistos": len(linhas), "novos": 0, "falhas": 0, "ja_tinha": 0}
    for i, l in enumerate(linhas, 1):
        doc_id = banco.chave("cvm", l["Protocolo_Entrega"])
        antigo = con.execute("SELECT erro FROM documentos WHERE id = ?", (doc_id,)).fetchone()
        if antigo and not antigo["erro"]:
            contagem["ja_tinha"] += 1
            continue
        if antigo:  # falhou da outra vez: tenta de novo
            con.execute("DELETE FROM documentos WHERE id = ?", (doc_id,))

        doc = {
            "id": doc_id, "ticker": l["ticker"], "fonte": "cvm",
            "categoria": "Press-release" if l["Tipo"] == "Press-release" else l["Categoria"],
            "tipo": l["Tipo"] or None, "titulo": (l["Assunto"] or l["Tipo"] or l["Categoria"]).replace("&amp", "&"),
            "data": l["Data_Entrega"], "url": l["Link_Download"], "veiculo": "CVM/RAD",
        }
        try:
            doc["texto"], doc["truncado"] = extrai_texto(baixa_documento(l["Link_Download"]))
            if len(doc["texto"]) < 80:
                raise RuntimeError("PDF sem texto extraível (provavelmente imagem escaneada)")
            contagem["novos"] += 1
        except Exception as e:  # registra e segue: um PDF ruim não para a coleta
            doc["erro"] = str(e)[:300]
            contagem["falhas"] += 1
        with con:
            banco.guarda_documento(con, doc)
        avisa(f"  [{i}/{len(linhas)}] {l['ticker']} {l['Data_Entrega']} {doc['categoria']}: "
              f"{doc['titulo'][:60]}{'  (falhou: ' + doc['erro'] + ')' if doc.get('erro') else ''}")
        time.sleep(pausa)
    return contagem
