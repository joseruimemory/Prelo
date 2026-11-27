import unittest

from fac_simile.texto import expoentes, formula, formulas_em_linha, negrito, sem_hifen, tabela, texto


class Texto(unittest.TestCase):
    def test_texto_de_conteudo(self):
        self.assertEqual(texto([{"content": "a"}, {"content": [{"content": "b"}]}, "c"]), "abc")

    def test_hifen_de_fim_de_linha(self):
        self.assertEqual(sem_hifen("desenvolvimen- to"), "desenvolvimento")
        self.assertEqual(sem_hifen("estende-se"), "estende-se")

    def test_cifrao_do_escudo_fica(self):
        self.assertEqual(expoentes("12.000\\$00"), "12.000$00")
        self.assertEqual(expoentes("1$000"), "1$000")
        self.assertEqual(expoentes("$x$"), "x")

    def test_expoentes_e_fraccoes(self):
        self.assertEqual(expoentes("exm.^{a}"), "exm.<sup>a</sup>")
        self.assertEqual(expoentes("\\frac{1}{2}"), "<sup>1</sup>⁄<sub>2</sub>")

    def test_formula_em_texto(self):
        self.assertEqual(formula("\\mathrm{e} = \\mathrm{f} \\times \\mathrm{c}"), "e = f × c")

    def test_cifrao_de_dois_tracos(self):
        self.assertEqual(expoentes("1.095:000\\$\\$000"), "1.095:000$000")

    def test_fraccao_ate_doze(self):
        self.assertEqual(expoentes("\\frac{1000 litros}{1 ha}"), "<sup>1000 litros</sup>⁄<sub>1 ha</sub>")

    def test_formula_espacada_e_quimica(self):
        self.assertEqual(formula("C ^ {1 2} H ^ {1 0}"), "C^{12}H^{10}")
        self.assertEqual(formula("2, 5 0 0"), "2, 500")
        self.assertEqual(formula("x^2"), "x^{2}")

    def test_formula_quadro_e_sinais(self):
        self.assertEqual(formula("\\begin{array}{l} a & b \\\\ c \\end{array}"), "a b\nc")
        self.assertEqual(formula("\\begin{array}{l} a \\\\ c \\end{array}", " "), "a c")
        self.assertEqual(formula("a \\mid b \\therefore c"), "a | b ∴ c")
        self.assertEqual(formula("1 \\dots 9"), "1 … 9")              # never «ṡ»
        self.assertEqual(formula("\\dot{x}"), "ẋ")
        self.assertEqual(formula("\\frac 2 n"), "\\frac{2}{n}")
        self.assertEqual(formula("1 2 \\text{$} 5 0"), "12\\$50")
        self.assertEqual(formula("\\protoxydado"), "protoxydado")     # a word taken for a command stays a word

    def test_formulas_em_linha(self):
        m = {"pages": [{"page_idx": 0, "blocks": [
            {"type": "text", "content": [{"type": "text", "content": "a "}, {"type": "equation_inline", "content": "0 ^ {\\mathrm{m}}"}]},
            {"type": "table", "content": [{"type": "table_body", "content": "<td><eq>x^2</eq></td>"}]},
            {"type": "text", "content": [{"type": "text", "content": "o $H_2O$ e 10\\$00"}]},
            {"type": "equation", "content": "x^2"}]}]}
        formulas_em_linha(m)
        b = m["pages"][0]["blocks"]
        self.assertEqual(b[0]["content"][1]["content"], "0^{m}")
        self.assertEqual(b[1]["content"][0]["content"], "<td>x^{2}</td>")
        self.assertEqual(b[2]["content"][0]["content"], "o H_{2}O e 10\\$00")
        self.assertEqual(b[3]["content"], "x^2")                     # a block formula is the composer's

    def test_negrito(self):
        self.assertEqual(negrito("o **Trigo** e (**) nota"), "o <strong>Trigo</strong> e (**) nota")
        self.assertEqual(negrito("(***) texto **x**"), "(***) texto <strong>x</strong>")
        self.assertEqual(negrito("**a *Fragaria* b**"), "<strong>a *Fragaria* b</strong>")       # italics inside
        self.assertEqual(negrito("***Fragaria* vesca**"), "<strong>*Fragaria* vesca</strong>")
        self.assertEqual(negrito("**&quot;Vinho&quot;**"), "<strong>&quot;Vinho&quot;</strong>")   # escaped quotes

    def test_tabela_so_etiquetas_de_tabela(self):
        h = tabela('<table><tr><td colspan="2" onclick="x()">a &gt; b<script>z</script></td></tr></table>')
        self.assertIn('<td colspan="2">', h)
        self.assertNotIn("onclick", h)
        self.assertNotIn("<script>", h)
        self.assertIn("a &gt; b", h)


if __name__ == "__main__":
    unittest.main()
