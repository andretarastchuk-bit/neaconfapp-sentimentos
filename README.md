# Pulso B3

Análise de sentimento das dez maiores empresas da B3 por valor de mercado em 2025, na roda de emoções de Robert Plutchik. É o mesmo método do Pulso, mas aplicado a documentos de mercado em vez de letras de música.

Duas fontes, lidas na mesma régua:

- **O que a empresa diz.** Fatos relevantes, comunicados ao mercado e releases de resultado entregues à CVM. Vêm do cadastro aberto IPE (`dados.cvm.gov.br`), com o PDF baixado do sistema RAD. É uma porta só para as dez empresas, com o mesmo formato, em vez de raspar dez sites de RI com dez layouts.
- **O que se diz dela.** Manchetes do Google News, buscadas mês a mês. Guardamos só o título e o veículo, nunca o corpo da matéria.

## O que já está pronto neste repositório

O banco de dados (`dados/`) não vem junto, porque tem 30 MB, mas dá para refazê-lo em menos de um minuto a partir dos arquivos abaixo, sem coletar nem pagar de novo:

```bash
python -m pulso_b3 restaurar    # leituras e manchetes de resultados/ de volta ao banco, e o léxico relê tudo
python -m pulso_b3 precos       # cotações desde 2020
python -m pulso_b3 evento --leitor claude:sessao
python -m pulso_b3 logit
python -m pulso_b3 site --leitor claude:sessao
```

O texto dos PDFs da CVM não está nos CSVs, então num banco restaurado o léxico só lê as manchetes. Depois de ler mais documentos, `guardar` grava a leitura de volta em `resultados/`.


| Arquivo | O que é |
|---|---|
| `resultados/leitura-claude-sessao.csv` | A leitura de Plutchik feita numa conversa com o Claude: 6.317 manchetes (uma já de 1º de janeiro de 2026, que fica fora do painel) e 472 documentos da CVM de 2025, um por linha, com os termos, as intensidades, a hora e o veículo (quando se sabe). É a única cópia dessa leitura fora do banco, e é dela que `restaurar` parte. |
| `resultados/painel-claude.html` e `painel-lexico.html` | Os painéis de 2025, um com cada leitor. Abrem direto no navegador. |
| `resultados/logit_pequeno.json` | O logit de 11 variáveis (8 emoções do léxico e 3 tipos de notícia): efeitos marginais, erros padrão e AUC de 2025. |
| `resultados/pesos.json` | O logit de palavras treinado em 2021–2024: palavra → peso. |
| `resultados/manchetes.csv` | As 23 mil manchetes de 2021 a 2025, já com o retorno anormal do pregão seguinte, para refazer a análise em R. |
| `docs/artigo-pulso-b3.md` | Um texto curto que explica o aplicativo, o estudo de evento e os dois logits. |

## Rodando

```bash
pip install -r requirements.txt

python -m pulso_b3 empresas              # confere as 10 empresas no cadastro da CVM
python -m pulso_b3 coletar               # CVM + manchetes de 2025 (cerca de 1 h; retoma se parar)
python -m pulso_b3 analisar --estimar    # quantos documentos, chamadas e US$, sem gastar nada
python -m pulso_b3 analisar              # lê com o Claude; o que já foi lido não paga de novo
python -m pulso_b3 precos                # cotações ajustadas das dez + Ibovespa (Yahoo Finance)
python -m pulso_b3 evento                # notícia boa vira alta? resultado no terminal
python -m pulso_b3 painel                # gera painel.html, um arquivo só (com o estudo, se houver preços)
```

Credencial do Claude: `ant auth login` (ou defina `ANTHROPIC_API_KEY`). Para usar a Groq, como no Pulso: `GROQ_API_KEY=... python -m pulso_b3 analisar --provedor groq`.

Para testar sem chave nenhuma, use `analisar --provedor lexico`. Ele roda um dicionário de palavras de mercado: serve de linha de base e para testar o pipeline. O painel avisa em destaque quando foi gerado assim.

### Ler sem chave, numa conversa

Dá para fazer a leitura numa conversa com o Claude, sem chave de API. O programa exporta um lote numerado, a conversa responde uma linha por documento e o programa importa e valida as respostas, com as mesmas regras do leitor por API: lista fechada de 24 termos, de 0 a 8 por documento e `P` para protocolar.

```bash
python -m pulso_b3 exportar --fonte noticia --tamanho 200   # grava dados/manual/lote.json e imprime o lote
python -m pulso_b3 importar respostas.txt                   # linhas "7 P" ou "8 alegria=.45 confianca=.4 | resumo"
python -m pulso_b3 evento --leitor claude:sessao
python -m pulso_b3 painel --leitor claude:sessao --saida painel-claude.html
```

A leitura de 2025 que acompanha este projeto foi feita assim, sob o nome `claude:sessao`. As manchetes foram lidas pelo título. Os documentos da CVM foram lidos por um trecho de cada um (título e o parágrafo do anúncio), e alguns números de resultado foram conferidos no texto completo. O painel avisa sobre isso no topo.

Outras opções: `--empresas VALE3,PETR4`, `--com-reservas` (Axia/ex-Eletrobras, Sabesp, Embraer), `--ano 2024`, `analisar --limite 20`, `--modelo`, `--esforco low|medium|high`, `painel --leitor groq:openai/gpt-oss-120b`.

## O pipeline

```
CVM (IPE + RAD) ─┐
                 ├─► SQLite ─► já lido por este leitor? ──sim──► pula
Google News ─────┘                     │ não
                                       ▼
                       leitor (Claude / Groq / léxico)        ← a única etapa probabilística
                                       ▼
                       validação: 24 termos, 0–1, ≤ 8         ← determinístico
                                       ▼
                       agregação: empresa × fonte × mês       ← determinístico
                                       ▼
                       painel.html: rodas, saldo, vieses      ← determinístico
```

| Arquivo | O que faz |
|---|---|
| `pulso_b3/plutchik.py` | famílias, ângulos, cores, díades, índice de humor |
| `pulso_b3/coleta_cvm.py` | IPE da CVM → PDF → texto das primeiras 8 páginas |
| `pulso_b3/coleta_noticias.py` | RSS do Google News, mês a mês, com filtro de menção |
| `pulso_b3/banco.py` | SQLite: documentos, análises, sentimentos |
| `pulso_b3/restaura.py` | a leitura do banco para `resultados/` e de volta |
| `pulso_b3/leitor.py` | prompt, esquema JSON, validação, leitores Claude, Groq e léxico |
| `pulso_b3/agregacao.py` | médias, díade mais frequente, série mensal, quadro de vieses |
| `pulso_b3/painel.py` | o HTML, com CSS, JS e dados embutidos |

## O que veio do Pulso

| Lição do Pulso | Como aparece aqui |
|---|---|
| O modelo deixou de escolher as palavras | Vocabulário fechado de 24 termos no prompt **e** no esquema JSON (`enum`). A validação ainda descarta o que vier fora, e o painel conta quantos foram descartados. |
| A cota de quatro sentimentos fabricava emoção | De zero a oito. Documento de rotina (convocação, posição acionária, calendário) sai como `protocolar`, sem emoção, e fica fora das médias. |
| A persona trazia repertório ("crítico de MPB") | O leitor é "acionista atento, sem torcida". Não é analista do banco que cobre a ação nem investidor otimista. Julga só o texto, sem usar o que sabe do preço. |
| Surpresa apareceu em 6 de 6 músicas | Surpresa só vale para algo que o acionista não tinha como esperar. O painel tem o quadro "O que pode estar errado", que marca qualquer família presente em mais de 60% dos documentos. |
| Não construir em cima de data incerta | A regra está no prompt, junto com a de não fazer contas que o documento não faz. |
| O banco vem antes do modelo | Cada documento tem chave estável. `analisar` só lê o que este leitor ainda não leu, então rodar de novo não paga de novo, e trocar de leitor lê tudo outra vez para comparar. |
| Erro sem corpo esconde a causa | Erros da Groq e da CVM carregam o corpo da resposta. Um PDF ruim vira registro de falha e não para a coleta. |
| Paleta de Plutchik reprova em daltonismo | As mesmas cores reafinadas do Pulso. Posição fixa, rótulo e rosto por família carregam a identidade. Uma roda-chave abre a grade. |
| Roda para forma, tabela para tamanho | Toda roda tem uma tabela com os mesmos números, e o gráfico mensal tem "ver em tabela". |
| Folha de estilo externa foi bloqueada | O painel é um arquivo só. Abre de qualquer lugar e pode ser publicado como artifact. |
| Não reproduzir a letra | Só a manchete das notícias. Dos PDFs da CVM, que são documentos públicos, lemos o texto, mas a justificativa não copia trechos longos. |

## Regras fixas da agregação

- **Vetor do documento:** o termo mais forte de cada família.
- **Roda da empresa:** a média dos vetores dos documentos não protocolares. Família ausente vale zero, então a pétala mede frequência e força ao mesmo tempo. Todas as rodas usam a mesma escala.
- **Saldo de humor:** (alegria + confiança − medo − tristeza − nojo − raiva) / 2, preso entre −1 e 1. Surpresa e antecipação ficam fora do saldo porque podem ser boas ou ruins.
- **Díade da empresa:** a que mais disparou documento a documento (duas vizinhas acima de 0,5). A díade da média quase nunca dispararia.

## Notícia boa vira alta? (estudo de evento)

`pulso_b3/evento.py`, sem modelo nenhum: dado o mesmo banco, o resultado é sempre o mesmo.

- **Retorno anormal.** Modelo de mercado por ação, estimado em 2024 (antes do período estudado): `r = α + β·r_Ibovespa`. Anormal é o que sobra. Preço ajustado por proventos, senão o dia ex-dividendo vira "queda".
- **Dia do evento.** Manchete a partir das 17h de Brasília (`--corte`) ou em dia sem pregão conta para o pregão seguinte. A hora vem do RSS (`publicado_em`, em UTC), mas é quase sempre um carimbo de madrugada, e não a hora real: na prática a manchete conta para o pregão da própria data, e parte delas pode ter saído depois do fechamento. Documento da CVM só tem data e costuma sair depois do fechamento, por isso a janela principal dele é [0, +1].
- **Sinal.** Média do saldo de humor por empresa e pregão; ≥ +0,15 é dia bom, ≤ −0,15 é ruim (`--limiar`). Documentos protocolares ficam fora.
- **Janelas.** [−5, −1] (o teste de honestidade), [0], [0, +1], [0, +5], [0, +20], e a curva acumulada de −5 a +20.
- **Erro padrão agrupado por data**: dez empresas no mesmo dia de mercado ruim não são dez observações independentes. A diferença entre dias bons e ruins leva em conta que os dois grupos dividem os mesmos pregões. É a fórmula da regressão com erro agrupado, conferida contra o `statsmodels` nos testes. Com menos de 20 dias num dos grupos, a página não fala em significância. Janelas longas da mesma empresa se sobrepõem, então os intervalos de uma semana e de um mês são otimistas.
- **Três variantes**: todas as manchetes; manchetes que *não* narram o preço (sem "sobe", "cai", "dispara", "Ibovespa", "%"…); documentos da CVM.

A segunda variante existe por causa da causalidade reversa: "Vale dispara 4%" é uma manchete alegre *porque* a ação subiu. Se a diferença entre dias bons e ruins aparece com todas as manchetes e some quando essas saem, a notícia estava descrevendo o preço, não movendo.

## Aprender com o mercado (logit de palavras)

`python -m pulso_b3 aprender` treina um logit que lê manchetes de 2021 a 2023, escolhe a penalização em 2024 e é testado uma única vez em 2025. Ninguém diz ao modelo que palavra é boa: o rótulo é o sinal do retorno anormal (modelo de mercado do ano anterior). Detalhes no topo de `pulso_b3/aprende.py`.

- **Dois alvos.** O pregão seguinte à data da manchete (prever) e o pregão da própria data (descrever). O Google News quase nunca informa a hora real da manchete, então o pregão seguinte é o único em que a notícia certamente já era pública.
- **Sem nome de empresa.** Nomes e tickers saem do texto, senão o modelo aprende qual empresa subiu no período, não qual notícia.
- **Métricas.** AUC (0,5 é moeda), acerto da direção e a diferença de retorno entre o terço de nota alta e o de nota baixa, com erro agrupado por data. Os cortes dos terços vêm da validação.
- **Comparação.** As leituras de Plutchik (`claude:sessao`, `lexico:v1`) são avaliadas nas mesmas manchetes de 2025, com o mesmo alvo.
- **Saídas em `dados/aprende/`.** `pesos*.json` (palavra → peso, que dá para aplicar em qualquer lugar, até numa Cloudflare Worker), `teste*.csv` (as notas de 2025) e `manchetes.csv` (todas as manchetes com alvo, para refazer em R).

Para coletar os anos anteriores: `python -m pulso_b3 --ano 2023 coletar --fontes noticias` e `python -m pulso_b3 precos` (que baixa a série inteira desde 2020).

### O logit pequeno

`python -m pulso_b3 logit` troca as milhares de palavras por onze variáveis: as oito famílias de Plutchik lidas pelo léxico (que lê todos os anos do mesmo jeito e não sabe nada do futuro) e três tipos de notícia achados no título (resultado, proventos, governo). Estima um logit comum em 2021–2024, com erro agrupado por pregão, mostra o efeito marginal de cada variável em pontos percentuais da chance de alta e mede a AUC em 2025. Roda três versões: prever (pregão seguinte, sem manchetes que narram o preço), descrever (pregão da manchete, sem elas) e descrever com todas. O resultado vai também para `dados/aprende/logit_pequeno.json`.

## Publicar no Cloudflare Pages

O painel é um arquivo HTML só, como no Pulso: dados, estilo e código vão dentro dele, e não há servidor. O logit pequeno também roda no navegador, com o mesmo léxico e os mesmos coeficientes do Python, para quem quiser testar uma manchete.

```bash
python -m pulso_b3 site --leitor claude:sessao   # grava site/index.html e site/_headers
```

A pasta `site/` já está neste repositório, e o `wrangler.jsonc` na raiz diz à Cloudflare que o site é essa pasta.

**Se você criou um Worker** (o caminho padrão hoje no painel, que roda `npx wrangler deploy`): não precisa mudar nada no painel. O deploy lê o `wrangler.jsonc` e publica a pasta `site/`. O campo `"name"` do arquivo precisa ser igual ao nome do Worker que você criou; se for diferente, troque um dos dois.

**Se preferir um projeto Pages**, há dois jeitos:

1. **Ligado ao GitHub (recomendado).** No painel da Cloudflare: Workers & Pages → Create → Pages → Connect to Git → escolha este repositório. Em *Build settings*, deixe **Framework preset: None**, **Build command** vazio e **Build output directory: `site`**. A cada push na branch escolhida, a Cloudflare publica de novo.
2. **Subindo a pasta.** Workers & Pages → Create → Pages → Upload assets, e arraste a pasta `site/`. Ou, pelo terminal: `npx wrangler pages deploy site --project-name pulso-b3`.

O `_headers` liga algumas proteções da Cloudflare (a página não carrega nada de fora nem envia nada para lugar nenhum). Para atualizar o site depois de coletar ou ler mais coisas, rode `site` de novo e faça o commit da pasta. Se faltar o estudo de evento ou o logit, `site` para e diz o que rodar, em vez de publicar uma página incompleta.

## Custo

Cada documento da CVM é uma chamada. As manchetes vão em lotes de 20 por chamada. O prompt de sistema é idêntico em todas as chamadas e fica em cache. O padrão é o Claude Opus 5.5 com esforço `low`, que basta para classificação. `analisar --estimar` mostra a conta antes de gastar.

O leitor Claude pede o fallback do servidor (`fallbacks: "default"`): se um filtro de segurança recusar um documento, o que é raro em texto financeiro, a própria API refaz o pedido em outro modelo. Para desligar, use `--sem-fallback`.

## Limites conhecidos

- **A lista das dez.** A ordem entre a 7ª e a 12ª posição é apertada. Confira em `empresas.json` contra o valor de mercado da B3 em 30/12/2025 e troque com as reservas se precisar. Itaúsa é holding do Itaú, e as duas juntas dão peso duplo ao mesmo banco.
- **Eletrobras** aparece na CVM como "AXIA ENERGIA S.A." (mesmo CNPJ).
- **PDFs:** só as 8 primeiras páginas e até 20 mil caracteres. Releases longos ficam marcados como "leitura parcial". PDFs escaneados como imagem não têm texto e entram como falha.
- **Teto de 100 manchetes por consulta.** O RSS devolve no máximo 100 itens, e em 2025 Petrobras, Itaú, Vale e Banco do Brasil bateram nesse teto nos doze meses, e o Bradesco em oito. As manchetes de 2021 a 2025 deste repositório são, então, uma amostra escolhida pelo Google, não o total. A coleta avisa quando isso acontece, e `coletar --completo` divide o mês até caber.
- **Google News RSS** não é uma API oficial. Pode mudar de formato ou limitar consultas. O filtro de menção descarta manchetes que não citam a empresa ("vale a pena" não é Vale), mas não pega tudo.
- **Manchete não é matéria.** O tom do título é o que o leitor apressado leva, e pode não ser o tom da reportagem.
- **O modelo erra** com a mesma confiança com que acerta. O painel liga cada leitura ao documento original e mostra o porquê de cada termo.

## Próximos passos possíveis

- Cruzar o saldo de humor com o retorno da ação no mesmo mês, em gráficos separados e nunca em eixo duplo.
- Ler a coleta inteira pela Message Batches API, que custa metade e serve porque nada aqui é urgente.
- Comparar leitores: a concordância entre Claude, Groq e léxico por família mostra onde a leitura é óbvia e onde depende do modelo.
- Rotular à mão uns 50 documentos para medir o leitor, em vez de confiar nele.
