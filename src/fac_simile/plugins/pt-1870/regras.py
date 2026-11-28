"""Portuguese of the 1870s. The vision model reads the letters without errors but modernises the spelling
(«systema» gives «sistema», «reproducção» «reprodução», «tambem» «também»); the letter-by-letter reading keeps the
printed spelling but gets letters wrong («PorUgaI», «deveriarn»). Word by word: where they differ only in spelling,
the letter-by-letter one stays, as it is what is on the paper; where it gets the word wrong, the vision one.

The spelling of 1872 has fewer accents than today's, so a reading with more marks either modernised or read noise:
«fewer accents wins» (an extra mark in the letter-by-letter reading, «torñando», «êm», is noise too)."""
from __future__ import annotations

import difflib
import re

from fac_simile.texto import marcas, sem_hifen

OUTRO_ALFABETO = re.compile(r"[⺀-鿿가-힯぀-ヿ]")


def juntar_leituras(basico: str, visao: str, ctx) -> str:
    chave = lambda w: ctx.cadeia.chamar("chave_palavra", w)  # noqa: E731
    a = re.findall(r"\w+|[^\w]+", sem_hifen(basico, ctx))
    b = re.findall(r"\w+|[^\w]+", sem_hifen(visao, ctx))
    fora = []
    for op, i, j, k, l in difflib.SequenceMatcher(None, [chave(x) for x in a], [chave(x) for x in b], autojunk=False).get_opcodes():
        if op == "equal":
            for x, y in zip(a[i:j], b[k:l]):
                if x == y or not x.strip():
                    fora.append(y if not x.strip() else x)
                elif x.lower() == y.lower():
                    fora.append(y)                          # only the case differs: the vision one
                elif marcas(x) > marcas(y):
                    fora.append(y)                          # an extra mark in the letter-by-letter reading: noise
                else:
                    fora.append(x.upper() if y.isupper() else x)   # only the spelling: the paper's
        elif OUTRO_ALFABETO.search("".join(b[k:l])):
            fora.extend(a[i:j])                             # the vision model invented another alphabet
        else:
            fora.extend(b[k:l])                             # the letter-by-letter reading got it wrong
    return "".join(fora)
