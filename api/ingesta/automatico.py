import os
import sys
from datetime import timedelta
from math import prod

from app import analisis
from app.db import conectar
from app.rutas.apuestas import cerrar_pendientes
from ingesta import cuotas, resultados

MINUTOS_ANTES = 10
ANTIGUEDAD_MAXIMA = timedelta(minutes=60)
RESERVA = 50
ETAPA_MAXIMA = 5

POR_EMPEZAR = """
    SELECT DISTINCT c.clave_cuotas
    FROM bets b
    JOIN bet_selections bs ON bs.bet_id = b.id
    JOIN selections s ON s.id = bs.selection_id
    JOIN matches m ON m.id = s.match_id
    JOIN competitions c ON c.id = m.competition_id
    WHERE b.resultado = 'pendiente' AND b.cuota_cierre IS NULL
      AND m.id_externo IS NOT NULL AND c.clave_cuotas IS NOT NULL
      AND m.fecha > now() AND m.fecha <= now() + make_interval(mins => %(minutos)s)
      AND NOT EXISTS (
          SELECT 1 FROM market_odds o
          WHERE o.match_id = m.id AND o.capturado_en >= m.fecha - make_interval(mins => %(minutos)s)
      )
"""

SIN_CIERRE = """
    SELECT b.id AS apuesta, s.match_id, s.mercado, s.pronostico, s.linea, m.fecha
    FROM bets b
    JOIN bet_selections bs ON bs.bet_id = b.id
    JOIN selections s ON s.id = bs.selection_id
    JOIN matches m ON m.id = s.match_id
    WHERE b.cuota_cierre IS NULL AND b.resultado <> 'anulada' AND NOT EXISTS (
        SELECT 1 FROM bet_selections otra
        JOIN selections so ON so.id = otra.selection_id
        LEFT JOIN matches mo ON mo.id = so.match_id
        WHERE otra.bet_id = b.id AND (mo.fecha IS NULL OR mo.fecha > now())
    )
"""


def _cuota_justa(db, fila):
    referencia, capturado = analisis.referencia_de(db, fila["match_id"])
    if capturado is None or fila["fecha"] - capturado > ANTIGUEDAD_MAXIMA:
        return None
    segun = analisis.segun_mercado({**fila, "cuota": None}, {fila["match_id"]: referencia})
    return segun and segun["cuota_justa"]


def fijar_cierres(db):
    apuestas = {}
    for fila in db.execute(SIN_CIERRE).fetchall():
        apuestas.setdefault(fila["apuesta"], []).append(fila)
    fijadas = 0
    for apuesta, filas in apuestas.items():
        justas = [_cuota_justa(db, fila) for fila in filas]
        if None in justas:
            continue
        db.execute(
            "UPDATE bets SET cuota_cierre = %s WHERE id = %s AND cuota_cierre IS NULL",
            [round(prod(justas), 3), apuesta],
        )
        fijadas += 1
    return fijadas


def capturar_cierres(consultar=None):
    consultar = consultar or cuotas.pedir_a_odds
    with conectar() as db:
        claves = [f["clave_cuotas"] for f in db.execute(POR_EMPEZAR, {"minutos": MINUTOS_ANTES}).fetchall()]
    if claves:
        cuotas.actualizar(ETAPA_MAXIMA, consultar, claves)
    with conectar() as db:
        fijadas = fijar_cierres(db)
    if fijadas:
        print(f"Cuota de cierre guardada en {fijadas} apuestas")
    return fijadas


def guardar_historial(consultar=None):
    consultar = consultar or cuotas.pedir_a_odds
    restantes = consultar("/sports")[1]
    if restantes is not None and int(restantes) < RESERVA:
        print(f"Quedan {restantes} créditos: no se guardan cuotas para dejar margen a cierres y resultados")
        return None
    return cuotas.actualizar(consultar=consultar)


def buscar_resultados(consultar=None):
    datos = resultados.actualizar(consultar)
    with conectar() as db:
        cerradas = cerrar_pendientes(db)
    print(f"Partidos con resultado: {datos['partidos']}. Apuestas cerradas: {cerradas}")
    return {**datos, "apuestas_cerradas": cerradas}


def calcular_pronosticos(consultar=None):
    from ingesta import pronosticos

    return pronosticos.actualizar(consultar)


TAREAS = {
    "cierre": capturar_cierres,
    "cuotas": guardar_historial,
    "resultados": buscar_resultados,
    "pronosticos": calcular_pronosticos,
}
CLAVES = {"pronosticos": "FOOTBALL_DATA_KEY"}


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in TAREAS:
        sys.exit(f"Uso: python -m ingesta.automatico {'|'.join(TAREAS)}")
    clave = CLAVES.get(sys.argv[1], "ODDS_API_KEY")
    if not os.environ.get(clave):
        sys.exit(f"Falta {clave} en .env")
    try:
        TAREAS[sys.argv[1]]()
    except cuotas.SinRespuesta as error:
        sys.exit(str(error))
