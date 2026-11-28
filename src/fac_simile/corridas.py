"""A table that is running text. MinerU sometimes reads two columns of prose as a table of one or two rows and two
columns, and glues the lines to one another («frequencianos», «humidos.Herva»): the whole page then comes out
squeezed into a strip. A table of few rows and columns, with long cells of prose, becomes text, one block per
column; the Apple Vision lines of that column say where each line ended on paper (a space goes in there, or the
line-end hyphen goes) and where each paragraph starts (the line that is indented): each paragraph gets its own block,
in the box of its lines. Lists of values inside it (three lines or more in a row that end in a number) stay line by
line, as a contents list.

The words that follow a hyphen and belong to the word before it («formam-/se») come from the language plugin
(``[leitura] cliticos``)."""
from __future__ import annotations

import difflib
import html
import re
from typing import Any, Callable

from .texto import descolado, texto


def _celulas(h: str) -> list[list[str]]:
    return [[html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
            for r in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S)]


def tabela_corrida(b: dict) -> list[str] | None:
    """The columns of a table that is running text, or None: one to four rows, at most three columns, no spans, cells
    of 250 characters or more on average and mostly letters. Never an emended or checked table."""
    corpo = next((c for c in b.get("content", []) if isinstance(c, dict) and c.get("type") == "table_body"), None)
    if b.get("type") != "table" or b.get("emenda") or b.get("conferido") or corpo is None or re.search(r"(?:col|row)span", texto(corpo)):
        return None
    linhas_t = _celulas(texto(corpo))
    cel = [c for l in linhas_t for c in l if c]
    if not (1 <= len(linhas_t) <= 4) or not cel or max(len(l) for l in linhas_t) > 3:
        return None
    linhas_t = [[re.sub(r"\s+", " ", c) for c in l] for l in linhas_t]
    letras = sum(len(re.findall(r"[^\W\d_]", c)) for c in cel)
    total = sum(len(c) for c in cel)
    if total / len(cel) < 250 or letras < 0.6 * total:
        return None
    return [" ".join(l[j] for l in linhas_t if j < len(l) and l[j]) for j in range(max(len(l) for l in linhas_t))]


def _letras(t: str) -> tuple[str, list[int]]:
    idx = [k for k, ch in enumerate(t) if ch.isalnum()]
    return "".join(t[k].lower() for k in idx), idx


def cola(t: str) -> str:
    """What stayed glued at the end of a sentence, or a number glued to the next word, parted («humidos.Herva»)."""
    t = re.sub(r"(?<=[a-zà-ÿ][.:;!?])(?=[A-ZÀ-ÝÉ])", " ", t)
    return descolado(re.sub(r" {2,}", " ", re.sub(r"(?<=\d)(?=[A-ZÀ-Ý][a-zà-ÿ]{2})", " ", t)))


def em_linhas(t: str, ordinal: str = "") -> str:
    """In a list, the number glued to the next line's name ends a line («50Fava»), and, with the language's ordinal
    signs, the number glued to the next line's ordinal («1002.° corte» is 100 and 2.°)."""
    t = re.sub(r"(?<=\d)(?=[A-ZÀ-Ý][a-zà-ÿ]{2})", "\n", t)
    if ordinal:
        t = re.sub(r"(?:(?<=[\s»]\d\d)|(?<=[\s»]\d\d\d))(?=\d\.\s?[" + "".join(re.escape(c) for c in ordinal) + r"]\s)", "\n", t)
    return descolado(t)


def corrida_em_blocos(col: str, bb: list[float], vlinhas: list[dict], vocab: dict[str, int],
                      cliticos: list[str] = (), ordinal: str = "") -> list[tuple]:
    """The text of one column, with the line breaks and paragraphs of the paper, and the boxes of the paragraphs:
    ``(text, box)`` per paragraph, ``(text, box, "lista")`` per list of values (one line per item). ``ordinal``: the
    signs that follow a number as an ordinal (``[leitura] sinais_de_ordinal``: «2.° corte»), so that a number glued to
    the next line's ordinal («1002.° corte» is 100 and 2.°) is parted."""
    x0, y0, x1, y1 = bb
    ls = sorted([l for l in vlinhas if l.get("c", 1) >= 0.3 and len(_letras(l["t"])[0]) >= 2], key=lambda l: l["bbox"][1])
    juntas: list[dict] = []                     # the pieces of one line (Vision sometimes breaks it) in one
    for l in ls:
        q = next((j for j in juntas if min(j["bbox"][3], l["bbox"][3]) - max(j["bbox"][1], l["bbox"][1])
                  > 0.5 * min(j["bbox"][3] - j["bbox"][1], l["bbox"][3] - l["bbox"][1])), None)
        if q is None:
            juntas.append(dict(l))
            continue
        a_, b_ = sorted([q, l], key=lambda z: z["bbox"][0])
        q.update(t=a_["t"] + " " + b_["t"], bbox=[min(q["bbox"][0], l["bbox"][0]), min(q["bbox"][1], l["bbox"][1]),
                                                  max(q["bbox"][2], l["bbox"][2]), max(q["bbox"][3], l["bbox"][3])])
    ls = sorted(juntas, key=lambda l: l["bbox"][1])
    if len(ls) < 3:     # without the paper's lines: one block, the glued paragraphs parted where a sentence ends
        return [(re.sub(r"(?<=[a-zà-ÿ][.:;!?])(?=[A-ZÀ-ÝÉ])", " ", col), bb)]
    a, ia = _letras(col)
    vt = "".join(l["t"] for l in ls)
    v, _ = _letras(vt)
    fins, k = [], 0                             # where each line ends, in the Apple Vision text (in letters)
    for l in ls:
        k += len(_letras(l["t"])[0])
        fins.append(k)
    mapa = {}
    for m in difflib.SequenceMatcher(None, v, a, autojunk=False).get_matching_blocks():
        for d in range(m.size):
            mapa[m.a + d] = m.b + d
    passos = sorted(b["bbox"][1] - a_["bbox"][1] for a_, b in zip(ls, ls[1:]))
    passo = passos[len(passos) // 2] if passos else 0.015
    # lists of values (three lines in a row or more ending in a number; a line broken with a hyphen counts with the
    # next) stay line by line
    num = [bool(re.search(r"\d[\d.,½¼¾]*\s*$", l["t"])) for l in ls]
    perto = [num[i] or (l["t"].rstrip().endswith("-") and i + 1 < len(ls) and num[i + 1]) for i, l in enumerate(ls)]
    lista = [False] * len(ls)
    i = 0
    while i < len(ls):
        j = i
        while j < len(ls) and perto[j]:
            j += 1
        if sum(num[i:j]) >= 3:
            for k in range(i, j):
                lista[k] = True
        i = max(j, i + 1)
    cortes = []                                 # (place in MinerU's text, «hyphen», «paragraph», next line)
    for i, l in enumerate(ls[:-1]):
        f = fins[i] - 1
        if f not in mapa or mapa[f] + 1 >= len(ia):
            continue
        p = ia[mapa[f]] + 1                     # just after the line's last letter, in MinerU's text
        if not l["t"].rstrip().endswith("-"):  # a line without a hyphen does not end inside a word
            while p < len(col) and col[p].isalpha() and col[p - 1].isalpha():
                p += 1
        while p < len(col) and col[p] in ".,;:!?)»”'’":
            p += 1                              # and the punctuation that ends the line
        # the cut is made only where the next line really starts (its first four letters, at the start of a word or
        # after the hyphen), near the place found; otherwise there is no cut (Vision read «V. Iratingi.» as «T.», and
        # the cut went inside «Açucena .—»)
        nx = _letras(ls[i + 1]["t"])[0][:4]
        if len(nx) >= 2:
            todos = [q for q in range(max(1, p - 40), min(len(col), p + 40))
                     if col[q].isalnum() and _letras(col[q:q + 12])[0].startswith(nx)]
            cands = [q for q in todos if not col[q - 1].isalnum()] or todos   # at a word's start; or glued
            if not cands:
                continue
            q = min(cands, key=lambda q: abs(q - p))
            if q != p:                          # the cut goes before the next line, the punctuation on the line above
                p = q
                while p > 0 and col[p - 1] in " -":
                    p -= 1
        # a new paragraph: the next line is indented, or comes after a larger gap than the lines' (the page may be
        # crooked: the indent is measured against the neighbouring lines, the one before and the one after)
        viz = [l["bbox"][0]] + ([ls[i + 2]["bbox"][0]] if i + 2 < len(ls) else [])
        nova = ls[i + 1]["bbox"][0] > max(viz) + 0.008 or ls[i + 1]["bbox"][1] - l["bbox"][1] > 1.6 * passo
        if lista[i] or lista[i + 1]:
            nova = True                         # each line of a list is its own
        if l["t"].rstrip().endswith("-"):
            nova = False                        # the word goes on in the next line: no new paragraph inside it
        cortes.append((p, l["t"].rstrip().endswith("-"), nova, i + 1))
    cl = r"-?\s*(" + "|".join(re.escape(c) for c in cliticos) + r")\b" if cliticos else None
    partes, ult, ini = [], 0, 0
    texto_ = ""
    for p, hif, nova, prox in cortes:
        if p <= ult:
            continue
        pedaco, resto = col[ult:p], col[p:]
        # a cut inside one of MinerU's words with no hyphen on paper is not made if the whole word is one of this
        # book's and its halves are not both («frequencianos» is cut into «frequencia nos»; «preparadas» is not cut)
        if not hif and 0 < p < len(col) and col[p - 1].isalpha() and col[p].isalpha():
            w0 = re.search(r"[^\W\d_]+$", col[:p]).group(0)
            w1 = re.match(r"[^\W\d_]+", col[p:]).group(0)
            if vocab.get((w0 + w1).lower(), 0) >= 2 and not (vocab.get(w0.lower(), 0) >= 2 and vocab.get(w1.lower(), 0) >= 2):
                continue
        if hif and cl and re.match(cl, col[p:].lstrip()):
            texto_ += pedaco.rstrip()           # «formam-/se»: the hyphen is the word's, and stays
            ult = p
            if nova:
                partes.append((texto_.strip(), ls[ini:prox]))
                texto_, ini = "", prox
            continue
        if hif:                                 # the line-end hyphen goes (MinerU sometimes keeps it: «oppos-tas»)
            pedaco, resto = pedaco.rstrip(), resto.lstrip()
            if resto.startswith("-"):
                resto = resto[1:]
            if pedaco.endswith("-"):
                pedaco = pedaco[:-1]
            texto_ += pedaco
            sep = ""
        else:
            texto_ += pedaco.rstrip()
            sep = " "
        ult = len(col) - len(resto)
        if nova:
            partes.append((texto_.strip(), ls[ini:prox]))
            texto_, ini = "", prox
        else:
            texto_ += sep
    texto_ += col[ult:]
    partes.append((texto_.strip(), ls[ini:]))

    juntas_: list[tuple] = []           # a paragraph without lines (cuts out of order) joins the one before: nothing is lost
    for t, g in partes:
        if not t:
            continue
        if not g and juntas_:
            juntas_[-1] = (juntas_[-1][0] + " " + t, juntas_[-1][1])
        elif not g:
            juntas_.append((t, ls[:1]))
        else:
            juntas_.append((t, g))
    eh_lista = lambda g: all(lista[ls.index(l)] for l in g)  # noqa: E731
    grupos: list[tuple] = []            # the lines of a list in a row join in one list block
    for t, g in juntas_:
        if grupos and eh_lista(g) and grupos[-1][2]:
            grupos[-1] = (grupos[-1][0] + "\n" + t, grupos[-1][1] + g, True)
        else:
            grupos.append((t, g, eh_lista(g)))
    caixas = [[x0, min(l["bbox"][1] for l in g), x1, max(l["bbox"][3] for l in g)] for t, g, _ in grupos]
    for c, c2 in zip(caixas, caixas[1:]):
        c[3] = min(c[3], c2[1])         # without overlapping
    return [(em_linhas(t, ordinal), c, "lista") if e else (cola(t), c) for (t, g, e), c in zip(grupos, caixas)]


def corridas(blocos: list[dict], linhas_de: Callable[[list[float]], list[dict]], ctx: Any) -> list[dict]:
    """The page's tables that are running text, as paragraphs (``linhas_de(bbox)``: the Apple Vision lines in that box
    of the page)."""
    fora = []
    cliticos = list(ctx.opcao("leitura.cliticos", []))
    ordinal = ctx.opcao("leitura.sinais_de_ordinal", "")
    for b in blocos:
        cols = tabela_corrida(b) if b.get("type") == "table" else None
        if not cols:
            fora.append(b)
            continue
        x0, y0, x1, y1 = b["bbox"]
        w = (x1 - x0) / len(cols)
        for j, col in enumerate(cols):
            cb = [x0 + j * w + (0.006 if j else 0), y0, x0 + (j + 1) * w - (0.006 if j + 1 < len(cols) else 0), y1]
            for t, bb, *lista in corrida_em_blocos(col, cb, linhas_de(cb), ctx.vocab, cliticos, ordinal):
                if lista:
                    fora.append({"type": "index", "bbox": bb, "content": [{"type": "text", "content": l} for l in t.split("\n")],
                                 "corrido": True})
                else:                   # a paragraph, never a display line
                    fora.append({"type": "text", "bbox": bb, "content": [{"type": "text", "content": t}], "corrido": True})
    return fora
