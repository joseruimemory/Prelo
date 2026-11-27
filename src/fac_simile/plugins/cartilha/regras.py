"""The Cartilhas do Lavrador. The hooks it changes: the bibliographic record of a numbered booklet in the collection,
the shelf entry (an archive box labelled with the number and the theme), and the collection itself, with the list
of the numbers published («Volumes publicados»), marking the ones on the shelf."""
from __future__ import annotations

import json
from pathlib import Path

LISTA = Path(__file__).with_name("colecao.json")


def numero(ctx) -> str:
    return str(ctx.livro.dados.get("colecao", {}).get("numero") or ctx.livro.secao("referencia").get("numero", ""))


def ficha_bibliografica(ctx, seguinte) -> dict | None:
    r = dict(ctx.cadeia.opcao("referencia", {}))
    r.update(seguinte(ctx) or {})
    if numero(ctx):
        r.setdefault("numero", numero(ctx))
    return r


def estante(ctx, seguinte) -> dict:
    e = seguinte(ctx)
    e.setdefault("volume", numero(ctx))
    e.setdefault("titulo", "Cartilhas do Lavrador")
    tema = ctx.livro.secao("referencia").get("titulo")
    if tema:
        e.setdefault("tema", tema)
    if e.get("cota") == "CAR" and numero(ctx):
        e["cota"] = f"CAR {numero(ctx)}"
    return e


def colecao(ctx) -> dict | None:
    d = json.loads(LISTA.read_text(encoding="utf-8"))
    d["este"] = numero(ctx)
    return d
