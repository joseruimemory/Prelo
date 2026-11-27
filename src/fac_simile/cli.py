"""The command line: ``prelo <command> …`` (``fac-simile`` is the same program). Run ``prelo <command> -h`` for
each one's options.

  novo      make a book folder from scans (a folder of images, a Copista book or export, or a PDF)
  ler       read the book with one or more readers (MinerU vision and pipeline backends, Apple Vision, given text)
  emendar   help with the book's emendas: list a page's blocks, check the emendas, apply italics, list differences
  gerar     choose, emend, compose and write the outputs (facsimile site, searchable PDF, 3D book)
  servir    serve a site folder on 127.0.0.1 to open the 3D book
  banco     the test bench: score every plugin's reference pages (CER/WER)
  plugins   list the plugins found, or show a book's chain
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from . import Erro


def _paginas(s: str | None) -> set[int]:
    fora: set[int] = set()
    for parte in (s or "").replace(" ", "").split(","):
        if not parte:
            continue
        if not re.fullmatch(r"\d+(-\d+)?", parte):
            raise Erro(f"--paginas: «{parte}» is not a page nor a range (e.g. 7,57,70-80)")
        a, _, b = parte.partition("-")
        fora |= set(range(int(a), int(b or a) + 1))
    return fora


def cmd_novo(a) -> None:
    from .entrada import novo
    from .plugins import Cadeia
    Cadeia.de(a.plugin)          # an unknown plugin stops here, before any folder is made
    f = novo(Path(a.pasta), Path(a.origem) if a.origem else None, a.titulo, a.plugin, a.folhas_duplas, a.fonte or "")
    print(f"· manifest: {f}\n  next: prelo ler {a.pasta}")


def cmd_ler(a) -> None:
    """Reads the book with the readings asked (``--leituras``), or those of its manifest (``[leituras] usar``), or
    those its period plugin asks for. Without MinerU, Apple Vision or the given text make the base reading."""
    from . import livro as _livro
    from .leitores import apple_vision, mineru
    from .plugins import Cadeia
    lv = _livro.abrir(a.pasta)
    if not lv.pdf.exists():
        raise Erro(f"{lv.pdf} does not exist (make the book with «prelo novo», or set «pdf» in its manifest)")
    cadeia = Cadeia.de(lv.plugin, extra=[lv.pasta / "plugins"])
    pedidas = a.leituras.split(",") if a.leituras else None
    quais = pedidas or lv.usar or cadeia.opcao("leitura.leituras", ["visao"])
    if a.texto and "texto" not in quais:
        quais = ["texto"] + [q for q in quais if q not in ("visao", "basico")]
    faltou = []
    for q in quais:
        if q == "apple-vision":
            if not apple_vision.disponivel():
                if pedidas:
                    raise Erro("Apple Vision needs macOS with the Swift toolchain (swiftc), or FACSIMILE_VISION")
                faltou.append("Apple Vision (macOS)")
                continue
            print("· Apple Vision", flush=True)
            apple_vision.ler_livro(lv.pdf, lv.cache_vision, lv.pasta / _livro.LEITURAS_SEM_MINERU["apple-vision"],
                                   lambda m: print(m, flush=True))
        elif q == "texto":
            from .leitores import texto
            origem = Path(a.texto) if a.texto else lv.pasta / "texto"
            f = texto.ler(lv.pdf, origem, lv.pasta / _livro.LEITURAS_SEM_MINERU["texto"])
            print(f"· the given text of {origem} → {f.parent}", flush=True)
        elif q in mineru.TIERS:
            if not mineru.comando():
                if pedidas:
                    raise Erro(mineru.SEM_MINERU)
                faltou.append(f"MinerU «{q}»")
                continue
            destino = lv.caminho(f"leituras.{q}", f"leituras/mineru-{q}/middle_json.json").parent
            print(f"· MinerU «{q}» → {destino}", flush=True)
            mineru.ler(lv.pdf, destino, q, a.forcar)
        else:
            raise Erro(f"unknown reading «{q}»: visao, basico, apple-vision or texto")
    if faltou:
        print(f"· not read, the reader is missing: {', '.join(faltou)}", flush=True)
    if not lv.leitura("visao"):
        from .gerar import SEM_LEITURA
        raise Erro(SEM_LEITURA.format(pasta=a.pasta))
    print(f"· read. next: prelo gerar {a.pasta}")


def cmd_emendar(a) -> None:
    from . import emendar
    getattr(emendar, a.accao.replace("-", "_"))(Path(a.pasta), a)


def cmd_gerar(a) -> None:
    from .gerar import SAIDAS, gerar
    saidas = tuple(x for x in a.so.split(",") if x) if a.so else None
    if saidas is not None and (not saidas or set(saidas) - set(SAIDAS)):
        raise Erro(f"--so: the outputs are {', '.join(SAIDAS)} (not «{a.so}»)")
    s = gerar(Path(a.pasta), a.sitio, _paginas(a.paginas), saidas)
    print(f"· open: prelo servir {s.parent.parent}")


def cmd_servir(a) -> None:
    import functools
    import http.server
    raiz = Path(a.sitio).resolve()
    if not raiz.is_dir():
        raise Erro(f"{raiz} is not a site folder (make one with «prelo gerar <book> --sitio {a.sitio}»)")
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(raiz))
    with http.server.ThreadingHTTPServer(("127.0.0.1", a.porta), h) as srv:
        livros = sorted(p.name for p in (raiz / "livros").iterdir()) if (raiz / "livros").exists() else []
        url = f"http://127.0.0.1:{a.porta}"
        visor = (raiz / "visor" / "index.html").exists()
        print(f"· serving {raiz} on {url}/" + (f"visor/" + (f"?livro={livros[0]}" if livros else "") if visor else ""), flush=True)
        for l in livros:
            tem_3d = visor and (raiz / "livros" / l / "livro.json").exists()
            print(f"  {l}: " + (f"{url}/visor/?livro={l}   ·   " if tem_3d else "")
                  + f"facsimile: {url}/livros/{l}/fac-simile/", flush=True)
        if not visor:
            print("  (no 3D book nor shelf here: they need Google Chrome or Chromium when the site is made)", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


def cmd_banco(a) -> None:
    from .banco import correr, registar
    from .plugins import descobrir
    if a.plugins and (fora := set(a.plugins.split(",")) - set(descobrir())):
        raise Erro(f"--plugins: no plugin {', '.join(sorted(fora))} (there are {', '.join(descobrir())})")
    if a.registar:
        registar(a.plugins.split(",") if a.plugins else None)
        print("· recorded the current scores as the reference of every case")
        return
    sys.exit(correr(a.plugins.split(",") if a.plugins else None, a.ler, Path(a.saida) if a.saida else None, a.limiar))


def cmd_plugins(a) -> None:
    from .plugins import Cadeia, carregar, descobrir
    if a.pasta:
        from . import livro as _livro
        lv = _livro.abrir(a.pasta)
        c = Cadeia.de(lv.plugin, extra=[lv.pasta / "plugins"])
        print(" → ".join(f"{p.nome} ({p.tipo})" for p in c.plugins))
        return
    for nome, pasta in descobrir().items():
        p = carregar(pasta)
        print(f"{nome:10} {p.tipo:9} inherits {p.herda or '—':8} {p.perfil.get('descricao', '')[:90]}")


def principal(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="prelo", description="Prelo, an open-source facsimile engine: from scanned pages "
                                 "to a text facsimile in the period spelling, a searchable PDF and a 3D book.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("novo", help="make a book folder from scans")
    p.add_argument("pasta", help="the new book folder")
    p.add_argument("origem", nargs="?", help="a folder of images, a Copista book or export, or a PDF")
    p.add_argument("--titulo")
    p.add_argument("--plugin", default="base", help="the first link of the plugin chain (a collection or a period)")
    p.add_argument("--fonte", help="who digitised it, shown under each scan")
    p.add_argument("--folhas-duplas", action="store_true", help="cut double leaves scanned lying down at the fold")
    p.set_defaults(f=cmd_novo)
    p = sub.add_parser("ler", help="read the book")
    p.add_argument("pasta")
    p.add_argument("--leituras", help="visao, basico (MinerU), apple-vision (macOS), texto (the given text); default: the "
                   "manifest's [leituras] usar, or what the period plugin asks for")
    p.add_argument("--texto", help="a folder with the text of each page (p001.txt, …, one paragraph per line): the reading «texto»")
    p.add_argument("--forcar", action="store_true", help="start even if another MinerU is running")
    p.set_defaults(f=cmd_ler)
    p = sub.add_parser("emendar", help="help with the emendas", formatter_class=argparse.RawDescriptionHelpFormatter,
                       description="Help with a book's emendas (emendas.json; see docs/stages.md, stage 4).\n\n"
                       "  blocos      list the blocks of one page (--pagina) of the base reading, with their numbers,\n"
                       "              types and boxes: what an emenda names\n"
                       "  verificar   check every emenda: the page and block exist, it says why, its kind is known\n"
                       "  italicos    turn italicos.json and negritos.json (pieces seen in italics or bold on the scan)\n"
                       "              into emendas, *italic* and **bold**\n"
                       "  diferencas  list the words where the two MinerU readings differ only in accents or a\n"
                       "              hyphen (revisao/diferencas.json), for a person to decide on the scan")
    p.add_argument("accao", choices=["blocos", "verificar", "italicos", "diferencas"], help="what to do (see above)")
    p.add_argument("pasta")
    p.add_argument("--pagina", type=int)
    p.set_defaults(f=cmd_emendar)
    p = sub.add_parser("gerar", help="write the outputs")
    p.add_argument("pasta")
    p.add_argument("--sitio", help="the site folder (default: <book>/sitio)")
    p.add_argument("--paginas", help="only these pages of the facsimile, e.g. 7,57,70-80 (no PDF nor 3D book unless --so asks)")
    p.add_argument("--so", help="only these outputs: fac-simile,pdf,livro3d")
    p.set_defaults(f=cmd_gerar)
    p = sub.add_parser("servir", help="serve a site folder")
    p.add_argument("sitio")
    p.add_argument("--porta", type=int, default=8799)
    p.set_defaults(f=cmd_servir)
    p = sub.add_parser("banco", help="the test bench")
    p.add_argument("--plugins", help="only these plugins")
    p.add_argument("--ler", action="store_true", help="read the reference pages again with the readers at hand")
    p.add_argument("--saida", help="where to write the report (default: ./banco-resultados/<date>)")
    p.add_argument("--limiar", type=float, default=0.002, help="fail when a CER rises more than this over the recorded one")
    p.add_argument("--registar", action="store_true", help="record the current scores as the reference (after a deliberate change)")
    p.set_defaults(f=cmd_banco)
    p = sub.add_parser("plugins", help="list the plugins")
    p.add_argument("pasta", nargs="?")
    p.set_defaults(f=cmd_plugins)
    a = ap.parse_args(argv)
    try:
        a.f(a)
    except Erro as e:          # a problem the person can fix: its message, without a traceback
        print(f"prelo: {e}", file=sys.stderr)
        sys.exit(2)
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    principal()
