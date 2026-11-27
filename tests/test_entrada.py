import json
import tempfile
import unittest
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

from fac_simile import livro as _livro
from fac_simile.entrada import encadernar, novo, paginas_de_exportacao, paginas_do_copista


def imagem(f: Path, cor=200):
    Image.new("RGB", (300, 420), (cor, cor, cor)).save(f, quality=90)


class Entrada(unittest.TestCase):
    def test_livro_do_copista_pela_ordem_de_leitura(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "pages").mkdir()
            for n in ("c0001", "c0002-L", "c0002-R", "c0003", "c0004-L", "c0004-R"):
                imagem(d / "pages" / f"{n}.jpg")
            book = {"title": "Um Livro", "captures": [
                {"id": "c0001", "role": "frontCover", "pages": [{"file": "pages/c0001.jpg"}]},
                {"id": "c0003", "role": "backCover", "pages": [{"file": "pages/c0003.jpg"}]},
                {"id": "c0002", "role": "page", "pages": [{"file": "pages/c0002-L.jpg"}, {"file": "pages/c0002-R.jpg"}]},
                {"id": "c0004", "role": "page", "pages": [{"file": "pages/c0004-L.jpg"}, {"file": "pages/c0004-R.jpg"}]}]}
            (d / "book.json").write_text(json.dumps(book))
            fs, titulo = paginas_do_copista(d)
            self.assertEqual([f.stem for f in fs], ["c0001", "c0002-L", "c0002-R", "c0004-L", "c0004-R", "c0003"])
            self.assertEqual(titulo, "Um Livro")
            alvo = Path(d) / "livro"
            m = novo(alvo, d, None, "cartilha")
            lv = _livro.abrir(alvo)
            self.assertEqual(lv.titulo, "Um Livro")
            self.assertEqual(lv.plugin, "cartilha")
            self.assertEqual(len(pdfium.PdfDocument(str(lv.pdf))), 6)
            self.assertEqual(len(list((alvo / "paginas").iterdir())), 6)
            self.assertTrue(m.exists())

    def test_exportacao_do_copista(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for n in ("livro-cover", "livro-0001", "livro-0002", "livro-back-cover"):
                imagem(d / f"{n}.jpg")
            self.assertEqual([f.stem for f in paginas_de_exportacao(d)], ["livro-cover", "livro-0001", "livro-0002", "livro-back-cover"])

    def test_encadernar_sem_recomprimir(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            imagem(d / "a.jpg", 120)
            pdf = encadernar([d / "a.jpg"], d / "a.pdf")
            pg = pdfium.PdfDocument(str(pdf))[0]
            objs = list(pg.get_objects())
            self.assertEqual(len(objs), 1)
            self.assertEqual(objs[0].get_filters(), ["DCTDecode"])


if __name__ == "__main__":
    unittest.main()
