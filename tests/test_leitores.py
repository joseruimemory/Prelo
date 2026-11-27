"""The readers made without MinerU: Apple Vision's lines in reading order and as blocks, and the given text laid on
the lines of ink of a page."""
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from fac_simile.leitores.apple_vision import como_blocos, por_colunas
from fac_simile.leitores.texto import blocos_da_pagina, linhas_de_tinta, textos


def linha(t, x0, y0, x1, y1):
    return {"t": t, "bbox": [x0, y0, x1, y1]}


class AppleVision(unittest.TestCase):
    def test_duas_colunas_e_o_filete(self):
        ls = [linha("A CULTURA DAS BATATAS", 0.1, 0.02, 0.9, 0.06),
              linha("Haverá sessenta | de exportação", 0.02, 0.10, 0.98, 0.13),
              linha("n'esta cidade", 0.02, 0.14, 0.48, 0.17), linha("vincias do sul", 0.52, 0.14, 0.98, 0.17),
              linha("hoje na feira", 0.02, 0.18, 0.48, 0.21), linha("guns alqueires", 0.52, 0.18, 0.98, 0.21),
              linha("onde as despejavam", 0.02, 0.22, 0.48, 0.25), linha("centemente", 0.52, 0.22, 0.98, 0.25)]
        self.assertEqual([l["t"] for l in por_colunas(ls)],
                         ["A CULTURA DAS BATATAS", "Haverá sessenta", "n'esta cidade", "hoje na feira", "onde as despejavam",
                          "de exportação", "vincias do sul", "guns alqueires", "centemente"])

    def test_blocos(self):
        ls = [linha("O TITULO", 0.3, 0.05, 0.7, 0.08), linha("Primeira linha do", 0.15, 0.12, 0.9, 0.15),
              linha("paragrafo que acaba.", 0.1, 0.16, 0.5, 0.19), linha("Outro paragrafo", 0.15, 0.20, 0.9, 0.23)]
        b = como_blocos(ls)
        self.assertEqual([x["type"] for x in b], ["paragraph_title", "text", "text"])
        self.assertEqual(b[1]["content"][0]["content"], "Primeira linha do\nparagrafo que acaba.")


class TextoDado(unittest.TestCase):
    def test_paragrafos_nas_linhas_de_tinta(self):
        im = Image.new("RGB", (800, 1000), (236, 228, 210))
        d = ImageDraw.Draw(im)
        for k in range(12):              # twelve lines of «ink»
            d.rectangle((80, 100 + 60 * k, 720 if k not in (3, 11) else 400, 120 + 60 * k), fill=(40, 30, 20))
        ls = linhas_de_tinta(im)
        self.assertEqual(len(ls), 12)
        b = blocos_da_pagina(["a " * 140, "b " * 300], ls)
        self.assertEqual(len(b), 2)
        self.assertLess(b[0]["bbox"][3], b[1]["bbox"][1] + 0.01)
        self.assertEqual(b[0]["content"][0]["content"].split()[0], "a")

    def test_ficheiros_por_pagina(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "p002.txt").write_text("Um.\n\nDois.\n", encoding="utf-8")
            self.assertEqual(textos(Path(d)), {2: ["Um.", "Dois."]})


if __name__ == "__main__":
    unittest.main()
