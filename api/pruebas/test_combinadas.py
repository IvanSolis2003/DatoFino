import unittest

from calculos import combinadas
from calculos.combinadas import Seleccion


def ficticias(*datos):
    return [Seleccion(f"ficticio-{i}", "local", cuota, p) for i, (cuota, p) in enumerate(datos)]


class Combinada(unittest.TestCase):
    def test_premio_y_ganancia(self):
        selecciones = ficticias((1.80, 0.55), (2.00, 0.50), (1.50, 0.65))
        resumen = combinadas.resumir(selecciones, 1000)
        self.assertAlmostEqual(resumen.cuota_total, 5.4)
        self.assertAlmostEqual(resumen.premio, 5400)
        self.assertAlmostEqual(resumen.ganancia, 4400)
        self.assertAlmostEqual(resumen.probabilidad, 0.179, places=3)
        self.assertAlmostEqual(resumen.valor, 0.965, places=3)
        self.assertAlmostEqual(resumen.retorno_esperado, 965, delta=0.5)

    def test_diez_y_doce_selecciones(self):
        diez = ficticias(*[(1.5, 0.60)] * 10)
        doce = ficticias(*[(1.5, 0.60)] * 12)
        self.assertAlmostEqual(combinadas.probabilidad(diez), 0.006, places=3)
        self.assertAlmostEqual(combinadas.probabilidad(doce), 0.0022, places=4)

    def test_tope_de_premio(self):
        resumen = combinadas.resumir(ficticias((1.80, 0.55), (3.00, 0.40)), 1000, tope_premio=4000)
        self.assertAlmostEqual(resumen.premio, 4000)
        self.assertAlmostEqual(resumen.ganancia, 3000)
        self.assertAlmostEqual(resumen.retorno_esperado, 4000 * 0.55 * 0.40)

    def test_rechaza_dos_selecciones_del_mismo_partido(self):
        repetidas = [Seleccion("ficticio", "local", 2.0, 0.5), Seleccion("ficticio", "mas de 2.5", 1.9, 0.5)]
        with self.assertRaises(ValueError):
            combinadas.resumir(repetidas, 1000)

    def test_rechaza_sin_datos_vacia_y_monto_invalido(self):
        with self.assertRaises(ValueError):
            combinadas.resumir([Seleccion("ficticio", "local", 2.0, None)], 1000)
        with self.assertRaises(ValueError):
            combinadas.resumir([], 1000)
        with self.assertRaises(ValueError):
            combinadas.resumir(ficticias((2.0, 0.5)), 0)


if __name__ == "__main__":
    unittest.main()
