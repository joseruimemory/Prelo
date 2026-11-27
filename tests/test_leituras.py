import unittest
from types import SimpleNamespace

from fac_simile.plugins import Cadeia


def ctx_para(cadeia, linhas_vision=(), segunda="basico"):
    return SimpleNamespace(cadeia=cadeia, revisao=[], pagina_atual=1, segunda=segunda,
                           vision={"1": [{"t": l} for l in linhas_vision]})


class Periodo1870(unittest.TestCase):
    def setUp(self):
        self.c = Cadeia.de("pt-1870")

    def juntar(self, basico, visao):
        return self.c.chamar("juntar_leituras", basico, visao, ctx_para(self.c))

    def test_a_grafia_do_papel_fica(self):
        self.assertEqual(self.juntar("a successiva reproducção", "a successiva reprodução"), "a successiva reproducção")
        self.assertEqual(self.juntar("De dous modos differentes", "De dous modos diferentes"), "De dous modos differentes")

    def test_o_erro_de_letra_e_da_visao(self):
        self.assertEqual(self.juntar("em geral acultura da Batata", "em geral a cultura da Batata"), "em geral a cultura da Batata")

    def test_menos_acentos_ganha(self):
        self.assertEqual(self.juntar("torñando", "tornando"), "tornando")
        self.assertEqual(self.juntar("tambem", "também"), "tambem")

    def test_outro_alfabeto(self):
        self.assertEqual(self.juntar("a terra", "a 创建"), "a terra")


class Periodo1930(unittest.TestCase):
    def setUp(self):
        self.c = Cadeia.de("pt-1930")

    def test_a_visao_e_a_base(self):
        ctx = ctx_para(self.c)
        self.assertEqual(self.c.chamar("juntar_leituras", "A terra é bôa", "A terra e boa", ctx), "A terra e boa")

    def test_a_digitalizacao_decide_pelo_apple_vision(self):
        ctx = ctx_para(self.c, ["que caïram as chuvas"])
        self.assertEqual(self.c.chamar("juntar_leituras", "que caïram", "que caíram", ctx), "que caïram")
        self.assertEqual(ctx.revisao, [])

    def test_forma_do_periodo(self):
        ctx = ctx_para(self.c)
        self.assertEqual(self.c.chamar("juntar_leituras", "sôbre tudo", "sobre tudo", ctx), "sôbre tudo")

    def test_sem_decisao_fica_a_visao_e_vai_para_revisao(self):
        ctx = ctx_para(self.c)
        self.assertEqual(self.c.chamar("juntar_leituras", "familia", "família", ctx), "família")
        self.assertEqual(ctx.revisao[0]["basico"], "familia")

    def test_apple_vision_como_segunda_leitura(self):
        # a book without the letter-by-letter reading: Apple Vision's lines are the second reading, and no third
        # opinion is asked of it (it would always agree with itself)
        ctx = ctx_para(self.c, ["aínda é fàcilmente"], segunda="apple-vision")
        self.assertEqual(self.c.chamar("juntar_leituras", "aínda é facilmente", "ainda é fácilmente", ctx), "aínda é fácilmente")
        self.assertEqual([r["basico"] for r in ctx.revisao], ["facilmente"])

    def test_sem_escolha_a_visao_fica_como_foi_lida(self):
        ctx = ctx_para(self.c, segunda="apple-vision")
        lida = "o desenvolvimen-\nto da terra"
        self.assertEqual(self.c.chamar("juntar_leituras", "o desenvolvimento da terra", lida, ctx), lida)


if __name__ == "__main__":
    unittest.main()
