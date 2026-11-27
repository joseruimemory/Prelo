"""Pages printed sideways (a table turned 90 degrees on the paper). The ink is measured on the page image: with the
rules taken out, letters are joined into lines, standing and lying; on an upright page nearly all the ink makes lying
lines, on a sideways one standing lines (measured: sideways pages 9 to 47 times more standing ink, upright ones below
1.3; the cut is 3). Then reading decides: Tesseract reads the page as lying lines upright and turned both ways, and
counts the words of three letters or more read with confidence above 70. The page turns only when the best turn reads
at least 15 words and twice the upright page.

Both are optional: without the Tesseract command or without OpenCV (the ``deitadas`` extra) every page
is upright, and the engine says so once. A book corrects the measure by hand with ``[paginas] direitas`` and
``[paginas] deitadas`` in its manifest."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile

import numpy as np

TESSERACT = shutil.which("tesseract") or ("/opt/homebrew/bin/tesseract" if os.path.exists("/opt/homebrew/bin/tesseract") else None)
_avisado = False


def disponivel() -> bool:
    """Tesseract and OpenCV are both at hand; otherwise every page is upright (said once)."""
    global _avisado
    try:
        import cv2  # noqa: F401
        falta = None if TESSERACT else "the tesseract command"
    except ImportError:
        falta = "OpenCV (the «deitadas» extra: opencv-python-headless)" + ("" if TESSERACT else " and the tesseract command")
    if falta and not _avisado:
        print(f"· pages printed sideways are not looked for: {falta} is missing (every page is upright)", flush=True)
        _avisado = True
    return falta is None


def em_pe(im) -> float:
    """How many times more ink in standing lines than in lying lines (an upright page gives less than 1)."""
    import cv2
    g = np.asarray(im.convert("L"))
    H, W = g.shape
    g = g[int(H * .07):int(H * .95), int(W * .05):int(W * .95)]
    b = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 25, 15)
    for k in ((41, 1), (1, 41)):
        b = cv2.subtract(b, cv2.morphologyEx(b, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, k)))
    tinta = []
    for k in ((15, 1), (1, 15)):
        d = cv2.morphologyEx(b, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, k))
        st = cv2.connectedComponentsWithStats(d)[2][1:]
        st = st[st[:, 4] > 30]
        comprida = st[:, 2] > 4 * st[:, 3] if k[0] > 1 else st[:, 3] > 4 * st[:, 2]
        tinta.append(int((comprida * st[:, 4]).sum()))
    return tinta[1] / max(tinta[0], 1)


def palavras(im) -> int:
    """Words of 3+ letters Tesseract reads with confidence above 70, reading lying lines only."""
    if not TESSERACT:
        return 0
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        im.convert("L").save(f.name)
        r = subprocess.run([TESSERACT, f.name, "-", "--psm", "6", "tsv"], capture_output=True, text=True).stdout
    n = 0
    for l in r.splitlines()[1:]:
        c = l.split("\t")
        if len(c) == 12 and c[11].strip().isalpha() and len(c[11].strip()) >= 3 and float(c[10]) > 70:
            n += 1
    return n


def deitada(im) -> int | None:
    """None for an upright page; otherwise the angle the content is turned on the paper (-90 or 90)."""
    if not disponivel():
        return None
    pequena = im.copy()
    pequena.thumbnail((10000, 1000))
    if em_pe(pequena) < 3:
        return None
    g = im.convert("L")
    if max(g.size) > 1400:
        g = g.copy()
        g.thumbnail((1400, 1400))
    direita, esq, dir_ = palavras(g), palavras(g.rotate(90, expand=True)), palavras(g.rotate(-90, expand=True))
    melhor = max(esq, dir_)
    if melhor < 15 or melhor < 2 * direita:
        return None
    return -90 if dir_ >= esq else 90
