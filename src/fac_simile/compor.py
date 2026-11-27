"""Stage 5: each page remade as text, with the blocks where the reader found them on the paper, the engravings cut
from the scan, the column rules taken from the scan, and the captions the reader missed."""
from __future__ import annotations

import difflib
import html
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import deitadas as _deitadas
from .blocos import blocos_da_pagina, tirar_linhas_de_marca
from .contexto import Contexto
from .filetes import filetes
from .imagens import papel_em_volta, tinta
from .legendas import junto, legendas_perdidas, vision_linhas
from .leitores import apple_vision
from .notas import com_notas, notas_na_tabela
from .texto import expoentes, formula, linhas, negrito, sem_hifen, tabela, texto

MAIUSCULA = r'^\*{0,2}[«"(A-ZÀ-ÝÉ]'      # the «*» of italics and the «**» of bold in an emenda


@dataclass
class Pagina:
    n: int
    proporcao: float
    scan: str
    blocos: list[str]
    pares: list[tuple[str, str]]
    palavras: int
    notas: list[int]
    emendas: list[str]
    com_camada: bool = False
    texto: str = ""                 # the page's text, for the PDF layer
    caixas: list[tuple[list[float], str]] = field(default_factory=list)   # (bbox, text) per text block


class Rodada:
    """The box of a page printed sideways: what is inside it goes into a turned box, and its measures become
    relative to it (with «--rodar:1» to be separated afterwards); the running head and the number stay upright."""

    def __init__(self, caixa=None, ang=None):
        self.caixa, self.ang = caixa, ang

    def __bool__(self) -> bool:
        return self.caixa is not None

    def pos(self, bb) -> str:
        x0, y0, x1, y1 = bb
        if self.caixa is not None:
            X0, Y0, X1, Y1 = self.caixa
            if X0 - 1e-3 <= (x0 + x1) / 2 <= X1 + 1e-3 and Y0 - 1e-3 <= (y0 + y1) / 2 <= Y1 + 1e-3:
                px0, px1 = (x0 - X0) / (X1 - X0), (x1 - X0) / (X1 - X0)
                py0, py1 = (y0 - Y0) / (Y1 - Y0), (y1 - Y0) / (Y1 - Y0)
                l, t = (1 - py1, px0) if self.ang < 0 else (py0, 1 - px1)
                return f"--rodar:1;left:{l*100:.2f}%;top:{t*100:.2f}%;width:{(py1-py0)*100:.2f}%;height:{(px1-px0)*100:.2f}%"
        return f"left:{x0*100:.2f}%;top:{y0*100:.2f}%;width:{(x1-x0)*100:.2f}%;height:{(y1-y0)*100:.2f}%"


def classe_do_bloco(b: dict, ctx: Contexto) -> str:
    """The class of a text block: the reader's type, a short line of display, or running text; the collection
    plugin may change it (hook ``classificar_bloco``)."""
    t = b["type"]
    cls = {"doc_title": "titulo", "paragraph_title": "subtitulo", "header": "cabecalho", "page_number": "numero"}.get(t, "corpo")
    # a short line in a text block is display (the «JORNAL», the «PROPRIETARIO» of a title page): its own size
    if cls == "corpo" and len(texto(b["content"])) < 60:
        cls = "linha"
    return ctx.cadeia.chamar("classificar_bloco", b, cls, ctx)


def compor_pagina(p: dict, pg, ctx: Contexto, imagens: Path, mj_dir: Path) -> Pagina:
    n = p["page_idx"] + 1
    w, h = pg.get_size()
    scan = pg.render(scale=1300 / h).to_pil().convert("RGB")
    nome_scan = f"p{n:03d}-digitalizacao.jpg"
    scan.save(imagens / nome_scan, quality=82)
    blocos: list[str] = []
    usadas: set[int] = set()
    emendada: list[str] = []
    caixas: list[tuple[list[float], str]] = []
    ang = _deitadas.deitada(scan) if ctx.opcao("composicao.deitadas", True) else None
    if n in ctx.livro.lista("direitas"):
        ang = None
    if n in ctx.livro.deitadas:
        ang = ctx.livro.deitadas[n]
    dentro = [q["bbox"] for b in p.get("blocks", []) if b["type"] not in ("header", "page_number", "footer")
              for q in [b] + [c for c in b.get("content", []) if isinstance(c, dict) and "bbox" in c]]
    rot = Rodada((min(q[0] for q in dentro), min(q[1] for q in dentro), max(q[2] for q in dentro), max(q[3] for q in dentro)), ang) \
        if ang and dentro else Rodada()
    pos = rot.pos
    IMGS = [c["bbox"] for b in p.get("blocks", []) if b["type"] == "image" for c in b["content"] if c["type"] == "image_body"]
    jt = lambda bb: (lambda k: f' data-junto="{k}"' if k is not None and not rot else "")(junto(bb, IMGS))  # noqa: E731
    for b in p.get("blocks", []):
        t = b["type"]
        if t == "traco":    # a printed rule, in the box measured on the scan
            blocos.append(f'<div class="traco" style="{pos(b["bbox"])}"></div>')
            continue
        if t == "pontos":   # a printed line of dots: one dot every 2.6 % of the page width, as on paper
            # or the step measured on the paper (``passo``, a fraction of the page: close dots on a title page)
            passo = 100 * b.get("passo", 0.026) / max(0.01, b["bbox"][2] - b["bbox"][0])
            blocos.append(f'<div class="pontos" style="{pos(b["bbox"])};background-size:{passo:.2f}% 100%"></div>')
            continue
        if t == "image":
            for c in b["content"]:
                if c["type"] == "image_body":
                    src = mj_dir / c["image_path"]
                    dst = f"p{n:03d}-{Path(c['image_path']).stem}.png"
                    ix0, iy0, ix1, iy1 = c["bbox"]
                    caixas_marca = [((x0 - ix0) / (ix1 - ix0), (y0 - iy0) / (iy1 - iy0), (x1 - ix0) / (ix1 - ix0), (y1 - iy0) / (iy1 - iy0))
                                    for x0, y0, x1, y1 in ctx.marcas.get(n - 1, []) if x0 < ix1 and x1 > ix0 and y0 < iy1 and y1 > iy0]
                    e_foto = f"p{n:03d}-{IMGS.index(c['bbox']) + 1}" in ctx.fotos
                    tinta(src, imagens / dst, caixas_marca, foto=e_foto, papel_pagina=papel_em_volta(scan, c["bbox"]) if e_foto else None)
                    blocos.append(f'<img class="gravura" data-g="{IMGS.index(c["bbox"])}" style="{pos(c["bbox"])}" src="imagens/{dst}" alt="">')
                else:
                    cls = "legenda" if c["type"] == "image_caption" else "rodape"
                    tl = texto(tirar_linhas_de_marca(c))
                    caixas.append((c["bbox"], tl))
                    leg_html = negrito(com_notas(tl, n, usadas, ctx))
                    if c.get("emenda"):
                        leg_html = re.sub(r"\*([^*<>]+)\*", r"<em>\1</em>", leg_html)
                        emendada.append(c["emenda"])
                    blocos.append(f'<div class="b {cls}"{jt(c["bbox"])} style="{pos(c["bbox"])}"><span>{leg_html}</span></div>')
        elif t == "table":
            for c in b.get("content", []):
                if c.get("type") == "table_body":
                    tab_html = notas_na_tabela(negrito(tabela(texto(c))), n, usadas, ctx)
                    if b.get("emenda"):
                        tab_html = re.sub(r"\*([^*<>]+)\*", r"<em>\1</em>", tab_html)
                    caixas.append((c["bbox"], html.unescape(re.sub(r"<[^>]+>", " ", tab_html))))
                    blocos.append(f'<div class="b tabela{(" " + b["estilo"]) if b.get("estilo") else ""}" style="{pos(c["bbox"])}"><span>{tab_html}</span></div>')
                    if b.get("emenda"):
                        emendada.append(b["emenda"])
                elif texto(c).strip():
                    caixas.append((c["bbox"], texto(c)))
                    leg_html = negrito(com_notas(texto(c), n, usadas, ctx))
                    if c.get("emenda"):
                        leg_html = re.sub(r"\*([^*<>]+)\*", r"<em>\1</em>", leg_html)
                        emendada.append(c["emenda"])
                    blocos.append(f'<div class="b legenda" style="{pos(c["bbox"])}"><span>{leg_html}</span></div>')
        elif t == "index":
            itens = []
            for l in linhas(b):
                # the «Pág.» over the numbers, small and on the right, as on paper; in an emenda an empty line is the
                # space between groups
                if re.fullmatch(r"\s*P[áa]g(?:ina)?s?\.?\s*", l):
                    itens.append(f'<div class="item" style="justify-content:flex-end"><em style="font-size:.75em">{html.escape(l.strip())}</em></div>')
                    continue
                if not l.strip() and b.get("emenda"):
                    itens.append('<div class="item" style="height:.7em"></div>')
                    continue
                m = re.match(r"^(.*?)[\s.]*?\s(\d+(?:,\s*\d+)*(?:\s*fr\.)?|\d+:\d+)$", l.strip())
                if m and m.group(1).strip(" ."):
                    itens.append(f'<div class="item"><i>{expoentes(html.escape(m.group(1).rstrip(" .")))}</i><b></b><em>{html.escape(m.group(2))}</em></div>')
                elif re.search(r"(\.\s*){2,}$", l):
                    itens.append(f'<div class="item"><i>{expoentes(html.escape(l.rstrip(" .")))}</i><b></b></div>')
                else:
                    itens.append(f'<div class="item"><i>{html.escape(l)}</i></div>')
                # the continuation of a name broken on paper goes in indented
                if re.match(r"^[a-zà-ÿ]", l.strip()):
                    itens[-1] = itens[-1].replace('<div class="item">', '<div class="item cont">', 1)
                # the steps of a printed contents page: in an emenda, every two leading spaces are one step
                elif b.get("emenda") and (l[:2] == "  "):
                    itens[-1] = itens[-1].replace('<div class="item">', f'<div class="item recuo{min(3, (len(l) - len(l.lstrip(" "))) // 2)}">', 1)
            itens = [negrito(x) for x in itens]
            if b.get("emenda"):
                itens = [re.sub(r"\*([^*<>]+)\*", r'<span class="it">\1</span>', x) for x in itens]
            # an emended contents block widens to the column's margin, where the numbers are
            bb = [b["bbox"][0], b["bbox"][1], max(b["bbox"][2], 0.475), b["bbox"][3]] if b.get("emenda") else b["bbox"]
            caixas.append((bb, "\n".join(linhas(b))))
            blocos.append(f'<div class="b indice" style="{pos(bb)}"{(" title=" + chr(34) + html.escape(b["emenda"]) + chr(34)) if b.get("emenda") else ""}><span>{"".join(itens)}</span></div>')
            if b.get("emenda"):
                emendada.append(b["emenda"])
        else:
            if t == "equation" and not b.get("emenda"):   # the formula as text, not LaTeX
                b = dict(b, content=formula(texto(b.get("content", ""))))
            cls = classe_do_bloco(b, ctx)
            # a paragraph that starts in the block is indented, as on paper; one that comes from before (starts in
            # lower case) is not
            recuo = ' class="recuo"' if cls == "corpo" and re.match(MAIUSCULA, texto(b["content"]).lstrip()) else ""
            # verse: two lines or more nearly all starting in capitals, each line on its own, no indent nor justification
            vs = [l for l in texto(b["content"]).split("\n") if l.strip()]
            if cls == "corpo" and len(vs) >= 2 and sum(bool(re.match(MAIUSCULA, l.strip())) for l in vs) >= 0.75 * len(vs):
                recuo = ' class="verso"'
            # a block formula in the middle, each row of an array on its line
            if t == "equation" and not b.get("emenda"):
                recuo = ' style="white-space:pre-line;text-align:center;hyphens:none"'
            corrido = sem_hifen(texto(b["content"]))
            caixas.append((b["bbox"], corrido))
            corpo_html = negrito(com_notas(corrido, n, usadas, ctx))
            if b.get("italico"):      # in emendas, *this* is italic (the reader does not mark italics)
                corpo_html = re.sub(r"\*([^*<>]+)\*", r"<em>\1</em>", corpo_html)
            blocos.append(f'<div class="b {cls}"{jt(b["bbox"]) if t in ("text", "paragraph_title") else ""} style="{pos(b["bbox"])}"><span{recuo}>{corpo_html}</span></div>')
            if b.get("emenda"):
                emendada.append(b["emenda"])
    if IMGS and not rot:
        for g in legendas_perdidas(n, pg, p.get("blocks", []), IMGS, ctx):
            corpo_v = html.escape(g["texto"]).replace("\n", "<br>")
            caixas.append((g["bbox"], g["texto"]))
            blocos.append(f'<div class="b legenda vision" data-junto="{g["k"]}" title="{html.escape(ctx.texto_ui("lida_pelo_vision"))}" style="{pos(g["bbox"])}"><span>{corpo_v}</span></div>')
            ctx.legendas_vision.setdefault(n, []).append({"texto": g["texto"], "bbox": [round(v, 4) for v in g["bbox"]]})
    # the reading against the PDF's own text layer (the Internet Archive's, for its scans)
    palavras = lambda s: re.findall(r"[\wÀ-ÿ'’.-]+", s)  # noqa: E731
    lida = palavras(" ".join(texto(b.get("content", "")) for b in p.get("blocks", [])))
    camada = palavras(pg.get_textpage().get_text_range())
    com_camada = len(camada) > 20
    pares = []
    for op, a0, a1, b0, b1 in difflib.SequenceMatcher(None, camada, lida, autojunk=False).get_opcodes():
        if op == "replace" and a1 - a0 <= 3 and b1 - b0 <= 3:
            pares.append((" ".join(camada[a0:a1]), " ".join(lida[b0:b1])))
    # a rule does not cross a block that spans both columns: it is cut there
    largos = [b["bbox"] for b in p.get("blocks", []) if b["bbox"][2] - b["bbox"][0] > 0.6]
    pedacos = []
    usar_filetes = ctx.opcao("composicao.filetes", True)
    for xf, t0, t1 in ([] if rot or not usar_filetes else filetes(pg, p.get("blocks", []))):
        troco = [(t0, t1)]
        for x0, y0, x1, y1 in largos:
            if x0 < xf < x1:
                troco = [q for a, b_ in troco for q in ((a, min(b_, y0)), (max(a, y1), b_)) if q[1] - q[0] > 0.01]
        pedacos += [(xf, a, b_) for a, b_ in troco]
    for xf, t0, t1 in pedacos:
        blocos.append(f'<div class="filete" style="left:{xf*100:.2f}%;top:{t0*100:.2f}%;height:{(t1-t0)*100:.2f}%"></div>')
    if rot:
        (X0, Y0, X1, Y1), a = rot.caixa, rot.ang
        rodados = [x for x in blocos if "--rodar:1" in x]
        blocos = [x for x in blocos if "--rodar:1" not in x] + [
            f'<div class="deitada" data-ang="{a}" style="{Rodada().pos((X0, Y0, X1, Y1))}"><div class="rodada">{"".join(rodados)}</div></div>']
    return Pagina(n, w / h, nome_scan, blocos, pares, len(lida), sorted(usadas), emendada, com_camada,
                  " ".join(t for _, t in caixas), caixas)


def compor_livro(ctx: Contexto, pdf, mj: dict, basico: dict | None, mj_dir: Path, imagens: Path) -> list[Pagina]:
    paginas = []
    pags_basico = {q["page_idx"]: q for q in basico["pages"]} if basico else {}
    for p in mj["pages"]:
        n = p["page_idx"] + 1
        pedida = not ctx.paginas_pedidas or n in ctx.paginas_pedidas
        if pedida and ctx.segunda == "apple-vision" and str(n) not in ctx.vision and apple_vision.disponivel():
            vision_linhas(n, pdf[p["page_idx"]], ctx)      # the second reading of the page, read once and cached
        p = dict(p, blocks=blocos_da_pagina(p, pags_basico.get(p["page_idx"]), ctx))
        if not pedida:
            continue
        paginas.append(compor_pagina(p, pdf[p["page_idx"]], ctx, imagens, mj_dir))
        print(f"  p. {n}", flush=True)
    return paginas
