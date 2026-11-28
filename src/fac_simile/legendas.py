"""Captions. Each block near an engraving is tagged with its number (``data-junto``) and the composer in the page
decides later, by type size, which are captions and gives them a size that can be read. The small lines the main
reader missed are read again by Apple Vision on the scan: those next to an engraving and outside every block go in
as captions, and are listed for review (``revisao/legendas-vision.json``).

A line counts as text when it has real words (three letters or more, read elsewhere in this book or shaped like a
word) and fewer numbers than words, and is not a table line: no «|», no dot leaders, and no lone number beside it at
the same height. A caption is centred under its engraving, unless it starts with «Fig.»/«Est.»."""
from __future__ import annotations

import re
import unicodedata

from .contexto import Contexto
from .leitores import apple_vision
from .texto import texto

_norm = lambda t: re.sub(r"[\W_]", "", unicodedata.normalize("NFC", t).lower())  # noqa: E731


def junto(bb, imgs, largura_max=1.3):
    """The number of the engraving the block is next to (below it up to 0.12 of the page, above up to 0.06, within
    its width with some slack), or None. A block much wider than the engraving (the running text) does not count."""
    x0, y0, x1, y1 = bb
    cx = (x0 + x1) / 2
    for k, (ix0, iy0, ix1, iy1) in enumerate(imgs):
        if not (ix0 - 0.05 <= cx <= ix1 + 0.05) or (x1 - x0) > largura_max * (ix1 - ix0) + 0.05:
            continue
        if (y0 >= iy1 - 0.015 and y0 - iy1 <= 0.12) or (y1 <= iy0 + 0.015 and iy0 - y1 <= 0.06):
            return k
    return None


def vision_linhas(n: int, pg, ctx: Contexto) -> list[dict]:
    if str(n) not in ctx.vision:
        ctx.vision[str(n)] = apple_vision.ler_pagina_pdf(pg)
    return ctx.vision[str(n)]


def vision_recorte(n: int, pg, bb: list[float], ctx: Contexto) -> list[dict]:
    """The Apple Vision lines inside one box of the page only, read apart (on the whole page, Vision joins in one line
    the lines of two columns at the same height), with their boxes back in fractions of the page; cached with the
    page's reading under ``"<page>:<x0>,<y0>,<x1>,<y1>"``. Without Apple Vision, what the cache has, or nothing."""
    chave = f"{n}:" + ",".join(f"{v:.3f}" for v in bb)
    if chave not in ctx.vision:
        if not apple_vision.disponivel():
            return []
        w, h = pg.get_size()
        im = pg.render(scale=3000 / h).to_pil().convert("RGB")
        x0, y0, x1, y1 = bb
        X0, Y0, X1, Y1 = int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)
        fw, fh = (X1 - X0) / (3000 * w / h), (Y1 - Y0) / 3000
        ls = apple_vision.ler_pil(im.crop((X0, Y0, X1, Y1)))
        ctx.vision[chave] = [dict(l, bbox=[x0 + l["bbox"][0] * fw, y0 + l["bbox"][1] * fh, x0 + l["bbox"][2] * fw,
                                           y0 + l["bbox"][3] * fh]) for l in ls]
    return ctx.vision[chave]


def _palavra(w: str, ctx: Contexto) -> bool:
    if ctx.vocab.get(w.lower(), 0) >= 2:
        return True
    l = w.lower()
    return bool(len(w) >= 4 and re.search(r"[aeiouáéíóúâêôãõày]", l) and re.search(r"[^aeiouáéíóúâêôãõày]", l)
                and not re.search(r"(.)\1\1", l) and not re.search(r"[a-zà-ÿ][A-ZÀ-Ý]", w))


def _contas(t: str, ctx: Contexto) -> tuple[int, int]:
    toks = re.findall(r"[^\s|]+", t)
    reais = sum(1 for x in toks if (m := re.fullmatch(r"\W*([^\W\d_]{3,})\W*", x)) and _palavra(m.group(1), ctx))
    numeros = sum(bool(re.search(r"\d", x)) for x in toks)
    return reais, numeros


def linha_de_texto(l: dict, todas: list[dict], ctx: Contexto) -> bool:
    t = l["t"]
    reais, numeros = _contas(t, ctx)
    if reais == 0 or numeros > reais or ("|" in t and numeros) or re.search(r"\.{4,}|…{2,}", t):
        return False
    x0, y0, x1, y1 = l["bbox"]
    for q in todas:
        if q is l:
            continue
        a0, b0, a1, b1 = q["bbox"]
        if min(y1, b1) - max(y0, b0) > 0.5 * min(y1 - y0, b1 - b0) and (0 <= x0 - a1 < 0.12 or 0 <= a0 - x1 < 0.12):
            r, nn = _contas(q["t"], ctx)
            if r == 0 and nn > 0:
                return False
    return True


def ao_meio(g: dict, img) -> bool:
    if re.match(r"^\W*(fig|est)", g["texto"], re.I):
        return True
    x0, _, x1, _ = g["bbox"]
    ix0, _, ix1, _ = img
    return abs((x0 + x1) / 2 - (ix0 + ix1) / 2) <= 0.15 * (ix1 - ix0)


def legendas_perdidas(n: int, pg, blocos_p: list[dict], imgs: list, ctx: Contexto) -> list[dict]:
    """The captions the main reader did not read: Apple Vision lines next to an engraving, outside the blocks and
    not in the page's text."""
    if not imgs or not (str(n) in ctx.vision or apple_vision.disponivel()):
        return []
    caixas = [q["bbox"] for b in blocos_p for q in [b] + [c for c in b.get("content", []) if isinstance(c, dict) and "bbox" in c]
              if not (isinstance(q, dict) and q.get("type") == "image_body") and not (b["type"] == "image" and q is b)]
    lido = _norm(" ".join(texto(b.get("content", "")) for b in blocos_p))
    novas = []
    todas_l = vision_linhas(n, pg, ctx)
    for l in todas_l:
        t = re.sub(r"[\s•·*®©]+$", "", l["t"]).strip()
        x0, y0, x1, y1 = l["bbox"]
        t = re.sub(r"«([^«»]*)>", r"«\1»", t)          # the closing guillemet read as «>»
        if l.get("c", 0) < 0.5 or len(_norm(t)) < 3 or _norm(t) in lido:
            continue
        area = max(1e-6, (x1 - x0) * (y1 - y0))
        if any(max(0, min(x1, c[2] + .004) - max(x0, c[0] - .004)) * max(0, min(y1, c[3] + .004) - max(y0, c[1] - .004)) / area > 0.3 for c in caixas):
            continue
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if any(ix0 <= cx <= ix1 and iy0 <= cy <= iy1 for ix0, iy0, ix1, iy1 in imgs):
            continue   # letters inside the engraving
        k = junto((x0, y0, x1, y1), imgs, largura_max=1.6)
        if k is not None:
            novas.append((k, t, [x0, y0, x1, y1], linha_de_texto(l, todas_l, ctx)))
    grupos: list[dict] = []
    for k, t, bb, boa in sorted(novas, key=lambda z: z[2][1]):
        g = grupos[-1] if grupos else None
        if g and g["k"] == k and bb[1] - g["bbox"][3] < 0.025:
            # «Fig. N» and a line ending in a full stop keep their own line, as on paper; a broken word is joined
            sep = "" if g["texto"].endswith("-") else ("\n" if g["texto"].endswith(".") or re.match(r"^(Fig|Est)\.?\s*\d+$", g["texto"].split("\n")[-1], re.I) else " ")
            g["texto"] = (g["texto"][:-1] if sep == "" else g["texto"]) + sep + t
            g["bbox"] = [min(g["bbox"][0], bb[0]), min(g["bbox"][1], bb[1]), max(g["bbox"][2], bb[2]), max(g["bbox"][3], bb[3])]
            g["boa"] = g["boa"] and boa
        else:
            grupos.append({"k": k, "texto": t, "bbox": list(bb), "boa": boa})
    return [g for g in grupos if g["boa"] and ao_meio(g, imgs[g["k"]])]
