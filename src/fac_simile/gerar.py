"""Stages 3 to 6 for one book: choose between the readings, apply the emendas, compose the pages, and write the
outputs (the facsimile site, the searchable PDF, the 3D book), then put the book on the site's shelf."""
from __future__ import annotations

import html
import json
import re
import shutil
import time
from dataclasses import replace
from pathlib import Path

import pypdfium2 as pdfium

from . import Erro
from . import livro as _livro
from . import sitio
from .blocos import graficos_como_gravuras
from .compor import compor_livro
from .contexto import Contexto
from .leitores import apple_vision
from .plugins import Cadeia
from .texto import formulas_em_linha, limpar_leitura

VISOR = Path(__file__).resolve().parent / "visor"
SAIDAS = ("fac-simile", "pdf", "livro3d")


def _tsv(f: Path) -> list[tuple[str, str]]:
    pares = []
    for l in f.read_text(encoding="utf-8").splitlines():
        if l.strip() and not l.startswith("#"):
            c = l.split("\t")
            if len(c) >= 2:
                pares.append((c[0], c[1]))
    return pares


def correcoes(livro: _livro.Livro, cadeia: Cadeia) -> list[tuple[str, str]]:
    """The known misreadings: the collection's furniture (from the plugins, general first), then the book's own."""
    pares = [p for f in cadeia.ficheiros("leituras-conhecidas.tsv") for p in _tsv(f)]
    f = livro.dados_do_livro("correccoes.tsv")
    return pares + (_tsv(f) if f.exists() else [])


SEM_LEITURA = ("{pasta}: no reading of this book yet. Read it first, with one of:\n"
               "  prelo ler {pasta}                         MinerU (see docs/readers.md)\n"
               "  prelo ler {pasta} --leituras apple-vision  Apple Vision, on macOS, without MinerU\n"
               "  prelo ler {pasta} --leituras texto --texto <folder>   the text of each page, given (p001.txt, …)")


def leituras(livro: _livro.Livro, cadeia: Cadeia) -> tuple[Path, Path | None, str | None, str]:
    """The readings this generation uses: the base one (its file), the letter-by-letter one (its file, if it is
    used and exists), the second reading the period's rule weighs against the base («basico», «apple-vision» or
    None), and who made the base reading («mineru», «apple-vision», «texto»). ``[leituras] usar`` in the manifest
    overrides the period plugin's ``[leitura] leituras``."""
    visao = livro.leitura("visao")
    if not visao:
        raise Erro(SEM_LEITURA.format(pasta=livro.pasta))
    leitor = livro.leitor_da_base(visao)
    usar = livro.usar or cadeia.opcao("leitura.leituras", ["visao"])
    basico = livro.leitura("basico") if "basico" in usar and leitor == "mineru" else None
    segunda = None
    if basico:
        segunda = "basico"
    elif "apple-vision" in usar and leitor != "apple-vision":
        segunda = "apple-vision"
    return visao, basico, segunda, leitor


def retocar_texto(doc: str, trocas: list[tuple[str, str]]) -> str:
    """The known misreadings replaced in the text of a page only, never in its markup, styles or script."""
    if not trocas:
        return doc
    pares = [(html.escape(a, quote=False), html.escape(b, quote=False)) for a, b in trocas]
    partes = re.split(r"(<script\b.*?</script>|<style\b.*?</style>|<!--.*?-->|<[^>]*>)", doc, flags=re.S | re.I)
    for k in range(0, len(partes), 2):        # the even pieces are text; the odd ones, markup
        for errado, certo in pares:
            partes[k] = partes[k].replace(errado, certo)
    return "".join(partes)


def gerar(pasta: Path | str, sitio_dir: Path | str | None = None, paginas: set[int] | None = None,
          saidas: tuple[str, ...] | None = None) -> Path:
    """Generates one book into ``<sitio>/livros/<id>/``. With ``paginas``, only those facsimile pages are made,
    unless ``saidas`` asks for more (the 3D book then covers the pages the manifest gives it)."""
    t0 = time.time()
    pedidas = saidas is not None
    saidas = saidas or (("fac-simile",) if paginas else SAIDAS)
    livro = _livro.abrir(pasta)
    cadeia = Cadeia.de(livro.plugin, extra=[livro.pasta / "plugins"])
    sitio_dir = Path(sitio_dir) if sitio_dir else livro.pasta / "sitio"
    saida = sitio_dir / "livros" / livro.id
    (saida / "fac-simile" / "imagens").mkdir(parents=True, exist_ok=True)
    print(f"· {livro.titulo} — plugins: {' → '.join(cadeia.nomes)}", flush=True)
    ctx = Contexto.para(livro, cadeia, saida, paginas)
    pdf = pdfium.PdfDocument(str(livro.pdf))
    f_visao, f_basico, ctx.segunda, ctx.leitor = leituras(livro, cadeia)
    if ctx.segunda == "apple-vision" and not apple_vision.disponivel():
        if not ctx.vision:
            print("· Apple Vision is not available here (macOS with the Swift toolchain): the period's rule has no second "
                  "reading, and the base reading stays as it is", flush=True)
            ctx.segunda = None
        else:
            print("· Apple Vision is not available here: the second reading is its cache, for the pages it has", flush=True)
    mj = json.loads(f_visao.read_text(encoding="utf-8"))
    basico = json.loads(f_basico.read_text(encoding="utf-8")) if f_basico else None
    print(f"· readings: {f_visao.relative_to(livro.pasta)}" + (f" + {f_basico.relative_to(livro.pasta)}" if f_basico else "")
          + (" + Apple Vision, as the second reading" if ctx.segunda == "apple-vision" else ""), flush=True)
    graficos_como_gravuras(mj)
    graficos_como_gravuras(basico)
    limpar_leitura(mj, ctx)        # entities, debris and the language's misread abbreviations, in both readings
    limpar_leitura(basico, ctx)
    estragada = ctx.texto_ui("revisao.formula_estragada")
    cifrao = bool(ctx.opcao("leitura.cifrao", False))
    formulas_em_linha(mj, estragada, cifrao)          # LaTeX inside running text, to text, in both readings
    formulas_em_linha(basico, estragada, cifrao)
    ctx.aprender_vocabulario(mj["pages"])
    volumes = cadeia.chamar("volumes", mj["pages"], ctx)
    ctx.volumes = volumes or {}
    todas = sorted(q["page_idx"] + 1 for q in mj["pages"])
    pags = compor_livro(ctx, pdf, mj, basico, f_visao.parent, saida / "fac-simile" / "imagens")
    # blank pages: a former owner's signature, the other side showing through; the reading is kept for review
    brancas = set(livro.lista("brancas"))
    if brancas:
        (saida / "revisao" / "brancas").mkdir(parents=True, exist_ok=True)
    for k, p in enumerate(pags):
        if p.n in brancas:
            (saida / "revisao" / "brancas" / f"p{p.n:03d}.json").write_text(json.dumps(p.blocos, ensure_ascii=False, indent=1), encoding="utf-8")
            pags[k] = replace(p, blocos=[], caixas=[], texto="")
    trocas = correcoes(livro, cadeia)
    fac = sitio.escrever(pags, todas, volumes, ctx, lambda doc, n: retocar_texto(doc, trocas))
    ctx.guardar_cache_vision()
    rev = saida / "revisao"
    rev.mkdir(exist_ok=True)
    (rev / "legendas-vision.json").write_text(json.dumps({str(k): v for k, v in ctx.legendas_vision.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"· facsimile: {len(pags)} pages in {fac}", flush=True)
    if "pdf" in saidas:
        from .saidas.pdf import com_camada
        destino = com_camada(livro.pdf, saida / f"{livro.id}.pdf", {p.n: p.caixas for p in pags}, trocas)
        print(f"· searchable PDF: {destino}", flush=True)
    if "livro3d" in saidas:
        from .saidas.livro3d import chrome, montar
        if chrome():
            montar(ctx, fac, mj, livro.pdf, len(pdf), pdf)
            print(f"· 3D book: {saida / 'livro'}", flush=True)
            na_estante(sitio_dir, livro, ctx)
        elif pedidas:
            raise Erro("the 3D book needs Google Chrome or Chromium (headless) to photograph the pages: install one, "
                       "or set FACSIMILE_CHROME to its program")
        else:
            print("· 3D book: left out (it needs Google Chrome or Chromium, or FACSIMILE_CHROME); the facsimile and "
                  "the PDF are made", flush=True)
    (rev / "revisao.json").write_text(json.dumps(ctx.revisao, ensure_ascii=False, indent=1), encoding="utf-8")
    if ctx.revisao:
        print(f"· left for review: {len(ctx.revisao)} items in {rev / 'revisao.json'}", flush=True)
    feitas = {p.n for p in pags}
    al = por_pagina(rev / "alucinacoes.json", feitas, {k: v for k, v in ctx.alucinacoes.items() if k in feitas})
    cf: dict[int, list] = {}
    for x in ctx.cifroes:
        cf.setdefault(x["pagina"], []).append({k: v for k, v in x.items() if k != "pagina"})
    cf_ = por_pagina(rev / "cifroes.json", feitas, cf)
    if al:
        print(f"· left for review: {len(al)} pages where the reading model invented text, in {rev / 'alucinacoes.json'}", flush=True)
    if any(x["fica"] is None for v in cf_.values() for x in v):
        print(f"· left for review: cifrões Apple Vision did not confirm, in {rev / 'cifroes.json'}", flush=True)
    print(f"· done in {time.time() - t0:.0f} s", flush=True)
    return saida


def por_pagina(f: Path, feitas: set[int], novas: dict[int, list]) -> dict[str, list]:
    """A review file by page (``alucinacoes.json``, ``cifroes.json``): the pages made now replace their entries, even
    when they are left with none; the other pages' entries stay (a generation of some pages only)."""
    antes = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    for k in feitas:
        antes.pop(str(k), None)
    antes.update({str(k): v for k, v in novas.items() if v})
    antes = dict(sorted(antes.items(), key=lambda kv: int(kv[0])))
    if antes or f.exists():
        f.write_text(json.dumps(antes, ensure_ascii=False, indent=1), encoding="utf-8")
    return antes


def instalar_visor(sitio_dir: Path) -> Path:
    """Copies the viewer into the site (``visor/``), keeping the site's shelf and collections."""
    destino = sitio_dir / "visor"
    destino.mkdir(parents=True, exist_ok=True)
    for f in VISOR.iterdir():
        if f.is_file():
            shutil.copy2(f, destino / f.name)
    return destino


def na_estante(sitio_dir: Path, livro: _livro.Livro, ctx: Contexto) -> None:
    """Puts the book on the site's shelf (``visor/biblioteca.json``) and its collection list, if it has one."""
    visor = instalar_visor(sitio_dir)
    f = visor / "biblioteca.json"
    bib = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"nome": "Prelo", "livros": []}
    bib["lingua"] = ctx.opcao("lingua.codigo", "en")       # the viewer's language: the last book's chain
    bib["interface"] = ctx.opcao("visor", {})
    ficha = json.loads((ctx.saida / "livro.json").read_text(encoding="utf-8"))
    e = ctx.cadeia.chamar("estante", ctx)
    entrada = {"id": livro.id, "titulo": e.pop("titulo", None) or livro.titulo, "livro": livro.id,
               "capa": f"../livros/{livro.id}/livro/{ficha['capa']}", "proporcao": ficha.get("proporcao", 1.45),
               "paginas": ficha["ultima"] - ficha["primeira"] + 1, "estado": "livro", **e}
    r = ficha.get("referencia") or {}
    entrada.setdefault("ano", str(r.get("ano", "")))
    pessoas = r.get("autores") or r.get("direccao") or []
    entrada.setdefault("autor", ", ".join(f"{a.get('nomes', '')} {a.get('apelido', '')}".strip()
                                          + (f" ({a['funcao']})" if a.get("funcao") else "") for a in pessoas))
    bib["livros"] = [x for x in bib["livros"] if x.get("id") != livro.id] + [entrada]
    f.write_text(json.dumps(bib, ensure_ascii=False, indent=1), encoding="utf-8")
    col = ctx.cadeia.chamar("colecao", ctx)
    if col:
        fc = visor / "colecoes" / f"{_livro.slug(col['colecao'])}.json"
        fc.parent.mkdir(exist_ok=True)
        antes = json.loads(fc.read_text(encoding="utf-8")) if fc.exists() else col
        temos = {str(n["numero"]): n.get("temos") for n in antes.get("numeros", [])}
        este = col.pop("este", "")
        for n in col.get("numeros", []):
            if temos.get(str(n["numero"])):
                n["temos"] = temos[str(n["numero"])]
            if str(n["numero"]) == str(este):
                n["temos"] = livro.id
        fc.write_text(json.dumps(col, ensure_ascii=False, indent=1), encoding="utf-8")
