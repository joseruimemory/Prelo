# Third-party software

## Used as libraries (Python)

| Package | Licence | What for |
|---|---|---|
| pypdfium2 (PDFium) | Apache-2.0 / BSD-3-Clause | reading and writing PDFs, the text layer |
| Pillow | MIT-CMU (HPND) | images |
| NumPy | BSD-3-Clause | images |
| opencv-python-headless (optional, the `deitadas` extra) | Apache-2.0 | finding pages printed sideways (without it, every page is upright) |

## Called as external programs (not included)

| Program | Licence | What for |
|---|---|---|
| MinerU | Apache-2.0 with additional terms (see its LICENSE.md: a separate commercial licence above 100 million monthly active users or USD 20 million monthly revenue; online services built on it must state that they use MinerU) | the main reader |
| Tesseract (optional) | Apache-2.0 | the orientation of pages printed sideways (without it, every page is upright) |
| Google Chrome / Chromium (optional) | proprietary / BSD-3-Clause | photographing the text pages for the 3D book (without it, no 3D book) |
| Apple Vision (macOS, optional) | part of the operating system | a reader without MinerU, the second reading on accents, captions, the bench |

## Loaded by the viewer

| Library | Licence | Where from |
|---|---|---|
| three.js 0.160.0 | MIT | cdn.jsdelivr.net, with a Subresource Integrity hash |
| Old Standard TT, Inter (fonts) | SIL Open Font License 1.1 | Google Fonts |
