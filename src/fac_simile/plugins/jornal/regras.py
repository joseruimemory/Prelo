"""A periodical in volumes. The hooks it changes: the volume of each page (a PDF may bind two volumes) and the
bibliographic record of a periodical (title, place, publisher, year, volume and the people who ran it)."""
from __future__ import annotations

import re

from fac_simile.texto import texto

VOLUME = re.compile(r"VOLUME\s+([IVXL]+)\s*[—–-]\s*(1[89]\d\d)")


def volumes(paginas: list[dict], ctx) -> dict:
    """The title page of each volume says «VOLUME IV—1873», and from there on the pages are that volume's; the
    pages before the first title page belong to the first volume."""
    vols: dict = {}
    atual = None
    for p in sorted(paginas, key=lambda q: q["page_idx"]):
        t = " ".join(texto(b.get("content", "")) for b in p.get("blocks", []))
        m = VOLUME.search(t)
        if m:
            atual = (m.group(1), m.group(2))
        vols[p["page_idx"] + 1] = atual
    primeiro = next((v for v in vols.values() if v), None)
    for k in vols:
        if vols[k] is None:
            vols[k] = primeiro
        else:
            break
    return vols


def ficha_bibliografica(ctx, seguinte) -> dict | None:
    r = dict(ctx.cadeia.opcao("referencia", {}))
    r.update(seguinte(ctx) or {})
    return r if len(r) > 1 else None
