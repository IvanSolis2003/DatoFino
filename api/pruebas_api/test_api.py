import os
import sys
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app
from migrar import migrar

CLAVE = "clave-ficticia"


class ApiConBase(unittest.TestCase):
    def setUp(self):
        self.original = os.environ["DATABASE_URL"]
        self.base = f"datofino_prueba_{uuid.uuid4().hex[:12]}"
        with psycopg.connect(self.original, autocommit=True) as db:
            db.execute(f"CREATE DATABASE {self.base}")
        self.url = make_conninfo(self.original, dbname=self.base)
        os.environ.update(DATABASE_URL=self.url, APP_PASSWORD=CLAVE, APP_SECRET="x" * 32)
        migrar(self.url)
        self.cliente = TestClient(app)
        self.cliente.__enter__()
        token = self.cliente.post("/login", json={"clave": CLAVE}).json()["token"]
        self.cliente.headers["Authorization"] = f"Bearer {token}"

    def tearDown(self):
        self.cliente.__exit__(None, None, None)
        os.environ["DATABASE_URL"] = self.original
        with psycopg.connect(self.original, autocommit=True) as db:
            db.execute(f"DROP DATABASE {self.base} WITH (FORCE)")

    def pedir(self, metodo, ruta, codigo, **datos):
        respuesta = self.cliente.request(metodo, ruta, json=datos or None)
        self.assertEqual(respuesta.status_code, codigo, respuesta.text)
        return respuesta.json()

    def casa(self, nombre="Casa Ficticia", **extra):
        datos = {"nombre": nombre, "pais": "Chile", "moneda": "CLP", "formato_cuota": "decimal", **extra}
        return self.pedir("POST", "/bookmakers", 201, **datos)

    def partido(self, numero, validada=True, dias=2):
        competicion = self.pedir("GET", "/competitions", 200)[0]["id"]
        with psycopg.connect(self.url) as db:
            db.execute("UPDATE competitions SET validada = %s WHERE id = %s", [validada, competicion])
        fecha = datetime.now(timezone.utc) + timedelta(days=dias)
        return self.pedir(
            "POST", "/matches", 201,
            local=f"Local Ficticio {numero}", visita=f"Visita Ficticia {numero}",
            fecha=fecha.isoformat(), competition_id=competicion,
        )["id"]

    def predecir(self, partido, probabilidad, resultado="local", mercado="ganador", despues=False):
        with psycopg.connect(self.url) as db:
            db.execute(
                """INSERT INTO predictions (match_id, version_modelo, mercado, resultado, probabilidad, creado_en)
                   SELECT id, 'ficticio', %s, %s, %s,
                          CASE WHEN %s THEN fecha + interval '1 hour' ELSE now() END
                   FROM matches WHERE id = %s""",
                [mercado, resultado, probabilidad, despues, partido],
            )

    def cartilla(self, casa, selecciones, confirmar=True):
        cartilla = self.pedir("POST", "/slips", 201, bookmaker_id=casa, selecciones=selecciones)
        if confirmar:
            self.pedir("PATCH", f"/slips/{cartilla['id']}", 200, confirmar=True)
        return cartilla

    def lista_de_dos(self, **casa):
        uno, dos = self.partido(1), self.partido(2)
        self.predecir(uno, 0.60)
        self.predecir(dos, 0.75)
        return self.cartilla(self.casa(**casa)["id"], [
            {"match_id": uno, "mercado": "ganador", "pronostico": "local", "cuota": 2.0},
            {"match_id": dos, "mercado": "ganador", "pronostico": "local", "cuota": 1.5},
        ])


class Acceso(ApiConBase):
    def test_exige_sesion_en_todas_las_rutas(self):
        del self.cliente.headers["Authorization"]
        for metodo, ruta in (("GET", "/bookmakers"), ("GET", "/matches"), ("GET", "/bets"),
                             ("GET", "/metrics"), ("GET", "/settings"), ("POST", "/slips")):
            self.pedir(metodo, ruta, 401)
        self.pedir("GET", "/health", 200)

    def test_rechaza_clave_y_token_malos(self):
        self.pedir("POST", "/login", 401, clave="otra")
        for token in ("basura", "9999999999.abc", "1.abc"):
            self.cliente.headers["Authorization"] = f"Bearer {token}"
            self.pedir("GET", "/bookmakers", 401)


class CasasYPartidos(ApiConBase):
    def test_competiciones_parten_sin_validar(self):
        competiciones = self.pedir("GET", "/competitions", 200)
        self.assertEqual(len(competiciones), 40)
        self.assertFalse(any(c["validada"] for c in competiciones))

    def test_casa_repetida(self):
        self.casa()
        self.pedir("POST", "/bookmakers", 409, nombre="Casa Ficticia", pais="Chile", moneda="CLP",
                   formato_cuota="decimal")

    def test_buscar_partido_y_ficha_sin_datos(self):
        partido = self.partido(1)
        self.assertEqual(len(self.pedir("GET", "/matches?q=ficticio 1", 200)), 1)
        ficha = self.pedir("POST", f"/matches/{partido}/analyze", 200)
        self.assertEqual(ficha["mensaje"], "No hay datos suficientes")
        self.pedir("POST", "/matches/999/analyze", 404)


class Cartillas(ApiConBase):
    def test_no_analiza_sin_confirmar(self):
        casa = self.casa()["id"]
        cartilla = self.cartilla(casa, [{"mercado": "corners", "pronostico": "mas", "cuota": 1.8}], False)
        self.pedir("POST", f"/slips/{cartilla['id']}/analyze", 409)
        self.pedir("POST", f"/slips/{cartilla['id']}/recommend", 409, monto=1000)
        self.assertIsNone(self.pedir("GET", f"/slips/{cartilla['id']}", 200)["analisis"])

    def test_convierte_el_formato_de_la_casa(self):
        casa = self.casa(formato_cuota="americana")["id"]
        cartilla = self.cartilla(casa, [{"mercado": "corners", "pronostico": "mas", "cuota": "-200"}], False)
        self.assertAlmostEqual(cartilla["selecciones"][0]["cuota"], 1.5)
        self.pedir("POST", "/slips", 422, bookmaker_id=casa,
                   selecciones=[{"mercado": "corners", "pronostico": "mas", "cuota": 50}])
        self.pedir("POST", "/slips", 422, bookmaker_id=casa,
                   selecciones=[{"mercado": "ganador", "pronostico": "mas", "cuota": 150}])

    def test_rechaza_valores_infinitos_o_desmesurados(self):
        casa = self.casa()["id"]
        for cuota in ("inf", "nan", "1e999"):
            self.pedir("POST", "/slips", 422, bookmaker_id=casa,
                       selecciones=[{"mercado": "corners", "pronostico": "mas", "cuota": cuota}])
        self.pedir("PATCH", "/settings", 422, presupuesto_mensual=1e20)
        cartilla = self.lista_de_dos(nombre="Otra Casa Ficticia")
        self.pedir("POST", "/bets", 422, slip_id=cartilla["id"], monto=1e20)

    def test_lista_cartillas_y_corrige_en_decimal(self):
        casa = self.casa(formato_cuota="americana")["id"]
        partido = self.partido(1)
        seleccion = {"match_id": partido, "mercado": "ganador", "pronostico": "local", "cuota": -200}
        cartilla = self.cartilla(casa, [seleccion], False)
        corregida = self.pedir("PATCH", f"/slips/{cartilla['id']}", 200, formato="decimal", confirmar=True,
                               selecciones=[{**seleccion, "cuota": 1.5}])
        self.assertAlmostEqual(corregida["selecciones"][0]["cuota"], 1.5)
        self.assertEqual(corregida["selecciones"][0]["local"], "Local Ficticio 1")
        listado = self.pedir("GET", "/slips", 200)
        self.assertEqual(
            [(c["casa"], c["estado"], c["selecciones"]) for c in listado], [("Casa Ficticia", "confirmada", 1)]
        )

    def test_analisis_con_margen_valor_y_advertencia(self):
        partido = self.partido(1)
        self.predecir(partido, 0.55)
        self.predecir(partido, 0.99, despues=True)
        casa = self.casa(autorizada_cl="no")["id"]
        cartilla = self.cartilla(casa, [
            {"match_id": partido, "mercado": "ganador", "pronostico": "local", "cuota": 1.7},
            {"match_id": partido, "mercado": "ganador", "pronostico": "empate", "cuota": 3.4, "elegida": False},
            {"match_id": partido, "mercado": "ganador", "pronostico": "visita", "cuota": 4.5, "elegida": False},
        ])
        analisis = self.pedir("POST", f"/slips/{cartilla['id']}/analyze", 200)
        self.assertEqual(analisis["advertencia"], "Esta casa no está autorizada en Chile")
        local, empate, _ = analisis["selecciones"]
        self.assertAlmostEqual(local["valor"], 0.935)
        self.assertEqual(local["aviso"], "A la larga, esta selección pierde dinero")
        self.assertEqual(empate["conclusion"], "No hay datos suficientes")
        self.assertAlmostEqual(analisis["margenes"][0]["margen"], 1 / 1.7 + 1 / 3.4 + 1 / 4.5 - 1)
        self.assertAlmostEqual(analisis["combinada"]["probabilidad"], 0.55)

    def test_recomienda_y_respeta_competicion_sin_validar(self):
        cartilla = self.lista_de_dos(minimo_selecciones=2)
        resultado = self.pedir("POST", f"/slips/{cartilla['id']}/recommend", 200, monto=1000)
        self.assertEqual(resultado["tamano_destacado"], 2)
        self.assertAlmostEqual(resultado["propuestas"][0]["mayor_valor"]["premio"], 3000)
        with psycopg.connect(self.url) as db:
            db.execute("UPDATE competitions SET validada = false")
        resultado = self.pedir("POST", f"/slips/{cartilla['id']}/recommend", 200, monto=1000)
        self.assertEqual(resultado["mensaje"], "No conviene apostar en esta lista")
        self.assertEqual({e["motivo"] for e in resultado["excluidas"]}, {"Competición sin validar"})


class ApuestasYFreno(ApiConBase):
    def test_apuesta_cierre_y_metricas(self):
        cartilla = self.lista_de_dos()
        apuesta = self.pedir("POST", "/bets", 201, slip_id=cartilla["id"], monto=1000)
        self.assertEqual((apuesta["tipo"], apuesta["moneda"]), ("papel", "CLP"))
        self.assertAlmostEqual(apuesta["cuota_tomada"], 3.0)
        cerrada = self.pedir("PATCH", f"/bets/{apuesta['id']}", 200, resultado="ganada", cuota_cierre=2.7)
        self.assertAlmostEqual(cerrada["ganancia"], 2000)
        self.assertAlmostEqual(cerrada["clv"], 3.0 / 2.7 - 1)
        metricas = self.pedir("GET", "/metrics", 200)
        self.assertAlmostEqual(metricas["papel"]["retorno"], 2.0)
        self.assertIsNone(metricas["real"]["retorno"])
        self.pedir("PATCH", f"/slips/{cartilla['id']}", 409, confirmar=True)

    def test_bloquea_el_recomendador_al_llegar_al_limite(self):
        cartilla = self.lista_de_dos()
        ajustes = self.pedir("PATCH", "/settings", 200, presupuesto_mensual=5000)
        self.assertEqual(ajustes["presupuesto_restante"], 5000)
        apuesta = self.pedir("POST", "/bets", 201, slip_id=cartilla["id"], monto=5000, tipo="real")
        self.assertEqual(self.pedir("GET", "/settings", 200)["presupuesto_restante"], 0)
        self.pedir("PATCH", f"/bets/{apuesta['id']}", 200, resultado="perdida")
        resultado = self.pedir("POST", f"/slips/{cartilla['id']}/recommend", 200, monto=1000)
        self.assertEqual(resultado["propuestas"], [])
        self.assertIn("límite", resultado["mensaje"])

    def test_las_apuestas_en_papel_no_gastan_presupuesto(self):
        cartilla = self.lista_de_dos()
        self.pedir("PATCH", "/settings", 200, presupuesto_mensual=5000)
        self.pedir("POST", "/bets", 201, slip_id=cartilla["id"], monto=9000)
        self.assertEqual(self.pedir("GET", "/settings", 200)["presupuesto_restante"], 5000)


if __name__ == "__main__":
    unittest.main()
