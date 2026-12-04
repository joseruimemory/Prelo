"""Stage 6a: the facsimile site, one HTML file per page (the scan beside the text page, the notes under it, the
differences from the PDF's own text layer), and an index with thumbnails.

The page is drawn in the browser: every block is absolutely placed where the reader found it on the paper, and a
small script gives each block the largest type that fits it. The same files are photographed by a headless browser
for the 3D book (``saidas/livro3d.py``)."""
from __future__ import annotations

import html
import re
from pathlib import Path

from PIL import Image

from .compor import Pagina
from .contexto import Contexto
from .notas import cartao
from .texto import legivel

SUBLINHADOS = ("\n  .subtitulo span { text-decoration: underline; text-decoration-thickness: .09em; "
               "text-underline-offset: .28em; }")
# a book's own style (``estilo.json`` in the book): «legendas_redondas», the captions upright as on its paper (they
# are italic by default, as in the periodical); «pontos_indice», the dot leaders of a contents page as printed, inked
# dots spaced (by default a thin dotted line at 55 %, which on some booklets hardly shows): true, or the dots' step in
# em measured on the paper (true is 1.15 em); «titulos_redondos», titles and subtitles without bold, as printed (spaced
# capitals of normal weight; what the paper has in bold is marked «**» in the emendas); «negrito_entradas» [first,
# last], the dictionary entries in bold on those pages (see ``compor.entrada_a_negrito``)
def estilo_do_livro(ctx: Contexto) -> str:
    e = ctx.estilo
    passo = e.get("pontos_indice")
    passo = 1.15 if passo is True else passo
    return (("\n  .legenda span, .rodape span { font-style: normal; }" if e.get("legendas_redondas") else "")
            + ("\n  .indice .item b { border-bottom: 0; opacity: 1; height: .9em; transform: none; background-image: "
               "radial-gradient(circle, var(--tinta) .07em, transparent .085em);"
               f" background-size: {passo}em .3em; background-repeat: repeat-x; background-position: left bottom; }}" if passo else "")
            + ("\n  .titulo, .subtitulo { font-weight: 400; }" if e.get("titulos_redondos") else ""))


def legenda(p: Pagina, ctx: Contexto) -> str:
    """The caption under the text page: the reasons of the emendas, each said once, and what is left for review,
    which shows only in review mode. Pieces of a reason («…; …») are said once; the changes under the same reason
    are said under it once («reason: «x» por «y», «z» por «w»», by the language plugin's ``[emendas] troca``, a
    regular expression, and ``separador``, the word between the two sides), and what was changed is said as text,
    without the table tags of the cells; a closing remark the reasons of a book share (``[emendas] coda``, a regular
    expression the book's manifest may give) is said once, at the end, unless a reason already says it (when only
    some reasons carry it, the pieces keep their order and the remark follows the last piece whose reasons all carry
    it); LaTeX quoted in a reason is said as it reads (``texto.legivel``)."""
    ui = ctx.texto_ui
    coda = ctx.opcao("emendas.coda", "")
    troca = ctx.opcao("emendas.troca", "")
    sep = ctx.opcao("emendas.separador", "")
    ordinais = dict(ctx.opcao("leitura.ordinais_em_expoente", {}) or {})
    emendas = list(p.emendas)
    codas: list[str] = []
    if coda:
        for x in emendas:
            for c_ in re.findall(coda, x):
                if c_.strip() not in codas:
                    codas.append(c_.strip())
    # the remarks of each piece: one at the end of a reason holds for all its pieces, one in the middle only for its own
    # piece; a piece that several reasons bring keeps the remarks of each of them
    de: dict[str, list[list[str]]] = {}
    for x in emendas:
        m_ = re.search(r"(?:" + coda + r")+\s*$", x) if coda else None
        fim = [c_.strip() for c_ in re.findall(coda, m_.group())] if m_ else []
        for q in re.split(r";\s+(?=[a-zà-ÿ«(])", x[:m_.start()] if m_ else x):
            cs = fim + ([c_.strip() for c_ in re.findall(coda, q) if c_.strip() not in fim] if coda else [])
            q = (re.sub(coda, "", q) if coda else q).strip()
            if q:
                de.setdefault(q, []).append(cs)
    if coda:
        emendas = [re.sub(coda, "", x) for x in emendas]
    em: list[str] = []
    for x in emendas:
        for q in re.split(r";\s+(?=[a-zà-ÿ«(])", x):
            if q.strip() and q.strip() not in em:
                em.append(q.strip())
    rv: list[str] = []
    for x in p.rever:
        if x.strip() and x.strip() not in rv:
            rv.append(x.strip())

    def sem_tags(q: str) -> str:
        if not re.search(r"</?(?:td|th|tr|table|tbody|thead)\b", q):
            return q
        q = re.sub(r"[ \t]{2,}", " ", re.sub(r"</?(?:td|th|tr|table|tbody|thead)\b[^>]*>", " ", q))
        return re.sub(r"«\s+", "«", re.sub(r"\s+»(?=,|;|$" + (r"| " + re.escape(sep) if sep else "") + ")", "»", q))

    juntos: dict[str, list[str]] = {}
    ocorr: dict[str, list[list[str]]] = {}
    for x in em:
        oc = de.get(x, [[]])
        x = sem_tags(x)
        m_ = re.match(r"(.*?\S):\s+(" + troca + r")$", x, re.S) if troca else None
        k_, v_ = (m_.group(1), m_.group(2)) if m_ else (x, None)
        juntos.setdefault(k_, [])
        ocorr.setdefault(k_, []).extend(oc)
        if v_ and v_ not in juntos[k_]:
            juntos[k_].append(v_)
    em = [legivel(k_ + (": " + ", ".join(v_) if v_ else ""), ordinais) for k_, v_ in juntos.items()]
    codas = [c_ for c_ in codas if c_.strip("() ").split(" (")[0] not in " ".join(em)]
    oc = [ocorr[k_] for k_ in juntos]
    if len({tuple(c_) for o in oc for c_ in o}) <= 1:
        if em and codas:
            em[-1] = em[-1] + " " + " ".join(codas)
    elif em:
        # not every reason carries the same remarks: the pieces keep the page's order, and each remark is said once,
        # after the last piece all of whose reasons carry it (or, if none, the last piece one of whose reasons does)
        pos: dict[str, int] = {}
        for c_ in codas:
            todas = [i for i in range(len(em)) if all(c_ in o for o in oc[i])]
            alguma = [i for i in range(len(em)) if any(c_ in o for o in oc[i])]
            pos[c_] = (todas or alguma or [len(em) - 1])[-1]
        em = [x + "".join(" " + c_ for c_ in codas if pos[c_] == i) for i, x in enumerate(em)]
    return ((ui("emenda_a_mao") + html.escape("; ".join(em))) if em else "") + \
           ((f' <span class="por-rever">· <b>{html.escape(ui("revisao.por_rever"))}</b> ' + html.escape("; ".join(rv)) + "</span>") if rv else "")


def documento(titulo: str, topo: str, corpo: str, lingua: str = "pt", sublinhados: str = "", estilo: str = "") -> str:
    return f"""<!doctype html>
<html lang="{lingua}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titulo}</title><link rel="icon" href="data:,">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Old+Standard+TT:ital,wght@0,400;0,700;1,400&display=swap" rel="stylesheet">
<style>
  :root {{ --papel: #f4ecd8; --tinta: #2a2118; --fundo: #e9e7dd; --meio: #6b6357; }}
  body {{ margin: 0; background: var(--fundo); color: var(--tinta); font: 15px/1.5 -apple-system, system-ui, sans-serif; }}
  header {{ max-width: 1100px; margin: 0 auto; padding: 28px 20px 8px; }}
  header h1 {{ font: 700 26px/1.2 "Old Standard TT", Georgia, serif; margin: 0 0 8px; }}
  header p {{ margin: 6px 0; color: var(--meio); max-width: 760px; }}
  section {{ max-width: 1100px; margin: 0 auto; padding: 18px 20px 26px; border-top: 1px solid #d6d1c4; }}
  h2 {{ font: 600 13px/1 -apple-system, system-ui, sans-serif; letter-spacing: .08em; text-transform: uppercase; color: var(--meio); margin: 0 0 12px; }}
  .par {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; align-items: start; }}
  figure {{ margin: 0; }}
  figcaption {{ font-size: 12px; color: var(--meio); margin-top: 6px; }}
  .scan {{ width: 100%; display: block; box-shadow: 0 1px 4px rgba(0,0,0,.18); }}
  .folha {{ position: relative; width: 100%; background: var(--papel); box-shadow: 0 1px 4px rgba(0,0,0,.18); overflow: hidden; }}
  .folha .b {{ position: absolute; overflow: hidden; font-family: "Old Standard TT", Georgia, serif; line-height: 1.18; display: flex; box-sizing: border-box; }}
  .folha .b.corpo, .folha .b.indice {{ padding: 0 .4em; }}
  .folha .b span {{ display: block; width: 100%; }}
  .corpo span {{ text-align: justify; hyphens: auto; }}
  .corpo span.recuo {{ text-indent: 1.4em; }}
  .corpo span.verso {{ white-space: pre-line; text-align: left; hyphens: none; }}
  .titulo, .subtitulo, .cabecalho {{ align-items: center; text-align: center; font-weight: 700; }}{sublinhados}
  .subtitulo span {{ letter-spacing: .12em; }}
  .cabecalho span {{ letter-spacing: .06em; font-weight: 400; }}
  .numero {{ align-items: center; }}
  .legenda span, .rodape span {{ text-align: center; font-style: italic; }}
  .gravura {{ object-position: center; }}
  .linha {{ align-items: center; text-align: center; }}
  .linha span {{ text-align: center; }}
  /* the short line of a list aligned on the left on paper */
  .linha.esq, .linha.esq span {{ text-align: left; }}
  /* the review marks only in review mode (?rever in the address): the reader never sees them; the notice in place of a
     block the model invented, and the outline of a block to be checked */
  .b.duvida, .por-rever {{ display: none; }}
  .rever-modo .b.duvida {{ display: flex; border: 1px dashed #a2522f; color: #a2522f; font-family: -apple-system, system-ui, sans-serif !important; align-items: center; }}
  .rever-modo .b.duvida span {{ font-size: 11px; text-align: center; }}
  .rever-modo .b.rever {{ outline: 1px dashed #a2522f; outline-offset: 1px; }}
  .rever-modo .por-rever {{ display: inline; }}
  /* a table of columns aligned without rules (an emenda's «estilo»: "colunas"): the cells do not break, and the columns
     after the first are centred */
  .tabela.colunas td {{ white-space: nowrap; }} .tabela.colunas td:not(:first-child) {{ text-align: center; }}
  .tabela td[align="left"] {{ text-align: left !important; }} .tabela td[align="center"] {{ text-align: center !important; }} .tabela td[align="right"] {{ text-align: right !important; }}
  .indice .item {{ display: flex; align-items: last baseline; }}
  .indice .item i {{ font-style: normal; flex: 0 1 auto; padding-left: 1.2em; text-indent: -1.2em; text-align: left; }}
  .indice .item em {{ white-space: nowrap; }}
  .indice .item.cont i {{ padding-left: 2.4em; }}
  .indice .it {{ font-style: italic; }}
  .indice .item.recuo1 i {{ padding-left: 2.4em; }} .indice .item.recuo2 i {{ padding-left: 3.6em; }} .indice .item.recuo3 i {{ padding-left: 4.8em; }}
  .indice .item b {{ flex: 1; min-width: 1em; border-bottom: 1px dotted currentColor; margin: 0 .3em; opacity: .55; transform: translateY(-.25em); }}
  .indice .item em {{ font-style: normal; }}
  .gravura {{ position: absolute; object-fit: contain; }}
  .deitada {{ position: absolute; }}
  .deitada .rodada {{ position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%) rotate(-90deg); }}
  .deitada[data-ang="90"] .rodada {{ transform: translate(-50%, -50%) rotate(90deg); }}
  .tabela table {{ border-collapse: collapse; width: 100%; }}
  .tabela td, .tabela th {{ padding: 0 .3em; vertical-align: top; }}
  .tabela td:last-child {{ text-align: right; white-space: nowrap; }}
  .tabela.filetes table {{ border-top: 2px solid currentColor; border-bottom: 2px solid currentColor; }}
  .tabela.filetes tr:first-child td {{ border-bottom: 1px solid currentColor; text-align: center; vertical-align: middle; font-size: .78em; padding: .5em .3em; white-space: normal; }}
  .tabela.filetes td + td {{ border-left: 1px solid currentColor; }}
  .tabela.filetes tr:nth-child(2) td {{ padding-top: .5em; }} .tabela.filetes tr:last-child td {{ padding-bottom: .5em; }}
  .tabela.filetes.ao-centro td:not(:first-child) {{ text-align: center; }}
  .tabela.filetes:not(.ao-centro) td:last-child {{ text-align: left; }}
  .tabela.chaveta td {{ padding: 0 .3em; }} .tabela.chaveta td[rowspan] {{ border-left: 1px solid currentColor; vertical-align: middle; padding-left: .6em; text-align: left; white-space: normal; }}
  .tabela.chaveta tr:last-child td {{ padding-top: .7em; }} .tabela.chaveta td:first-child {{ white-space: nowrap; }}
  .subtitulo, .titulo {{ overflow: visible !important; }}
  .tabela.chaveta td:nth-child(2) {{ text-align: right; white-space: nowrap; }} .tabela.chaveta td:nth-child(3) {{ text-align: left; white-space: nowrap; padding-left: .2em; }}
  sup {{ font-size: .62em; line-height: 0; }} sub {{ font-size: .62em; line-height: 0; }}
  mark.ancora {{ background: rgba(121, 115, 52, .20); border-radius: 2px; color: inherit;
   border-bottom: 1px dotted #a2522f; cursor: pointer; position: relative; }}
  mark.ancora::after {{ content: ""; position: absolute; top: -.15em; right: -.45em; width: .32em; height: .32em; border-radius: 50%; background: #a2522f; }}
  mark.ancora.ciencia {{ border-color: #3d6b4a; }} mark.ancora.ciencia::after {{ background: #3d6b4a; }}
  mark.ancora.correccao {{ border-color: #5b5fa0; }} mark.ancora.correccao::after {{ background: #5b5fa0; }}
  mark.ancora.ligacao {{ border-color: #797334; }} mark.ancora.ligacao::after {{ background: #797334; }}
  .notas {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 12px; margin-top: 14px; }}
  .nota {{ background: #fbf7ec; border-left: 3px solid #a2522f; padding: 10px 14px; font-size: 13.5px; box-shadow: 0 1px 3px rgba(0,0,0,.12); }}
  .nota.ciencia {{ border-color: #3d6b4a; }} .nota.correccao {{ border-color: #5b5fa0; }} .nota.ligacao {{ border-color: #797334; }}
  .nota b {{ font-size: 11px; letter-spacing: .08em; text-transform: uppercase; color: var(--meio); }}
  .nota p {{ margin: 6px 0; font-family: "Old Standard TT", Georgia, serif; font-size: 15px; line-height: 1.45; }}
  .nota .fontes a {{ display: block; color: #3d6b4a; font-size: 13px; }}
  .nota small {{ color: var(--meio); }} .nota .estado {{ color: #a2522f; }}
  .nota.acesa {{ outline: 2px solid currentColor; }}
  .flutua {{ position: fixed; z-index: 10; max-width: 340px; pointer-events: none; }}
  .traco {{ position: absolute; background: var(--tinta); opacity: .85; }}
  .pontos {{ position: absolute; background-image: radial-gradient(circle closest-side, var(--tinta) 55%, transparent 70%); background-repeat: repeat-x; background-position: left center; opacity: .8; }}
  .filete {{ position: absolute; width: 0; border-left: 1px solid var(--tinta); opacity: .7; }}
  details {{ margin-top: 12px; font-size: 13px; }}
  summary {{ cursor: pointer; color: var(--meio); }}
  .difs {{ columns: 2; margin: 8px 0 0; padding-left: 18px; font-family: "Old Standard TT", Georgia, serif; font-size: 14px; }}
  .difs s {{ color: #a2522f; }}
  nav.paginas {{ max-width: 1100px; margin: 0 auto; padding: 14px 20px 0; display: flex; justify-content: space-between; font-size: 14px; }}
  nav.paginas a {{ color: var(--tinta); text-decoration: none; border-bottom: 1px solid #c9c2b0; }}
  .miniaturas {{ max-width: 1100px; margin: 0 auto; padding: 12px 20px 40px; display: grid; grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); gap: 14px; }}
  .miniaturas a {{ color: var(--meio); text-decoration: none; font-size: 12px; text-align: center; }}
  .miniaturas img {{ width: 100%; display: block; box-shadow: 0 1px 3px rgba(0,0,0,.18); margin-bottom: 4px; }}
  .miniaturas a.com-notas img {{ outline: 2px solid #3d6b4a; }}
  @media (max-width: 760px) {{ .par {{ grid-template-columns: 1fr; }} .difs {{ columns: 1; }} }}{estilo}
</style></head><body>
{topo}
{corpo}
<script>
// Each block gets the largest type that fits it; the running text of a page shares one size (the median of its
// column), as on a composed page; a block printed smaller keeps its own. Captions next to an engraving get a
// readable size (up to 80 % of the running text), the engraving giving up height down to 60 %.
function cabe(el, px) {{ el.style.fontSize = px + "px"; return el.scrollHeight <= el.clientHeight + 1 && el.scrollWidth <= el.clientWidth + 1; }}
// the ceiling of the type follows the box: with a fixed 80 px, the HD sheets (2200 wide) had their large titles small
function maior(el) {{ let a = 3, b = Math.max(80, el.clientHeight * 1.5); while (b - a > 0.25) {{ const m = (a + b) / 2; if (cabe(el, m)) a = m; else b = m; }} return a; }}
function compor() {{
  document.querySelectorAll(".deitada").forEach(d => {{ const r = d.firstElementChild; r.style.width = d.clientHeight + "px"; r.style.height = d.clientWidth + "px"; }});
  document.querySelectorAll(".folha").forEach(f => {{
    const corpo = [...f.querySelectorAll(".b.corpo")];
    const proprios = corpo.map(maior), ord = [...proprios].sort((a, b) => a - b);
    const med = ord.length ? ord[Math.floor(ord.length / 2)] : null;
    const colunaDe = el => {{ const l = parseFloat(el.style.left), w = parseFloat(el.style.width); return w > 60 ? "toda" : (l + w / 2 < 50 ? "esq" : "dir"); }};
    const grupos = {{}}; corpo.forEach((el, k) => (grupos[colunaDe(el)] ||= []).push(proprios[k]));
    const medDe = el => {{ const g = grupos[colunaDe(el)]; if (!g || g.length < 3) return med; const o = [...g].sort((a, b) => a - b); return o[Math.floor(o.length / 2)]; }};
    const tam = med;
    corpo.forEach((el, k) => cabe(el, Math.min(proprios[k], medDe(el))));
    f.querySelectorAll(".b:not(.corpo)").forEach(el => {{
      const proprio = maior(el);
      const linha = el.classList.contains("linha");
      const mostrar = !linha || tam === null || proprio > tam * 1.3;
      if (linha && mostrar) {{ el.firstElementChild.style.whiteSpace = "nowrap"; cabe(el, maior(el)); }}
      else cabe(el, mostrar ? proprio : Math.min(proprio, tam));
    }});
    legendas(f, tam);
  }});
}}
function legendas(f, tam) {{
  const aplic = [...f.querySelectorAll(":scope > .b.corpo")].map(el => parseFloat(el.style.fontSize)).filter(x => x > 0).sort((a, b) => a - b);
  if (aplic.length) tam = aplic[Math.floor(aplic.length / 2)];
  if (!tam) return;
  const fw = f.clientWidth, fh = f.clientHeight, R = el => ({{ l: el.offsetLeft, t: el.offsetTop, r: el.offsetLeft + el.offsetWidth, b: el.offsetTop + el.offsetHeight }});
  const pct = (el, l, t, w, h) => {{ el.style.left = (100 * l / fw) + "%"; el.style.top = (100 * t / fh) + "%"; el.style.width = (100 * w / fw) + "%"; el.style.height = (100 * h / fh) + "%"; }};
  f.querySelectorAll(":scope > img.gravura[data-g]").forEach(img => {{
    const ri = R(img), viz = [...f.querySelectorAll(`:scope > .b[data-junto="${{img.dataset.g}}"]`)];
    const eLeg = el => el.classList.contains("legenda") || /^\\s*(fig|est)/i.test(el.textContent) || parseFloat(el.style.fontSize) < tam * 0.75;
    const meio = (ri.t + ri.b) / 2, cadeia = lista => {{ const ok = []; for (const el of lista) {{ if (!eLeg(el)) break; ok.push(el); }} return ok; }};
    const leg = [...cadeia(viz.filter(el => el.offsetTop + el.offsetHeight / 2 < meio).sort((x, y) => y.offsetTop - x.offsetTop)).reverse(),
                 ...cadeia(viz.filter(el => el.offsetTop + el.offsetHeight / 2 >= meio).sort((x, y) => x.offsetTop - y.offsetTop))];
    if (!leg.length) return;
    const alvo = tam * 0.8, prop0 = new Map(leg.map(el => [el, parseFloat(el.style.fontSize)])), propria = el => prop0.get(el);
    if (leg.every(el => propria(el) >= alvo * 0.97)) return;
    const caixas = leg.map(R), cimo = leg.filter((el, k) => (caixas[k].t + caixas[k].b) / 2 < (ri.t + ri.b) / 2);
    const baixo = leg.filter(el => !cimo.includes(el));
    let L = Math.min(ri.l, ...caixas.map(c => c.l)), Rr = Math.max(ri.r, ...caixas.map(c => c.r));
    const outros = [...f.querySelectorAll(":scope > .b, :scope > img.gravura")].filter(el => el !== img && !leg.includes(el)).map(R)
      .filter(o => o.r > L + 2 && o.l < Rr - 2);
    const topoG = Math.min(ri.t, ...caixas.map(c => c.t)), fundoG = Math.max(ri.b, ...caixas.map(c => c.b));
    const acima = outros.filter(o => o.b <= topoG + 2).map(o => o.b), abaixo = outros.filter(o => o.t >= fundoG - 2).map(o => o.t);
    const T0 = cimo.length ? Math.max(0, ...acima) + 3 : ri.t, B0 = baixo.length ? Math.min(fh, ...abaixo) - 3 : ri.b;
    const W = Rr - L, folga = 4;
    const altura = (el, px) => {{ el.style.width = W + "px"; el.style.height = "auto"; el.style.fontSize = px + "px"; el.style.overflow = "visible"; return el.firstElementChild.scrollHeight; }};
    let escolha = null;
    for (let px = alvo; px >= Math.min(...leg.map(propria)); px -= 0.25) {{
      const hs = leg.map(el => altura(el, Math.max(px, Math.min(propria(el), alvo * 1.15))));
      const hl = hs.reduce((a, b) => a + b, 0) + folga * leg.length;
      const hi = Math.min(ri.b - ri.t, B0 - T0 - hl);
      if (hi >= 0.6 * (ri.b - ri.t)) {{ escolha = {{ px, hs, hi }}; break; }}
    }}
    if (!escolha) {{ leg.forEach((el, k) => {{ el.style.width = ""; el.style.height = ""; el.style.overflow = ""; cabe(el, propria(el)); }}); return; }}
    const hl = escolha.hs.reduce((a, b) => a + b, 0) + folga * leg.length, sobra = Math.max(0, (B0 - T0) - hl - escolha.hi);
    let y = cimo.length ? T0 : ri.t;
    if (!cimo.length && baixo.length) y = Math.max(T0, Math.min(ri.t, B0 - hl - escolha.hi));
    const por = el => escolha.hs[leg.indexOf(el)];
    cimo.forEach(el => {{ pct(el, L, y, W, por(el)); y += por(el) + folga; }});
    if (cimo.length) y += cimo.length && baixo.length ? sobra / 2 : sobra;
    pct(img, ri.l, y, ri.r - ri.l, escolha.hi); y += escolha.hi + folga;
    baixo.forEach(el => {{ pct(el, L, y, W, por(el)); y += por(el) + folga; }});
    leg.forEach(el => {{ el.style.overflow = "visible"; el.dataset.legenda = escolha.px.toFixed(2); }});
  }});
}}
if (/[?&]rever(=|&|$)/.test(location.search)) document.documentElement.classList.add("rever-modo");   // review mode
document.fonts.ready.then(compor);
const flutua = document.createElement("div"); flutua.className = "flutua"; document.body.appendChild(flutua);
document.querySelectorAll("mark.ancora").forEach(m => {{
  const abrir = () => {{ const c = document.getElementById("nota-" + m.dataset.nota); if (!c) return;
    flutua.innerHTML = c.outerHTML; const r = m.getBoundingClientRect();
    flutua.style.left = Math.min(r.right + 12, innerWidth - 360) + "px"; flutua.style.top = Math.max(8, r.top - 10) + "px"; flutua.style.display = "block"; }};
  m.addEventListener("mouseenter", abrir); m.addEventListener("mouseleave", () => flutua.style.display = "none");
  m.addEventListener("click", () => {{ const c = document.getElementById("nota-" + m.dataset.nota); c.scrollIntoView({{behavior: "smooth", block: "center"}}); c.classList.add("acesa"); setTimeout(() => c.classList.remove("acesa"), 1600); }});
}});
let t; addEventListener("resize", () => {{ clearTimeout(t); t = setTimeout(compor, 150); }});
</script>
</body></html>"""



def secao(p: Pagina, ctx: Contexto) -> str:
    ui = ctx.texto_ui
    difs = "".join(f"<li><s>{html.escape(a)}</s> → {html.escape(b)}</li>" for a, b in p.pares[:14])
    fonte = ctx.livro.fonte or ctx.opcao("fonte", "")
    leitor = ctx.opcao("leitor_rotulo", "") or ui(f"leitor_{ctx.leitor.replace('-', '_')}")
    emenda = legenda(p, ctx)
    notas = ('<div class="notas">' + "".join(cartao(k, ctx) for k in p.notas) + "</div>") if p.notas else ""
    camada = ctx.opcao("camada_rotulo", "") or fonte
    difs_html = (f'<details><summary>{ui("diferencas", camada=camada, leitor=leitor, k=len(p.pares), n=p.palavras)}</summary>'
                 f'<ul class="difs">{difs}</ul></details>') if p.com_camada else ""
    return f"""
<section>
  <h2>{ui("pagina", n=p.n)}</h2>
  <div class="par">
    <figure><img class="scan" src="imagens/{p.scan}" alt="{ui("digitalizacao_da_pagina", n=p.n)}"><figcaption>{ui("digitalizacao", fonte=fonte) if fonte else ui("digitalizacao_sem_fonte")}</figcaption></figure>
    <figure class="com-notas"><div class="folha" style="aspect-ratio:{p.proporcao:.4f}">{''.join(p.blocos)}</div><figcaption>{ui("fac_simile_em_texto", leitor=leitor)}{emenda}</figcaption></figure>
  </div>
  {notas}
  {difs_html}
</section>"""


def escrever(paginas: list[Pagina], todas: list[int], volumes: dict[int, tuple[str, str] | None], ctx: Contexto,
             retocar=lambda doc, n: doc) -> Path:
    """Writes the facsimile site into ``<saida>/fac-simile/``: one file per page with arrows, and the index.
    ``retocar(doc, n)`` is applied to each page's document before it is written (the known misreadings)."""
    ui = ctx.texto_ui
    saida = ctx.saida / "fac-simile"
    titulo = ctx.opcao("titulo_fac_simile", "") or ctx.livro.titulo
    lingua = ctx.opcao("lingua.codigo", "en")
    sub = SUBLINHADOS if ctx.opcao("composicao.sublinhados", False) else ""
    # the book's own style goes last, over the rules it changes (before them, as the generator of 27 Nov 2026 put it,
    # it lost to them: the captions stayed italic and the dot leaders dotted lines)
    est = estilo_do_livro(ctx)
    doc = lambda t, topo, corpo: documento(t, topo, corpo, lingua, sub, est)  # noqa: E731
    partes = [secao(p, ctx) for p in paginas]
    total = len(todas)
    # every page has its own file (the 3D book photographs them); a short book also has them all on its index
    for parte, p in zip(partes, paginas):
        k = todas.index(p.n)
        ant = f'<a href="p{todas[k-1]:03d}.html">{ui("anterior", n=todas[k-1])}</a>' if k > 0 else "<span></span>"
        seg = f'<a href="p{todas[k+1]:03d}.html">{ui("seguinte", n=todas[k+1])}</a>' if k + 1 < total else "<span></span>"
        vol = volumes.get(p.n)
        rotulo = ui("volume", v=vol[0], ano=vol[1]) if vol else titulo
        topo = f'<nav class="paginas">{ant}<a href="index.html">{rotulo}{ui("pagina_de", n=p.n, total=total)}</a>{seg}</nav>'
        d = doc(ui("titulo_pagina", titulo=titulo, n=p.n), topo, parte + f'<nav class="paginas">{ant}<span></span>{seg}</nav>')
        (saida / f"p{p.n:03d}.html").write_text(retocar(d, p.n), encoding="utf-8")
    if total <= 10:
        topo = f"<header><h1>{html.escape(titulo)}</h1><p>{html.escape(ctx.livro.nota)}</p></header>"
        (saida / "index.html").write_text(retocar(doc(titulo, topo, "".join(partes)), 0), encoding="utf-8")
        return saida
    mins = []
    com_nota = {p.n for p in paginas if p.notas}
    if ctx.paginas_pedidas:
        com_nota |= {x["pagina"] for x in ctx.notas if x["pagina"] not in ctx.paginas_pedidas}
    feitas = {p.n: p.scan for p in paginas}
    for n in todas:
        mini = f"mini-{n:03d}.jpg"
        if n in feitas:
            im = Image.open(saida / "imagens" / feitas[n])
            im.thumbnail((240, 360))
            im.save(saida / "imagens" / mini, quality=75)
        cls = ' class="com-notas"' if n in com_nota else ""
        mins.append(f'<a href="p{n:03d}.html"{cls}><img src="imagens/{mini}" alt="" loading="lazy">{n}</a>')
    vols = sorted({v for v in volumes.values() if v}, key=lambda v: v[1])
    nome_vols = ui("e").join(ui("volume_ano", v=v[0], ano=v[1]) for v in vols) or ui("volume_so")
    cabeca = f"{titulo}, {nome_vols}" if vols else titulo
    topo = (f"<header><h1>{html.escape(cabeca)}</h1>"
            f"<p>{ui('indice_paginas', total=total)}"
            f"{html.escape(ctx.livro.nota)}{ui('indice_notas')}</p></header>")
    (saida / "index.html").write_text(doc(titulo, topo, f'<div class="miniaturas">{"".join(mins)}</div>'), encoding="utf-8")
    return saida
