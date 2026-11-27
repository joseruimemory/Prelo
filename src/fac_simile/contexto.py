"""What one generation of one book carries from stage to stage: the manifest, the plugin chain, the book's own
corrections, and what the stages learn on the way (the Apple Vision lines, the review list)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .livro import Livro
from .plugins import Cadeia
from .texto import texto


@dataclass
class Contexto:
    livro: Livro
    cadeia: Cadeia
    saida: Path
    paginas_pedidas: set[int] = field(default_factory=set)      # empty: all
    emendas: dict[tuple[int, int], dict] = field(default_factory=dict)
    legendas_e: dict[tuple[int, int, int], dict] = field(default_factory=dict)   # emended captions, by piece
    novos: list[dict] = field(default_factory=list)
    notas: list[dict] = field(default_factory=list)
    fotos: set[str] = field(default_factory=set)
    vocab: dict[str, int] = field(default_factory=dict)
    vision: dict[str, list] = field(default_factory=dict)        # Apple Vision lines per page (cache)
    legendas_vision: dict[int, list] = field(default_factory=dict)
    marcas: dict[int, list] = field(default_factory=dict)        # watermark boxes per page index
    revisao: list[dict] = field(default_factory=list)            # differences left for a person to decide
    pagina_atual: int = 0
    leitor: str = "mineru"          # who made the base reading: «mineru», «apple-vision», «texto» (the given text)
    segunda: str | None = None      # the second reading the period's rule weighs against it: «basico», «apple-vision»

    # the settings, merged from the manifest over the plugins
    def opcao(self, caminho: str, omissao: Any = None) -> Any:
        v: Any = self.livro.dados
        for parte in caminho.split("."):
            if not isinstance(v, dict) or parte not in v:
                return self.cadeia.opcao(caminho, omissao)
            v = v[parte]
        return v

    def texto_ui(self, chave: str, **kw: Any) -> str:
        """An interface string from the language plugin («interface» table), formatted."""
        modelo = self.opcao(f"interface.{chave}", chave)
        return modelo.format(**kw) if kw else modelo

    @classmethod
    def para(cls, livro: Livro, cadeia: Cadeia, saida: Path, paginas: set[int] | None = None) -> "Contexto":
        ctx = cls(livro, cadeia, saida, set(paginas or ()))
        f = livro.dados_do_livro("emendas.json")
        emendas = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
        ctx.emendas = {(e["pagina"], e["bloco"]): e for e in emendas if "bloco" in e and "legenda" not in e}
        ctx.legendas_e = {(e["pagina"], e["bloco"], e["legenda"]): e for e in emendas if "bloco" in e and "legenda" in e}
        ctx.novos = [e for e in emendas if "bloco" not in e]
        f = livro.dados_do_livro("notas.json")
        ctx.notas = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
        f = livro.dados_do_livro("fotografias.json")
        ctx.fotos = set(json.loads(f.read_text(encoding="utf-8"))) if f.exists() else set()
        if livro.cache_vision.exists():
            ctx.vision = json.loads(livro.cache_vision.read_text(encoding="utf-8"))
        return ctx

    def aprender_vocabulario(self, paginas: list[dict]) -> None:
        """The words the vision reading found in this book (to tell a real caption from table debris)."""
        for p in paginas:
            for b in p.get("blocks", []):
                for w in re.findall(r"[^\W\d_]{3,}", texto(b.get("content", "")).lower()):
                    self.vocab[w] = self.vocab.get(w, 0) + 1

    def guardar_cache_vision(self) -> None:
        f = self.livro.cache_vision
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(self.vision, ensure_ascii=False), encoding="utf-8")
