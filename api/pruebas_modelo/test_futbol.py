import random
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from modelos.futbol import Modelo as ModeloEntrenado
from modelos.futbol import Partido, entrenar, predecir

INICIO = date(2024, 1, 1)
FUERZA = {"fuerte": 2.4, "medio-a": 1.3, "medio-b": 1.2, "debil": 0.5, "medio-c": 1.1, "medio-d": 1.0}


def ficticios(vueltas=6):
    azar = random.Random(7)
    partidos, dia = [], 0
    for _ in range(vueltas):
        for local in FUERZA:
            for visita in FUERZA:
                if local == visita:
                    continue
                goles = [sum(azar.random() < media / 8 for _ in range(8)) for media in (FUERZA[local], FUERZA[visita])]
                partidos.append(Partido(INICIO + timedelta(days=dia), local, visita, *goles))
                dia += 1
    return partidos


def por_mercado(probabilidades):
    mercados = {}
    for p in probabilidades:
        mercados.setdefault((p.mercado, p.linea), {})[p.resultado] = p.probabilidad
    return mercados


class Modelo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.partidos = ficticios()
        cls.despues = cls.partidos[-1].fecha + timedelta(days=1)
        cls.modelo = entrenar(cls.partidos, cls.despues)

    def test_favorece_al_equipo_mas_fuerte(self):
        ganador = por_mercado(predecir(self.modelo, "fuerte", "debil"))[("ganador", None)]
        self.assertGreater(ganador["local"], 0.6)
        self.assertGreater(ganador["local"], ganador["visita"])

    def test_cada_mercado_suma_uno(self):
        mercados = por_mercado(predecir(self.modelo, "medio-a", "medio-b"))
        self.assertIn(("ambos_marcan", None), mercados)
        self.assertIn(("total_goles", 2.5), mercados)
        self.assertIn(("handicap", -1.0), mercados)
        for resultados in mercados.values():
            self.assertAlmostEqual(sum(resultados.values()), 1, places=6)

    def test_handicap_coherente_con_el_ganador(self):
        mercados = por_mercado(predecir(self.modelo, "fuerte", "debil"))
        self.assertLess(mercados[("handicap", -1.0)]["local"], mercados[("ganador", None)]["local"])
        self.assertAlmostEqual(
            mercados[("handicap", 1.0)]["local"],
            mercados[("ganador", None)]["local"] + mercados[("ganador", None)]["empate"],
        )

    def test_no_usa_partidos_posteriores(self):
        corte = self.partidos[120].fecha
        alterados = [p if p.fecha < corte else Partido(p.fecha, p.local, p.visita, 9, 0) for p in self.partidos]
        original = predecir(entrenar(self.partidos, corte), "fuerte", "debil")
        con_futuro = predecir(entrenar(alterados, corte), "fuerte", "debil")
        self.assertEqual(original, con_futuro)

    def test_calculo_invalido_queda_sin_pronostico(self):
        class AjusteInvalido:
            def predict(self, local, visita):
                raise ValueError("goal_matrix contains negative probabilities")

        modelo = ModeloEntrenado(AjusteInvalido(), self.modelo.jugados)
        self.assertIsNone(predecir(modelo, "fuerte", "debil"))

    def test_ajuste_sin_converger(self):
        with patch("modelos.futbol.DixonColesGoalModel.fit", side_effect=ValueError("Iteration limit reached")):
            self.assertIsNone(entrenar(self.partidos, self.despues))

    def test_sin_datos(self):
        self.assertIsNone(entrenar(self.partidos[:20], self.despues))
        self.assertIsNone(predecir(self.modelo, "fuerte", "desconocido"))
        nuevo = self.partidos + [Partido(self.partidos[-1].fecha, "recien-llegado", "fuerte", 1, 1)]
        self.assertIsNone(predecir(entrenar(nuevo, self.despues), "recien-llegado", "debil"))


if __name__ == "__main__":
    unittest.main()
