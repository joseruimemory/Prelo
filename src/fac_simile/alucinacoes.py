"""The guard against what the reading model invents. MinerU's vision model, on a blank page, an unreadable one or one
with the next page showing through, does not say it could not read: it invents. What it invents has shapes an old
book does not have, and that is what is looked for here, block by block:

1. the model's own refusal or comment, in English («The image…», «not clearly legible», «no valid OCR»…);
2. massive repetition (the same run of words dozens of times in a row), and a series of years running past the
   book's own;
3. English text in a book in another language (the words only English has: the, of, and, which, been…);
4. another alphabet (Greek, Cyrillic, Chinese…) in a whole block of a book in the Latin alphabet;
5. the markers the model writes where it did not read («[Illegible]», «[No text]»), demonstration formulas drawn on
   a rule or an ornament («∴ m = 3/2», «② = ①»), and Chinese or Japanese letters put in the middle of real words
   («创建ação» for «creação»).

A block that is surely invented is not shown as the book's text: in its place goes a notice (a ``duvida`` block,
seen only in review mode), and the page is listed in ``revisao/alucinacoes.json``. A weak sign (English alone: an old
book may quote Hamlet) shows the block, marked for review (``rever``). A block emended by hand, or marked
``conferido`` in the emendas (checked on the scan), is never looked at, here nor by the passes that read Apple Vision
again (the Chinese letters, the cifrão, the tables that are running text).

What depends on the book's language and kind is a setting of the plugin chain (``[guarda]``), all off in ``base`` and
on in ``pt``: the model's own comments and English mathematics (``comentarios``: in a book in English, «The page is
torn» or «Rule 1.» are the book's), English text in a book in another language (``ingles``), a whole block in another
alphabet (``outro_alfabeto``: in a Greek or Russian book it is the book's), and the signs of a demonstration on a
rule (``demonstracoes``: a mathematics book has them). The model's markers («[Illegible]», «[No text]»,
``marcadores``) are on in ``base`` too: they are what the reading model writes, whatever the book; a modern edition
that prints «[illegible]» turns them off. MinerU's own debris (a placeholder «[Figure 1]» for an engraving, a block
that is only «\\» or «###») is always dropped, silently.

The reasons are written in the book's interface language (``[interface.revisao]`` in the language plugin)."""
from __future__ import annotations

import difflib
import html
import re
from collections import Counter
from typing import Any

from .texto import texto

RECUSA = re.compile(r"(?i)(\bthe (provided |source |given |original )?(image|text|page)\b.{0,40}\b(is|are|was|appears|contains|shows)\b"
                    r"|\bthis image\b|\bthere is no (visible |legible |readable )?text\b|\bnot (clearly )?(legible|readable)\b"
                    r"|\bno valid ocr\b|\bocr (output|result)\b|\bi (cannot|can't|am unable|'m unable)\b"
                    r"|\bunable to (recognize|read|extract|transcribe)\b"
                    r"|\bas an ai\b|\bi'm sorry\b|\bthe following is the proof\b|\btheorem \d|\blorem ipsum\b|\b(blank|empty) (page|image)\b"
                    r"|\bthe following (table|text|image|figure) (represents|shows|is|contains)\b|\bmust be ignored\b|\brule \d\b"
                    r"|\bthe following is the\b)")
# weak signs: alone they only mark the block for review (they may be real); two together take it out
FRACO_EN = re.compile(r"(?i)\blet \S+ be\b|\bwe (obtain|have|get)\b")
INGLES = {"the", "of", "and", "is", "are", "was", "were", "been", "has", "have", "had", "that", "which", "who", "this", "with",
          "not", "can", "it", "its", "there", "their", "would", "should", "from", "following", "proof", "image", "legible", "theorem",
          "therefore", "however"}
INGLES_CURTO = {"along", "with", "the", "and", "for", "from", "into", "over", "under", "between", "after", "before", "about", "than"}
OUTRO_ALFABETO = re.compile(r"[Ͱ-Ͽἀ-῿Ѐ-ӿ֐-ۿ⺀-鿿가-힯぀-ヿ]")
# what the model writes where it did not read
MARCA_MODELO = r"\s*\[(?:[Ii]llegible(?: [A-Za-z]+){0,2}|NO TEXT|No text|no text|Unreadable|unreadable)\]"
# the placeholder MinerU writes for an engraving («[Figure 1]», «[Figure: Thousand knot symbol]»)
FIGURA = re.compile(r"\s*\[(?:Figure|Fig\.|Table|Image|Chart|Formula)\b[^\]]{0,120}\]\s*")
CJK = r"[\u2E80-\u9FFF\u3040-\u30FF\uAC00-\uD7AF\uF900-\uFAFF]"
# the reasons that take a block out (the rest only mark it for review)
GRAVES = {"comentario", "outro_alfabeto", "repeticao", "serie_anos", "varios"}
NAO_TEXTO = ("image", "traco", "pontos")


def suspeita(t: str, ano: int | None = None, outra_lingua: bool = True, comentarios: bool = True,
             outro_alfabeto: bool = True) -> tuple[str, dict] | None:
    """Why the text of a block looks invented by the model, as ``(key, values)`` for the interface's
    ``[interface.revisao]`` table, or None. ``ano``: the book's year (a book of 1804 does not cite 2007);
    ``outra_lingua``: the book is not in English, so English is suspect; ``comentarios``: the model's own comments
    and English mathematics are looked for; ``outro_alfabeto``: a whole block in another alphabet is suspect (the
    ``[guarda]`` settings). See :func:`grave`."""
    t = html.unescape(t or "")
    if comentarios and RECUSA.search(t):
        return "comentario", {}
    fracos: list[tuple[str, dict]] = []
    if comentarios and FRACO_EN.search(t):
        fracos.append(("matematica", {}))
    # the longest run of consecutive years (1998, 1999, 2000…) and where it ends; a real one, in a statistic, ends
    # before the book: only one that runs past it counts (or past the year 2000, in a book without a date)
    anos = [int(x) for x in re.findall(r"(?<![\d,.])(1[0-9]\d\d|20\d\d|21\d\d)(?!\d|[,.]\d)", t)]
    seguidos, fim, i = 0, 0, 0
    while i < len(anos):
        j = i
        while j + 1 < len(anos) and anos[j + 1] == anos[j] + 1:
            j += 1
        if j - i + 1 > seguidos:
            seguidos, fim = j - i + 1, anos[j]
        i = j + 1
    if seguidos >= 5 and fim > ((ano + 5) if ano else 2000):
        return "serie_anos", {"k": seguidos}
    # numbers between 1950 and 2199 may be quantities, crops, degrees: a weak sign
    if ano and ano < 1940 and len({a for a in anos if max(ano + 25, 1950) <= a <= 2199}) >= 5:
        fracos.append(("anos_depois", {"ano": ano}))
    pal = [w.lower() for w in re.findall(r"[^\W\d_]{2,}", t)]
    if len(pal) >= 60:
        (_, n), = Counter(zip(pal, pal[1:], pal[2:])).most_common(1)
        if n >= 15 and 3 * n >= 0.4 * len(pal):
            return "repeticao", {"k": n}
    letras = re.findall(r"[^\W\d_]", t)
    if outro_alfabeto and len(letras) >= 20 and len(OUTRO_ALFABETO.findall(t)) >= 0.3 * len(letras):
        return "outro_alfabeto", {}
    if outra_lingua:
        if len(pal) >= 8:
            en = [w for w in pal if w in INGLES]
            if len(set(en)) >= 3 and len(en) >= 0.25 * len(pal):
                fracos.append(("ingles", {}))
        elif len(pal) >= 3:     # a short sentence in English («along with the…»)
            en = [w for w in pal if w in INGLES or w in INGLES_CURTO]
            if len(set(en)) >= 2 and len(en) >= 0.5 * len(pal):
                fracos.append(("ingles", {}))
    # «we have» in a real English sentence is the same sign as the English, not a second one: only real mathematics
    # («let X be», «Theorem 1.2», «\mathbb{R}») counts apart
    if ("matematica", {}) in fracos and ("ingles", {}) in fracos and not re.search(
            r"(?i)\blet \S+ be\b|\b(?:theorem|lemma|corollary|proof)\b|\\(?:math[a-z]+|in|subseteq|neq|forall|exists)\b", t):
        fracos.remove(("matematica", {}))
    if len(fracos) >= 2:
        return "varios", {"sinais": fracos}
    return fracos[0] if fracos else None


def grave(r: tuple[str, dict] | None) -> bool:
    """Whether the suspect block is taken out (its text is surely the model's) or only marked for review."""
    return bool(r) and r[0] in GRAVES


def motivo(r: tuple[str, dict], ctx: Any) -> str:
    """A reason as the interface writes it."""
    chave, kw = r
    if chave == "varios":
        return ctx.texto_ui("revisao.varios", sinais="; ".join(motivo(x, ctx) for x in kw["sinais"]))
    return ctx.texto_ui(f"revisao.{chave}", **kw)


def sem_repeticao(t: str, minimo: int = 15) -> tuple[str, int]:
    """The model's loop cut: the run of words repeated in a row more than ``minimo`` times stays once, and the rest
    of the text stays («Hyacinthus candicans» a thousand times after the real entries of an index). Returns the text
    and the number of words taken out. In a table (HTML), cut inside each cell; a «>» or a «<» that is not a tag is
    text."""
    if re.search(r"<[^>]+>", t):
        partes = re.split(r"(<[^>]+>)", t)
        tiradas = 0
        for k, p in enumerate(partes):
            if not re.fullmatch(r"<[^>]+>", p):
                partes[k], n = _sem_repeticao_texto(p, minimo)
                tiradas += n
        return "".join(partes), tiradas
    return _sem_repeticao_texto(t, minimo)


def _sem_repeticao_texto(t: str, minimo: int) -> tuple[str, int]:
    ws = [(m.start(), m.end(), m.group(0).lower()) for m in re.finditer(r"[^\W\d_]{2,}", t)]
    melhor = None
    for p in range(1, 13):
        i = 0
        while i + p < len(ws):
            j = i
            while j + p < len(ws) and ws[j][2] == ws[j + p][2]:
                j += 1
            if j - i >= minimo * p and (melhor is None or j - i > melhor[2] - melhor[1]):
                melhor = (p, i, j)
            i = max(j, i + 1)
    if not melhor:
        return t, 0
    p, i, j = melhor                      # ws[i..j+p-1] is the loop; its first turn, ws[i..i+p-1], stays
    corte, fim = ws[i + p][0], ws[j + p - 1][1]
    return t[:corte].rstrip() + t[fim:], j - i


def com_palavras(t: str, vocab: dict[str, int]) -> bool:
    """At least one word of the book (three letters or more, read by MinerU twice or more in it)."""
    return any(vocab.get(w.lower(), 0) >= 2 for w in re.findall(r"[^\W\d_]{3,}", re.sub(CJK, " ", t)))


def _cortar_laco(b: dict) -> tuple[dict, int]:
    """The block without the model's loop (:func:`sem_repeticao`), and how many words went."""
    if b.get("type") == "index":
        t, k = sem_repeticao("\n".join(texto(x) for x in b.get("content", [])))
        return dict(b, content=[{"type": "text", "content": l} for l in t.split("\n")]), k
    c = b.get("content")
    if b.get("type") == "table":
        novo, tot = [], 0
        for x in c or []:
            if isinstance(x, dict) and isinstance(x.get("content"), str):
                y, k = sem_repeticao(x["content"])
                tot += k
                novo.append(dict(x, content=y))
            else:
                novo.append(x)
        return dict(b, content=novo), tot
    t, k = sem_repeticao(texto(c))
    return dict(b, content=[{"type": "text", "content": t}]), k


def _sem_marcas(c: Any) -> Any:
    if isinstance(c, list):
        return [_sem_marcas(x) for x in c]
    if isinstance(c, dict):
        return dict(c, content=_sem_marcas(c.get("content", ""))) if "content" in c else c
    return re.sub(MARCA_MODELO, "", c) if isinstance(c, str) else c


def anotar(ctx: Any, n: int, entrada: dict) -> None:
    ctx.alucinacoes.setdefault(n, []).append(entrada)


def duvida(b: dict, chave: str, texto_motivo: str, inicio: str) -> dict:
    """The notice that takes the place of an invented block."""
    return {"type": "duvida", "bbox": b["bbox"], "chave": chave, "motivo": texto_motivo, "inicio": inicio}


def sem_alucinacoes(blocos: list[dict], n: int, ctx: Any) -> list[dict]:
    """The blocks of page ``n`` with what the model invented taken out or marked (see the module)."""
    fora: list[dict] = []
    ano = ctx.ano_da_pagina(n)
    guarda = lambda k, omissao=False: bool(ctx.opcao(f"guarda.{k}", omissao))  # noqa: E731
    outra_lingua, comentarios, alfabeto = guarda("ingles"), guarda("comentarios"), guarda("outro_alfabeto")
    marcadores, demonstracoes = guarda("marcadores", True), guarda("demonstracoes")
    vocab = ctx.vocab
    ui = ctx.texto_ui
    for i, b in enumerate(blocos):
        tipo = b.get("type")
        livre = tipo not in ("image",) and not b.get("emenda") and not b.get("conferido")
        tb = texto(b.get("content", ""))
        if livre and FIGURA.fullmatch(tb):
            continue                    # MinerU's placeholder for an engraving is not the book's text
        if livre and marcadores and re.search(MARCA_MODELO, tb):
            t0 = " ".join(tb.split())[:200]
            if not re.search(r"\w", re.sub(MARCA_MODELO, "", tb)):
                # a block that was only the marker stays as a notice, seen only in review mode
                r = ui("revisao.marcador_bloco")
                anotar(ctx, n, {"bloco": i, "motivo": r, "inicio": t0, "tirado": True})
                fora.append(duvida(b, "marcador_bloco", r, t0))
                continue
            b = dict(b, content=_sem_marcas(b.get("content", "")), rever=b.get("rever") or ui("revisao.marcador_parte"))
            anotar(ctx, n, {"bloco": i, "motivo": ui("revisao.marcador_tirado"), "inicio": t0, "tirado": False})
            tb = texto(b.get("content", ""))
        if livre and re.fullmatch(r"[\s\\/|]*\\[\s\\/|]*", tb):
            continue                    # a lone backslash (the page number read «\»)
        if livre and re.fullmatch(r"[\s#]*#[\s#]*", tb):
            continue                    # MinerU's «### ###» on a blank page
        # the textbook formula the model invented on a rule, an ornament, the show-through or a hand mark («∴ m = 3/2»,
        # «(1) ∵ AD = BD = 1», «② = ①»): the signs of a demonstration, without a word of the book, go
        if demonstracoes and tipo not in ("image", "table", "traco", "pontos") and not b.get("emenda") and not b.get("conferido"):
            if re.search(r"\\(?:therefore|because|Rightarrow|Leftrightarrow)\b|[∴∵⇒⇔①②③④⑤⑥⑦⑧⑨]", tb) and \
                    not com_palavras(re.sub(r"\\[a-zA-Z]+", " ", tb), vocab):
                r = ui("revisao.demonstracao")
                t0 = " ".join(tb.split())[:200]
                anotar(ctx, n, {"bloco": i, "motivo": r, "inicio": t0, "tirado": True})
                fora.append(duvida(b, "demonstracao", r, t0))
                continue
        if tipo not in NAO_TEXTO and not b.get("emenda") and not b.get("conferido"):
            t = re.sub(r"<[^>]+>", " ", tb)
            r = suspeita(t, ano, outra_lingua, comentarios, alfabeto)
            texto_r = None
            if r and r[0] == "repeticao":   # the loop goes; what came before it (the entries of an index) stays, for review
                b2, k = _cortar_laco(b)
                if not k:
                    r = None                # not a run in a row (a table with the same word in many cells): not a loop
                else:
                    r2 = suspeita(re.sub(r"<[^>]+>", " ", texto(b2.get("content", ""))), None, outra_lingua, comentarios, alfabeto)
                    r = r2 if r2 and grave(r2) else ("laco", {"k": k})
                    b = b2
            if r:
                texto_r = motivo(r, ctx)
                inicio = " ".join(t.split())[:200]
                anotar(ctx, n, {"bloco": i, "motivo": texto_r, "inicio": inicio, "tirado": grave(r)})
                if grave(r):
                    fora.append(duvida(b, r[0], texto_r, inicio))
                    continue
                b = dict(b, rever=texto_r)  # English alone, or what is left of a cut loop: shown, marked for review
        fora.append(b)
    # a page with two invented blocks or more, and no more good text blocks than bad ones, is a blank or unreadable
    # page: the rest goes too; and so does a page with one invented block and only one other, short, whose words
    # the book does not have (the blank back of a leaf). A formula on a rule does not say the page is unreadable.
    maus = [b for b in fora if b.get("type") == "duvida" and b.get("chave") != "demonstracao"]
    bons = [b for b in fora if b.get("type") not in ("duvida", "image", "traco", "pontos", "header", "page_number", "footer")
            and not b.get("emenda") and not b.get("conferido")]

    def desconhecido(b: dict) -> bool:
        ws = [w.lower() for w in re.findall(r"[^\W\d_]{3,}", texto(b.get("content", "")))]
        return bool(ws) and sum(vocab.get(w, 0) >= 2 for w in ws) < 0.5 * len(ws)

    if (len(maus) >= 2 and len(bons) <= len(maus)) or \
            (maus and len(bons) == 1 and len(texto(bons[0].get("content", ""))) < 60 and desconhecido(bons[0])):
        r = ui("revisao.pagina_ilegivel")
        for k, b in enumerate(fora):
            if any(b is x for x in bons):
                t = " ".join(re.sub(r"<[^>]+>", " ", texto(b.get("content", ""))).split())[:200]
                anotar(ctx, n, {"bloco": k, "motivo": r, "inicio": t, "tirado": True})
                fora[k] = duvida(b, "pagina_ilegivel", r, t)
    return fora


# --- Chinese and Japanese inside real words -----------------------------------------------------------------------
# The model put Chinese or Japanese letters in the middle of real blocks («创建ação» for «creação», «esse効ito» for «esse
# effeito», «2023年1月1日»). Wide punctuation («，», «。») becomes ours. The word in which the model swapped letters for
# its own is read again in the Apple Vision reading of the block: at its place, found by the words before and after it
# (one or two words of Vision: «o効ito» is «o effeito»), and only if it fits what is left of it (the start, the end, and
# the sense of the Chinese letters, from the language plugin's hints: 创建 is «create», «cr…» in Portuguese), in the
# book's spelling (the word the book has, if Vision read it with a letter swapped: «efleito» is «effeito»). If nothing
# fits for sure, the word becomes «[?]» and the block goes to review: the letters are never cut leaving a piece that
# looks like a word («a nossa ação», «pessimoito»).
_LARGA = {"，": ",", "、": ",", "。": ".", "：": ":", "；": ";", "（": "(", "）": ")", "『": "«", "』": "»", "「": "«", "」": "»",
          "！": "!", "？": "?", "　": " "}
_LAT = r"A-Za-zÀ-ÿ"


def _distancia(a: str, b: str) -> int:
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[-1]


class _Cjk:
    def __init__(self, ctx: Any):
        self.vocab = ctx.vocab
        self.chave = lambda w: ctx.cadeia.chamar("chave_palavra", w)  # noqa: E731
        self.dicas = dict(ctx.opcao("leitura.dicas_cjk", {}))

    def grafia(self, w: str) -> str:
        """The word in the book's spelling: the one MinerU read in it (twice or more), if Vision gave it with a letter
        swapped («efleito», «elleito»: «effeito»). A swapped letter before one more or less; in a tie, the one the
        book uses more."""
        vocab, chave = self.vocab, self.chave
        if len(w) < 4:
            return w
        mesma = max(((q, v) for v, q in vocab.items() if q >= 2 and chave(v) == chave(w)), default=None)
        if mesma and mesma[0] >= 3 * vocab.get(w.lower(), 0):
            v = mesma[1]
            return v.capitalize() if w[0].isupper() else v
        if vocab.get(w.lower(), 0) >= 2:
            return w
        perto = sorted((_distancia(w.lower(), v) + (.5 if len(v) != len(w) else 0), -q, v) for v, q in vocab.items()
                       if q >= 2 and abs(len(v) - len(w)) <= 1 and v[0] == w[0].lower())
        if perto and perto[0][0] <= 1 and (len(perto) == 1 or perto[1][:2] != perto[0][:2]):
            v = perto[0][2]
            return v.capitalize() if w[0].isupper() else v
        return w

    def conserta(self, w: str, serve) -> str | None:
        """The book's word nearest the one Vision read (up to two letters) that fits what is left of the swapped
        word: «elleito», «cifeito» are «effeito»."""
        if serve(w):
            return w
        perto = sorted((_distancia(w.lower(), v) + (.5 if len(v) != len(w) else 0), -q, v) for v, q in self.vocab.items()
                       if q >= 2 and abs(len(v) - len(w)) <= 2 and serve(v))
        if perto and perto[0][0] <= 2 and (len(perto) == 1 or perto[1][:2] != perto[0][:2]):
            return perto[0][2]
        return None

    def leituras(self, tk: list[str], pre: str, suf: str, dica: str) -> list[str]:
        """What one or two words of Vision give in place of the swapped word: «o effeito» (the first is what was
        left of it), or one only, which may come in two («crea ção»: the book's word «creação»)."""
        fora = []

        def ok_(v: str, p_: str) -> bool:
            v = v.lower()
            return (v.startswith(p_.lower()) and v.endswith(suf.lower()) and len(v) > len(p_) + len(suf)
                    and (not dica or self.chave(v[len(p_):]).startswith(dica)))

        vars_ = [("", tk[0])] if len(tk) == 1 else [(tk[0], tk[1]), ("", tk[0] + tk[1])]
        for prim, w in vars_:
            if re.search(CJK, w):
                continue
            if prim:
                if prim.lower() != pre.lower():
                    continue
                v = self.conserta(w, lambda v: ok_(v, ""))
                if v:
                    fora.append(prim + " " + self.grafia(v))
            else:
                if len(tk) == 2 and self.vocab.get(w.lower(), 0) < 2:
                    continue                # joining two only gives a word of the book
                v = self.conserta(w, lambda v: ok_(v, pre))
                if v:
                    fora.append(self.grafia(v))
        return fora

    def texto(self, t: str, vtoks: list[str]) -> tuple[str, list[str] | None]:
        for a, b in _LARGA.items():
            t = t.replace(a, b)
        if not re.search(CJK, t):
            return t, None
        vtoks = [x for v in vtoks for x in re.findall(r"[^\W\d_]+", v)]   # the words as below: «N'uma» is two
        duvidas: list[str] = []
        chave = self.chave
        vk = [chave(v) for v in vtoks]

        def igual(a: str, b: str) -> bool:
            return bool(a) and bool(b) and (chave(a) == b or (len(b) > 3 and difflib.SequenceMatcher(None, chave(a), b).ratio() >= .8))

        def palavra(m: re.Match) -> str:
            w = m.group(0)
            lead, core, trail = re.match(rf"^([^{_LAT}\u2E80-\uFAFF]*)(.*?)([^{_LAT}\u2E80-\uFAFF]*)$", w, re.S).groups()
            pre = re.match(rf"[{_LAT}]*", core).group(0)
            suf = re.search(rf"[{_LAT}]*$", core).group(0)
            meio = core[len(pre):len(core) - len(suf)]
            if not (pre or suf) or len(re.findall(CJK, w)) > 4 or re.sub(CJK, "", meio):
                return w                    # not a swapped word
            dica = next((h for k_, h in self.dicas.items() if k_ in meio), "")
            antes_ = re.findall(r"[^\W\d_]+", t[:m.start()])[-3:]
            depois = re.findall(r"[^\W\d_]+", t[m.end():])[:2]
            # its place in Vision: the words before and after it, in a row, around one or two words
            melhor, sitios = 0, set()
            for i in range(len(vtoks)):
                for s_ in (1, 2):
                    if i + s_ > len(vtoks):
                        continue
                    a = 0
                    while a < len(antes_) and i - a - 1 >= 0 and igual(antes_[-a - 1], vk[i - a - 1]):
                        a += 1
                    d = 0
                    while d < len(depois) and i + s_ + d < len(vtoks) and igual(depois[d], vk[i + s_ + d]):
                        d += 1
                    if a + d < 2 or not (a or not antes_) or not (d or not depois or a >= 2):
                        continue            # held on both sides
                    for c_ in self.leituras(vtoks[i:i + s_], pre, suf, dica):
                        if a + d > melhor:
                            melhor, sitios = a + d, {c_}
                        elif a + d == melhor:
                            sitios.add(c_)
            if len(sitios) == 1:
                return lead + sitios.pop() + trail
            duvidas.append(w)
            return lead + "[?]" + trail

        t = re.sub(r"\S*" + CJK + r"\S*", palavra, t)
        # what is left: sentences in another alphabet, with the digits and short acronyms in the middle of them
        resto = r"(?:\d{1,4}\s*)?" + CJK + r"+(?:[\s\d.,:;()\-–—/…]*(?:[A-Za-z0-9]{1,3}\s*)?" + CJK + r"+)*"
        if re.search(CJK, t):
            duvidas.append("\x00frase")
            t = re.sub(resto, "", t)
        return re.sub(r"[ \t]{2,}", " ", t), (duvidas or None)


def sem_cjk(blocos: list[dict], n: int, linhas_de, ctx: Any) -> list[dict]:
    """Chinese and Japanese letters out of the blocks of page ``n`` (see above). ``linhas_de(bbox)``: the Apple Vision
    lines read in that box of the page ([] without Apple Vision: every swapped word then becomes «[?]»). Only for a
    language plugin that says those letters are not its books' (``[leitura] cjk = true``: off in ``base``, on in
    ``pt``)."""
    if not ctx.opcao("leitura.cjk", False):
        return blocos
    cj = _Cjk(ctx)
    ui = ctx.texto_ui
    fora = []
    for b in blocos:
        if b.get("emenda") or b.get("conferido") or not re.search(CJK + "|[，、。（）『』]", texto(b.get("content", ""))):
            fora.append(b)
            continue
        vl = linhas_de(b["bbox"])
        vt_ = re.sub(r"[-‐«¬]\s*\n\s*", "", "\n".join(l["t"] for l in sorted(vl, key=lambda l: (l["bbox"][1], l["bbox"][0]))))
        vtoks = [re.sub(r"^\W+|\W+$", "", w) for w in vt_.split()]
        duv: list[str] = []

        def andar(c: Any) -> Any:
            if isinstance(c, list):
                return [andar(x) for x in c]
            if not isinstance(c, dict):
                return c
            v = c.get("content")
            if isinstance(v, str):
                if c.get("type") == "table_body":
                    novas = []
                    for pt in re.split(r"(<[^>]+>)", v):
                        if pt.startswith("<"):
                            novas.append(pt)
                            continue
                        x, d_ = cj.texto(pt, vtoks)
                        novas.append(x)
                        duv.extend(d_ or [])
                    return dict(c, content="".join(novas))
                x, d_ = cj.texto(v, vtoks)
                duv.extend(d_ or [])
                return dict(c, content=x)
            return dict(c, content=andar(v)) if v is not None else c

        b2 = dict(b, content=andar(b.get("content", "")))
        # a block with a sentence in another alphabet where, that taken out, no word of the book is left is all
        # invented (a formula on a rule, an ornament, the show-through): it goes; a page number stays if it is one
        resto_ = re.sub(r"\\[a-zA-Z]+", " ", texto(b2.get("content", "")))
        if "\x00frase" in duv and b2.get("type") not in ("image", "table") and not com_palavras(resto_, ctx.vocab):
            if b2.get("type") == "page_number" and re.fullmatch(r"\s*\d{1,4}\.?\s*", resto_):
                fora.append(dict(b2, content=resto_.strip()))
                continue
            t_ = " ".join(texto(b.get("content", "")).split())[:200]
            r = ui("revisao.cjk_inventado")
            anotar(ctx, n, {"motivo": r, "inicio": t_, "tirado": True})
            fora.append(duvida(b, "cjk_inventado", r, t_))
            continue
        if duv:
            lista = [ui("revisao.cjk_frase") if d == "\x00frase" else d for d in duv]
            anotar(ctx, n, {"motivo": ui("revisao.cjk_tiradas"), "inicio": "; ".join(lista)[:200], "tirado": False})
            b2["rever"] = b2.get("rever") or ui("revisao.cjk_rever")
        if not re.sub(r"[\W_]+", "", texto(b2.get("content", ""))) and b2.get("type") not in ("image", "table"):
            continue
        fora.append(b2)
    return fora

