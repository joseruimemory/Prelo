"""Portuguese of the 1930s. A comparison on five pages of a 1938 booklet (CER 1.8 % for the vision reading, 1.9 % for
the letter-by-letter one) showed that the vision model modernises the spelling of the time (vêzes, quási, caïram,
incontestàvelmente lose their marks) while the letter-by-letter reading drops acute accents (família, período). The
1870s rule, «fewer accents wins», adds both errors together.

The rule here: **the vision reading is the base; where the second reading differs from it only in accents or a
hyphen, the scan decides, word by word.** The second reading is MinerU's letter-by-letter one when the book has it,
and otherwise Apple Vision's lines in the same box (on the Cartilhas do Lavrador n.º 1 of 1929, Apple Vision read
«aínda», «êste», «freqüente», «ràpidamente» where the vision model wrote «ainda», «éste», «frequente»,
«rápidamente»). Short of a person looking at the scan, the engine decides in this order:

1. a variant that is a known form of the period (``grafia.txt``: êste, sôbre, quási, fàcilmente, freqüente…) wins
   over a modern one; this also covers a vision misreading of such a form («frequiente» for «freqüente»);
2. otherwise, when the second reading is the letter-by-letter one, the variant that a third reader, Apple Vision,
   also read on the page wins (Apple Vision has a modern dictionary too, which is why it comes second; when it is
   itself the second reading there is no third opinion, and this step is skipped);
3. otherwise the vision reading stays (it is right on acute accents: família, período, difícil), and the word goes
   to the review list (``revisao/revisao.json``) for a person to decide on the scan.

The word list was drawn from 1929 and 1938 prints and tuned on the synthetic pages of the test bench: until real
public-domain pages of the period are in the bench, its score there is circular (see docs/bench.md)."""
from __future__ import annotations

import difflib
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from fac_simile.texto import sem_acentos, sem_hifen

OUTRO_ALFABETO = re.compile(r"[⺀-鿿가-힯぀-ヿ]")


@lru_cache(maxsize=1)
def formas_do_periodo() -> frozenset[str]:
    f = Path(__file__).with_name("grafia.txt")
    return frozenset(l.strip().lower() for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#"))


def _so_acentos(x: str, y: str) -> bool:
    return x != y and sem_acentos(x).lower().replace("-", "") == sem_acentos(y).lower().replace("-", "")


def _perto(x: str, y: str) -> bool:
    """Two words within two letters of each other, accents aside."""
    a, b = sem_acentos(x.lower()), sem_acentos(y.lower())
    if abs(len(a) - len(b)) > 2:
        return False
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.8


def _palavras_vision(ctx) -> set[str]:
    linhas = ctx.vision.get(str(ctx.pagina_atual), [])
    return {unicodedata.normalize("NFC", w) for l in linhas for w in re.findall(r"\w+", l.get("t", ""))}


def juntar_leituras(basico: str, visao: str, ctx) -> str:
    """``basico`` is the second reading (letter by letter, or Apple Vision's lines), ``visao`` the base."""
    a = re.findall(r"\w+|[^\w]+", sem_hifen(basico, ctx))
    b = re.findall(r"\w+|[^\w]+", sem_hifen(visao, ctx))
    terceira = getattr(ctx, "segunda", None) != "apple-vision"     # Apple Vision is a third opinion, unless it is the second
    chave = lambda w: sem_acentos(w.lower())  # noqa: E731
    vistas = None
    fora = []
    for op, i, j, k, l in difflib.SequenceMatcher(None, [chave(x) for x in a], [chave(x) for x in b], autojunk=False).get_opcodes():
        if op != "equal":
            if OUTRO_ALFABETO.search("".join(b[k:l])):
                fora.extend(a[i:j])
            elif j - i == 1 and l - k == 1 and a[i].lower() in formas_do_periodo() and _perto(a[i], b[k]):
                fora.append(a[i])        # a period form the vision model misread («frequiente» for «freqüente»)
            else:
                fora.extend(b[k:l])
            continue
        for x, y in zip(a[i:j], b[k:l]):
            if x == y or not x.strip() or not _so_acentos(x, y):
                fora.append(y)
                continue
            if vistas is None:
                vistas = _palavras_vision(ctx) if terceira else set()
            if (x.lower() in formas_do_periodo()) != (y.lower() in formas_do_periodo()):
                fora.append(x if x.lower() in formas_do_periodo() else y)
            elif (x in vistas) != (y in vistas):
                fora.append(x if x in vistas else y)
            else:
                fora.append(y)
                ctx.revisao.append({"tipo": "acento", "pagina": ctx.pagina_atual, "visao": y, "basico": x})
    escolhido = "".join(fora)
    # nothing chosen against the vision reading: it stays exactly as it was read (line breaks and hyphens too)
    return visao if escolhido == sem_hifen(visao, ctx) else escolhido
