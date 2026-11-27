"""Apple Vision as a reader, through a small Swift helper (``ler_vision.swift``) compiled on first use.

The helper prints one JSON line per image: ``{"img": …, "linhas": [{"t": text, "c": confidence, "bbox": [x0, y0,
x1, y1]}]}``, with the box in fractions of the image, origin at the top left. It is used for the small captions the
main reader missed, as a third opinion on accents (period plugins), and by the test bench."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

FONTE = Path(__file__).resolve().parent / "swift" / "ler_vision.swift"


def _cache() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or (Path.home() / "Library" / "Caches" if platform.system() == "Darwin"
                                                else Path.home() / ".cache")
    return Path(base) / "fac-simile"


def binario() -> Path | None:
    """The compiled helper, built with ``swiftc`` when missing or older than its source; None off macOS or
    without the Swift toolchain. ``FACSIMILE_VISION`` points to a prebuilt one."""
    if os.environ.get("FACSIMILE_VISION"):
        p = Path(os.environ["FACSIMILE_VISION"])
        return p if p.exists() else None
    if platform.system() != "Darwin":
        return None
    destino = _cache() / "ler_vision"
    if destino.exists() and destino.stat().st_mtime >= FONTE.stat().st_mtime:
        return destino
    swiftc = shutil.which("swiftc")
    if not swiftc:
        return None
    destino.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([swiftc, "-O", str(FONTE), "-o", str(destino)], capture_output=True, text=True)
    return destino if r.returncode == 0 and destino.exists() else None


def disponivel() -> bool:
    return binario() is not None


def ler_imagem(caminho: Path | str, timeout: int = 180) -> list[dict]:
    """The lines Apple Vision reads in one image ([] when it cannot)."""
    b = binario()
    if not b:
        return []
    try:
        out = subprocess.run([str(b), str(caminho)], capture_output=True, text=True, timeout=timeout).stdout
        return json.loads(out.strip().splitlines()[-1])["linhas"]
    except Exception:
        return []


def ler_pil(im, timeout: int = 180) -> list[dict]:
    """The same for a PIL image (saved to a temporary PNG)."""
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        im.save(f.name)
        return ler_imagem(f.name, timeout)


def ler_pagina_pdf(pg, altura: int = 3000) -> list[dict]:
    """A PDF page (pypdfium2) rendered at ``altura`` pixels high and read."""
    w, h = pg.get_size()
    im = pg.render(scale=altura / h).to_pil().convert("RGB")
    return ler_pil(im)


# --- reading order and blocks ---------------------------------------------------------------------------------------
def por_colunas(linhas: list[dict]) -> list[dict]:
    """Lines (``{"t", "bbox"}``, fractions of the page) in reading order. Apple Vision gives them by height, and on a
    page in two columns it mixes the columns line by line, and may join a line of each across a printed rule
    («…as Batatas, | de exportação…»). The gutter is the place nearest the middle that the fewest lines cross;
    a line across it that holds a «|» is cut there. Lines across the gutter (a title, a footnote) cut the page into
    bands, read top to bottom; in each band, the left column, then the right one."""
    if not linhas:
        return []
    melhor, gx = None, None
    for k in range(60, 141):
        x = k / 200
        esq = sum(1 for l in linhas if l["bbox"][2] <= x)
        dir_ = sum(1 for l in linhas if l["bbox"][0] >= x)
        cruza = len(linhas) - esq - dir_
        nota = min(esq, dir_) - 2 * cruza
        if esq >= 3 and dir_ >= 3 and cruza <= max(2, 0.25 * (esq + dir_)) and (melhor is None or nota > melhor):
            melhor, gx = nota, x
    if gx is None:
        return sorted(linhas, key=lambda l: (l["bbox"][1], l["bbox"][0]))
    partidas = []
    for l in linhas:
        x0, y0, x1, y1 = l["bbox"]
        if x0 < gx < x1 and "|" in l.get("t", ""):
            a, b = l["t"].split("|", 1)
            partidas += [dict(l, t=t.strip(), bbox=bb) for t, bb in ((a, [x0, y0, gx, y1]), (b, [gx, y0, x1, y1])) if t.strip()]
        else:
            partidas.append(l)
    largas = sorted((l for l in partidas if l["bbox"][0] < gx < l["bbox"][2]), key=lambda l: l["bbox"][1])
    estreitas = [l for l in partidas if not l["bbox"][0] < gx < l["bbox"][2]]
    fora, cima = [], -1.0
    for corte in largas + [None]:
        baixo = corte["bbox"][1] if corte else 2.0
        meio = lambda l: (l["bbox"][1] + l["bbox"][3]) / 2  # noqa: E731
        banda = [l for l in estreitas if cima <= meio(l) < baixo]
        fora += sorted((l for l in banda if l["bbox"][2] <= gx), key=meio) + sorted((l for l in banda if l["bbox"][2] > gx), key=meio)
        if corte:
            fora.append(corte)
            cima = meio(corte)
    return fora


def como_blocos(linhas: list[dict]) -> list[dict]:
    """The lines of a page as MinerU-like text blocks: a new block where the space between lines opens, where a line
    starts further in (an indented paragraph), after a line that stops short, or in another column."""
    blocos: list[dict] = []
    ordem = [l for l in por_colunas([l for l in linhas if l.get("t", "").strip()])]
    if not ordem:
        return []
    alturas = sorted(l["bbox"][3] - l["bbox"][1] for l in ordem)
    h = alturas[len(alturas) // 2]
    letras = sorted((l["bbox"][2] - l["bbox"][0]) / max(1, len(l["t"])) for l in ordem if len(l["t"]) >= 10)
    em = letras[len(letras) // 2] if letras else 0.01     # the width of a letter, across the page
    atual: list[dict] = []

    def fechar():
        if atual:
            x0, y0 = min(l["bbox"][0] for l in atual), min(l["bbox"][1] for l in atual)
            x1, y1 = max(l["bbox"][2] for l in atual), max(l["bbox"][3] for l in atual)
            t = "\n".join(l["t"] for l in atual)
            tipo = "paragraph_title" if len(atual) == 1 and t.isupper() and len(t) < 60 else "text"
            blocos.append({"type": tipo, "bbox": [round(v, 4) for v in (x0, y0, x1, y1)],
                           "content": [{"type": "text", "content": t}]})

    for l in ordem:
        if atual:
            a = atual[-1]
            esq = min(q["bbox"][0] for q in atual)
            dir_ = max(q["bbox"][2] for q in atual)
            outra_coluna = l["bbox"][0] > a["bbox"][2] or l["bbox"][2] < a["bbox"][0] or l["bbox"][1] < a["bbox"][1]
            if (outra_coluna or l["bbox"][1] - a["bbox"][3] > 0.8 * h or l["bbox"][0] - esq > 1.5 * em
                    or a["bbox"][2] < dir_ - 4 * em or a["t"].isupper() != l["t"].isupper()):
                fechar()
                atual = []
        atual.append(l)
    fechar()
    return blocos


def ler_livro(pdf_path: Path, cache: Path, destino: Path, mostrar=print) -> Path:
    """Reads every page of the book's PDF with Apple Vision (into the cache ``vision.json``, page by page, kept
    between runs) and writes a MinerU-like ``middle_json.json`` from its lines, for a book without MinerU."""
    import pypdfium2 as pdfium
    dados = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    pdf = pdfium.PdfDocument(str(pdf_path))
    for i in range(len(pdf)):
        if str(i + 1) not in dados:
            dados[str(i + 1)] = ler_pagina_pdf(pdf[i])
            mostrar(f"  Apple Vision p. {i + 1}: {len(dados[str(i + 1)])} lines")
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    mj = {"pages": [{"page_idx": i, "blocks": como_blocos(dados.get(str(i + 1), []))} for i in range(len(pdf))],
          "leitor": "apple-vision"}
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(mj, ensure_ascii=False, indent=1), encoding="utf-8")
    return destino
