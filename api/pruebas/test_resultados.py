import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from calculos.resultados import acierto


class Resultados(unittest.TestCase):
    def test_ganador(self):
        self.assertTrue(acierto("ganador", "local", None, "2-1"))
        self.assertTrue(acierto("ganador", "empate", None, "0-0"))
        self.assertFalse(acierto("ganador", "local", None, "0-1"))

    def test_ambos_marcan(self):
        self.assertTrue(acierto("ambos_marcan", "si", None, "1-1"))
        self.assertTrue(acierto("ambos_marcan", "no", None, "3-0"))

    def test_total_de_goles(self):
        self.assertTrue(acierto("total_goles", "mas", 2.5, "2-1"))
        self.assertFalse(acierto("total_goles", "menos", 2.5, "2-1"))
        self.assertTrue(acierto("total_goles", "mas", 2.0, "2-1"))

    def test_lo_que_no_se_puede_decidir_queda_sin_dato(self):
        self.assertIsNone(acierto("total_goles", "mas", 2.0, "1-1"))
        self.assertIsNone(acierto("total_goles", "mas", 2.25, "3-0"))
        self.assertIsNone(acierto("handicap", "local", -1.5, "3-0"))
        self.assertIsNone(acierto("otro", "goleador", None, "3-0"))
        self.assertIsNone(acierto("ganador", "local", None, None))


if __name__ == "__main__":
    unittest.main()
