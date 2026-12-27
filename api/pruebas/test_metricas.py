import unittest
from math import log

from calculos import metricas


class Metricas(unittest.TestCase):
    def test_perdida_logaritmica_y_brier(self):
        casos = [([0.5, 0.3, 0.2], 0), ([0.1, 0.2, 0.7], 2)]
        self.assertAlmostEqual(metricas.perdida_logaritmica(casos), -(log(0.5) + log(0.7)) / 2)
        self.assertAlmostEqual(metricas.brier(casos), ((0.25 + 0.09 + 0.04) + (0.01 + 0.04 + 0.09)) / 2)

    def test_diferencia_contra_la_base(self):
        casos = [([0.6, 0.4], 0), ([0.3, 0.7], 1)]
        base = [([0.5, 0.5], 0), ([0.5, 0.5], 1)]
        diferencia, error = metricas.diferencia_perdida(casos, base)
        perdidas = [log(0.5) - log(0.6), log(0.5) - log(0.7)]
        self.assertAlmostEqual(diferencia, sum(perdidas) / 2)
        self.assertAlmostEqual(error, abs(perdidas[0] - perdidas[1]) / 2)

    def test_probabilidad_cero_no_rompe(self):
        self.assertGreater(metricas.perdida_logaritmica([([0.0, 1.0], 0)]), 20)

    def test_calibracion_por_tramos(self):
        casos = [([0.65, 0.35], 0), ([0.62, 0.38], 1), ([0.68, 0.32], 0)]
        tramos = {t["desde"]: t for t in metricas.calibracion(casos)}
        self.assertEqual(tramos[0.6]["casos"], 3)
        self.assertAlmostEqual(tramos[0.6]["predicha"], 0.65)
        self.assertAlmostEqual(tramos[0.6]["observada"], 2 / 3)
        self.assertEqual(tramos[0.3]["casos"], 3)
        self.assertAlmostEqual(tramos[0.3]["observada"], 1 / 3)

    def test_seguimiento_de_pronosticos(self):
        resumen = metricas.seguimiento([(0.5, True), (0.3, False), (0.55, True)])
        self.assertEqual((resumen["resueltos"], resumen["acertados"]), (3, 2))
        self.assertAlmostEqual(resumen["esperados"], 1.35)
        self.assertEqual([(t["desde"], t["casos"]) for t in resumen["calibracion"]], [(0.2, 1), (0.4, 2)])
        self.assertEqual(metricas.seguimiento([])["resueltos"], 0)

    def test_sin_casos(self):
        with self.assertRaises(ValueError):
            metricas.perdida_logaritmica([])


if __name__ == "__main__":
    unittest.main()
