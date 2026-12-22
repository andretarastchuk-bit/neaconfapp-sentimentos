"""
Aprender com o mercado: um logit que lê manchetes antigas e aprende quais
palavras vieram antes de alta e quais vieram antes de queda.

Aqui ninguém diz ao modelo que "recorde" é bom ou que "prejuízo" é ruim. Quem
ensina é o próprio preço. O passo a passo, todo fixo:

1. Alvo. Para cada manchete, o retorno anormal do primeiro pregão DEPOIS do
   dia da manchete. O Google News quase nunca informa a hora real, então não
   dá para saber se a manchete saiu antes ou depois do fechamento; olhar só o
   pregão seguinte garante que a notícia já era pública quando o retorno
   aconteceu. y = 1 se o retorno anormal foi positivo, 0 se foi negativo.

2. Retorno anormal. O mesmo modelo de mercado do estudo de evento, estimado
   sempre no ano anterior: o retorno de 2023 usa alfa e beta de 2022.

3. Palavras. Título em minúsculas e sem acento, sem o nome das empresas (senão
   o modelo aprende "Petrobras foi bem em 2022", não "notícia boa"). Cada
   manchete vira uma lista de 0 e 1: tem ou não tem cada palavra e cada par de
   palavras vizinhas. Só entram palavras que aparecem em pelo menos 5
   manchetes do treino.

4. Logit com penalização. São milhares de palavras para alguns milhares de
   manchetes; um logit comum decoraria o treino. A penalização (L2) encolhe os
   pesos em direção a zero, mais forte quanto menor o C. O C é escolhido no
   ano de validação, nunca no de teste.

5. Tempo, nunca sorteio. Treino nos anos mais antigos, validação no ano
   seguinte, teste uma única vez no último ano. Sortear manchetes misturaria
   o futuro no treino.

Saídas: o relatório no terminal, os pesos em JSON (uma tabela palavra → peso,
que qualquer coisa consegue aplicar, até uma Cloudflare Worker) e um CSV com
uma linha por manchete para quem quiser refazer a análise em R.
"""

from __future__ import annotations

import bisect
import csv
import json
import math
import re
import warnings
from collections import defaultdict
from pathlib import Path

from .evento import NARRA_PRECO, media_agrupada, diferenca, modelo_mercado, retornos, series
from .leitor import ID_LEXICO
from .plutchik import IDS, humor, normaliza

GRADE_C = (0.03, 0.1, 0.3, 1.0, 3.0)
MIN_MANCHETES = 5


# --------------------------------------------------------------------------
# dados
# --------------------------------------------------------------------------

def nomes_proibidos(empresas: list[dict]) -> set[str]:
    """Nomes e tickers das empresas, que o modelo não pode usar como palavra."""
    proibidos = set()
    for e in empresas:
        texto = " ".join([e["nome"], e["busca"].replace(" OR ", " "), e["ticker"], e["ticker"][:4]])
        proibidos.update(re.findall(r"[a-z0-9]+", normaliza(texto)))
    return proibidos - {"or", "de", "do", "da", "s", "a"}


def limpa_titulo(titulo: str, veiculo: str | None, proibidos: set[str]) -> str:
    t = titulo or ""
    if veiculo and t.endswith(" - " + veiculo):  # o Google às vezes cola o veículo no fim
        t = t[: -len(veiculo) - 3]
    palavras = re.findall(r"[a-z]+", normaliza(t))
    return " ".join(p for p in palavras if p not in proibidos and len(p) > 1)


def retornos_anormais(con, tickers: list[str]) -> tuple[list[str], dict]:
    """Calendário de pregões e {ticker: {dia: retorno anormal}}, modelo do ano anterior."""
    s = series(con)
    calendario = sorted(s["IBOV"])
    r_ibov = retornos(s["IBOV"], calendario)
    anos = sorted({d[:4] for d in calendario})
    ar = {}
    for t in tickers:
        r = retornos(s[t], calendario)
        modelos = {a: modelo_mercado(r, r_ibov, f"{int(a) - 1}-01-01", f"{int(a) - 1}-12-31") for a in anos}
        ar[t] = {}
        for d, v in r.items():
            m = modelos.get(d[:4])
            if m and v is not None and r_ibov.get(d) is not None:
                ar[t][d] = v - (m["alfa"] + m["beta"] * r_ibov[d])
    return calendario, ar


def manchetes(con, empresas: list[dict], alvo: str = "seguinte") -> list[dict]:
    """
    Uma linha por manchete distinta. alvo="seguinte": retorno do primeiro
    pregão DEPOIS da data (prever). alvo="mesmo": retorno do pregão da própria
    data, ou do próximo se ela não teve pregão (descrever).
    """
    proibidos = nomes_proibidos(empresas)
    tickers = [e["ticker"] for e in empresas]
    calendario, ar = retornos_anormais(con, tickers)
    vistas, linhas = set(), []
    marcas = ",".join("?" * len(tickers))
    for d in con.execute(
            f"""SELECT id, ticker, data, titulo, veiculo FROM documentos
                WHERE fonte = 'noticia' AND ticker IN ({marcas}) ORDER BY data""", tickers):
        texto = limpa_titulo(d["titulo"], d["veiculo"], proibidos)
        chave = (d["ticker"], d["data"], texto)
        if not texto or chave in vistas:  # a mesma manchete em dois veículos conta uma vez
            continue
        vistas.add(chave)
        busca = bisect.bisect_right if alvo == "seguinte" else bisect.bisect_left
        i = busca(calendario, d["data"])
        if i >= len(calendario):
            continue
        dia_alvo = calendario[i]
        r = ar[d["ticker"]].get(dia_alvo)
        if r is None or r == 0:
            continue
        linhas.append({"id": d["id"], "ticker": d["ticker"], "data": d["data"], "ano": int(d["data"][:4]),
                       "titulo": d["titulo"], "texto": texto, "alvo": dia_alvo, "ar": r, "y": int(r > 0),
                       "narra_preco": bool(NARRA_PRECO.search(normaliza(d["titulo"])))})
    return linhas


# --------------------------------------------------------------------------
# métricas, escritas à mão para dar para explicar
# --------------------------------------------------------------------------

def auc(y: list[int], nota: list[float]) -> float | None:
    """
    Chance de uma manchete seguida de alta ter nota maior que uma seguida de
    queda, sorteando uma de cada. 0,5 é moeda; 1,0 é acertar sempre.
    """
    pares = sorted(zip(nota, y))
    pos = sum(y)
    neg = len(y) - pos
    if not pos or not neg:
        return None
    # posto médio, para empates
    soma_postos, i = 0.0, 0
    while i < len(pares):
        j = i
        while j < len(pares) and pares[j][0] == pares[i][0]:
            j += 1
        posto = (i + j + 1) / 2
        soma_postos += posto * sum(yy for _, yy in pares[i:j])
        i = j
    return (soma_postos - pos * (pos + 1) / 2) / (pos * neg)


def carteira(linhas: list[dict], nota: list[float], corte_baixo: float, corte_alto: float) -> dict:
    """
    Junta as manchetes de cada empresa no mesmo dia (média das notas) e compara
    o retorno anormal do pregão seguinte nos dias de nota alta contra os de nota
    baixa. Erro padrão agrupado pela data do pregão, como no estudo de evento.
    """
    por_dia = defaultdict(list)
    ar = {}
    for l, n in zip(linhas, nota):
        por_dia[(l["ticker"], l["alvo"])].append(n)
        ar[(l["ticker"], l["alvo"])] = l["ar"]
    alto, baixo = defaultdict(list), defaultdict(list)
    for (t, alvo), ns in por_dia.items():
        m = sum(ns) / len(ns)
        if m >= corte_alto:
            alto[alvo].append(ar[(t, alvo)] * 100)
        elif m <= corte_baixo:
            baixo[alvo].append(ar[(t, alvo)] * 100)
    return {"alto": media_agrupada(alto), "baixo": media_agrupada(baixo), "dif": diferenca(alto, baixo)}


def tercos(valores: list[float]) -> tuple[float, float]:
    v = sorted(valores)
    return v[len(v) // 3], v[2 * len(v) // 3]


# --------------------------------------------------------------------------
# o modelo
# --------------------------------------------------------------------------

def treina(empresas: list[dict], con, treino: tuple[int, int], validacao: int, teste: int,
           sem_narrativas: bool = False, alvo: str = "seguinte",
           leitores=("claude:sessao", ID_LEXICO)) -> dict:
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.linear_model import LogisticRegression

    todas = manchetes(con, empresas, alvo)
    if sem_narrativas:
        todas = [l for l in todas if not l["narra_preco"]]
    tr = [l for l in todas if treino[0] <= l["ano"] <= treino[1]]
    va = [l for l in todas if l["ano"] == validacao]
    te = [l for l in todas if l["ano"] == teste]
    if not tr or not va or not te:
        raise SystemExit(f"faltam manchetes: treino {len(tr)}, validação {len(va)}, teste {len(te)}")

    def ajusta(base, c):
        vet = CountVectorizer(binary=True, ngram_range=(1, 2), min_df=MIN_MANCHETES, token_pattern=r"[a-z]+")
        x = vet.fit_transform([l["texto"] for l in base])
        m = LogisticRegression(C=c, max_iter=2000)
        with warnings.catch_warnings():  # versões novas do scikit-learn renomearam C
            warnings.simplefilter("ignore", FutureWarning)
            m.fit(x, [l["y"] for l in base])
        return vet, m

    def notas(vet, m, base):
        return list(m.predict_proba(vet.transform([l["texto"] for l in base]))[:, 1])

    # 1. escolhe o C no ano de validação
    escolha = []
    for c in GRADE_C:
        vet, m = ajusta(tr, c)
        escolha.append((auc([l["y"] for l in va], notas(vet, m, va)), c))
    auc_val, c = max(escolha)

    # 2. cortes da carteira saem da validação, para o teste não ver o próprio teste
    vet, m = ajusta(tr, c)
    corte_baixo, corte_alto = tercos(notas(vet, m, va))

    # 3. modelo final: treino + validação, e o teste é olhado uma vez
    vet, m = ajusta(tr + va, c)
    p = notas(vet, m, te)
    y = [l["y"] for l in te]
    base_alta = sum(y) / len(y)
    acerto = sum((pp >= 0.5) == bool(yy) for pp, yy in zip(p, y)) / len(y)

    vocabulario = vet.get_feature_names_out()
    pesos = dict(zip(vocabulario, (float(w) for w in m.coef_[0])))
    ordem = sorted(pesos.items(), key=lambda kv: kv[1])

    # 4. as leituras de Plutchik nas mesmas manchetes do teste, com o mesmo alvo
    comparacao = {}
    for leitor in leitores:
        vetores = defaultdict(lambda: {f: 0.0 for f in IDS})
        for s in con.execute("SELECT doc_id, familia, intensidade FROM sentimentos WHERE leitor = ?", (leitor,)):
            v = vetores[s["doc_id"]]
            v[s["familia"]] = max(v[s["familia"]], s["intensidade"])
        lidos = {r["doc_id"]: r["protocolar"] for r in con.execute(
            "SELECT doc_id, protocolar FROM analises WHERE leitor = ?", (leitor,))}
        sub = [l for l in te if l["id"] in lidos]
        if not sub:
            continue
        h = [humor(vetores[l["id"]]) if not lidos[l["id"]] else 0.0 for l in sub]
        comparacao[leitor] = {"n": len(sub), "auc": auc([l["y"] for l in sub], h),
                              "carteira": carteira(sub, h, -0.15, 0.15)}

    return {
        "periodos": {"treino": treino, "validacao": validacao, "teste": teste},
        "sem_narrativas": sem_narrativas, "alvo": alvo,
        "n": {"treino": len(tr), "validacao": len(va), "teste": len(te)},
        "palavras": len(vocabulario),
        "c": c, "auc_validacao": auc_val, "grade": [(cc, a) for a, cc in sorted(escolha, key=lambda x: x[1])],
        "teste": {"auc": auc(y, p), "acerto": acerto, "base_alta": base_alta,
                  "carteira": carteira(te, p, corte_baixo, corte_alto)},
        "comparacao": comparacao,
        "positivas": ordem[::-1][:25], "negativas": ordem[:25],
        "_pesos": pesos, "_intercepto": float(m.intercept_[0]),
        "_linhas": [dict(l, nota=pp) for l, pp in zip(te, p)],
    }


def grava(res: dict, pasta: Path, todas: list[dict] | None = None) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    sufixo = ("-mesmo-dia" if res["alvo"] == "mesmo" else "") + ("-limpo" if res["sem_narrativas"] else "")
    (pasta / f"pesos{sufixo}.json").write_text(json.dumps({
        "como_usar": "limpe o título como em aprende.limpa_titulo, some os pesos das palavras e pares "
                     "presentes, mais o intercepto; nota = 1 / (1 + exp(-soma)) é a chance de alta no pregão seguinte",
        "intercepto": res["_intercepto"], "c": res["c"], "periodos": res["periodos"],
        "pesos": dict(sorted(res["_pesos"].items(), key=lambda kv: -abs(kv[1]))),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(pasta / f"teste{sufixo}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ticker", "data", "pregao_alvo", "titulo", "retorno_anormal", "alta", "nota", "narra_preco"])
        for l in res["_linhas"]:
            w.writerow([l["ticker"], l["data"], l["alvo"], l["titulo"], f"{l['ar']:.6f}", l["y"],
                        f"{l['nota']:.4f}", int(l["narra_preco"])])
    if todas is not None:
        with open(pasta / "manchetes.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ticker", "ano", "data", "pregao_alvo", "titulo", "texto_limpo", "retorno_anormal", "alta", "narra_preco"])
            for l in todas:
                w.writerow([l["ticker"], l["ano"], l["data"], l["alvo"], l["titulo"], l["texto"],
                            f"{l['ar']:.6f}", l["y"], int(l["narra_preco"])])


def relatorio(res: dict) -> str:
    p, n, t = res["periodos"], res["n"], res["teste"]

    def pct(x):
        return "—" if x is None else f"{x:+.2f}%"

    def num(x, casas=2):
        return "—" if x is None else f"{x:.{casas}f}"

    car = t["carteira"]
    linhas = [
        f"logit de palavras · alvo: {'pregão seguinte à manchete (prever)' if res['alvo'] == 'seguinte' else 'pregão da própria manchete (descrever)'}"
        f"{' · sem manchetes que narram o preço' if res['sem_narrativas'] else ''}",
        f"treino {p['treino'][0]}–{p['treino'][1]}: {n['treino']} manchetes · validação {p['validacao']}: {n['validacao']} · "
        f"teste {p['teste']}: {n['teste']}",
        f"{res['palavras']} palavras e pares no vocabulário · C escolhido na validação: {res['c']} "
        f"(AUC de validação {res['auc_validacao']:.3f})",
        "",
        f"TESTE {p['teste']} (olhado uma vez)",
        f"  AUC                      {num(t['auc'], 3)}   (0,5 = moeda)",
        f"  acerto da direção        {t['acerto'] * 100:.1f}%  (manchetes seguidas de alta: {t['base_alta'] * 100:.1f}%)",
        f"  terço de nota alta       {pct(car['alto']['m'])}  ({car['alto']['n']} empresa-dias)",
        f"  terço de nota baixa      {pct(car['baixo']['m'])}  ({car['baixo']['n']} empresa-dias)",
        f"  diferença alta − baixa   {pct(car['dif']['m'])}   t {num(car['dif']['t'])}",
        "",
        "mesmas manchetes, lidas por emoção (humor ≥ +0,15 contra ≤ −0,15)",
    ]
    for leitor, c in res["comparacao"].items():
        linhas.append(f"  {leitor:15} AUC {num(c['auc'], 3)} · diferença {pct(c['carteira']['dif']['m'])} "
                      f"t {num(c['carteira']['dif']['t'])} · {c['n']} manchetes")
    linhas += ["", "palavras que mais puxam para alta:",
               "  " + ", ".join(f"{w} ({v:+.2f})" for w, v in res["positivas"][:20]),
               "palavras que mais puxam para queda:",
               "  " + ", ".join(f"{w} ({v:+.2f})" for w, v in res["negativas"][:20])]
    return "\n".join(linhas)


# --------------------------------------------------------------------------
# o logit pequeno: onze variáveis que dá para explicar uma a uma
# --------------------------------------------------------------------------
#
# Em vez de milhares de palavras, cada manchete vira onze números:
#   - as oito famílias de Plutchik lidas pelo léxico (de 0 a 1; zero quando o
#     léxico não achou aquela emoção). O léxico é a régua fixa: lê todos os
#     anos do mesmo jeito, de graça, e não sabe nada sobre o futuro;
#   - três tipos de notícia, achados por palavras no título: resultado,
#     proventos e governo (1 se a manchete é desse tipo, 0 se não).
# O logit sai com coeficiente e erro padrão, como numa regressão comum. O erro
# é agrupado pelo pregão, pelo mesmo motivo do estudo de evento.

TIPOS = {
    "resultado": r"\b(lucro|lucros|prejuizo|resultado|resultados|balanco|trimestre|[1-4]t\d{2}|receita|ebitda)\b",
    "proventos": r"\b(dividendo|dividendos|jcp|juros sobre (o )?capital|proventos|recompra)\b",
    "governo": r"\b(governo|lula|ministro|ministerio|stf|tcu|cpi|congresso|senado|planalto|haddad|bolsonaro|interferencia)\b",
}
VARIAVEIS = list(IDS) + list(TIPOS)


def variaveis(con, linhas: list[dict], leitor: str = ID_LEXICO) -> list[dict]:
    """As onze variáveis de cada manchete. Manchete que o leitor não leu fica de fora."""
    lidos = {r["doc_id"] for r in con.execute("SELECT doc_id FROM analises WHERE leitor = ?", (leitor,))}
    emocao = defaultdict(lambda: {f: 0.0 for f in IDS})
    for s in con.execute("SELECT doc_id, familia, intensidade FROM sentimentos WHERE leitor = ?", (leitor,)):
        v = emocao[s["doc_id"]]
        v[s["familia"]] = max(v[s["familia"]], s["intensidade"])
    saida = []
    for l in linhas:
        if l["id"] not in lidos:
            continue
        x = dict(emocao[l["id"]])
        titulo = normaliza(l["titulo"])
        for tipo, rx in TIPOS.items():
            x[tipo] = 1.0 if re.search(rx, titulo) else 0.0
        saida.append({**l, "x": x})
    return saida


def logit_pequeno(con, empresas: list[dict], alvo: str, sem_narrativas: bool,
                  treino: tuple[int, int] = (2021, 2024), teste: int = 2025) -> dict:
    import numpy as np
    import statsmodels.api as sm

    linhas = manchetes(con, empresas, alvo)
    if sem_narrativas:
        linhas = [l for l in linhas if not l["narra_preco"]]
    linhas = variaveis(con, linhas)
    tr = [l for l in linhas if treino[0] <= l["ano"] <= treino[1]]
    te = [l for l in linhas if l["ano"] == teste]

    def matriz(base):
        return sm.add_constant(np.array([[l["x"][v] for v in VARIAVEIS] for l in base]), has_constant="add")

    y = np.array([l["y"] for l in tr])
    grupos = np.unique([l["alvo"] for l in tr], return_inverse=True)[1]
    modelo = sm.Logit(y, matriz(tr)).fit(disp=0, cov_type="cluster", cov_kwds={"groups": grupos})
    # efeito marginal médio: quantos pontos percentuais a chance de alta muda
    # quando a variável vai de 0 a 1, na média das manchetes
    marg = modelo.get_margeff(at="overall")
    nota = list(modelo.predict(matriz(te)))
    yt = [l["y"] for l in te]
    return {
        "alvo": alvo, "sem_narrativas": sem_narrativas, "treino": treino, "teste": teste,
        "n_treino": len(tr), "n_teste": len(te), "pseudo_r2": float(modelo.prsquared),
        "constante": float(modelo.params[0]),
        "presenca": {v: float(np.mean([l["x"][v] > 0 for l in tr])) for v in VARIAVEIS},
        "coef": {v: {"b": float(modelo.params[i + 1]), "ep": float(modelo.bse[i + 1]),
                     "p": float(modelo.pvalues[i + 1]),
                     "efeito": float(marg.margeff[i]) * 100, "p_efeito": float(marg.pvalues[i])}
                 for i, v in enumerate(VARIAVEIS)},
        "auc_teste": auc(yt, nota),
        "base_alta_teste": sum(yt) / len(yt),
    }


def relatorio_pequeno(resultados: list[dict]) -> str:
    def estrelas(p):
        return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.10 else ""

    nomes = {"seguinte": "prever", "mesmo": "descrever"}
    cab = [f"{nomes[r['alvo']]}{' (limpo)' if r['sem_narrativas'] else ' (todas)'}" for r in resultados]
    linhas = [
        "logit pequeno · efeito na chance de alta, em pontos percentuais (variável de 0 a 1)",
        f"treino {resultados[0]['treino'][0]}–{resultados[0]['treino'][1]}, teste {resultados[0]['teste']}"
        " · erro agrupado por pregão · * p<0,10  ** p<0,05  *** p<0,01",
        "prever = pregão seguinte à manchete · descrever = pregão da própria manchete"
        " · limpo = sem manchetes que narram o preço",
        "",
        f"{'variável':14}{'presente em':>12}" + "".join(f"{c:>20}" for c in cab),
    ]
    for v in VARIAVEIS:
        pres = resultados[0]["presenca"][v] * 100
        cel = "".join(f"{r['coef'][v]['efeito']:>+15.2f}{estrelas(r['coef'][v]['p_efeito']):<5}" for r in resultados)
        linhas.append(f"{v:14}{pres:>11.1f}%" + cel)
    linhas += ["",
               f"{'manchetes no treino':26}" + "".join(f"{r['n_treino']:>20}" for r in resultados),
               f"{'pseudo R² (treino)':26}" + "".join(f"{r['pseudo_r2']:>20.4f}" for r in resultados),
               f"{'AUC no teste (0,5 = moeda)':26}" + "".join(f"{r['auc_teste']:>20.3f}" for r in resultados)]
    return "\n".join(linhas)


def para_pagina(resultados: list[dict]) -> dict:
    """
    Tudo o que a página precisa para refazer a conta no navegador: o léxico
    (as mesmas expressões regulares), os tipos de notícia e os coeficientes.
    Não há servidor: a nota de uma manchete digitada sai de uma soma e de uma
    função logística, como no Python.
    """
    from .leitor import LEXICO, _INTENSIDADE_GRAU
    from .plutchik import FAMILIAS

    termos = {}
    for f in FAMILIAS:
        for grau, termo in enumerate(f["graus"]):
            termos[termo] = [f["id"], grau]
    return {
        "lexico": [[padrao, termo] for padrao, termo in LEXICO],
        "termos": termos,
        "intensidades": list(_INTENSIDADE_GRAU),
        "tipos": TIPOS,
        "narra_preco": NARRA_PRECO.pattern,
        "variaveis": VARIAVEIS,
        "treino": list(resultados[0]["treino"]),
        "teste": resultados[0]["teste"],
        "modelos": [{
            "alvo": r["alvo"], "limpo": r["sem_narrativas"],
            "constante": r["constante"], "n_treino": r["n_treino"], "n_teste": r["n_teste"],
            "pseudo_r2": r["pseudo_r2"], "auc_teste": r["auc_teste"], "presenca": r["presenca"],
            "coef": {v: {k: c[k] for k in ("b", "efeito", "p_efeito")} for v, c in r["coef"].items()},
        } for r in resultados],
    }


MODELOS_PADRAO = (("seguinte", True), ("mesmo", True), ("mesmo", False))


def todos_pequenos(con, empresas, treino=(2021, 2024), teste=2025) -> list[dict]:
    return [logit_pequeno(con, empresas, alvo, limpo, treino, teste) for alvo, limpo in MODELOS_PADRAO]
