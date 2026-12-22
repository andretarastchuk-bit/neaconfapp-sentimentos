"""
Pulso B3, pela linha de comando.

    python -m pulso_b3 empresas                 confere as empresas no cadastro da CVM
    python -m pulso_b3 coletar                  CVM + manchetes de 2025
    python -m pulso_b3 analisar --estimar       quantas chamadas e quanto custa, sem gastar
    python -m pulso_b3 analisar                 lê o que falta (o que já foi lido não paga de novo)
    python -m pulso_b3 guardar                  grava a leitura do Claude em resultados/, fora do banco
    python -m pulso_b3 restaurar                refaz o banco a partir de resultados/, sem coletar de novo
    python -m pulso_b3 precos                   cotações ajustadas + Ibovespa (Yahoo)
    python -m pulso_b3 evento                   notícia boa vira alta? (estudo de evento, no terminal)
    python -m pulso_b3 painel                   gera painel.html, um arquivo só
    python -m pulso_b3 site                     o mesmo painel em site/index.html, para o Cloudflare Pages
    python -m pulso_b3 logit                    logit pequeno: 8 emoções + 3 tipos de notícia, com erro padrão
    python -m pulso_b3 aprender                 logit de palavras: treina em 2021-23, valida em 2024, testa em 2025
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from . import agregacao, banco, coleta_cvm, coleta_noticias, evento, leitor as leitores, manual, painel, precos, restaura

RAIZ = Path(__file__).resolve().parent.parent
PADRAO_BANCO = RAIZ / "dados" / "pulso_b3.db"
PADRAO_CACHE = RAIZ / "dados" / "cache"


def carrega_empresas(caminho: Path, com_reservas: bool, filtro: str | None):
    cfg = json.loads(Path(caminho).read_text(encoding="utf-8"))
    lista = cfg["empresas"] + (cfg.get("reservas", []) if com_reservas else [])
    if filtro:
        pedidos = {t.strip().upper() for t in filtro.split(",")}
        lista = [e for e in lista if e["ticker"] in pedidos]
        if not lista:
            sys.exit(f"nenhuma empresa com os tickers {sorted(pedidos)}")
    return lista


def cmd_empresas(a, empresas):
    zip_path = coleta_cvm.baixa_ipe(a.ano, Path(a.cache))
    vistos: dict = {}
    for l in coleta_cvm.le_ipe(zip_path):
        vistos.setdefault(l["CNPJ_Companhia"], [l["Nome_Companhia"], 0])
        vistos[l["CNPJ_Companhia"]][1] += 1
    for e in empresas:
        nome, n = vistos.get(e["cnpj"], ["NÃO ENCONTRADA no IPE da CVM", 0])
        print(f"{e['ticker']:7} {e['cnpj']}  {nome}  ({n} documentos em {a.ano})")


def cmd_coletar(a, empresas):
    con = banco.abre(a.banco)
    fontes = set(a.fontes.split(","))
    if "cvm" in fontes:
        print(f"CVM, documentos de {a.ano}:")
        print("  ", coleta_cvm.coleta(con, empresas, a.ano, Path(a.cache)))
    if "noticias" in fontes:
        print(f"Manchetes de {a.ano}:")
        print("  ", coleta_noticias.coleta(con, empresas, a.ano, dividir=a.completo))


def _lotes(docs, tamanho_noticias):
    """Documento da CVM vai sozinho. Manchetes vão em grupo, por empresa."""
    noticias = [d for d in docs if d["fonte"] == "noticia"]
    for d in docs:
        if d["fonte"] != "noticia":
            yield [d]
    por_ticker: dict = {}
    for d in noticias:
        por_ticker.setdefault(d["ticker"], []).append(d)
    for grupo in por_ticker.values():
        for i in range(0, len(grupo), tamanho_noticias):
            yield grupo[i:i + tamanho_noticias]


def cmd_analisar(a, empresas):
    con = banco.abre(a.banco)
    tickers = [e["ticker"] for e in empresas]
    nomes = {e["ticker"]: e["nome"] for e in empresas}

    if a.estimar:
        # Sem construir o leitor: estimar não pode exigir chave.
        leitor_id = {"claude": f"claude:{a.modelo or 'claude-opus-5-5'}",
                     "groq": f"groq:{a.modelo or 'openai/gpt-oss-120b'}", "lexico": leitores.ID_LEXICO}[a.provedor]
        docs = banco.pendentes(con, leitor_id, tickers, a.limite)
        lote = {"claude": leitores.LeitorClaude.lote_noticias, "groq": leitores.LeitorGroq.lote_noticias,
                "lexico": 10**6}[a.provedor]
        chamadas = sum(1 for _ in _lotes(docs, lote))
        caracteres = sum(len(d["texto"]) for d in docs)
        entrada = caracteres / 3.5 + chamadas * 300
        saida = len(docs) * 180 + chamadas * 600  # leitura + raciocínio curto em esforço baixo
        print(f"leitor {leitor_id}: {len(docs)} documentos pendentes em {chamadas} chamadas")
        print(f"  ~{entrada / 1e6:.2f} M tokens de entrada, ~{saida / 1e6:.2f} M de saída (estimativa grosseira)")
        if a.provedor == "claude" and (a.modelo or "claude-opus-5-5") == "claude-opus-5-5":
            print(f"  ~US$ {entrada / 1e6 * 4 + saida / 1e6 * 20:.2f} no Claude Opus 5.5 (US$ 4 / US$ 20 por milhão)")
        return

    leitor = leitores.cria(a.provedor, a.modelo, a.esforco, not a.sem_fallback)
    docs = banco.pendentes(con, leitor.id, tickers, a.limite)
    print(f"leitor {leitor.id}: {len(docs)} documentos pendentes")
    feitos = falhas = 0
    for lote in _lotes(docs, leitor.lote_noticias):
        try:
            leituras = leitor.le(lote, nomes)
        except Exception as e:
            falhas += len(lote)
            print(f"  falhou ({lote[0]['ticker']} {lote[0]['data']}, {len(lote)} doc.): {e}")
            continue
        for doc_id, (leitura, bruto) in leituras.items():
            banco.guarda_analise(con, doc_id, leitor.id, leitura, bruto)
            feitos += 1
        faltaram = len(lote) - len(leituras)
        falhas += faltaram
        print(f"  {lote[0]['ticker']} {lote[0]['data']} {lote[0]['categoria']}: {len(leituras)} lido(s)"
              + (f", {faltaram} sem resposta (ficam pendentes)" if faltaram else ""))
        if a.pausa:
            time.sleep(a.pausa)
    print(f"pronto: {feitos} lidos, {falhas} pendentes. Rodar de novo retoma de onde parou.")


def _leitor(con, pedido):
    if pedido:
        return pedido
    r = con.execute("SELECT leitor, COUNT(*) n FROM analises GROUP BY leitor ORDER BY n DESC").fetchone()
    if not r:
        sys.exit("nenhuma análise no banco ainda: rode `analisar` primeiro")
    return r["leitor"]


def _estudo(con, a, empresas, leitor_id):
    return evento.estuda(con, leitor_id, empresas, limiar=a.limiar, corte_hora=a.corte,
                         estimacao=(f"{a.ano - 1}-01-01", f"{a.ano - 1}-12-31"),
                         periodo=(f"{a.ano}-01-01", f"{a.ano}-12-31"))


def cmd_precos(a, empresas):
    con = banco.abre(a.banco)
    print("cotações ajustadas (Yahoo Finance):")
    # Sempre a série inteira de uma vez: o ajuste por proventos muda o passado a
    # cada provento novo, e a coleta substitui o que havia (antes, rodar com
    # --ano 2021 apagava 2025).
    hoje = time.strftime("%Y-%m-%d")
    precos.coleta(con, [e["ticker"] for e in empresas], f"{min(a.ano - 1, 2020)}-01-01", hoje)


def cmd_restaurar(a, empresas):
    print("banco refeito a partir de resultados/:")
    restaura.restaura(banco.abre(a.banco), Path(a.de))
    print("agora rode `precos` para baixar as cotações")


def cmd_guardar(a, empresas):
    n = restaura.guarda(banco.abre(a.banco), Path(a.em), a.leitor)
    print(f"{n} leituras de {a.leitor} gravadas em {a.em}")


def cmd_aprender(a, empresas):
    from . import aprende
    con = banco.abre(a.banco)
    treino = tuple(int(x) for x in a.treino.split("-"))
    pasta = RAIZ / "dados" / "aprende"
    for alvo in ("seguinte", "mesmo"):
        for limpo in (False, True):
            res = aprende.treina(empresas, con, treino, a.validacao, a.teste, sem_narrativas=limpo, alvo=alvo)
            print(aprende.relatorio(res))
            print()
            aprende.grava(res, pasta, aprende.manchetes(con, empresas) if alvo == "seguinte" and not limpo else None)
    print(f"pesos e CSVs em {pasta}")


def cmd_logit(a, empresas):
    from . import aprende
    con = banco.abre(a.banco)
    treino = tuple(int(x) for x in a.treino.split("-"))
    res = aprende.todos_pequenos(con, empresas, treino, a.teste)
    print(aprende.relatorio_pequeno(res))
    pasta = RAIZ / "dados" / "aprende"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "logit_pequeno.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


def cmd_evento(a, empresas):
    con = banco.abre(a.banco)
    leitor_id = _leitor(con, a.leitor)
    r = _estudo(con, a, empresas, leitor_id)
    if not r:
        sys.exit("sem cotações no banco: rode `precos` primeiro")
    pct = lambda x: "   —  " if x is None else f"{x * 100:+6.2f}"
    print(f"leitor {leitor_id} · limiar ±{a.limiar} · retorno anormal pelo modelo de mercado de {a.ano - 1}")
    print(f"manchetes que narram o preço (fora da variante limpa): {r['manchetes_que_narram_preco']}")
    for var in r["variantes"].values():
        g = var["grupos"]
        print(f"\n{var['nome']}: {var['n_eventos']} empresa-dias "
              f"(bons {g['bom']['n']}, neutros {g['neutro']['n']}, ruins {g['ruim']['n']})")
        print(f"  {'janela':<18}{'bom %':>8}{'ruim %':>8}{'bom−ruim':>10}{'t':>7}")
        for j in var["janelas"]:
            d = j["dif"]
            t = "   —" if d["t"] is None else f"{d['t']:+7.2f}"
            print(f"  {j['nome']:<18}{pct(j['bom']['m']):>8}{pct(j['ruim']['m']):>8}{pct(d['m']):>10}{t}")


def cmd_exportar(a, empresas):
    con = banco.abre(a.banco)
    print(manual.exporta(con, a.leitor, Path(a.mapa), a.fonte, a.tamanho, [e["ticker"] for e in empresas]))


def cmd_importar(a, empresas):
    con = banco.abre(a.banco)
    texto = sys.stdin.read() if a.arquivo == "-" else Path(a.arquivo).read_text(encoding="utf-8")
    print(manual.importa(con, Path(a.mapa), texto))


def cmd_painel(a, empresas):
    con = banco.abre(a.banco)
    leitor_id = _leitor(con, a.leitor)
    dados = agregacao.monta(con, leitor_id, empresas, f"{a.ano}")
    dados["evento"] = _estudo(con, a, empresas, leitor_id)
    dados["logit"] = _logit_para_pagina(con, a, empresas)
    if a.comando == "site":  # o site já publicado tem as duas seções: não troque por um sem elas sem querer
        faltam = [n for n in ("evento", "logit") if not dados[n]]
        if faltam and not a.incompleto:
            sys.exit(f"o site sairia sem: {', '.join(faltam)}. Rode `precos` e `analisar --provedor lexico`, "
                     "ou passe --incompleto para publicar assim mesmo")
    destino = Path(a.saida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(painel.gera(dados), encoding="utf-8")
    print(f"painel de {leitor_id} gravado em {destino}")


def _logit_para_pagina(con, a, empresas):
    """O logit pequeno, se houver anos anteriores lidos pelo léxico; senão o painel segue sem ele."""
    from . import aprende
    treino = (a.ano - 4, a.ano - 1)
    try:
        return aprende.para_pagina(aprende.todos_pequenos(con, empresas, treino, a.ano))
    except Exception as erro:  # faltam anos, falta o léxico, falta o statsmodels
        print(f"AVISO: painel sem o logit ({type(erro).__name__}: {erro})", file=sys.stderr)
        return None


def cmd_site(a, empresas):
    """O painel como index.html de uma pasta, pronta para o Cloudflare Pages."""
    a.saida = str(Path(a.pasta) / "index.html")
    cmd_painel(a, empresas)
    (Path(a.pasta) / "_headers").write_text(
        "/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n"
        "  Content-Security-Policy: default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
        "img-src data:; base-uri 'none'; form-action 'none'\n", encoding="utf-8")
    print(f"pasta {a.pasta} pronta: suba no Cloudflare Pages (veja o README)")


def main(argv=None):
    p = argparse.ArgumentParser(prog="pulso_b3", description="Sentimento das maiores da B3 na roda de Plutchik")
    p.add_argument("--banco", default=str(PADRAO_BANCO))
    p.add_argument("--cache", default=str(PADRAO_CACHE))
    p.add_argument("--config", default=str(RAIZ / "empresas.json"))
    p.add_argument("--ano", type=int, default=2025)
    p.add_argument("--empresas", help="tickers separados por vírgula (padrão: as dez)")
    p.add_argument("--com-reservas", action="store_true", help="inclui as empresas de reserva")
    sub = p.add_subparsers(dest="comando", required=True)

    sub.add_parser("empresas")
    c = sub.add_parser("coletar")
    c.add_argument("--fontes", default="cvm,noticias")
    c.add_argument("--completo", action="store_true",
                   help="divide o mês quando a busca de manchetes bate no teto de 100 (mais lento, mais manchetes para ler)")

    an = sub.add_parser("analisar")
    an.add_argument("--provedor", choices=["claude", "groq", "lexico"], default="claude")
    an.add_argument("--modelo")
    an.add_argument("--esforco", default="low", choices=["low", "medium", "high"])
    an.add_argument("--sem-fallback", action="store_true", help="não pede o modelo de reserva em caso de recusa")
    an.add_argument("--limite", type=int)
    an.add_argument("--pausa", type=float, default=0.0)
    an.add_argument("--estimar", action="store_true")

    sub.add_parser("precos")

    gu = sub.add_parser("guardar", help="grava a leitura do banco num CSV de resultados/, para `restaurar` refazer")
    gu.add_argument("--leitor", default=restaura.LEITOR_SESSAO)
    gu.add_argument("--em", default=str(RAIZ / "resultados"))
    rs = sub.add_parser("restaurar", help="refaz o banco a partir dos CSVs de resultados/, sem coletar nem pagar")
    rs.add_argument("--de", default=str(RAIZ / "resultados"))

    ex = sub.add_parser("exportar", help="próximo lote para leitura fora da API")
    im = sub.add_parser("importar", help="grava a leitura de um lote exportado")
    for x in (ex, im):
        x.add_argument("--mapa", default=str(RAIZ / "dados" / "manual" / "lote.json"))
    ex.add_argument("--leitor", default="claude:sessao")
    ex.add_argument("--fonte", choices=["noticia", "cvm"], default="noticia")
    ex.add_argument("--tamanho", type=int, default=250)
    im.add_argument("arquivo", nargs="?", default="-")

    ap = sub.add_parser("aprender", help="logit de palavras treinado em anos antigos, testado no último")
    ap.add_argument("--treino", default="2021-2023", help="anos de treino, p.ex. 2021-2023")
    ap.add_argument("--validacao", type=int, default=2024)
    ap.add_argument("--teste", type=int, default=2025)

    lp = sub.add_parser("logit", help="logit pequeno: 8 emoções do léxico + 3 tipos de notícia, com erro padrão")
    lp.add_argument("--treino", default="2021-2024")
    lp.add_argument("--teste", type=int, default=2025)

    ev = sub.add_parser("evento")
    pa = sub.add_parser("painel")
    for x in (ev, pa):
        x.add_argument("--leitor", help="p.ex. claude:claude-opus-5-5 (padrão: o que mais leu)")
        x.add_argument("--limiar", type=float, default=0.15, help="saldo de humor do dia para contar como bom ou ruim")
        x.add_argument("--corte", type=int, default=17, help="manchete a partir desta hora (Brasília) vale para o pregão seguinte")
    pa.add_argument("--saida", default="painel.html")
    si = sub.add_parser("site", help="gera site/index.html para o Cloudflare Pages")
    si.add_argument("--leitor", help="padrão: o que mais leu")
    si.add_argument("--limiar", type=float, default=0.15)
    si.add_argument("--corte", type=int, default=17)
    si.add_argument("--incompleto", action="store_true", help="grava mesmo sem o estudo de evento ou o logit")
    si.add_argument("--pasta", default=str(RAIZ / "site"))

    a = p.parse_args(argv)
    empresas = carrega_empresas(Path(a.config), a.com_reservas, a.empresas)
    {"empresas": cmd_empresas, "coletar": cmd_coletar, "analisar": cmd_analisar,
     "precos": cmd_precos, "restaurar": cmd_restaurar, "guardar": cmd_guardar, "exportar": cmd_exportar, "importar": cmd_importar, "evento": cmd_evento, "painel": cmd_painel,
     "aprender": cmd_aprender, "logit": cmd_logit, "site": cmd_site}[a.comando](a, empresas)


if __name__ == "__main__":
    main()
