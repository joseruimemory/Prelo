import unittest

from fac_simile.banco import casos, cer, distancia, escolher, wer
from fac_simile.plugins import Cadeia


class Banco(unittest.TestCase):
    def test_distancia(self):
        self.assertEqual(distancia("tambem", "também"), 1)
        self.assertEqual(distancia(["a", "b"], ["a", "c", "b"]), 1)

    def test_taxas(self):
        self.assertEqual(cer("abc", "abc"), 0)
        self.assertAlmostEqual(wer("um dois três", "um dous três"), 1 / 3)

    def test_cada_plugin_tem_casos(self):
        com = {c.plugin for c in casos()}
        self.assertTrue({"base", "pt-1870", "pt-1930", "jornal", "cartilha"} <= com, com)

    def test_a_escolha_nao_e_pior_do_que_a_visao_nos_casos_de_1872(self):
        for caso in casos(["jornal", "pt-1870"]):
            escolhido, _ = escolher(caso, Cadeia.de(caso.plugin))
            visao = "\n".join(b["visao"] for b in caso.leituras["blocos"])
            self.assertLessEqual(cer(caso.texto, escolhido), cer(caso.texto, visao), caso.nome)


if __name__ == "__main__":
    unittest.main()
