"""The engravings on the text page: ink only over transparency (line engravings), the halftone photographs that
keep their greys, and the colour plates in colour on the page's paper."""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image, ImageFilter

PAPEL = (0xF4, 0xEC, 0xD8)        # the paper of the text page
TINTA = (0x2A, 0x21, 0x18)        # its ink


def a_cores(src: Path | str) -> bool:
    """A colour plate: blurred (the moiré and colour fringes of the scan go), vivid colour on more than a tenth of
    the points, in more than one hue, or in one hue that is not the yellow of old paper. Single-ink lithographs on
    yellowed paper and engravings with colour fringes stay out."""
    bl = np.asarray(Image.open(src).convert("RGB").resize((300, 300)).filter(ImageFilter.GaussianBlur(4)).convert("HSV"), dtype=np.float64)
    viva = (bl[..., 1] > 90) & (bl[..., 2] > 60)
    if viva.mean() <= 0.10:
        return False
    hist = np.histogram(bl[..., 0][viva], bins=12, range=(0, 256))[0] / viva.sum()
    tons = (hist > 0.08).sum()
    dominante = (hist.argmax() + 0.5) * 256 / 12
    return bool(tons >= 2 or not (10 <= dominante <= 50))


def sem_marca_na_imagem(a: np.ndarray, caixas: Sequence[Sequence[float]] = ()) -> np.ndarray:
    """A watermark inside a plate, which the reader saw as text (its box says where): inside that box only, each
    colourless point that stands out from a wide median of its surroundings becomes background, with the grain of
    the paper just above it when that is paper."""
    h, w = a.shape[:2]
    for x0, y0, x1, y1 in caixas:
        xa, xb = max(0, int((x0 - 0.01) * w)), min(w, int((x1 + 0.01) * w))
        ya, yb = max(0, int((y0 - 0.01) * h)), min(h, int((y1 + 0.01) * h))
        if xb - xa < 8 or yb - ya < 8:
            continue
        f = a[ya:yb, xa:xb]
        z = Image.fromarray(f.astype(np.uint8))
        med = np.asarray(z.resize((max(1, z.width // 4), max(1, z.height // 4))).filter(ImageFilter.MedianFilter(11))
                         .resize(z.size, Image.BILINEAR), dtype=np.float32)
        m = (np.abs(f.mean(axis=2) - med.mean(axis=2)) > 12) & (f.max(axis=2) - f.min(axis=2) < 35) & (med.max(axis=2) - med.min(axis=2) < 35)
        m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 0
        acima = a[max(0, ya - (yb - ya)):ya, xa:xb]
        if acima.shape[0] == yb - ya:
            fundo_ok = (acima.max(axis=2) - acima.min(axis=2) < 35) & (np.abs(acima.mean(axis=2) - med.mean(axis=2)) < 20)
            f[m & fundo_ok] = acima[m & fundo_ok]
            m = m & ~fundo_ok
        f[m] = med[m]
    return a


def cores(src: Path | str, dst: Path | str, marcas: Sequence[Sequence[float]] = ()) -> None:
    """A colour plate on the page, in colour: the paper is measured per channel and then by its local light, and
    turned into the exact paper of the page, so the plate sits on the sheet without a box around it."""
    im = Image.open(src).convert("RGB")
    a = sem_marca_na_imagem(np.asarray(im, dtype=np.float32).copy(), marcas)
    im = Image.fromarray(a.astype(np.uint8))
    glob_ = np.percentile(a.reshape(-1, 3), 92, axis=0)
    peq = im.resize((max(1, im.width // 4), max(1, im.height // 4)))
    local = np.asarray(peq.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(10)).resize(im.size, Image.BILINEAR), dtype=np.float32)
    fundo = np.maximum(local, glob_ * 0.97)
    rel = np.clip(a / np.maximum(fundo, 1), 0, 1)
    lum = rel.mean(axis=2, keepdims=True)
    croma = rel.max(axis=2, keepdims=True) - rel.min(axis=2, keepdims=True)
    w = np.clip((lum - 0.72) / 0.16, 0, 1) * np.clip((0.16 - croma) / 0.08, 0, 1)
    rel = rel * (1 - w) + w
    Image.fromarray(np.clip(rel * np.array(PAPEL, dtype=np.float32), 0, 255).astype(np.uint8)).save(dst)


def tinta(src: Path | str, dst: Path | str, marcas: Sequence[Sequence[float]] = (), foto: bool = False,
          papel_pagina: float | None = None) -> None:
    """An engraving as ink only, over transparency, so the page shows through. The light of the scan is not even:
    the paper is estimated on the margins of the crop as a plane, and every point is measured against it. Lighter
    than 90 % of the paper is transparent, darker than 30 % is full ink, half ink in between, for the fine lines.
    A halftone photograph keeps its greys from end to end; only the paper is cut."""
    if a_cores(src):
        return cores(src, dst, marcas)
    g = np.asarray(Image.open(src).convert("L"), dtype=np.float64)
    h, w = g.shape
    m = max(2, int(min(h, w) * 0.04))
    borda = np.zeros_like(g, dtype=bool)
    borda[:m, :] = borda[-m:, :] = True
    borda[:, :m] = borda[:, -m:] = True
    ys, xs = np.nonzero(borda)
    v = g[borda]
    claros = v >= np.percentile(v, 40)
    A = np.c_[xs[claros], ys[claros], np.ones(claros.sum())]
    coef, *_ = np.linalg.lstsq(A, v[claros], rcond=None)
    yy, xx = np.mgrid[0:h, 0:w]
    papel = np.clip(coef[0] * xx + coef[1] * yy + coef[2], 1, 255)
    rel = g / papel
    alfa = np.clip((0.90 - rel) / (0.90 - 0.30), 0, 1)
    if foto:
        alfa = np.clip((0.96 - rel) / (0.96 - 0.10), 0, 1) ** 0.9
    # A photograph's paper is not measured on the margins of its crop, which belong to the photograph (a sky, light
    # ground) and came out as paper: it is measured on the page around it (``papel_pagina``). And each grey of the
    # scan keeps its tone on the page's paper: the page's ink (#2a2118) covers 85.6 % of the paper's light (#f4ecd8),
    # and the half-tone of a point is the share of the light it lacks.
    if foto and papel_pagina:
        alfa = np.clip((1 - g / papel_pagina) / (1 - 0x22 / 0xEB), 0, 1)
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = TINTA
    rgba[..., 3] = np.round(alfa * 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(dst)


def papel_em_volta(scan: Image.Image, bb: Sequence[float]) -> float | None:
    """The paper around an engraving, on the page's scan: the light of a ring from 1.5 to 4 % of the page around its
    box, at the tone the paper takes (the 80th percentile: neighbouring letters do not count)."""
    g = np.asarray(scan.convert("L"), dtype=np.float64)
    h, w = g.shape
    x0, y0, x1, y1 = bb
    fora = np.zeros_like(g, dtype=bool)
    fora[max(0, int((y0 - .04) * h)):int((y1 + .04) * h), max(0, int((x0 - .04) * w)):int((x1 + .04) * w)] = True
    fora[max(0, int((y0 - .015) * h)):int((y1 + .015) * h), max(0, int((x0 - .015) * w)):int((x1 + .015) * w)] = False
    return float(np.percentile(g[fora], 80)) if fora.any() else None
