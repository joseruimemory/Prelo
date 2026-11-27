"""Notes: kept in the book's ``notas.json``, each anchored on a phrase of one page. They never change the text,
except a reading correction («substituir»), which says so.

    {"pagina": 78, "ancora": "Philodendron pertusum", "tipo": "ciencia", "texto": "…", "fontes": [[name, url]],
     "assinatura": "…", "data": "…", "estado": "por rever"}

Types: «autor» (the editor's own), «ciencia» (scientific update), «edicao» (editorial, [sic]), «correccao» (reading
correction), «ligacao» (a link to another book on the shelf)."""
from __future__ import annotations

import html
import re

from .contexto import Contexto
from .texto import expoentes


def tipos(ctx: Contexto) -> dict[str, str]:
    autor = ctx.opcao("notas.autor", "")
    t = dict(ctx.opcao("interface.tipos_de_nota", {}))
    if autor and "autor" in t:
        t["autor"] = t.get("autor_de", "{autor}").format(autor=autor) if "autor_de" in t else t["autor"]
    return t


def com_notas(t: str, n: int, usadas: set[int], ctx: Contexto) -> str:
    """The text of a block as HTML, with the anchors of the page's notes marked."""
    partes: list[tuple[str, int | None]] = [(t, None)]
    for k, nota in enumerate(ctx.notas):
        if nota["pagina"] != n or k in usadas:
            continue
        novas: list[tuple[str, int | None]] = []
        for pedaco, marca in partes:
            if marca is None and nota["ancora"] in pedaco and k not in usadas:
                a, b = pedaco.split(nota["ancora"], 1)
                novas += [(a, None), (nota.get("substituir", nota["ancora"]), k), (b, None)]
                usadas.add(k)
            else:
                novas.append((pedaco, marca))
        partes = novas
    return expoentes("".join(html.escape(p) if m is None else
                             f'<mark class="ancora {ctx.notas[m]["tipo"]}" data-nota="{m}">{html.escape(p)}</mark>'
                             for p, m in partes))


def cartao(k: int, ctx: Contexto) -> str:
    nota = ctx.notas[k]
    # links inside the library (starting with «/») open in the same tab; outside ones in a new one
    fontes = "".join(f'<a href="{html.escape(u)}">{html.escape(nm)}</a>' if u.startswith("/") else
                     f'<a href="{html.escape(u)}" target="_blank" rel="noopener">{html.escape(nm)}</a>'
                     for nm, u in nota.get("fontes", []))
    estado = f' · <span class="estado">{html.escape(nota["estado"])}</span>' if nota.get("estado") else ""
    return (f'<aside class="nota {nota["tipo"]}" id="nota-{k}"><b>{tipos(ctx)[nota["tipo"]]}</b>'
            '<p>' + re.sub(r"\*([^*]+)\*", r"<em>\1</em>", html.escape(nota["texto"])) + '</p>'
            + (f'<p class="fontes">{fontes}</p>' if fontes else "")
            + f'<small>{html.escape(nota.get("assinatura", ""))}, {html.escape(nota.get("data", ""))}{estado}</small></aside>')


def notas_na_tabela(h: str, n: int, usadas: set[int], ctx: Contexto) -> str:
    """The anchors of the page's notes inside a table (a «[sic]» on a misprint in a cell): looked for in the text of
    the cells, already HTML, and marked the first time they appear."""
    for k, nota in enumerate(ctx.notas):
        if nota["pagina"] != n or k in usadas:
            continue
        alvo = html.escape(nota["ancora"])
        partes = re.split(r"(<[^>]+>)", h)
        for j, pt in enumerate(partes):
            if not pt.startswith("<") and alvo in pt:
                partes[j] = pt.replace(alvo, f'<mark class="ancora {nota["tipo"]}" data-nota="{k}">'
                                       f'{html.escape(nota.get("substituir", nota["ancora"]))}</mark>', 1)
                usadas.add(k)
                break
        h = "".join(partes)
    return h
