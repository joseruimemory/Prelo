"""Stage 6c: the 3D book. The text pages of the facsimile photographed by a headless browser (at 1100 px for the page
and 2200 px for the magnifier), the engravings of the «+», the columns of each page (for the magnifier), the search
text, the notes measured on the page, the cover, and the book's record (``livro.json``) that the viewer opens with
``?livro=<id>``.

The collection plugin says how the book is bound (``[livro3d]`` in its profile): where the cover comes from, whether
the pages are re-imposed at the cover's proportion with equal margins (booklets scanned by the leaf), and so on."""
from __future__ import annotations

import contextlib
import html
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import time
from pathlib import Path
from urllib.parse import quote

import numpy as np
from PIL import Image, ImageFilter

from ..contexto import Contexto
from ..imagens import a_cores

try:
    import fcntl                # the lock on the profile (POSIX); elsewhere each run goes without it
except ImportError:            # pragma: no cover
    fcntl = None

CHROMES = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
           "/Applications/Chromium.app/Contents/MacOS/Chromium",
           "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]
PAPEL = (244, 236, 216)
PAPEL_ECRA = np.array([0xEA, 0xDF, 0xC9], dtype=np.float32)    # the page's paper as the viewer shows it, with its light
TINTA = np.array([0x2A, 0x21, 0x18], dtype=np.float32)


def chrome() -> str | None:
    """The headless browser that photographs the pages (``FACSIMILE_CHROME``, Google Chrome, Chromium), or None."""
    if os.environ.get("FACSIMILE_CHROME"):
        c = os.environ["FACSIMILE_CHROME"]
        if not (Path(c).exists() or shutil.which(c)):
            from .. import Erro
            raise Erro(f"FACSIMILE_CHROME points to {c}, which does not exist")
        return c
    return (next((x for x in CHROMES if Path(x).exists()), None)
            or shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser"))


def _chrome(*args: str) -> list[str]:
    """The browser's command line: headless; without its sandbox where it cannot have one (continuous integration
    on Linux, or running as root)."""
    sem_caixa = ["--no-sandbox"] if os.environ.get("CI") or (hasattr(os, "geteuid") and os.geteuid() == 0) else []
    return [chrome(), "--headless=new", "--disable-gpu", *sem_caixa, *args]


# --- the browser: one fixed profile and one fixed work file, reused ----------------------------------------------
# A new browser profile per run, thrown away afterwards, piles up thousands of folders (in a trash, or on a slow disk
# where each one takes minutes); two headless browsers on one profile lock up. So there is one profile and one work
# file, both in the user's cache, reused and overwritten in place, and a lock gives each photograph its turn on them.
# Each photograph has a hard ceiling (60 s): the browser runs in its own process group, and past the ceiling the whole
# group is killed, with whatever still holds the profile; a browser without a ceiling once ran 52 minutes on one page.
TECTO = 60


def _cache() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or (Path.home() / "Library" / "Caches" if platform.system() == "Darwin"
                                                else Path.home() / ".cache")
    return Path(base) / "fac-simile"


def perfil_chrome() -> Path:
    """The browser profile, fixed and reused (``FACSIMILE_CHROME_PERFIL`` to put it elsewhere)."""
    p = Path(os.environ.get("FACSIMILE_CHROME_PERFIL") or (_cache() / "chrome-perfil"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def trabalho() -> Path:
    """The folder of the one work file the browser opens, overwritten in place for each page."""
    p = _cache() / "trabalho"
    p.mkdir(parents=True, exist_ok=True)
    return p


@contextlib.contextmanager
def vez_do_chrome():
    """The turn on the profile and on the work file (another run waits for it)."""
    perfil = perfil_chrome()
    with open(perfil.parent / (perfil.name + ".trinco"), "w") as trinco:
        if fcntl:
            fcntl.flock(trinco, fcntl.LOCK_EX)
        try:
            yield perfil
        finally:
            if fcntl:
                fcntl.flock(trinco, fcntl.LOCK_UN)


def correr_chrome(args: list[str], perfil: Path, tentativas: int = 3, tecto: int = TECTO) -> str:
    """Runs the headless browser with the fixed profile, under the hard ceiling, trying again if it locks up; its
    standard output (for ``--dump-dom``), or "" if every try ran past the ceiling."""
    def matar(p: subprocess.Popen) -> None:
        with contextlib.suppress(ProcessLookupError, PermissionError, AttributeError):
            os.killpg(p.pid, signal.SIGKILL)
        subprocess.run(["pkill", "-9", "-f", f"user-data-dir={perfil}"], capture_output=True)
        p.communicate()

    for _ in range(tentativas):
        p = subprocess.Popen(_chrome(f"--user-data-dir={perfil}", *args), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             text=True, start_new_session=True)
        try:
            out, _ = p.communicate(timeout=tecto)
            return out or ""
        except subprocess.TimeoutExpired:
            print(f"  the browser ran past {tecto} s: killed, and tried again", flush=True)
            matar(p)
        except BaseException:          # Ctrl-C or any other way out: the browser does not stay behind
            matar(p)
            raise
    return ""


# --- the pages as images ------------------------------------------------------------------------------------------
# what the sheet of the 3D book leaves out of the page: everything but the sheet, and the review marks (the notice in
# place of what the model invented, the outline of a block to be checked), which a reader never sees
ESTILO_FOLHA = """<base href="{base}"><style>
header, nav, h2, .par > figure:first-child, figcaption, details, .notas, .flutua { display: none !important; }
html, body { margin: 0 !important; background: #f4ecd8 !important; overflow: hidden !important; }
section { max-width: none !important; padding: 0 !important; margin: 0 !important; border: 0 !important; }
.par { display: block !important; } .folha { box-shadow: none !important; }
mark.ancora { border: 0 !important; } mark.ancora::after { display: none !important; }
.b.duvida { display: none !important; } .b.rever { outline: 0 !important; }
</style>"""


def _base(fac: Path) -> str:
    """The facsimile folder as the work file's base: the images and the rest are read from there."""
    return "file://" + quote(str(fac.resolve())) + "/"


def folhas(fac: Path, saida: Path, a: int, b: int, largura: int = 1100) -> None:
    """Only the text sheet of each facsimile page, at the given width, photographed by headless Chrome, through the
    one work file and the one profile (see above)."""
    saida.mkdir(parents=True, exist_ok=True)
    f = trabalho() / "folha.html"
    for n in range(a, b + 1):
        src = fac / f"p{n:03d}.html"
        if not src.exists():
            continue
        h = src.read_text(encoding="utf-8")
        ratio = float(re.search(r"aspect-ratio:([\d.]+)", h)[1])
        png = saida / f"p{n:03d}.png"
        with vez_do_chrome() as perfil:
            f.write_text(h.replace("</head>", ESTILO_FOLHA.replace("{base}", _base(fac)) + "</head>", 1), encoding="utf-8")
            correr_chrome(["--hide-scrollbars", "--virtual-time-budget=8000", f"--window-size={largura},{round(largura / ratio)}",
                           f"--screenshot={png}", "file://" + quote(str(f))], perfil)
        print(f"  sheet {n} ({largura} px)", flush=True)


# --- re-imposing booklet pages ------------------------------------------------------------------------------------
def _mancha(im):
    g = np.asarray(im.convert("L"), dtype=np.float32)
    tinta = g < 140
    ys, xs = np.where(tinta)
    if len(xs) < 200:
        return None
    col = tinta.sum(axis=0) > g.shape[0] * 0.002
    lin = tinta.sum(axis=1) > g.shape[1] * 0.002
    cx = np.where(col)[0]
    ly = np.where(lin)[0]
    if not len(cx) or not len(ly):
        return None
    return cx.min(), ly.min(), cx.max() + 1, ly.max() + 1


def paginar(pasta: Path, a: int, b: int, papel: str | None = None, proporcao: float | None = None,
            margens: tuple[float, float, float] = (0.12, 0.085, 0.075), mancha_gravuras: bool = False) -> None:
    """Pages cut from double leaves have unequal margins. As in a printing house: the text block of each page is
    measured and set on a page of fixed size (1100 wide), with the same inner margin at the spine, the same outer
    margin and the same top; narrow blocks (titles, chapter ends) are centred; even pages are on the left. Each page
    of running text gets its own scale, so the text block has the same width on all. The «+» boxes and the note boxes
    follow. ``papel`` tints the page (each channel multiplied by the ratio of the new paper to the old).
    ``mancha_gravuras`` (``[livro3d] mancha_gravuras``): the text block grows to hold the box of every engraving
    (``ampliadas-orig.json``), for books whose photographs have a light sky with no ink, which fell outside the block
    and was cut from the composed page."""
    INTERIOR, EXTERIOR, TOPO = margens
    cor = (np.array([int(papel[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float32) / np.array(PAPEL, dtype=np.float32)) if papel else None
    tingir = (lambda im: im) if cor is None else (lambda im: Image.fromarray(np.clip(np.asarray(im, dtype=np.float32) * cor, 0, 255).astype(np.uint8)))
    for sub in ("paginas", "paginas-hd"):
        orig = pasta / f"{sub}-orig"
        if not orig.exists():
            shutil.copytree(pasta / sub, orig)
    amp = pasta / "ampliadas" / "ampliadas.json"
    if amp.exists() and not (pasta / "ampliadas" / "ampliadas-orig.json").exists():
        shutil.copy(amp, pasta / "ampliadas" / "ampliadas-orig.json")
    fontes = {n: Image.open(pasta / "paginas-orig" / f"p{n:03d}.png").convert("RGB") for n in range(a, b + 1)
              if (pasta / "paginas-orig" / f"p{n:03d}.png").exists()}
    if not fontes:
        return
    manchas = {n: _mancha(im) for n, im in fontes.items()}
    if mancha_gravuras:
        ao = pasta / "ampliadas" / "ampliadas-orig.json"
        gr = json.loads(ao.read_text()) if ao.exists() else {}
        for n, im in fontes.items():
            for g in gr.get(str(n), []):
                bx0, by0, bx1, by1 = g["bbox"]
                w_, h_ = im.size
                caixa = (max(0, round(bx0 * w_)), max(0, round(by0 * h_)), min(w_, round(bx1 * w_)), min(h_, round(by1 * h_)))
                m = manchas[n]
                manchas[n] = caixa if not m else (min(m[0], caixa[0]), min(m[1], caixa[1]), max(m[2], caixa[2]), max(m[3], caixa[3]))
    larguras = sorted(m[2] - m[0] for m in manchas.values() if m)
    if not larguras:
        return
    mediana = larguras[len(larguras) // 2]
    W = 1100
    alturas = sorted(im.height for im in fontes.values())
    H = alturas[len(alturas) // 2]
    if proporcao:
        H = round(W * proporcao)
    altas = sorted(m[3] - m[1] for m in manchas.values() if m and (m[2] - m[0]) >= mediana * 0.82)
    mediana_h = altas[min(len(altas) - 1, int(len(altas) * 0.75))]
    escala = min((W * (1 - INTERIOR - EXTERIOR)) / mediana, (H * (1 - TOPO - 0.085)) / mediana_h)
    transformacoes = {}
    for n, im in fontes.items():
        m = manchas[n]
        nova = Image.new("RGB", (W, H), PAPEL)
        esquerda = n % 2 == 0
        x_int = W - W * INTERIOR if esquerda else W * INTERIOR
        if m:
            x0, y0, x1, y1 = m
            estreita = (x1 - x0) < mediana * 0.82
            esc = escala if estreita else min((W * (1 - INTERIOR - EXTERIOR)) / (x1 - x0), (H * (1 - TOPO - 0.085)) / (y1 - y0))
            bloco = im.crop(m).resize((max(1, round((x1 - x0) * esc)), max(1, round((y1 - y0) * esc))), Image.LANCZOS)
            if estreita:
                cx = (W * INTERIOR + W - W * EXTERIOR) / 2 if not esquerda else (W * EXTERIOR + W - W * INTERIOR) / 2
                nx = round(cx - bloco.width / 2)
            else:
                nx = round(x_int - bloco.width) if esquerda else round(x_int)
            rel = y0 / im.height
            ny = round(H * TOPO) if rel < 0.16 else round(rel * H)
            ny = min(ny, H - bloco.height - 10)
            nova.paste(bloco, (nx, max(0, ny)))
            transformacoes[n] = (x0, y0, esc, nx, max(0, ny), im.width, im.height)
        tingir(nova).save(pasta / "paginas" / f"p{n:03d}.png")
        hd = Image.open(pasta / "paginas-hd-orig" / f"p{n:03d}.png").convert("RGB")
        k = hd.width / im.width
        nova_hd = Image.new("RGB", (W * 2, H * 2), PAPEL)
        if m:
            x0, y0, x1, y1 = m
            bl = hd.crop(tuple(round(v * k) for v in m)).resize((round((x1 - x0) * transformacoes[n][2] * 2), round((y1 - y0) * transformacoes[n][2] * 2)), Image.LANCZOS)
            nova_hd.paste(bl, (transformacoes[n][3] * 2, transformacoes[n][4] * 2))
        tingir(nova_hd).save(pasta / "paginas-hd" / f"p{n:03d}.png")

    def mover(ind: dict, so_novas: bool) -> dict:
        for pdf, lista in ind.items():
            t = transformacoes.get(int(pdf))
            if not t:
                continue
            x0, y0, s, nx, ny, w0, h0 = t
            for g in lista:
                if so_novas and "bbox_pagina" in g:
                    continue
                bx0, by0, bx1, by1 = g["bbox"]
                f = lambda x, y: (((x * w0 - x0) * s + nx) / W, ((y * h0 - y0) * s + ny) / H)  # noqa: E731
                (ax, ay), (cx, cy) = f(bx0, by0), f(bx1, by1)
                g["bbox_pagina"] = g["bbox"]
                g["bbox"] = [round(ax, 4), round(ay, 4), round(cx, 4), round(cy, 4)]
        return ind

    if (pasta / "ampliadas" / "ampliadas-orig.json").exists():
        ind = mover(json.loads((pasta / "ampliadas" / "ampliadas-orig.json").read_text()), False)
        with open(amp, "w") as fh:
            json.dump(ind, fh, indent=1)
    notas = pasta / "notas.json"
    if notas.exists():
        ind = mover(json.loads(notas.read_text(encoding="utf-8")), True)
        with open(notas, "w") as fh:
            json.dump(ind, fh, ensure_ascii=False, indent=1)


# --- the engravings of the «+» on the page's paper -----------------------------------------------------------------
def tratar_estampas(ent: Path, sai: Path, saltar: set[str]) -> None:
    """The yellowed paper becomes the tone of our pages as the viewer shows them, the ink our ink; the paper is
    measured in each crop (a wide, blurred maximum that never falls below the paper of the whole crop), the
    printing screen is softened a little, loose dust far from the engraving goes. Nothing is retouched by hand."""
    sai.mkdir(parents=True, exist_ok=True)
    for f in sorted(ent.glob("*.jpg")):
        if f.name in saltar:
            continue
        im = Image.open(f).convert("RGB")
        a = np.asarray(im, dtype=np.float32)
        global_ = np.percentile(a.reshape(-1, 3), 92, axis=0)
        peq = im.resize((max(1, im.width // 4), max(1, im.height // 4)))
        local = np.asarray(peq.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(10)).resize(im.size, Image.BILINEAR), dtype=np.float32)
        fundo = np.maximum(local, global_ * 0.97)
        lum = (a / np.maximum(fundo, 1)).mean(axis=2)
        lum = np.asarray(Image.fromarray(np.clip(lum * 200, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.1)), dtype=np.float32) / 200
        branco = min(np.percentile(lum, 60), 0.92)
        negro = np.percentile(lum, 0.5)
        l = np.clip((lum - negro) / max(branco - negro, 0.1), 0, 1)
        l = np.where(l > 0.93, 1, l)
        tinta = (l < 0.75).astype(np.uint8) * 255
        dens = np.asarray(Image.fromarray(tinta).filter(ImageFilter.BoxBlur(12)), dtype=np.float32) / 255
        l = np.where(dens < 0.06, np.maximum(l, 0.97), l)
        l = np.where(l > 0.93, 1, l)
        Image.fromarray(np.clip(TINTA + (PAPEL_ECRA - TINTA) * l[..., None], 0, 255).astype(np.uint8)).save(sai / f.name, quality=92)


def tratar_livro(livro: Path, fotografias: list[str], intactas: list[str] = ()) -> list[str]:
    """Keeps the original crops in ``ampliadas-originais/`` (the first time only), treats them into ``ampliadas/``,
    and leaves colour plates, halftone photographs and the ``intactas`` (the cover) as they were scanned."""
    amp, orig = livro / "ampliadas", livro / "ampliadas-originais"
    if not orig.exists():
        orig.mkdir()
        for f in amp.iterdir():
            if f.suffix in (".jpg", ".json"):
                shutil.copy2(f, orig / f.name)
    cores = [f.name for f in sorted(orig.glob("*.jpg")) if a_cores(f)]
    cores += [f"{x}.jpg" for x in fotografias if (orig / f"{x}.jpg").exists() and f"{x}.jpg" not in cores]
    for n in cores:
        shutil.copy2(orig / n, amp / n)
    tratar_estampas(orig, amp, set(cores))
    for n in intactas:
        if (orig / n).exists():
            shutil.copy2(orig / n, amp / n)
    v = int(time.time())
    for nome in ("ampliadas.json", "ampliadas-orig.json"):
        f = amp / nome
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        for lista in d.values():
            for g in lista:
                g["v"] = v
        with open(f, "w") as fh:
            json.dump(d, fh, indent=1)
    return cores


# --- columns, search, notes ---------------------------------------------------------------------------------------
def colunas(mj: dict, a0: int, b0: int) -> dict:
    """The columns of each page from the reader's text boxes: where the text starts (a), ends (b), and the division
    between the columns (div); a single-column page has div = b."""
    res = {}
    for p in mj["pages"]:
        n = p["page_idx"] + 1
        if not a0 <= n <= b0:
            continue
        tx = [b["bbox"] for b in p.get("blocks", []) if b["type"] in ("text", "title", "list", "index", "ref_text") and b.get("bbox")]
        if not tx:
            continue
        a, b = min(x[0] for x in tx), max(x[2] for x in tx)
        estreitas = [x for x in tx if x[2] - x[0] < 0.6 * (b - a)]
        esq = [x for x in estreitas if (x[0] + x[2]) / 2 < (a + b) / 2]
        dir_ = [x for x in estreitas if (x[0] + x[2]) / 2 >= (a + b) / 2]
        div = (max(x[2] for x in esq) + min(x[0] for x in dir_)) / 2 if esq and dir_ else b
        res[n] = [round(a, 4), round(div, 4), round(b, 4)]
    return res


def pesquisa(fac: Path, a: int, b: int) -> dict:
    """The text of each page's sheet (without notes, scan or captions under the page), for the book's search."""
    textos = {}
    for n in range(a, b + 1):
        f = fac / f"p{n:03d}.html"
        if not f.exists():
            continue
        h = f.read_text(encoding="utf-8")
        i = h.find('<div class="folha"')
        if i < 0:
            continue
        j = h.find("<figcaption", i)
        t = h[i:j if j > 0 else None]
        t = re.sub(r"<(style|script)[^>]*>.*?</\1>", " ", t, flags=re.S)
        t = re.sub(r"<aside.*?</aside>", " ", t, flags=re.S)
        t = re.sub(r'<div class="b duvida"[^>]*>.*?</div>', " ", t, flags=re.S)   # the review notice is not the book's text
        t = re.sub(r"</(div|p|span)>", " ", t)
        # the name and the number of a contents line, the cells of a table and the line breaks stay apart («kilog50»)
        t = re.sub(r"</(td|th|li|tr)>|<b></b>|<br\s*/?>", " ", t)
        t = html.unescape(re.sub(r"<[^>]+>", "", t))
        textos[n] = re.sub(r"\s+", " ", t).strip()
    return textos


MEDIR = """<script>
addEventListener("load", async () => {
  await document.fonts.ready;
  const folha = document.querySelector(".folha").getBoundingClientRect(), r = [];
  for (const m of document.querySelectorAll("mark.ancora")) {
    const b = m.getBoundingClientRect(), k = m.dataset.nota, c = document.getElementById("nota-" + k);
    r.push({ tipo: (m.className.split(" ")[1] || ""), bbox: [(b.left - folha.left) / folha.width, (b.top - folha.top) / folha.height,
             (b.right - folha.left) / folha.width, (b.bottom - folha.top) / folha.height].map(v => +v.toFixed(4)),
             html: c ? c.outerHTML : "" });
  }
  const s = document.createElement("pre"); s.id = "medidas"; s.textContent = JSON.stringify(r); document.body.appendChild(s);
});
</script>"""


def notas_livro(fac: Path) -> dict:
    """For each facsimile page with notes, where each anchor is on the sheet (0 to 1) and the note's card."""
    resultado = {}
    f = trabalho() / "notas.html"
    for src in sorted(fac.glob("p[0-9][0-9][0-9].html")):
        h = src.read_text(encoding="utf-8")
        if 'class="ancora' not in h:
            continue
        n = int(src.stem[1:])
        with vez_do_chrome() as perfil:
            f.write_text(h.replace("</head>", f'<base href="{_base(fac)}">' + MEDIR + "</head>", 1), encoding="utf-8")
            dom = correr_chrome(["--virtual-time-budget=8000", "--window-size=1400,2000", "--dump-dom", "file://" + quote(str(f))], perfil)
        m = re.search(r'<pre id="medidas">(.*?)</pre>', dom, re.S)
        if m:
            resultado[n] = json.loads(html.unescape(m[1]))
    return resultado


def sem_tinta(lv: Path, ctx: Contexto) -> list[str]:
    """An «engraving» with no ink (a blank page, or the other side showing through, taken for an image) leaves the
    «+»: it is moved to ``revisao/sem-tinta/`` and taken out of the index, and the review list says which."""
    fora = []
    for f in sorted((lv / "ampliadas").glob("p*.jpg")):
        x = Image.open(f).convert("L")
        h = x.histogram()
        if sum(h[:110]) / max(1, sum(h)) >= 0.01:
            continue
        for js in ("ampliadas.json", "ampliadas-orig.json"):
            fj = lv / "ampliadas" / js
            if not fj.exists():
                continue
            d = json.loads(fj.read_text())
            d = {k: [g for g in v if g["img"] != f.name] for k, v in d.items()}
            with open(fj, "w") as fh:
                json.dump({k: v for k, v in d.items() if v}, fh, indent=1)
        destino = ctx.saida / "revisao" / "sem-tinta"
        destino.mkdir(parents=True, exist_ok=True)
        shutil.move(str(f), str(destino / f.name))
        fora.append(f.name)
        ctx.revisao.append({"tipo": "gravura-sem-tinta", "gravura": f.name})
    return fora


# --- the whole book -----------------------------------------------------------------------------------------------
def _pagina_pdf(pdf, i: int, largura: int):
    pg = pdf[i]
    return pg.render(scale=largura / pg.get_width()).to_pil().convert("RGB")


def montar(ctx: Contexto, fac: Path, mj: dict, pdf_path: Path, total: int, pdf) -> Path:
    """Makes ``<saida>/livro/`` and ``<saida>/livro.json`` from the facsimile, as the collection binds it."""
    from .gravuras import recortar
    cfg = dict(ctx.cadeia.opcao("livro3d", {}))
    cfg.update(ctx.livro.secao("livro3d"))
    lv = ctx.saida / "livro"
    (lv / "ampliadas").mkdir(parents=True, exist_ok=True)
    a = int(cfg.get("primeira", 1))
    z = int(cfg.get("ultima", 0))
    z = z if z > 0 else total + z
    print(f"· the 3D book: pages {a}–{z}", flush=True)
    # everything here is made again from the facsimile, written over the files of an earlier generation
    folhas(fac, lv / "paginas", a, z)
    folhas(fac, lv / "paginas-hd", a, z, 2200)
    if cfg.get("paginar"):
        for sub in ("paginas", "paginas-hd"):    # the sheets as photographed are the originals of the re-imposition
            shutil.copytree(lv / sub, lv / f"{sub}-orig", dirs_exist_ok=True)
    ampl = lv / "ampliadas"
    recortar(pdf_path, mj, ampl, 1 if cfg.get("paginar") else a, total if cfg.get("paginar") else z, ctx.vision)
    if (lv / "ampliadas-originais").exists():
        # the new crops become the originals (otherwise the treatment would take the old ones)
        for f in ampl.iterdir():
            if f.suffix in (".jpg", ".json"):
                shutil.copy2(f, lv / "ampliadas-originais" / f.name)
    if cfg.get("paginar"):
        shutil.copy(ampl / "ampliadas.json", ampl / "ampliadas-orig.json")
    ficha: dict = {"titulo": ctx.opcao("titulo_estante", "") or ctx.livro.titulo}
    ficha["titulo_barra"] = ctx.opcao("titulo_barra", "") or ficha["titulo"]
    # the cover
    capa = cfg.get("capa", "pagina")
    if capa == "pagina":   # the first and last pages, whole, as scanned; the pages are made to their measure
        paginas = ctx.livro.paginas_dir
        capa_p = paginas / "p001.jpg" if (paginas / "p001.jpg").exists() else None
        contra_p = paginas / f"p{total:03d}.jpg" if (paginas / f"p{total:03d}.jpg").exists() else None
        im_capa = Image.open(capa_p).convert("RGB") if capa_p else _pagina_pdf(pdf, 0, 1600)
        im_contra = Image.open(contra_p).convert("RGB") if contra_p else _pagina_pdf(pdf, total - 1, 1600)
        prop = round(im_capa.height / im_capa.width, 4)
        for im, dst in ((im_capa, "capa.jpg"), (im_contra, "contracapa.jpg")):
            im.resize((1600, round(1600 * prop)), Image.LANCZOS).save(lv / dst, quality=90)
        Image.new("RGB", (1100, round(1100 * prop)), PAPEL).save(lv / "verso.jpg", quality=90)
        ficha.update({"capa": "capa.jpg", "verso": "verso.jpg", "contracapa": "contracapa.jpg", "proporcao": prop, "proporcao_capa": prop})
    else:                  # «pdf:N»: the binding photographed in the PDF, the same front and back
        i = int(str(capa).split(":")[1])
        _pagina_pdf(pdf, i, 1100).save(lv / "capa.jpg", quality=90)
        ficha.update({"capa": "capa.jpg", "contracapa": "capa.jpg", "verso": "capa.jpg", "proporcao": float(cfg.get("proporcao", 1.45))})
        if cfg.get("guarda"):
            _pagina_pdf(pdf, int(str(cfg["guarda"]).split(":")[1]), 1100).save(lv / "guarda.jpg", quality=90)
            ficha.update({"guarda": "guarda.jpg", "verso": "guarda.jpg"})
    ficha.update({"primeira": a, "ultima": z, "texto": "../fac-simile/p{n}.html", "versao": int(time.time())})
    mancha = bool(ctx.opcao("livro3d.mancha_gravuras", False))
    if cfg.get("paginar"):
        paginar(lv, a, z, ctx.opcao("livro3d.papel", None), ficha.get("proporcao_capa"), mancha_gravuras=mancha)
    with open(lv / "pesquisa.json", "w") as fh:
        json.dump(pesquisa(fac, a, z), fh, ensure_ascii=False)
    if cfg.get("colunas", False):
        with open(lv / "colunas.json", "w") as fh:
            json.dump(colunas(mj, a, z), fh)
    fotos = sorted(ctx.fotos)
    intactas = ["p001-1.jpg"] if cfg.get("capa_a_cores") else []
    if cfg.get("tratar_gravuras", True):
        tratar_livro(lv, fotos, intactas)
    sem_tinta(lv, ctx)
    if ctx.notas:
        with open(lv / "notas.json", "w") as fh:
            json.dump(notas_livro(fac), fh, ensure_ascii=False, indent=1)
        if cfg.get("paginar"):
            paginar(lv, a, z, ctx.opcao("livro3d.papel", None), ficha.get("proporcao_capa"), mancha_gravuras=mancha)
    for k in ("indice", "papel", "proveniencia"):
        if ctx.opcao(f"livro3d.{k}", None) is not None:
            ficha[k] = ctx.opcao(f"livro3d.{k}")
    referencia = ctx.cadeia.chamar("ficha_bibliografica", ctx)
    if referencia:
        ficha["referencia"] = referencia
    ficha["lingua"] = ctx.opcao("lingua.codigo", "en")      # the viewer speaks the book's language plugin
    ficha["interface"] = ctx.opcao("visor", {})
    ficha["notas"] = (lv / "notas.json").exists()            # the viewer asks only for what there is
    ficha["colunas"] = (lv / "colunas.json").exists()
    with open(ctx.saida / "livro.json", "w") as fh:
        json.dump(ficha, fh, ensure_ascii=False, indent=2)
    return lv
