"""Text utilities shared by every stage: the text of a MinerU block, end-of-line hyphens, LaTeX left by the
vision model (superscripts, fractions, formulas), the entities and debris MinerU leaves in the text, bold and
italics, and tables.

Nothing here depends on a period or a language: what a language has of its own (the word key used to align two
readings, the abbreviations of its units, the words that open a sentence) comes from the language plugins, as
hooks or as lists in their profile."""
from __future__ import annotations

import html
import re
import unicodedata
from typing import Any, Iterable

# the mark a formula leaves when MinerU's LaTeX is broken: the caller takes it out and sends the block to review
ESTRAGADA = "\x0e"


def texto(c: Any) -> str:
    """The text of a block's content, with list items on their own lines."""
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "".join(texto(x) for x in c)
    if isinstance(c, dict):
        return texto(c.get("content", ""))
    return ""


def linhas(b: dict) -> list[str]:
    return [texto(x) for x in b.get("content", [])]


def abreviaturas(t: str, unidades: Iterable[str] = (), sem_ponto: Iterable[str] = ()) -> str:
    """The abbreviation of a unit before a number gets the dot the model read as a hyphen («kilog- 50» is «kilog.
    50»), in the text and at the end of a table cell («1/2 kilog-»), and only there: at the end of a paragraph it is
    a broken word («met- / tidas»). ``sem_ponto``: the abbreviations that also take the dot when the model left it out
    («kilog 240»). The lists come from the language plugin (``[leitura] unidades``, ``unidades_sem_ponto``)."""
    unidades, sem_ponto = list(unidades), list(sem_ponto)
    if not unidades:
        return t
    ab = r"\b(" + "|".join(re.escape(u) for u in unidades) + ")"
    t = re.sub(ab + r"-\s+(?=\d)", r"\1. ", t)
    t = re.sub(ab + r"-(?=\s*</t[dh]>)", r"\1.", t)
    if sem_ponto:
        t = re.sub(r"\b(" + "|".join(re.escape(u) for u in sem_ponto) + r")(?=\s+\d)", r"\1.", t)
    return t


def opcao(ctx: Any, caminho: str, omissao: Any = None) -> Any:
    """A setting from a book's context, or from a bare one that only carries the plugin chain (``ctx.cadeia``), as
    the bench and a plugin's own tests pass to the hooks."""
    if hasattr(ctx, "opcao"):
        return ctx.opcao(caminho, omissao)
    cadeia = getattr(ctx, "cadeia", None)
    return cadeia.opcao(caminho, omissao) if cadeia is not None else omissao


def descolado(v: str) -> str:
    """A word glued to the number after it gets the paper's space («kilog260», «Humidade100,0»); not after a digit or
    a comma («0,fr50», «2267,mc730»: the unit inside a number), nor in LaTeX commands."""
    return re.sub(r"(?<![\w,.\\{])([A-Za-zÀ-ÿ]*[a-zà-ÿ]{2}\.?)(?=\d{2})",
                  lambda m: m.group(1) if m.group(1) in ("frac", "sqrt") else m.group(1) + " ", v)


def sem_hifen(t: str, ctx: Any = None) -> str:
    """Joins a word broken at the end of a line. A real hyphen («estende-se») has nothing between the hyphen and
    the next word; the line-end one is followed by a space or a line break. A number after the hyphen does not
    continue the word («interroga- 48»), but a digit followed by letters is a misread letter and does («lu- 1ea»).
    With the book's context: the abbreviation of a unit takes the dot the model read as a hyphen («kilog- 280»), and
    the line-end hyphen with the space on the wrong side («ra -rissimas») joins when the whole word is one the book
    has."""
    if ctx is not None:
        t = abreviaturas(t, opcao(ctx, "leitura.unidades", []), opcao(ctx, "leitura.unidades_sem_ponto", []))
        vocab = getattr(ctx, "vocab", None) or {}
        t = re.sub(r"(?<![\w-])([^\W\d_]{1,12}) -([^\W\d_]{2,})",
                   lambda m: m.group(1) + m.group(2) if vocab.get((m.group(1) + m.group(2)).lower(), 0) >= 2 else m.group(0), t)
    return re.sub(r"(\w)-\s+(?=[^\W\d_]|\d+[^\W\d_])", r"\1", t)


def marcas(w: str) -> int:
    """How many accents, tildes and cedillas a word has."""
    return sum(1 for c in unicodedata.normalize("NFD", w) if unicodedata.category(c) == "Mn")


def sem_acentos(w: str) -> str:
    w = unicodedata.normalize("NFD", w)
    return "".join(c for c in w if unicodedata.category(c) != "Mn")


def palavras_simples(t: str) -> list[str]:
    return re.sub(r"[^\w\s]", "", t.lower()).split()


def expoentes(t: str) -> str:
    """The vision model's LaTeX drawn as printed: superscript letters of abbreviations («exm.ª», «1.ª», «2ᵐ,00»),
    subscripts and fractions; the dollar signs of LaTeX go, the currency sign stays."""
    # a fraction may be long (the «\frac{» leaves no doubt: «D=\frac{P}{P+P'-P'''}»), and one inside another is done
    # first, inside out («\frac{n×(\frac{n}{n+l})…}{100}»)
    for _ in range(3):
        t2 = re.sub(r"\\frac\s*\{((?:(?!\\frac)[^{}]|\{[^{}]*\}){1,60})\}\s*\{((?:(?!\\frac)[^{}]|\{[^{}]*\}){1,60})\}",
                    r"<sup>\1</sup>⁄<sub>\2</sub>", t)
        if t2 == t:
            break
        t = t2
    # fractions read as a superscript: the fraction bar taken for a 1 («2^{13}» is 2/3) and «0^{1}0» (per cent)
    t = re.sub(r"(\d)\^\{1\}(\d)", r"<sup>\1</sup>⁄<sub>\2</sub>", t)
    t = re.sub(r"(\d)\^\{1?(\d)\}", r"<sup>\1</sup>⁄<sub>\2</sub>", t)
    # a whole word in superscript is not an abbreviation but letters of the text taken for one («c^{unseguido}»): it
    # stays on the line; a capital taken for a letter with a subscript («J_{ANTHYNUS color…}») joins; «360^°» is a degree
    t = re.sub(r"\^\{([a-zà-ÿ]{5,})\}", r"\1", t)
    t = re.sub(r"\b([A-Z])_\{([A-Z]{4,}[^{}]*)\}", r"\1\2", t)
    t = re.sub(r"\^\s*(°)", r"\1", t)
    t = re.sub(r"\^\{([^{}<]{1,8})\}", r"<sup>\1</sup>", t)
    t = re.sub(r"_\{([^{}<]{1,8})\}", r"<sub>\1</sub>", t)
    # a superscript with a subscript inside («13,03^{v_{s}}»), once the subscript is drawn
    t = re.sub(r"\^\{((?:[^{}<]|<sub>[^<]*</sub>){1,16})\}", r"<sup>\1</sup>", t)
    # the escudo and réis sign stays («12.000$00»): MinerU writes it «\$» in running text and «$» between digits in
    # tables; every other «$» is LaTeX and goes. The printed sign with two strokes, which MinerU reads «\$\$»
    # («1.095:000$$000»), is one sign; so is «$/» between digits («49$/400»).
    t = re.sub(r"\\\$\s*\\\$", r"\\$", t)
    t = re.sub(r"(?<=\d)\$/?(?=\d)", "\x00", t.replace("\\$", "\x00"))
    return t.replace("$", "").replace("\x00", "$")


_SINAIS = {"times": "×", "cdot": "·", "div": "÷", "pm": "±", "mp": "∓", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥",
           "neq": "≠", "approx": "≈", "infty": "∞", "ldots": "…", "cdots": "…", "circ": "°", "%": "%", "prime": "′",
           "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "Delta": "Δ", "mu": "μ", "pi": "π", "sigma": "σ",
           "Sigma": "Σ", "rightarrow": "→", "to": "→", "sqrt": "√", "dots": "…", "dotsc": "…", "hline": "",
           "underline": "", "overline": "", "displaystyle": "", "left": "", "right": "", "quad": " ", "qquad": " ",
           ",": " ", ";": " ", ":": " ", "!": "",
           "mid": "|", "vert": "|", "lvert": "|", "rvert": "|", "Vert": "‖", "parallel": "‖", "leftarrow": "←",
           "Rightarrow": "⇒", "Leftarrow": "⇐", "leftrightarrow": "↔", "Leftrightarrow": "⇔", "longrightarrow": "⟶",
           "uparrow": "↑", "downarrow": "↓", "rightleftharpoons": "⇌", "therefore": "∴", "because": "∵", "equiv": "≡",
           "sim": "∼", "simeq": "≃", "propto": "∝", "leqslant": "≤", "geqslant": "≥", "ll": "≪", "gg": "≫", "in": "∈",
           "subset": "⊂", "subseteq": "⊆", "cap": "∩", "cup": "∪", "partial": "∂", "nabla": "∇", "sum": "Σ", "int": "∫",
           "prod": "Π", "angle": "∠", "perp": "⊥", "dagger": "†", "ddagger": "‡", "bullet": "•", "star": "*", "ast": "*",
           "ddots": "⋱", "vdots": "⋮", "triangleright": "▹", "triangle": "△", "square": "□", "S": "§", "P": "¶",
           "degree": "°", "textdegree": "°", "epsilon": "ε", "varepsilon": "ε", "zeta": "ζ", "eta": "η", "theta": "θ",
           "vartheta": "θ", "iota": "ι", "kappa": "κ", "lambda": "λ", "Lambda": "Λ", "nu": "ν", "xi": "ξ", "rho": "ρ",
           "tau": "τ", "upsilon": "υ", "phi": "φ", "varphi": "φ", "Phi": "Φ", "chi": "χ", "psi": "ψ", "Psi": "Ψ",
           "omega": "ω", "Omega": "Ω", "Gamma": "Γ", "Theta": "Θ", "Pi": "Π", "lbrace": "{", "rbrace": "}",
           "langle": "⟨", "rangle": "⟩", "backslash": "\\", "colon": ":", "cos": "cos", "sin": "sin", "log": "log",
           "ln": "ln", "over": "/", "big": "", "Big": "", "bigg": "", "Bigg": "", "bigl": "", "bigr": "", "Bigl": "",
           "Bigr": "", "biggl": "", "biggr": "", "Biggl": "", "Biggr": "", "limits": "", "nolimits": "", "textstyle": "",
           "scriptstyle": "", "scriptsize": "", "small": "", "large": "", "Large": "", "tiny": "", "footnotesize": "",
           "normalsize": "", "rm": "", "bf": "", "it": "", "sf": "", "tt": "", "cal": "", "mathstrut": "", "strut": "",
           "hfill": " ", "space": " ", "enspace": " ", "thinspace": " ", "medspace": " ", "noindent": "", "protect": "",
           "nonumber": "", "notag": ""}
# commands that only dress letters: what is inside them stays
_LETRA = (r"mathrm|mathit|mathbf|mathsf|mathtt|mathcal|mathscr|mathfrak|mathbb|mathnormal|boldsymbol|bm|text|textrm|textbf|"
          r"textit|textsf|texttt|textup|textsc|textnormal|emph|mbox|hbox|operatorname|overrightarrow|overleftarrow|vec|"
          r"widehat|widetilde|overline|underline|boxed|textcircled|mathring|overbrace|underbrace|phantom|mathop|mathrel|"
          r"mathbin|mathord")
_ACENTOS = {"ddot": "\u0308", "acute": "\u0301", "grave": "\u0300", "hat": "\u0302", "tilde": "\u0303", "bar": "\u0304",
            "dot": "\u0307"}


def _chavetas(t: str, k: int) -> int:
    """Where the group of braces that opens at ``t[k]`` («{») closes, counting the nested ones; -1 if it never does."""
    n = 0
    for j in range(k, len(t)):
        n += {"{": 1, "}": -1}.get(t[j], 0)
        if n == 0:
            return j
    return -1


def _fracs(t: str) -> str:
    """«\\frac{a}{b}» (also «frac{a}{b}» and «\\frac{a}b») with braces inside its terms, or long terms («frac {1 .° 140
    , 2000}1 , 7525»): a short fraction stays a fraction (drawn up and down), a long one runs on the line, «(a) / (b)».
    MinerU's broken LaTeX (a «=» or a «\\quad» inside a term) gives a false fraction that looks right: it runs on the
    line and leaves the :data:`ESTRAGADA` mark, for review (the short ratios of a book, «a=1 / c=2», stay fractions)."""
    fora, i = [], 0
    for m in re.finditer(r"\\?\bfrac\s*(?=\{)", t):
        if m.start() < i:
            continue
        k = m.end()
        e1 = _chavetas(t, k)
        if e1 < 0:
            continue
        a_ = t[k + 1:e1]
        r = t[e1 + 1:]
        sp = len(r) - len(r.lstrip(" "))
        if r[sp:sp + 1] == "{":
            e2 = _chavetas(t, e1 + 1 + sp)
            if e2 < 0:
                continue
            b_ = t[e1 + 2 + sp:e2]
            fim = e2 + 1
        else:
            m2 = re.match(r"[^\s{}=+\-]+", r[sp:])
            if not m2:
                continue
            b_ = m2.group(0)
            fim = e1 + 1 + sp + m2.end()
        a_, b_ = _fracs(a_), _fracs(b_)                      # a fraction inside another
        if re.search(r"\\q?quad\b|\\\\", a_ + b_) or any("=" in x and (len(re.sub(r"\s", "", x)) > 12 or re.search(r"\^\s*\{\s*1\s*\}", x))
                                                          for x in (a_, b_)):
            fora.append(t[i:m.start()] + "(" + a_ + ") / (" + b_ + ")" + ESTRAGADA)
            i = fim
            continue
        curto = (len(re.sub(r"\\[A-Za-z]+|[\s{}^_]", "", a_ + b_)) <= 14 or
                 ("{" not in a_ + b_ and len(a_) <= 12 and len(b_) <= 12 and r[sp:sp + 1] == "{"))
        par = lambda x: x if re.fullmatch(r"[\w.,:°'\s^{}\\]*", x) and not re.search(r"\s[-+×]\s|\\times|\\cdot", x) else "(" + x + ")"  # noqa: E731
        fora.append(t[i:m.start()] + ("\x01" + a_ + "\x02" + b_ + "\x03" if curto else par(a_) + " / " + par(b_)))
        i = fim
    return "".join(fora) + t[i:]


def _sem_letras(t: str) -> str:
    """The letter commands (\\mathrm and the others) out, when what is inside them has braces of its own
    («\\mathrm{C^{16}H^{12}O^{2}}»), counting them."""
    fora, i = [], 0
    for m in re.finditer(r"\\(?:" + _LETRA + r")\s*\{", t):
        if m.start() < i:
            continue
        k, n = m.end(), 1
        while k < len(t) and n:
            n += {"{": 1, "}": -1}.get(t[k], 0)
            k += 1
        if n:
            continue
        fora.append(t[i:m.start()] + t[m.end():k - 1])
        i = k
    return "".join(fora) + t[i:]


def formula(t: str, linhas: str = "\n") -> str:
    """A LaTeX formula as printed text: names without \\mathrm, signs in Unicode, braces out; fractions,
    superscripts and subscripts are left for :func:`expoentes`, which draws them. MinerU spaces the digits of a
    formula («C ^ {1 2} H ^ {1 0}» is C¹²H¹⁰, «2, 5 0 0» is «2,500», «140 , 2000» is «140,2000»): they are joined.
    Each row of an array goes on its own line (``linhas``; a formula inside running text gives a space), and its
    columns are spaces. An unknown command that looks like a word («\\protoxydado», a word MinerU took for a command)
    stays as the word; layout commands (\\Bigg, \\displaystyle) go.

    A «^{1}» among the digits of a number («6 3 6 6 , ^ {1} 1 9 8») is a misread superscript: the formula is broken,
    it stays as read, with no fraction drawn («636⁶⁄₁ 198» is invented), and the text ends in :data:`ESTRAGADA`, for
    the caller to send the block to review."""
    estragada = bool(re.search(r"\d\s*,?\s*\^\s*\{\s*1\s*\}\s*\d", t))
    t = re.sub(r"(?<!\\)\\\s", " ", t)                                                   # «Touro\ bragancez»: LaTeX's space
    t = re.sub(r"\\text\s*\{\s*\\?\$\s*\}", "\x07", t.replace("\\$", "\x07"))           # the escudo sign stays
    t = re.sub(r"\\(?:begin|end)\s*\{[a-z*]+\}(?:\s*\{[lcr|\s]+\})?", " ", t)          # arrays, cases: what is in them
    t = t.replace("\\\\", "\x08").replace("&", "\x06")                                  # rows and columns
    t = re.sub(r"\\(?:left|right)\s*(?:[.]|\\[{}])", "", t)                              # an array's braces are drawing
    t = t.replace("\\{", "\x04").replace("\\}", "\x05")                                  # the braces that show
    for _ in range(3):                                                                   # nested too (\text{\textbf{…}})
        t = re.sub(r"\\(?:" + _LETRA + r")\s*\{([^{}]*)\}", r"\1", t)
    t = _sem_letras(_sem_letras(t))                                                      # and with braces inside
    # accents; «\dot» never inside «\dots»
    t = re.sub(r"\\(ddot|acute|grave|hat|tilde|bar|dot)(?![A-Za-z])\s*\{?\s*(\w)\s*\}?",
               lambda m: unicodedata.normalize("NFC", m.group(2) + _ACENTOS[m.group(1)]), t)
    t = re.sub(r"\s*([\^_])\s*", r"\1", t)                                               # «C ^ {1 2}»: no spaces
    t = re.sub(r"([\^_])([A-Za-z0-9])", r"\1{\2}", t)                                    # «C^2» as «C^{2}»
    t = _fracs(t)                       # those with braces inside, the long ones, those that lost the bar («frac {360°}B»)
    t = re.sub(r"\\frac\s*\{([^{}]{1,12})\}\s*\{([^{}]{1,12})\}", "\x01\\1\x02\\2\x03", t)
    t = re.sub(r"\\frac\s+(\w)\s*(\w)", "\x01\\1\x02\\2\x03", t)                         # «\frac 2 n», without braces
    t = re.sub(r"\\([A-Za-z]+|[%,;:!])", lambda m: _SINAIS.get(m.group(1), m.group(1)), t)
    for _ in range(4):
        t = re.sub(r"(?<![\^_])\{([^{}]*)\}", r"\1", t)
    for _ in range(6):
        t = re.sub(r"(\d) (\d)", r"\1\2", t)                                             # «1 2» is 12
    t = re.sub(r"(?<=\d) ?, ?(?=\d)", ",", t)                                            # and «140 , 2000» is 140,2000
    t = re.sub(r"([\^_]\{)\s*([^{}]*?)\s*\}", lambda m: m.group(1) + m.group(2).replace(" ", "") + "}", t)
    t = re.sub(r"(?<=[\^_]\{)([^{}]*\}) (?=[A-Z])", r"\1", t)                            # a chemical symbol joins on
    t = re.sub(r"\x01([^\x02]*)\x02([^\x03]*)\x03",
               lambda m: "\x01" + m.group(1).replace(" ", "") + "\x02" + m.group(2).replace(" ", "") + "\x03", t)
    t = re.sub(r"(\d) ?\x07 ?(\d)", "\\1\x07\\2", t)
    if estragada:                                                                        # a broken formula: no fraction drawn
        t = re.sub("\x01([^\x02]*)\x02([^\x03]*)\x03", r"\1/\2", t)
    t = (t.replace("\x01", "\\frac{").replace("\x02", "}{").replace("\x03", "}").replace("\x04", "{")
         .replace("\x05", "}").replace("\x07", "\\$"))
    t = re.sub(r"[ \t]+", " ", t.replace("\x06", " "))
    if estragada:                                    # and without MinerU's spaces inside its numbers («6369 ,¹341», «0 . 99»)
        t = re.sub(r"(?<=\d) ?([.,]) ?(?=[\d¹])", r"\1", re.sub(r"(?<=[\d,]) ?\^\{1\} ?(?=\d)", "¹", t)) + ESTRAGADA
    if linhas == "\n":
        return "\n".join(l.strip() for l in t.split("\x08") if l.strip())
    return re.sub(r"\s*\x08\s*", linhas, t).strip()


def _tirar_marca(c: Any) -> Any:
    if isinstance(c, list):
        return [_tirar_marca(x) for x in c]
    if isinstance(c, dict):
        return dict(c, content=_tirar_marca(c.get("content"))) if "content" in c else c
    return c.replace(ESTRAGADA, "") if isinstance(c, str) else c


def formulas_em_linha(m: dict | None, motivo: str = "a formula read with broken LaTeX", cifrao: bool = False) -> None:
    """Formulas inside running text, to text as the block formulas are, on entry and in every reading: MinerU gives
    them as «equation_inline» pieces of a block, as «<eq>…</eq>» in table cells and, rarely, as «$…$» in the text.
    An array inside running text runs on the line (its rows separated by a space). Block formulas («equation») are
    left for the composer.

    The LaTeX left in running text outside any «$…$» goes too: «\\( … \\)» and arrays pass through the formula, a
    leftover command is the word («Ferro ....\\protoxydado»), a capital taken for a letter with a subscript
    («X_{ERAMPELINUS…}») joins, LaTeX's space is a space, and a backslash between two words («DICOTYLEDON\\planta») a
    space. A block whose formula is broken (:func:`formula`) gets ``rever`` = ``motivo``. With ``cifrao`` (the
    language writes currency with the cifrão, ``[leitura] cifrao``), a «φ» between digits read in a formula is the
    cifrão («95φ000»)."""
    def emlinha(t: str) -> str:
        return formula(t, " ")

    def phi(t: str) -> str:
        return re.sub(r"(?<=\d)\s*[φϕ]\s*(?=\d{3}(?!\d))", "\\$", t) if cifrao else t

    def resto(t: str) -> str:
        t = re.sub(r"\\\((.*?)\\\)", lambda q: emlinha(q.group(1)), t, flags=re.S)
        t = re.sub(r"\\(?:left|begin)\b.*\\end\s*\{array\}(?:\s*\\right\s*[.\\}]?)?\$?",
                   lambda q: emlinha(q.group(0).rstrip("$")), t, flags=re.S)
        t = re.sub(r"\b([A-Z])_\{([A-Z]{4,}[^{}]*)\}", r"\1\2", t)
        t = re.sub(r"(?<!\\)\\\s", " ", t)
        t = re.sub(r"(?<=[A-Za-z])\\(?=[a-z]{4,})", " ", t)
        return re.sub(r"\\([A-Za-z]{2,})", lambda q: _SINAIS.get(q.group(1), "" if re.fullmatch(
            _LETRA + r"|frac|dfrac|tfrac|over|begin|end|left|right", q.group(1)) else q.group(1) if len(q.group(1)) >= 4
            else q.group(0)), t)

    def andar(c: Any) -> Any:
        if isinstance(c, list):
            return [andar(x) for x in c]
        if not isinstance(c, dict):
            return c
        v = c.get("content")
        if isinstance(v, str):
            if c.get("type") == "equation_inline":
                return dict(c, content=phi(emlinha(v)))
            if c.get("type") == "table_body":
                return dict(c, content=phi(re.sub(r"<eq>(.*?)</eq>", lambda q: html.escape(emlinha(html.unescape(q.group(1))), quote=False),
                                                  v, flags=re.S)))
            if "$" in v and re.search(r"[\\^_]", v):
                v = re.sub(r"(?<!\\)\$([^$]*?[\\^_][^$]*?)(?<!\\)\$", lambda q: emlinha(q.group(1)), v)
                c = dict(c, content=v)
            if re.search(r"\\[A-Za-z( ]", v):
                c = dict(c, content=resto(v))
            return c
        return dict(c, content=andar(v)) if v is not None else c

    def marcar(b: dict) -> dict:
        # looked for in the text itself: JSON writes the mark as «\u000e», so it cannot be looked for in a dump
        if ESTRAGADA not in texto(b.get("content", "")):
            return b
        return dict(b, content=_tirar_marca(b.get("content", "")), rever=b.get("rever") or motivo)

    for p in (m or {}).get("pages", []):
        p["blocks"] = [marcar(andar(b)) if b.get("type") != "equation" else b for b in p.get("blocks", [])]


def cifrao_seccao(v: str, tabela: bool = False) -> str:
    """The cifrão read «§» by MinerU («68§600», «2§800, 2§900», «4:000§000»), changed as the «φ» is, only where the
    shape proves an amount: the «§» glued to a digit before (or to a digit and a stray comma, «12,§000») and to exactly
    three digits after, or, with no digit before, in a price column. A section sign of a law or an article («art. 20 §
    4.º», «L. 1 § 41», «§ unico») has spaces and stays. A run of digits with more than one «§» is a table whose columns
    were read glued together («27§76740§61351§531»): where each amount ends is unknown, so the run stays as read. The
    cifrão is written «$», as for the «φ» (a «\\$» would count one letter more and turn a short display line into a
    paragraph), except in a text with LaTeX signs («\\», «^», «_»), where it is «\\$», so that two cifrões are never
    taken for the ends of a «$…$» formula (:func:`formulas_em_linha`). In a table body (``tabela``) a cifrão between
    digits is «$», as MinerU writes a cifrão it reads well there; one with no digit before is always «\\$»."""
    if "§" not in v:
        return v
    cif = "\\$" if not tabela and re.search(r"[\\^_]", v) else "$"

    def troca(m: re.Match) -> str:
        r = m.group(0)
        if r.count("§") > 1:
            return r
        r = re.sub(r"(?<=\d),§(?=\d{3}(?!\d))", lambda _: cif, r)        # «12,§000»: the comma is not on paper
        return re.sub(r"(?<=\d)§(?=\d{3}(?!\d))", lambda _: cif, r)
    v = re.sub(r"[\d.,:§]*\d,?§\d[\d.,:§]*", troca, v)
    # an amount under a thousand réis has no digit before the sign: only in a price column, after dot leaders or at the
    # start of a table cell («1 fogueiro.... §720», «<td>§440 reis»); always «\\$», since a lone «$» with no digit
    # before is taken for LaTeX's and dropped (:func:`expoentes`)
    return re.sub(r"(?:(?<=\.\.)|(?<=\.\. )|(?<=<td>))§(?=\d{3}(?![\d§]))", lambda _: "\\$", v)


def cifrao_seccao_formula(c: list) -> list:
    """The cifrão read «§» as a formula of its own inside the text («3» + «^{§}» + «360 réis», which showed as
    «3<sup>§</sup>360»): an «equation_inline» piece that is only the «§», between a text that ends in a digit and one
    that starts with exactly three, is the cifrão, and becomes text."""
    fora = list(c)
    for i in range(1, len(fora) - 1):
        x, a, d = fora[i], fora[i - 1], fora[i + 1]
        if (isinstance(x, dict) and x.get("type") == "equation_inline"
                and re.fullmatch(r"\s*\^?\s*\{?\s*§\s*\}?\s*", str(x.get("content", "")))
                and isinstance(a, dict) and isinstance(a.get("content"), str) and re.search(r"\d$", a["content"])
                and isinstance(d, dict) and isinstance(d.get("content"), str)
                and re.match(r"\d{3}(?!\d)", d["content"])):
            fora[i] = dict(x, type="text", content="$")
    return fora


def limpar_leitura(m: dict | None, ctx: Any = None) -> None:
    """What MinerU leaves in the text that is not the book's, undone once, on entry, in every reading:

    - HTML entities already escaped («d&#x27;ella»), which the page would escape again and show; table bodies keep
      theirs (they are HTML: :func:`tabela` undoes them cell by cell);
    - LaTeX's line break at the end of a table cell («grumo.\\\\») and its space outside a formula («\\ 294»);
    - a run of dots without end (the model repeating itself, thousands of dots in one cell): a dot leader's length;
    - a word glued to the number after it (:func:`descolado`);
    - a «*» between two letters, a speck («regular*andamento»): a space.

    From the language plugin's profile: the cifrão read «φ» or «§» between digits (``[leitura] cifrao``,
    :func:`cifrao_seccao`); the unit abbreviations that take the dot read as a hyphen (``unidades``,
    :func:`abreviaturas`); the abbreviations whose ordinal sign is read as «*», with what they become
    (``ordinal_lido_asterisco``, a table: in ``pt``, ``Cast = ".º-"``, so «Cast.*-Branco» is «Cast.º-Branco»)."""
    cifrao = bool(opcao(ctx, "leitura.cifrao", False))
    unidades = list(opcao(ctx, "leitura.unidades", []))
    sem_ponto = list(opcao(ctx, "leitura.unidades_sem_ponto", []))
    ordinais = [(re.compile(r"(?<=\b" + re.escape(o) + r")\. ?-?\* ?-? ?(?=[A-ZÀ-Ý])"), str(fica))
                for o, fica in dict(opcao(ctx, "leitura.ordinal_lido_asterisco", {}) or {}).items()]
    tem_unidade = re.compile(r"\b(?:" + "|".join(re.escape(u) for u in unidades) + r")(?:-|\s+\d)") if unidades else None

    def andar(c: Any) -> Any:
        if isinstance(c, list):
            return [andar(x) for x in (cifrao_seccao_formula(c) if cifrao else c)]
        if not isinstance(c, dict):
            return c
        v = c.get("content")
        if isinstance(v, str):
            if cifrao and ("φ" in v or "ϕ" in v):
                v = re.sub(r"(?<=\d)[φϕ](?=\d{3}(?!\d))", "$", v)
            if cifrao and "§" in v:
                v = cifrao_seccao(v, tabela=c.get("type") == "table_body")
            if c.get("type") == "table_body" and re.search(r"\\+\s*</t[dh]>", v):
                v = re.sub(r"\s*\\+(?=\s*</t[dh]>)", "", v)
            if "\\ " in v and "\\begin" not in v:
                v = re.sub(r"(?<!\\)\\ (?=\S)", " ", v)
            if re.search(r"(?:[.·…][ \t]*){40}", v):
                v = re.sub(r"(?:[.·…][ \t]*){40,}", lambda q: re.match(r"(?:[.·…][ \t]*){12}", q.group(0)).group(0).rstrip() + " ", v)
            if tem_unidade is not None and tem_unidade.search(v):
                v = abreviaturas(v, unidades, sem_ponto)
            if re.search(r"[a-zà-ÿ]{2}\.?\d{2}", v):
                v = descolado(v)
            if "*" in v:
                for o, fica in ordinais:
                    v = o.sub(fica.replace("\\", "\\\\"), v)
                v = re.sub(r"(?<=[A-Za-zÀ-ÿ])\*(?=[A-Za-zà-ÿ])", " ", v)
            if c.get("type") != "table_body" and "&" in v:
                v = html.unescape(v)
            return dict(c, content=v) if v != c["content"] else c
        return dict(c, content=andar(v)) if v is not None else c

    for p in (m or {}).get("pages", []):
        p["blocks"] = [andar(b) for b in p.get("blocks", [])]


# --- bold and italics ---------------------------------------------------------------------------------------------
# The tags of the page (the note marks, the superscripts) are moved out of the way while the «*» and «**» are looked
# for, as characters of the private use area from _ETQ0; then bold and italics close before each tag and open again
# after it, so they never cross it and the HTML stays well formed («<em>…</em><mark><em>a nota; que</em></mark>»).
_ETQ0 = 0xE100
_ABRE = r"[0-9A-Za-zÀ-ÿ«\"(\ue100-\uefff-]|&quot;|&#x27;"
_NEGRITO = re.compile(r"\*\*(?=" + _ABRE + r"|\*(?:" + _ABRE + r"))((?:[^*<>\n]|\*(?!\*)[^*<>\n]+\*(?!\*))+?)\*\*")
_TRIPLO = re.compile(r"\*\*\*((?:" + _ABRE + r")[^*<>\n]*?)\*\*\*")


def enfase(h: str, italico: bool = False, it: tuple[str, str] = ("<em>", "</em>")) -> str:
    """«**this**» in bold, from MinerU's marking or from an emenda (``negritos.json``), and, with ``italico`` (in
    emendas, where the reader does not mark italics), «*this*» in italics (``it``: the tags). Bold only when it opens
    on a letter, a digit, a quotation mark (also escaped, ``&quot;``), a bracket, a dash or a tag: the «(**)» and
    «(***)» note calls of some old books are not bold. Italics inside the bold («**a *Fragaria* b**») stay for the
    italics after it; «***this***» is bold and italic. Both go over the tags of the page without crossing them."""
    partes = re.split(r"(<[^>]+>)", h)
    etq: list[str] = []
    s_: list[str] = []
    for pt in partes:
        if pt.startswith("<"):
            s_.append(chr(_ETQ0 + len(etq)))
            etq.append(pt)
        else:
            s_.append(pt)
    s = "".join(s_)
    s = _TRIPLO.sub("\ue001\ue003\\1\ue004\ue002", s)
    s = _NEGRITO.sub("\ue001\\1\ue002", s)
    if italico:
        s = re.sub(r"\*([^*<>]+)\*", "\ue003\\1\ue004", s)
    abre = {"\ue001": ("<strong>", "</strong>"), "\ue003": it}
    fecha = {"\ue002": "\ue001", "\ue004": "\ue003"}
    fora: list[str] = []
    pilha: list[str] = []
    for ch in s:
        if ch in abre:
            pilha.append(ch)
            fora.append(abre[ch][0])
        elif ch in fecha:
            if fecha[ch] in pilha:          # close what opened, and open again what was over it
                k = pilha.index(fecha[ch])
                por_cima = pilha[k + 1:]
                fora += [abre[x][1] for x in reversed(pilha[k:])] + [abre[x][0] for x in por_cima]
                pilha = pilha[:k] + por_cima
        elif _ETQ0 <= ord(ch) < _ETQ0 + len(etq):
            fora += [abre[x][1] for x in reversed(pilha)] + [etq[ord(ch) - _ETQ0]] + [abre[x][0] for x in pilha]
        else:
            fora.append(ch)
    fora += [abre[x][1] for x in reversed(pilha)]
    h = "".join(fora)
    for a, f in (("<strong>", "</strong>"), it):
        h = h.replace(a + f, "")
    return h


def negrito(h: str) -> str:
    """«**this**» in bold (:func:`enfase` without italics)."""
    return enfase(h)


# --- tables -------------------------------------------------------------------------------------------------------
def tabela(h: str) -> str:
    """A table read by MinerU, as safe HTML: only table tags pass, with colspan, rowspan and a cell's alignment, and
    the line break (an emenda's «primeira linha<br>segunda linha»); the cell text is escaped, after undoing the
    entities MinerU already wrote, also twice («&amp;gt;»), or «&gt;» would show."""
    fora = []
    for parte in re.split(r"(<[^>]+>)", h):
        m = re.fullmatch(r"<\s*(/?)\s*(table|thead|tbody|tr|td|th|br)\b\s*/?([^>]*)>", parte, re.I)
        if m:
            attrs = " ".join([f'{a}="{int(v)}"' for a, v in re.findall(r"(colspan|rowspan)\s*=\s*[\"']?(\d+)", m.group(3), re.I)]
                             + [f'align="{v.lower()}"' for v in re.findall(r"align\s*=\s*[\"']?(left|center|right)", m.group(3), re.I)])
            fora.append(f"<{m.group(1)}{m.group(2).lower()}{(' ' + attrs) if attrs and not m.group(1) else ''}>")
        elif parte.startswith("<"):
            continue
        else:
            u = html.unescape(parte)
            u = html.unescape(u) if re.search(r"&(#x?[0-9a-fA-F]+|[a-z]+);", u) else u
            fora.append(expoentes(html.escape(u)))
    return "".join(fora)


_SOBE = str.maketrans("0123456789+-()", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁽⁾")


def legivel(q: str, ordinais: dict[str, str] | None = None) -> str:
    """LaTeX quoted in plain text (an emenda's reason that cites what MinerU read: «2.^{a}», «\\$38\\$08»), as it reads:
    a superscript in superscript letters, the cifrão without its backslash, the commands out. ``ordinais``: the
    letters in superscript the language writes as signs of their own (``[leitura] ordinais_em_expoente``: in ``pt``,
    «^{a}» is «ª» and «^{o}» is «º»)."""
    if not re.search(r"\\|\^\{|_\{", q):
        return q
    q = q.replace("\\$", "$")
    if ordinais:
        q = re.sub(r"\^\{\s*(" + "|".join(re.escape(k) for k in ordinais) + r")\s*\}", lambda m: ordinais[m.group(1)], q)
    q = re.sub(r"\^\{([0-9+\-() ]{1,8})\}", lambda m: m.group(1).replace(" ", "").translate(_SOBE), q)
    q = re.sub(r"\^\{\\?circ\}|\^\\circ", "°", q)
    for _ in range(3):
        q = re.sub(r"[\^_]\{([^{}]*)\}", r"\1", q)
    for _ in range(2):
        q = re.sub(r"\\[A-Za-z]+\s*\{([^{}]*)\}", r"\1", q)
    return re.sub(r"\\(?:[A-Za-z]+|[,;:! ])", "", q)
