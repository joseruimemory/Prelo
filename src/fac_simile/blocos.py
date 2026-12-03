"""Stages 3 and 4 for one page: the blocks of the vision reading, with the text chosen between the readings
(the period plugin's ``juntar_leituras``) and the book's emendas applied, then cleaned of what is not the book's
(a page read twice, the scanner's watermark, the model's own chatter)."""
from __future__ import annotations

import difflib
import re
from typing import Any

from .alucinacoes import MARCA_MODELO, sem_alucinacoes
from .contexto import Contexto
from .texto import palavras_simples, texto


def graficos_como_gravuras(m: dict | None) -> None:
    """MinerU marks bar charts «chart» (chart_body, chart_caption, chart_footnote); downstream everything knows
    «image». A chart that fills nearly the whole page is not one: in booklets those are blank pages with the
    other side showing through, and they stay as they were."""
    for p in (m or {}).get("pages", []):
        for b in p.get("blocks", []):
            bb = b.get("bbox") or [0, 0, 1, 1]
            if b.get("type") == "chart" and (bb[2] - bb[0]) * (bb[3] - bb[1]) <= 0.6:
                b["type"] = "image"
                for c in b.get("content", []):
                    if isinstance(c, dict):
                        c["type"] = {"chart_body": "image_body", "chart_caption": "image_caption",
                                     "chart_footnote": "image_footnote"}.get(c.get("type"), c.get("type"))


def desdobrar(blocos: list[dict]) -> list[dict]:
    """A paragraph read twice: the model gave the first wide lines and, over them, the whole paragraph in the
    narrow column beside an engraving. When two text blocks really overlap (by more than 0.004 of the page: boxes
    that touch by rounding do not count) and start with the same three words, the second keeps only the
    continuation and starts where the first ends. The continuation starts after what the second block repeats of
    the first, read from the start and in sequence (gaps of two words at most, the maimed ones), not after the last
    word they share anywhere; and the cut is made only if the second repeats most of the first (60 %) or starts on
    the same line as it (the maimed start), otherwise they are two paragraphs («F. vesca, var.», twice). A block
    emended by hand is cut like any other."""
    fora: list[dict] = []
    for x in blocos:
        a = next((y for y in reversed(fora) if y.get("type") == "text"), None)
        if a is not None and x.get("type") == "text" and "bbox" in x and "bbox" in a:
            ta, tb = texto(a.get("content", "")), texto(x.get("content", ""))
            pa, pb_ = ta.split(), tb.split()
            na, nb = palavras_simples(ta), palavras_simples(tb)
            ha = a["bbox"][3] - a["bbox"][1]
            if (len(na) >= 3 and nb[:3] == na[:3] and x["bbox"][1] < a["bbox"][3] - 0.004
                    and len(na) == len(pa) and len(nb) == len(pb_)):
                fim_a = fim_b = 0
                for k in difflib.SequenceMatcher(None, na, nb, autojunk=False).get_matching_blocks():
                    if not k.size or k.a - fim_a > 2 or k.b - fim_b > 2:
                        break
                    fim_a, fim_b = k.a + k.size, k.b + k.size
                while fim_a < len(na) and fim_b < len(nb) and na[fim_a].startswith(nb[fim_b]):
                    fim_a += 1
                    fim_b += 1
                mesma_linha = abs(x["bbox"][1] - a["bbox"][1]) < 0.5 * ha
                if fim_a >= 0.6 * len(na) or mesma_linha:
                    resto = " ".join(pb_[fim_b:])
                    if not resto:
                        continue
                    bb = list(x["bbox"])
                    if a["bbox"][3] < bb[3]:      # it starts where the first ends; inside the first, it keeps its box
                        bb[1] = a["bbox"][3]
                    x = dict(x, bbox=bb, content=[{"type": "text", "content": resto}])
        fora.append(x)
    return fora


# The scanner's watermark at the foot of the page («Digitized by Google»), and its crooked readings.
MARCA = re.compile(r"(?i)^\W*(digiti\w*\s*(by)?\s*)?(by\s+)?G[o0]{1,2}[gq]\w{0,2}e?\W*$|^\W*digiti\w*\s+by\b")
MARCA_DENTRO = re.compile(r"(?i)[ \t]*\b\w*[iy][sz]ed[\s.·]*by[\s.·]*G[o0]{1,2}[gq]\w{0,2}e?\b")
# What the vision model writes instead of text on a blank or unreadable page.
CONVERSA = re.compile(r"(?i)^\W*(the (provided )?image\b|this image\b|there is no (visible )?text|no (visible |legible )?"
                      r"text\b|i (cannot|can't|am unable)|unable to (recognize|read|extract))")


def tirar_linhas_de_marca(c: Any) -> Any:
    """The watermark as the last line of a larger block, or glued to the end of the text."""
    if isinstance(c, str):
        c = MARCA_DENTRO.sub("", c)
        return "\n".join(l for l in c.split("\n") if not MARCA.search(l.strip()))
    if isinstance(c, list):
        return [tirar_linhas_de_marca(x) for x in c]
    if isinstance(c, dict) and "content" in c:
        return dict(c, content=tirar_linhas_de_marca(c["content"]))
    return c


def e_marca(b: dict) -> bool:
    t = texto(b.get("content", ""))
    return b.get("type") != "image" and len(t) < 40 and bool(MARCA.search(t.strip()))


def sem_marca(blocos: list[dict]) -> list[dict]:
    # the model's marker in square brackets («[No text]») is not chatter: it goes on to the hallucination guard,
    # which leaves it as a notice for review
    blocos = [b for b in blocos if b.get("type") == "image" or not CONVERSA.search(texto(b.get("content", "")))
              or re.fullmatch(MARCA_MODELO + r"\s*", texto(b.get("content", "")))]
    # a block that was only the watermark («Digitized by Google» at the foot of each page), left empty without it, or with
    # only a sign of the mark's line («•», «-»), goes whole: it is not the book's
    fora = []
    for b in blocos:
        if b.get("type") != "image" and "content" in b:
            c = tirar_linhas_de_marca(b["content"])
            if texto(b["content"]).strip() and texto(c) != texto(b["content"]) and not re.search(r"\w", texto(c)):
                continue
            b = dict(b, content=c)
        fora.append(b)
    return [b for b in fora if not e_marca(b)]


def sem_cabeca_repetida(blocos: list[dict]) -> list[dict]:
    """The running head read twice: MinerU gives the head and the page number their own blocks and starts the
    first paragraph over them with the same words. They come out of the paragraph, which then starts under the
    head."""
    cabecas = [b for b in blocos if b.get("type") in ("header", "page_number")]
    if not cabecas:
        return blocos
    fora = []
    for b in blocos:
        if (b.get("type") == "text" and isinstance(b.get("content"), list) and len(b["content"]) == 1
                and isinstance(b["content"][0].get("content"), str)):
            t = b["content"][0]["content"]
            mudou = False
            for h in sorted(cabecas, key=lambda h: h["bbox"][0]):
                ht = texto(h.get("content", "")).strip()
                if not ht or not (h["bbox"][1] < b["bbox"][3] and h["bbox"][3] > b["bbox"][1]):
                    continue
                m = re.match(r"\s*" + r"\W*".join(re.escape(w) for w in ht.split()) + r"[\s.,]*", t)
                if m:
                    t = t[m.end():]
                    mudou = True
            if mudou and t.strip():
                topo = max(h["bbox"][3] for h in cabecas)
                b = dict(b, content=[dict(b["content"][0], content=t)],
                         bbox=[b["bbox"][0], max(b["bbox"][1], topo), b["bbox"][2], b["bbox"][3]])
        fora.append(b)
    return fora


def _linhas_dentro(bb: list[float], linhas: list[dict]) -> str:
    """The Apple Vision lines whose middle falls inside the box ``bb`` (fractions of the page), top to bottom."""
    x0, y0, x1, y1 = bb
    dentro = [l for l in linhas if "bbox" in l and x0 - .005 <= (l["bbox"][0] + l["bbox"][2]) / 2 <= x1 + .005
              and y0 - .005 <= (l["bbox"][1] + l["bbox"][3]) / 2 <= y1 + .005]
    return "\n".join(l.get("t", "") for l in sorted(dentro, key=lambda l: (l["bbox"][1], l["bbox"][0])))


def _so_texto(x: dict) -> bool:
    """A block with one piece of plain text, the kind the period's rule can weigh word by word."""
    c = x.get("content")
    return (x.get("type") not in ("image", "index", "table", "equation") and isinstance(c, list) and len(c) == 1
            and isinstance(c[0], dict) and isinstance(c[0].get("content"), str))


def _com_leituras_e_emendas(pv: dict, pb: dict | None, ctx: Contexto) -> list[dict]:
    if not pb:
        pb = {"blocks": []}
    iguais = {(x["type"], tuple(round(c, 3) for c in x["bbox"])): x for x in pb.get("blocks", [])}
    n = pv["page_idx"] + 1
    fora: list[dict] = []
    for i, x in enumerate(pv.get("blocks", [])):
        e = ctx.emendas.get((n, i))
        # an emended caption of an engraving or a table: {"pagina", "bloco", "legenda": k, "texto", "porque"}, k the
        # piece of the block (its caption or footnote); *this* is italic and **this** bold
        if x.get("type") in ("image", "table") and any(k[:2] == (n, i) for k in ctx.legendas_e):
            x = dict(x, content=[dict(c, content=ctx.legendas_e[(n, i, k)]["texto"], emenda=ctx.legendas_e[(n, i, k)]["porque"])
                                 if (n, i, k) in ctx.legendas_e and isinstance(c, dict) else c
                                 for k, c in enumerate(x.get("content", []))])
        # a block checked on the scan that the hallucination guard would take for invented (a quotation of Hamlet in
        # English): it stays as read, and the guard does not look at it
        if e and e.get("conferido"):
            x = dict(x, conferido=e["porque"])
            e = None
        if e and e.get("apagar"):
            continue          # a block that is not the book's (a former owner's signature taken for an engraving)
        if e and "tabela" in e:
            corpo = next((c for c in x.get("content", []) if isinstance(c, dict) and c.get("type") == "table_body"), None)
            if corpo is None:  # a text block that was a table
                fora.append(dict(x, type="table", bbox=e.get("caixa", x["bbox"]), emenda=e["porque"], estilo=e.get("estilo", ""),
                                 content=[{"type": "table_body", "bbox": e.get("caixa", x["bbox"]), "content": e["tabela"]}]))
            else:
                fora.append(dict(x, content=[dict(corpo, content=e["tabela"])] + [c for c in x["content"] if c.get("type") != "table_body"],
                                 emenda=e["porque"], estilo=e.get("estilo", "")))
            continue
        if e and "texto" in e:
            # «tipo» changes the block's type (the items «b) Nos terrenos leves…» MinerU gave as titles are text)
            # «corrido»: true makes it a paragraph, however short (59 letters over two printed lines were set as a
            # centred display line); «caixa» changes its box (a line whose read box began at the indent, which the
            # paragraph's indent then doubled)
            fora.append(dict(x, type=e.get("tipo", x["type"]), content=[{"type": "text", "content": e["texto"]}],
                             emenda=e["porque"], italico=True, **({"corrido": True} if e.get("corrido") else {}),
                             **({"bbox": e["caixa"]} if "caixa" in e else {})))
            continue
        if e:
            fora.append(dict(x, type="index", content=[{"type": "text", "content": l} for l in e["linhas"]], emenda=e["porque"]))
            continue
        # a list with dot leaders (a contents page, a price list) given as text: line by line, from the vision
        # reading, which keeps the line breaks
        ls = [l for l in texto(x.get("content", "")).split("\n") if l.strip()]
        if x["type"] == "text" and len(ls) >= 4 and sum(bool(re.search(r"(\.\s*){2,}[\d\s,]*(fr\.)?\s*$", l)) for l in ls) > len(ls) / 2:
            fora.append(dict(x, type="index", content=[{"type": "text", "content": l} for l in ls]))
            continue
        y = iguais.get((x["type"], tuple(round(c, 3) for c in x["bbox"])))
        if y and x["type"] not in ("image", "index") and isinstance(x.get("content"), list) and len(x["content"]) == 1 and len(y.get("content", [])) == 1:
            ctx.pagina_atual = n
            x = dict(x, content=[dict(x["content"][0], content=ctx.cadeia.chamar(
                "juntar_leituras", texto(y["content"]), texto(x["content"]), ctx))])
        elif ctx.segunda == "apple-vision" and _so_texto(x) and (outra := _linhas_dentro(x["bbox"], ctx.vision.get(str(n), []))):
            # no letter-by-letter reading: Apple Vision's lines in the block's box are the second reading
            ctx.pagina_atual = n
            x = dict(x, content=[dict(x["content"][0], content=ctx.cadeia.chamar(
                "juntar_leituras", outra, texto(x["content"]), ctx))])
        fora.append(x)
    for e in ctx.novos:   # blocks the reading missed, line by line, in the box measured on the scan
        if e["pagina"] == n:
            fora.append({"type": e.get("tipo", "text"), "bbox": e["caixa"], "content": [{"type": "text", "content": e.get("texto", "")}],
                         "emenda": e["porque"], "italico": True, **({"passo": e["passo"]} if "passo" in e else {})})
    return fora


def blocos_da_pagina(pv: dict, pb: dict | None, ctx: Contexto) -> list[dict]:
    """The blocks of one page, read, chosen, emended and cleaned, with what the model invented set aside."""
    bl = sem_cabeca_repetida(desdobrar(_com_leituras_e_emendas(pv, pb, ctx)))
    ctx.marcas[pv["page_idx"]] = [b["bbox"] for b in bl if e_marca(b)]
    return sem_alucinacoes(sem_marca(bl), pv["page_idx"] + 1, ctx)
