# Prelo

**Prelo** (Portuguese for a printing press) turns a folder of scanned book pages into three things:

1. a **text facsimile**: every page remade as text, each block where it is on the paper, the engravings cut from the
   scan, the column rules drawn as printed, and the **spelling of the time kept** («pharmacia», «tambem», «êste»,
   «sôbre», «quási»), not modernised;
2. a **searchable PDF**: the scans untouched, with an invisible text layer in the period spelling;
3. a **3D book** to leaf through in the browser, with paper physics, a reading magnifier, a «+» on every engraving
   to see it at full size, notes, search, contents, and a shelf.

It was made for a digital library of old Portuguese gardening books (a nineteenth-century horticultural journal and
the booklets of an agricultural collection of the 1930s), and is now a generic engine with **plugins**: a book is read
according to its **period and language** and laid out according to its **collection**.

*Leia em português: [mais abaixo](#em-português).*

## How it works

Every book goes through the same stages ([docs/stages.md](docs/stages.md)):

| Stage | What happens | Command |
|---|---|---|
| 1. Input | a folder of page images, a [Copista](#copista) book or export, or a PDF → `paginas/` and a PDF | `prelo novo` |
| 2. Reading | one or more readers: MinerU's vision-language and pipeline backends, Apple Vision, or the given text | `prelo ler` |
| 3. Choosing | between the readings, word by word, by the period plugin's rule; what the reading model invented set aside for review | `prelo gerar` |
| 4. Emendas | the book's own corrections, each with its reason, and the known misreadings | `prelo emendar`, `gerar` |
| 5. Composing | the pages as text, blocks in place, engravings, rules, captions | `prelo gerar` |
| 6. Outputs | the facsimile site, the searchable PDF, the 3D book and its shelf | `prelo gerar`, `servir` |

The plugins compose in a chain, from the most specific to the most general:

```
collection  →  period  →  language  →  base
cartilha    →  pt-1930 →  pt        →  base
jornal      →  pt-1870 →  pt        →  base
```

Each plugin is a folder with a `perfil.toml` (settings) and, optionally, a `regras.py` with functions of agreed names
(hooks) that the core calls at fixed points: choose between readings, classify a block, the volume of each page, the
bibliographic record, the shelf entry, the collection list. See [docs/hooks.md](docs/hooks.md) and
[docs/plugins.md](docs/plugins.md). **A book's emendas always stay with the book, never in a plugin.**

### The plugins that come with it

| Plugin | Kind | What it knows |
|---|---|---|
| `base` | base | the neutral default: the vision reading as it is, an English interface |
| `pt` | language | Portuguese: the word key that aligns old and modern spellings (ph/f, th/t, y/i, double consonants), the interface in European Portuguese |
| `pt-1870` | period | the letter-by-letter reading keeps the spelling of 1872, the vision reading the letters; an extra accent is distrusted («fewer accents wins») |
| `pt-1930` | period | trust the scan on accents: the vision reading is the base, a second reading (Apple Vision, or MinerU's letter by letter) is asked about accents, and êste, sôbre, quási, fàcilmente, freqüente, caïram are kept from the scan; what it cannot decide goes to a review list |
| `jornal` | collection | a periodical in volumes: two columns with a rule, section heads, notes, engravings and colour plates, volumes found by their title pages |
| `cartilha` | collection | the *Cartilhas do Lavrador*: booklets with the covers kept whole, pages re-imposed at the cover's measure, archive-box shelf, the list of volumes published |

## Quick start

Python 3.12 or later. This makes a two-page book from the public-domain example in `examples/jornal-1872/` (two
regions of a Portuguese horticultural journal of 1872, with their text) and opens it, **without MinerU**: the text of
each page is given, and Prelo lays it on the scan.

```sh
# in a clone of this repository
python3 -m venv .venv && . .venv/bin/activate
pip install -e .
prelo novo livros/exemplo examples/jornal-1872/paginas --titulo "Jornal de Horticultura Pratica, 1872" --plugin jornal --fonte "Internet Archive"
prelo ler livros/exemplo --leituras texto --texto examples/jornal-1872/texto
prelo gerar livros/exemplo --sitio sitio
prelo servir sitio
```

Then open the addresses `servir` prints: the 3D book (`/visor/?livro=…`) and the text facsimile (`/livros/…/fac-simile/`).
On macOS, `prelo ler livros/exemplo --leituras apple-vision` reads the pages with Apple Vision instead of the given text.
The 3D book needs Google Chrome or Chromium; without one, `gerar` makes the facsimile and the PDF and says so, and the
site then has no shelf and no `visor/`: `servir` shows the text facsimile only.

## Install

```sh
pip install -e .                 # pypdfium2, Pillow, numpy
pip install -e ".[deitadas]"     # optional: pages printed sideways (OpenCV; also needs the `tesseract` command)
```

Optional, outside Python (each one missing has a safe default, and the engine says what it left out):

| Program | What for | Without it |
|---|---|---|
| **MinerU** ([opendatalab/MinerU](https://github.com/opendatalab/MinerU)) | the main reader: blocks, engravings, tables, formulas. Install it on its own and point to it: `export FACSIMILE_MINERU=/path/to/mineru-kit` (and `FACSIMILE_MINERU_ENV=/path/to/env.sh` to source an environment first); see [docs/readers.md](docs/readers.md) | read with Apple Vision (`--leituras apple-vision`) or give the text (`--leituras texto`) |
| **Apple Vision** (macOS with the Swift toolchain) | a reader of its own, the second reading of the `pt-1930` rule, and the captions the main reader missed; the helper is compiled on first use | the vision reading stays as it is |
| **Google Chrome or Chromium** (`FACSIMILE_CHROME` to choose one) | photographing the text pages for the 3D book | no 3D book, no shelf and no `visor/`; the facsimile and the PDF are made |
| **Tesseract** and **OpenCV** (`.[deitadas]`) | finding pages printed sideways | every page is upright |

## Use

```sh
prelo novo livros/o-morangueiro ~/Copista/o-morangueiro --plugin cartilha   # from a Copista book
prelo ler livros/o-morangueiro                                              # the readings the period asks for
prelo emendar blocos livros/o-morangueiro --pagina 13                       # see a page's blocks
#   … write livros/o-morangueiro/emendas.json …
prelo gerar livros/o-morangueiro --sitio sitio                              # all the outputs
prelo servir sitio                                                          # http://127.0.0.1:8799/visor/
```

`prelo gerar --paginas 7,57` remakes only those facsimile pages, in seconds. Each book's manifest,
`fac-simile.toml`, is described in [docs/manifest.md](docs/manifest.md).

### Copista

Copista, a companion app (to be published separately), digitises books with an overhead scanner on the Mac. Its book folder (`book.json`, in
reading order with the covers first and last) and its folder export (`<name>-cover.jpg`, `<name>-0001.jpg`, …) are
first-class inputs of `prelo novo`.

## The test bench

```sh
prelo banco          # every plugin's reference pages, scored (CER and WER), in seconds
prelo banco --ler    # also read the pages again with the readers at hand (Apple Vision)
```

Each plugin ships a handful of reference pages with the right text: **scans of public-domain prints**, regions of the
*Jornal de Horticultura Pratica* of 1872 (Internet Archive), and, for the 1930s, **synthetic pages**, set pages and not
scans. The text of the synthetic pages is our own, except the `cartilha` page, which sets the first titles of the list
«Volumes a publicar» printed in Cartilhas do Lavrador n.º 44 (1932), as bibliographic data. The `pt-1930` word list was tuned on those same synthetic pages, so their score is circular: it shows
that the rule does what it was made to do, not how well it reads a real print, until real public-domain pages of the
period replace them. The bench marks each case as `scan` or `synthetic` and prints that warning. It scores each reading
alone and the text the plugin chain chooses, and fails when a score gets worse than the recorded one. The unit tests:
`python -m unittest` (or `pytest`). See [docs/bench.md](docs/bench.md).

## Licence and credits

MIT (see [LICENSE](LICENSE)). The engine calls MinerU and Tesseract as external programs and does not include them.
The 3D book uses [three.js](https://threejs.org) (MIT), loaded from a CDN. See [THIRD_PARTY.md](THIRD_PARTY.md).

---

## Em português

O **Prelo** faz de uma pasta de páginas digitalizadas um **fac-símile em texto** que guarda a grafia da época, um
**PDF pesquisável** e um **livro 3D** para folhear no navegador. Nasceu para uma biblioteca digital de livros antigos
de horticultura portugueses (um jornal de 1870 e as cartilhas de uma colecção agrícola dos anos 1930) e é agora um motor
genérico com **plugins**: o livro lê-se segundo o seu **período e língua** e compõe-se segundo a sua **colecção**.

- **Começar**: o exemplo de `examples/jornal-1872/` (duas páginas de 1872, de domínio público, com o texto) faz um
  livro e o seu sítio sem MinerU, com os comandos do *Quick start* acima.
- **Etapas**: entrada (pasta de imagens, livro ou exportação do Copista, PDF), leitura (MinerU, Apple Vision ou o texto
  dado), escolha entre leituras, emendas (do livro, sempre com o porquê), composição e saídas.
- **Plugins**: `base`, `pt`, `pt-1870` («menos acentos ganha»), `pt-1930` (os acentos decide-os a digitalização:
  êste, sôbre, quási, fàcilmente, freqüente), `jornal` e `cartilha`. Compõem-se em cadeia: colecção → período → língua
  → base. As emendas de cada livro ficam no livro, nunca num plugin. Com `pt`, o sítio e o livro 3D falam português.
- **Revisão**: o que o modelo de leitura inventou (comentários dele, laços, outro alfabeto, os «[No text]») fica de
  parte, num aviso; os cifrões lidos como vírgula só se trocam com a prova do Apple Vision. As marcas da revisão só se
  vêem com `?rever` no endereço da página, e a lista fica em `revisao/`.
- **Comandos**: `prelo novo`, `ler`, `emendar`, `gerar`, `servir`, `banco`, `plugins` (`fac-simile` é o mesmo programa).
- **Banco de ensaio**: páginas de referência digitalizadas de domínio público (o Jornal de 1872) e sintéticas (a grafia
  de 1930; o texto é nosso, menos o da cartilha, que compõe títulos da lista do n.º 44, de 1932),
  com o CER e o WER de cada leitura e do texto escolhido. As de 1930 são sintéticas e a lista de formas do período foi
  afinada nelas: o resultado delas é circular, até haver páginas reais de domínio público.

A documentação está em inglês, em [docs/](docs/).
