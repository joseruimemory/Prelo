"""The test bench: every plugin ships a handful of reference pages (``<plugin>/referencia/<case>/``), public-domain
material only, with the right text; the bench runs the plugin chain on them and scores the character and word error
rates (CER, WER) against that text, beside the score of each reading alone.

A case folder holds:

    pagina.jpg      the scan (or a crop of it)
    texto.txt       the right text, as printed (one paragraph per line)
    leituras.json   the readings of the same region by the readers, block by block:
                    {"blocos": [{"visao": "…", "basico": "…"}, …], "apple_vision": ["line", …]}
    caso.toml       optional: what the case is, where it comes from, and its licence; ``sintetico = true`` for a
                    set page that is not a scan, ``aviso`` for what its score does not show, ``colunas = 2`` for a page
                    in two columns (Apple Vision's lines are put back in reading order)

Two levels: by default the stored readings are used (seconds, no reader needed, deterministic); with ``--ler`` the
page is read again by the readers at hand (Apple Vision on macOS) and that reading is scored too. The scores are
compared with the recorded ones (``registo.json`` in the case folder); a rise in the CER of the chosen text above the
threshold fails the run, so the bench can guard every change to the core.

``prelo banco`` writes a report to ``banco-resultados/<date-time>/index.html`` and ``resultados.json``."""
from __future__ import annotations

import datetime as _dt
import html
import json
import re
import tomllib
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from .plugins import Cadeia, descobrir


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFC", t)
    t = re.sub(r"-\n(\w)", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def distancia(a: list | str, b: list | str) -> int:
    """Levenshtein distance (insertions, deletions, substitutions), in O(len(a)·len(b)) time and O(len(b)) memory."""
    if len(a) < len(b):
        a, b = b, a
    anterior = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        atual = [i]
        for j, y in enumerate(b, 1):
            atual.append(min(anterior[j] + 1, atual[j - 1] + 1, anterior[j - 1] + (x != y)))
        anterior = atual
    return anterior[-1]


def cer(certo: str, lido: str) -> float:
    c, l = _norm(certo), _norm(lido)
    return distancia(c, l) / max(1, len(c))


def wer(certo: str, lido: str) -> float:
    c, l = _norm(certo).split(), _norm(lido).split()
    return distancia(c, l) / max(1, len(c))


@dataclass
class Caso:
    plugin: str
    nome: str
    pasta: Path

    @property
    def leituras(self) -> dict:
        return json.loads((self.pasta / "leituras.json").read_text(encoding="utf-8"))

    @property
    def texto(self) -> str:
        return (self.pasta / "texto.txt").read_text(encoding="utf-8")

    @property
    def info(self) -> dict:
        f = self.pasta / "caso.toml"
        return tomllib.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def casos(plugins: list[str] | None = None) -> list[Caso]:
    fora = []
    for nome, pasta in sorted(descobrir().items()):
        if plugins and nome not in plugins:
            continue
        ref = pasta / "referencia"
        if ref.is_dir():
            fora += [Caso(nome, c.name, c) for c in sorted(ref.iterdir()) if (c / "texto.txt").exists()]
    return fora


def _ctx_de_ensaio(cadeia: Cadeia, linhas_vision: list[str], segunda: str | None = "basico"):
    """A minimal context for the hooks: the Apple Vision lines of the page as the arbiter, and a review list."""
    return SimpleNamespace(cadeia=cadeia, revisao=[], pagina_atual=1, segunda=segunda,
                           vision={"1": [{"t": l} for l in linhas_vision]},
                           opcao=lambda c, o=None: cadeia.opcao(c, o))


def escolher(caso: Caso, cadeia: Cadeia, linhas_vision: list[str] | None = None) -> tuple[str, list]:
    """The text the chain chooses from the stored readings, block by block (the letter-by-letter reading second)."""
    le = caso.leituras
    ctx = _ctx_de_ensaio(cadeia, linhas_vision if linhas_vision is not None else le.get("apple_vision", []))
    partes = []
    for b in le["blocos"]:
        v, bas = b.get("visao", ""), b.get("basico")
        partes.append(cadeia.chamar("juntar_leituras", bas, v, ctx) if bas is not None else v)
    return "\n".join(partes), ctx.revisao


def escolher_com_vision(caso: Caso, cadeia: Cadeia, linhas_vision: list[str]) -> tuple[str, list]:
    """The text the chain chooses when Apple Vision is the second reading (a book without the letter-by-letter
    one): the whole page at once, as the stored lines have no boxes."""
    ctx = _ctx_de_ensaio(cadeia, linhas_vision, segunda="apple-vision")
    visao = "\n".join(b.get("visao", "") for b in caso.leituras["blocos"])
    return cadeia.chamar("juntar_leituras", "\n".join(linhas_vision), visao, ctx), ctx.revisao


def ler_de_novo(caso: Caso) -> list[str] | None:
    """The case's page read again by Apple Vision (on macOS), its lines in reading order."""
    from .leitores import apple_vision
    img = next((caso.pasta / n for n in ("pagina.jpg", "pagina.png") if (caso.pasta / n).exists()), None)
    if not img or not apple_vision.disponivel():
        return None
    linhas = apple_vision.ler_imagem(img)
    if caso.info.get("colunas", 1) >= 2:
        linhas = apple_vision.por_colunas(linhas)
    return [l["t"] for l in linhas]


def correr(plugins: list[str] | None = None, ler: bool = False, saida: Path | None = None, limiar: float = 0.002) -> int:
    """Runs the bench; returns 0 when nothing got worse, 1 otherwise."""
    resultados, piores = [], []
    for caso in casos(plugins):
        cadeia = Cadeia.de(caso.plugin)
        le = caso.leituras
        certo = caso.texto
        visao = "\n".join(b.get("visao", "") for b in le["blocos"])
        basico = "\n".join(b.get("basico") or "" for b in le["blocos"]) if any(b.get("basico") is not None for b in le["blocos"]) else None
        linhas_av = le.get("apple_vision")
        if ler:
            linhas_av = ler_de_novo(caso) or linhas_av
        escolhido, rev = escolher(caso, cadeia, linhas_av)
        info = caso.info
        r = {"plugin": caso.plugin, "caso": caso.nome, "cadeia": cadeia.nomes, "palavras": len(_norm(certo).split()),
             "sintetico": bool(info.get("sintetico")), "aviso": info.get("aviso", ""),
             "visao": {"cer": cer(certo, visao), "wer": wer(certo, visao)},
             "escolha": {"cer": cer(certo, escolhido), "wer": wer(certo, escolhido)}, "por_rever": len(rev)}
        if basico is not None:
            r["basico"] = {"cer": cer(certo, basico), "wer": wer(certo, basico)}
        if linhas_av:
            av = "\n".join(linhas_av)
            r["apple_vision"] = {"cer": cer(certo, av), "wer": wer(certo, av)}
            com_av, _ = escolher_com_vision(caso, cadeia, linhas_av)
            r["escolha_av"] = {"cer": cer(certo, com_av), "wer": wer(certo, com_av)}
        reg_f = caso.pasta / "registo.json"
        reg = json.loads(reg_f.read_text()) if reg_f.exists() else None
        r["registado"] = reg
        if reg and r["escolha"]["cer"] > reg["cer"] + limiar:
            piores.append(r)
        resultados.append(r)
    saida = saida or Path("banco-resultados") / _dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "resultados.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=1), encoding="utf-8")
    (saida / "index.html").write_text(_relatorio(resultados, piores), encoding="utf-8")
    pct = lambda x: f"{100 * x:5.2f}"  # noqa: E731
    print(f"{'plugin':9} {'case':28} {'kind':9} {'words':>5}  {'CER vision':>10} {'basic':>6} {'AppleV':>6} {'CHOSEN':>7} "
          f"{'WER':>6} {'AV 2nd':>6}  review")
    for r in resultados:
        b = pct(r["basico"]["cer"]) if "basico" in r else "    —"
        av = pct(r["apple_vision"]["cer"]) if "apple_vision" in r else "    —"
        av2 = pct(r["escolha_av"]["cer"]) if "escolha_av" in r else "    —"
        marca = "  WORSE" if r in piores else ""
        tipo = "synthetic" if r["sintetico"] else "scan"
        print(f"{r['plugin']:9} {r['caso']:28} {tipo:9} {r['palavras']:5}  {pct(r['visao']['cer']):>10} {b:>6} {av:>6} "
              f"{pct(r['escolha']['cer']):>7} {pct(r['escolha']['wer']):>6} {av2:>6}  {r['por_rever']:4}{marca}")
    print("  CER in %. CHOSEN: the text the plugin chain chooses (with the letter-by-letter reading as the second one); "
          "AV 2nd: the same with Apple Vision as the second reading, as on a book read without it.")
    for r in resultados:
        if r["aviso"]:
            print(f"  ! {r['plugin']}/{r['caso']}: {r['aviso']}")
    print(f"· report: {saida / 'index.html'}")
    if piores:
        print(f"· {len(piores)} case(s) got worse than recorded (threshold {limiar:.3%})")
    return 1 if piores else 0


def registar(plugins: list[str] | None = None) -> None:
    """Records the current CER of every case as its reference (after a deliberate improvement)."""
    for caso in casos(plugins):
        escolhido, _ = escolher(caso, Cadeia.de(caso.plugin))
        (caso.pasta / "registo.json").write_text(json.dumps({"cer": round(cer(caso.texto, escolhido), 6),
                                                             "wer": round(wer(caso.texto, escolhido), 6)}) + "\n")


def _relatorio(resultados: list[dict], piores: list[dict]) -> str:
    pct = lambda x: f"{100 * x:.2f} %"  # noqa: E731
    linhas = []
    for k, r in enumerate(resultados, 1):
        cel = lambda q: f"<td>{pct(r[q]['cer'])}<br><small>{pct(r[q]['wer'])}</small></td>" if q in r else "<td>—</td>"  # noqa: E731
        linhas.append(f"<tr{' class=pior' if r in piores else ''}><td>{k}</td><td>{html.escape(r['plugin'])}</td><td>{html.escape(r['caso'])}</td>"
                      f"<td>{'synthetic' if r.get('sintetico') else 'scan'}</td>"
                      f"<td>{r['palavras']}</td>{cel('visao')}{cel('basico')}{cel('apple_vision')}{cel('escolha')}{cel('escolha_av')}<td>{r['por_rever']}</td></tr>")
    avisos = "".join(f"<li><b>{html.escape(r['plugin'])}/{html.escape(r['caso'])}</b>: {html.escape(r['aviso'])}</li>"
                     for r in resultados if r.get("aviso"))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Prelo bench</title>
<style>body{{font:14px/1.5 -apple-system,system-ui,sans-serif;margin:32px;color:#2a2118;background:#f4ecd8}}
table{{border-collapse:collapse}}td,th{{padding:6px 12px;border-bottom:1px solid #d3cfc4;text-align:right}}
td:nth-child(2),td:nth-child(3),th{{text-align:left}}small{{color:#6b6357}}tr.pior td{{color:#a2522f;font-weight:600}}</style></head>
<body><h1>Prelo — test bench</h1><p>{_dt.datetime.now():%Y-%m-%d %H:%M}. CER above, WER below; «chosen» is the text the plugin
chain makes from the readings. {len(piores)} case(s) worse than recorded.</p>
<table><tr><th>#</th><th>plugin</th><th>case</th><th>kind</th><th>words</th><th>vision</th><th>basic</th><th>Apple Vision</th><th>chosen</th><th>chosen, Apple Vision 2nd</th><th>to review</th></tr>
{''.join(linhas)}</table>{f"<ul>{avisos}</ul>" if avisos else ""}</body></html>"""
