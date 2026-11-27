"""The hooks of the neutral default. Every hook the core calls is answered here, so a plugin only defines the ones
it changes (see docs/hooks.md for the list and their arguments)."""
from __future__ import annotations

import re
import unicodedata

OUTRO_ALFABETO = re.compile(r"[⺀-鿿가-힯぀-ヿ]")


def chave_palavra(w: str) -> str:
    """The word without its spelling, to align two readings: lower case, no accents."""
    w = unicodedata.normalize("NFD", w.lower())
    return "".join(c for c in w if unicodedata.category(c) != "Mn").replace("’", "'")


def juntar_leituras(basico: str, visao: str, ctx) -> str:
    """Choose between the letter-by-letter reading (basico) and the vision reading (visao) of one block. The
    default keeps the vision reading, unless it invented another alphabet (a model's slip into CJK)."""
    return basico if OUTRO_ALFABETO.search(visao) and not OUTRO_ALFABETO.search(basico) else visao


def classificar_bloco(bloco: dict, classe: str, ctx) -> str:
    """The class of a text block on the page («titulo», «subtitulo», «cabecalho», «numero», «linha», «corpo»)."""
    return classe


def volumes(paginas: list[dict], ctx) -> dict:
    """The volume of each page, {page number: (volume, year)}, for a PDF that binds several. None by default."""
    return {}


def ficha_bibliografica(ctx) -> dict | None:
    """The bibliographic record for the viewer's citation panel: the manifest's [referencia] table."""
    r = ctx.livro.secao("referencia")
    return r or None


def estante(ctx) -> dict:
    """The book's entry on the shelf (``visor/biblioteca.json``)."""
    e = dict(ctx.cadeia.opcao("estante", {}))
    e.update(ctx.livro.secao("estante"))
    return e


def colecao(ctx) -> dict | None:
    """The collection the book belongs to, with the list of its numbers (the «published volumes»), or None."""
    return None
