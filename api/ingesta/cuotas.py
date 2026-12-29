import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from app.db import conectar
from app.rutas.partidos import guardar_equipo

URL = "https://api.the-odds-api.com/v4"
REGION = "eu"
MERCADOS = "h2h,totals"
ETAPA_POR_DEFECTO = 2


class SinRespuesta(Exception):
    pass


def pedir_a_odds(ruta, **parametros):
    secretos = {"apiKey": os.environ["ODDS_API_KEY"]}
    url = URL + ruta + "?" + urllib.parse.urlencode({**parametros, **secretos})
    try:
        with urllib.request.urlopen(url, timeout=60) as respuesta:
            return json.load(respuesta), respuesta.headers.get("x-requests-remaining")
    except urllib.error.HTTPError as error:
        raise SinRespuesta(f"{ruta}: error HTTP {error.code}") from None
    except (urllib.error.URLError, TimeoutError):
        raise SinRespuesta(f"{ruta}: sin conexión") from None


def filas_de_cuotas(evento):
    ganadores = {evento["home_team"]: "local", "Draw": "empate", evento["away_team"]: "visita"}
    for casa in evento["bookmakers"]:
        for mercado in casa["markets"]:
            for opcion in mercado["outcomes"]:
                if mercado["key"] == "h2h":
                    fila = ("ganador", ganadores.get(opcion["name"]), None)
                elif mercado["key"] == "totals":
                    fila = ("total_goles", {"Over": "mas", "Under": "menos"}.get(opcion["name"]), opcion["point"])
                else:
                    continue
                if fila[1] and opcion["price"] > 1:
                    yield (casa["key"], *fila, opcion["price"])


def guardar(db, competicion, evento):
    local = guardar_equipo(db, evento["home_team"])
    visita = guardar_equipo(db, evento["away_team"])
    db.execute(
        """UPDATE matches SET id_externo = %(externo)s, competition_id = %(competicion)s
           WHERE local_id = %(local)s AND visita_id = %(visita)s AND fecha = %(fecha)s AND id_externo IS NULL""",
        {"externo": evento["id"], "competicion": competicion, "local": local, "visita": visita,
         "fecha": evento["commence_time"]},
    )
    partido = db.execute(
        """INSERT INTO matches (competition_id, local_id, visita_id, fecha, id_externo)
           VALUES (%s, %s, %s, %s, %s)
           ON CONFLICT (id_externo) DO UPDATE SET fecha = excluded.fecha
           RETURNING id""",
        [competicion, local, visita, evento["commence_time"], evento["id"]],
    ).fetchone()["id"]
    for fuente, mercado, resultado, linea, cuota in filas_de_cuotas(evento):
        db.execute(
            """INSERT INTO market_odds (match_id, fuente, mercado, resultado, linea, cuota)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [partido, fuente, mercado, resultado, linea, cuota],
        )


def actualizar(etapa=ETAPA_POR_DEFECTO, consultar=None, claves=None):
    consultar = consultar or pedir_a_odds
    activas = {deporte["key"] for deporte in consultar("/sports")[0] if deporte["active"]}
    with conectar() as db:
        competiciones = db.execute(
            """SELECT id, pais, nombre, clave_cuotas FROM competitions
               WHERE clave_cuotas IS NOT NULL AND etapa <= %s AND (%s::text[] IS NULL OR clave_cuotas = ANY(%s))
               ORDER BY etapa, pais, nombre""",
            [etapa, claves, claves],
        ).fetchall()
    restantes, total = None, 0
    for competicion in competiciones:
        etiqueta = f"{competicion['pais']}, {competicion['nombre']}"
        if competicion["clave_cuotas"] not in activas:
            print(f"{etiqueta}: fuera de temporada")
            continue
        eventos, restantes = consultar(
            f"/sports/{competicion['clave_cuotas']}/odds", regions=REGION, markets=MERCADOS, oddsFormat="decimal"
        )
        ahora = datetime.now(timezone.utc)
        proximos = [e for e in eventos if datetime.fromisoformat(e["commence_time"]) > ahora]
        with conectar() as db:
            for evento in proximos:
                guardar(db, competicion["id"], evento)
        total += len(proximos)
        print(f"{etiqueta}: {len(proximos)} partidos")
    if restantes is not None:
        print(f"Créditos restantes del mes en The Odds API: {restantes}")
    return {"partidos": total, "creditos_restantes": None if restantes is None else int(restantes)}


if __name__ == "__main__":
    if not os.environ.get("ODDS_API_KEY"):
        sys.exit("Falta ODDS_API_KEY en .env")
    try:
        actualizar(int(sys.argv[1]) if len(sys.argv) > 1 else ETAPA_POR_DEFECTO)
    except SinRespuesta as error:
        sys.exit(str(error))
