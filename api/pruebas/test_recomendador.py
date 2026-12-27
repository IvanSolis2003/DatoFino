import unittest

from calculos import recomendador
from calculos.combinadas import Seleccion


def seleccion(partido, cuota, probabilidad, pronostico="local"):
    return Seleccion(f"ficticio-{partido}", pronostico, cuota, probabilidad)


LISTA = [
    seleccion("a", 2.00, 0.60),
    seleccion("b", 4.00, 0.35),
    seleccion("c", 1.50, 0.75),
    seleccion("d", 1.70, 0.55),
    seleccion("e", 2.00, None),
]


def partidos(combinada):
    return {s.partido[-1] for s in combinada.selecciones}


class Recomendacion(unittest.TestCase):
    def test_descarta_sin_datos_y_valor_bajo(self):
        resultado = recomendador.recomendar(LISTA, 1000, minimo_selecciones=2)
        self.assertEqual([p.tamano for p in resultado.propuestas], [2, 3])
        self.assertEqual(resultado.tamano_destacado, 2)
        self.assertTrue(resultado.recomendada)
        self.assertIsNone(resultado.mensaje)

    def test_mayor_valor_y_mayor_probabilidad(self):
        dos = recomendador.recomendar(LISTA, 1000, minimo_selecciones=2).propuestas[0]
        self.assertEqual(partidos(dos.mayor_valor), {"a", "b"})
        self.assertEqual(partidos(dos.mayor_probabilidad), {"c", "a"})
        self.assertAlmostEqual(dos.mayor_valor.premio, 8000)

    def test_una_seleccion_por_partido(self):
        lista = [
            seleccion("a", 2.00, 0.60),
            seleccion("a", 3.00, 0.45, "mas de 2.5"),
            seleccion("b", 1.50, 0.75),
        ]
        propuesta = recomendador.recomendar(lista, 1000, minimo_selecciones=2).propuestas[0]
        self.assertEqual(len(partidos(propuesta.mayor_valor)), 2)
        self.assertIn("mas de 2.5", [s.pronostico for s in propuesta.mayor_valor.selecciones])
        self.assertIn("local", [s.pronostico for s in propuesta.mayor_probabilidad.selecciones])

    def test_no_conviene(self):
        resultado = recomendador.recomendar(LISTA, 1000, minimo_selecciones=4)
        self.assertEqual(resultado.mensaje, "No conviene apostar en esta lista")
        self.assertEqual(resultado.propuestas, [])
        self.assertFalse(resultado.recomendada)

    def test_tamano_fijo_no_se_presenta_como_recomendado(self):
        resultado = recomendador.recomendar(LISTA, 1000, minimo_selecciones=2, tamano=4)
        self.assertEqual([p.tamano for p in resultado.propuestas], [4])
        self.assertFalse(resultado.recomendada)
        self.assertIsNone(resultado.tamano_destacado)
        self.assertAlmostEqual(resultado.propuestas[0].mayor_valor.probabilidad, 0.60 * 0.35 * 0.75 * 0.55)

    def test_tamano_fijo_imposible(self):
        resultado = recomendador.recomendar(LISTA, 1000, minimo_selecciones=2, tamano=5)
        self.assertEqual(resultado.propuestas, [])
        self.assertIn("4 partidos", resultado.mensaje)
        with self.assertRaises(ValueError):
            recomendador.recomendar(LISTA, 1000, minimo_selecciones=3, tamano=2)

    def test_freno_de_perdida_mensual(self):
        resultado = recomendador.recomendar(LISTA, 1000, minimo_selecciones=2, presupuesto_restante=0)
        self.assertEqual(resultado.propuestas, [])
        self.assertFalse(resultado.recomendada)
        self.assertIn("límite", resultado.mensaje)

    def test_valor_igual_al_minimo_se_acepta(self):
        lista = [seleccion("a", 1.50, 0.70)]
        resultado = recomendador.recomendar(lista, 1000)
        self.assertEqual([p.tamano for p in resultado.propuestas], [1])


class MontoSugerido(unittest.TestCase):
    def test_cero_sin_valor(self):
        self.assertEqual(recomendador.monto_sugerido(0.55, 1.70, 100000, 100000), 0)
        self.assertEqual(recomendador.monto_sugerido(0.50, 2.00, 100000, 100000), 0)

    def test_un_cuarto_de_kelly(self):
        self.assertAlmostEqual(recomendador.monto_sugerido(0.55, 2.00, 100000, 100000), 2500)

    def test_no_supera_lo_que_queda(self):
        self.assertAlmostEqual(recomendador.monto_sugerido(0.55, 2.00, 100000, 1000), 1000)
        self.assertEqual(recomendador.monto_sugerido(0.55, 2.00, 100000, 0), 0)


if __name__ == "__main__":
    unittest.main()
