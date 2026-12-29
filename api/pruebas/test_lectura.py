import io
import json
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from lectura import procesar, vision

PARTIDOS = [
    {"id": 1, "local": "Rayo Vallecano", "visita": "Atlético Madrid"},
    {"id": 2, "local": "Manchester City", "visita": "Arsenal"},
    {"id": 3, "local": "Manchester United", "visita": "Arsenal"},
]


def dato(**cambios):
    return {
        "local": "Rayo Vallecano", "visita": "Atletico Madrid", "mercado": "ganador", "pronostico": "local",
        "linea": None, "cuota": "4,50", "formato": "decimal", "confianza": 0.95, **cambios,
    }


def preparar(*datos, formato="decimal"):
    return procesar.preparar({"selecciones": list(datos)}, formato, PARTIDOS)


class Emparejar(unittest.TestCase):
    def test_ignora_tildes_y_abreviaturas_cortas(self):
        self.assertEqual(procesar.emparejar("Rayo Vallecano FC", "Atl. Madrid", PARTIDOS), 1)

    def test_no_adivina_entre_equipos_parecidos(self):
        self.assertEqual(procesar.emparejar("Manchester City", "Arsenal", PARTIDOS), 2)
        self.assertIsNone(procesar.emparejar("Manchester", "Arsenal", PARTIDOS))

    def test_equipo_desconocido(self):
        self.assertIsNone(procesar.emparejar("Colo-Colo", "Arsenal", PARTIDOS))
        self.assertIsNone(procesar.emparejar("", "Arsenal", PARTIDOS))


class Preparar(unittest.TestCase):
    def test_usa_los_nombres_aprendidos(self):
        lectura = {"selecciones": [dato(local="El Rayito", visita="Los Colchoneros F.C.")]}
        [sin_alias] = procesar.preparar(lectura, "decimal", PARTIDOS)
        alias = {"el rayito": "Rayo Vallecano", "los colchoneros f c": "Atlético Madrid"}
        [con_alias] = procesar.preparar(lectura, "decimal", PARTIDOS, alias)
        self.assertEqual((sin_alias["match_id"], con_alias["match_id"]), (None, 1))
        self.assertEqual((con_alias["local_leido"], con_alias["texto"].split(" – ")[0]), ("El Rayito",) * 2)

    def test_fila_completa(self):
        [fila] = preparar(dato())
        self.assertEqual((fila["match_id"], fila["cuota"], fila["elegida"], fila["avisos"]), (1, "4,50", True, []))

    def test_no_completa_lo_que_no_se_lee(self):
        [fila] = preparar(dato(local="Otro", cuota=None, pronostico=None, confianza=0.3))
        self.assertEqual((fila["match_id"], fila["cuota"], fila["pronostico"]), (None, "", ""))
        self.assertEqual(
            set(fila["avisos"]),
            {procesar.SIN_CUOTA, procesar.SIN_PRONOSTICO, procesar.NO_RECONOCIDO, procesar.POCA_CONFIANZA},
        )

    def test_cuotas_invalidas_quedan_vacias(self):
        for texto in ("0,5", "abc", "inf", "1/0"):
            self.assertEqual(procesar.cuota_leida(texto, "decimal"), "")
        self.assertEqual(procesar.cuota_leida("-120", "americana"), "-120")

    def test_formato_distinto_al_de_la_casa(self):
        [fila] = preparar(dato(cuota="+350", formato="americana"))
        self.assertEqual(fila["cuota"], "")
        self.assertIn("formato americana", fila["avisos"][0])

    def test_une_repetidas_y_avisa_si_difieren(self):
        [fila] = preparar(dato(), dato(), dato(cuota="4,20"))
        self.assertEqual(fila["cuota"], "4,50")
        self.assertIn("4,20", fila["avisos"][0])

    def test_varias_opciones_del_mismo_partido_no_van_en_la_combinada(self):
        filas = preparar(dato(), dato(pronostico="empate"))
        self.assertEqual([f["elegida"] for f in filas], [False, False])

    def test_mercados_con_linea_y_sin_modelo(self):
        goles, corners = preparar(
            dato(mercado="total_goles", pronostico="mas"),
            dato(mercado="otro", nombre_mercado="Córners", pronostico="Más de 9,5"),
        )
        self.assertIn(procesar.SIN_LINEA, goles["avisos"])
        self.assertEqual((corners["mercado"], corners["pronostico"]), ("Córners", "Más de 9,5"))

    def test_lectura_sin_forma(self):
        with self.assertRaises(ValueError):
            procesar.preparar([], "decimal", PARTIDOS)


class Vision(unittest.TestCase):
    def pedir(self, respuesta):
        recibido = {}

        def abrir(pedido, timeout):
            recibido.update(cuerpo=json.loads(pedido.data), cabeceras=dict(pedido.header_items()), url=pedido.full_url)
            return io.BytesIO(json.dumps(respuesta).encode())

        with patch.dict(os.environ, VISION_API_KEY="clave-ficticia"), patch("urllib.request.urlopen", abrir):
            archivos = [{"tipo": "image/png", "datos": "aGVsbG8="}, {"tipo": "application/pdf", "datos": "JVBERi0="}]
            return vision.leer(archivos), recibido

    def test_envia_sin_guardar_y_lee_la_respuesta(self):
        partes = [{"type": "text", "text": '{"casa": null, '}, {"type": "text", "text": '"selecciones": []}'}]
        respuesta = {"status": "completed", "steps": [{"type": "thought"}, {"type": "model_output", "content": partes}]}
        lectura, recibido = self.pedir(respuesta)
        self.assertEqual(lectura, {"casa": None, "selecciones": []})
        self.assertIs(recibido["cuerpo"]["store"], False)
        self.assertNotIn("clave-ficticia", recibido["url"])
        self.assertEqual(recibido["cuerpo"]["input"][1]["mime_type"], "image/png")
        self.assertEqual([parte["type"] for parte in recibido["cuerpo"]["input"]], ["text", "image", "document"])

    def test_muestra_el_motivo_del_rechazo(self):
        cuerpo = io.BytesIO(json.dumps([{"error": {"message": "API key not valid"}}]).encode())
        error = HTTPError(vision.URL, 400, "Bad Request", {}, cuerpo)
        with patch.dict(os.environ, VISION_API_KEY="clave-ficticia"), patch("urllib.request.urlopen", side_effect=error):
            with self.assertRaisesRegex(vision.SinRespuesta, "400: API key not valid"):
                vision.leer([])

    def probar_fallos(self, *codigos, propio=""):
        usados = []

        def abrir(pedido, timeout):
            usados.append(json.loads(pedido.data)["model"])
            if len(usados) <= len(codigos):
                raise HTTPError(vision.URL, codigos[len(usados) - 1], "error", {}, io.BytesIO(b"{}"))
            partes = [{"type": "text", "text": '{"selecciones": []}'}]
            respuesta = {"status": "completed", "steps": [{"type": "model_output", "content": partes}]}
            return io.BytesIO(json.dumps(respuesta).encode())

        entorno = patch.dict(os.environ, VISION_API_KEY="clave-ficticia", VISION_MODEL=propio)
        with entorno, patch("urllib.request.urlopen", abrir):
            try:
                return vision.leer([]), usados
            except vision.SinRespuesta as error:
                return str(error), usados

    def test_saturado_prueba_el_otro_modelo(self):
        lectura, usados = self.probar_fallos(503)
        self.assertEqual((lectura, usados), ({"selecciones": []}, list(vision.MODELOS)))

    def test_modelo_propio_va_primero_y_sin_repetir(self):
        _, usados = self.probar_fallos(429, propio=vision.MODELOS[1])
        self.assertEqual(usados, [vision.MODELOS[1], vision.MODELOS[0]])

    def test_todos_saturados(self):
        motivo, usados = self.probar_fallos(503, 429)
        self.assertEqual((motivo, len(usados)), (vision.SIN_CUPO, 2))

    def test_otro_error_no_reintenta(self):
        motivo, usados = self.probar_fallos(400)
        self.assertEqual((motivo, len(usados)), ("error HTTP 400", 1))

    def test_lectura_incompleta(self):
        with self.assertRaises(vision.SinRespuesta):
            self.pedir({"status": "incomplete", "steps": []})


if __name__ == "__main__":
    unittest.main()
