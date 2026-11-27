"""End to end on a tiny made-up book: two pages, a vision reading written by hand, an emenda, a known misreading of
the collection, a blank page. Only the facsimile and the PDF (the 3D book needs a headless browser)."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw

from fac_simile import livro as _livro
from fac_simile.entrada import encadernar
from fac_simile.cli import principal
from fac_simile.gerar import gerar, retocar_texto


def bloco(tipo, bb, t):
    return {"type": tipo, "bbox": bb, "content": [{"type": "text", "content": t}]}


class Gerar(unittest.TestCase):
    def test_livro_minimo(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for n in (1, 2, 3):
                im = Image.new("RGB", (600, 840), (240, 232, 214))
                ImageDraw.Draw(im).text((60, 60), f"pagina {n}", fill=(40, 30, 20))
                im.save(d / f"p{n}.jpg")
            encadernar([d / "p1.jpg", d / "p2.jpg", d / "p3.jpg"], d / "teste.pdf")
            mj = {"pages": [
                {"page_idx": 0, "blocks": [bloco("doc_title", [0.1, 0.05, 0.9, 0.1], "Cartilhas do Laprador"),
                                           bloco("text", [0.1, 0.12, 0.9, 0.5], "Êste é o texto lido, com um erro: dolor branco.")]},
                {"page_idx": 1, "blocks": [bloco("text", [0.1, 0.1, 0.9, 0.5], "Uma assinatura a lápis.")]},
                {"page_idx": 2, "blocks": [bloco("text", [0.1, 0.1, 0.9, 0.5], "A última página, quási vazia.")]}]}
            (d / "leituras" / "mineru-visao").mkdir(parents=True)
            (d / "leituras" / "mineru-visao" / "middle_json.json").write_text(json.dumps(mj))
            (d / "emendas.json").write_text(json.dumps([{"pagina": 1, "bloco": 1, "texto": "Êste é o texto lido, com *bolor* branco.",
                                                         "porque": "«bolor» no papel"}]))
            _livro.escrever(d, {"id": "teste", "titulo": "Teste", "plugin": "cartilha", "pdf": "teste.pdf",
                                "composicao": {"deitadas": False}, "paginas": {"brancas": [2]}})
            s = gerar(d, d / "sitio", saidas=("fac-simile", "pdf"))
            p1 = (s / "fac-simile" / "index.html").read_text(encoding="utf-8")
            self.assertTrue("Cartilhas do Lavrador" in p1, "the collection's known misreading")
            self.assertIn("<em>bolor</em>", p1)                  # the emenda, in italics
            self.assertIn("Emenda à mão: «bolor» no papel", p1)
            self.assertIn('lang="pt"', p1)
            self.assertNotIn("Uma assinatura", p1)               # the blank page
            pdf = pdfium.PdfDocument(str(s / "teste.pdf"))
            self.assertIn("bolor branco", pdf[0].get_textpage().get_text_range())
            self.assertEqual(pdf[1].get_textpage().get_text_range().strip(), "")
            # a short book has its pages on the index and each in its own file, for the 3D book
            self.assertTrue(all((s / "fac-simile" / f"p00{n}.html").exists() for n in (1, 2, 3)))

    def test_sem_leitura_uma_mensagem_e_nao_um_traceback(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            Image.new("RGB", (300, 420), (240, 232, 214)).save(d / "p1.jpg")
            encadernar([d / "p1.jpg"], d / "teste.pdf")
            _livro.escrever(d, {"id": "teste", "titulo": "Teste", "plugin": "base", "pdf": "teste.pdf"})
            erro = io.StringIO()
            with contextlib.redirect_stderr(erro), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as e:
                principal(["gerar", str(d)])
            self.assertEqual(e.exception.code, 2)
            self.assertIn("no reading of this book yet", erro.getvalue())
            self.assertNotIn("Traceback", erro.getvalue())


class Argumentos(unittest.TestCase):
    def erro(self, argv):
        e = io.StringIO()
        with contextlib.redirect_stderr(e), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as s:
            principal(argv)
        self.assertNotEqual(s.exception.code, 0)
        self.assertNotIn("Traceback", e.getvalue())
        return e.getvalue()

    def test_mensagens_claras(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("not a page", self.erro(["gerar", d, "--paginas", "abc"]))
            self.assertIn("the outputs are", self.erro(["gerar", d, "--so", "xpto"]))
            self.assertIn("not found", self.erro(["novo", str(Path(d) / "x"), "--plugin", "inexistente"]))
            self.assertFalse((Path(d) / "x").exists())
            self.assertIn("no plugin", self.erro(["banco", "--plugins", "inexistente", "--saida", d]))


class Correccoes(unittest.TestCase):
    def test_so_no_texto(self):
        doc = '<p title="dolor">dolor &amp; c.</p><script>const dolor = 1;</script><style>.dolor{}</style>'
        fora = retocar_texto(doc, [("dolor", "bolor"), ("& c.", "&c.")])
        self.assertEqual(fora, '<p title="dolor">bolor &amp;c.</p><script>const dolor = 1;</script><style>.dolor{}</style>')


class Manifesto(unittest.TestCase):
    def test_ficheiros_pelo_nome_sem_extensao(self):
        lv = _livro.Livro(Path("/livro"), {"ficheiros": {"emendas": "emendas-2.json"}})
        self.assertEqual(lv.dados_do_livro("emendas.json"), Path("/livro/emendas-2.json"))
        self.assertEqual(lv.dados_do_livro("notas.json"), Path("/livro/notas.json"))


if __name__ == "__main__":
    unittest.main()
