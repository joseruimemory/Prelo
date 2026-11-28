# Changelog

## 0.2.0 — 2026-11-28

The third set of corrections from the generator Prelo was made from, each found by an independent check of real
books and ported with a test. The facsimile pages Prelo makes are the same as that generator's, page for page, on
the books it was checked against (see *Checked* below).

### Added

- **The hallucination guard** (`alucinacoes.py`). MinerU's vision model invents text on blank or unreadable pages.
  A block with the shape of an invention (the model's own comment in English, a run of words repeated dozens of
  times, a series of years past the book's own, a whole block in another alphabet, the markers «[Illegible]» and
  «[No text]», a textbook demonstration drawn on a printed rule) is set aside, and a notice takes its place; a weak
  sign (English in a book in another language) keeps the block, marked for review; a page of inventions loses the
  rest of its text too. Emended blocks, and blocks marked `"conferido"` in the emendas, are never looked at. Listed
  by page in `revisao/alucinacoes.json`.
- **Chinese and Japanese letters inside real words** are read again in Apple Vision's lines at their place, and kept
  only when they fit what is left of the word and the sense of the letters (the language plugin's `dicas_cjk`), in
  the book's spelling; otherwise «[?]», for review. A word is never cut to a piece that looks like a word.
- **The cifrão read as a comma** (`cifrao.py`, for languages with `[leitura] cifrao = true`): «15$000» read as
  «15,5000» or «15,500» is changed only where Apple Vision gives the same number, digit by digit, with another sign in
  the cifrão's place; the rest stays as read and goes to review. Listed in `revisao/cifroes.json`.
- **Tables that are running text** (`corridas.py`): two columns of prose read as a short table become paragraphs
  again, broken where Apple Vision's lines say; lists of values inside them stay line by line.
- **Review mode**: the notices, the outlines of blocks to check and the «To review:» part of the caption show only
  with `?rever` in the page's address; the 3D book's sheets never show them.
- Apple Vision read in a box of the page (`legendas.vision_recorte`), cached with the page's reading.
- `estilo.json`: `pontos_indice` may give the dots' step in em; `titulos_redondos`; `negrito_entradas` (a
  dictionary's entries in bold on a range of pages).
- Emendas: `"tipo"` changes a block's type; `"conferido"` keeps a block as read. Notes: `"marcar"` narrows the mark
  to a piece of the anchor.
- `[livro3d] mancha_gravuras`: the text block of a re-imposed page holds its engravings (a photograph's light sky).
- The language plugin's lists (`[leitura]`, `[emendas]`, `[interface.revisao]`), empty in `base` and filled in `pt`.

### Changed

- On entry, in every reading: HTML entities written twice, LaTeX's spaces and line breaks outside formulas, runs of
  thousands of dots, a word glued to the number after it, a speck read as «*» between letters; and the language's
  unit abbreviations whose dot was read as a hyphen («kilog- 50») and abbreviations whose «º» was read as «*».
- Formulas: fractions with braces inside their terms or long terms (inline, «(a) / (b)», when long), nested
  fractions, letter commands around braces, spaced digits around a comma («140 , 2000»), a whole word taken for a
  superscript, «360^°», a superscript with a subscript inside, «$/» between digits; a formula with broken LaTeX is
  kept as read, never drawn as an invented fraction, and goes to review; the LaTeX left in running text outside
  «$…$» goes.
- Bold and italics close and open again around the page's tags, so an italic phrase holding a note's mark stays
  italic; «***this***» is bold italic.
- Line-end hyphens: a number after the hyphen does not continue the word; a hyphen with its space on the wrong side
  joins when the whole word is one the book has.
- Tables keep a cell's alignment and a line break; entities escaped twice are undone.
- The caption under each text page gives each reason once, the changes under the same reason together, and LaTeX
  quoted in a reason as it reads.
- A short line that is one of a list aligned on the left is not centred; the one short text block under the only
  engraving of a page is centred as its caption; a contents line keeps the dot of an abbreviation at its end.
- The type's ceiling follows the block's height (the large titles of 2200 px sheets were too small).
- The 3D book's browser: one fixed profile and one fixed work file, reused in the user's cache, one page at a time;
  a hard ceiling of 60 s per page, past which the browser's whole process group is killed and the page tried again.
  No folder is made per page or per run, and nothing is sent to a trash.
- The search text leaves out the review notices and keeps a contents line's name and number, a table's cells and
  line breaks apart.

### Fixed

- A broken formula inside running text now sends its block to review (the mark was looked for in a JSON dump, which
  writes it escaped, and was never found).

### Checked

- 83 unit tests (33 new) and the bench.
- The equivalence with the generator, as for 0.1: the same reading and the same book data through both, the pages
  compared with the comments of the CSS and the script left out (and the two differences Prelo has had since 0.1:
  the empty icon link, and the label of a caption read by Apple Vision, which names «the main reader»). 1,096 pages
  of 37 books (the pages the generator's last rounds changed, and random pages of each book): all the same, and the
  same review lists. One whole booklet with its 3D book: all its pages, and the sheets at 1100 and 2200 px, the
  engravings of the «+», the search text and the notes, the same pixel for pixel.

## 0.1.0 — 2026-11-27

The first release.
