import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from modelos.datos import cargar_ligas
from modelos.evaluar import GANADOR, informe, recorrer
from modelos.futbol import MINIMO_PARTIDOS
from test_futbol import ficticios


def fila(identificador, liga=1, estado="FT", goles=(2, 1)):
    return {
        "fixture": {"id": identificador, "date": "2024-03-01T20:00:00+00:00", "status": {"short": estado}},
        "league": {"id": liga, "country": "Ficticia", "name": f"Liga {liga}", "season": 2024},
        "teams": {"home": {"id": 10}, "away": {"id": 20}},
        "score": {"fulltime": {"home": goles[0], "away": goles[1]}},
    }


class Datos(unittest.TestCase):
    def test_solo_ligas_con_partidos_terminados_y_sin_repetidos(self):
        ligas = [{"league": {"id": 1, "type": "League"}}, {"league": {"id": 2, "type": "Cup"}}]
        partidos = [fila(1), fila(2, estado="NS", goles=(None, None)), fila(3, liga=2)]
        with tempfile.TemporaryDirectory() as carpeta:
            cache = Path(carpeta)
            for nombre, datos in {
                "a": {"get": "leagues", "response": ligas},
                "b": {"get": "fixtures", "response": partidos},
                "c": {"get": "fixtures", "response": [fila(1)]},
                "d": [{"sport": "otra fuente"}],
            }.items():
                (cache / f"{nombre}.json").write_text(json.dumps(datos), encoding="utf-8")
            resultado = cargar_ligas(cache)
        self.assertEqual(list(resultado), ["Ficticia, Liga 1 2024"])
        [partido] = resultado["Ficticia, Liga 1 2024"]
        self.assertEqual((partido.fecha, partido.local, partido.visita), (date(2024, 3, 1), "10", "20"))


class Recorrido(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.partidos = ficticios(vueltas=3)
        cls.casos, cls.invalidos, cls.sin_ajuste = recorrer(cls.partidos)
        cls.entrenados = (MINIMO_PARTIDOS // 7 + 1) * 7

    def test_predice_solo_con_historia_suficiente(self):
        self.assertEqual(len(self.casos[GANADOR]["modelo"]), len(self.partidos) - self.entrenados)
        self.assertEqual((self.invalidos, self.sin_ajuste), (0, 0))

    def test_la_base_usa_solo_partidos_anteriores(self):
        previos = self.partidos[:self.entrenados]
        locales = sum(p.goles_local > p.goles_visita for p in previos) / len(previos)
        self.assertAlmostEqual(self.casos[GANADOR]["base"][0][0][0], locales)

    def test_informe(self):
        texto = informe({"Liga ficticia": self.casos}, self.invalidos, self.sin_ajuste, date(2024, 12, 1))
        self.assertIn("| Liga ficticia |", texto)
        self.assertIn("Ninguna competición queda validada", texto)


if __name__ == "__main__":
    unittest.main()
