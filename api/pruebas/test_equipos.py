import unittest

from ingesta.pronosticos import emparejar_equipos


def fuente(*equipos):
    return {nombre: [nombre, corto] for nombre, corto in equipos}


class EmparejarEquipos(unittest.TestCase):
    def test_no_confunde_equipos_de_la_misma_ciudad(self):
        ajenos = fuente(
            ("AC Milan", "Milan"), ("FC Internazionale Milano", "Inter"),
            ("Manchester City FC", "Man City"), ("Manchester United FC", "Man United"),
        )
        propios = ["Inter Milan", "AC Milan", "Manchester United", "Manchester City"]
        self.assertEqual(emparejar_equipos(propios, ajenos), {
            "Inter Milan": "FC Internazionale Milano", "AC Milan": "AC Milan",
            "Manchester United": "Manchester United FC", "Manchester City": "Manchester City FC",
        })
        self.assertEqual(emparejar_equipos(["Inter Milan"], ajenos), {"Inter Milan": "FC Internazionale Milano"})

    def test_usa_el_nombre_corto(self):
        ajenos = fuente(("Olympique Lyonnais", "Olympique Lyon"), ("FC Bayern München", "Bayern"))
        self.assertEqual(
            emparejar_equipos(["Lyon", "Bayern Munich"], ajenos),
            {"Lyon": "Olympique Lyonnais", "Bayern Munich": "FC Bayern München"},
        )

    def test_deja_sin_pareja_lo_que_no_se_parece(self):
        self.assertEqual(emparejar_equipos(["Colo-Colo"], fuente(("Arsenal FC", "Arsenal"))), {})
