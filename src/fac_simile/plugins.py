"""Plugins: how a book is read (period and language) and how it is laid out (collection).

A plugin is a folder with a ``perfil.toml`` and, optionally, a ``regras.py`` that defines hook functions with agreed
names (see ``docs/hooks.md``). Plugins form a chain, from the most specific to the most general:

    collection  ->  period  ->  language  ->  base

Each ``perfil.toml`` names the next link with ``herda``. Settings are merged (the specific one wins); data files
such as ``leituras-conhecidas.tsv`` are gathered from every link; and a hook is answered by the most specific plugin
that defines it. A hook may hand the call on to the next link by accepting a ``seguinte`` keyword argument.
"""
from __future__ import annotations

import importlib.util
import inspect
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any, Callable

from . import Erro

PASTA_INTERNA = Path(__file__).resolve().parent / "plugins"
TIPOS = ("coleccao", "periodo", "lingua", "base")


class ErroPlugin(Erro):
    pass


@dataclass
class Plugin:
    nome: str
    tipo: str
    pasta: Path
    perfil: dict[str, Any]
    regras: ModuleType | None = None

    @property
    def herda(self) -> str | None:
        return self.perfil.get("herda")

    def ficheiro(self, nome: str) -> Path | None:
        f = self.pasta / nome
        return f if f.exists() else None


def pastas_de_plugins(extra: list[Path] | None = None) -> list[Path]:
    """Where plugins are looked for, from the lowest to the highest priority: the built-in ones, the folders in
    ``FACSIMILE_PLUGINS`` (separated by the path separator), and the extra folders (a book's own ``plugins/``)."""
    pastas = [PASTA_INTERNA]
    pastas += [Path(p) for p in os.environ.get("FACSIMILE_PLUGINS", "").split(os.pathsep) if p]
    pastas += list(extra or [])
    return [p for p in pastas if p.is_dir()]


def descobrir(extra: list[Path] | None = None) -> dict[str, Path]:
    """Every plugin that can be found, by name (a later folder overrides an earlier one with the same name)."""
    achados: dict[str, Path] = {}
    for raiz in pastas_de_plugins(extra):
        for p in sorted(raiz.iterdir()):
            if (p / "perfil.toml").exists():
                achados[p.name] = p
    return achados


def carregar(pasta: Path) -> Plugin:
    with open(pasta / "perfil.toml", "rb") as f:
        perfil = tomllib.load(f)
    nome = perfil.get("nome", pasta.name)
    tipo = perfil.get("tipo", "")
    if tipo not in TIPOS:
        raise ErroPlugin(f"{pasta}: «tipo» must be one of {', '.join(TIPOS)}, not «{tipo}»")
    regras = None
    if (pasta / "regras.py").exists():
        spec = importlib.util.spec_from_file_location(f"fac_simile_plugin_{nome.replace('-', '_')}", pasta / "regras.py")
        assert spec and spec.loader
        regras = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(regras)
    return Plugin(nome, tipo, pasta, perfil, regras)


def _juntar(a: dict, b: dict) -> dict:
    """b over a, recursively for tables."""
    fora = dict(a)
    for k, v in b.items():
        fora[k] = _juntar(fora[k], v) if isinstance(v, dict) and isinstance(fora.get(k), dict) else v
    return fora


@dataclass
class Cadeia:
    """The chain of plugins of one book, from the most specific to «base»."""
    plugins: list[Plugin]
    perfil: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def de(cls, nome: str, extra: list[Path] | None = None) -> "Cadeia":
        achados = descobrir(extra)
        plugins: list[Plugin] = []
        vistos: set[str] = set()
        atual: str | None = nome
        while atual:
            if atual in vistos:
                raise ErroPlugin(f"the plugin chain goes round in a circle at «{atual}»")
            if atual not in achados:
                raise ErroPlugin(f"plugin «{atual}» not found (looked in: "
                                 + ", ".join(str(p) for p in pastas_de_plugins(extra)) + ")")
            vistos.add(atual)
            p = carregar(achados[atual])
            plugins.append(p)
            atual = p.herda
        if plugins[-1].tipo != "base":
            base = carregar(achados["base"])
            plugins.append(base)
        perfil: dict[str, Any] = {}
        for p in reversed(plugins):
            perfil = _juntar(perfil, {k: v for k, v in p.perfil.items() if k not in ("nome", "tipo", "herda", "descricao")})
        return cls(plugins, perfil)

    @property
    def nomes(self) -> list[str]:
        return [p.nome for p in self.plugins]

    def do_tipo(self, tipo: str) -> Plugin | None:
        return next((p for p in self.plugins if p.tipo == tipo), None)

    def opcao(self, caminho: str, omissao: Any = None) -> Any:
        """A merged setting, by dotted path: ``cadeia.opcao("composicao.filetes")``."""
        v: Any = self.perfil
        for parte in caminho.split("."):
            if not isinstance(v, dict) or parte not in v:
                return omissao
            v = v[parte]
        return v

    def ficheiros(self, nome: str) -> list[Path]:
        """A data file from every link that has it, from base to the most specific."""
        return [f for p in reversed(self.plugins) if (f := p.ficheiro(nome))]

    def tem(self, gancho: str) -> bool:
        return any(p.regras and callable(getattr(p.regras, gancho, None)) for p in self.plugins)

    def chamar(self, gancho: str, *args: Any, _desde: int = 0, **kw: Any) -> Any:
        """Calls the hook of the most specific plugin that defines it (from position ``_desde`` on)."""
        for i in range(_desde, len(self.plugins)):
            p = self.plugins[i]
            f: Callable[..., Any] | None = getattr(p.regras, gancho, None) if p.regras else None
            if not callable(f):
                continue
            if "seguinte" in inspect.signature(f).parameters:
                kw = dict(kw, seguinte=lambda *a, _i=i, **k: self.chamar(gancho, *a, _desde=_i + 1, **k))
            return f(*args, **kw)
        raise ErroPlugin(f"no plugin answers the hook «{gancho}» (is «base» in the chain?)")
