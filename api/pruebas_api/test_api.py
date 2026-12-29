import os
import sys
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import psycopg
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import seguridad
from app.main import app
from ingesta import automatico, cuotas, pronosticos, resultados
from lectura import vision
from migrar import migrar

CLAVE = "clave-ficticia"
ADMIN = "admin@ficticio.test"
OTRO = "otro@ficticio.test"


class ApiConBase(unittest.TestCase):
    def setUp(self):
        self.original = os.environ["DATABASE_URL"]
        self.base = f"datofino_prueba_{uuid.uuid4().hex[:12]}"
        with psycopg.connect(self.original, autocommit=True) as db:
            db.execute(f"CREATE DATABASE {self.base}")
        self.url = make_conninfo(self.original, dbname=self.base)
        os.environ.update(DATABASE_URL=self.url, ADMIN_EMAIL=ADMIN, APP_SECRET="x" * 32)
        migrar(self.url)
        seguridad.intentos.clear()
        self.cliente = TestClient(app)
        self.cliente.__enter__()
        self.usar(self.cliente.post("/register", json={"email": ADMIN, "clave": CLAVE}).json()["token"])

    def tearDown(self):
        self.cliente.__exit__(None, None, None)
        os.environ["DATABASE_URL"] = self.original
        with psycopg.connect(self.original, autocommit=True) as db:
            db.execute(f"DROP DATABASE {self.base} WITH (FORCE)")

    def usar(self, token):
        self.cliente.headers["Authorization"] = f"Bearer {token}"

    def aprobar_otro(self):
        self.pedir("POST", "/register", 201, email=OTRO, clave=CLAVE)
        usuario = next(u for u in self.pedir("GET", "/users", 200) if u["email"] == OTRO)
        self.pedir("PATCH", f"/users/{usuario['id']}", 200, estado="aprobado")
        return usuario["id"]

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
        self.pedir("POST", "/login", 401, email=ADMIN, clave="otra-clave-mala")
        self.pedir("POST", "/login", 401, email="nadie@ficticio.test", clave=CLAVE)
        for token in ("basura", "9999999999.abc", "1.abc", "1.9999999999.abc", "99999999999999.9999999999.abc"):
            self.usar(token)
            self.pedir("GET", "/bookmakers", 401)


class Cuentas(ApiConBase):
    def test_bloquea_tras_varios_intentos_fallidos(self):
        with patch.object(seguridad, "ESPERA_CLAVE_INCORRECTA", 0):
            for _ in range(5):
                self.pedir("POST", "/login", 401, email=ADMIN, clave="otra-clave-mala")
            self.pedir("POST", "/login", 429, email=f" {ADMIN.upper()}", clave=CLAVE)
            self.pedir("POST", "/login", 401, email=OTRO, clave=CLAVE)
            despues = seguridad.time.monotonic() + seguridad.VENTANA_INTENTOS + 1
            with patch.object(seguridad.time, "monotonic", return_value=despues):
                self.pedir("POST", "/login", 200, email=ADMIN, clave=CLAVE)

    def test_el_bloqueo_es_por_correo_y_origen(self):
        def ingresar(origen, clave, codigo):
            respuesta = self.cliente.post(
                "/login", json={"email": ADMIN, "clave": clave}, headers={"X-Cliente-IP": origen}
            )
            self.assertEqual(respuesta.status_code, codigo, respuesta.text)

        with patch.object(seguridad, "ESPERA_CLAVE_INCORRECTA", 0):
            for _ in range(5):
                ingresar("203.0.113.1", "otra-clave-mala", 401)
            ingresar("203.0.113.1", CLAVE, 429)
            ingresar("203.0.113.2", CLAVE, 200)

    def test_limita_las_solicitudes_pendientes(self):
        with patch.object(seguridad, "MAXIMO_PENDIENTES", 2):
            for numero in range(2):
                self.pedir("POST", "/register", 201, email=f"p{numero}@ficticio.test", clave=CLAVE)
            self.pedir("POST", "/register", 429, email=OTRO, clave=CLAVE)

    def test_un_ingreso_correcto_reinicia_la_cuenta(self):
        with patch.object(seguridad, "ESPERA_CLAVE_INCORRECTA", 0):
            for _ in range(2):
                for _ in range(4):
                    self.pedir("POST", "/login", 401, email=ADMIN, clave="otra-clave-mala")
                self.pedir("POST", "/login", 200, email=ADMIN, clave=CLAVE)

    def test_cambia_la_clave_y_cierra_las_otras_sesiones(self):
        token = self.pedir("PATCH", "/me/password", 200, actual=CLAVE, nueva="otra-clave-ficticia")["token"]
        self.pedir("GET", "/me", 401)
        self.usar(token)
        self.pedir("GET", "/me", 200)
        self.pedir("POST", "/login", 401, email=ADMIN, clave=CLAVE)
        self.pedir("POST", "/login", 200, email=ADMIN, clave="otra-clave-ficticia")

    def test_no_cambia_la_clave_sin_la_actual(self):
        self.pedir("PATCH", "/me/password", 422, actual=CLAVE, nueva="corta")
        with patch.object(seguridad, "ESPERA_CLAVE_INCORRECTA", 0):
            for _ in range(seguridad.INTENTOS_MAXIMOS):
                self.pedir("PATCH", "/me/password", 422, actual="no-es", nueva="otra-clave-ficticia")
            self.pedir("PATCH", "/me/password", 429, actual=CLAVE, nueva="otra-clave-ficticia")
        self.pedir("POST", "/login", 200, email=ADMIN, clave=CLAVE)

    def test_el_admin_crea_su_clave_una_sola_vez(self):
        self.assertEqual(self.pedir("GET", "/estado", 200), {"sin_administrador": False})
        self.assertEqual(self.pedir("GET", "/me", 200)["rol"], "admin")
        self.pedir("POST", "/register", 409, email=ADMIN.upper(), clave="otra-clave-larga")
        self.pedir("POST", "/login", 200, email=f"  {ADMIN.upper()} ", clave=CLAVE)

    def test_registro_queda_pendiente_hasta_aprobar(self):
        admin = self.cliente.headers["Authorization"]
        respuesta = self.pedir("POST", "/register", 201, email=OTRO, clave=CLAVE)
        self.assertEqual(respuesta, {"estado": "pendiente", "token": None})
        self.assertIn("aprobación", self.pedir("POST", "/login", 403, email=OTRO, clave=CLAVE)["detail"])
        self.pedir("POST", "/login", 401, email=OTRO, clave="otra-clave-mala")
        self.pedir("POST", "/register", 409, email=OTRO, clave=CLAVE)
        usuario = next(u for u in self.pedir("GET", "/users", 200) if u["email"] == OTRO)
        self.assertNotIn("clave_hash", usuario)
        self.pedir("PATCH", f"/users/{usuario['id']}", 200, estado="aprobado")
        self.usar(self.pedir("POST", "/login", 200, email=OTRO, clave=CLAVE)["token"])
        self.pedir("GET", "/bookmakers", 200)
        self.pedir("GET", "/users", 403)
        self.pedir("POST", "/bookmakers", 403, nombre="Ficticia", pais="Chile", moneda="CLP", formato_cuota="decimal")
        token_del_otro = self.cliente.headers["Authorization"]
        self.cliente.headers["Authorization"] = admin
        self.pedir("PATCH", f"/users/{usuario['id']}", 200, estado="rechazado")
        self.cliente.headers["Authorization"] = token_del_otro
        self.pedir("GET", "/bookmakers", 401)

    def test_rechaza_registros_invalidos_y_cambiarse_a_si_mismo(self):
        self.pedir("POST", "/register", 422, email="sin-arroba", clave=CLAVE)
        self.pedir("POST", "/register", 422, email=OTRO, clave="corta")
        yo = self.pedir("GET", "/me", 200)["id"]
        self.pedir("PATCH", f"/users/{yo}", 409, estado="rechazado")
        self.pedir("PATCH", "/users/999", 404, estado="aprobado")

    def test_cada_usuario_ve_solo_lo_suyo(self):
        cartilla = self.lista_de_dos()
        apuesta = self.pedir("POST", "/bets", 201, slip_id=cartilla["id"], monto=1000, tipo="real")
        self.pedir("PATCH", "/settings", 200, presupuesto_mensual=5000)
        self.aprobar_otro()
        self.usar(self.pedir("POST", "/login", 200, email=OTRO, clave=CLAVE)["token"])
        self.assertEqual(self.pedir("GET", "/slips", 200), [])
        self.assertEqual(self.pedir("GET", "/bets", 200), [])
        self.assertEqual(self.pedir("GET", "/metrics", 200)["real"]["apuestas"], 0)
        self.assertIsNone(self.pedir("GET", "/settings", 200)["presupuesto_mensual"])
        for metodo, ruta, datos in (
            ("GET", f"/slips/{cartilla['id']}", {}),
            ("PATCH", f"/slips/{cartilla['id']}", {"confirmar": True}),
            ("POST", f"/slips/{cartilla['id']}/analyze", {}),
            ("POST", f"/slips/{cartilla['id']}/recommend", {"monto": 1000}),
            ("POST", "/bets", {"slip_id": cartilla["id"], "monto": 1000}),
            ("PATCH", f"/bets/{apuesta['id']}", {"resultado": "ganada"}),
        ):
            self.pedir(metodo, ruta, 404, **datos)
        self.assertEqual(self.pedir("PATCH", "/settings", 200, presupuesto_mensual=100)["presupuesto_restante"], 100)


class CasasYPartidos(ApiConBase):
    def test_competiciones_parten_sin_validar(self):
        competiciones = self.pedir("GET", "/competitions", 200)
        self.assertEqual(len(competiciones), 40)
        self.assertFalse(any(c["validada"] for c in competiciones))

    def test_casa_repetida(self):
        self.casa()
        self.pedir("POST", "/bookmakers", 409, nombre="Casa Ficticia", pais="Chile", moneda="CLP",
                   formato_cuota="decimal")

    def test_edita_una_casa(self):
        ruta = f"/bookmakers/{self.casa(tope_premio=1000)['id']}"
        basicos = {"nombre": "Casa Corregida", "pais": "Chile", "moneda": "CLP", "formato_cuota": "americana"}
        editada = self.pedir("PATCH", ruta, 200, **basicos, minimo_selecciones=3, autorizada_cl="no")
        self.assertEqual(
            [editada[campo] for campo in ("nombre", "minimo_selecciones", "autorizada_cl", "tope_premio")],
            ["Casa Corregida", 3, "no", 1000],
        )
        self.assertIsNone(self.pedir("PATCH", ruta, 200, **basicos, tope_premio=None)["tope_premio"])
        self.casa("Casa Repetida")
        self.pedir("PATCH", ruta, 409, **{**basicos, "nombre": "Casa Repetida"})
        self.pedir("PATCH", "/bookmakers/999", 404, **basicos)
        self.aprobar_otro()
        self.usar(self.pedir("POST", "/login", 200, email=OTRO, clave=CLAVE)["token"])
        self.pedir("PATCH", ruta, 403, **basicos)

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


def evento_ficticio(dias=3, identificador="evento-ficticio"):
    precios = [
        {"name": "Local Ficticio", "price": 2.0},
        {"name": "Visita Ficticia", "price": 4.0},
        {"name": "Draw", "price": 4.0},
    ]
    goles = [{"name": "Over", "price": 1.9, "point": 2.5}, {"name": "Under", "price": 1.9, "point": 2.5}]
    mercados = [{"key": "h2h", "outcomes": precios}, {"key": "totals", "outcomes": goles}]
    return {
        "id": identificador,
        "commence_time": (datetime.now(timezone.utc) + timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "home_team": "Local Ficticio",
        "away_team": "Visita Ficticia",
        "bookmakers": [{"key": f"casa-{n}", "markets": mercados} for n in range(3)],
    }


def fuente_ficticia(*eventos):
    def consultar(ruta, **parametros):
        if ruta == "/sports":
            return [{"key": "soccer_spain_la_liga", "active": True}, {"key": "soccer_epl", "active": False}], None
        return list(eventos), "400"

    return consultar


class Cuotas(ApiConBase):
    def test_trae_proximos_partidos_con_referencia_del_mercado(self):
        fuente = fuente_ficticia(evento_ficticio(), evento_ficticio(-1, "ya-empezado"))
        cuotas.actualizar(consultar=fuente)
        cuotas.actualizar(consultar=fuente)
        [partido] = self.pedir("GET", "/matches", 200)
        self.assertEqual((partido["pais"], partido["competicion"]), ("España", "La Liga"))
        ficha = self.pedir("POST", f"/matches/{partido['id']}/analyze", 200)
        local = next(r for r in ficha["referencia"] if r["resultado"] == "local")
        self.assertEqual((local["casas"], local["mejor_cuota"]), (3, 2.0))
        self.assertAlmostEqual(local["probabilidad"], 0.5)
        self.assertEqual({r["mercado"] for r in ficha["referencia"]}, {"ganador", "total_goles"})
        self.assertEqual(ficha["mensaje"], "No hay datos suficientes")
        self.assertEqual(ficha["probabilidades"], [])

    def test_partido_cargado_a_mano_no_se_duplica(self):
        evento = evento_ficticio()
        self.pedir(
            "POST", "/matches", 201,
            local=evento["home_team"], visita=evento["away_team"], fecha=evento["commence_time"],
        )
        cuotas.actualizar(consultar=fuente_ficticia(evento))
        self.assertEqual(len(self.pedir("GET", "/matches", 200)), 1)

    def test_cartilla_comparada_con_el_mercado(self):
        cuotas.actualizar(consultar=fuente_ficticia(evento_ficticio()))
        [partido] = self.pedir("GET", "/matches?limite=500", 200)
        local = {"match_id": partido["id"], "mercado": "ganador", "pronostico": "local", "cuota": 1.8}
        casa = self.casa()["id"]
        cartilla = self.pedir("POST", "/slips", 201, bookmaker_id=casa, selecciones=[local])
        analisis = self.pedir("PATCH", f"/slips/{cartilla['id']}", 200, confirmar=True)
        analisis = self.pedir("POST", f"/slips/{analisis['id']}/analyze", 200)
        [seleccion] = analisis["selecciones"]
        self.assertAlmostEqual(seleccion["referencia"]["cuota_justa"], 2)
        self.assertAlmostEqual(seleccion["referencia"]["valor"], 0.9)
        self.assertEqual(seleccion["conclusion"], "No hay datos suficientes")
        self.assertIsNone(analisis["combinada"])
        self.assertAlmostEqual(analisis["combinada_mercado"]["probabilidad"], 0.5)
        self.assertAlmostEqual(analisis["combinada_mercado"]["valor"], 0.9)

        sin_cuotas = {**local, "match_id": self.partido(1), "mercado": "ambos_marcan", "pronostico": "si"}
        otra = self.pedir("POST", "/slips", 201, bookmaker_id=casa, selecciones=[local, sin_cuotas])
        self.pedir("PATCH", f"/slips/{otra['id']}", 200, confirmar=True)
        analisis = self.pedir("POST", f"/slips/{otra['id']}/analyze", 200)
        self.assertIsNone(analisis["selecciones"][1]["referencia"])
        self.assertIsNone(analisis["combinada_mercado"])

    def test_boton_actualiza_una_vez_por_hora(self):
        self.assertIsNone(self.pedir("GET", "/odds", 200)["actualizado_en"])
        fuente = fuente_ficticia(evento_ficticio())
        with patch.dict(os.environ, ODDS_API_KEY="clave-ficticia"), patch.object(cuotas, "pedir_a_odds", fuente):
            resultado = self.pedir("POST", "/odds/refresh", 200)
            self.assertEqual(resultado, {"partidos": 1, "creditos_restantes": 400})
            self.assertIsNotNone(self.pedir("GET", "/odds", 200)["actualizado_en"])
            self.pedir("POST", "/odds/refresh", 409)

    def test_solo_el_administrador_actualiza(self):
        self.aprobar_otro()
        self.usar(self.pedir("POST", "/login", 200, email=OTRO, clave=CLAVE)["token"])
        self.pedir("POST", "/odds/refresh", 403)
        self.pedir("GET", "/odds", 200)

    def test_sin_clave_o_sin_respuesta(self):
        with patch.dict(os.environ, ODDS_API_KEY=""):
            self.pedir("POST", "/odds/refresh", 503)
        falla = patch.object(cuotas, "pedir_a_odds", side_effect=cuotas.SinRespuesta("/sports: sin conexión"))
        with patch.dict(os.environ, ODDS_API_KEY="clave-ficticia"), falla:
            self.pedir("POST", "/odds/refresh", 502)
            self.pedir("POST", "/odds/refresh", 502)

    def test_partido_sin_cuotas(self):
        ficha = self.pedir("POST", f"/matches/{self.partido(1)}/analyze", 200)
        self.assertEqual((ficha["referencia"], ficha["referencia_capturada_en"]), ([], None))


class Comparador(ApiConBase):
    def ofrecer(self, casa, partido, confirmar=True, **ofrecidas):
        return self.cartilla(casa, [
            {"match_id": partido, "mercado": "ganador", "pronostico": resultado, "cuota": cuota}
            for resultado, cuota in ofrecidas.items()
        ], confirmar)

    def comparacion(self, partido):
        return self.pedir("POST", f"/matches/{partido}/analyze", 200)["comparacion"]

    def test_ordena_las_casas_y_calcula_su_margen(self):
        partido = self.partido(1)
        alfa = self.casa("Casa Alfa")["id"]
        beta = self.casa("Casa Beta", autorizada_cl="no")["id"]
        self.ofrecer(alfa, partido, visita=4.0, local=1.8, empate=3.0)
        self.ofrecer(beta, partido, local=2.0, empate=3.2, visita=4.5)
        comparacion = self.comparacion(partido)
        self.assertEqual([o["resultado"] for o in comparacion["opciones"]], ["local", "empate", "visita"])
        local = comparacion["opciones"][0]
        self.assertEqual(
            [(c["casa"], c["cuota"], c["autorizada_cl"]) for c in local["cuotas"]],
            [("Casa Beta", 2.0, "no"), ("Casa Alfa", 1.8, "sin_confirmar")],
        )
        self.assertIsNone(local["cuota_justa"])
        self.assertEqual([m["casa"] for m in comparacion["margenes"]], ["Casa Beta", "Casa Alfa"])
        self.assertAlmostEqual(comparacion["margenes"][1]["margen"], 1 / 1.8 + 1 / 3 + 1 / 4 - 1)

    def test_usa_la_ultima_cartilla_confirmada_de_cada_casa(self):
        partido = self.partido(1)
        alfa = self.casa("Casa Alfa")["id"]
        self.ofrecer(alfa, partido, local=1.8)
        self.ofrecer(alfa, partido, local=1.9)
        self.ofrecer(alfa, partido, confirmar=False, local=5.0)
        comparacion = self.comparacion(partido)
        self.assertEqual([c["cuota"] for c in comparacion["opciones"][0]["cuotas"]], [1.9])
        self.assertEqual(comparacion["margenes"], [])

    def test_pone_al_lado_la_cuota_justa_del_mercado(self):
        partido = self.partido(1)
        with psycopg.connect(self.url) as db:
            for fuente in ("a", "b", "c"):
                for resultado in ("local", "empate", "visita"):
                    db.execute(
                        """INSERT INTO market_odds (match_id, fuente, mercado, resultado, cuota)
                           VALUES (%s, %s, 'ganador', %s, 2.8)""",
                        [partido, fuente, resultado],
                    )
        self.ofrecer(self.casa()["id"], partido, local=2.5)
        self.assertAlmostEqual(self.comparacion(partido)["opciones"][0]["cuota_justa"], 3)

    def test_cada_usuario_compara_solo_sus_cuotas(self):
        partido = self.partido(1)
        self.ofrecer(self.casa("Casa Alfa")["id"], partido, local=1.8)
        self.aprobar_otro()
        self.usar(self.pedir("POST", "/login", 200, email=OTRO, clave=CLAVE)["token"])
        self.assertEqual(self.comparacion(partido), {"opciones": [], "margenes": []})


class Modelo(ApiConBase):
    equipos = ["Alfa", "Beta", "Gamma", "Delta", "Epsilon", "Zeta", "Eta", "Theta", "Iota", "Kappa"]

    def temporada(self, codigo, anio):
        filas = []
        for i, local in enumerate(self.equipos):
            for j, visita in enumerate(self.equipos):
                if i != j:
                    filas.append({
                        "utcDate": f"{anio}-{8 + (i + j) % 4:02d}-{1 + (3 * i + j) % 28:02d}T15:00:00Z",
                        "homeTeam": {"name": f"{local} FC", "shortName": local},
                        "awayTeam": {"name": f"{visita} FC", "shortName": visita},
                        "score": {"fullTime": {"home": (i + 2 * j) % 4, "away": (2 * i + j) % 3}},
                    })
        return filas

    def proximo(self, local="Alfa", visita="Beta", clave="soccer_epl"):
        competicion = next(c for c in self.pedir("GET", "/competitions", 200) if c["clave_cuotas"] == clave)
        fecha = datetime.now(timezone.utc) + timedelta(days=2)
        return self.pedir(
            "POST", "/matches", 201,
            local=local, visita=visita, fecha=fecha.isoformat(), competition_id=competicion["id"],
        )["id"]

    def ficha(self, partido):
        return self.pedir("POST", f"/matches/{partido}/analyze", 200)

    def test_guarda_un_pronostico_por_partido(self):
        partido = self.proximo()
        self.assertEqual(pronosticos.actualizar(self.temporada), 1)
        probabilidades = self.ficha(partido)["probabilidades"]
        ganador = [p["probabilidad"] for p in probabilidades if p["mercado"] == "ganador"]
        self.assertAlmostEqual(sum(ganador), 1)
        self.assertEqual({p["version_modelo"] for p in probabilidades}, {"dixon-coles-1"})
        pronosticos.actualizar(self.temporada)
        with psycopg.connect(self.url) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM predictions").fetchone()[0], len(probabilidades))

    def test_no_adivina_equipos_desconocidos(self):
        partido = self.proximo("Alfa", "Equipo Ajeno")
        self.assertEqual(pronosticos.actualizar(self.temporada), 0)
        self.assertEqual(self.ficha(partido)["probabilidades"], [])

    def test_sigue_sin_la_temporada_anterior(self):
        self.proximo()
        actual = datetime.now(timezone.utc)
        primera = actual.year if actual.month >= 7 else actual.year - 1

        def consultar(codigo, anio):
            if anio != primera:
                raise cuotas.SinRespuesta("error HTTP 403")
            return self.temporada(codigo, anio - 1)

        self.assertEqual(pronosticos.actualizar(consultar), 1)

    def test_una_liga_sin_respuesta_no_detiene_las_demas(self):
        self.proximo()
        self.proximo("Gamma", "Delta", "soccer_spain_la_liga")

        def consultar(codigo, anio):
            if codigo == "PL":
                raise cuotas.SinRespuesta("error HTTP 429")
            return self.temporada(codigo, anio)

        self.assertEqual(automatico.calcular_pronosticos(consultar), 1)

    def test_sin_partidos_proximos_no_consulta(self):
        def consultar(codigo, anio):
            raise AssertionError("no debía consultar")

        self.assertEqual(pronosticos.actualizar(consultar), 0)


class Capturas(ApiConBase):
    imagen = {"tipo": "image/png", "datos": "iVBORw0KGgo="}

    def test_lee_y_empareja_sin_guardar_nada(self):
        casa = self.casa()["id"]
        partido = self.partido(1)
        lectura = {
            "casa": "Casa Ficticia",
            "selecciones": [{
                "local": "Local Ficticio 1", "visita": "Visita Ficticia 1", "mercado": "ganador",
                "pronostico": "local", "linea": None, "cuota": "1,80", "formato": "decimal", "confianza": 0.9,
            }],
        }
        with patch.dict(os.environ, VISION_API_KEY="clave-ficticia"), patch.object(vision, "leer", return_value=lectura):
            self.assertTrue(self.pedir("GET", "/captures", 200)["disponible"])
            respuesta = self.pedir("POST", "/captures/read", 200, bookmaker_id=casa, imagenes=[self.imagen])
        [fila] = respuesta["selecciones"]
        self.assertEqual((fila["match_id"], fila["cuota"], fila["avisos"]), (partido, "1,80", []))
        self.assertEqual(self.pedir("GET", "/slips", 200), [])
        elegida = {k: fila[k] for k in ("match_id", "mercado", "pronostico", "linea", "cuota", "confianza_lectura")}
        cartilla = self.pedir("POST", "/slips", 201, bookmaker_id=casa, selecciones=[elegida])
        self.assertEqual(cartilla["selecciones"][0]["confianza_lectura"], 0.9)

    def leer(self, casa, local, visita):
        lectura = {"casa": None, "selecciones": [{
            "local": local, "visita": visita, "mercado": "ganador", "pronostico": "local",
            "linea": None, "cuota": "1,80", "formato": "decimal", "confianza": 0.9,
        }]}
        with patch.dict(os.environ, VISION_API_KEY="clave-ficticia"), patch.object(vision, "leer", return_value=lectura):
            return self.pedir("POST", "/captures/read", 200, bookmaker_id=casa, imagenes=[self.imagen])["selecciones"][0]

    def test_recuerda_como_llama_cada_casa_a_los_equipos(self):
        casa, otra = self.casa("Casa Alfa")["id"], self.casa("Casa Beta")["id"]
        primero, segundo = self.partido(1), self.partido(2)
        leida = self.leer(casa, "Los Azules", "Los Rojos")
        self.assertIsNone(leida["match_id"])
        campos = ("mercado", "pronostico", "linea", "cuota", "local_leido", "visita_leida")

        def guardar(partido, casa_id):
            elegida = {**{campo: leida[campo] for campo in campos}, "match_id": partido}
            self.pedir("POST", "/slips", 201, bookmaker_id=casa_id, selecciones=[elegida])

        guardar(primero, None)
        self.assertIsNone(self.leer(casa, "Los Azules", "Los Rojos")["match_id"])
        guardar(primero, casa)
        self.assertEqual(self.leer(casa, "LOS AZULES", "Los Rojos FC")["match_id"], primero)
        self.assertIsNone(self.leer(otra, "Los Azules", "Los Rojos")["match_id"])
        guardar(segundo, casa)
        self.assertEqual(self.leer(casa, "Los Azules", "Los Rojos")["match_id"], segundo)

    def test_rechaza_lo_que_no_sirve(self):
        casa = self.casa()["id"]
        with patch.dict(os.environ, VISION_API_KEY=""):
            self.assertFalse(self.pedir("GET", "/captures", 200)["disponible"])
            self.pedir("POST", "/captures/read", 503, bookmaker_id=casa, imagenes=[self.imagen])
        with patch.dict(os.environ, VISION_API_KEY="clave-ficticia"):
            falsa = {"tipo": "image/png", "datos": "aG9sYQ=="}
            self.pedir("POST", "/captures/read", 422, bookmaker_id=casa, imagenes=[falsa])
            self.pedir("POST", "/captures/read", 422, bookmaker_id=casa, imagenes=[self.imagen] * 6)
            falla = patch.object(vision, "leer", side_effect=vision.SinRespuesta("límite del plan alcanzado"))
            with falla:
                self.pedir("POST", "/captures/read", 502, bookmaker_id=casa, imagenes=[self.imagen])

    def test_acepta_un_pdf(self):
        pdf = {"tipo": "application/pdf", "datos": "JVBERi0xLjQK"}
        lectura = {"casa": None, "selecciones": []}
        entorno = patch.dict(os.environ, VISION_API_KEY="clave-ficticia")
        with entorno, patch.object(vision, "leer", return_value=lectura) as leer:
            self.pedir("POST", "/captures/read", 200, imagenes=[pdf])
            self.pedir("POST", "/captures/read", 422, imagenes=[{**pdf, "datos": "aG9sYQ=="}])
        self.assertEqual(leer.call_count, 1)

    def test_pide_sesion(self):
        del self.cliente.headers["Authorization"]
        self.pedir("GET", "/captures", 401)


class AnalisisLibre(ApiConBase):
    def libre(self, **extra):
        cuotas.actualizar(consultar=fuente_ficticia(evento_ficticio()))
        [partido] = self.pedir("GET", "/matches", 200)
        seleccion = {"match_id": partido["id"], "mercado": "ganador", "pronostico": "local", **extra}
        cartilla = self.pedir("POST", "/slips", 201, selecciones=[seleccion])
        self.pedir("PATCH", f"/slips/{cartilla['id']}", 200, confirmar=True)
        return cartilla["id"], seleccion

    def test_sin_casa_ni_cuota(self):
        cartilla, _ = self.libre()
        analisis = self.pedir("GET", f"/slips/{cartilla}", 200)["analisis"]
        [seleccion] = analisis["selecciones"]
        self.assertEqual((seleccion["cuota"], seleccion["implicita"], seleccion["valor"]), (None, None, None))
        self.assertEqual(seleccion["conclusion"], "Sin cuota para comparar")
        self.assertAlmostEqual(seleccion["referencia"]["cuota_justa"], 2)
        self.assertIsNone(seleccion["referencia"]["valor"])
        total = analisis["combinada_mercado"]
        self.assertAlmostEqual(total["cuota_justa"], 2)
        self.assertEqual((total["cuota_total"], total["valor"]), (None, None))
        self.assertEqual(analisis["margenes"], [])
        self.assertEqual(self.pedir("GET", "/slips", 200)[0]["casa"], "Análisis libre")

    def test_sin_casa_no_se_apuesta_ni_se_recomienda(self):
        cartilla, _ = self.libre(cuota=1.8)
        self.pedir("POST", "/bets", 409, slip_id=cartilla, monto=1000)
        self.pedir("POST", f"/slips/{cartilla}/recommend", 409, monto=1000)

    def test_pasar_el_analisis_a_una_casa(self):
        cartilla, seleccion = self.libre()
        casa = self.casa()["id"]
        cambiada = self.pedir("PATCH", f"/slips/{cartilla}", 200, bookmaker_id=casa)
        self.assertEqual((cambiada["estado"], cambiada["bookmaker_id"]), ("borrador", casa))
        self.pedir("PATCH", f"/slips/{cartilla}", 422, confirmar=True)
        self.pedir("PATCH", f"/slips/{cartilla}", 422, selecciones=[seleccion])
        self.pedir("PATCH", f"/slips/{cartilla}", 200, selecciones=[{**seleccion, "cuota": 1.8}], confirmar=True)
        self.pedir("POST", "/bets", 201, slip_id=cartilla, monto=1000)

    def test_con_casa_la_cuota_es_obligatoria(self):
        seleccion = {"match_id": self.partido(1), "mercado": "ganador", "pronostico": "local"}
        self.pedir("POST", "/slips", 422, bookmaker_id=self.casa()["id"], selecciones=[seleccion])


class Resultados(ApiConBase):
    def jugado(self, pronostico="local"):
        cuotas.actualizar(consultar=fuente_ficticia(evento_ficticio()))
        [partido] = self.pedir("GET", "/matches", 200)
        seleccion = {"match_id": partido["id"], "mercado": "ganador", "pronostico": pronostico, "cuota": 2.5}
        cartilla = self.pedir("POST", "/slips", 201, bookmaker_id=self.casa()["id"], selecciones=[seleccion])
        self.pedir("PATCH", f"/slips/{cartilla['id']}", 200, confirmar=True)
        self.pedir("POST", "/bets", 201, slip_id=cartilla["id"], monto=1000)
        with psycopg.connect(self.url) as db:
            db.execute("UPDATE matches SET fecha = now() - interval '1 day'")
        return cartilla["id"]

    def fuente(self, local, visita, terminado=True):
        def consultar(ruta, **parametros):
            goles = [{"name": "Local Ficticio", "score": str(local)}, {"name": "Visita Ficticia", "score": str(visita)}]
            evento = {
                "id": "evento-ficticio", "completed": terminado, "scores": goles,
                "home_team": "Local Ficticio", "away_team": "Visita Ficticia",
            }
            return [evento], "398"

        return consultar

    def buscar(self, codigo=200, **fuente):
        with patch.dict(os.environ, ODDS_API_KEY="ficticia"):
            with patch.object(resultados, "pedir_a_odds", self.fuente(**fuente)):
                return self.pedir("POST", "/results/refresh", codigo)

    def test_cierra_la_apuesta_y_marca_el_acierto(self):
        cartilla = self.jugado()
        datos = self.buscar(local=2, visita=1)
        self.assertEqual((datos["partidos"], datos["apuestas_cerradas"]), (1, 1))
        [apuesta] = self.pedir("GET", "/bets", 200)
        self.assertEqual((apuesta["resultado"], apuesta["ganancia"]), ("ganada", 1500))
        [seleccion] = self.pedir("GET", f"/slips/{cartilla}", 200)["analisis"]["selecciones"]
        self.assertEqual((seleccion["marcador"], seleccion["acierto"]), ("2-1", True))
        self.assertEqual(self.buscar(local=0, visita=3)["apuestas_cerradas"], 0)

    def test_apuesta_perdida(self):
        self.jugado()
        self.buscar(local=0, visita=1)
        [apuesta] = self.pedir("GET", "/bets", 200)
        self.assertEqual((apuesta["resultado"], apuesta["ganancia"]), ("perdida", -1000))

    def test_la_tarea_diaria_cierra_sin_sesion(self):
        self.jugado()
        datos = automatico.buscar_resultados(self.fuente(local=2, visita=1))
        self.assertEqual((datos["partidos"], datos["apuestas_cerradas"]), (1, 1))
        [apuesta] = self.pedir("GET", "/bets", 200)
        self.assertEqual(apuesta["resultado"], "ganada")

    def test_partido_sin_terminar_no_se_cierra(self):
        self.jugado()
        datos = self.buscar(local=1, visita=0, terminado=False)
        self.assertEqual((datos["partidos"], datos["apuestas_cerradas"]), (0, 0))

    def test_solo_el_administrador(self):
        self.aprobar_otro()
        self.usar(self.cliente.post("/login", json={"email": OTRO, "clave": CLAVE}).json()["token"])
        self.buscar(403, local=1, visita=0)


class Automatico(ApiConBase):
    def fuente(self, restantes="400"):
        self.pedidos = []
        base = fuente_ficticia(self.evento)

        def consultar(ruta, **parametros):
            self.pedidos.append(ruta)
            datos, _ = base(ruta, **parametros)
            return datos, restantes

        return consultar

    def atrasar_capturas(self, intervalo):
        with psycopg.connect(self.url) as db:
            db.execute("UPDATE market_odds SET capturado_en = capturado_en - %s::interval", [intervalo])

    def empezar(self):
        with psycopg.connect(self.url) as db:
            db.execute("UPDATE matches SET fecha = fecha - interval '10 minutes'")
        self.atrasar_capturas("10 minutes")

    def apostar(self):
        self.evento = evento_ficticio(5 / 1440)
        cuotas.actualizar(consultar=fuente_ficticia(self.evento))
        self.atrasar_capturas("2 hours")
        [partido] = self.pedir("GET", "/matches", 200)
        seleccion = {
            "match_id": partido["id"], "mercado": "total_goles", "pronostico": "mas", "linea": 2.5, "cuota": 2.5,
        }
        cartilla = self.cartilla(self.casa()["id"], [seleccion])
        self.pedir("POST", "/bets", 201, slip_id=cartilla["id"], monto=1000)

    def apuesta(self):
        [apuesta] = self.pedir("GET", "/bets", 200)
        return apuesta

    def test_guarda_la_cuota_de_cierre_sin_margen(self):
        self.apostar()
        self.assertEqual(automatico.capturar_cierres(self.fuente()), 0)
        self.assertIn("/sports/soccer_spain_la_liga/odds", self.pedidos)
        automatico.capturar_cierres(self.fuente())
        self.assertEqual(self.pedidos, [])
        self.empezar()
        self.assertEqual(automatico.capturar_cierres(self.fuente()), 1)
        self.assertEqual(self.apuesta()["cuota_cierre"], 2.0)
        self.assertAlmostEqual(self.apuesta()["clv"], 0.25)

    def test_no_reemplaza_la_cuota_anotada_a_mano(self):
        self.apostar()
        automatico.capturar_cierres(self.fuente())
        self.pedir("PATCH", f"/bets/{self.apuesta()['id']}", 200, cuota_cierre=2.2)
        self.empezar()
        self.assertEqual(automatico.capturar_cierres(self.fuente()), 0)
        self.assertEqual(self.apuesta()["cuota_cierre"], 2.2)

    def test_una_captura_antigua_no_sirve_de_cierre(self):
        self.apostar()
        self.empezar()
        self.assertEqual(automatico.capturar_cierres(self.fuente()), 0)
        self.assertIsNone(self.apuesta()["cuota_cierre"])

    def test_sin_apuestas_no_gasta_creditos(self):
        self.evento = evento_ficticio(5 / 1440)
        automatico.capturar_cierres(self.fuente())
        self.assertEqual(self.pedidos, [])

    def test_el_historial_respeta_la_reserva(self):
        self.evento = evento_ficticio()
        self.assertIsNone(automatico.guardar_historial(self.fuente(restantes="40")))
        self.assertEqual(self.pedidos, ["/sports"])
        self.assertEqual(automatico.guardar_historial(self.fuente())["partidos"], 1)


class Pronosticos(ApiConBase):
    def analizar(self, veces=1):
        cuotas.actualizar(consultar=fuente_ficticia(evento_ficticio()))
        [partido] = self.pedir("GET", "/matches", 200)
        seleccion = {"match_id": partido["id"], "mercado": "ganador", "pronostico": "local"}
        for _ in range(veces):
            cartilla = self.pedir("POST", "/slips", 201, selecciones=[seleccion])
            self.pedir("PATCH", f"/slips/{cartilla['id']}", 200, confirmar=True)

    def jugar(self, guardado_antes):
        with psycopg.connect(self.url) as db:
            db.execute("UPDATE matches SET fecha = now() - interval '1 day', marcador = '2-0'")
            if guardado_antes:
                db.execute("UPDATE selections SET creado_en = now() - interval '2 days'")
        return self.pedir("GET", "/metrics", 200)["pronosticos"]

    def test_cuenta_una_vez_cada_pronostico_con_resultado(self):
        self.analizar(veces=2)
        datos = self.jugar(guardado_antes=True)
        self.assertEqual((datos["resueltos"], datos["acertados"]), (1, 1))
        self.assertAlmostEqual(datos["esperados"], 0.5)

    def test_lo_guardado_despues_de_empezar_no_cuenta(self):
        self.analizar()
        self.assertEqual(self.jugar(guardado_antes=False)["resueltos"], 0)

    def test_cada_usuario_ve_solo_los_suyos(self):
        self.analizar()
        self.jugar(guardado_antes=True)
        self.aprobar_otro()
        self.usar(self.cliente.post("/login", json={"email": OTRO, "clave": CLAVE}).json()["token"])
        self.assertEqual(self.pedir("GET", "/metrics", 200)["pronosticos"]["resueltos"], 0)


if __name__ == "__main__":
    unittest.main()
