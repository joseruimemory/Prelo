# Hooks

A hook is a function with an agreed name in a plugin's `regras.py`. The core calls it at a fixed point; the most
specific plugin in the chain that defines it answers. The `base` plugin defines every hook, so a plugin defines only
what it changes. To build on the next link instead of replacing it, accept a keyword argument `seguinte` and call it:

```python
def ficha_bibliografica(ctx, seguinte):
    r = seguinte(ctx) or {}          # what the rest of the chain says
    r.setdefault("tipo", "livro")
    return r
```

Every hook receives `ctx`, the book's context: `ctx.livro` (the manifest), `ctx.cadeia` (the chain: `opcao("a.b")`,
`chamar("hook", …)`, `ficheiros("name")`), `ctx.vision` (Apple Vision lines per page, when read), `ctx.revisao` (a list
to append what a person should decide), `ctx.pagina_atual`, `ctx.leitor` (who made the base reading: `mineru`,
`apple-vision`, `texto`) and `ctx.segunda` (the second reading `juntar_leituras` gets: `basico`, `apple-vision`, or
`None`).

| Hook | Called | Arguments → returns | Default (`base`) |
|---|---|---|---|
| `chave_palavra` | to align two readings | `w: str` → `str` | lower case, no accents |
| `juntar_leituras` | stage 3, for each block the second reading also has (the pipeline's block in the same place, or Apple Vision's lines in its box) | `basico: str, visao: str, ctx` → `str` (`basico` is the second reading) | the vision text (the second reading's if the vision model wrote another alphabet) |
| `classificar_bloco` | stage 5, for each text block | `bloco: dict, classe: str, ctx` → `str` | `classe` unchanged |
| `volumes` | stage 5, once | `paginas: list[dict], ctx` → `{page: (volume, year)}` | `{}` |
| `ficha_bibliografica` | stage 6, once | `ctx` → `dict \| None` | the manifest's `[referencia]` |
| `estante` | stage 6, once | `ctx` → `dict` | the merged `[estante]` table |
| `colecao` | stage 6, once | `ctx` → `dict \| None` | `None` |

## The classes of a text block

`titulo` (MinerU `doc_title`), `subtitulo` (`paragraph_title`), `cabecalho` (`header`), `numero` (`page_number`),
`linha` (a short display line, under 60 characters), `corpo` (running text). Each has its own style in the page.

## The record (`ficha_bibliografica`)

The viewer cites the book in three styles (NP 405-1, APA, Chicago) from this record:

```toml
tipo = "livro"             # or "periodico"
titulo = "O morangueiro"
subtitulo = "…"
local = "Porto"
editor = "Enciclopédia da Vida Rural"
ano = 1938
colecao = "Cartilhas do lavrador"
numero = "87-88"
[[autores]]                # for a book
apelido = "Almeida"
nomes = "A. de"
[[direccao]]               # for a periodical: funcao = "propr." / "red."
```

## The shelf entry (`estante`)

`estilo` (the spine: `tela`, `pele`, `nova-iorque`, `livreto`, `caixa-de-arquivo`), `altura` and `espessura` in cm,
`cota` (the shelf mark), `volume`, `tema`, `titulo`, `autor`, `ano`. The core adds the cover, the page count and the
book's id.

## The collection (`colecao`)

`{"colecao": name, "numeros": [{"numero": "1", "titulo": "…"}, …], "este": "<this book's number>"}`. The core writes
it to `visor/colecoes/<name>.json` and marks with `temos` the numbers that are on the shelf.

## Settings read from the profiles

Not hooks, but read from the merged profiles (and overridden by the manifest): `[composicao]` (`filetes`, `deitadas`,
`sublinhados`), `[leitura] leituras`, `[livro3d]` (see [manifest.md](manifest.md)), `[estante]`, `[referencia]`,
`[lingua] codigo`, `[interface]`, the strings of the generated pages, and `[visor]`, the strings of the 3D book
(written into `livro.json` and `visor/biblioteca.json`).
