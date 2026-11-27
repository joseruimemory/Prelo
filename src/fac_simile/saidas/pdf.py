"""Stage 6b: a searchable PDF. The book's own PDF (the scans, untouched and not recompressed) with an invisible text
layer: the chosen and emended text of each block, set in the block's box, line by line, so that a search in any PDF
reader lands on the right lines and a copy gives the period spelling. A text layer the PDF already had (an earlier OCR,
the Internet Archive's) is taken out of the pages that get ours, so a search finds each word once.

Only pypdfium2 is used (no new dependency). The layer is set in the standard Helvetica (not embedded; the text is
invisible), so characters outside Latin-1 are written as their nearest Latin-1 form («⁄» as «/»)."""
from __future__ import annotations

import ctypes
import re
import unicodedata
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as raw

_ESTREITAS = set("il.,;:'!|ftjrI()[]{} ")
_LARGAS = set("mwMW—")
_TROCAS = {"⁄": "/", "′": "'", "’": "’", "ᵐ": "m", "ª": "ª", "º": "º", "→": "->", "≤": "<=", "≥": ">=", "≠": "!=",
           "≈": "~", "∞": "oo", "√": "V", "α": "a", "β": "b", "γ": "g", "δ": "d", "Δ": "D", "μ": "µ", "π": "pi",
           "σ": "s", "Σ": "S", "∓": "-/+"}


def _latin1(t: str) -> str:
    fora = []
    for c in t:
        c = _TROCAS.get(c, c)
        try:
            c.encode("cp1252")
            fora.append(c)
        except UnicodeEncodeError:
            n = unicodedata.normalize("NFKD", c)
            fora.append("".join(x for x in n if x.encode("cp1252", "ignore")) or "?")
    return "".join(fora)


def _largura(t: str) -> float:
    """The width of a string in Helvetica, in ems (a close approximation, enough for a text layer)."""
    s = 0.0
    for c in t:
        s += 0.28 if c in _ESTREITAS else 0.83 if c in _LARGAS else 0.667 if c.isupper() else 0.556 if c.isdigit() else 0.5
    return s


def _partir(palavras: list[str], largura_em: float) -> list[str]:
    linhas, atual = [], ""
    for w in palavras:
        tentativa = f"{atual} {w}" if atual else w
        if atual and _largura(tentativa) > largura_em:
            linhas.append(atual)
            atual = w
        else:
            atual = tentativa
    if atual:
        linhas.append(atual)
    return linhas


def _linhas_do_bloco(t: str, w_pt: float, h_pt: float) -> tuple[float, list[str]]:
    """The type size and the lines that fill a box of w_pt × h_pt with the text t."""
    palavras = t.split()
    if not palavras or w_pt <= 1 or h_pt <= 1:
        return 0, []
    f = min(h_pt / 1.15, (h_pt * w_pt / (1.15 * max(_largura(t), 1))) ** 0.5 * 1.1)
    for _ in range(60):
        ls = _partir(palavras, w_pt / f)
        if len(ls) * f * 1.15 <= h_pt + 0.5 or f < 2:
            return f, ls
        f *= 0.95
    return f, _partir(palavras, w_pt / f)


def _texto_puro(t: str) -> str:
    t = re.sub(r"\*([^*]+)\*", r"\1", t)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def com_camada(origem: Path, destino: Path, paginas: dict[int, list[tuple[list[float], str]]],
               trocas: list[tuple[str, str]] = ()) -> Path:
    """Writes ``destino``: the PDF ``origem`` with, on each page n of ``paginas``, the text of every (bbox, text)
    block as an invisible layer. ``trocas`` are the known misreadings applied to the facsimile (errado, certo)."""
    pdf = pdfium.PdfDocument(str(origem))
    for n, blocos in sorted(paginas.items()):
        if not 1 <= n <= len(pdf):
            continue
        pg = pdf[n - 1]
        W, H = pg.get_size()
        # the PDF's own text layer (an earlier OCR, the Internet Archive's) gives way to ours, so a search finds one
        for velho in list(pg.get_objects(filter=[raw.FPDF_PAGEOBJ_TEXT], max_depth=1)):
            pg.remove_obj(velho)
        for bb, t in blocos:
            t = _texto_puro(t)
            for errado, certo in trocas:
                t = t.replace(errado, certo)
            t = _latin1(t)
            x0, y0, x1, y1 = bb
            w_pt, h_pt = (x1 - x0) * W, (y1 - y0) * H
            f, ls = _linhas_do_bloco(t, w_pt, h_pt)
            for k, linha in enumerate(ls):
                obj = raw.FPDFPageObj_NewTextObj(pdf.raw, b"Helvetica", ctypes.c_float(f))
                if not obj:
                    continue
                buf = (linha + "\x00").encode("utf-16-le")
                raw.FPDFText_SetText(obj, ctypes.cast(ctypes.c_char_p(buf), ctypes.POINTER(raw.FPDF_WCHAR)))
                raw.FPDFTextObj_SetTextRenderMode(obj, raw.FPDF_TEXTRENDERMODE_INVISIBLE)
                natural = _largura(linha) * f
                ultima = k == len(ls) - 1
                esc = 1.0 if ultima or natural <= 0 else max(0.5, min(2.0, w_pt / natural))
                x = x0 * W
                y = H - (y0 * H) - (k + 1) * f * 1.15 + f * 0.25
                raw.FPDFPageObj_Transform(obj, esc, 0, 0, 1, x, y)
                raw.FPDFPage_InsertObject(pg.raw, obj)
        raw.FPDFPage_GenerateContent(pg.raw)
    destino.parent.mkdir(parents=True, exist_ok=True)
    pdf.save(str(destino))
    return destino
