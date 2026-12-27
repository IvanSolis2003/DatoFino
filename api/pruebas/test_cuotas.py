import unittest

from calculos import cuotas


class ConversionDeCuotas(unittest.TestCase):
    def test_americana_y_fraccionaria(self):
        self.assertAlmostEqual(cuotas.americana_a_decimal(150), 2.50)
        self.assertAlmostEqual(cuotas.fraccionaria_a_decimal("3/2"), 2.50)
        self.assertAlmostEqual(cuotas.americana_a_decimal(-200), 1.50)

    def test_rechaza_cuotas_invalidas(self):
        for americana in (0, 50, -99):
            with self.assertRaises(ValueError):
                cuotas.americana_a_decimal(americana)
        for fraccion in ("3/0", "0/2", "-1/2", "2", "a/b"):
            with self.assertRaises(ValueError):
                cuotas.fraccionaria_a_decimal(fraccion)
        for decimal in (1, 0.5, -2):
            with self.assertRaises(ValueError):
                cuotas.probabilidad_implicita(decimal)


class MargenYValor(unittest.TestCase):
    def test_margen_y_probabilidades_sin_margen(self):
        mercado = [1.90, 1.90]
        self.assertAlmostEqual(cuotas.margen(mercado), 2 / 1.90 - 1)
        for probabilidad in cuotas.probabilidades_sin_margen(mercado):
            self.assertAlmostEqual(probabilidad, 0.5)
        self.assertAlmostEqual(sum(cuotas.probabilidades_sin_margen([1.5, 4.0, 6.0])), 1)

    def test_valor(self):
        self.assertAlmostEqual(cuotas.valor(0.55, 2.00), 1.10)
        self.assertAlmostEqual(cuotas.valor(0.55, 1.70), 0.935)

    def test_rechaza_probabilidad_fuera_de_rango(self):
        for probabilidad in (-0.1, 1.1):
            with self.assertRaises(ValueError):
                cuotas.valor(probabilidad, 2.0)

    def test_margen_repartido_parejo(self):
        cuota = 1 / (0.5 * 1.302)
        por_seleccion = cuotas.valor(0.5, cuota)
        self.assertAlmostEqual(por_seleccion, 0.768, places=3)
        self.assertAlmostEqual(por_seleccion ** 3, 0.453, places=3)


class CuotaDeCierre(unittest.TestCase):
    def test_clv(self):
        self.assertAlmostEqual(cuotas.clv(2.00, 1.80), 0.111, places=3)


if __name__ == "__main__":
    unittest.main()
