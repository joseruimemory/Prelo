import tempfile
import textwrap
import unittest
from pathlib import Path

from fac_simile.plugins import Cadeia, ErroPlugin


class Plugins(unittest.TestCase):
    def test_cadeia_da_cartilha(self):
        c = Cadeia.de("cartilha")
        self.assertEqual(c.nomes, ["cartilha", "pt-1930", "pt", "base"])
        self.assertEqual([p.tipo for p in c.plugins], ["coleccao", "periodo", "lingua", "base"])

    def test_cadeia_do_jornal(self):
        self.assertEqual(Cadeia.de("jornal").nomes, ["jornal", "pt-1870", "pt", "base"])

    def test_opcoes_juntas_a_mais_especifica_ganha(self):
        c = Cadeia.de("cartilha")
        self.assertTrue(c.opcao("livro3d.paginar"))          # cartilha
        self.assertTrue(c.opcao("livro3d.tratar_gravuras"))  # base
        self.assertEqual(c.opcao("lingua.codigo"), "pt")      # pt over base
        self.assertEqual(c.opcao("interface.pagina"), "Página {n}")
        self.assertIsNone(c.opcao("nao.existe"))

    def test_ficheiros_de_todos_os_elos(self):
        c = Cadeia.de("cartilha")
        self.assertEqual([f.name for f in c.ficheiros("leituras-conhecidas.tsv")], ["leituras-conhecidas.tsv"])
        self.assertEqual(Cadeia.de("jornal").ficheiros("leituras-conhecidas.tsv"), [])

    def test_gancho_com_seguinte(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "meu"
            p.mkdir()
            (p / "perfil.toml").write_text('nome = "meu"\ntipo = "coleccao"\nherda = "pt"\n')
            (p / "regras.py").write_text(textwrap.dedent('''
                def chave_palavra(w, seguinte):
                    return "<" + seguinte(w) + ">"
            '''))
            c = Cadeia.de("meu", extra=[Path(d)])
            self.assertEqual(c.chamar("chave_palavra", "Pharmácia"), "<farmacia>")

    def test_plugin_que_falta(self):
        with self.assertRaises(ErroPlugin):
            Cadeia.de("nao-existe")


if __name__ == "__main__":
    unittest.main()
