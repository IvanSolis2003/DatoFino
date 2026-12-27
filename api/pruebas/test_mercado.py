import unittest

from calculos.mercado import referencia


def casa(fuente, cuotas, mercado="ganador", linea=None, resultados=("local", "empate", "visita")):
    return [
        {"fuente": fuente, "mercado": mercado, "resultado": resultado, "linea": linea, "cuota": cuota}
        for resultado, cuota in zip(resultados, cuotas)
    ]


class Referencia(unittest.TestCase):
    def test_promedia_probabilidades_sin_margen(self):
        filas = casa("a", (2, 4, 4)) + casa("b", (1.6, 4, 4)) + casa("c", (2, 4, 4))
        local = referencia(filas)[0]
        esperada = (0.5 + 0.625 / 1.125 + 0.5) / 3
        self.assertEqual((local["resultado"], local["casas"], local["mejor_cuota"]), ("local", 3, 2))
        self.assertAlmostEqual(local["probabilidad"], esperada)
        self.assertAlmostEqual(local["cuota_justa"], 1 / esperada)
        self.assertAlmostEqual(sum(f["probabilidad"] for f in referencia(filas)), 1)

    def test_pide_casas_suficientes_y_completas(self):
        filas = casa("a", (2, 4, 4)) + casa("b", (2, 4, 4)) + casa("c", (2, 4))
        self.assertEqual(referencia(filas), [])

    def test_solo_lineas_terminadas_en_medio(self):
        filas = [
            fila
            for fuente in "abc"
            for linea in (2.0, 2.25, 2.5)
            for fila in casa(fuente, (1.9, 1.9), "total_goles", linea, ("mas", "menos"))
        ]
        self.assertEqual({f["linea"] for f in referencia(filas)}, {2.5})

    def test_sin_cuotas(self):
        self.assertEqual(referencia([]), [])


if __name__ == "__main__":
    unittest.main()
