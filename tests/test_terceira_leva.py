"""The third set of corrections ported from the Biblioteca's generator (0.2): what MinerU leaves in the text
(entities, LaTeX debris, unit abbreviations, glued numbers), broken formulas, bold and italics over tags, the guard
against what the reading model invents, Chinese letters inside words, the cifrão read as a comma, tables that are
running text, what the composer and the site draw (lists, lone captions, dictionary entries, the review marks and
the caption's reasons), the notes' «marcar», and the 3D book's one browser profile with its hard ceiling."""
import json
import os
import stat
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from fac_simile import alucinacoes as A
from fac_simile.cifrao import sem_cifrao
from fac_simile.compor import entrada_a_negrito, legenda_solta, listas_a_esquerda, sem_guia
from fac_simile.contexto import Contexto
from fac_simile.corridas import corrida_em_blocos, tabela_corrida
from fac_simile.notas import com_notas, notas_na_tabela
from fac_simile.plugins import Cadeia
from fac_simile.sitio import estilo_do_livro, legenda
from fac_simile.texto import (ESTRAGADA, abreviaturas, cifrao_seccao, descolado, enfase, expoentes, formula,
                              formulas_em_linha, legivel, limpar_leitura, sem_hifen, tabela, texto)


class _Livro:
    dados: dict = {}

    def secao(self, nome):
        return dict(self.dados.get(nome, {}))


def ctx_de(plugin="pt-1870", **kw):
    ctx = Contexto(_Livro(), Cadeia.de(plugin), Path("."))
    for k, v in kw.items():
        setattr(ctx, k, v)
    return ctx


def t(bb, s, **kw):
    return {"type": "text", "bbox": bb, "content": [{"type": "text", "content": s}], **kw}


def pagina(*blocos):
    return {"pages": [{"page_idx": 0, "blocks": list(blocos)}]}


class Limpeza(unittest.TestCase):
    def test_entidades_e_restos_do_latex(self):
        m = pagina(t([0, 0, 1, .1], "d&#x27;ella"), t([0, .1, 1, .2], "grumo.\\ 380 e regular*andamento"),
                   {"type": "table", "bbox": [0, .2, 1, .3], "content": [{"type": "table_body", "content": "<tr><td>a &gt; b \\\\</td></tr>"}]},
                   t([0, .3, 1, .4], "Trigo" + " ." * 300 + " 12"))
        limpar_leitura(m, ctx_de())
        b = m["pages"][0]["blocks"]
        self.assertEqual(texto(b[0]["content"]), "d'ella")
        self.assertEqual(texto(b[1]["content"]), "grumo. 380 e regular andamento")
        self.assertEqual(b[2]["content"][0]["content"], "<tr><td>a &gt; b</td></tr>")   # a table keeps its entities
        self.assertLess(texto(b[3]["content"]).count("."), 20)                          # the model repeating itself

    def test_o_que_e_da_lingua(self):
        m = pagina(t([0, 0, 1, .1], "Cast.*-Branco, kilog- 50, 95φ000 e kilog 240"))
        limpar_leitura(m, ctx_de())
        self.assertEqual(texto(m["pages"][0]["blocks"][0]["content"]), "Cast.º-Branco, kilog. 50, 95$000 e kilog. 240")
        m = pagina(t([0, 0, 1, .1], "Cast.*-Branco e 95φ000"))
        limpar_leitura(m, ctx_de("base"))                       # a language that does not say so: left as read
        self.assertEqual(texto(m["pages"][0]["blocks"][0]["content"]), "Cast.*-Branco e 95φ000")

    def test_cifrao_lido_seccao(self):
        # the cifrão read «§» (Archivo Rural, Jornal de Horticultura Pratica): only glued to digits, three after
        self.assertEqual(cifrao_seccao("por 2§800, 2§900 e 4:000§000 reis; ....68§600"),
                         "por 2$800, 2$900 e 4:000$000 reis; ....68$600")
        for fica in ("art. 20 § 4.º", "L. 1 § 41", "§ unico", "103§3000 (réis)", "27§76740§61351§531", "2§70",
                     "4.197:411§ 100 reis", "(Continuado de pag. §197)", "10,§3000", "§ 116.º"):
            self.assertEqual(cifrao_seccao(fica), fica)
        # a stray comma before the sign, and an amount under a thousand réis in a price column
        self.assertEqual(cifrao_seccao("72,§000 reis; 1 fogueiro.... §720"), "72$000 reis; 1 fogueiro.... \\$720")
        self.assertEqual(cifrao_seccao("<td>milho.</td><td>§440 reis</td>", tabela=True), "<td>milho.</td><td>\\$440 reis</td>")
        self.assertEqual(expoentes("1 fogueiro.... \\$720"), "1 fogueiro.... $720")   # kept, though no digit before
        self.assertEqual(cifrao_seccao("3§360\n_______\n4§100"), "3\\$360\n_______\n4\\$100")   # LaTeX signs about
        self.assertEqual(cifrao_seccao("<td>4§450</td><td>x_1</td>", tabela=True), "<td>4$450</td><td>x_1</td>")
        m = pagina(t([0, 0, 1, .1], "Premio de 60§000 réis, art. 3 § 2.º"),
                   {"type": "table", "bbox": [0, .1, 1, .2], "content": [{"type": "table_body", "content": "<tr><td>1§300</td></tr>"}]})
        limpar_leitura(m, ctx_de())
        b = m["pages"][0]["blocks"]
        self.assertEqual(texto(b[0]["content"]), "Premio de 60$000 réis, art. 3 § 2.º")
        self.assertEqual(b[1]["content"][0]["content"], "<tr><td>1$300</td></tr>")
        # the «§» read as a formula of its own between the digits («3» + «^{§}» + «360 réis»)
        pecas = [{"type": "text", "content": "cada uma.... 3"}, {"type": "equation_inline", "content": "^{§}"},
                 {"type": "text", "content": "360 réis e 2"}, {"type": "equation_inline", "content": "^{§}"},
                 {"type": "text", "content": "36 réis"}]
        m = pagina({"type": "text", "bbox": [0, 0, 1, .1], "content": pecas})
        limpar_leitura(m, ctx_de())
        b = m["pages"][0]["blocks"][0]["content"]
        self.assertEqual([x["type"] for x in b], ["text", "text", "text", "equation_inline", "text"])
        self.assertEqual(texto(b[:3]), "cada uma.... 3$360 réis e 2")
        m = pagina(t([0, 0, 1, .1], "Premio de 60§000 réis"))
        limpar_leitura(m, ctx_de("base"))                       # a language without the cifrão: left as read
        self.assertEqual(texto(m["pages"][0]["blocks"][0]["content"]), "Premio de 60§000 réis")

    def test_abreviaturas_e_numeros_colados(self):
        u = ["kilog", "kilogr", "met"]
        self.assertEqual(abreviaturas("1/2 kilog-</td>", u), "1/2 kilog.</td>")
        self.assertEqual(abreviaturas("met- tidas", u), "met- tidas")             # a broken word, not a unit
        self.assertEqual(descolado("kilog260 e Humidade100,0"), "kilog 260 e Humidade 100,0")
        self.assertEqual(descolado("0,fr50 e frac12"), "0,fr50 e frac12")

    def test_hifen(self):
        ctx = ctx_de(vocab={"rarissimas": 3})
        self.assertEqual(sem_hifen("interroga- 48"), "interroga- 48")              # a number does not go on with the word
        self.assertEqual(sem_hifen("lu- 1ea"), "lu1ea")                            # a misread letter does
        self.assertEqual(sem_hifen("ra -rissimas e no -vas", ctx), "rarissimas e no -vas")
        self.assertEqual(sem_hifen("kilog- 280", ctx), "kilog. 280")


class Formulas(unittest.TestCase):
    def test_fraccoes_compridas_e_encaixadas(self):
        self.assertEqual(expoentes("\\frac{n×(\\frac{n}{n+l})}{100}"), "<sup>n×(<sup>n</sup>⁄<sub>n+l</sub>)</sup>⁄<sub>100</sub>")
        self.assertIn("<sup>P</sup>⁄<sub>P+P'-P'''</sub>", expoentes("D=\\frac{P}{P+P'-P'''}"))

    def test_expoentes_que_nao_o_sao(self):
        self.assertEqual(expoentes("c^{unseguido}"), "cunseguido")
        self.assertEqual(expoentes("360^°"), "360°")
        self.assertEqual(expoentes("13,03^{v_{s}}"), "13,03<sup>v<sub>s</sub></sup>")
        self.assertEqual(expoentes("49$/400"), "49$400")

    def test_formula_com_chavetas_dentro_e_numeros(self):
        self.assertEqual(expoentes(formula("\\mathrm{C^{16}H^{12}O^{2}}")), "C<sup>16</sup>H<sup>12</sup>O<sup>2</sup>")
        self.assertEqual(formula("140 , 2000"), "140,2000")
        self.assertEqual(formula("Touro\\ bragancez"), "Touro bragancez")

    def test_formula_estragada_fica_como_lida(self):
        f = formula("c = 6 3 6 6 , ^ {1} 1 9 8 / \\cos B = 6 3 6 9 , ^ {1} 3 4 1 / 0 . 9 9 9 5")
        self.assertTrue(f.endswith(ESTRAGADA))
        self.assertIn("6366,¹198", f)
        self.assertIn("6369,¹341", f)
        self.assertNotIn("⁄", expoentes(f))                                        # no invented fraction
        g = formula("\\frac{a = b \\quad c}{d}")                                   # a «\quad» inside a term
        self.assertTrue(g.endswith(ESTRAGADA) and "/" in g and "frac" not in g)

    def test_fraccao_comprida_corre_na_linha(self):
        self.assertEqual(formula("\\frac{40 \\cdot 1000 + 25}{6 \\cdot 3 + 1000000}"), "(40 · 1000 + 25) / (6 · 3 + 1000000)")

    def test_no_texto_corrido(self):
        m = pagina({"type": "text", "bbox": [0, 0, 1, .1], "content": [
            {"type": "text", "content": "Ferro ....\\protoxydado, DICOTYLEDON\\planta, "},
            {"type": "equation_inline", "content": "6 3 6 6 , ^ {1} 1 9 8"}, {"type": "equation_inline", "content": "95 \\phi 000"}]})
        formulas_em_linha(m, "rever isto", cifrao=True)
        b = m["pages"][0]["blocks"][0]
        self.assertEqual(b["rever"], "rever isto")
        self.assertNotIn(ESTRAGADA, texto(b["content"]))
        self.assertIn("Ferro ....protoxydado, DICOTYLEDON planta", texto(b["content"]))
        self.assertIn("95\\$000", texto(b["content"]))


class Enfase(unittest.TestCase):
    def test_italico_por_cima_de_uma_marca(self):
        h = enfase('*a nota; <mark class="ancora edicao" data-nota="0">que</mark> segue*', italico=True)
        self.assertEqual(h, '<em>a nota; </em><mark class="ancora edicao" data-nota="0"><em>que</em></mark><em> segue</em>')

    def test_negrito_italico_e_chamadas(self):
        self.assertEqual(enfase("***Assinatura do autor***", italico=True), "<strong><em>Assinatura do autor</em></strong>")
        self.assertEqual(enfase("**a *Fragaria* b**", italico=True), "<strong>a <em>Fragaria</em> b</strong>")
        self.assertEqual(enfase("veja-se (**) e (***)"), "veja-se (**) e (***)")

    def test_tabela_com_quebra_alinhamento_e_entidades(self):
        h = tabela('<table><tr><td align="left">primeira linha<br>segunda linha</td><td>&amp;gt; 3</td></tr></table>')
        self.assertEqual(h, '<table><tr><td align="left">primeira linha<br>segunda linha</td><td>&gt; 3</td></tr></table>')

    def test_latex_citado_numa_legenda(self):
        self.assertEqual(legivel("«2.^{a}» por «2.ª» e «\\$38\\$08»", {"a": "ª"}), "«2.ª» por «2.ª» e «$38$08»")


class Guarda(unittest.TestCase):
    def test_suspeitas(self):
        self.assertEqual(A.suspeita("The provided image is not clearly legible."), ("comentario", {}))
        self.assertTrue(A.grave(A.suspeita("The provided image is not clearly legible.")))
        en = A.suspeita("This is the text of the page which has been read with the image")
        self.assertEqual(en[0], "ingles")
        self.assertFalse(A.grave(en))
        self.assertIsNone(A.suspeita("This is the text of the page which has been read with the image", outra_lingua=False))
        self.assertEqual(A.suspeita(" ".join(str(a) for a in range(2010, 2030)), ano=1872)[0], "serie_anos")
        self.assertEqual(A.suspeita("a man who has been called " * 40)[0], "repeticao")

    def test_laco_cortado(self):
        t_, k = A.sem_repeticao("Indice: Rosa, Lilaz, " + "Hyacinthus candicans " * 40 + "fim")
        self.assertEqual(t_, "Indice: Rosa, Lilaz, Hyacinthus candicans fim")
        self.assertEqual(k, 78)

    def test_blocos(self):
        ctx = ctx_de(vocab={"estrume": 5, "cavallo": 3, "terra": 4})
        bl = [t([0, 0, 1, .1], "[No text]"), t([0, .1, 1, .2], "O estrume [Illegible] de cavallo"),
              t([0, .2, 1, .3], "∴ m = 3/2"), t([0, .3, 1, .4], "[Figure 1]"),
              t([0, .4, 1, .5], "O estrume do cavallo e a terra, como se vê."),
              t([0, .5, 1, .6], "This is what the image shows, the page is blank", emenda="lido à mão"),
              t([0, .6, 1, .7], "To be or not to be, that is the question which has been asked", conferido="o Hamlet")]
        fora = A.sem_alucinacoes(bl, 3, ctx)
        self.assertEqual([b["type"] for b in fora], ["duvida", "text", "duvida", "text", "text", "text"])
        self.assertEqual(fora[0]["chave"], "marcador_bloco")
        self.assertEqual(texto(fora[1]["content"]), "O estrume de cavallo")
        self.assertTrue(fora[1]["rever"])
        self.assertEqual(fora[2]["chave"], "demonstracao")
        self.assertNotIn("rever", fora[5])                                        # checked on the scan
        self.assertEqual(len(ctx.alucinacoes[3]), 3)

    def test_pagina_ilegivel(self):
        ctx = ctx_de(vocab={})
        bl = [t([0, 0, 1, .1], "The provided image is not clearly legible."), t([0, .1, 1, .2], "I cannot read this page."),
              t([0, .2, 1, .3], "XORIBAHAI ab scopiojo")]
        self.assertEqual([b["type"] for b in A.sem_alucinacoes(bl, 1, ctx)], ["duvida"] * 3)

    def test_letras_chinesas_no_meio_de_uma_palavra(self):
        ctx = ctx_de(vocab={"creação": 4, "nossa": 9, "dos": 30, "animaes": 5})
        linhas = lambda bb: [{"t": "a nossa creação dos animaes", "bbox": [0, 0, 1, .1]}]  # noqa: E731
        fora = A.sem_cjk([t([0, 0, 1, .1], "a nossa 创建ação dos animaes")], 1, linhas, ctx)
        self.assertEqual(texto(fora[0]["content"]), "a nossa creação dos animaes")
        fora = A.sem_cjk([t([0, 0, 1, .1], "a nossa 创建ação dos animaes")], 1, lambda bb: [], ctx)
        self.assertEqual(texto(fora[0]["content"]), "a nossa [?] dos animaes")      # never a cut word: «ação»
        self.assertTrue(fora[0]["rever"])
        fora = A.sem_cjk([t([0, 0, 1, .1], "1. 用 H2 的物质")], 1, lambda bb: [], ctx)
        self.assertEqual(fora[0]["type"], "duvida")


class GuardaPorLingua(unittest.TestCase):
    """What depends on the book's language is a setting: off in ``base``, on in ``pt``."""

    def test_uma_pagina_inglesa_passa_inteira_na_base(self):
        ctx = ctx_de("base", vocab={})
        bl = [t([0, 0, 1, .1], "The page is torn at the corner, and the image of the plant is lost."),
              t([0, .1, 1, .2], "Rule 1. Sow thinly, and we have the best crop."),
              t([0, .2, 1, .3], "Therefore the gardener who has been patient will reap the reward.")]
        fora = A.sem_alucinacoes(bl, 1, ctx)
        self.assertEqual(fora, bl)
        self.assertEqual(ctx.alucinacoes, {})

    def test_uma_pagina_grega_passa_inteira_na_base(self):
        ctx = ctx_de("base", vocab={})
        bl = [t([0, 0, 1, .1], "Ἐν ἀρχῇ ἦν ὁ λόγος, καὶ ὁ λόγος ἦν πρὸς τὸν θεόν, καὶ θεὸς ἦν ὁ λόγος."),
              t([0, .1, 1, .2], "Περὶ φυτῶν ἱστορία, βιβλίον πρῶτον, κεφάλαιον δεύτερον.")]
        self.assertEqual(A.sem_alucinacoes(bl, 1, ctx), bl)
        self.assertEqual(A.sem_cjk(bl, 1, lambda bb: [], ctx), bl)

    def test_em_portugues_fica_como_era(self):
        ctx = ctx_de("pt", vocab={})
        bl = [t([0, 0, 1, .1], "The page is torn at the corner, and the image of the plant is lost."),
              t([0, .1, 1, .2], "Ἐν ἀρχῇ ἦν ὁ λόγος, καὶ ὁ λόγος ἦν πρὸς τὸν θεόν, καὶ θεὸς ἦν ὁ λόγος.")]
        self.assertEqual([b["chave"] for b in A.sem_alucinacoes(bl, 1, ctx)], ["comentario", "outro_alfabeto"])

    def test_o_laco_com_maior_e_menor_que_nao_sao_etiquetas(self):
        t_, k = A.sem_repeticao("a > b " + "rosa branca " * 40 + "< c")
        self.assertEqual(t_, "a > b rosa branca < c")
        self.assertEqual(k, 78)
        t_, k = A.sem_repeticao("<td>x > y</td><td>" + "rosa " * 40 + "</td>")
        self.assertEqual((t_, k), ("<td>x > y</td><td>rosa </td>", 39))

    def test_conferido_fica_como_lido(self):
        ctx = ctx_de(vocab={"creação": 4, "nossa": 9})
        b = t([0, 0, 1, .1], "a nossa 创建ação custa 15,5000 [No text]", conferido="visto na digitalização")
        linhas = lambda bb: [{"t": "a nossa creação custa 15$000", "bbox": [0, 0, 1, .1]}]  # noqa: E731
        self.assertEqual(A.sem_alucinacoes([b], 1, ctx), [b])
        self.assertEqual(A.sem_cjk([b], 1, linhas, ctx), [b])
        self.assertEqual(sem_cifrao([b], 1, linhas, ctx), [b])

    def test_ordinais_e_remissoes_sao_da_lingua(self):
        self.assertEqual(legivel("«2.^{a}»"), "«2.a»")
        self.assertEqual(legivel("«2.^{a}»", {"a": "ª"}), "«2.ª»")
        m = pagina(t([0, 0, 1, .1], "Cast.*-Branco"))
        limpar_leitura(m, ctx_de("pt"))
        self.assertEqual(texto(m["pages"][0]["blocks"][0]["content"]), "Cast.º-Branco")
        pt, base = ctx_de("pt", estilo={"negrito_entradas": [1, 9]}), ctx_de("base", estilo={"negrito_entradas": [1, 9]})
        antes = "Faz-chorar. — V Caha-xio"            # a complete cross-reference, in Portuguese
        self.assertEqual(entrada_a_negrito("Coca.— V Ipadú", 2, pt, antes), "**Coca**.— V Ipadú")
        self.assertEqual(entrada_a_negrito("Coca.— V Ipadú", 2, base, antes), "Coca.— V Ipadú")


class Marca(unittest.TestCase):
    def test_o_bloco_que_era_so_a_marca_sai_inteiro(self):
        from fac_simile.blocos import sem_marca
        pe = {"type": "footer", "bbox": [0.65, 0.95, 0.86, 0.98], "content": [{"type": "text", "content": "Digitized by Google"}]}
        colada = t([0.1, 0.5, 0.9, 0.6], "e este facto. Digitized by Google")
        vazio = t([0.1, 0.7, 0.9, 0.8], "")
        sinal = t([0.6, 0.95, 0.9, 0.98], "Digitized by Google •")
        sinal_do_livro = t([0.1, 0.85, 0.9, 0.9], "•")
        fora = sem_marca([pe, colada, vazio, sinal, sinal_do_livro])
        # an empty block of the reading, and a sign that was not with the mark, stay
        self.assertEqual([texto(b["content"]) for b in fora], ["e este facto.", "", "•"])


class Ordinais(unittest.TestCase):
    def test_o_numero_colado_ao_ordinal_da_linha_seguinte(self):
        from fac_simile.corridas import em_linhas
        self.assertEqual(em_linhas("Feno 1002.° corte", "°º"), "Feno 100\n2.° corte")
        self.assertEqual(em_linhas("Feno 1002.° corte"), "Feno 1002.° corte")      # without the language's signs


class IndiceComCifrao(unittest.TestCase):
    def test_o_valor_com_cifrao_fica_na_coluna_do_numero(self):
        from fac_simile import livro as _livro
        from fac_simile.entrada import encadernar
        from fac_simile.gerar import gerar
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            Image.new("RGB", (600, 840), (240, 232, 214)).save(d / "p1.jpg")
            encadernar([d / "p1.jpg"], d / "teste.pdf")
            linhas = ["Do Choupal, objectos no valor de.. 511$423", "estiva a 40 reis .. 12\\$640", "Cevada .... 45", "Trigo ...."]
            mj = pagina({"type": "index", "bbox": [0.1, 0.1, 0.9, 0.5], "content": [{"type": "text", "content": l} for l in linhas]})
            (d / "leituras" / "mineru-visao").mkdir(parents=True)
            (d / "leituras" / "mineru-visao" / "middle_json.json").write_text(json.dumps(mj))
            _livro.escrever(d, {"id": "teste", "titulo": "Teste", "plugin": "pt-1870", "pdf": "teste.pdf",
                                "composicao": {"deitadas": False, "filetes": False}})
            h = (gerar(d, d / "sitio", saidas=("fac-simile",)) / "fac-simile" / "p001.html").read_text(encoding="utf-8")
            self.assertIn("<i>Do Choupal, objectos no valor de</i><b></b><em>511$423</em>", h)
            self.assertIn("<i>estiva a 40 reis</i><b></b><em>12$640</em>", h)
            self.assertIn("<i>Cevada</i><b></b><em>45</em>", h)


class Interromper(unittest.TestCase):
    def test_ctrl_c_nao_deixa_o_chrome_vivo(self):
        import signal
        from fac_simile.saidas import livro3d
        d = Path(tempfile.mkdtemp())
        antes = {k: os.environ.get(k) for k in ("XDG_CACHE_HOME", "FACSIMILE_CHROME")}
        try:
            os.environ["XDG_CACHE_HOME"] = str(d / "cache")
            f = d / "chrome"
            f.write_text(f"#!/bin/sh\necho $$ > {d / 'pid'}\nsleep 30\n")
            f.chmod(f.stat().st_mode | stat.S_IEXEC)
            os.environ["FACSIMILE_CHROME"] = str(f)

            def interromper(*_):
                raise KeyboardInterrupt
            velho = signal.signal(signal.SIGALRM, interromper)
            signal.alarm(2)
            try:
                with self.assertRaises(KeyboardInterrupt):
                    livro3d.correr_chrome(["--dump-dom", "x"], livro3d.perfil_chrome(), tentativas=1, tecto=30)
            finally:
                signal.alarm(0)
                signal.signal(signal.SIGALRM, velho)
            with self.assertRaises(ProcessLookupError):
                os.kill(int((d / "pid").read_text()), 0)
        finally:
            for k, v in antes.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


class Cifrao(unittest.TestCase):
    def test_so_se_troca_com_prova(self):
        ctx = ctx_de()
        linhas = lambda bb: [{"t": "15$000 e 1125300", "bbox": [0, 0, 1, .1]}]  # noqa: E731
        fora = sem_cifrao([t([0, 0, 1, .1], "custa 15,5000 e 112,500 reis")], 4, linhas, ctx)
        self.assertEqual(texto(fora[0]["content"]), "custa 15$000 e 112,500 reis")   # 500 is not 300: it stays
        self.assertIn("112,500", fora[0]["rever"])
        self.assertEqual([x["fica"] for x in ctx.cifroes], ["15$000", None])
        sem = sem_cifrao([t([0, 0, 1, .1], "custa 15,5000")], 4, lambda bb: [], ctx)
        self.assertEqual(texto(sem[0]["content"]), "custa 15,5000")              # no proof: not guessed
        base = ctx_de("base")
        self.assertEqual(sem_cifrao([t([0, 0, 1, .1], "15,5000")], 4, linhas, base)[0], t([0, 0, 1, .1], "15,5000"))


class Corridas(unittest.TestCase):
    def test_tabela_que_e_texto(self):
        prosa = "Esta planta cresce nos terrenos humidos e frescos das serras, onde floresce na primavera. " * 4
        b = {"type": "table", "bbox": [0, 0, 1, 1], "content": [{"type": "table_body", "content": f"<table><tr><td>{prosa}</td><td>{prosa}</td></tr></table>"}]}
        self.assertEqual(len(tabela_corrida(b)), 2)
        n = {"type": "table", "bbox": [0, 0, 1, 1], "content": [{"type": "table_body", "content": "<table><tr><td>12</td><td>34</td></tr></table>"}]}
        self.assertIsNone(tabela_corrida(n))

    def test_sem_as_linhas_do_papel(self):
        self.assertEqual(corrida_em_blocos("humidos.Herva vivaz", [0, 0, .5, 1], [], {}), [("humidos. Herva vivaz", [0, 0, .5, 1])])


class Composicao(unittest.TestCase):
    def test_lista_a_esquerda_e_legenda_solta(self):
        bl = [t([0.1, 0.1, 0.3, 0.12], "Adubo A"), t([0.1, 0.13, 0.5, 0.15], "Adubo B, mais comprido"), t([0.1, 0.16, 0.4, 0.18], "Adubo C médio")]
        self.assertEqual(len(listas_a_esquerda(bl)), 3)
        img = [0.2, 0.1, 0.8, 0.5]
        leg = t([0.25, 0.52, 0.75, 0.56], "Fig. 3 — A planta")
        self.assertEqual(legenda_solta([{"type": "image", "bbox": img}, leg], [img]), id(leg))

    def test_pontos_de_guia_e_abreviatura(self):
        ctx = ctx_de()
        self.assertEqual(sem_guia("Trigo... kilog.", ctx), "Trigo... kilog.")
        self.assertEqual(sem_guia("Cevada.......", ctx), "Cevada")

    def test_entrada_de_dicionario(self):
        ctx = ctx_de(estilo={"negrito_entradas": [10, 20]})
        self.assertEqual(entrada_a_negrito("Alleluia.—Mikania drastica", 12, ctx), "**Alleluia**.—Mikania drastica")
        self.assertEqual(entrada_a_negrito("Existem duas especies.—V. Milho", 12, ctx), "Existem duas especies.—V. Milho")
        self.assertEqual(entrada_a_negrito("Alleluia.—Mikania drastica", 30, ctx), "Alleluia.—Mikania drastica")
        self.assertEqual(entrada_a_negrito("Liliaceas.— Herva", 12, ctx, "Fam. das"), "Liliaceas.— Herva")   # it goes on

    def test_legenda_dos_porques(self):
        from fac_simile.compor import Pagina
        ctx = ctx_de()
        p = Pagina(1, 1.0, "", [], [], 0, [], ["a leitura conferida: «x» por «y»", "a leitura conferida: «z» por «w»",
                                               "a leitura conferida: «x» por «y»"], rever=["uma dúvida", "uma dúvida"])
        h = legenda(p, ctx)
        self.assertEqual(h, ' · Emenda à mão: a leitura conferida: «x» por «y», «z» por «w» <span class="por-rever">· <b>Por rever:</b> uma dúvida</span>')

    def test_coda_so_dos_porques_que_a_tem(self):
        # (4 Dez 2026) a coda de uma emenda não se cola ao fim de outra que não a tem; se todas a têm, diz-se uma vez, no fim
        from fac_simile.compor import Pagina
        ctx = ctx_de()
        ctx.livro.dados = {"emendas": {"coda": r"\s*\(depois de um verificador[^()]*(?:\([^()]*\))?\)"}}
        c = " (depois de um verificador (27 Nov 2026))"
        p = Pagina(1, 1.0, "", [], [], 0, [], ["impresso a negrito" + c, "a contracapa: «Lavrador»", "impresso a negrito" + c])
        self.assertEqual(legenda(p, ctx), " · Emenda à mão: impresso a negrito (depois de um verificador (27 Nov 2026)); a contracapa: «Lavrador»")
        p = Pagina(1, 1.0, "", [], [], 0, [], ["impresso a negrito" + c, "a contracapa: «Lavrador»" + c])
        self.assertEqual(legenda(p, ctx), " · Emenda à mão: impresso a negrito; a contracapa: «Lavrador» (depois de um verificador (27 Nov 2026))")
        # the changes under the same reason stay together, under the reason, with the remarks of any of them
        p = Pagina(1, 1.0, "", [], [], 0, [], ["a leitura conferida: «x» por «y»" + c, "a leitura conferida: «z» por «w»", "impresso a negrito"])
        self.assertEqual(legenda(p, ctx), " · Emenda à mão: a leitura conferida: «x» por «y», «z» por «w» (depois de um verificador (27 Nov 2026)); impresso a negrito")
        # a piece that reasons with and without the remark share keeps its place, and the remark goes after the last piece
        # all of whose reasons carry it (Cartilha n.os 87-88, p. 50)
        p = Pagina(1, 1.0, "", [], [], 0, [], ["a grafia de 1938; conferido na digitalização", "a leitura conferida: «p» por «q»; conferido na digitalização" + c])
        self.assertEqual(legenda(p, ctx), " · Emenda à mão: a grafia de 1938; conferido na digitalização; a leitura conferida: «p» por «q» (depois de um verificador (27 Nov 2026))")
        # a remark in the middle of a reason holds only for its own piece
        p = Pagina(1, 1.0, "", [], [], 0, [], ["impresso a negrito" + c + "; os outros títulos sem negrito", "a capa"])
        self.assertEqual(legenda(p, ctx), " · Emenda à mão: impresso a negrito (depois de um verificador (27 Nov 2026)); os outros títulos sem negrito; a capa")

    def test_estilo_do_livro(self):
        css = estilo_do_livro(ctx_de(estilo={"pontos_indice": True, "titulos_redondos": True}))
        self.assertIn("background-size: 1.15em .3em", css)
        self.assertIn(".titulo, .subtitulo { font-weight: 400; }", css)


class Notas(unittest.TestCase):
    def test_marcar_so_um_pedaco(self):
        ctx = ctx_de(notas=[{"pagina": 1, "ancora": "â porta", "marcar": "â", "tipo": "edicao", "texto": "[sic]"}])
        h = com_notas("deu-se â porta", 1, set(), ctx)
        self.assertEqual(h, 'deu-se <mark class="ancora edicao" data-nota="0">â</mark> porta')
        h = notas_na_tabela("<td>deu-se â porta</td>", 1, set(), ctx)
        self.assertEqual(h, '<td>deu-se <mark class="ancora edicao" data-nota="0">â</mark> porta</td>')

    def test_especie_da_nota(self):
        from fac_simile.notas import cartao
        ctx = ctx_de(plugin="pt", notas=[{"pagina": 1, "ancora": "x", "tipo": "ciencia", "especie": "seguranca-e-lei", "texto": "t"},
                                         {"pagina": 1, "ancora": "y", "tipo": "ciencia", "texto": "t"}])
        self.assertIn("<b>Segurança e lei</b>", cartao(0, ctx))
        self.assertIn("<b>Nota científica</b>", cartao(1, ctx))


class Gerar(unittest.TestCase):
    def test_o_que_o_modelo_inventou_so_se_ve_na_revisao(self):
        from fac_simile import livro as _livro
        from fac_simile.entrada import encadernar
        from fac_simile.gerar import gerar
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            Image.new("RGB", (600, 840), (240, 232, 214)).save(d / "p1.jpg")
            encadernar([d / "p1.jpg"], d / "teste.pdf")
            mj = pagina(t([0.1, 0.1, 0.9, 0.2], "[No text]"),
                        t([0.1, 0.3, 0.9, 0.5], "b) Nos terrenos leves o estrume de cavallo serve melhor, como se vê adiante."),
                        t([0.1, 0.6, 0.9, 0.7], "To be or not to be, that is the question which has been asked"))
            (d / "leituras" / "mineru-visao").mkdir(parents=True)
            (d / "leituras" / "mineru-visao" / "middle_json.json").write_text(json.dumps(mj))
            (d / "emendas.json").write_text(json.dumps([{"pagina": 1, "bloco": 2, "conferido": True, "porque": "o Hamlet, conferido"}]))
            _livro.escrever(d, {"id": "teste", "titulo": "Teste", "plugin": "pt-1870", "pdf": "teste.pdf",
                                "composicao": {"deitadas": False, "filetes": False}})
            s = gerar(d, d / "sitio", saidas=("fac-simile",))
            h = (s / "fac-simile" / "p001.html").read_text(encoding="utf-8")
            self.assertIn('class="b duvida"', h)
            self.assertIn("Leitura posta de parte: o modelo não leu este bloco", h)
            self.assertIn('<span class="por-rever">· <b>Por rever:</b> o modelo de leitura inventou texto num bloco', h)
            self.assertIn(".b.duvida, .por-rever { display: none; }", h)
            self.assertIn('classList.add("rever-modo")', h)
            self.assertIn("To be or not to be", h)                                  # checked: shown, not marked
            al = json.loads((s / "revisao" / "alucinacoes.json").read_text(encoding="utf-8"))
            self.assertEqual([e["tirado"] for e in al["1"]], [True])


class EmendasDeForma(unittest.TestCase):
    """A title emended in lines keeps its breaks; an emenda with «corrido» keeps a short block a paragraph (3 Dec 2026)."""
    def gerar_pagina(self, blocos, emendas):
        from fac_simile import livro as _livro
        from fac_simile.entrada import encadernar
        from fac_simile.gerar import gerar
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            Image.new("RGB", (600, 840), (240, 232, 214)).save(d / "p1.jpg")
            encadernar([d / "p1.jpg"], d / "teste.pdf")
            (d / "leituras" / "mineru-visao").mkdir(parents=True)
            (d / "leituras" / "mineru-visao" / "middle_json.json").write_text(json.dumps(pagina(*blocos)))
            (d / "emendas.json").write_text(json.dumps(emendas))
            _livro.escrever(d, {"id": "teste", "titulo": "Teste", "plugin": "pt-1930", "pdf": "teste.pdf",
                                "composicao": {"deitadas": False, "filetes": False}})
            s = gerar(d, d / "sitio", saidas=("fac-simile",))
            return (s / "fac-simile" / "p001.html").read_text(encoding="utf-8")

    def test_o_titulo_emendado_parte_onde_o_papel_parte(self):
        titulo = {"type": "paragraph_title", "bbox": [0.27, 0.5, 0.8, 0.55],
                  "content": [{"type": "text", "content": "ALAMBIQUE COM CAPITEL RECTIFICADOR E DUPLA JUNTA HIDRÁULICA"}]}
        corpo = t([0.1, 0.6, 0.9, 0.8], "Êste alambique oferece numerosas vantagens sôbre o alambique ordinário, pois permite obter aguardente.")
        h = self.gerar_pagina([titulo, corpo], [{"pagina": 1, "bloco": 0, "porque": "o título em duas linhas",
                                                  "texto": "ALAMBIQUE COM CAPITEL RECTIFICADOR\nE DUPLA JUNTA HIDRÁULICA"}])
        self.assertIn('<span style="white-space:pre">ALAMBIQUE COM CAPITEL RECTIFICADOR\nE DUPLA JUNTA HIDRÁULICA</span>', h)
        h = self.gerar_pagina([titulo, corpo], [])                     # the reading's title: as before
        self.assertNotIn("white-space:pre\"", h)

    def test_corrido_e_paragrafo_por_curto_que_seja(self):
        curto = t([0.1, 0.7, 0.9, 0.76], "No preço da assinatura está já incluido o porte do correio.")
        h = self.gerar_pagina([curto], [])
        self.assertIn('class="b linha"', h)                             # under 60 letters: a display line
        h = self.gerar_pagina([curto], [{"pagina": 1, "bloco": 0, "corrido": True, "porque": "um parágrafo",
                                         "texto": "No preço da assinatura está já incluido o porte do correio."}])
        self.assertNotIn('class="b linha"', h)
        self.assertIn('class="b corpo"', h)

    def test_a_emenda_muda_a_caixa(self):
        linha = t([0.257, 0.818, 0.891, 0.846], "Vedadas as juntas por qualquer dos processos")
        e = {"pagina": 1, "bloco": 0, "corrido": True, "porque": "a caixa na margem", "texto": "Vedadas as juntas por qualquer dos processos"}
        self.assertIn('left:25.70%', self.gerar_pagina([linha], [e]))
        h = self.gerar_pagina([linha], [dict(e, caixa=[0.202, 0.818, 0.891, 0.846])])
        self.assertIn('left:20.20%', h)
        self.assertNotIn('left:25.70%', h)


class Folhas(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.antes = {k: os.environ.get(k) for k in ("XDG_CACHE_HOME", "FACSIMILE_CHROME", "FACSIMILE_CHROME_PERFIL")}
        os.environ["XDG_CACHE_HOME"] = str(self.d / "cache")
        os.environ.pop("FACSIMILE_CHROME_PERFIL", None)

    def tearDown(self):
        for k, v in self.antes.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def chrome_falso(self, corpo):
        f = self.d / "chrome"
        f.write_text("#!/bin/sh\n" + corpo + "\n")
        f.chmod(f.stat().st_mode | stat.S_IEXEC)
        os.environ["FACSIMILE_CHROME"] = str(f)

    def test_um_perfil_e_um_ficheiro_de_trabalho(self):
        from fac_simile.saidas import livro3d
        # the fake browser writes the screenshot it is asked for
        self.chrome_falso('for a in "$@"; do case "$a" in --screenshot=*) printf x > "${a#--screenshot=}";; esac; done')
        fac = self.d / "fac-simile"
        fac.mkdir()
        for n in (1, 2, 3):
            (fac / f"p{n:03d}.html").write_text('<html><head></head><body><div class="folha" style="aspect-ratio:0.7000"></div></body></html>')
        livro3d.folhas(fac, self.d / "paginas", 1, 3)
        self.assertEqual(sorted(p.name for p in (self.d / "paginas").iterdir()), ["p001.png", "p002.png", "p003.png"])
        cache = self.d / "cache" / "fac-simile"
        self.assertEqual(sorted(p.name for p in cache.iterdir()), ["chrome-perfil", "chrome-perfil.trinco", "trabalho"])
        self.assertEqual([p.name for p in (cache / "trabalho").iterdir()], ["folha.html"])
        self.assertIn('<base href="file://', (cache / "trabalho" / "folha.html").read_text())
        self.assertEqual(sorted(p.name for p in fac.iterdir()), ["p001.html", "p002.html", "p003.html"])   # nothing left beside

    def test_o_tecto_mata_o_que_encrava(self):
        from fac_simile.saidas import livro3d
        self.chrome_falso("sleep 30")
        t0 = time.time()
        self.assertEqual(livro3d.correr_chrome(["--dump-dom", "x"], livro3d.perfil_chrome(), tentativas=2, tecto=1), "")
        self.assertLess(time.time() - t0, 10)


class Pesquisa(unittest.TestCase):
    def test_o_aviso_nao_e_texto_e_as_celulas_separam_se(self):
        from fac_simile.saidas.livro3d import pesquisa
        with tempfile.TemporaryDirectory() as d:
            fac = Path(d)
            (fac / "p001.html").write_text('<div class="folha"><div class="b duvida"><span>Leitura posta de parte</span></div>'
                                           '<div class="b tabela"><span><table><tr><td>kilog</td><td>50</td></tr></table></span></div>'
                                           '</div><figcaption>x</figcaption>')
            self.assertEqual(pesquisa(fac, 1, 1), {1: "kilog 50"})


class Paginar(unittest.TestCase):
    def test_a_mancha_abrange_as_gravuras(self):
        from fac_simile.saidas.livro3d import paginar
        for com, espera in ((False, False), (True, True)):
            with tempfile.TemporaryDirectory() as d:
                lv = Path(d)
                for sub in ("paginas", "paginas-hd"):
                    (lv / sub).mkdir()
                for n in (1, 2, 3):
                    im = Image.new("RGB", (1100, 1700), (244, 236, 216))
                    dr = ImageDraw.Draw(im)
                    dr.rectangle((150, 300, 950, 1400), fill=(40, 30, 20))      # the text block, in ink
                    dr.rectangle((300, 60, 800, 280), fill=(200, 200, 200))     # a photograph's light sky, no ink
                    im.save(lv / "paginas" / f"p{n:03d}.png")
                    im.resize((2200, 3400)).save(lv / "paginas-hd" / f"p{n:03d}.png")
                (lv / "ampliadas").mkdir()
                caixa = [300 / 1100, 60 / 1700, 800 / 1100, 280 / 1700]
                (lv / "ampliadas" / "ampliadas-orig.json").write_text(json.dumps({str(n): [{"bbox": caixa}] for n in (1, 2, 3)}))
                paginar(lv, 1, 3, mancha_gravuras=com)
                g = np.asarray(Image.open(lv / "paginas" / "p002.png").convert("L"))
                self.assertEqual(bool(((g > 190) & (g < 210)).sum() > 1000), espera)


if __name__ == "__main__":
    unittest.main()
