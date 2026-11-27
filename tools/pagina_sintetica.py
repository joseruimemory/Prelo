"""Makes a synthetic reference page for the test bench: the text of a ``texto.txt`` set in a serif type on
yellowed paper, slightly blurred and noisy, as a scan of an old print would be. The text is the reference itself, and
the image is made here, not scanned: a synthetic case (say so in its caso.toml, ``sintetico = true``).

Usage: python tools/pagina_sintetica.py <texto.txt> <saída.jpg> --fonte <a .ttf/.ttc serif font> [--tamanho 34]
The first lines in capitals are set larger and centred, as titles."""
from __future__ import annotations

import argparse
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def partir(texto: str, fonte, largura: int, d: ImageDraw.ImageDraw) -> list[str]:
    linhas, atual = [], ""
    for w in texto.split():
        t = f"{atual} {w}" if atual else w
        if atual and d.textlength(t, font=fonte) > largura:
            linhas.append(atual)
            atual = w
        else:
            atual = t
    return linhas + ([atual] if atual else [])


def compor(paragrafos: list[str], caminho_fonte: str, tamanho: int, largura: int = 1400, semente: int = 7) -> Image.Image:
    random.seed(semente)
    fonte = ImageFont.truetype(caminho_fonte, tamanho)
    grande = ImageFont.truetype(caminho_fonte, int(tamanho * 1.35))
    margem, entre = 110, int(tamanho * 1.32)
    tmp = ImageDraw.Draw(Image.new("L", (10, 10)))
    blocos = []
    for p in paragrafos:
        titulo = p.isupper() and len(p) < 60
        f = grande if titulo else fonte
        blocos.append((titulo, f, [p] if titulo else partir(p, fonte, largura - 2 * margem - tamanho, tmp)))
    altura = margem * 2 + sum(len(l) * entre + entre // 2 for _, _, l in blocos)
    im = Image.new("L", (largura, altura), 236)
    d = ImageDraw.Draw(im)
    y = margem
    for titulo, f, linhas in blocos:
        for k, l in enumerate(linhas):
            if titulo:
                x = (largura - d.textlength(l, font=f)) / 2
            else:
                x = margem + (tamanho * 1.3 if k == 0 else 0)
            d.text((x, y), l, font=f, fill=random.randint(30, 50))
            y += entre
        y += entre // 2
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(0.9)), dtype=np.float32)
    a += np.random.default_rng(semente).normal(0, 6, a.shape)
    rgb = np.stack([a * 1.0, a * 0.97, a * 0.86], axis=2)
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("texto"); ap.add_argument("saida"); ap.add_argument("--fonte", required=True)
    ap.add_argument("--tamanho", type=int, default=34)
    a = ap.parse_args()
    ps = [l.strip() for l in open(a.texto, encoding="utf-8") if l.strip()]
    compor(ps, a.fonte, a.tamanho).save(a.saida, quality=90)
