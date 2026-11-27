"""The book manifest, ``fac-simile.toml``, at the root of each book folder.

Every path in it is relative to the book folder. A minimal manifest::

    id = "o-morangueiro"
    titulo = "O Morangueiro"
    plugin = "cartilha"          # the first link of the plugin chain (a collection, a period or «base»)

Everything else has a default; see ``docs/manifest.md``.
"""
from __future__ import annotations

import re
import tomllib
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import Erro

NOME = "fac-simile.toml"
# the base readings made without MinerU (``prelo ler --leituras apple-vision`` or ``texto``), in order of preference
LEITURAS_SEM_MINERU = {"apple-vision": "leituras/apple-vision/middle_json.json", "texto": "leituras/texto/middle_json.json"}


def slug(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-") or "livro"


@dataclass
class Livro:
    pasta: Path
    dados: dict[str, Any]

    # --- identity -------------------------------------------------------------------------------------------
    @property
    def id(self) -> str:
        return self.dados.get("id") or slug(self.titulo)

    @property
    def titulo(self) -> str:
        return self.dados.get("titulo", self.pasta.name)

    @property
    def plugin(self) -> str:
        return self.dados.get("plugin", "base")

    @property
    def fonte(self) -> str:
        """Who digitised the pages, as shown under each scan («Internet Archive», «digitised by …»)."""
        return self.dados.get("fonte", "")

    @property
    def nota(self) -> str:
        return self.dados.get("nota", "")

    # --- files ----------------------------------------------------------------------------------------------
    def caminho(self, chave: str, omissao: str | None = None) -> Path | None:
        """A path from the manifest (a dotted key, «leituras.visao»), or the default, relative to the book."""
        v: Any = self.dados
        for parte in chave.split("."):
            v = v.get(parte) if isinstance(v, dict) else None
        v = v if v not in (None, "") else omissao
        return (self.pasta / v) if v else None

    @property
    def pdf(self) -> Path:
        return self.caminho("pdf", f"{self.id}.pdf")  # type: ignore[return-value]

    @property
    def paginas_dir(self) -> Path:
        return self.caminho("entrada.paginas", "paginas")  # type: ignore[return-value]

    def leitura(self, nome: str) -> Path | None:
        """The middle_json of a reading: «visao» (the base reading: MinerU's vision-language backend) or «basico»
        (MinerU's pipeline, letter by letter). Defaults to ``leituras/mineru-<nome>/middle_json.json``. Without a
        MinerU vision reading, the base reading is the one made without MinerU, if there is one: Apple Vision
        (``leituras/apple-vision/middle_json.json``) or the given text (``leituras/texto/middle_json.json``)."""
        omissao = {"visao": "leituras/mineru-visao/middle_json.json",
                   "basico": "leituras/mineru-basico/middle_json.json"}.get(nome)
        if nome in self.dados.get("leituras", {}) and not self.dados["leituras"][nome]:
            return None            # «basico = ""»: this book is read by the vision backend only
        f = self.caminho(f"leituras.{nome}", omissao)
        if f and f.exists():
            return f
        if nome == "visao" and not self.dados.get("leituras", {}).get("visao"):
            return next((g for g in (self.pasta / LEITURAS_SEM_MINERU[k] for k in LEITURAS_SEM_MINERU) if g.exists()), None)
        return None

    def leitor_da_base(self, f: Path) -> str:
        """Who made the base reading ``f``: «mineru», «apple-vision» or «texto» (the given text)."""
        return next((k for k, v in LEITURAS_SEM_MINERU.items() if f == self.pasta / v), "mineru")

    @property
    def usar(self) -> list[str] | None:
        """The readings this book uses (``[leituras] usar``), or None to follow the period plugin."""
        u = self.dados.get("leituras", {}).get("usar")
        return list(u) if u else None

    @property
    def cache_vision(self) -> Path:
        return self.caminho("leituras.apple_vision", "leituras/apple-vision/vision.json")  # type: ignore[return-value]

    def dados_do_livro(self, nome: str) -> Path:
        """emendas.json, notas.json, italicos.json, fotografias.json, correccoes.tsv: always the book's own. The
        manifest's ``[ficheiros]`` may give another name, by the file's stem (``emendas = "emendas-2.json"``)."""
        outros = self.dados.get("ficheiros", {})
        return self.pasta / outros.get(Path(nome).stem, outros.get(nome, nome))

    # --- pages ----------------------------------------------------------------------------------------------
    def lista(self, chave: str) -> list[int]:
        v = self.dados.get("paginas", {}).get(chave, [])
        return [int(x) for x in v]

    @property
    def deitadas(self) -> dict[int, int]:
        return {int(k): int(v) for k, v in self.dados.get("paginas", {}).get("deitadas", {}).items()}

    def secao(self, nome: str) -> dict[str, Any]:
        return dict(self.dados.get(nome, {}))


def abrir(pasta: Path | str) -> Livro:
    pasta = Path(pasta).resolve()
    f = pasta / NOME
    if not f.exists():
        raise Erro(f"{pasta} has no {NOME} (make one with «prelo novo»)")
    with open(f, "rb") as fh:
        return Livro(pasta, tomllib.load(fh))


def _valor(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, list):
        return "[" + ", ".join(_valor(x) for x in v) + "]"
    s = str(v).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{s}"'


def escrever(pasta: Path, dados: dict[str, Any]) -> Path:
    """Writes a manifest (plain values first, then one table per section). Comments are not kept: the manifest
    is written once, by «novo», and edited by hand afterwards."""
    linhas = ["# The manifest of this book, for Prelo (see docs/manifest.md)."]
    for k, v in dados.items():
        if not isinstance(v, dict):
            linhas.append(f"{k} = {_valor(v)}")
    for k, v in dados.items():
        if isinstance(v, dict):
            linhas.append(f"\n[{k}]")
            for k2, v2 in v.items():
                if isinstance(v2, dict):
                    linhas.append(f"{k2} = {{ " + ", ".join(f'"{a}" = {_valor(b)}' for a, b in v2.items()) + " }")
                else:
                    linhas.append(f"{k2} = {_valor(v2)}")
    f = pasta / NOME
    f.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return f
