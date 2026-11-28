# Writing a plugin

A plugin is a folder. The engine finds plugins in its own `plugins/` folder, in the folders listed in
`FACSIMILE_PLUGINS` (separated by `:`), and in a book's own `plugins/` folder, in that order (a later one with the same
name wins). `prelo plugins` lists them; `prelo plugins <book>` shows a book's chain.

```
plugins/meu-jornal/
  perfil.toml                  required: what it is and its settings
  regras.py                    optional: hooks (functions of agreed names)
  leituras-conhecidas.tsv      optional: misreadings of the collection's own printed furniture
  referencia/<case>/           the bench: reference pages with the right text (public domain only)
```

## Three kinds

- **period** (`tipo = "periodo"`): *how to read*. Which readings a book of that time needs and how to choose between
  them, word by word. Example: `pt-1870` distrusts an extra accent; `pt-1930` trusts the scan on accents.
- **language** (`tipo = "lingua"`): the word key that aligns two spellings of the same word, the interface strings
  of the generated pages (with the reasons of the hallucination guard, `[interface.revisao]`), and what the language
  writes that the readers get wrong (`[leitura]`): whether money is written with the cifrão (`cifrao`), the unit
  abbreviations whose dot is read as a hyphen (`unidades`, `unidades_sem_ponto`), the abbreviations whose ordinal sign
  is read as «*» and what they become (`ordinal_lido_asterisco`), the superscript letters written as signs
  (`ordinais_em_expoente`), the abbreviations of a dictionary's cross-reference and family (`remissao`, `familia`),
  whether Chinese letters are out of place (`cjk`), the words after a hyphen that belong to the word before it (`cliticos`), the
  letters no word ends in and the usual abbreviations, which keep their dot at the end of a contents line
  (`fins_de_abreviatura`, `abreviaturas_de_indice`), the words and verbs that make a sentence of a would-be dictionary
  entry (`palavras_de_frase`, `verbos_de_frase`, `abreviaturas_de_nome`), and the sense of Chinese letters as the start
  of the word they replace (`dicas_cjk`); what the hallucination guard looks for (`[guarda]`: `comentarios`, `ingles`,
  `outro_alfabeto`, `demonstracoes`, `marcadores`); and how the emendas' reasons are joined in the caption
  (`[emendas] troca`, `separador`). `base` leaves them all empty or off (but the model's markers); `pt` fills them for
  Portuguese. Every list is matched as plain text (escaped), never as a regular expression, except `troca`. A closing
  remark a book's emendas share (`[emendas] coda`, a regular expression) belongs in that book's manifest.
- **collection** (`tipo = "coleccao"`): *how the work is laid out*. Columns and rules, how the book is bound for the 3D
  book, its shelf style, its bibliographic record, its list of numbers. Each collection declares its period:
  `herda = "pt-1930"`.

Plus `base`, the end of every chain.

## perfil.toml

```toml
nome = "almanaque"
tipo = "coleccao"
herda = "pt-1870"                 # the next link: a period, a language or base
descricao = "A yearly almanac in one column, with a calendar and small woodcuts."

[composicao]
filetes = false                   # no rules between columns

[livro3d]
capa = "pagina"
paginar = true

[estante]
estilo = "pele"
altura = 16.0
espessura = 1.2

[referencia]
tipo = "livro"
local = "Lisboa"
```

Settings merge down the chain: a table in a more specific plugin overrides the same keys of the general one and keeps
the others. A book's manifest overrides them all.

## regras.py

```python
"""An almanac: the calendar pages are tables, and the year comes from the title page."""
import re
from fac_simile.texto import texto


def classificar_bloco(bloco, classe, ctx):
    # the saints of the day, in small type, are display lines, not running text
    if classe == "corpo" and re.match(r"^\d{1,2}\s+[A-Z]", texto(bloco["content"])):
        return "linha"
    return classe


def ficha_bibliografica(ctx, seguinte):
    r = seguinte(ctx) or {}
    r.setdefault("tipo", "livro")
    return r
```

The hooks, their arguments and their defaults are in [hooks.md](hooks.md). Import only from `fac_simile` and the
standard library; a plugin runs inside the engine.

## Known misreadings

`leituras-conhecidas.tsv`: `wrong<TAB>right<TAB>why`, one per line, `#` for comments. Use it only for the collection's
own furniture, the same on every book (its logo, the cover line «dirigida por»). **A book's own corrections stay with
the book** (`emendas.json`, `correccoes.tsv`): they are the editor's work on that book, and a plugin must not carry them
to another.

## Reference pages

Every plugin should ship a handful of reference cases in `referencia/<case>/` (see [bench.md](bench.md)), **public
domain only**: pages of books out of copyright, or synthetic pages set (`tools/pagina_sintetica.py`) from your own text
or from bibliographic data, and saying so in their `caso.toml`. Run `prelo banco --plugins meu-jornal` while you write the rules, and
`prelo banco --registar --plugins meu-jornal` to record the scores the rules must keep.
