"""Text utilities shared by every stage: the text of a MinerU block, end-of-line hyphens, LaTeX left by the
vision model (superscripts, fractions, formulas), and tables.

Nothing here depends on a period or a language; the word key used to align two readings lives in the language
plugins (hook ``chave_palavra``)."""
from __future__ import annotations

import html
import re
import unicodedata
from typing import Any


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


def sem_hifen(t: str) -> str:
    """Joins a word broken at the end of a line. A real hyphen («estende-se») has nothing between the hyphen and
    the next word; the line-end one is followed by a space or a line break."""
    return re.sub(r"(\w)-\s+(\w)", r"\1\2", t)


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
    t = re.sub(r"\\frac\{([^{}]{1,12})\}\{([^{}]{1,12})\}", r"<sup>\1</sup>⁄<sub>\2</sub>", t)
    # fractions read as a superscript: the fraction bar taken for a 1 («2^{13}» is 2/3) and «0^{1}0» (per cent)
    t = re.sub(r"(\d)\^\{1\}(\d)", r"<sup>\1</sup>⁄<sub>\2</sub>", t)
    t = re.sub(r"(\d)\^\{1?(\d)\}", r"<sup>\1</sup>⁄<sub>\2</sub>", t)
    t = re.sub(r"\^\{([^{}<]{1,8})\}", r"<sup>\1</sup>", t)
    t = re.sub(r"_\{([^{}<]{1,8})\}", r"<sub>\1</sub>", t)
    # the escudo and réis sign stays («12.000$00»): MinerU writes it «\$» in running text and «$» between digits in
    # tables; every other «$» is LaTeX and goes. The printed sign with two strokes, which MinerU reads «\$\$»
    # («1.095:000$$000»), is one sign.
    t = re.sub(r"\\\$\s*\\\$", r"\\$", t)
    t = re.sub(r"(?<=\d)\$(?=\d)", "\x00", t.replace("\\$", "\x00"))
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


def formula(t: str, linhas: str = "\n") -> str:
    """A LaTeX formula as printed text: names without \\mathrm, signs in Unicode, braces out; fractions,
    superscripts and subscripts are left for :func:`expoentes`, which draws them. MinerU spaces the digits of a
    formula («C ^ {1 2} H ^ {1 0}» is C¹²H¹⁰, «2, 5 0 0» is «2, 500»): they are joined. Each row of an array goes on
    its own line (``linhas``; a formula inside running text gives a space), and its columns are spaces. An unknown
    command that looks like a word («\\protoxydado», a word MinerU took for a command) stays as the word; layout
    commands (\\Bigg, \\displaystyle) go."""
    t = re.sub(r"\\text\s*\{\s*\\?\$\s*\}", "\x07", t.replace("\\$", "\x07"))           # the escudo sign stays
    t = re.sub(r"\\(?:begin|end)\s*\{[a-z*]+\}(?:\s*\{[lcr|\s]+\})?", " ", t)          # arrays, cases: what is in them
    t = t.replace("\\\\", "\x08").replace("&", "\x06")                                  # rows and columns
    t = re.sub(r"\\(?:left|right)\s*(?:[.]|\\[{}])", "", t)                              # an array's braces are drawing
    t = t.replace("\\{", "\x04").replace("\\}", "\x05")                                  # the braces that show
    for _ in range(3):                                                                   # nested too (\text{\textbf{…}})
        t = re.sub(r"\\(?:" + _LETRA + r")\s*\{([^{}]*)\}", r"\1", t)
    # accents; «\dot» never inside «\dots»
    t = re.sub(r"\\(ddot|acute|grave|hat|tilde|bar|dot)(?![A-Za-z])\s*\{?\s*(\w)\s*\}?",
               lambda m: unicodedata.normalize("NFC", m.group(2) + _ACENTOS[m.group(1)]), t)
    t = re.sub(r"\s*([\^_])\s*", r"\1", t)                                               # «C ^ {1 2}»: no spaces
    t = re.sub(r"([\^_])([A-Za-z0-9])", r"\1{\2}", t)                                    # «C^2» as «C^{2}»
    t = re.sub(r"\\frac\s*\{([^{}]{1,12})\}\s*\{([^{}]{1,12})\}", "\x01\\1\x02\\2\x03", t)
    t = re.sub(r"\\frac\s+(\w)\s*(\w)", "\x01\\1\x02\\2\x03", t)                         # «\frac 2 n», without braces
    t = re.sub(r"\\([A-Za-z]+|[%,;:!])", lambda m: _SINAIS.get(m.group(1), m.group(1)), t)
    for _ in range(4):
        t = re.sub(r"(?<![\^_])\{([^{}]*)\}", r"\1", t)
    for _ in range(6):
        t = re.sub(r"(\d) (\d)", r"\1\2", t)                                             # «1 2» is 12
    t = re.sub(r"([\^_]\{)\s*([^{}]*?)\s*\}", lambda m: m.group(1) + m.group(2).replace(" ", "") + "}", t)
    t = re.sub(r"(?<=[\^_]\{)([^{}]*\}) (?=[A-Z])", r"\1", t)                            # a chemical symbol joins on
    t = re.sub(r"\x01([^\x02]*)\x02([^\x03]*)\x03",
               lambda m: "\x01" + m.group(1).replace(" ", "") + "\x02" + m.group(2).replace(" ", "") + "\x03", t)
    t = re.sub(r"(\d) ?\x07 ?(\d)", "\\1\x07\\2", t)
    t = (t.replace("\x01", "\\frac{").replace("\x02", "}{").replace("\x03", "}").replace("\x04", "{")
         .replace("\x05", "}").replace("\x07", "\\$"))
    t = re.sub(r"[ \t]+", " ", t.replace("\x06", " "))
    if linhas == "\n":
        return "\n".join(l.strip() for l in t.split("\x08") if l.strip())
    return re.sub(r"\s*\x08\s*", linhas, t).strip()


def formulas_em_linha(m: dict | None) -> None:
    """Formulas inside running text, to text as the block formulas are, on entry and in every reading: MinerU gives
    them as «equation_inline» pieces of a block, as «<eq>…</eq>» in table cells and, rarely, as «$…$» in the text.
    An array inside running text runs on the line (its rows separated by a space). Block formulas («equation») are
    left for the composer."""
    def emlinha(t: str) -> str:
        return formula(t, " ")

    def andar(c: Any) -> Any:
        if isinstance(c, list):
            return [andar(x) for x in c]
        if not isinstance(c, dict):
            return c
        v = c.get("content")
        if isinstance(v, str):
            if c.get("type") == "equation_inline":
                return dict(c, content=emlinha(v))
            if c.get("type") == "table_body":
                return dict(c, content=re.sub(r"<eq>(.*?)</eq>", lambda q: html.escape(emlinha(html.unescape(q.group(1))), quote=False),
                                              v, flags=re.S))
            if "$" in v and re.search(r"[\\^_]", v):
                return dict(c, content=re.sub(r"(?<!\\)\$([^$]*?[\\^_][^$]*?)(?<!\\)\$", lambda q: emlinha(q.group(1)), v))
            return c
        return dict(c, content=andar(v)) if v is not None else c

    for p in (m or {}).get("pages", []):
        p["blocks"] = [andar(b) if b.get("type") != "equation" else b for b in p.get("blocks", [])]


_ABRE = r"[0-9A-Za-zÀ-ÿ«\"'(]|&quot;|&#x27;"
_NEGRITO = re.compile(r"\*\*(?=" + _ABRE + r"|\*(?:" + _ABRE + r"))((?:[^*<>\n]|\*(?!\*)[^*<>\n]+\*(?!\*))+?)\*\*")


def negrito(h: str) -> str:
    """«**this**» in bold, from MinerU's marking or from an emenda (``negritos.json``). Only when it opens on a letter,
    a digit, a quotation mark (also escaped, ``&quot;``) or a bracket: the «(**)» and «(***)» note calls of some old
    books are not bold. Italics inside the bold («**a *Fragaria* b**») stay, for the emenda's italics after it."""
    return _NEGRITO.sub(r"<strong>\1</strong>", h)


def tabela(h: str) -> str:
    """A table read by MinerU, as safe HTML: only table tags pass, with colspan and rowspan; the cell text is
    escaped (after undoing the entities MinerU already wrote, or «&gt;» would show)."""
    fora = []
    for parte in re.split(r"(<[^>]+>)", h):
        m = re.fullmatch(r"<\s*(/?)\s*(table|thead|tbody|tr|td|th)\b([^>]*)>", parte, re.I)
        if m:
            attrs = " ".join(f'{a}="{int(v)}"' for a, v in
                             re.findall(r"(colspan|rowspan)\s*=\s*[\"']?(\d+)", m.group(3), re.I))
            fora.append(f"<{m.group(1)}{m.group(2).lower()}{(' ' + attrs) if attrs and not m.group(1) else ''}>")
        elif parte.startswith("<"):
            continue
        else:
            fora.append(expoentes(html.escape(html.unescape(parte))))
    return "".join(fora)
