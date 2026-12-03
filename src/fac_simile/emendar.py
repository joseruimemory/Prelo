"""Help with a book's emendas (``emendas.json``): each one names the page and the block of the vision reading it
replaces, and says why. The emendas stay with the book, never in a plugin.

    {"pagina": 13, "bloco": 4, "texto": "…", "porque": "…"}               replace the text of a block
    {"pagina": 14, "bloco": 3, "linhas": ["…", "…"], "porque": "…"}        a contents list, line by line
    {"pagina": 17, "bloco": 2, "tabela": "<table>…</table>", "porque": "…"} a table
    {"pagina": 3, "bloco": 0, "apagar": true, "porque": "…"}               a block that is not the book's
    {"pagina": 7, "caixa": [x0, y0, x1, y1], "texto": "…", "tipo": "text", "porque": "…"}   a block the reader missed
    {"pagina": 7, "caixa": […], "tipo": "pontos", "passo": 0.012, "porque": "…"}       a printed line of dots, its step
    {"pagina": 9, "bloco": 2, "legenda": 1, "texto": "…", "porque": "…"}    the caption (piece 1) of an engraving or table
    {"pagina": 5, "bloco": 1, "texto": "…", "tipo": "text", "porque": "…"} the text, and the block's type changed
    {"pagina": 6, "bloco": 2, "conferido": true, "porque": "…"}            checked on the scan: kept as read, and the
                                                                          hallucination guard leaves it alone
    {"pagina": 2, "bloco": 7, "texto": "…", "corrido": true, "porque": "…"} a paragraph, however short (not a display line)
    {"pagina": 2, "bloco": 7, "texto": "…", "caixa": [x0, y0, x1, y1], "porque": "…"} the text, in another box

A title or subtitle emended with line breaks («…\\n…») keeps them, as on paper, and its letter shrinks to fit.

In ``texto``, ``*this*`` is italic and ``**this**`` bold; in a contents list, an empty line is a space."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from . import Erro
from . import livro as _livro
from .texto import texto


def _mj(lv):
    f = lv.leitura("visao")
    if not f:
        raise Erro("no reading of this book yet: run «prelo ler» first")
    return json.loads(f.read_text(encoding="utf-8"))


def blocos(pasta: Path, a) -> None:
    """Lists the blocks of one page of the vision reading, with their numbers, types and boxes."""
    lv = _livro.abrir(pasta)
    mj = _mj(lv)
    n = a.pagina or 1
    p = next((q for q in mj["pages"] if q["page_idx"] == n - 1), None)
    if p is None:
        raise Erro(f"the reading has no page {n}")
    for i, b in enumerate(p.get("blocks", [])):
        bb = ", ".join(f"{v:.3f}" for v in b.get("bbox", []))
        print(f"[{i}] {b['type']:16} [{bb}]  {texto(b.get('content', ''))[:100]!r}")


def verificar(pasta: Path, a) -> None:
    """Checks every emenda: the page and block exist, there is a reason, and the kind is known."""
    lv = _livro.abrir(pasta)
    mj = _mj(lv)
    f = lv.dados_do_livro("emendas.json")
    em = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    paginas = {q["page_idx"] + 1: q for q in mj["pages"]}
    erros = 0
    for k, e in enumerate(em):
        quem = f"emenda {k} (p. {e.get('pagina')})"
        if not e.get("porque"):
            print(f"{quem}: no reason («porque»)"); erros += 1
        if e.get("pagina") not in paginas:
            print(f"{quem}: no such page"); erros += 1; continue
        if "bloco" in e:
            if e["bloco"] >= len(paginas[e["pagina"]].get("blocks", [])):
                print(f"{quem}: no block {e['bloco']}"); erros += 1
            if not any(x in e for x in ("texto", "linhas", "tabela", "apagar", "conferido")):
                print(f"{quem}: says neither texto, linhas, tabela, apagar nor conferido"); erros += 1
        elif "caixa" not in e:
            print(f"{quem}: a new block needs a «caixa»"); erros += 1
    print(f"{len(em)} emendas, {erros} problems")
    if erros:
        raise SystemExit(1)


def italicos(pasta: Path, a) -> None:
    """Applies ``italicos.json`` and ``negritos.json`` (the pieces seen in italics or in bold on the scan, page by
    page and block by block) to the emendas: each piece becomes ``*piece*`` or ``**piece**``; bold reaches emended
    tables too (a title inside a table). It can run again: what is already marked is not marked twice.
    ``[{"pagina": n, "bloco": i, "italicos": ["exact piece", …], "ocorrencia": [k, …]}]`` (``"negritos"`` in the
    other file). A caption of an engraving or a table takes an emenda of its own (``"legenda": k``)."""
    lv = _livro.abrir(pasta)
    V = _mj(lv)["pages"]
    fe = lv.dados_do_livro("emendas.json")
    em = json.loads(fe.read_text(encoding="utf-8")) if fe.exists() else []
    por_bloco = {(e["pagina"], e["bloco"]): e for e in em if "bloco" in e and "legenda" not in e}
    POR = {"*": "the italics of the paper, seen on the scan", "**": "the bold of the paper, seen on the scan"}
    feitos, algum = 0, False
    for ficheiro, chave, m in (("italicos.json", "italicos", "*"), ("negritos.json", "negritos", "**")):
        fi = lv.dados_do_livro(ficheiro)
        if not fi.exists():
            continue
        algum = True
        for it in json.loads(fi.read_text(encoding="utf-8")):
            n, i = it["pagina"], it["bloco"]
            e = por_bloco.get((n, i))
            if e and (e.get("apagar") or "linhas" in e or ("tabela" in e and m == "*")):
                continue
            if not e and V[n - 1]["blocks"][i].get("type") in ("table", "image", "equation"):
                print("not a text block (use a caption emenda):", n, i)
                continue
            campo = "tabela" if e and "tabela" in e else "texto"
            t = e[campo] if e else texto(V[n - 1]["blocks"][i].get("content", ""))
            for s, k in zip(it[chave], it.get("ocorrencia") or [None] * len(it[chave])):
                pos = [q.start() for q in re.finditer(re.escape(s), t)]
                if not pos:
                    print("not found:", n, i, s[:40])
                    continue
                p = pos[(k or 1) - 1]
                if t[max(0, p - len(m)):p] == m and t[p + len(s):p + len(s) + len(m)] == m:
                    continue
                t = t[:p] + m + s + m + t[p + len(s):]
                feitos += 1
            if e:
                if t != e[campo]:
                    e[campo] = t
                    e["porque"] = e["porque"] if POR[m] in e["porque"] else e["porque"].rstrip() + "; " + POR[m]
            else:
                e = {"pagina": n, "bloco": i, "texto": t, "porque": POR[m]}
                em.append(e)
                por_bloco[(n, i)] = e
    if not algum:
        raise Erro(f"{lv.pasta} has neither italicos.json nor negritos.json (the pieces seen in italics or bold on the scan)")
    fe.write_text(json.dumps(em, ensure_ascii=False, indent=1), encoding="utf-8")
    print(feitos, "pieces in italics or bold;", len(em), "emendas")


def diferencas(pasta: Path, a) -> None:
    """The words where the two MinerU readings differ only in accents or a hyphen, page by page, for a person to
    decide on the scan (the pt-1930 rule). Written to ``revisao/diferencas.json`` in the book folder."""
    lv = _livro.abrir(pasta)
    fv, fb = lv.leitura("visao"), lv.caminho("leituras.basico", "leituras/mineru-basico/middle_json.json")
    if not fv or not fb or not fb.exists():
        raise Erro("this needs both MinerU readings (visao and basico)")
    sem = lambda w: "".join(c for c in unicodedata.normalize("NFD", w.lower()) if unicodedata.category(c) != "Mn").replace("-", "")  # noqa: E731
    V = {q["page_idx"]: q for q in json.loads(fv.read_text(encoding="utf-8"))["pages"]}
    B = {q["page_idx"]: q for q in json.loads(fb.read_text(encoding="utf-8"))["pages"]}
    fora = []
    import difflib
    for i, pv in sorted(V.items()):
        if a.pagina and i + 1 != a.pagina:
            continue
        tv = re.findall(r"[\w-]+", " ".join(texto(b.get("content", "")) for b in pv.get("blocks", [])))
        tb = re.findall(r"[\w-]+", " ".join(texto(b.get("content", "")) for b in B.get(i, {}).get("blocks", [])))
        for op, a0, a1, b0, b1 in difflib.SequenceMatcher(None, [sem(x) for x in tv], [sem(x) for x in tb], autojunk=False).get_opcodes():
            if op == "equal":
                for x, y in zip(tv[a0:a1], tb[b0:b1]):
                    if x != y and x.lower() != y.lower():
                        fora.append({"pagina": i + 1, "visao": x, "basico": y})
    d = lv.pasta / "revisao"
    d.mkdir(exist_ok=True)
    (d / "diferencas.json").write_text(json.dumps(fora, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(fora)} differences only in accents or hyphens → {d / 'diferencas.json'}")
