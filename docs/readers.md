# Readers

## MinerU (optional, external)

[MinerU](https://github.com/opendatalab/MinerU) reads a PDF into blocks with their boxes. Prelo uses two of its
backends, through its command line only (it is never imported, nor shipped):

| Reading | MinerU | Strength | Weakness |
|---|---|---|---|
| `visao` | `mineru-kit parse … --tier standard --ocr-mode ocr` (vision-language model) | letters, layout, tables, formulas | modernises spelling (systema → sistema, êste → este) |
| `basico` | `mineru-kit parse … --tier basic --ocr-mode ocr` (pipeline, letter by letter) | the printed spelling | letters (PorUgaI, deveriarn) |

Set `FACSIMILE_MINERU` to the `mineru-kit` command (default: the one on the PATH) and, if MinerU needs an environment
(model caches, telemetry off), `FACSIMILE_MINERU_ENV` to a shell file to source first. Each reading lands in
`leituras/mineru-<name>/` as MinerU leaves it (`middle_json.json`, `images/`). Runs are heavy: at low priority, one at a
time (`ler` refuses to start while another MinerU runs; `--forcar` overrides). MinerU's licence is Apache 2.0 with
additional terms (a commercial licence above 100 million monthly users or USD 20 million monthly revenue; an online
service built on it must say that it uses MinerU). The generated pages already credit it under each page.

## Apple Vision (macOS)

`leitores/swift/ler_vision.swift`, compiled with `swiftc` on first use into `~/Library/Caches/fac-simile/`
(`FACSIMILE_VISION` points to a prebuilt one). It prints the lines of each image with their boxes and confidence.
Languages: `FACSIMILE_VISION_LINGUAS` (default `pt-PT,pt-BR`); language correction off with
`FACSIMILE_VISION_CORRECCAO=0`. Used for the captions the main reader missed, as the second reading (or, with the
letter-by-letter one, the third opinion) on accents in `pt-1930`, and by the bench (`--ler`). `prelo ler <book>
--leituras apple-vision` reads every page ahead of time into the cache and writes `leituras/apple-vision/middle_json.json`:
its lines put in reading order (on a page in two columns Apple Vision mixes the columns line by line, and may join two
lines across a printed rule; the gutter is found and the columns read one after the other) and grouped into blocks.
Without a MinerU reading, that is the book's base reading. It has no engravings nor tables: those want MinerU, or
emendas.

## The given text (no reader)

`prelo ler <book> --leituras texto --texto <folder>`: the folder holds the text of each page, `p001.txt`, `p002.txt` …
(any name whose digits are the page number), one paragraph per line. The lines of ink are found on the scan (in two
columns when the page has a gutter, a printed rule between them or not), and the paragraphs are laid on them in
reading order, each taking its share of the letters. The result, `leituras/texto/middle_json.json`, is the base reading
when there is no other. Good for running text; the example in `examples/jornal-1872/` is made this way.

## Tesseract and OpenCV (optional)

Only to decide whether a page is printed sideways, and which way (`composicao.deitadas`): OpenCV measures the ink
(`pip install -e ".[deitadas]"`), Tesseract reads the page turned both ways (`brew install tesseract`, `apt install
tesseract-ocr`). Without either, every page is upright, and `gerar` says so once.

## Google Chrome or Chromium (optional)

To photograph the text pages for the 3D book (headless). Found in the usual places or on the PATH; `FACSIMILE_CHROME`
points to another. Without one, `gerar` leaves the 3D book out and says so.

## Adding a reader

A reader is any program that leaves a MinerU-like `middle_json.json`: `{"pages": [{"page_idx": 0, "blocks": [{"type":
"text", "bbox": [x0, y0, x1, y1], "content": [{"type": "text", "content": "…"}]}]}]}`, boxes in fractions of the page.
Point the manifest's `[leituras] visao` (or `basico`) at it. Without MinerU, the base reading is looked for in
`leituras/apple-vision/` and then `leituras/texto/`.
