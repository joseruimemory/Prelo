"""Portuguese. The word key aligns an old spelling with a modern one: no accents nor cedilla, no double consonants,
and the old digraphs as today («pharmacia» and «farmácia», «systema» and «sistema», «producto» and «produto», «paiz»
stays apart from «país» only by the z)."""
from __future__ import annotations

import re
import unicodedata


def chave_palavra(w: str) -> str:
    w = unicodedata.normalize("NFD", w.lower())
    w = "".join(c for c in w if unicodedata.category(c) != "Mn").replace("’", "'")
    for a, b in (("ph", "f"), ("th", "t"), ("y", "i"), ("ct", "t"), ("pt", "t")):
        w = w.replace(a, b)
    return re.sub(r"([a-z])\1", r"\1", w)
