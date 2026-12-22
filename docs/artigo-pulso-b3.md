# Notícia boa faz a ação subir? Como funciona o Pulso B3

## A pergunta

Todo investidor já viu a cena. Sai uma manchete animada sobre a Petrobras ou o Itaú e, no mesmo dia, a ação sobe. A conclusão parece óbvia: a notícia boa puxou o preço. O Pulso B3 nasceu para testar essa intuição com dados, olhando para as dez maiores empresas da B3 por valor de mercado em 2025. São elas Petrobras, Itaú, Vale, Banco do Brasil, Santander, WEG, BTG Pactual, Bradesco, Itaúsa e Ambev.

O aplicativo faz três coisas em sequência. Primeiro, junta tudo o que foi dito sobre essas empresas ao longo do ano, tanto pelas próprias companhias quanto pela imprensa. Depois, lê cada texto e registra que emoção ele transmite, usando um vocabulário fixo. Por fim, cruza essa leitura com o preço das ações para ver se os dias de notícia boa foram, de fato, dias de alta. Cada etapa tem suas regras, e é justamente nelas que mora a confiança no resultado.

## De onde vêm os textos

A primeira fonte é a própria CVM. Toda companhia aberta é obrigada a entregar à CVM seus fatos relevantes, comunicados ao mercado e releases de resultado, e a CVM publica uma lista aberta de todos esses documentos, com o link para o PDF no sistema RAD. Em vez de raspar dez sites de relações com investidores, cada um com um formato, o Pulso B3 lê essa lista oficial. Ele baixa o PDF, extrai o texto das primeiras oito páginas e guarda até vinte mil caracteres de cada documento.

As apresentações para analistas ficam de fora, porque são decks longos, mais propaganda do que comunicação. No total, foram 472 documentos da CVM ao longo de 2025. Eles mostram a voz oficial das empresas, mas não o que o mercado diz sobre elas.

A segunda fonte são as manchetes do Google News. O aplicativo busca o nome de cada empresa no RSS do Google, mês a mês, porque cada consulta devolve no máximo cem itens e uma busca anual perderia boa parte do ano. Ele guarda só o título e o veículo, nunca o corpo da matéria, que pertence ao jornal. Uma manchete basta para dizer o tom com que o mercado falou da empresa naquele dia, e é exatamente o que um investidor lê de passagem. Um filtro exige que o título cite a empresa de verdade, e assim chegamos a 6.316 manchetes. Para as empresas mais citadas, porém, até a busca mensal bate no teto de cem, então essas manchetes são uma amostra escolhida pelo Google, e não tudo o que saiu.

A terceira fonte são os preços. O aplicativo baixa do Yahoo Finance a cotação diária das dez ações e do Ibovespa, sempre pelo preço ajustado. Esse detalhe importa, porque sem o ajuste o dia em que a ação passa a ser negociada sem o dividendo apareceria como uma queda, quando o acionista não perdeu nada. Com os textos e os preços guardados num banco de dados local, o passo seguinte é transformar palavras em números.

## Como se lê um texto: a roda de Plutchik

A leitura segue a roda de emoções do psicólogo Robert Plutchik, a mesma usada no Pulso original. A roda tem oito famílias de emoção, cada uma em três graus de intensidade, o que dá 24 termos ao todo. A família da alegria vai de serenidade a alegria e chega ao êxtase. A da confiança vai de aceitação a admiração, a do medo de apreensão a terror, e assim por diante com surpresa, tristeza, nojo, raiva e antecipação.

O leitor, seja ele um modelo de linguagem ou um dicionário, só pode usar esses 24 termos. Qualquer palavra fora da lista é descartada pelo próprio programa, e o painel mostra quantas foram descartadas. Essa foi a principal lição do Pulso: quando o modelo escolhe livremente as palavras, ele inventa nuances que não dá para comparar. Para cada documento, o leitor escolhe de zero a oito termos e dá a cada um uma intensidade entre zero e um. A instrução é ler como um acionista atento e sem torcida, julgando só o texto.

Duas regras evitam emoção fabricada. A primeira é a marca de protocolar. Convite para teleconferência, pagamento de juros de debênture, política interna de compliance e nomeação de conselheiro não transmitem emoção nenhuma, e por isso saem sem termos e ficam fora das médias. Sem essa regra, cem convocações de assembleia diluiriam um fato relevante sobre um desastre. A segunda regra é que surpresa só vale para algo que o acionista realmente não tinha como esperar, porque no Pulso original ela aparecia em quase tudo.

Com os termos escolhidos, o aplicativo calcula um saldo de humor para cada documento. Ele soma a alegria e a confiança, subtrai medo, tristeza, nojo e raiva, divide por dois e limita o resultado entre menos um e mais um. Surpresa e antecipação não entram na conta, porque podem ser boas ou ruins.

Um exemplo ajuda. O release do terceiro trimestre do Santander, com lucro de 4 bilhões de reais, recebeu alegria 0,40 e confiança 0,40, ou seja, um humor de +0,40. Já o fato relevante em que a Vale cortou a projeção de produção de pelotas recebeu melancolia 0,35 e apreensão 0,30, o que dá um humor de −0,33. Essa conta é sempre a mesma, e a única etapa que depende de julgamento é a escolha dos termos.

## Quem lê: o léxico e a leitura feita na conversa

O aplicativo aceita três leitores diferentes. Dois deles são modelos de linguagem chamados pela internet, o Claude e o Groq, e exigem uma chave de API paga. O terceiro é um léxico, isto é, um dicionário de palavras de mercado que conta quantas vezes cada uma aparece no texto.

Se a manchete diz "dispara", o léxico marca alegria. Se diz "risco", marca medo. Ele é rápido e gratuito, mas é cego para negação, contexto e ironia. Por isso, neste projeto, ele serve como linha de base para comparar com a leitura de um modelo.

Como não havia chave de API, a leitura com modelo foi feita de outra forma, dentro da própria conversa com o Claude. O aplicativo exporta um lote numerado de documentos, o Claude responde uma linha por documento com os termos e as intensidades, e o aplicativo importa essas respostas aplicando exatamente as mesmas validações do leitor pela API. Foram 6.788 documentos de 2025 lidos assim, todos registrados sob o nome claude:sessao. As manchetes foram lidas pelo título. Os documentos da CVM foram lidos por um trecho, que inclui o título e o parágrafo do anúncio, e em alguns releases os números de lucro foram conferidos no texto completo.

A diferença entre os dois leitores aparece logo. O léxico marcou como protocolar apenas 45 dos 472 documentos da CVM, porque quase todo texto jurídico tem palavras como "risco", "perda" ou "queda" em algum parágrafo de ressalva. A leitura do Claude marcou 229 como rotina, o que é bem mais próximo da realidade de um ano de comunicados. Nas manchetes, os dois leitores concordaram sobre o tom do dia em cerca de metade dos casos e se contradisseram, um dizendo bom e o outro ruim, em 7,3% dos dias. Com essa leitura pronta, a pergunta original finalmente pode ser testada.

## O estudo de evento

Para saber se a notícia moveu o preço, não basta olhar se a ação subiu. Se o mercado inteiro subiu 2% num dia, a Vale subir 2% não é notícia. Por isso o aplicativo usa um modelo de mercado, estimado com os preços de 2024, ou seja, antes do período estudado. Para cada ação ele calcula quanto ela costuma andar quando o Ibovespa anda, numa regressão do retorno da ação contra o retorno do índice.

O retorno anormal de um dia é o que sobra depois de descontar o que o Ibovespa explicaria. Se uma ação costuma andar 1,1 vez o índice e o índice subiu 2%, uma alta de 3% representa um retorno anormal de cerca de 0,8 ponto percentual.

O passo seguinte é decidir a qual pregão cada notícia pertence. Uma manchete publicada depois das 17 horas de Brasília, ou num dia sem pregão, conta para o pregão seguinte, porque o mercado não teve como reagir a ela no mesmo dia. Na prática, o Google quase nunca informa a hora real, e a manchete acaba valendo para o pregão da própria data. Para cada empresa e cada pregão, o aplicativo tira a média do humor de tudo o que saiu, deixando de fora os documentos protocolares. Um dia com média de +0,15 ou mais é classificado como bom, um dia com −0,15 ou menos é ruim, e o resto é neutro.

Em seguida, o aplicativo acompanha o retorno anormal acumulado de cinco pregões antes até vinte pregões depois de cada evento. Ele compara os dias bons com os ruins em cinco janelas: os cinco pregões anteriores, o próprio dia, o dia e o seguinte, uma semana e um mês. A janela anterior é o teste de honestidade do estudo. Se a ação já vinha subindo antes da notícia boa, a notícia está descrevendo o movimento, e não causando.

A estatística também tem seus cuidados. Quando o mercado cai forte num dia, as dez empresas caem juntas, e isso não são dez observações independentes. Por isso o erro padrão é agrupado por data, e a comparação entre dias bons e ruins leva em conta que os dois grupos dividem os mesmos pregões. O resultado é resumido pela estatística t, e uma diferença só é considerada fora do ruído quando o t passa de 1,96, o que corresponde a 95% de confiança. As janelas longas de uma mesma empresa se sobrepõem, já que a Petrobras tem manchete quase todo dia, e por isso os resultados de uma semana e de um mês são indicativos, e não prova.

Por fim, o estudo roda em três variantes. A primeira usa todas as manchetes. A segunda tira as 472 manchetes que narram o próprio preço, com palavras como "sobe", "cai", "dispara", "Ibovespa" ou o símbolo de porcentagem. A terceira usa só os documentos da CVM.

A segunda variante existe por causa da causalidade reversa, porque "Vale dispara 4%" é uma manchete alegre justamente porque a ação subiu. É nessa comparação entre variantes que o resultado se decide.

## O que os dados mostraram

Com todas as manchetes, a leitura do Claude encontra uma diferença real entre dias bons e ruins. No próprio dia, as ações das notícias boas renderam 0,33 ponto percentual a mais que as das ruins, com t de 2,85. No dia e no seguinte, a diferença foi de 0,41 ponto, com t de 2,63. Até aqui, a intuição do investidor parece confirmada.

No entanto, nos cinco pregões anteriores à notícia, a diferença já era de 0,47 ponto, com t de 2,13, ou seja, maior do que no próprio dia. A ação já vinha subindo antes de a notícia boa sair. Boa parte do que parecia reação era, na verdade, um movimento que a notícia apenas registrou, e a variante limpa deixa isso ainda mais claro.

Quando saem as manchetes que narram o preço, a diferença praticamente desaparece. No dia e no seguinte ela cai para 0,21 ponto, com t de 1,26, dentro do ruído, e em um mês chega a ficar negativa. O léxico chega à mesma conclusão por outro caminho. Com todas as manchetes, ele mostrava uma diferença de 0,76 ponto em uma semana, com t de 2,68, mas na variante limpa o efeito some por completo. Dois leitores muito diferentes, portanto, apontam para o mesmo lugar.

Os documentos da CVM trouxeram um resultado curioso, em que notícias ruins foram seguidas de alta. Esse número não deve ser levado a sério. A leitura do Claude classificou apenas sete dias da CVM como ruins, e dois deles são do Banco do Brasil em agosto, quando o banco cortou suas projeções e o payout, pouco antes de a ação se recuperar. Com uma amostra desse tamanho, um único episódio decide a média. A conclusão geral, então, é que a notícia boa chega depois que a ação já subiu, e não antes. Falta saber se o próprio preço, sem ninguém dizer o que é notícia boa, ensinaria outra coisa.

## Quando o preço é o professor

O estudo de evento parte de uma regra nossa, a de que alegria e confiança são boas e que medo e tristeza são ruins. O logit inverte o caminho. Ele recebe manchetes antigas junto com o que a ação fez depois e aprende sozinho o que costuma vir antes de uma alta. O alvo é sempre o retorno anormal, e o tempo é respeitado: o modelo aprende com 2021 a 2024 e é testado uma única vez em 2025.

A versão mais simples resume cada manchete em onze números, que são as oito emoções de Plutchik lidas pelo léxico e três tipos de notícia, isto é, resultado, proventos e governo. A leitura do Claude não entra aqui, porque ele só leu 2025 e pode saber o que aconteceu depois. O léxico, ao contrário, lê todos os anos do mesmo jeito e não sabe nada do futuro.

Para prever o pregão seguinte, nenhuma das onze variáveis passa do ruído. No teste de 2025, a AUC ficou em 0,502, e uma moeda acertaria 0,5. A AUC é a chance de o modelo dar nota maior a uma manchete seguida de alta do que a uma seguida de queda. Uma segunda versão, que troca as onze variáveis por milhares de palavras, também não passa da moeda, com AUC de 0,498.

No pregão da própria manchete aparece um efeito forte, o da tristeza. Quando ela vai de zero a um, a chance de alta cai cerca de 28 pontos, e o resultado se mantém mesmo sem as manchetes que narram o preço. Só que uma manchete triste do léxico tem intensidade perto de 0,35, então o efeito de uma manchete real fica em torno de um terço disso. Além disso, manchete e retorno são do mesmo dia, e não dá para saber qual dos dois veio primeiro.

O léxico usado aqui já é uma versão corrigida. A primeira contava como tristeza qualquer palavra começada por "cai", e com isso a Caixa Econômica virava notícia triste. Eram cerca de 30% das ocorrências dessa emoção. Sem esse ruído, o efeito da tristeza no próprio dia ficou mais nítido, mas a previsão do dia seguinte continuou no nível da moeda. As duas análises, portanto, terminam no mesmo ponto.

## Cautelas e o que isso quer dizer

Alguns limites precisam ficar claros para quem for usar esse resultado. O primeiro é a contaminação do leitor. O Claude não viu nenhum preço durante a leitura, mas foi treinado com notícias de 2025 e pode lembrar como cada ação reagiu, e por isso sua leitura deve ser tratada como uma segunda opinião, e não como uma medida cega. O segundo é que os documentos da CVM foram lidos por trechos, e não na íntegra.

O terceiro é o ruído do nome, já que muitas manchetes com "Vale" falavam da novela Vale Tudo, de lugares chamados "Vale do" alguma coisa ou de vale-refeição. Essas foram marcadas como rotina, mas algumas podem ter escapado.

Existe também um limite de desenho. São dez empresas em um único ano, com dados diários, e um efeito que aconteça em minutos dentro do pregão não aparece numa janela de um dia. As janelas longas se sobrepõem, o que torna os intervalos de uma semana e de um mês otimistas. Nada disso invalida o resultado, mas deixa claro até onde ele vai.

O que sobra, no fim, é uma conclusão modesta e coerente com a hipótese de eficiência dos mercados. Os preços parecem incorporar a informação antes de a imprensa terminar de contar a história, e a manchete animada é mais um retrato do movimento do que a sua causa. Para avançar, os próximos passos naturais seriam repetir o estudo em outros anos, usar preços dentro do dia e comparar a leitura feita na conversa com a de um modelo chamado pela API, que não conhece o futuro do período lido.
