# The book manifest: `fac-simile.toml`

At the root of each book folder. Paths are relative to the book folder. Only `titulo` and `plugin` matter at first;
`prelo novo` writes a starting one.

```toml
id = "o-morangueiro"                    # the folder name on the site (default: from the title)
titulo = "Cartilhas do Lavrador n.os 87-88 · Cultura do Morangueiro · 1938"
plugin = "cartilha"                     # the first link of the plugin chain
fonte = "digitised by …"                # shown under each scan
nota = "Read by MinerU; not yet reviewed. "   # the facsimile index's note
pdf = "o-morangueiro.pdf"               # default: <id>.pdf
titulo_estante = "…"                    # optional: the title on the shelf and in the 3D book, if not «titulo»
titulo_barra = "…"                      # optional: the title in the 3D book's bar

[leituras]
visao = "leituras/mineru-visao/middle_json.json"      # the defaults
basico = ""                             # "" : read by the vision backend only
apple_vision = "leituras/apple-vision/vision.json"     # the Apple Vision cache
usar = ["visao", "basico"]              # optional: overrides the period plugin's choice, for «ler» and «gerar»
                                        # (visao, basico, apple-vision, texto)

[paginas]
brancas = [10, 16]                      # pages left blank (a former owner's signature, the other side showing through)
direitas = [3]                          # pages the sideways detector got wrong: upright
deitadas = { "465" = -90 }              # pages it missed: turned (-90: the top of the text to the left)

[notas]
autor = "…"                             # the name on the editor's notes

[colecao]
numero = "87-88"                        # the book's number in its collection

[composicao]                            # overrides of the plugins' settings
sublinhados = true

[livro3d]
primeira = 2                            # first and last page of the 3D book (0 = the last; -1 = the one before)
ultima = -1
capa = "pagina"                         # «pagina»: the first and last pages; «pdf:N»: page N of the PDF (0-based)
guarda = "pdf:3"                        # an endpaper, so the first page falls on the right
proporcao = 1.58                        # height / width, when the cover does not give it
# (a volume scanned with its binding first, as the Internet Archive's: capa = "pdf:0", guarda = "pdf:3", proporcao)
paginar = true                          # re-impose the pages with equal margins
colunas = true                          # measure two columns for the magnifier
capa_a_cores = true                     # the cover's own «+» stays in colour
papel = "#F6DFC1"                       # tint the pages to this paper
indice = 70                             # the page of the printed contents (the «Índice» button)
proveniencia = "…"                      # a note on the copy

[estante]
estilo = "caixa-de-arquivo"
cota = "634.75 CAR 87-88"

[referencia]                            # the bibliographic record (see hooks.md)
tipo = "livro"
titulo = "O morangueiro"
ano = 1938
[[referencia.autores]]
apelido = "Almeida"
nomes = "A. de"

[ficheiros]                             # optional: other names for the book's own files, by their stem
emendas = "emendas-revistas.json"       # (emendas, notas, italicos, negritos, fotografias, correccoes, estilo)
```

The book's own files, beside the manifest: `emendas.json`, `correccoes.tsv`, `italicos.json`, `negritos.json`,
`fotografias.json`, `notas.json` ([stages.md](stages.md), stage 4), and `estilo.json`, the book's own style:
`{"legendas_redondas": true}` sets the captions upright, as on its paper (they are italic by default, as in the
periodical); `{"pontos_indice": true}` draws the dot leaders of a contents page as printed, inked dots spaced (or
the dots' step in em, measured on the paper: `1.15`); `{"titulos_redondos": true}` sets titles and subtitles without
bold; `{"negrito_entradas": [first, last]}` sets the entries of a dictionary in bold on those pages.

A closing remark that a book's emendas share, said in many of their reasons («(checked against the scan)»), is said
once, at the end of the caption under the text page, when the manifest gives its shape as a regular expression (if
only some of the page's reasons carry it, the reasons keep their order and the remark is said once, after the last
piece all of whose reasons carry it; a remark in the middle of a reason holds only for its own piece):

```toml
[emendas]
coda = '\s*\((?:checked against the scan|read again by hand)[^()]*\)'
```

The language plugin says how one change is written in a reason, to join the changes under the same reason
(`troca`, `separador`: in `pt`, «x» por «y»).
