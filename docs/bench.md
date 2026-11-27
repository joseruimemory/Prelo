# The test bench

```sh
prelo banco                    # every plugin, from the stored readings (seconds)
prelo banco --plugins pt-1930  # one plugin
prelo banco --ler              # also read each page again with Apple Vision
prelo banco --registar         # record the current scores as the reference, after a deliberate change
```

A case is a folder in a plugin's `referencia/`:

| File | What |
|---|---|
| `pagina.jpg` | the scan, or a crop of it |
| `texto.txt` | the right text, as printed, one paragraph per line (line-end hyphens joined) |
| `leituras.json` | the readers' readings of that region, block by block: `{"blocos": [{"visao": …, "basico": …}], "apple_vision": [lines]}` |
| `caso.toml` | where it comes from, its licence, the transcription conventions; `sintetico = true` for a set page that is not a scan, `aviso` for what its score does not show, `colunas = 2` for a page in two columns (Apple Vision's lines are put back in column order) |
| `registo.json` | the recorded scores of the chosen text |

For each case the bench prints whether it is a scan or a synthetic page, the character and word error rates (CER, WER)
of each reading alone and of the text the plugin chain chooses (with the letter-by-letter reading second, and, in the
«AV 2nd» column, with Apple Vision second, as on a book read without the letter-by-letter one), the number of words it
left for review, the warnings of the cases, and writes `banco-resultados/<date-time>/index.html`
and `resultados.json`. It exits with 1 when a chosen text's CER rises more than `--limiar` (0.2 points by default) over
the recorded one, so it can guard every change to the core.

**Public domain only.** The cases of `pt-1870` and `jornal` are regions of the *Jornal de Horticultura Pratica*, vol. III
(Porto, 1872), from the Internet Archive. The 1930s spelling has no reference pages yet that are certainly out of
copyright, so the cases of `pt-1930`, `cartilha` and `base` are **synthetic**: set pages, not scans, in a serif type on
yellowed paper (`tools/pagina_sintetica.py`), read by MinerU and Apple Vision like any scan. The text of the `pt-1930`
and `base` cases is our own; the `cartilha` case sets the first titles of the list «Volumes a publicar» printed in
Cartilhas do Lavrador n.º 44 (1932), as bibliographic data.

**The `pt-1930` score is circular.** The pages reproduce what the real prints showed (the vision model writes
«rápidamente», «frequiente», «emprégo», «governo» where the page says «ràpidamente», «freqüente», «emprêgo», «govêrno»),
but the period word list (`grafia.txt`) and the rule were tuned on these same two pages: their low CER says the rule
does what it was made to do, not how well it reads a real print. Real public-domain pages of the period should
replace them as they become available; the bench prints this warning with their scores.
