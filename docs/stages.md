# The stages

Every book goes through the same six stages. Stages 1 and 2 have their own commands and leave files in the book
folder; stages 3 to 6 run together in `prelo gerar`, which never changes the book folder except for the Apple
Vision cache. A generation writes over the outputs of the one before; it leaves no folders behind.

```
scans ──1 novo──▶ paginas/ + <id>.pdf ──2 ler──▶ leituras/ ──3–6 gerar──▶ sitio/livros/<id>/ + sitio/visor/
```

## 1. Input (`prelo novo <book> <source>`)

The source can be:

- **a folder of page images**, in natural name order (`p1.jpg`, `p2.jpg`, … `p10.jpg`);
- **a Copista book folder** (`book.json`): the pages of every capture in Copista's reading order, the captures marked
  `frontCover` first and `backCover` last;
- **a Copista folder export**: `<name>-cover.jpg`, `<name>-0001.jpg` …, `<name>-back-cover.jpg`;
- **a PDF**, copied as it is.

Images are copied (never moved) to `paginas/pNNN.<ext>` and checked byte by byte, then bound into `<id>.pdf` with
each JPEG embedded as it is (no recompression). `--folhas-duplas` cuts double leaves scanned lying down (a booklet
opened flat) at the fold, found as the column with least ink between 47 and 53 % of the width.

The command writes the manifest, `fac-simile.toml` ([manifest.md](manifest.md)).

## 2. Reading (`prelo ler <book>`)

One or more readers read the PDF ([readers.md](readers.md)):

- `visao`: MinerU's vision-language backend. Reads letters well; modernises the spelling.
- `basico`: MinerU's pipeline backend, letter by letter. Keeps the printed spelling; gets letters wrong.
- `apple-vision`: Apple Vision on each page (macOS). The second reading of the `pt-1930` rule, the small captions the
  others missed, and, for a book without MinerU, the base reading itself (its lines grouped into blocks, in column
  order).
- `texto`: the given text of each page (`--texto <folder>` with `p001.txt`, `p002.txt` …, one paragraph per line),
  laid on the lines of ink of the scan: a book can be made without any reader.

Which readings a book needs is the period plugin's call (`[leitura] leituras` in its profile), and the manifest can
say otherwise (`[leituras] usar`); `ler` and `gerar` both follow it. A reader that is not installed is left out with a
message, and when no reading is left, `ler` and `gerar` say how to make one. MinerU is heavy: one run at a time, at low
priority; `ler` refuses to start while another is running.

## 3. Choosing between readings

MinerU gives each page as blocks (title, text, table, image, caption, list of contents …) with their boxes. The vision
reading gives the blocks; where the second reading has a block in the same place (the pipeline reading), or, without
it, Apple Vision has lines inside the block's box, the two texts are joined word by word by the period plugin's hook
`juntar_leituras`. `pt-1930` asks for Apple Vision as its second reading by default, so a book read only by the vision
model still gets the period's accents from the scan, and a review list of the words it could not decide. Then the page is cleaned of what is not the book's: a paragraph read
twice over a narrow column, a running head repeated inside the first paragraph, a scanner's watermark («Digitized by
Google»), and the vision model's own chatter on a blank page.

## 4. Emendas

The book's own corrections, in `emendas.json`, each naming the page and the block it replaces and saying why
(`prelo emendar verificar` checks them): a block's text (with `*italics*`), a contents list line by line, a table,
a block to drop, a new block the reader missed, in a box measured on the scan (a printed line of dots takes its
`passo`), or the caption of an engraving or a table (`"legenda": k`, the piece of the block). In a contents list, an
empty line is a space and «Pág.» goes small to the right. `italicos.json` and `negritos.json` list the pieces seen in
italics or in bold on the scan (`prelo emendar italicos` turns them into emendas, `*italic*` and `**bold**`); MinerU's
own `**bold**` is kept too. Note anchors also work inside tables (a «[sic]» on a misprint in a cell). `correccoes.tsv` holds the book's
misreadings that the emendas cannot reach (a caption, a currency sign): plain replacements in the text of the finished
page (never in its markup or script) and in the PDF's text layer. The
collection's own known misreadings (its logo, its cover lines) come from the plugins' `leituras-conhecidas.tsv`.

## 5. Composing

Each page becomes an HTML sheet with the proportions of the paper. MinerU's LaTeX becomes text as printed, in block
formulas (centred, each row of an array on its line) and inside running text and tables (`equation_inline`, `<eq>`,
`$…$`): signs in Unicode, spaced digits joined, superscripts, subscripts and fractions drawn. A paragraph read twice
(the first lines wide, then the whole of it beside an engraving) keeps only its continuation; two paragraphs that
merely start alike stay two. Every block is placed where the reader found it;
a small script in the page gives each block the largest type that fits it, the running text of a column one size (its
median), and the captions a readable size next to their engraving. Engravings are cut from the scan and turned into
ink on transparency (line engravings), kept in their greys (halftone photographs, listed in `fotografias.json`, measured against the paper around them on
the page), or
kept in colour on the page's paper (colour plates, found by their hues). Column rules are found on the scan as thin,
long, straight lines and drawn where they are. Pages printed sideways are found by the ink and by Tesseract and
turned. Lines Apple Vision read next to an engraving, outside every block, become captions and go to the review list.
Notes (`notas.json`) are anchored on a phrase and shown as cards.

## 6. Outputs

- **The facsimile site** (`fac-simile/`): one HTML file per page, the scan beside the text sheet, the notes under it,
  and the differences from the PDF's own text layer when it has one; an index with thumbnails (a book of ten pages or
  fewer has them all on its index too).
- **The searchable PDF** (`<id>.pdf`): the book's PDF untouched, with an invisible text layer, block by block.
- **The 3D book** (`livro/` and `livro.json`): the text sheets photographed at 1100 and 2200 px, the engravings of the
  «+» at full scan resolution with their captions, the columns for the magnifier, the search text, the notes, the
  cover; then the book is put on the site's shelf (`visor/biblioteca.json`). How the book is bound is the collection's
  call (`[livro3d]`): the covers from the first and last pages or from the PDF, pages re-imposed with equal margins for
  booklets cut from double leaves, and so on. It needs Google Chrome or Chromium; without one it is left out, with a
  message, and the other outputs are made.

Everything a person should look at is listed in `revisao/` (captions read by Apple Vision, words left undecided by the
period rule, engravings without ink, the text of blank pages).
