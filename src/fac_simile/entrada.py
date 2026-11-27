"""Stage 1: a book folder from the scans. Three kinds of input are first-class:

* a folder of page images, in name order (``p001.jpg``, ``0001.tif``, …);
* a Copista book folder (``book.json``): the pages of every capture in reading order, the front cover first and the
  back cover last, exactly as Copista orders them for its own export;
* a Copista folder export (``<name>-cover.jpg``, ``<name>-0001.jpg`` …, ``<name>-back-cover.jpg``);
* or a PDF already made.

The pages are copied (never moved) to ``<book>/paginas/pNNN.<ext>``, checked byte by byte, and bound into
``<book>/<id>.pdf`` with each JPEG embedded as it is (no recompression). A double leaf scanned lying down (a booklet
opened flat) can be cut in two at the fold with ``--folhas-duplas``."""
from __future__ import annotations

import filecmp
import json
import re
import shutil
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from PIL import Image

from . import Erro
from . import livro as _livro

IMAGENS = (".jpg", ".jpeg", ".png", ".tif", ".tiff")


def paginas_do_copista(pasta: Path) -> tuple[list[Path], str]:
    """The pages of a Copista book, in its reading order (covers first and last), and its title."""
    m = json.loads((pasta / "book.json").read_text(encoding="utf-8"))
    capturas = m.get("captures", [])
    frente = [c for c in capturas if c.get("role") == "frontCover"]
    tras = [c for c in capturas if c.get("role") == "backCover"]
    meio = [c for c in capturas if c.get("role", "page") == "page"]
    fora = [pasta / p["file"] for c in frente + meio + tras for p in c.get("pages", [])]
    return fora, m.get("title", pasta.name)


def paginas_de_exportacao(pasta: Path) -> list[Path]:
    """A Copista folder export: the cover, the numbered pages, the named ones in place, the back cover."""
    fs = sorted(p for p in pasta.iterdir() if p.suffix.lower() in IMAGENS and not p.name.startswith("."))
    capa = [p for p in fs if re.search(r"-cover(-\d+)?$", p.stem) and "back-cover" not in p.stem]
    contra = [p for p in fs if re.search(r"-back-cover(-\d+)?$", p.stem)]
    resto = [p for p in fs if p not in capa and p not in contra]
    return capa + resto + contra


def paginas_de_pasta(pasta: Path) -> list[Path]:
    if (pasta / "book.json").exists():
        return paginas_do_copista(pasta)[0]
    fs = [p for p in pasta.iterdir() if p.suffix.lower() in IMAGENS and not p.name.startswith(".")]
    if any(re.search(r"-cover$", p.stem) for p in fs):
        return paginas_de_exportacao(pasta)
    return sorted(fs, key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p.name)])


def cortar_na_dobra(im: Image.Image) -> list[Image.Image]:
    """A double leaf, turned upright, cut at the fold: the column with least ink between 47 and 53 % of the width
    (scans cut close to the paper have the fold in the middle; wider searches fell on a white of the text)."""
    if im.height > im.width:
        im = im.rotate(90, expand=True)
    g = np.asarray(im.convert("L"), dtype=np.float32)
    h, w = g.shape
    tinta = np.convolve((g[int(h * .08):int(h * .92)] < 110).sum(axis=0).astype(np.float32), np.ones(9) / 9, "same")
    lo, hi = int(w * .47), int(w * .53)
    meio = lo + int(np.argmin(tinta[lo:hi] + np.abs(np.arange(lo, hi) - w / 2) * 1e-3))
    return [im.crop((0, 0, meio, h)), im.crop((meio, 0, w, h))]


def encadernar(paginas: list[Path], pdf: Path, dpi: int = 300) -> Path:
    """A PDF of the page images, each JPEG embedded as it is; other formats are converted to JPEG at quality 92."""
    doc = pdfium.PdfDocument.new()
    for f in paginas:
        with Image.open(f) as im:
            w, h = im.size
            dpi_im = im.info.get("dpi", (dpi, dpi))[0] or dpi
            modo = im.mode
            bitmap = None if f.suffix.lower() in (".jpg", ".jpeg") and modo in ("RGB", "L", "CMYK") else im.convert("RGB")
        largura, altura = w * 72 / dpi_im, h * 72 / dpi_im
        pg = doc.new_page(largura, altura)
        obj = pdfium.PdfImage.new(doc)
        if bitmap is None:
            obj.load_jpeg(str(f), inline=False)
        else:
            obj.set_bitmap(pdfium.PdfBitmap.from_pil(bitmap))
        obj.set_matrix(pdfium.PdfMatrix().scale(largura, altura))
        pg.insert_obj(obj)
        pg.gen_content()
    doc.save(str(pdf))
    return pdf


def novo(destino: Path, origem: Path | None, titulo: str | None, plugin: str, duplas: bool = False,
         fonte: str = "") -> Path:
    """Makes a book folder at ``destino`` with its manifest, its pages and its PDF."""
    destino.mkdir(parents=True, exist_ok=True)
    dados: dict = {}
    paginas: list[Path] = []
    if origem is not None:
        origem = origem.expanduser().resolve()
        if not origem.exists():
            raise Erro(f"{origem} does not exist")
        if origem.suffix.lower() == ".pdf":
            alvo = destino / f"{_livro.slug(titulo or origem.stem)}.pdf"
            if not alvo.exists():
                shutil.copy2(origem, alvo)
            dados["pdf"] = alvo.name
        else:
            fontes = paginas_de_pasta(origem)
            if not titulo and (origem / "book.json").exists():
                titulo = paginas_do_copista(origem)[1]
            if not fontes:
                raise Erro(f"no page images in {origem}")
            pd = destino / "paginas"
            pd.mkdir(exist_ok=True)
            n = 0
            for f in fontes:
                with Image.open(f) as im:
                    deitada = im.height > im.width
                if duplas and deitada and f is not fontes[0] and f is not fontes[-1]:
                    with Image.open(f) as im:
                        metades = cortar_na_dobra(im.convert("RGB"))
                    for metade in metades:
                        n += 1
                        metade.save(pd / f"p{n:03d}.jpg", quality=92)
                    continue
                n += 1
                alvo = pd / f"p{n:03d}{f.suffix.lower()}"
                shutil.copy2(f, alvo)
                if not filecmp.cmp(f, alvo, shallow=False):
                    raise Erro(f"the copy of {f} does not match the original")
            paginas = sorted(pd.iterdir())
            print(f"· {n} pages copied to {pd}", flush=True)
    titulo = titulo or destino.name
    ident = _livro.slug(titulo)
    dados = {"id": ident, "titulo": titulo, "plugin": plugin, **({"fonte": fonte} if fonte else {}), **dados}
    if paginas:
        pdf = destino / f"{ident}.pdf"
        encadernar(paginas, pdf)
        dados["pdf"] = pdf.name
        print(f"· PDF: {pdf}", flush=True)
    if not (destino / _livro.NOME).exists():
        _livro.escrever(destino, dados)
    return destino / _livro.NOME
