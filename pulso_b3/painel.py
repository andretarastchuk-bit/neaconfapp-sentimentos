"""
O painel: um arquivo HTML só, com CSS e JavaScript embutidos.

Lição da demonstração do Pulso: folha de estilo em arquivo separado foi
barrada pelo hospedeiro e a página abriu crua. Aqui tudo vai junto, e os dados
entram como JSON dentro da própria página. Abre de qualquer lugar, inclusive
anexado num e-mail ou publicado como artifact.

A roda, os rostos e a paleta são os do Pulso. As posições não mudam de
empresa para empresa, então depois de duas rodas o olho reconhece a forma
antes de ler o rótulo.
"""

from __future__ import annotations

import json

MODELO = r"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Pulso B3</title>
<meta name="description" content="O sentimento das dez maiores empresas da B3 em documentos da CVM e manchetes, na roda de Plutchik, e o que ele tem a ver com o preço das ações.">
<link rel="icon" href="data:,">
<style>
:root {
  color-scheme: light;
  --plano: #faf7f2; --superficie: #fffdfa; --superficie-2: #f3eee6;
  --tinta: #1a1714; --tinta-2: #57504a; --tinta-suave: #7d746b;
  --linha: #e9e2d7; --borda: rgba(26,23,20,.10); --trilho: #ece5da;
  --acento: #b4472e;
  --serie-1: #257de0; --serie-2: #f47230;
  --pos: #257de0; --neg: #ec4647; --meio: #c9c2b8;
  --serifa: ui-serif, Georgia, "Iowan Old Style", "Times New Roman", serif;
  --sans: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
}
@media (prefers-color-scheme: dark) {
  :root:where(:not([data-theme="light"])) {
    color-scheme: dark;
    --plano: #16140f; --superficie: #1f1c17; --superficie-2: #27231d;
    --tinta: #f6f1e8; --tinta-2: #c2b9ac; --tinta-suave: #978e82;
    --linha: #332e26; --borda: rgba(246,241,232,.12); --trilho: #2b2721;
    --acento: #e08469;
    --serie-1: #338ced; --serie-2: #e76624;
    --pos: #338ced; --neg: #eb6263; --meio: #4a443b;
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --plano: #16140f; --superficie: #1f1c17; --superficie-2: #27231d;
  --tinta: #f6f1e8; --tinta-2: #c2b9ac; --tinta-suave: #978e82;
  --linha: #332e26; --borda: rgba(246,241,232,.12); --trilho: #2b2721;
  --acento: #e08469;
  --serie-1: #338ced; --serie-2: #e76624;
  --pos: #338ced; --neg: #eb6263; --meio: #4a443b;
}
* { box-sizing: border-box; }
body { margin: 0; padding: 0 20px 80px; background: var(--plano); color: var(--tinta);
       font: 16px/1.6 var(--sans); -webkit-font-smoothing: antialiased; }
main { max-width: 1080px; margin: 0 auto; }
a { color: var(--acento); text-underline-offset: 3px; }
:focus-visible { outline: 2px solid var(--acento); outline-offset: 3px; border-radius: 4px; }
.oculto { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
button { font: inherit; color: inherit; cursor: pointer; }

header.abertura { padding: 56px 0 8px; max-width: 760px; }
.marca { margin: 0 0 16px; font-size: 12.5px; font-weight: 600; letter-spacing: .18em; text-transform: uppercase; color: var(--acento); }
h1 { margin: 0; font: 400 clamp(30px, 5.4vw, 46px)/1.15 var(--serifa); letter-spacing: -.015em; text-wrap: balance; }
.lede { margin: 16px 0 0; font: 400 19px/1.5 var(--serifa); color: var(--tinta-2); max-width: 62ch; }
.cobertura { margin: 14px 0 0; font-size: 14px; color: var(--tinta-suave); font-variant-numeric: tabular-nums; }
.alerta { margin: 22px 0 0; padding: 14px 18px; border-radius: 14px; background: var(--superficie);
          border: 1px solid var(--borda); border-left: 3px solid var(--acento); font-size: 15px; color: var(--tinta-2); }
.alerta strong { color: var(--tinta); }
.atalhos { margin: 16px 0 0; font-size: 15px; color: var(--tinta-2); }
.atalhos a { font-weight: 600; }

.filtros { position: sticky; top: 0; z-index: 5; display: flex; flex-wrap: wrap; gap: 10px 22px; align-items: center;
           margin: 28px 0 0; padding: 12px 0; background: var(--plano); border-bottom: 1px solid var(--linha); }
.grupo { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.grupo .rot { font-size: 12px; letter-spacing: .08em; text-transform: uppercase; color: var(--tinta-suave); margin-right: 4px; }
.chip { padding: 6px 13px; border-radius: 999px; border: 1px solid var(--borda); background: transparent; font-size: 14px; color: var(--tinta-2); }
.chip:hover { color: var(--tinta); border-color: var(--tinta-suave); }
.chip[aria-pressed="true"] { background: var(--tinta); color: var(--plano); border-color: var(--tinta); }

section.bloco { margin-top: 56px; scroll-margin-top: 72px; }
h2 { margin: 0 0 6px; font: 400 clamp(24px, 3.4vw, 31px)/1.2 var(--serifa); letter-spacing: -.01em; }
.nota { margin: 0 0 18px; font-size: 14.5px; color: var(--tinta-suave); max-width: 68ch; }
.painel { padding: 24px; background: var(--superficie); border: 1px solid var(--borda); border-radius: 20px; }

/* ---- grade de rodas ---- */
.grade { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 12px; }
.cartao { position: relative; padding: 14px 14px 12px; background: var(--superficie); border: 1px solid var(--borda);
          border-radius: 16px; text-align: left; display: flex; flex-direction: column; gap: 6px; }
button.cartao:hover { border-color: var(--tinta-suave); }
.cartao[aria-pressed="true"] { border-color: var(--acento); box-shadow: 0 0 0 3px color-mix(in srgb, var(--acento) 18%, transparent); }
.cartao .topo { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.cartao .tk { font-weight: 600; font-size: 14px; letter-spacing: .04em; }
.cartao .nm { font-size: 13px; color: var(--tinta-suave); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cartao .rodinha svg { display: block; width: 100%; height: auto; }
.cartao .base { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--tinta-2); }
.cartao .base .h { margin-left: auto; font-variant-numeric: tabular-nums; font-weight: 600; color: var(--tinta); }
.cartao.chave { background: transparent; border-style: dashed; }
.cartao.chave p { margin: 0; font-size: 13px; color: var(--tinta-suave); }

/* ---- roda ---- */
.anel { fill: none; stroke: var(--linha); stroke-width: 1; }
.fantasma { fill: var(--linha); fill-opacity: .38; }
.petala { transition: fill-opacity .15s; }
.petala:hover, .petala:focus { fill-opacity: 1 !important; outline: none; }
.rotulo { font: 12.5px var(--sans); letter-spacing: .03em; fill: var(--tinta-2); }
.rotulo.apagado { fill: var(--tinta-suave); opacity: .5; }

/* ---- humor ---- */
.humor-linha { display: grid; grid-template-columns: 150px 1fr 58px; gap: 12px; align-items: center; padding: 4px 6px; border-radius: 8px; }
.humor-linha:hover, .humor-linha:focus-visible { background: var(--superficie-2); outline: none; }
.humor-linha .nm { font-size: 14.5px; color: var(--tinta-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.humor-linha.sel .nm { color: var(--tinta); font-weight: 600; }
.humor-linha .eixo { position: relative; height: 16px; }
.humor-linha .eixo::before { content: ""; position: absolute; left: 50%; top: -4px; bottom: -4px; width: 1px; background: var(--tinta-suave); opacity: .6; }
.humor-linha .barra { position: absolute; top: 3px; height: 10px; }
.humor-linha .barra.pos { left: 50%; border-radius: 0 4px 4px 0; background: var(--pos); }
.humor-linha .barra.neg { right: 50%; border-radius: 4px 0 0 4px; background: var(--neg); }
.humor-linha .val { font-size: 13.5px; text-align: right; font-variant-numeric: tabular-nums; color: var(--tinta); }
.humor-eixo { display: grid; grid-template-columns: 150px 1fr 58px; gap: 12px; font-size: 12px; color: var(--tinta-suave); padding: 6px 6px 0; }
.humor-eixo div { display: flex; justify-content: space-between; }

/* ---- detalhe ---- */
.veredito { display: flex; gap: 20px; align-items: center; margin-bottom: 22px; }
.veredito .txt p { margin: 0; }
.veredito .frase { font: 400 clamp(20px, 3vw, 26px)/1.3 var(--serifa); }
.veredito .sub { margin-top: 8px !important; color: var(--tinta-2); font-size: 15px; }
.duas { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.1fr); gap: 28px; align-items: start; }
.roda-grande svg { width: 100%; max-width: 420px; height: auto; display: block; margin: 0 auto; overflow: visible; }
.tabela { width: 100%; border-collapse: collapse; font-size: 14.5px; }
.tabela th, .tabela td { padding: 8px 6px; border-bottom: 1px solid var(--linha); text-align: left; vertical-align: middle; }
.tabela thead th { font-size: 11.5px; letter-spacing: .08em; text-transform: uppercase; color: var(--tinta-suave); font-weight: 600; }
.tabela tbody tr:last-child th, .tabela tbody tr:last-child td { border-bottom: 0; }
.tabela .rosto-c { width: 38px; padding-right: 0; }
.tabela .num { text-align: right; font-variant-numeric: tabular-nums; color: var(--tinta-2); white-space: nowrap; }
.conj { display: flex; align-items: center; gap: 8px; }
.trilho { flex: 1; height: 8px; border-radius: 4px; background: var(--trilho); min-width: 60px; }
.enche { height: 8px; border-radius: 4px; }
.lado { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-top: 26px; }
.lado figure { margin: 0; padding: 16px; border: 1px solid var(--linha); border-radius: 14px; }
.lado figcaption { font-size: 14px; color: var(--tinta-2); margin-bottom: 6px; }
.lado figcaption strong { color: var(--tinta); display: block; font-weight: 600; }
.lado svg { width: 100%; max-width: 280px; height: auto; display: block; margin: 0 auto; overflow: visible; }

/* ---- linha do tempo ---- */
.serie-legenda { display: flex; gap: 18px; font-size: 13.5px; color: var(--tinta-2); margin: 0 0 6px; }
.serie-legenda span { display: inline-flex; align-items: center; gap: 7px; }
.serie-legenda i { width: 16px; height: 3px; border-radius: 2px; display: inline-block; }
.grafico-tempo svg { width: 100%; height: auto; display: block; overflow: visible; }
.grade-y { stroke: var(--linha); stroke-width: 1; }
.zero { stroke: var(--tinta-suave); stroke-width: 1; }
.eixo-txt { font: 12px var(--sans); fill: var(--tinta-suave); }
.rot-serie { font: 600 12.5px var(--sans); fill: var(--tinta-2); }
.mira { stroke: var(--tinta-suave); stroke-width: 1; stroke-dasharray: 3 3; }
details.tab { margin-top: 12px; font-size: 14px; }
details.tab summary { cursor: pointer; color: var(--tinta-2); }

/* ---- documentos ---- */
.docs { list-style: none; margin: 0; padding: 0; }
.doc { padding: 14px 0; border-top: 1px solid var(--linha); }
.doc:first-child { border-top: 0; }
.doc .meta { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 12.5px; color: var(--tinta-suave); }
.doc .meta .tipo { font-weight: 600; color: var(--tinta-2); }
.doc .tit { margin: 3px 0 2px; font: 400 17.5px/1.35 var(--serifa); }
.doc .tit a { color: var(--tinta); text-decoration: none; }
.doc .tit a:hover { text-decoration: underline; }
.doc .res { margin: 0 0 6px; font-size: 14.5px; color: var(--tinta-2); }
.termos { display: flex; flex-wrap: wrap; gap: 6px; }
.termo { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px 3px 4px; border-radius: 999px;
         background: var(--superficie-2); font-size: 13px; color: var(--tinta-2); }
.termo .v { font-variant-numeric: tabular-nums; color: var(--tinta-suave); }
.porques { margin: 6px 0 0; padding: 0; list-style: none; font-size: 13.5px; color: var(--tinta-suave); }
.mais { margin-top: 12px; padding: 8px 16px; border-radius: 999px; border: 1px solid var(--borda); background: transparent; color: var(--tinta-2); }

/* ---- vieses ---- */
.vies-linha { display: grid; grid-template-columns: 34px 110px 1fr 52px; gap: 10px; align-items: center; padding: 3px 4px; border-radius: 8px; }
.vies-linha:hover, .vies-linha:focus-visible { background: var(--superficie-2); outline: none; }
.vies-linha .fam { font-size: 14.5px; color: var(--tinta-2); }
.vies-linha .val { text-align: right; font-size: 13.5px; font-variant-numeric: tabular-nums; }
.vies-linha .trilho { position: relative; height: 10px; }
.vies-linha .limiar { position: absolute; top: -4px; bottom: -4px; width: 0; border-left: 1px dashed var(--tinta-suave); }
.vies-linha.suspeita .fam::after { content: " ⚠ suspeita"; font-size: 12px; color: var(--acento); font-weight: 600; }
.numeros { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin-top: 20px; }
.numeros div { padding: 14px 16px; border-radius: 14px; background: var(--superficie-2); }
.numeros b { display: block; font: 400 30px/1.1 var(--serifa); font-variant-numeric: tabular-nums; }
.numeros span { font-size: 13.5px; color: var(--tinta-2); }

.metodo ol { margin: 0; padding-left: 20px; color: var(--tinta-2); }
.metodo li { margin-bottom: 8px; }
.metodo li b { color: var(--tinta); font-weight: 600; }
.rodape { margin-top: 56px; padding-top: 18px; border-top: 1px solid var(--linha); font-size: 13.5px; color: var(--tinta-suave); }

.dica { position: fixed; z-index: 20; pointer-events: none; max-width: 300px; padding: 9px 12px; font-size: 13.5px; line-height: 1.45;
        background: var(--superficie); color: var(--tinta); border: 1px solid var(--borda); border-radius: 10px; box-shadow: 0 6px 22px rgba(0,0,0,.16); }
.dica strong { display: block; }

/* ---- estudo de evento ---- */
.ev-topo { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }
.ev-frase { font: 400 clamp(19px, 2.6vw, 23px)/1.4 var(--serifa); margin: 0 0 8px; max-width: 60ch; }
.ev-sub { margin: 0 0 18px; color: var(--tinta-2); font-size: 15px; max-width: 70ch; }
.ev-grafico svg { width: 100%; height: auto; display: block; overflow: visible; }
#evento .serie-legenda { flex-wrap: wrap; gap: 6px 16px; }
#evento .serie-legenda span { white-space: nowrap; }
.banda { stroke: none; }
.marco { stroke: var(--tinta-suave); stroke-width: 1; stroke-dasharray: 2 4; }
.marco-txt { font: 12px var(--sans); fill: var(--tinta-suave); }
.tabela .sig { font-weight: 600; color: var(--tinta); }
.tabela td.dif { color: var(--tinta); }
.ev-tabela { margin-top: 20px; overflow-x: auto; }
.ev-tabela .tabela { min-width: 560px; }
.ev-rodape { margin: 14px 0 0; font-size: 13.5px; color: var(--tinta-suave); max-width: 76ch; }

@media (max-width: 520px) { .grade { grid-template-columns: repeat(2, minmax(0, 1fr)); } .cartao .nm { display: none; } }
@media (max-width: 820px) {
  .duas, .lado { grid-template-columns: 1fr; }
  .humor-linha, .humor-eixo { grid-template-columns: 96px 1fr 50px; }
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
/* ---- logit ---- */
.lg-frase { font: 20px/1.45 var(--serifa); margin: 0 0 8px; max-width: 46ch; }
.lg-sub { margin: 0 0 18px; color: var(--tinta-2); max-width: 68ch; }
.lg-teste { margin: 26px 0 0; padding-top: 22px; border-top: 1px solid var(--linha); }
.lg-teste label { display: block; font-weight: 600; margin-bottom: 4px; }
.lg-teste .nota { margin-bottom: 10px; }
.lg-teste input { width: 100%; box-sizing: border-box; font: inherit; padding: 11px 14px; border-radius: 12px;
                  border: 1px solid var(--borda); background: var(--plano); color: var(--tinta); }
.lg-teste input:focus { outline: 2px solid var(--acento); outline-offset: 1px; }
.lg-etiquetas { margin: 14px 0 4px; }
.lg-etiquetas span { display: inline-block; margin: 0 6px 6px 0; padding: 2px 11px; border-radius: 999px;
                     background: var(--superficie-2); font-size: 13.5px; color: var(--tinta-2); }
.lg-chances { display: flex; gap: 12px; flex-wrap: wrap; margin: 10px 0; }
.lg-chance { background: var(--superficie-2); border-radius: 14px; padding: 12px 16px; flex: 1 1 200px; }
.lg-chance b { display: block; font: 600 26px/1.2 var(--sans); font-variant-numeric: tabular-nums; color: var(--tinta); }
.lg-chance span { font-size: 13.5px; color: var(--tinta-suave); }
.lg-formula { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13.5px; background: var(--superficie-2);
              padding: 10px 12px; border-radius: 10px; overflow-x: auto; white-space: nowrap; }
</style>
</head>
<body>
<main>
  <header class="abertura">
    <p class="marca">Pulso B3</p>
    <h1 id="titulo"></h1>
    <p class="lede">Fatos relevantes, comunicados e releases entregues à CVM, e as manchetes sobre cada empresa, lidos um a um e desenhados na roda de Plutchik. O que a companhia diz de si e o que se diz dela, na mesma régua.</p>
    <p class="cobertura" id="cobertura"></p>
    <div id="alerta"></div>
    <p class="atalhos" id="atalhos" hidden></p>
  </header>

  <div class="filtros" role="toolbar" aria-label="Filtros">
    <div class="grupo" id="filtro-fonte"><span class="rot">Fonte</span></div>
  </div>

  <section class="bloco" aria-labelledby="h-rodas">
    <h2 id="h-rodas">As dez rodas</h2>
    <p class="nota" id="nota-rodas"></p>
    <div class="grade" id="grade"></div>
  </section>

  <section class="bloco" aria-labelledby="h-humor">
    <h2 id="h-humor">O saldo de humor</h2>
    <p class="nota">Alegria e confiança somam, medo, tristeza, nojo e raiva subtraem. Surpresa e antecipação ficam de fora do saldo porque podem ser boas ou ruins. É uma regra fixa aplicada às leituras, não uma segunda opinião do modelo.</p>
    <div class="painel">
      <div id="humor"></div>
      <div class="humor-eixo" aria-hidden="true"><span></span><div id="humor-eixo"></div><span></span></div>
    </div>
  </section>

  <section class="bloco" aria-labelledby="h-detalhe">
    <h2 id="h-detalhe">Uma empresa de perto</h2>
    <p class="nota">Toque numa roda acima para trocar de empresa.</p>
    <div class="painel" id="detalhe"></div>
  </section>

  <section class="bloco" aria-labelledby="h-evento" id="sec-evento" hidden>
    <h2 id="h-evento">Notícia boa vira alta?</h2>
    <p class="nota" id="nota-evento"></p>
    <div class="painel" id="evento"></div>
  </section>

  <section class="bloco" aria-labelledby="h-logit" id="sec-logit" hidden>
    <h2 id="h-logit">O que o mercado ensinou</h2>
    <p class="nota" id="nota-logit"></p>
    <div class="painel" id="logit"></div>
  </section>

  <section class="bloco" aria-labelledby="h-vies">
    <h2 id="h-vies">O que pode estar errado</h2>
    <p class="nota" id="nota-vies"></p>
    <div class="painel">
      <div id="vies"></div>
      <div class="numeros" id="numeros"></div>
    </div>
  </section>

  <section class="bloco metodo" aria-labelledby="h-metodo">
    <h2 id="h-metodo">Como foi feito</h2>
    <p class="nota">Das cinco etapas, uma é probabilística. As outras quatro dão sempre o mesmo resultado para a mesma entrada, e existem para conter a primeira.</p>
    <ol>
      <li><b>Coleta.</b> Documentos eventuais do cadastro IPE da CVM (fatos relevantes, comunicados ao mercado, releases de resultado), com o texto das primeiras páginas do PDF. Manchetes do Google News, mês a mês, só o título e o veículo.</li>
      <li><b>O leitor escolhe.</b> Para cada documento, até oito termos de uma lista fechada de 24, com intensidade e justificativa, ou nenhum, quando o documento é rotina. <span class="natureza">Probabilístico.</span></li>
      <li><b>A validação corta.</b> Termo fora da lista é descartado, intensidade presa entre 0 e 1, um termo por família, no máximo oito.</li>
      <li><b>A agregação resume.</b> Médias por empresa, fonte e mês, documentos protocolares fora das médias, a mesma escala para todas as rodas.</li>
      <li><b>O desenho identifica.</b> Posição fixa, rótulo e rosto por família. A cor ajuda, mas não carrega a identidade sozinha.</li>
    </ol>
  </section>

  <p class="rodape" id="rodape"></p>
</main>
<div class="dica" id="dica" role="tooltip" hidden></div>

<script id="dados" type="application/json">__DADOS__</script>
<script>
(function () {
"use strict";
const D = JSON.parse(document.getElementById("dados").textContent);
const FAM = D.familias;
const POR_ID = Object.fromEntries(FAM.map(f => [f.id, f]));
const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const FONTE_NOME = { todas: "CVM e manchetes", cvm: "só CVM", noticia: "só manchetes" };
const $ = (s, r) => (r || document).querySelector(s);
const esc = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const num = (v, d = 2) => v.toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d });
const sinal = v => (v > 0 ? "+" : v < 0 ? "−" : "") + num(Math.abs(v));
const pct = v => Math.round(v * 100) + "%";
const estado = { fonte: "todas", empresa: (D.empresas.find(e => e.fontes.todas.n > 0) || D.empresas[0])?.ticker };

const escuro = () => {
  const m = document.documentElement.dataset.theme;
  return m ? m === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
};
const cor = f => (escuro() ? f.escura : f.clara);

/* ---------- rostos (os mesmos do Pulso) ---------- */
const TRACOS = {
  alegria: '<path d="M31 45 q7 -9 14 0"/><path d="M55 45 q7 -9 14 0"/><path d="M30 57 q20 20 40 0"/>',
  confianca: '<circle cx="38" cy="45" r="3.2" fill="currentColor" stroke="none"/><circle cx="62" cy="45" r="3.2" fill="currentColor" stroke="none"/><path d="M35 60 q15 11 30 0"/>',
  medo: '<path d="M29 33 q8 -7 16 -2"/><path d="M55 31 q8 -5 16 2"/><circle cx="38" cy="47" r="6.5"/><circle cx="62" cy="47" r="6.5"/><circle cx="38" cy="48.5" r="2.4" fill="currentColor" stroke="none"/><circle cx="62" cy="48.5" r="2.4" fill="currentColor" stroke="none"/><path d="M37 67 q4 -5 7 0 q3 5 6 0 q3 -5 6 0"/><path d="M74 38 q4 7 0 10 q-4 -3 0 -10 z" fill="currentColor" stroke="none" opacity=".55"/>',
  surpresa: '<path d="M29 31 q9 -7 17 -1"/><path d="M54 30 q9 -6 17 1"/><circle cx="38" cy="47" r="5.5" fill="currentColor" stroke="none"/><circle cx="62" cy="47" r="5.5" fill="currentColor" stroke="none"/><circle cx="50" cy="66" r="8"/>',
  tristeza: '<path d="M28 42 q9 -9 17 -7"/><path d="M55 35 q8 -2 17 7"/><circle cx="38" cy="48" r="3.2" fill="currentColor" stroke="none"/><circle cx="62" cy="48" r="3.2" fill="currentColor" stroke="none"/><path d="M33 69 q17 -13 34 0"/><path d="M36 54 q4 7 0 10 q-4 -3 0 -10 z" fill="currentColor" stroke="none" opacity=".65"/>',
  nojo: '<path d="M30 42 L45 46"/><path d="M55 46 L70 42"/><path d="M43 55 q7 -4 14 0"/><path d="M34 66 q5 -6 9 0 q4 6 9 0 q5 -6 9 0"/>',
  raiva: '<path d="M29 34 L46 43"/><path d="M54 43 L71 34"/><circle cx="39" cy="51" r="3.4" fill="currentColor" stroke="none"/><circle cx="61" cy="51" r="3.4" fill="currentColor" stroke="none"/><path d="M34 69 q16 -9 32 0"/>',
  antecipacao: '<path d="M54 32 q9 -7 17 -1"/><circle cx="40" cy="47" r="3.2" fill="currentColor" stroke="none"/><circle cx="64" cy="47" r="3.2" fill="currentColor" stroke="none"/><path d="M34 61 q16 10 30 -3"/>',
};
function rosto(fid, tam) {
  const f = POR_ID[fid]; const c = f ? cor(f) : "currentColor";
  return `<svg width="${tam}" height="${tam}" viewBox="0 0 100 100" aria-hidden="true" style="flex:none;color:var(--tinta)">
    <circle cx="50" cy="50" r="38" fill="${c}" fill-opacity=".18" stroke="${c}" stroke-width="2.5"/>
    <g fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">${TRACOS[fid] || ""}</g></svg>`;
}

/* ---------- a roda ---------- */
const C = 200, R = 132;
const ponto = (a, r) => { const t = a * Math.PI / 180; return [C + r * Math.sin(t), C - r * Math.cos(t)]; };
function petala(a, r) {
  const [px, py] = ponto(a, r), [c1x, c1y] = ponto(a - 21, r * .62), [c2x, c2y] = ponto(a + 21, r * .62);
  return `M${C} ${C} Q${c1x.toFixed(1)} ${c1y.toFixed(1)} ${px.toFixed(1)} ${py.toFixed(1)} Q${c2x.toFixed(1)} ${c2y.toFixed(1)} ${C} ${C} Z`;
}
const ancora = a => { const s = Math.sin(a * Math.PI / 180); return s > .35 ? "start" : s < -.35 ? "end" : "middle"; };
/* vetor: {familia: valor}; escala: valor que enche a pétala; rotulos: escreve os nomes */
function roda(vetor, { escala = 1, rotulos = true, rotulo = "", fonte = 12.5 } = {}) {
  const aneis = [.25, .5, .75, 1].map(k => `<circle cx="${C}" cy="${C}" r="${(R * k).toFixed(1)}" class="anel"/>`).join("");
  const partes = FAM.map(f => {
    const v = vetor[f.id] || 0, k = Math.min(1, v / escala), c = cor(f);
    const viva = v > 0 ? `<path d="${petala(f.angulo, Math.max(R * k, 8))}" fill="${c}" fill-opacity="${(.4 + .45 * k).toFixed(2)}"
        stroke="${c}" stroke-width="2" stroke-linejoin="round" class="petala" tabindex="0" data-fam="${f.id}" data-v="${v}"
        aria-label="${f.nome}: ${num(v)}"></path>` : "";
    const [lx, ly] = ponto(f.angulo, R + 24);
    const txt = rotulos ? `<text x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" text-anchor="${ancora(f.angulo)}" dominant-baseline="middle"
        class="rotulo ${v > 0 ? "" : "apagado"}" style="font-size:${fonte}px">${f.nome}</text>` : "";
    return `<path d="${petala(f.angulo, R)}" class="fantasma"/>${viva}${txt}`;
  }).join("");
  const pad = Math.max(30, fonte * 3), padY = Math.max(0, fonte - 10);
  const vb = rotulos ? `${-pad} ${-padY} ${400 + 2 * pad} ${400 + 2 * padY}` : "60 60 280 280";
  return `<svg viewBox="${vb}" role="img" aria-label="${esc(rotulo)}">${aneis}${partes}</svg>`;
}

/* ---------- dica ---------- */
const dica = $("#dica");
function mostra(html, x, y) {
  dica.innerHTML = html; dica.hidden = false;
  dica.style.left = Math.max(10, Math.min(x + 14, innerWidth - dica.offsetWidth - 10)) + "px";
  dica.style.top = Math.max(10, y - dica.offsetHeight - 12) + "px";
}
const esconde = () => { dica.hidden = true; };
function liga(el, html) {
  el.addEventListener("mousemove", ev => mostra(html(), ev.clientX, ev.clientY));
  el.addEventListener("mouseleave", esconde);
  el.addEventListener("focus", () => { const r = el.getBoundingClientRect(); mostra(html(), r.left + r.width / 2, r.top); });
  el.addEventListener("blur", esconde);
}
function ligaPetalas(caixa, nota) {
  caixa.querySelectorAll(".petala").forEach(p => {
    const f = POR_ID[p.dataset.fam];
    liga(p, () => `<strong>${esc(f.nome)} · ${num(+p.dataset.v)}</strong>${esc(nota(f))}`);
  });
}

/* ---------- cabeçalho ---------- */
function cabecalho() {
  $("#titulo").textContent = `O que as dez maiores da B3 transmitiram em ${D.periodo}`;
  const cv = D.cobertura.cvm, nt = D.cobertura.noticia;
  $("#cobertura").textContent = `${cv.lidos.toLocaleString("pt-BR")} documentos da CVM e ${nt.lidos.toLocaleString("pt-BR")} manchetes lidos por ${D.leitor}` +
    (cv.falhas ? ` · ${cv.falhas === 1 ? "1 PDF não pôde ser lido" : `${cv.falhas} PDFs não puderam ser lidos`}` : "");
  if (D.leitor.startsWith("lexico")) {
    $("#alerta").innerHTML = `<p class="alerta"><strong>Leitura por léxico, não por modelo.</strong> Este painel foi gerado pela linha de base: um dicionário de palavras de mercado que conta ocorrências. Ele é cego a negação, contexto e ironia, e serve para testar o pipeline e para comparar. Rode a análise com o Claude ou a Groq para a leitura de verdade.</p>`;
  } else if (D.leitor.startsWith("claude:sessao")) {
    $("#alerta").innerHTML = `<p class="alerta"><strong>Leitura feita numa conversa com o Claude, sem chave de API.</strong> As manchetes foram lidas pelo título. Os documentos da CVM foram lidos por um trecho de cada um (título e o parágrafo do anúncio), e alguns números de resultado foram conferidos no texto completo. O leitor não viu preços, mas é um modelo treinado com notícias de 2025: pode saber como a ação reagiu. Trate esta leitura como uma segunda opinião, não como medida cega.</p>`;
  }
  // as duas seções do preço ficam no fim da página: o topo aponta para elas
  const atalhos = [
    D.evento && `<a href="#sec-evento">Notícia boa vira alta?</a>, o estudo de evento`,
    D.logit && `<a href="#sec-logit">O que o mercado ensinou</a>, o logit que aprende com o preço e onde dá para testar uma manchete`,
  ].filter(Boolean);
  $("#atalhos").hidden = !atalhos.length;
  $("#atalhos").innerHTML = atalhos.length ? `Mais abaixo: ${atalhos.join(" · ")}.` : "";
  $("#rodape").innerHTML = `Quem leu estes documentos foi ${esc(D.leitor)}. Modelos de linguagem erram com a mesma confiança com que acertam: abra o documento antes de citar uma leitura. Emoções na roda de <strong>Robert Plutchik</strong>, oito famílias em três graus. Documentos: CVM, sistema RAD. Manchetes: Google News, só título e veículo.`;
}

function filtros() {
  const g = $("#filtro-fonte");
  g.querySelectorAll(".chip").forEach(b => b.remove());
  for (const [id, nome] of Object.entries(FONTE_NOME)) {
    const b = document.createElement("button");
    b.type = "button"; b.className = "chip"; b.textContent = nome;
    b.setAttribute("aria-pressed", String(estado.fonte === id));
    b.addEventListener("click", () => { estado.fonte = id; tudo(); });
    g.append(b);
  }
}

/* ---------- grade ---------- */
function grade() {
  $("#nota-rodas").textContent = `Cada pétala é uma família de emoção, sempre na mesma posição. O comprimento é a intensidade média nos documentos de ${FONTE_NOME[estado.fonte]}, na mesma escala para as dez rodas (pétala cheia = ${num(D.escala[estado.fonte])}). O rosto é a família mais forte.`;
  const alvo = $("#grade");
  const chave = `<div class="cartao chave"><div class="rodinha">${roda(Object.fromEntries(FAM.map(f => [f.id, D.escala[estado.fonte] * .6])), { escala: D.escala[estado.fonte], rotulos: true, fonte: 30, rotulo: "Chave das posições" })}</div><p>Chave: onde fica cada família em todas as rodas.</p></div>`;
  alvo.innerHTML = chave + D.empresas.map(e => {
    const r = e.fontes[estado.fonte];
    const dom = r.dominante;
    return `<button type="button" class="cartao" data-tk="${e.ticker}" aria-pressed="${e.ticker === estado.empresa}">
      <div class="topo"><span class="tk">${e.ticker}</span><span class="nm">${esc(e.nome)}</span></div>
      <div class="rodinha">${roda(r.vetor, { escala: D.escala[estado.fonte], rotulos: false, rotulo: `Roda de ${e.nome}` })}</div>
      <div class="base">${dom ? rosto(dom, 26) + `<span>${esc(POR_ID[dom].nome)}</span>` : "<span>sem leitura</span>"}
        <span class="h" title="saldo de humor">${r.humor == null ? "—" : sinal(r.humor)}</span></div>
      <div class="base" style="color:var(--tinta-suave);font-size:12px">${r.n} doc. com emoção${r.n_prot ? ` · ${r.n_prot} protocolares` : ""}</div>
    </button>`;
  }).join("");
  alvo.querySelectorAll("button.cartao").forEach(b => {
    b.addEventListener("click", () => { estado.empresa = b.dataset.tk; tudo(); $("#h-detalhe").scrollIntoView({ behavior: "smooth" }); });
    const e = D.empresas.find(x => x.ticker === b.dataset.tk);
    ligaPetalas(b, f => ` em ${e.nome} · presente em ${pct(e.fontes[estado.fonte].presenca[f.id])} dos documentos`);
  });
}

/* ---------- humor ---------- */
function humorGrafico() {
  const linhas = D.empresas.map(e => ({ e, h: e.fontes[estado.fonte].humor, n: e.fontes[estado.fonte].n }))
    .sort((a, b) => (b.h ?? -9) - (a.h ?? -9));
  const max = Math.max(.2, Math.ceil(Math.max(...linhas.map(l => Math.abs(l.h || 0))) * 20) / 20);
  $("#humor").innerHTML = linhas.map(({ e, h, n }) => {
    const larg = h == null ? 0 : Math.abs(h) / max * 50;
    return `<div class="humor-linha${e.ticker === estado.empresa ? " sel" : ""}" tabindex="0" data-tk="${e.ticker}">
      <span class="nm">${esc(e.nome)}</span>
      <span class="eixo">${h == null ? "" : `<span class="barra ${h >= 0 ? "pos" : "neg"}" style="width:${larg.toFixed(2)}%"></span>`}</span>
      <span class="val">${h == null ? "—" : sinal(h)}</span></div>`;
  }).join("");
  $("#humor-eixo").innerHTML = `<span>−${num(max)} mais negativo</span><span>0</span><span>mais positivo +${num(max)}</span>`;
  $("#humor").querySelectorAll(".humor-linha").forEach(el => {
    const l = linhas.find(x => x.e.ticker === el.dataset.tk);
    liga(el, () => `<strong>${esc(l.e.nome)} · ${l.h == null ? "sem dados" : sinal(l.h)}</strong>média de ${l.n} documento(s) com emoção, ${FONTE_NOME[estado.fonte]}`);
    el.addEventListener("click", () => { estado.empresa = l.e.ticker; tudo(); });
  });
}

/* ---------- linha do tempo ---------- */
function tempo(e) {
  const series = [
    { id: "cvm", nome: "CVM", cor: "var(--serie-1)", dados: e.mensal.cvm },
    { id: "noticia", nome: "Manchetes", cor: "var(--serie-2)", dados: e.mensal.noticia },
  ].filter(s => estado.fonte === "todas" || estado.fonte === s.id).filter(s => s.dados.length);
  if (!series.length) return `<p class="nota">Sem documentos com emoção nesta fonte.</p>`;
  const ano = D.periodo;
  const W = 760, H = 240, ml = 44, mr = 92, mt = 14, mb = 28;
  const todos = series.flatMap(s => s.dados.map(d => Math.abs(d.humor)));
  const max = Math.max(.2, Math.ceil(Math.max(...todos) * 10) / 10);
  const x = i => ml + (W - ml - mr) * i / 11;
  const y = v => mt + (H - mt - mb) * (1 - (v + max) / (2 * max));
  const marcas = [-max, -max / 2, 0, max / 2, max];
  let svg = marcas.map(v => `<line x1="${ml}" x2="${W - mr}" y1="${y(v)}" y2="${y(v)}" class="${v === 0 ? "zero" : "grade-y"}"/>
    <text x="${ml - 8}" y="${y(v) + 4}" text-anchor="end" class="eixo-txt">${v === 0 ? "0" : sinal(v)}</text>`).join("");
  svg += MESES.map((m, i) => `<text x="${x(i)}" y="${H - 6}" text-anchor="middle" class="eixo-txt">${m}</text>`).join("");
  const rotulosFim = [];
  for (const s of series) {
    const porMes = Object.fromEntries(s.dados.map(d => [+d.mes.slice(5) - 1, d]));
    let caminho = "", aberto = false;
    for (let i = 0; i < 12; i++) {
      const d = porMes[i];
      if (!d) { aberto = false; continue; }
      caminho += `${aberto ? "L" : "M"}${x(i).toFixed(1)} ${y(d.humor).toFixed(1)} `; aberto = true;
    }
    svg += `<path d="${caminho}" fill="none" stroke="${s.cor}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
    svg += Object.entries(porMes).map(([i, d]) => `<circle cx="${x(+i)}" cy="${y(d.humor)}" r="4" fill="${s.cor}" stroke="var(--superficie)" stroke-width="2"/>`).join("");
    const ult = s.dados[s.dados.length - 1], iu = +ult.mes.slice(5) - 1;
    rotulosFim.push({ nome: s.nome, x: x(iu) + 10, y: y(ult.humor) });
  }
  if (rotulosFim.length === 2 && Math.abs(rotulosFim[0].y - rotulosFim[1].y) < 16) {
    const [a, b] = rotulosFim[0].y < rotulosFim[1].y ? rotulosFim : [rotulosFim[1], rotulosFim[0]];
    a.y -= 8; b.y += 8;
  }
  svg += rotulosFim.map(r => `<text x="${r.x}" y="${r.y + 4}" class="rot-serie">${r.nome}</text>`).join("");
  svg += `<line id="mira" class="mira" y1="${mt}" y2="${H - mb}" x1="0" x2="0" visibility="hidden"/>
    <rect id="alvo-tempo" x="${ml - 10}" y="${mt}" width="${W - ml - mr + 20}" height="${H - mt - mb}" fill="transparent"/>`;
  const tabela = `<details class="tab"><summary>Ver em tabela</summary><table class="tabela"><thead><tr><th>Mês</th>${series.map(s => `<th class="num">${s.nome}</th><th class="num">doc.</th>`).join("")}</tr></thead><tbody>${
    MESES.map((m, i) => `<tr><th>${m}/${ano}</th>${series.map(s => { const d = s.dados.find(q => +q.mes.slice(5) - 1 === i); return `<td class="num">${d ? sinal(d.humor) : "—"}</td><td class="num">${d ? d.n : 0}</td>`; }).join("")}</tr>`).join("")
  }</tbody></table></details>`;
  const legenda = `<p class="serie-legenda">${series.map(s => `<span><i style="background:${s.cor}"></i>${s.nome}</span>`).join("")}</p>`;
  return { html: `${legenda}<div class="grafico-tempo"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Saldo de humor mês a mês de ${esc(e.nome)}">${svg}</svg></div>${tabela}`, series, x, W, ml, mr };
}
function ligaTempo(caixa, t) {
  const svg = caixa.querySelector(".grafico-tempo svg"); if (!svg) return;
  const mira = svg.querySelector("#mira"), alvo = svg.querySelector("#alvo-tempo");
  alvo.addEventListener("mousemove", ev => {
    const r = svg.getBoundingClientRect();
    const px = (ev.clientX - r.left) * t.W / r.width;
    const i = Math.max(0, Math.min(11, Math.round((px - t.ml) / ((t.W - t.ml - t.mr) / 11))));
    mira.setAttribute("x1", t.x(i)); mira.setAttribute("x2", t.x(i)); mira.setAttribute("visibility", "visible");
    const linhas = t.series.map(s => { const d = s.dados.find(q => +q.mes.slice(5) - 1 === i);
      return `${s.nome}: ${d ? `${sinal(d.humor)} (${d.n} doc.)` : "sem documentos"}`; });
    mostra(`<strong>${MESES[i]}/${D.periodo}</strong>${linhas.map(esc).join("<br>")}`, ev.clientX, ev.clientY);
  });
  alvo.addEventListener("mouseleave", () => { mira.setAttribute("visibility", "hidden"); esconde(); });
}

/* ---------- detalhe ---------- */
let mostrando = 15;
function detalhe() {
  const e = D.empresas.find(x => x.ticker === estado.empresa);
  if (!e) return;
  const r = e.fontes[estado.fonte];
  const dom = r.dominante ? POR_ID[r.dominante] : null;
  const ordem = FAM.slice().sort((a, b) => r.vetor[b.id] - r.vetor[a.id]);
  const linhasTabela = ordem.map(f => `<tr>
      <td class="rosto-c">${rosto(f.id, 30)}</td><th scope="row">${esc(f.nome)}</th>
      <td><div class="conj"><div class="trilho"><div class="enche" style="width:${Math.min(100, r.vetor[f.id] / D.escala[estado.fonte] * 100).toFixed(1)}%;background:${cor(f)}"></div></div>
        <span class="num">${num(r.vetor[f.id])}</span></div></td>
      <td class="num">${pct(r.presenca[f.id])}</td></tr>`).join("");
  const t = tempo(e);
  const lado = estado.fonte === "todas" ? `<div class="lado">
      <figure><figcaption><strong>O que a empresa diz</strong>${e.fontes.cvm.n} documentos da CVM com emoção</figcaption>${roda(e.fontes.cvm.vetor, { escala: D.escala.comparacao, rotulo: "Roda da CVM" })}</figure>
      <figure><figcaption><strong>O que se diz dela</strong>${e.fontes.noticia.n} manchetes com emoção</figcaption>${roda(e.fontes.noticia.vetor, { escala: D.escala.comparacao, rotulo: "Roda das manchetes" })}</figure>
    </div><p class="nota" style="margin-top:8px">As duas rodas usam a mesma régua (pétala cheia = ${num(D.escala.comparacao)}).</p>` : "";
  const docs = e.docs.filter(d => estado.fonte === "todas" || d.fonte === estado.fonte);

  $("#detalhe").innerHTML = `
    <div class="veredito">${dom ? rosto(dom.id, 88) : ""}
      <div class="txt"><p class="frase">${dom ? `Em ${D.periodo}, ${esc(e.nome)} transmitiu sobretudo ${esc(dom.nome)}.` : `Sem documentos com emoção para ${esc(e.nome)} nesta fonte.`}</p>
      <p class="sub">${r.diade ? `A combinação que mais apareceu: ${esc(r.diade.frase)}, em ${r.diade.n} documento(s).` : "Nenhuma díade disparou: em nenhum documento duas famílias vizinhas passaram de 0,5 juntas."}
      Saldo de humor ${r.humor == null ? "—" : sinal(r.humor)}, em ${r.n} documento(s) com emoção${r.n_prot ? ` e ${r.n_prot} protocolares` : ""}.</p></div></div>
    <div class="duas">
      <div class="roda-grande" id="roda-grande">${roda(r.vetor, { escala: D.escala[estado.fonte], rotulo: `Roda de ${e.nome}` })}</div>
      <table class="tabela"><caption class="nota" style="text-align:left">Os mesmos números da roda. Média é a intensidade média por documento (ausência conta zero); presença é a fração de documentos em que a família aparece.</caption>
        <thead><tr><th><span class="oculto">Rosto</span></th><th>Família</th><th>Média</th><th class="num">Presença</th></tr></thead><tbody>${linhasTabela}</tbody></table>
    </div>
    ${lado}
    <h3 style="font:400 21px var(--serifa);margin:34px 0 4px">Mês a mês</h3>
    <p class="nota">Saldo de humor médio dos documentos de cada mês. Mês sem documento fica sem ponto.</p>
    ${typeof t === "string" ? t : t.html}
    <h3 style="font:400 21px var(--serifa);margin:34px 0 4px">Os documentos</h3>
    <p class="nota">Todos os documentos da CVM com emoção e as manchetes de leitura mais forte, do mais recente ao mais antigo. O porquê de cada termo foi escrito pelo leitor.</p>
    <ul class="docs" id="docs"></ul>
    <button type="button" class="mais" id="mais" hidden>Mostrar mais</button>`;

  ligaPetalas($("#roda-grande"), f => ` · presente em ${pct(r.presenca[f.id])} dos documentos`);
  $("#detalhe").querySelectorAll(".lado figure").forEach((fig, i) => {
    const fr = i === 0 ? e.fontes.cvm : e.fontes.noticia;
    ligaPetalas(fig, f => ` · presente em ${pct(fr.presenca[f.id])} dos documentos`);
  });
  if (typeof t !== "string") ligaTempo($("#detalhe"), t);

  const desenhaDocs = () => {
    $("#docs").innerHTML = docs.slice(0, mostrando).map(d => `<li class="doc">
      <div class="meta"><span class="tipo">${esc(d.categoria)}</span><span>${d.data.split("-").reverse().join("/")}</span>
        <span>${esc(d.veiculo || "")}</span><span>humor ${sinal(d.humor)}</span>${d.truncado ? "<span>leitura parcial do PDF</span>" : ""}</div>
      <p class="tit"><a href="${esc(d.url)}" target="_blank" rel="noopener">${esc(d.titulo)}</a></p>
      ${d.resumo ? `<p class="res">${esc(d.resumo)}</p>` : ""}
      <div class="termos">${d.sent.map(([t, f, v]) => `<span class="termo">${rosto(f, 20)}${esc(t)} <span class="v">${num(v)}</span></span>`).join("")}</div>
      ${d.sent.some(s => s[3]) ? `<ul class="porques">${d.sent.filter(s => s[3]).map(([t, , , p]) => `<li><b>${esc(t)}</b>: ${esc(p)}</li>`).join("")}</ul>` : ""}
    </li>`).join("") || `<li class="doc nota">Nenhum documento com emoção nesta fonte.</li>`;
    $("#mais").hidden = docs.length <= mostrando;
  };
  $("#mais").addEventListener("click", () => { mostrando += 15; desenhaDocs(); });
  desenhaDocs();
}

/* ---------- vieses ---------- */
function vieses() {
  const v = D.vieses[estado.fonte];
  const lim = D.limiar_enchimento;
  $("#nota-vies").textContent = `No Pulso, surpresa apareceu em seis de seis músicas: era enchimento do modelo, não emoção da letra. Este quadro procura o mesmo defeito. Família presente em mais de ${pct(lim)} dos documentos com emoção (linha tracejada) merece desconfiança antes de virar conclusão.`;
  const ordem = FAM.slice().sort((a, b) => v.presenca[b.id] - v.presenca[a.id]);
  $("#vies").innerHTML = ordem.map(f => `<div class="vies-linha${v.suspeitas.includes(f.id) ? " suspeita" : ""}" tabindex="0" data-f="${f.id}">
      ${rosto(f.id, 28)}<span class="fam">${esc(f.nome)}</span>
      <span class="trilho"><span class="enche" style="display:block;height:10px;width:${(v.presenca[f.id] * 100).toFixed(1)}%;background:${cor(f)}"></span><span class="limiar" style="left:${lim * 100}%"></span></span>
      <span class="val">${pct(v.presenca[f.id])}</span></div>`).join("");
  $("#vies").querySelectorAll(".vies-linha").forEach(el => {
    const f = POR_ID[el.dataset.f];
    liga(el, () => `<strong>${esc(f.nome)} · ${pct(v.presenca[f.id])}</strong>dos ${v.n_ativos} documentos com emoção, ${FONTE_NOME[estado.fonte]}`);
  });
  const cv = D.cobertura;
  $("#numeros").innerHTML = `
    <div><b>${pct(v.protocolar)}</b><span>dos documentos lidos foram julgados protocolares, sem emoção</span></div>
    <div><b>${v.descartados}</b><span>termos devolvidos fora do vocabulário e descartados pela validação</span></div>
    <div><b>${cv.cvm.falhas}</b><span>PDFs da CVM que não puderam ser lidos (imagem, tamanho ou falha de rede)</span></div>
    <div><b>${(cv.cvm.total - cv.cvm.lidos - cv.cvm.falhas) + (cv.noticia.total - cv.noticia.lidos)}</b><span>documentos coletados que ainda não foram lidos</span></div>`;
}

/* ---------- estudo de evento ---------- */
const EV_COR = { bom: "var(--pos)", neutro: "var(--tinta-suave)", ruim: "var(--neg)" };
const EV_NOME = { bom: "dias de notícia boa", neutro: "dias neutros", ruim: "dias de notícia ruim" };
const EV_CURTO = { bom: "boas", neutro: "neutras", ruim: "ruins" };
const pp = (v, d = 2) => v == null ? "—" : (v > 0 ? "+" : v < 0 ? "−" : "") + num(Math.abs(v * 100), d) + "%";
const forte = st => st && st.t != null && Math.abs(st.t) >= 1.96;
estado.variante = "noticia";

function eventoGrafico(V, E, largura) {
  const [k0, k1] = E.janela, dias = k1 - k0 + 1;
  // O viewBox acompanha a largura real: texto de 12 unidades fica com 12px também no celular.
  const W = Math.round(Math.max(320, Math.min(760, largura || 760))), estreito = W < 560;
  const H = estreito ? 280 : 300, ml = estreito ? 46 : 52, mr = estreito ? 84 : 96, mt = 16, mb = 34;
  const gs = ["bom", "neutro", "ruim"].filter(g => V.grupos[g].n);
  const vals = gs.flatMap(g => { const G = V.grupos[g]; return [...G.car, ...(g === "neutro" ? [] : [...G.lo, ...G.hi])]; }).filter(v => v != null);
  let lo = Math.min(0, ...vals), hi = Math.max(0, ...vals);
  const passo = [0.0025, 0.005, 0.01, 0.02, 0.05].find(p => (hi - lo) / p <= 6) || 0.1;
  lo = Math.floor(lo / passo) * passo; hi = Math.ceil(hi / passo) * passo;
  const x = j => ml + (W - ml - mr) * j / (dias - 1);
  const y = v => mt + (H - mt - mb) * (hi - v) / (hi - lo);
  let svg = "";
  for (let v = lo; v <= hi + 1e-9; v += passo) {
    const z = Math.abs(v) < 1e-9;
    svg += `<line x1="${ml}" x2="${W - mr}" y1="${y(v)}" y2="${y(v)}" class="${z ? "zero" : "grade-y"}"/><text x="${ml - 8}" y="${y(v) + 4}" text-anchor="end" class="eixo-txt">${z ? "0" : pp(v, passo < 0.01 ? 2 : 1)}</text>`;
  }
  for (let k = k0; k <= k1; k++) if (k % (estreito ? 10 : 5) === 0 || k === k0)
    svg += `<text x="${x(k - k0)}" y="${H - 12}" text-anchor="middle" class="eixo-txt">${k > 0 ? "+" + k : k}</text>`;
  svg += `<text x="${(ml + W - mr) / 2}" y="${H}" text-anchor="middle" class="eixo-txt">pregões em relação à notícia</text>`;
  svg += `<line x1="${x(-k0)}" x2="${x(-k0)}" y1="${mt}" y2="${H - mb}" class="marco"/><text x="${x(-k0) + 6}" y="${mt + 10}" class="marco-txt">dia da notícia</text>`;
  for (const g of ["bom", "ruim"]) {
    const G = V.grupos[g]; if (!G.n) continue;
    const pts = G.lo.map((v, j) => v == null ? null : [x(j), y(G.hi[j]), y(v)]).filter(Boolean);
    if (pts.length > 1) svg += `<path class="banda" fill="${EV_COR[g]}" fill-opacity=".13" d="M${pts.map(p => `${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(" L")} L${pts.slice().reverse().map(p => `${p[0].toFixed(1)} ${p[2].toFixed(1)}`).join(" L")} Z"/>`;
  }
  const fim = [];
  for (const g of gs) {
    const G = V.grupos[g];
    const d = G.car.map((v, j) => `${j ? "L" : "M"}${x(j).toFixed(1)} ${y(v).toFixed(1)}`).join(" ");
    svg += `<path d="${d}" fill="none" stroke="${EV_COR[g]}" stroke-width="${g === "neutro" ? 1.5 : 2.25}" ${g === "neutro" ? 'stroke-dasharray="4 3"' : ""} stroke-linejoin="round"/>`;
    fim.push({ g, y: y(G.car[dias - 1]) });
  }
  fim.sort((a, b) => a.y - b.y);
  for (let i = 1; i < fim.length; i++) if (fim[i].y - fim[i - 1].y < 15) fim[i].y = fim[i - 1].y + 15;
  svg += fim.map(f => `<text x="${W - mr + 8}" y="${f.y + 4}" class="rot-serie" style="fill:${EV_COR[f.g]}">${EV_CURTO[f.g]} (${V.grupos[f.g].n})</text>`).join("");
  svg += `<line id="ev-mira" class="mira" y1="${mt}" y2="${H - mb}" x1="0" x2="0" visibility="hidden"/>
    <rect id="ev-alvo" x="${ml - 8}" y="${mt}" width="${W - ml - mr + 16}" height="${H - mt - mb}" fill="transparent"/>`;
  return { svg: `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Retorno anormal acumulado, de ${k0} a +${k1} pregões, por tipo de notícia">${svg}</svg>`, x, W, ml, mr, dias, k0, gs };
}

const MIN_DIAS = 20;
function evento() {
  const E = D.evento, sec = $("#sec-evento");
  if (!E) { sec.hidden = true; return; }
  sec.hidden = false;
  const V = E.variantes[estado.variante];
  $("#nota-evento").innerHTML = `Para cada empresa e pregão, a média do saldo de humor do que saiu sobre ela. Dia com saldo de ${sinal(E.limiar)} ou mais é <b>bom</b>, de ${sinal(-E.limiar)} ou menos é <b>ruim</b>. O que se mede é o retorno <b>anormal</b>: o que a ação rendeu além do que o Ibovespa explicaria naquele dia, por um modelo de mercado estimado em ${E.estimacao[0].slice(0, 4)}. Manchete publicada a partir das ${E.corte_hora}h conta para o pregão seguinte, mas o Google quase nunca informa a hora real: na prática, vale o pregão da data da manchete, e parte delas pode ter saído depois do fechamento.`;

  // com um punhado de dias num dos lados, um episódio só decide a média e o t engana
  const menor = Math.min(V.grupos.bom.n, V.grupos.ruim.n), poucos = menor < MIN_DIAS;
  const passa = st => forte(st) && !poucos;
  const J = Object.fromEntries(V.janelas.map(j => [j.id, j]));
  const principal = estado.variante === "cvm" ? J.d1 : J.dia;
  const diz = st => poucos ? `mas são só ${menor} dias de notícia ${V.grupos.ruim.n <= V.grupos.bom.n ? "ruim" : "boa"}, e com tão poucos um único episódio decide a média` : forte(st) ? "uma diferença que passa do ruído estatístico" : "dentro do ruído: não dá para separar do acaso";
  let frase, sub;
  if (!V.grupos.bom.n || !V.grupos.ruim.n) {
    frase = "Poucos dias com notícia boa ou ruim nesta fonte para comparar.";
    sub = "";
  } else {
    frase = `${estado.variante === "cvm" ? "No dia e no seguinte" : "No dia"}, a ação rendeu ${pp(principal.bom.m)} além do esperado depois de notícia boa e ${pp(principal.ruim.m)} depois de notícia ruim: ${pp(principal.dif.m)} de diferença, ${diz(principal.dif)}.`;
    const antes = J.antes.dif, semana = J.semana.dif;
    const acum = poucos ? `As janelas mais longas sofrem do mesmo problema: leia a tabela como descrição, não como teste.` : `Em uma semana, a diferença acumulada é de ${pp(semana.m)}, ${forte(semana) ? "acima do ruído" : "dentro do ruído"}; em um mês, ${pp(J.mes.dif.m)}, ${forte(J.mes.dif) ? "acima do ruído" : "dentro do ruído"}.`;
    // Indício, não teste: o preço dos dias "bons" já vinha subindo antes da notícia.
    const andava = antes.t != null && antes.t >= 1 && (semana.m ?? 0) > 0;
    sub = acum + " " + (andava
      ? `<b>Mas repare na linha antes do dia zero:</b> nos cinco pregões <i>anteriores</i>, as ações das notícias boas já rendiam ${pp(antes.m)} a mais que as das ruins. Quando o preço anda antes da notícia, a notícia está descrevendo o movimento, não causando.`
      : `Nos cinco pregões anteriores a diferença era de ${pp(antes.m)}, sem sinal claro de que o preço andasse antes.`);
  }

  const botoes = Object.entries(E.variantes).map(([id, v]) =>
    `<button type="button" class="chip" data-var="${id}" aria-pressed="${id === estado.variante}">${esc(v.nome)}</button>`).join("");
  const G = eventoGrafico(V, E, $("#evento").clientWidth - 50);
  const celula = st => st.m == null ? `<td class="num">—</td>` : `<td class="num">${pp(st.m)}</td>`;
  const linhas = V.janelas.map(j => `<tr><th>${esc(j.nome)} <span class="eixo-txt">[${j.de > 0 ? "+" + j.de : j.de}, ${j.ate > 0 ? "+" + j.ate : j.ate}]</span></th>
    ${celula(j.bom)}${celula(j.neutro)}${celula(j.ruim)}
    <td class="num dif ${passa(j.dif) ? "sig" : ""}">${pp(j.dif.m)}${passa(j.dif) ? " *" : ""}</td>
    <td class="num">${j.dif.ep == null ? "—" : "± " + num(1.96 * j.dif.ep * 100) + "%"}</td>
    <td class="num">${j.dif.t == null ? "—" : num(j.dif.t)}</td></tr>`).join("");
  const tabela = `<div class="ev-tabela"><table class="tabela"><caption class="oculto">Retorno anormal acumulado médio por janela</caption>
    <thead><tr><th>Janela</th><th class="num">boas</th><th class="num">neutras</th><th class="num">ruins</th><th class="num">boas − ruins</th><th class="num">IC 95%</th><th class="num">t</th></tr></thead>
    <tbody>${linhas}</tbody></table></div>`;
  const porEmpresa = `<details class="tab"><summary>Por empresa: dia e seguinte</summary><table class="tabela"><thead><tr><th>Empresa</th><th class="num">beta</th><th class="num">dias bons</th><th class="num">depois de boa</th><th class="num">dias ruins</th><th class="num">depois de ruim</th></tr></thead><tbody>${
    V.empresas.map(e => `<tr><th>${esc(e.nome)}</th><td class="num">${e.beta == null ? "—" : num(e.beta)}</td><td class="num">${e.bom.n}</td><td class="num">${pp(e.bom.car01)}</td><td class="num">${e.ruim.n}</td><td class="num">${pp(e.ruim.car01)}</td></tr>`).join("")
  }</tbody></table><p class="ev-rodape">Por empresa os grupos são pequenos: leia como descrição, não como teste.</p></details>`;
  const caminho = `<details class="tab"><summary>Ver a curva em tabela</summary><table class="tabela"><thead><tr><th>Pregão</th>${G.gs.map(g => `<th class="num">${EV_CURTO[g]}</th>`).join("")}</tr></thead><tbody>${
    Array.from({ length: G.dias }, (_, j) => `<tr><th>${j + G.k0 > 0 ? "+" : ""}${j + G.k0}</th>${G.gs.map(g => `<td class="num">${pp(V.grupos[g].car[j])}</td>`).join("")}</tr>`).join("")
  }</tbody></table></details>`;
  const lexico = D.leitor.startsWith("lexico") ? `<p class="alerta"><strong>Com o léxico, este teste está viciado de saída.</strong> O dicionário conta palavras como “sobe”, “dispara”, “cai” e “despenca”, que descrevem o próprio preço. Uma manchete “Ação X dispara” vira notícia boa porque a ação subiu, e o estudo encontra o que ele mesmo pôs lá. A variante sem essas manchetes é a que vale olhar, e mesmo ela só fica séria com a leitura de um modelo.</p>` : "";

  $("#evento").innerHTML = `${lexico}<div class="ev-topo" role="group" aria-label="O que conta como notícia">${botoes}</div>
    <p class="ev-frase">${frase}</p><p class="ev-sub">${sub}</p>
    <p class="serie-legenda">${G.gs.map(g => `<span><i style="background:${EV_COR[g]}"></i>${EV_NOME[g]}</span>`).join("")}<span><i style="background:var(--tinta-suave);opacity:.3;height:10px"></i>faixa de 95%</span></p>
    <div class="ev-grafico">${G.svg}</div>
    ${tabela}
    <p class="ev-rodape">Retorno anormal acumulado a partir de cinco pregões antes, em pontos percentuais, médio por grupo. * diferença com |t| ≥ 1,96${poucos ? ", que aqui não marcamos por haver poucos dias" : ""}. Erro padrão agrupado por data, porque dez empresas no mesmo dia de mercado ruim não são dez observações independentes. Janelas de uma semana e um mês se sobrepõem entre eventos da mesma empresa: lá o intervalo é otimista. ${E.manchetes_que_narram_preco.toLocaleString("pt-BR")} manchetes com emoção falam do próprio preço (sobe, cai, Ibovespa, %…) e saem da variante limpa.</p>
    ${caminho}${porEmpresa}`;

  $("#evento").querySelectorAll("[data-var]").forEach(b => b.addEventListener("click", () => { estado.variante = b.dataset.var; evento(); }));
  const svg = $("#evento .ev-grafico svg"), mira = svg.querySelector("#ev-mira");
  svg.querySelector("#ev-alvo").addEventListener("mousemove", ev => {
    const r = svg.getBoundingClientRect();
    const px = (ev.clientX - r.left) * G.W / r.width;
    const j = Math.max(0, Math.min(G.dias - 1, Math.round((px - G.ml) / ((G.W - G.ml - G.mr) / (G.dias - 1)))));
    mira.setAttribute("x1", G.x(j)); mira.setAttribute("x2", G.x(j)); mira.setAttribute("visibility", "visible");
    const k = j + G.k0;
    const ls = G.gs.map(g => { const Q = V.grupos[g]; return `${EV_CURTO[g]}: ${pp(Q.car[j])}${Q.lo[j] != null && g !== "neutro" ? ` (${pp(Q.lo[j])} a ${pp(Q.hi[j])})` : ""}`; });
    mostra(`<strong>${k === 0 ? "dia da notícia" : `${k > 0 ? "+" : ""}${k} pregão${Math.abs(k) > 1 ? "s" : ""}`}</strong>${ls.map(esc).join("<br>")}`, ev.clientX, ev.clientY);
  });
  svg.querySelector("#ev-alvo").addEventListener("mouseleave", () => { mira.setAttribute("visibility", "hidden"); esconde(); });
}

// ---- o logit pequeno, refeito no navegador ----
const LG_NOME = { resultado: "resultado", proventos: "proventos", governo: "governo" };
const nomeVar = v => POR_ID[v] ? POR_ID[v].nome : "notícia de " + LG_NOME[v];
const estrelas = p => p < .01 ? "***" : p < .05 ? "**" : p < .10 ? "*" : "";
const pontos = v => (v > 0 ? "+" : v < 0 ? "−" : "") + num(Math.abs(v), 1);
const logistica = z => 1 / (1 + Math.exp(-z));
const normalizaJS = t => String(t || "").trim().toLowerCase().normalize("NFD").replace(/\p{Mn}/gu, "");
const LG = D.logit ? {
  lexico: D.logit.lexico.map(([p, t]) => [new RegExp(p, "g"), t]),
  tipos: Object.entries(D.logit.tipos).map(([v, p]) => [v, new RegExp(p)]),
  narra: new RegExp(D.logit.narra_preco),
} : null;

// as mesmas contas de leitor.LeitorLexico e aprende.variaveis
function variaveisJS(titulo) {
  const t = normalizaJS(titulo), x = {}, achados = [];
  D.logit.variaveis.forEach(v => { x[v] = 0; });
  const contagem = {};
  LG.lexico.forEach(([rx, termo]) => { const n = (t.match(rx) || []).length; if (n) contagem[termo] = (contagem[termo] || 0) + n; });
  Object.entries(contagem).forEach(([termo, n]) => {
    const [fam, grau] = D.logit.termos[termo];
    const i = Math.round(Math.min(1, D.logit.intensidades[grau] + 0.03 * (n - 1)) * 100) / 100;
    if (i > x[fam]) x[fam] = i;
  });
  FAM.forEach(f => { if (x[f.id] > 0) achados.push(`${f.nome} ${num(x[f.id])}`); });
  LG.tipos.forEach(([v, rx]) => { if (rx.test(t)) { x[v] = 1; achados.push("notícia de " + LG_NOME[v]); } });
  return { x, achados, narra: LG.narra.test(t) };
}
const chance = (m, x) => logistica(m.constante + D.logit.variaveis.reduce((s, v) => s + m.coef[v].b * x[v], 0));

function logit() {
  const L = D.logit, sec = $("#sec-logit");
  if (!L) { sec.hidden = true; return; }
  sec.hidden = false;
  const M = L.modelos;
  const prever = M.find(m => m.alvo === "seguinte");
  const descrever = M.find(m => m.alvo === "mesmo" && !m.limpo) || M.find(m => m.alvo === "mesmo");
  const rotulo = m => `${m.alvo === "seguinte" ? "prever" : "descrever"} (${m.limpo ? "limpo" : "todas"})`;
  const sig = (m, p) => L.variaveis.filter(v => m.coef[v].p_efeito < p);

  $("#nota-logit").innerHTML = `Aqui ninguém diz ao modelo o que é notícia boa: quem ensina é o preço. Cada manchete vira onze números, as oito emoções lidas pelo léxico (de 0 a 1) e três tipos de notícia achados no título (vale 1 ou 0). Um logit comum aprende, com as manchetes de ${L.treino[0]} a ${L.treino[1]}, quanto cada um muda a chance de a ação subir além do que o Ibovespa explicaria. Depois o modelo é testado uma única vez em ${L.teste}. <b>Prever</b> olha o pregão seguinte à manchete; <b>descrever</b>, o pregão da própria manchete. <b>Limpo</b> tira as manchetes que narram o preço.`;

  const sp = sig(prever, .05), sd = sig(descrever, .05);
  const frase = sp.length
    ? `Para prever o pregão seguinte, só ${sp.map(nomeVar).join(", ")} passa${sp.length > 1 ? "m" : ""} do ruído, e no teste de ${L.teste} o modelo acerta ${prever.auc_teste >= .55 ? "um pouco melhor que" : "quase tanto quanto"} uma moeda (AUC ${num(prever.auc_teste, 3)}).`
    : `Nenhuma das onze variáveis ajuda a prever o pregão seguinte. No teste de ${L.teste}, o modelo acerta tanto quanto uma moeda (AUC ${num(prever.auc_teste, 3)}, e 0,5 é a moeda).`;
  const sub = sd.length
    ? `No próprio dia, ${sd.map(v => `${nomeVar(v)} muda a chance de alta em ${pontos(descrever.coef[v].efeito)} pontos quando vai de 0 a 1`).join("; ")}. É a manchete descrevendo o dia, não antecipando${sd.includes("tristeza") ? ": o léxico lê palavras como “cai” e “queda” como tristeza" : ""}. Juntas, as onze variáveis têm pseudo R² de ${num(descrever.pseudo_r2, 4)}, ou seja, quase nada.`
    : `Nem no próprio dia alguma variável passa do ruído. Juntas, as onze têm pseudo R² de ${num(descrever.pseudo_r2, 4)}, ou seja, quase nada.`;

  const cab = M.map(m => `<th class="num">${rotulo(m)}</th>`).join("");
  const linhas = L.variaveis.map(v => `<tr><th>${esc(nomeVar(v))}</th><td class="num">${num(M[0].presenca[v] * 100, 1)}%</td>${
    M.map(m => { const c = m.coef[v], e = estrelas(c.p_efeito); return `<td class="num ${c.p_efeito < .05 ? "sig" : ""}">${pontos(c.efeito)}${e ? " " + e : ""}</td>`; }).join("")}</tr>`).join("");
  const rodape = [["manchetes no treino", m => m.n_treino.toLocaleString("pt-BR")], ["pseudo R² (treino)", m => num(m.pseudo_r2, 4)],
    [`AUC no teste de ${L.teste}`, m => num(m.auc_teste, 3)]].map(([n, f]) => `<tr><th>${n}</th><td></td>${M.map(m => `<td class="num">${f(m)}</td>`).join("")}</tr>`).join("");
  const tabela = `<div class="ev-tabela"><table class="tabela"><caption class="oculto">Efeito de cada variável na chance de alta, em pontos percentuais</caption>
    <thead><tr><th>Variável</th><th class="num">presente em</th>${cab}</tr></thead><tbody>${linhas}${rodape}</tbody></table></div>
    <p class="ev-rodape">Efeito marginal médio: quantos pontos percentuais a chance de alta muda quando a variável vai de 0 a 1. Na prática o léxico dá 0,35, 0,60 ou 0,85, então o efeito de uma manchete real é uma fração disso. * p &lt; 0,10 · ** p &lt; 0,05 · *** p &lt; 0,01, com erro padrão agrupado por pregão. Presença medida nas manchetes do treino do modelo de prever. AUC é a chance de uma manchete seguida de alta ter nota maior que uma seguida de queda: 0,5 é moeda.</p>`;
  const formula = `<details class="tab"><summary>Ver a conta</summary>
    <p class="nota" style="margin-top:10px">A chance de alta é 1 / (1 + e<sup>−z</sup>), com z = constante + soma de coeficiente × variável. Os coeficientes abaixo estão na escala do logit (log da razão de chances), não em pontos percentuais.</p>
    <table class="tabela"><thead><tr><th>Termo</th>${cab}</tr></thead><tbody>
    <tr><th>constante</th>${M.map(m => `<td class="num">${num(m.constante, 3)}</td>`).join("")}</tr>
    ${L.variaveis.map(v => `<tr><th>${esc(nomeVar(v))}</th>${M.map(m => `<td class="num">${num(m.coef[v].b, 3)}</td>`).join("")}</tr>`).join("")}
    </tbody></table></details>`;
  const teste = `<div class="lg-teste"><label for="lg-manchete">Teste uma manchete</label>
    <p class="nota">A conta roda aqui no navegador, com o mesmo léxico e os mesmos coeficientes da tabela. Nada é enviado para lugar nenhum.</p>
    <input id="lg-manchete" type="text" autocomplete="off" spellcheck="false" placeholder="Ex.: Petrobras tem prejuízo no trimestre e corta dividendos" value="Petrobras tem prejuízo no trimestre e corta dividendos">
    <div id="lg-saida" aria-live="polite"></div></div>`;

  $("#logit").innerHTML = `<p class="lg-frase">${frase}</p><p class="lg-sub">${sub}</p>${tabela}${formula}${teste}`;

  const entrada = $("#lg-manchete"), saida = $("#lg-saida");
  const zero = Object.fromEntries(L.variaveis.map(v => [v, 0]));
  const roda = () => {
    const r = variaveisJS(entrada.value);
    const caixa = (m, nome) => {
      const c = chance(m, r.x), base = chance(m, zero);
      return `<div class="lg-chance"><span>${nome}</span><b>${num(c * 100, 1)}%</b><span>de chance de alta · manchete sem nada: ${num(base * 100, 1)}%</span></div>`;
    };
    saida.innerHTML = `<p class="lg-etiquetas">${r.achados.length ? r.achados.map(a => `<span>${esc(a)}</span>`).join("") : "<span>o léxico não achou emoção nem tipo de notícia</span>"}</p>
      <div class="lg-chances">${caixa(prever, "pregão seguinte (prever)")}${caixa(descrever, "pregão da manchete (descrever)")}</div>
      <p class="ev-rodape">${r.narra ? "Esta manchete narra o preço. O modelo de prever foi treinado sem manchetes assim, então o número dele vale pouco aqui. " : ""}Lembre da tabela: quase nenhum efeito passa do ruído. A página mostra a conta do modelo, não uma previsão em que se possa apostar.</p>`;
  };
  entrada.addEventListener("input", roda);
  roda();
}

function tudo() { mostrando = 15; filtros(); grade(); humorGrafico(); detalhe(); evento(); vieses(); }
logit();
cabecalho(); tudo();
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", tudo);
let largAnterior = innerWidth, espera;
addEventListener("resize", () => { clearTimeout(espera); espera = setTimeout(() => { if (Math.abs(innerWidth - largAnterior) > 40) { largAnterior = innerWidth; evento(); } }, 150); });
new MutationObserver(tudo).observe(document.documentElement, { attributeFilter: ["data-theme"] });
})();
</script>
</body>
</html>
"""


def gera(dados: dict) -> str:
    # "</" dentro do JSON fecharia a tag <script> antes da hora.
    bloco = json.dumps(dados, ensure_ascii=False).replace("</", "<\\/")
    return MODELO.replace("__DADOS__", bloco)
