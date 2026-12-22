"""Testes das partes determinísticas. Nenhum chama rede nem modelo."""

import csv
import json
import random
import shutil
import subprocess
import tempfile
import unittest
import unittest.mock
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from pulso_b3 import agregacao, banco, coleta_cvm, coleta_noticias, evento, leitor, manual, painel, plutchik, restaura


class Plutchik(unittest.TestCase):
    def test_vinte_e_quatro_termos(self):
        self.assertEqual(len(plutchik.VOCABULARIO), 24)
        self.assertEqual(len(set(plutchik.VOCABULARIO)), 24)

    def test_localiza_tolera_acento_e_caixa(self):
        fam, grau = plutchik.localiza("APREENSAO")
        self.assertEqual((fam["id"], grau), ("medo", 0))
        self.assertIsNone(plutchik.localiza("saudade"))

    def test_agrupa_fica_com_o_mais_forte(self):
        g = plutchik.agrupa([{"termo": "apreensão", "intensidade": 0.3}, {"termo": "terror", "intensidade": 0.9},
                             {"termo": "saudade", "intensidade": 1.0}])
        self.assertEqual(list(g), ["medo"])
        self.assertEqual(g["medo"]["termo"], "terror")

    def test_diade_precisa_das_duas_acima_do_meio(self):
        v = plutchik.vetor(plutchik.agrupa([{"termo": "alegria", "intensidade": 0.6},
                                            {"termo": "confiança", "intensidade": 0.7}]))
        self.assertEqual(plutchik.diade(v)["nome"], "amor")
        v["confianca"] = 0.4
        self.assertIsNone(plutchik.diade(v))

    def test_humor_ignora_surpresa_e_antecipacao(self):
        v = {f: 0.0 for f in plutchik.IDS}
        v.update(surpresa=0.9, antecipacao=0.9)
        self.assertEqual(plutchik.humor(v), 0.0)
        v.update(confianca=0.8, medo=0.2)
        self.assertAlmostEqual(plutchik.humor(v), 0.3)


class Validacao(unittest.TestCase):
    def test_descarta_prende_ordena_corta(self):
        bruto = {"protocolar": False, "resumo": "x" * 500, "sentimentos": [
            {"termo": "otimismo", "intensidade": 0.9, "porque": "fora da lista"},
            {"termo": "Confianca", "intensidade": 1.7, "porque": "acima de 1"},
            {"termo": "medo", "intensidade": "nada"},
        ] + [{"termo": t, "intensidade": 0.1 + i / 100} for i, t in enumerate(plutchik.VOCABULARIO[:10])]}
        v = leitor.valida(bruto)
        self.assertEqual(len(v["sentimentos"]), 8)
        self.assertEqual(v["sentimentos"][0], {"termo": "confiança", "intensidade": 1.0, "porque": "acima de 1"})
        self.assertIn("otimismo", v["descartados"])
        self.assertIn("medo", v["descartados"])
        self.assertEqual(len(v["resumo"]), 300)

    def test_protocolar_sai_sem_sentimentos(self):
        v = leitor.valida({"protocolar": True, "resumo": "", "sentimentos": [{"termo": "medo", "intensidade": 0.5}]})
        self.assertEqual(v["sentimentos"], [])

    def test_lote_ignora_id_estranho_e_deixa_faltante_pendente(self):
        docs = [{"id": "a"}, {"id": "b"}]
        saida = leitor._separa_lote({"leituras": [
            {"id": "a", "protocolar": False, "resumo": "", "sentimentos": [{"termo": "medo", "intensidade": 0.5}]},
            {"id": "intruso", "protocolar": True, "resumo": "", "sentimentos": []}]}, docs)
        self.assertEqual(list(saida), ["a"])

    def test_esquema_so_aceita_o_vocabulario(self):
        enum = leitor.ESQUEMA_UM["properties"]["sentimentos"]["items"]["properties"]["termo"]["enum"]
        self.assertEqual(enum, plutchik.VOCABULARIO)

    def test_prompt_lista_todos_os_termos(self):
        for t in plutchik.VOCABULARIO:
            self.assertIn(t, leitor.SISTEMA)


def doc(i, ticker="VALE3", fonte="cvm", data="2025-03-10", texto="texto"):
    return {"id": f"d{i}", "ticker": ticker, "fonte": fonte, "categoria": "Fato Relevante" if fonte == "cvm" else "Notícia",
            "titulo": f"título {i}", "data": data, "url": "https://exemplo", "veiculo": "CVM/RAD", "texto": texto}


class BancoEAgregacao(unittest.TestCase):
    def setUp(self):
        self.con = banco.abre(":memory:")
        with self.con:
            banco.guarda_documento(self.con, doc(1, texto="Vale anuncia recompra de ações"))
            banco.guarda_documento(self.con, doc(2, data="2025-04-02", texto="Convocação de assembleia"))
            banco.guarda_documento(self.con, doc(3, fonte="noticia", data="2025-04-20", texto="Vale despenca com risco"))
            banco.guarda_documento(self.con, {**doc(4), "texto": None, "erro": "falhou"})

    def test_banco_antes_do_modelo(self):
        self.assertFalse(banco.guarda_documento(self.con, doc(1)))  # repetido não entra
        self.assertEqual(len(banco.pendentes(self.con, "x")), 3)     # sem texto não vai ao modelo
        banco.guarda_analise(self.con, "d1", "x", leitor.valida({"protocolar": True, "resumo": "", "sentimentos": []}), {})
        self.assertEqual(len(banco.pendentes(self.con, "x")), 2)     # lido não paga de novo
        self.assertEqual(len(banco.pendentes(self.con, "y")), 3)     # outro leitor lê de novo

    def test_leitura_na_conversa_ida_e_volta(self):
        with tempfile.TemporaryDirectory() as pasta:
            mapa = Path(pasta) / "lote.json"
            texto = manual.exporta(self.con, "claude:sessao", mapa, "cvm", 10)
            self.assertIn("1 [2025-03-10]", texto)
            r = manual.importa(self.con, mapa, "1 alegria=.45 inventado=.9 | recompra\n2 P\n9 P\nlixo")
        self.assertEqual(r["gravados"], 2)
        self.assertEqual(r["linhas_invalidas"], ["9 P"])      # número fora do lote
        self.assertEqual(r["termos_descartados"], 1)          # fora da lista fechada não entra
        termos = [s["termo"] for s in self.con.execute("SELECT termo FROM sentimentos WHERE doc_id = 'd1'")]
        self.assertEqual(termos, ["alegria"])
        self.assertEqual(len(banco.pendentes(self.con, "claude:sessao")), 1)  # só a manchete

    def test_linha_com_erro_de_digitacao_volta_no_proximo_lote(self):
        with tempfile.TemporaryDirectory() as pasta:
            mapa = Path(pasta) / "lote.json"
            manual.exporta(self.con, "claude:sessao", mapa, "cvm", 10)
            r = manual.importa(self.con, mapa, "1 alegira=.45\n2 P")
        self.assertEqual((r["gravados"], r["linhas_invalidas"]), (1, ["1 alegira=.45"]))
        self.assertIn("d1", [d["id"] for d in banco.pendentes(self.con, "claude:sessao")])

    def test_painel_de_um_ano_nao_mistura_outros(self):
        """O banco guarda 2021-2024 para o logit; isso não é documento de 2025 por ler."""
        banco.guarda_documento(self.con, doc(50, fonte="noticia", data="2023-05-02"))
        banco.guarda_documento(self.con, doc(51, fonte="noticia", data="2023-05-03"))
        for i in ("d3", "d50"):
            banco.guarda_analise(self.con, i, "x", leitor.valida(
                {"protocolar": False, "sentimentos": [{"termo": "medo", "intensidade": 0.5}]}), {})
        dados = agregacao.monta(self.con, "x", [{"ticker": "VALE3", "nome": "Vale"}], "2025")
        self.assertEqual(dados["cobertura"]["noticia"], {"total": 1, "falhas": 0, "lidos": 1})
        self.assertEqual(dados["empresas"][0]["fontes"]["noticia"]["n"], 1)
        self.assertEqual([m["mes"] for m in dados["empresas"][0]["mensal"]["noticia"]], ["2025-04"])

    def test_agregacao_e_painel(self):
        lx = leitor.LeitorLexico()
        docs = banco.pendentes(self.con, lx.id)
        for doc_id, (leitura, bruto) in lx.le(docs, {"VALE3": "Vale"}).items():
            banco.guarda_analise(self.con, doc_id, lx.id, leitura, bruto)
        dados = agregacao.monta(self.con, lx.id, [{"ticker": "VALE3", "nome": "Vale"}], "2025")
        vale = dados["empresas"][0]
        self.assertEqual(vale["fontes"]["todas"]["n_prot"], 1)       # a convocação
        self.assertEqual(vale["fontes"]["cvm"]["dominante"], "confianca")
        self.assertLess(vale["fontes"]["noticia"]["humor"], 0)
        self.assertEqual(dados["cobertura"]["cvm"]["falhas"], 1)
        html = painel.gera(dados)
        embutido = json.loads(html.split('type="application/json">')[1].split("</script>")[0])
        self.assertEqual(embutido["leitor"], leitor.ID_LEXICO)

    def test_json_com_fechamento_de_script_nao_quebra_a_pagina(self):
        html = painel.gera({"x": "</script><b>"})
        bloco = html.split('type="application/json">')[1].split("</script>")[0]
        self.assertEqual(json.loads(bloco), {"x": "</script><b>"})


class Coleta(unittest.TestCase):
    def linha(self, **k):
        base = {"CNPJ_Companhia": "33.592.510/0001-54", "Categoria": "Fato Relevante", "Tipo": "", "Data_Entrega": "2025-05-01",
                "Protocolo_Entrega": "P1", "Versao": "1", "Assunto": "a", "Link_Download": "u"}
        return {**base, **k}

    def test_selecao_cvm(self):
        linhas = [
            self.linha(),
            self.linha(Versao="2", Assunto="reapresentado"),
            self.linha(Protocolo_Entrega="P2", Categoria="Assembleia"),
            self.linha(Protocolo_Entrega="P3", Categoria="Comunicado ao Mercado", Tipo="Apresentações a analistas/agentes do mercado"),
            self.linha(Protocolo_Entrega="P4", Categoria="Dados Econômico-Financeiros", Tipo="Press-release"),
            self.linha(Protocolo_Entrega="P5", Categoria="Dados Econômico-Financeiros", Tipo="Demonstrações Financeiras Anuais Completas"),
            self.linha(Protocolo_Entrega="P6", Data_Entrega="2024-12-30"),
            self.linha(Protocolo_Entrega="P7", CNPJ_Companhia="outra"),
        ]
        sel = coleta_cvm.selecionados(linhas, {"33.592.510/0001-54": "VALE3"}, "2025-01-01", "2025-12-31")
        self.assertEqual(sorted(s["Protocolo_Entrega"] for s in sel), ["P1", "P4"])
        self.assertEqual(next(s for s in sel if s["Protocolo_Entrega"] == "P1")["Assunto"], "reapresentado")

    def test_mes_cheio_e_dividido_ate_caber(self):
        """Google falso com 8 manchetes por dia: um mês passa de 100, e nenhuma pode sumir."""
        def falsa(_, inicio, fim):
            dias = [inicio + timedelta(days=i) for i in range((fim - inicio).days)]
            return [{"guid": f"{d}-{n}"} for d in dias for n in range(8)][:coleta_noticias.TETO_RSS]

        with unittest.mock.patch.object(coleta_noticias, "busca", falsa):
            itens, no_teto = coleta_noticias.busca_tudo({}, *coleta_noticias.limites_do_mes(2025, 12), pausa=0)
        self.assertEqual((len(itens), no_teto), (31 * 8, False))

    def test_manchete_precisa_citar_a_empresa(self):
        vale = {"ticker": "VALE3", "nome": "Vale", "busca": "Vale"}
        self.assertTrue(coleta_noticias.menciona(vale, "Vale (VALE3) sobe 3%"))
        self.assertTrue(coleta_noticias.menciona(vale, "VALE3 lidera altas"))
        self.assertFalse(coleta_noticias.menciona(vale, "Por que vale a pena investir em bancos"))



def pregoes(inicio, fim):
    d, out = date.fromisoformat(inicio), []
    while d <= date.fromisoformat(fim):
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


class EstudoDeEvento(unittest.TestCase):
    """Mercado sintético em que notícia boa rende +2% anormal no dia e ruim, -2%."""

    def setUp(self):
        rnd = random.Random(7)
        self.con = banco.abre(":memory:")
        dias = pregoes("2024-01-01", "2026-02-27")
        ibov, acao = 100.0, 50.0
        choques = {}
        self.bons, self.ruins = dias[300:480:12], dias[306:480:12]   # 2025, longe das bordas
        for d in self.bons:
            choques[d] = 0.02
        for d in self.ruins:
            choques[d] = -0.02
        linhas = []
        for d in dias:
            rm = rnd.gauss(0.0004, 0.01)
            ibov *= 1 + rm
            acao *= 1 + 0.0001 + 1.3 * rm + rnd.gauss(0, 0.004) + choques.get(d, 0)
            linhas += [("IBOV", d, ibov, ibov), ("VALE3", d, acao, acao)]
        with self.con:
            self.con.executemany("INSERT INTO precos VALUES (?, ?, ?, ?)", linhas)
        for i, d in enumerate(self.bons + self.ruins):
            bom = d in self.bons
            # manchete às 13h de Brasília (16h UTC): conta no próprio dia
            banco.guarda_documento(self.con, {**doc(100 + i, fonte="noticia", data=d,
                                   texto="Vale anuncia acordo" if bom else "Vale sob investigação"),
                                   "titulo": "Vale anuncia acordo" if bom else "Vale sob investigação",
                                   "publicado_em": f"{d}T16:00Z"})
            termo = "alegria" if bom else "medo"
            banco.guarda_analise(self.con, f"d{100 + i}", "t",
                                 leitor.valida({"protocolar": False, "resumo": "",
                                                "sentimentos": [{"termo": termo, "intensidade": 0.8, "porque": ""}]}), {})

    def test_encontra_o_efeito_no_dia_e_nao_antes(self):
        r = evento.estuda(self.con, "t", [{"ticker": "VALE3", "nome": "Vale"}])
        self.assertAlmostEqual(r["variantes"]["noticia"]["empresas"][0]["beta"], 1.3, delta=0.1)
        j = {x["id"]: x for x in r["variantes"]["noticia"]["janelas"]}
        self.assertEqual(j["dia"]["bom"]["n"], len(self.bons))
        self.assertAlmostEqual(j["dia"]["bom"]["m"], 0.02, delta=0.004)
        self.assertAlmostEqual(j["dia"]["ruim"]["m"], -0.02, delta=0.004)
        self.assertGreater(j["dia"]["dif"]["t"], 5)
        self.assertLess(abs(j["antes"]["dif"]["m"]), 0.02)       # nada de efeito antes
        caminho = r["variantes"]["noticia"]["grupos"]["bom"]["car"]
        self.assertEqual(len(caminho), 26)

    def test_manchete_noturna_vale_para_o_pregao_seguinte(self):
        cal = pregoes("2025-03-03", "2025-03-14")
        noite = {"data": "2025-03-07", "publicado_em": "2025-03-07T21:30Z"}   # sexta, 18h30 em Brasília
        tarde = {"data": "2025-03-07", "publicado_em": "2025-03-07T18:00Z"}   # sexta, 15h
        sabado = {"data": "2025-03-08", "publicado_em": None}
        self.assertEqual(evento.dia_do_evento(noite, cal, 17), "2025-03-10")
        self.assertEqual(evento.dia_do_evento(tarde, cal, 17), "2025-03-07")
        self.assertEqual(evento.dia_do_evento(sabado, cal, 17), "2025-03-10")

    def test_reconhece_manchete_que_narra_o_preco(self):
        narra = ["Ações da Vale disparam 5%", "Ibovespa fecha em alta puxado por bancos", "Petrobras cai após balanço"]
        nao = ["Vale anuncia acordo de reparação", "Itaú lucra R$ 11 bi no trimestre", "Ambev troca presidente"]
        for t in narra:
            self.assertTrue(evento.NARRA_PRECO.search(plutchik.normaliza(t)), t)
        for t in nao:
            self.assertFalse(evento.NARRA_PRECO.search(plutchik.normaliza(t)), t)

    def test_painel_leva_o_estudo(self):
        dados = agregacao.monta(self.con, "t", [{"ticker": "VALE3", "nome": "Vale"}], "2025")
        dados["evento"] = evento.estuda(self.con, "t", [{"ticker": "VALE3", "nome": "Vale"}])
        html = painel.gera(dados)
        self.assertIn('id="sec-evento"', html)
        embutido = json.loads(html.split('type="application/json">')[1].split("</script>")[0])
        self.assertIn("noticia_limpa", embutido["evento"]["variantes"])


class ErroAgrupado(unittest.TestCase):
    """O erro padrão feito à mão tem que ser o da regressão com erro agrupado por data."""

    def test_bate_com_o_statsmodels(self):
        try:
            import numpy as np
            import statsmodels.api as sm
        except ImportError:
            self.skipTest("sem statsmodels")
        rnd = random.Random(3)
        a, b, y, x, g = defaultdict(list), defaultdict(list), [], [], []
        for d in range(60):
            choque = rnd.gauss(0, 1)  # o que todas as empresas têm em comum no dia
            for _ in range(rnd.randint(1, 6)):
                bom = rnd.random() < 0.5
                v = choque + rnd.gauss(0, 0.5) + (0.3 if bom else 0)
                (a if bom else b)[d].append(v)
                y.append(v); x.append(float(bom)); g.append(d)
        r = sm.OLS(np.array(y), sm.add_constant(np.array(x))).fit()
        # a correção do statsmodels tem um fator a mais, (n-1)/(n-k), que aqui não usamos
        n = len(y)
        ep = r.get_robustcov_results("cluster", groups=np.array(g)).bse[1] / ((n - 1) / (n - 2)) ** 0.5
        dif = evento.diferenca(a, b)
        self.assertAlmostEqual(dif["m"], r.params[1])
        self.assertAlmostEqual(dif["ep"], ep)

    def test_empresas_iguais_no_mesmo_dia_nao_viram_amostra_maior(self):
        uma = {d: [v] for d, v in enumerate([1.0, 2.0, 4.0])}
        dez = {d: v * 10 for d, v in uma.items()}
        self.assertAlmostEqual(evento.media_agrupada(uma)["ep"], evento.media_agrupada(dez)["ep"])

    def test_uma_data_so_nao_tem_erro_padrao(self):
        self.assertIsNone(evento.media_agrupada({1: [1.0, 2.0]})["ep"])
        self.assertEqual(evento.diferenca({1: [1.0]}, {2: [3.0], 3: [2.0]})["t"], None)


class Lexico(unittest.TestCase):
    def familias(self, titulo):
        lx = leitor.LeitorLexico()
        leitura, _ = lx.le([{"id": "a", "texto": titulo}], {})["a"]
        return {plutchik.localiza(s["termo"])[0]["id"] for s in leitura["sentimentos"]}

    def test_nome_proprio_nao_vira_emocao(self):
        for titulo in ("Caixa e Banco do Brasil abrem agências", "Caio assume diretoria", "Ambev lança cerveja caipira",
                       "Vale: obra em Altamira", "Fundo soberano compra fatia", "Ambev vende no atacado e no atacarejo",
                       "Ação de solidariedade do Bradesco", "Esperança para os devedores"):
            self.assertEqual(self.familias(titulo), set(), titulo)

    def test_as_flexoes_continuam_valendo(self):
        for titulo, familia in [("Lucro caiu", "tristeza"), ("Ações caíram", "tristeza"), ("Vendas em queda", "tristeza"),
                                ("Ação em alta", "alegria"), ("Papéis avançam", "alegria"), ("Banco sólido", "confianca"),
                                ("Sindicatos denunciam", "raiva"), ("Banco deverá pagar", "antecipacao"),
                                ("Resultado esperado", "antecipacao"), ("Papéis desabaram", "tristeza")]:
            self.assertIn(familia, self.familias(titulo), titulo)


class Restaura(unittest.TestCase):
    def test_banco_refeito_dos_csvs(self):
        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta)
            with open(pasta / "leitura-claude-sessao.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow("doc_id ticker fonte data categoria titulo url protocolar termos resumo".split())
                w.writerow(["a", "VALE3", "noticia", "2025-01-05", "Notícia", "Vale sob risco", "u", "0", "medo=0.50 tristeza=0.40", "r"])
                w.writerow(["b", "VALE3", "cvm", "2025-01-06", "Fato Relevante", "Assembleia", "u", "1", "", ""])
            with open(pasta / "manchetes.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["ticker", "data", "titulo"])
                w.writerow(["VALE3", "2025-01-05", "Vale sob risco"])     # já veio com a leitura
                w.writerow(["VALE3", "2023-01-05", "Vale tem prejuízo"])
            con = banco.abre(":memory:")
            r = restaura.restaura(con, pasta, avisa=lambda *_: None)
            self.assertEqual(r, {"leituras": 2, "manchetes_sem_leitura": 1, "lexico": 2})
            termos = con.execute("SELECT termo, intensidade FROM sentimentos WHERE doc_id='a' AND leitor='claude:sessao'")
            self.assertEqual({tuple(x) for x in termos}, {("medo", 0.5), ("tristeza", 0.4)})
            # ida e volta: guardar o que foi restaurado e restaurar de novo dá a mesma leitura
            con.execute("UPDATE documentos SET publicado_em = '2025-01-05T21:30+00:00', veiculo = 'X' WHERE id = 'a'")
            banco.guarda_documento(con, {**doc(9), "texto": None, "erro": "RAD respondeu 403"})
            restaura.guarda(con, pasta)
            de_novo = banco.abre(":memory:")
            restaura.restaura(de_novo, pasta, avisa=lambda *_: None)
            for sql in ("SELECT id, publicado_em, veiculo, titulo, data, erro FROM documentos ORDER BY id",
                        "SELECT doc_id, leitor, protocolar, resumo FROM analises ORDER BY 1, 2",
                        "SELECT doc_id, leitor, termo, intensidade FROM sentimentos ORDER BY 1, 2, 3"):
                self.assertEqual([tuple(r) for r in con.execute(sql)], [tuple(r) for r in de_novo.execute(sql)])
            with self.assertRaises(SystemExit):  # nunca por cima de um banco com dados
                restaura.restaura(con, pasta)


class Aprende(unittest.TestCase):
    def test_auc_feita_a_mao(self):
        from pulso_b3 import aprende
        self.assertEqual(aprende.auc([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]), 1.0)
        self.assertEqual(aprende.auc([1, 1, 0, 0], [0.1, 0.2, 0.8, 0.9]), 0.0)
        self.assertEqual(aprende.auc([0, 1, 0, 1], [0.5, 0.5, 0.5, 0.5]), 0.5)  # empate é moeda

    def test_titulo_sem_nome_da_empresa_nem_veiculo(self):
        from pulso_b3 import aprende
        empresas = [{"ticker": "PETR4", "nome": "Petrobras", "busca": "Petrobras"},
                    {"ticker": "ITUB4", "nome": "Itaú Unibanco", "busca": "Itaú Unibanco OR Itaú"}]
        proibidos = aprende.nomes_proibidos(empresas)
        t = aprende.limpa_titulo("Petrobras e Itaú têm lucro recorde no 3º tri - InfoMoney", "InfoMoney", proibidos)
        self.assertEqual(t, "tem lucro recorde no tri")

    def test_alvo_e_o_pregao_depois_da_data(self):
        from pulso_b3 import aprende
        con = banco.abre(":memory:")
        dias = pregoes("2023-01-02", "2025-01-31")  # 2023 inteiro: o modelo de mercado de 2024 vem dele
        with con:
            for i, d in enumerate(dias):
                con.execute("INSERT INTO precos VALUES ('IBOV', ?, ?, ?)", (d, 100 + i % 3, 100 + i % 3))
                con.execute("INSERT INTO precos VALUES ('PETR4', ?, ?, ?)", (d, 10 + (i % 5) * 0.1, 10 + (i % 5) * 0.1))
            banco.guarda_documento(con, {"id": "n1", "ticker": "PETR4", "fonte": "noticia", "categoria": "Notícia",
                                         "titulo": "Petrobras anuncia dividendos", "data": "2024-06-07",  # sexta
                                         "url": "u", "veiculo": "X", "texto": "t"})
        empresas = [{"ticker": "PETR4", "nome": "Petrobras", "busca": "Petrobras"}]
        linhas = aprende.manchetes(con, empresas)
        self.assertEqual([(l["alvo"], l["texto"]) for l in linhas], [("2024-06-10", "anuncia dividendos")])  # segunda


class LogitPequeno(unittest.TestCase):
    def test_tipos_de_noticia_pelo_titulo(self):
        from pulso_b3 import aprende
        con = banco.abre(":memory:")
        with con:
            banco.guarda_documento(con, doc(1, fonte="noticia"))
            banco.guarda_analise(con, "d1", leitor.ID_LEXICO, leitor.valida({"protocolar": True, "resumo": "", "sentimentos": []}), {})
        linhas = [{"id": "d1", "titulo": "Itaú tem lucro de R$ 10 bi e anuncia JCP"}]
        x = aprende.variaveis(con, linhas)[0]["x"]
        self.assertEqual((x["resultado"], x["proventos"], x["governo"]), (1.0, 1.0, 0.0))
        self.assertEqual(x["alegria"], 0.0)  # protocolar: nenhuma emoção
        self.assertEqual(aprende.variaveis(con, [{"id": "outro", "titulo": "x"}]), [])  # não lida, fica de fora


class Site(unittest.TestCase):
    def test_pagina_leva_o_logit_e_o_lexico(self):
        from pulso_b3 import aprende
        falso = {"alvo": "seguinte", "sem_narrativas": True, "treino": (2021, 2024), "teste": 2025,
                 "constante": 0.01, "n_treino": 10, "n_teste": 5, "pseudo_r2": 0.001, "auc_teste": 0.5,
                 "presenca": {v: 0.1 for v in aprende.VARIAVEIS},
                 "coef": {v: {"b": 0.1, "ep": 0.1, "p": 0.5, "efeito": 1.0, "p_efeito": 0.5} for v in aprende.VARIAVEIS}}
        d = aprende.para_pagina([falso])
        self.assertEqual(d["variaveis"], aprende.VARIAVEIS)
        # todo termo do léxico tem família e grau, senão a conta no navegador quebra
        self.assertTrue(all(t in d["termos"] for _, t in d["lexico"]))
        self.assertEqual(set(d["modelos"][0]["coef"]), set(aprende.VARIAVEIS))

    @unittest.skipUnless(shutil.which("node"), "sem node")
    def test_navegador_e_python_leem_a_manchete_igual(self):
        """O site refaz a conta em JavaScript: as onze variáveis têm que sair iguais às do Python."""
        from pulso_b3 import aprende
        titulos = ["Caixa e Petrobras têm prejuízo recorde no 3T25", "Governo pressiona, e ação cai 5%",
                   "Itaú paga dividendos e JCP; lucro em alta, lucro em alta", "Vale: crise, multa, processo e risco",
                   "ÊXTASE: ações disparam após recompra", "Nada a declarar", ""]
        x = []
        for i, titulo in enumerate(titulos):
            con = banco.abre(":memory:")
            banco.guarda_documento(con, {**doc(i, fonte="noticia", texto=titulo), "titulo": titulo})
            lx = leitor.LeitorLexico()
            leitura, bruto = lx.le([{"id": f"d{i}", "texto": titulo}], {})[f"d{i}"]
            banco.guarda_analise(con, f"d{i}", lx.id, leitura, bruto)
            x.append(aprende.variaveis(con, [{"id": f"d{i}", "titulo": titulo}])[0]["x"])
        pagina = aprende.para_pagina([{
            "alvo": "seguinte", "sem_narrativas": True, "treino": (2021, 2024), "teste": 2025, "constante": 0.0,
            "n_treino": 1, "n_teste": 1, "pseudo_r2": 0.0, "auc_teste": 0.5, "presenca": {}, "coef": {}}])
        trecho = painel.MODELO.split("// ---- o logit pequeno, refeito no navegador ----")[1].split("function logit() {")[0]
        js = (f"const D = {{logit: {json.dumps(pagina)}}}, FAM = {json.dumps([{'id': f} for f in plutchik.IDS])}, "
              f"POR_ID = {{}}, num = v => v;\n{trecho}\n"
              f"console.log(JSON.stringify({json.dumps(titulos)}.map(t => variaveisJS(t).x)));")
        saida = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True, timeout=60)
        self.assertEqual(json.loads(saida.stdout), x)


if __name__ == "__main__":
    unittest.main()
