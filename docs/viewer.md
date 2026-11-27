# The 3D book

`visor/index.html`, copied into every site by `prelo gerar` (with `tema.css` and `icones.svg`). It opens a book of
the site with `?livro=<id>`, reading `../livros/<id>/livro.json`; without it, the first book on the shelf. It needs a
web server (browsers do not let three.js read images from `file://`): `prelo servir <site>`.

- **The page**: each sheet is a mesh of points (45 × 19) with links that do not stretch, stiffness to bending (more
  across than along), resistance to twisting, gravity, the stacks underneath, and the memory of the paper that makes it
  settle flat. The point taken follows the mouse in an arc around the spine; a click or the arrow keys turn from the
  lower corner; nothing moves unless it is taken. A rigid cover is a plate that turns around the spine.
- **The magnifier** (`L`): a band the width of a column, at 1.7× (the wheel changes it from 1.4 to 4), taken from the
  2200 px pages; it follows the columns measured in `colunas.json` (or in the ink when there is none).
- **The «+»** on every engraving: the crop at the scan's own resolution, with its caption; wheel or pinch to zoom, drag
  to move, double click for actual size, Esc to close.
- **Notes**: the anchored word has a tinted ground; a click opens the card.
- **Search** in the book (`pesquisa.json`) or in every book on the shelf, without accents and with the old and the
  modern spelling under one key.
- **Go to a page** (`G`) and the **contents** (the page in `indice`).
- **The shelf** (`biblioteca.json`): spines at the same scale (height and thickness in cm), in the style each collection
  gives (`nova-iorque`, `pele`, `tela`, `livreto`, `caixa-de-arquivo`), a library card on hover, and the book flying
  from the shelf to the reading place.
- **Citation**: the title in the bar copies the reference in NP 405-1, APA or Chicago.
- **Language**: every word of the interface comes from the `[visor]` table of the book's plugins (English in `base`,
  European Portuguese in `pt`), which the generator writes into `livro.json` and `biblioteca.json` as `interface`, with
  `lingua` for the page's `lang`. A plugin for another language only needs its own `[visor]` table.

Links a reader can share: `?livro=<id>` (a book of the site), `#p=<page>` (a page of the PDF), `?pesquisa=<word>`
(opens the search with that word; add `&todos` to search every book on the shelf), `?ampliar=<file>[,<zoom>]` (an
engraving from `ampliadas/`, open in the zoom view).

three.js 0.160.0 (MIT) is loaded from jsDelivr with an SRI hash (`sha384-61S/Nu32S3E5+n+KpCOTb2eRYps6fVKm+9Gz1QBvSePFthb46f063Aa/qe/lykFZ`,
in the import map's `integrity`). The site's name, in the header and on the cards, is `nome` in `visor/biblioteca.json`.
