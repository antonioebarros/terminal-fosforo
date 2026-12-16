import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile
import sistema
import tema


def luminancia(cor):
    rgb = [int(cor[i:i+2], 16)/255 for i in (1, 3, 5)]
    return sum(p * (v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4)
               for p,v in zip((.2126,.7152,.0722), rgb))


class Testes(unittest.TestCase):
    def test_preferencias(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(tema, "ARQUIVO", Path(pasta)/"prefs"):
            for dados in ("{", "null", '{"cor":"Gelo","brilho":101}', '{"cor":[],"brilho":5}'):
                tema.ARQUIVO.write_text(dados)
                self.assertEqual(tema.carregar(), ("Menta", 50))
            self.assertTrue(tema.salvar("Lavanda", 35))
            self.assertEqual(tema.carregar(), ("Lavanda", 35))

    def test_apt(self):
        for entrada in ("--help", "a b", "curl-", "curl+", "a;id", ""):
            self.assertRaises(ValueError, sistema.comando_apt, "Instalar", entrada)
        self.assertEqual(sistema.comando_apt("Atualizar","curl")[-2:], ["--only-upgrade","curl"])

    def test_ansi(self):
        for nome, destaque in tema.CORES.items():
            paleta = tema.paleta_ansi(nome)
            self.assertEqual(len(paleta), 16)
            self.assertEqual(paleta[14], destaque)
            self.assertEqual(paleta[4], paleta[12])
            self.assertEqual(len({destaque, paleta[4], paleta[11], tema.TEXTO_TERMINAL}), 4)
            for cor in paleta[1:]:
                contraste = (luminancia(cor)+.05)/(luminancia(tema.FUNDO_TERMINAL)+.05)
                self.assertGreaterEqual(contraste, 4.5)

    def test_contraste(self):
        for fundo in ("#101113","#1c1d20","#323437"):
            for cor in ("#F5F3ED","#B3B3B6",*tema.CORES.values()):
                self.assertGreaterEqual((luminancia(cor)+.05)/(luminancia(fundo)+.05),4.5)


if __name__ == "__main__":
    unittest.main()
