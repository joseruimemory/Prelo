"""The cifrão read as a comma. The printed cifrão of the réis and the escudos («15$000», with one or two strokes) is
what MinerU's vision model reads worst: as «,5», as «,», or as «,5» with a digit less («15$000» comes out «15,5000»
or «15,500», «12$500» comes out «12,500»). It is not guessed: a number is changed only when Apple Vision, reading
the same block, gives the same number with a sign that is not a comma where the cifrão is («15$000», «155000»,
«70,$000», «128500», «5·500») and the three digits of the réis are the same as MinerU's, one by one. The «,5ddd»
that Vision does not confirm stay as read, and so do the three-digit ones where Vision saw a cifrão with other
digits; their block goes to review, and every case is listed in ``revisao/cifroes.json``.

Only for a language plugin that says its books write money with the cifrão (``[leitura] cifrao = true``)."""
from __future__ import annotations

import re
from typing import Any, Callable

from .texto import texto


def _subseq(a: str, b: str) -> bool:
    it = iter(b)
    return all(c in it for c in a)


CIF = re.compile(r"(?<![\d,.:$\w])(\d{1,3}(?::\d{3})*),(5\d{3}|\d{3}|5\d{2})(?![\d,])")
# not «,5»: Vision reading the same as MinerU proves nothing
SINAL = r"(\$|S|§|฿|·|,\$|\$,|,·|[58]|,3|3|,8)"
FORTES = ("$", "S", "§", "฿", ",$", "$,", "8", "5", "·")


def sem_cifrao(blocos: list[dict], n: int, linhas_de: Callable[[list[float]], list[dict]], ctx: Any) -> list[dict]:
    """The cifrões of page ``n`` read as commas, changed where Apple Vision proves them (``linhas_de(bbox)``: its lines
    in that box of the page) and left for review where it does not (see the module)."""
    if not ctx.opcao("leitura.cifrao", False):
        return blocos
    fora = []
    for b in blocos:
        if b.get("emenda") or b.get("conferido") or b.get("type") in ("image", "duvida") or not CIF.search(texto(b.get("content", ""))):
            fora.append(b)
            continue
        tx = texto(b.get("content", ""))
        forte = [m for m in CIF.finditer(tx) if len(m.group(2)) == 4]
        vl = linhas_de(b["bbox"])
        # «(78$640),» is 78$640
        vt = [re.sub(r"^[^\d]+|[^\d]+$", "", x) for l in sorted(vl, key=lambda l: (l["bbox"][1], l["bbox"][0])) for x in l["t"].split()]
        vt = [x for x in vt if re.match(r"\d", x)]
        sinal_cifrao = any(re.search(r"\d(\$|฿|§)\d", x) for x in vt)
        if not forte and not sinal_cifrao:
            fora.append(b)
            continue
        usados: set[int] = set()
        duv: list[str] = []

        def troca(m: re.Match) -> str:
            N, cauda = m.group(1), m.group(2)
            fraca = len(cauda) == 3
            cands = []
            for k_, x in enumerate(vt):
                if k_ in usados or not x.startswith(N):
                    continue
                r_ = re.fullmatch(SINAL + r"(\d{3})", x[len(N):])
                if not r_:
                    continue
                g, ddd = r_.groups()
                if fraca and g not in FORTES:
                    continue
                if cauda in (ddd, "5" + ddd):       # the digits the same, one by one
                    cands.append((k_, ddd, x))
            if cands:
                k_, ddd, x = cands[0]
                usados.add(k_)
                ctx.cifroes.append({"pagina": n, "minerU": m.group(0), "vision": x, "fica": f"{N}${ddd}"})
                return f"{N}${ddd}"

            def quase(x: str) -> bool:      # Vision saw a cifrão in the same number, with a digit changed or one more
                r2 = re.fullmatch(SINAL + r"(\d{3})", x[len(N):]) if x.startswith(N) else None
                return bool(r2) and r2.group(1) in FORTES and _subseq(cauda, "5" + r2.group(2))

            qs = [x for k_, x in enumerate(vt) if k_ not in usados and quase(x)] if fraca else []
            outro = qs[0] if qs and len({x[-3:] for x in qs}) == 1 else None
            if not fraca or outro:
                duv.append(m.group(0))
                ctx.cifroes.append({"pagina": n, "minerU": m.group(0), "vision": outro, "fica": None})
            return m.group(0)

        def andar(c: Any) -> Any:
            if isinstance(c, list):
                return [andar(x) for x in c]
            if not isinstance(c, dict):
                return c
            v = c.get("content")
            if isinstance(v, str):
                if c.get("type") == "table_body":
                    return dict(c, content="".join(pt if pt.startswith("<") else CIF.sub(troca, pt) for pt in re.split(r"(<[^>]+>)", v)))
                return dict(c, content=CIF.sub(troca, v))
            return dict(c, content=andar(v)) if v is not None else c

        b2 = dict(b, content=andar(b.get("content", "")))
        if duv:
            b2["rever"] = b2.get("rever") or ctx.texto_ui("revisao.cifrao", lista=", ".join(duv[:4]))
        fora.append(b2)
    return fora
