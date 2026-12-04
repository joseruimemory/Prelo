# Changelog

## 0.2.4 — 2026-12-04

### Fixed

- The caption of a text page said a closing remark of the emendas (`[emendas] coda`) once, at the very end, even when
  only some of the page's reasons carried it: a remark of an older emenda was glued to a newer one that did not have
  it. The pieces now keep the page's order and each remark is said once, after the last piece all of whose reasons
  carry it (a piece that reasons with and without it share stays where it was); a remark in the middle of a reason
  holds only for its own piece. A page whose reasons all carry the same remarks is unchanged.

## 0.2.3 — 2026-12-03

### Added

- An emenda of a block's text may give `"caixa"`: the block's box changes too (a line whose box, as read, began at
  the paragraph indent, which the composer's indent then doubled).

### Fixed

- The cifrão read «§» by MinerU («68§600», «4:000§000», in some 180 pages of the Archivo Rural and the Jornal de
  Horticultura Pratica) is the cifrão again, for a language with `[leitura] cifrao`, as the «φ» already was: only
  where the shape proves an amount (glued to a digit before and to exactly three digits after). A section sign with
  spaces («art. 20 § 4.º») stays, and so does a run of glued table columns with more than one «§», where the amounts
  cannot be told apart. A «§» that MinerU read as a formula of its own between the digits («3» + «^{§}» + «360
  réis», shown as «3<sup>§</sup>360») is the cifrão too, and so are «12,§000» (a stray comma that is not on paper)
  and an amount under a thousand réis with no digit before the sign, in a price column (after dot leaders or at the
  start of a table cell: «1 fogueiro.... §720»).

## 0.2.2 — 2026-12-03

### Added

- A note may have a kind (`"especie"`: «seguranca-e-lei», «ciencia-hoje», «a-nossa-pratica»), which gives its card a
  finer header from `[interface.especies_de_nota]` («Segurança e lei», «Ciência hoje», «A nossa prática» in `pt`); a
  note without one keeps its type's header. An unknown kind stops the build.
- An emenda of a block's text may say `"corrido": true`: the block is a paragraph, however short. A block of under 60
  letters was set as a centred display line (unless it came from a table that was running text), also a two-line
  paragraph of 59 letters.

### Fixed

- A title or subtitle emended by hand with line breaks keeps them, as on paper («ALAMBIQUE COM CAPITEL RECTIFICADOR
  / E DUPLA JUNTA HIDRÁULICA»), and its letter shrinks until each line fits; the breaks were collapsed and the title
  wrapped into three lines. Only emended titles: the reading's are as before.

## 0.2.1 — 2026-11-28

### Fixed

- A block that was only the scanner's watermark («Digitized by Google» at the foot of each page) is dropped whole; it
  was left on the page as an empty block (invisible, but on nearly every page of a scanned periodical), or with only a
  sign of the mark's line («•», «-»), which showed. A sign that was not with the mark stays.
- A contents or price line whose value has the currency sign between its digits («objectos no valor de.. 511$423»,
  also as MinerU's LaTeX, «12\\$640») keeps the value in the number column, with its dot leaders; it went whole into
  the name column, without them.
- The ordinal signs after a number («2.° corte»), used to part a number glued to the next line in a list of values,
  are the language plugin's (`[leitura] sinais_de_ordinal`: «°º» in `pt`, none in `base`).

### Changed

- `base` says `[livro3d] mancha_gravuras = false` explicitly.
- `docs/manifest.md` documents `[emendas] coda`, the closing remark a book's emendas share.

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
  rest of its text too. Listed by page in `revisao/alucinacoes.json`. What depends on the book's language and kind is
  a setting of the plugin chain (`[guarda]`): the model's comments and English mathematics (`comentarios`), English
  in a book in another language (`ingles`), a whole block in another alphabet (`outro_alfabeto`) and demonstrations
  on a rule (`demonstracoes`) are **off in `base`** (an English, Greek or Russian book comes through intact) and on in
  `pt`; the model's markers (`marcadores`) are on in both. MinerU's own debris is always dropped, **silently, without
  a notice**: a block that is only a placeholder for an engraving («[Figure 1]», «[Figure: …]»), only a backslash
  («\\», a page number misread) or only «###».
- **Chinese and Japanese letters inside real words** (for a language plugin with `[leitura] cjk = true`: **off in
  `base`**, on in `pt`) are read again in Apple Vision's lines at their place, and kept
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
- Emendas: `"tipo"` changes a block's type; `"conferido"` (checked on the scan) keeps a block as read by the
  hallucination guard and by the passes that read Apple Vision again (the Chinese letters, the cifrão, the tables
  that are running text). The cleaning on entry (entities, LaTeX debris, the language's abbreviations) and the
  formulas still apply to it, as to every block of the reading. Notes: `"marcar"` narrows the mark to a piece of the
  anchor.
- `[livro3d] mancha_gravuras`: the text block of a re-imposed page holds its engravings (a photograph's light sky).
- The language plugin's lists (`[leitura]`, `[guarda]`, `[emendas]`, `[interface.revisao]`), empty or off in `base` and
  filled in `pt`: the unit abbreviations, the ordinal signs read as «*» and what they become, the superscript letters
  written as signs (`^{a}` as «ª»), the abbreviations of a dictionary's cross-reference and family («V.», «Fam.»), the
  words that make a sentence, the words after a hyphen, the hints of the Chinese letters, and the shape of a change in
  the caption («x» por «y»). A closing remark the reasons of a book share (`[emendas] coda`) is the book's: its
  manifest gives it.

### Changed

- `"pontos_indice": true` in `estilo.json` now spaces the inked dots of a contents page 1.15 em apart, as measured on
  the paper (it was 0.5 em, twice as close as printed); a number gives another step.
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
  a hard ceiling of 60 s per page, past which the browser's whole process group is killed and the page tried again;
  an interrupt (Ctrl-C) kills it too.
  No folder is made per page or per run, and nothing is sent to a trash.
- The search text leaves out the review notices and keeps a contents line's name and number, a table's cells and
  line breaks apart.

### Fixed

- A broken formula inside running text now sends its block to review (the mark was looked for in a JSON dump, which
  writes it escaped, and was never found).

### Checked

- 90 unit tests (40 new: among them an English page and a Greek page through `base` intact, and the same pages
  through `pt` as before) and the bench.
- The equivalence with the generator, as for 0.1: the same reading and the same book data through both, the pages
  compared with the comments of the CSS and the script left out (and the two differences Prelo has had since 0.1:
  the empty icon link, and the label of a caption read by Apple Vision, which names «the main reader»). 1,096 pages
  of 37 books (the pages the generator's last rounds changed, and random pages of each book): all the same, and the
  same review lists. One whole booklet with its 3D book: all its pages, and the sheets at 1100 and 2200 px, the
  engravings of the «+», the search text and the notes, the same pixel for pixel.
  After the guard's settings moved to the profiles, 435 of those pages in 13 books made again: all the same.

## 0.1.0 — 2026-11-27

The first release.
