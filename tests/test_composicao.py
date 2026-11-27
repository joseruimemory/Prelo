"""The second set of corrections ported from the Biblioteca's generator: a paragraph read twice, photographs on the
page's paper, and what the composer draws (emended captions, bold, notes in tables, a book's style, the «Pág.» of a
contents page, dot leaders with their step, block formulas)."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from fac_simile import livro as _livro
from fac_simile.blocos import desdobrar
from fac_simile.entrada import encadernar
from fac_simile.gerar import gerar
from fac_simile.imagens import papel_em_volta, tinta


def t(bb, s, **kw):
    return {"type": "text", "bbox": bb, "content": [{"type": "text", "content": s}], **kw}


class Desdobrar(unittest.TestCase):
    def test_caixas_que_so_se_tocam_nao_se_cortam(self):
        a = t([0.1, 0.10, 0.9, 0.20], "F. vesca, var. alpina de fruto pequeno e muito perfumado.")
        b = t([0.1, 0.197, 0.9, 0.30], "F. vesca, var. semperflorens que dá fruto todo o ano.")
        self.assertEqual(desdobrar([a, b])[1]["content"][0]["content"], b["content"][0]["content"])

    def test_paragrafo_lido_duas_vezes(self):
        a = t([0.1, 0.10, 0.9, 0.14], "Até meados de Julho, pouco mais")
        b = t([0.1, 0.10, 0.5, 0.40], "Até meados de Julho, pouco mais ou menos, todos os estolhos se cortam ou se deixam")
        fora = desdobrar([a, b])
        self.assertEqual(fora[1]["content"][0]["content"], "ou menos, todos os estolhos se cortam ou se deixam")
        self.assertEqual(fora[1]["bbox"][1], 0.14)

    def test_dentro_do_primeiro_a_caixa_nao_se_inverte(self):
        a = t([0.1, 0.10, 0.9, 0.50], "Até meados de Julho, pouco mais ou menos")
        b = t([0.1, 0.12, 0.5, 0.30], "Até meados de Julho, pouco mais ou menos, todos os estolhos")
        bb = desdobrar([a, b])[1]["bbox"]
        self.assertLess(bb[1], bb[3])

    def test_o_emendado_tambem_se_corta(self):
        a = t([0.1, 0.10, 0.9, 0.14], "Até meados de Julho, pouco mais")
        b = t([0.1, 0.10, 0.5, 0.40], "Até meados de Julho, pouco mais ou menos", emenda="porque")
        self.assertEqual(desdobrar([a, b])[1]["content"][0]["content"], "ou menos")


class Fotografias(unittest.TestCase):
    def test_o_papel_mede_se_a_volta_e_o_cinzento_fica(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            pagina = Image.new("L", (1000, 1400), 235)
            ImageDraw.Draw(pagina).rectangle((300, 300, 700, 700), fill=160)
            Image.new("RGB", (400, 400), (160, 160, 160)).save(d / "foto.jpg", quality=95)
            papel = papel_em_volta(pagina, [0.3, 0.214, 0.7, 0.5])
            self.assertAlmostEqual(papel, 235, delta=1)
            tinta(d / "foto.jpg", d / "a.png", foto=True, papel_pagina=papel)
            alfa = np.asarray(Image.open(d / "a.png"))[..., 3] / 255
            self.assertAlmostEqual(float(np.median(alfa)), (1 - 160 / 235) / (1 - 0x22 / 0xEB), delta=0.02)


class Composicao(unittest.TestCase):
    def test_o_que_o_compositor_desenha(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            Image.new("RGB", (600, 840), (240, 232, 214)).save(d / "p1.jpg")
            encadernar([d / "p1.jpg"], d / "t.pdf")
            Image.new("RGB", (60, 60), (30, 30, 30)).save(d / "g.jpg")
            mj = {"pages": [{"page_idx": 0, "blocks": [
                {"type": "image", "bbox": [0.1, 0.05, 0.5, 0.2], "content": [
                    {"type": "image_body", "bbox": [0.1, 0.05, 0.5, 0.18], "image_path": "g.jpg"},
                    {"type": "image_caption", "bbox": [0.1, 0.18, 0.5, 0.2], "content": "Fig. 1 — Morangueiro"}]},
                {"type": "table", "bbox": [0.1, 0.25, 0.9, 0.4], "content": [
                    {"type": "table_body", "bbox": [0.1, 0.25, 0.9, 0.4], "content": "<table><tr><td>**Total**</td><td>Uriuas 1.9</td></tr></table>"}]},
                {"type": "index", "bbox": [0.1, 0.45, 0.9, 0.6], "content": [{"type": "text", "content": "x"}]},
                {"type": "equation", "bbox": [0.1, 0.65, 0.9, 0.7], "content": "\\begin{array}{l} a \\\\ b \\end{array}"},
                {"type": "text", "bbox": [0.1, 0.72, 0.9, 0.8], "content": [{"type": "text", "content": "**Primeiro** parágrafo do capítulo, que começa em negrito, como no papel."}]}]}]}
            (d / "leituras" / "mineru-visao").mkdir(parents=True)
            (d / "leituras" / "mineru-visao" / "middle_json.json").write_text(json.dumps(mj))
            Image.open(d / "g.jpg").save(d / "leituras" / "mineru-visao" / "g.jpg")
            (d / "emendas.json").write_text(json.dumps([
                {"pagina": 1, "bloco": 0, "legenda": 1, "texto": "Fig. 1 — *Fragaria vesca*", "porque": "o itálico do papel"},
                {"pagina": 1, "bloco": 2, "linhas": ["Pág.", "Capítulo I .... 5", "", "Capítulo II .... 9"], "porque": "o índice"},
                {"pagina": 1, "caixa": [0.1, 0.62, 0.9, 0.63], "tipo": "pontos", "passo": 0.012, "porque": "os pontos cerrados"}]))
            (d / "notas.json").write_text(json.dumps([{"pagina": 1, "ancora": "Uriuas", "tipo": "edicao", "texto": "[sic]"}]))
            (d / "estilo.json").write_text(json.dumps({"legendas_redondas": True}))
            _livro.escrever(d, {"id": "t", "titulo": "T", "plugin": "pt", "pdf": "t.pdf", "composicao": {"deitadas": False}})
            s = gerar(d, d / "sitio", saidas=("fac-simile",))
            h = (s / "fac-simile" / "p001.html").read_text(encoding="utf-8")
            self.assertIn("<em>Fragaria vesca</em>", h)                       # the emended caption
            self.assertIn("Emenda à mão: o itálico do papel", h)
            self.assertIn("<strong>Total</strong>", h)                        # bold in a table
            self.assertIn('data-nota="0">Uriuas</mark>', h)                   # a note anchored in a table
            estilo = h.index(".legenda span, .rodape span { font-style: normal; }")   # the book's style, over the default
            self.assertGreater(estilo, h.index(".legenda span, .rodape span { text-align: center; font-style: italic; }"))
            self.assertIn('justify-content:flex-end"><em style="font-size:.75em">Pág.</em>', h)
            self.assertIn('<div class="item" style="height:.7em"></div>', h)
            self.assertIn("background-size:1.50% 100%", h)                   # the dots' own step
            self.assertIn('style="white-space:pre-line;text-align:center;hyphens:none">a\nb', h)
            self.assertIn('<span class="recuo"><strong>Primeiro</strong>', h)


if __name__ == "__main__":
    unittest.main()
