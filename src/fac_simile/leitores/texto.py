"""The given text as a reading, for a book read without any reader (no MinerU, no Apple Vision): a folder with the
text of each page, ``p001.txt``, ``p002.txt`` … (any name whose digits are the page number), one paragraph per line.

Where each paragraph goes on the page is measured on the scan: the lines of ink are found (in two columns when the
page has a gutter), and the paragraphs are laid on them in reading order, each taking as many lines as its share of
the letters. It is an approximation, good for running text; a page with engravings or tables wants a real reader, or
emendas. The result is a MinerU-like ``middle_json.json`` (``leituras/texto/``), the base reading of the book."""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

from .apple_vision import por_colunas


def textos(pasta: Path) -> dict[int, list[str]]:
    """The paragraphs of each page, by page number."""
    fora: dict[int, list[str]] = {}
    for f in sorted(pasta.glob("*.txt")):
        m = re.search(r"(\d+)", f.stem)
        if m:
            fora[int(m.group(1))] = [l.strip() for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
    return fora


def _bandas(perfil: np.ndarray, minimo: int) -> list[tuple[int, int]]:
    """The runs of a row profile of ink that hold a line of text (the white between lines is rarely white: the
    descenders and ascenders cross it, so a row counts when it has a fifth of the ink of a typical row)."""
    p = np.convolve(perfil, np.ones(3) / 3, "same")
    cheias = p[p > 0.05 * p.max()] if p.max() > 0 else p
    if not len(cheias):
        return []
    em = p > 0.2 * np.median(cheias)
    fora, y = [], 0
    while y < len(em):
        if not em[y]:
            y += 1
            continue
        y0 = y
        while y < len(em) and em[y]:
            y += 1
        if y - y0 >= minimo:
            fora.append((y0, y))
    if fora:      # slivers of ascenders or descenders cut from their line are not lines
        alturas = sorted(b - a for a, b in fora)
        fora = [(a, b) for a, b in fora if b - a >= 0.45 * alturas[len(alturas) // 2]]
    return fora


def linhas_de_tinta(im) -> list[dict]:
    """The lines of ink of a page image, as boxes in fractions of the page (``{"t": "", "bbox": …}``). A page in two
    columns is found by its gutter (near the middle, white from top to bottom but for a thin printed rule): the lines
    of each column are found apart, and a line with ink across the gutter (a title) spans the page."""
    g = np.asarray(im.convert("L"), dtype=np.float32)
    H, W = g.shape
    tinta = g < np.percentile(g, 90) * 0.62
    tinta[:, : int(W * 0.015)] = tinta[:, int(W * 0.985):] = False       # the dark edges of a scan
    tinta[: int(H * 0.008)] = tinta[int(H * 0.992):] = False
    minimo = max(3, int(H * 0.004))
    por_coluna = tinta.mean(axis=0)
    filete = por_coluna > 0.3                                            # a printed rule: ink most of the way down
    filete = filete | np.roll(filete, 1) | np.roll(filete, -1)
    sem_filete = np.where(filete, 0, por_coluna)
    janela = max(3, int(W * 0.005))
    liso = np.convolve(sem_filete, np.ones(janela) / janela, "same")
    a, b = int(W * 0.35), int(W * 0.65)
    gx = a + int(np.argmin(liso[a:b]))
    texto_medio = np.median(liso[int(W * 0.1):int(W * 0.9)])
    duas = texto_medio > 0 and liso[gx] < 0.15 * texto_medio
    if not duas:
        regioes = [(0, W)]
        largas = np.zeros(H, dtype=bool)
    else:
        branco = sem_filete < 0.15 * texto_medio                         # the gutter: its white columns, rule aside
        ga, gb = gx, gx
        while ga > 0 and (branco[ga - 1] or filete[ga - 1]):
            ga -= 1
        while gb < W - 1 and (branco[gb + 1] or filete[gb + 1]):
            gb += 1
        regua = [x for x in range(ga, gb + 1) if por_coluna[x] > 0.3]
        if regua:
            # a printed rule between the columns: the columns are where it runs; above and below it, lines go across
            # (its longest stretch: a title above may also have ink in that column)
            x = max(regua, key=lambda x: por_coluna[x])
            ys = np.where(tinta[:, max(0, x - 1):x + 2].any(axis=1))[0]
            folga = int(H * 0.02)
            cortes = np.where(np.diff(ys) > folga)[0]
            trecho = max(np.split(ys, cortes + 1), key=lambda t: t[-1] - t[0])
            largas = np.ones(H, dtype=bool)
            largas[max(0, trecho[0] - folga):trecho[-1] + folga] = False
        else:
            # no rule: a line across the gutter (a title) has ink in its three cleanest columns, and the whole of
            # that line goes across, up and down to the white between lines
            livres = [x for x in range(ga, gb + 1) if not filete[x]]
            limpas = sorted(livres, key=lambda x: por_coluna[x])[:3] or [gx]
            largas = tinta[:, limpas].all(axis=1)
            for y0, y1 in _bandas(tinta.sum(axis=1), minimo):
                if largas[y0:y1].any() and y1 - y0 < H * 0.1:
                    largas[y0:y1] = True
        regioes = [(0, gx), (gx, W)]
    fora = []

    def caixa(y0, y1, x0, x1):
        cols = np.where(tinta[y0:y1, x0:x1].any(axis=0) & ~filete[x0:x1])[0]
        if len(cols) and cols[-1] - cols[0] > W * 0.01:
            fora.append({"t": "", "bbox": [float(x0 + cols[0]) / W, y0 / H, float(x0 + cols[-1] + 1) / W, y1 / H]})

    if duas:
        for y0, y1 in _bandas(np.where(largas, tinta.sum(axis=1), 0), minimo):
            caixa(y0, y1, 0, W)
    for x0, x1 in regioes:
        for y0, y1 in _bandas(np.where(largas, 0, tinta[:, x0:x1].sum(axis=1)), minimo):
            caixa(y0, y1, x0, x1)
    return fora


def _partir(t: str, quotas: list[float]) -> list[str]:
    """``t`` cut at word boundaries into pieces of about the given shares."""
    palavras = t.split()
    fora, k = [], 0
    total = sum(quotas) or 1
    acumulado = 0.0
    for q in quotas[:-1]:
        acumulado += q / total
        fim = max(k, round(acumulado * len(palavras)))
        fora.append(" ".join(palavras[k:fim]))
        k = fim
    fora.append(" ".join(palavras[k:]))
    return fora


def blocos_da_pagina(paragrafos: list[str], linhas: list[dict]) -> list[dict]:
    """The paragraphs laid on the lines of ink, in reading order, by their share of the letters; a paragraph that
    runs on into the next column becomes one block in each."""
    ordem = por_colunas(linhas)
    if not paragrafos:
        return []
    if not ordem:
        ordem = [{"t": "", "bbox": [0.08, 0.08 + 0.84 * k / len(paragrafos), 0.92, 0.08 + 0.84 * (k + 1) / len(paragrafos)]}
                 for k in range(len(paragrafos))]
    largura = [l["bbox"][2] - l["bbox"][0] for l in ordem]
    total_l, total_c = sum(largura), sum(len(p) for p in paragrafos) or 1
    fronteiras, acc = [], 0.0
    for p in paragrafos:
        acc += len(p) / total_c
        fronteiras.append(acc)
    grupos: list[list[dict]] = [[] for _ in paragrafos]
    soma = 0.0
    for l, w in zip(ordem, largura):
        meio = (soma + w / 2) / total_l       # where the middle of this line falls in the page's letters
        soma += w
        grupos[next((j for j, f in enumerate(fronteiras) if meio < f), len(paragrafos) - 1)].append(l)
    for j, g in enumerate(grupos):            # a paragraph too short for a line of its own shares the nearest one
        if not g:
            alvo = (fronteiras[j] + (fronteiras[j - 1] if j else 0)) / 2 * total_l
            cum = np.cumsum(largura) - np.array(largura) / 2
            g.append(ordem[int(np.argmin(np.abs(cum - alvo)))])
    blocos = []
    for p, grupo in zip(paragrafos, grupos):
        # the lines in one column, one after the other
        partes, atual = [], [grupo[0]]
        for l in grupo[1:]:
            if l["bbox"][1] < atual[-1]["bbox"][1] or l["bbox"][0] > atual[-1]["bbox"][2]:
                partes.append(atual)
                atual = []
            atual.append(l)
        partes.append(atual)
        pedacos = _partir(p, [sum(q["bbox"][2] - q["bbox"][0] for q in parte) for parte in partes])
        for parte, t in zip(partes, pedacos):
            bb = [min(q["bbox"][0] for q in parte), min(q["bbox"][1] for q in parte),
                  max(q["bbox"][2] for q in parte), max(q["bbox"][3] for q in parte)]
            tipo = "paragraph_title" if t.isupper() and len(t) < 60 else "text"
            blocos.append({"type": tipo, "bbox": [round(v, 4) for v in bb], "content": [{"type": "text", "content": t}]})
    return blocos


def ler(pdf_path: Path, pasta_texto: Path, destino: Path) -> Path:
    """Writes the MinerU-like reading of the book from the given text, laid on each page of the PDF."""
    import pypdfium2 as pdfium
    if not pasta_texto.is_dir():
        from .. import Erro
        raise Erro(f"no folder of page texts at {pasta_texto} (p001.txt, p002.txt …, one paragraph per line)")
    t = textos(pasta_texto)
    pdf = pdfium.PdfDocument(str(pdf_path))
    paginas = []
    for i in range(len(pdf)):
        pg = pdf[i]
        im = pg.render(scale=1600 / pg.get_height()).to_pil()
        paginas.append({"page_idx": i, "blocks": blocos_da_pagina(t.get(i + 1, []), linhas_de_tinta(im) if t.get(i + 1) else [])})
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps({"pages": paginas, "leitor": "texto"}, ensure_ascii=False, indent=1), encoding="utf-8")
    return destino
