import json
import os
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from difflib import SequenceMatcher

from app.db import conectar
from ingesta.cuotas import SinRespuesta
from lectura.procesar import nombre_clave, parecido
from modelos.futbol import VERSION, Partido, entrenar, predecir

URL = "https://api.football-data.org/v4/competitions"
COMPETICIONES = {
    "soccer_epl": ("PL", False),
    "soccer_spain_la_liga": ("PD", False),
    "soccer_italy_serie_a": ("SA", False),
    "soccer_germany_bundesliga": ("BL1", False),
    "soccer_france_ligue_one": ("FL1", False),
    "soccer_brazil_campeonato": ("BSA", True),
}
PAUSA = 7
PARECIDO_MINIMO = 0.75

PROXIMOS = """
    SELECT m.id, l.nombre AS local, v.nombre AS visita
    FROM matches m
    JOIN competitions c ON c.id = m.competition_id
    JOIN competitors l ON l.id = m.local_id
    JOIN competitors v ON v.id = m.visita_id
    WHERE c.clave_cuotas = %s AND m.fecha > now()
    ORDER BY m.fecha, m.id
"""

EQUIPOS = """
    SELECT DISTINCT e.nombre
    FROM matches m
    JOIN competitions c ON c.id = m.competition_id
    JOIN competitors e ON e.id IN (m.local_id, m.visita_id)
    WHERE c.clave_cuotas = %s
"""


def pedir_a_football_data(codigo, temporada):
    peticion = urllib.request.Request(
        f"{URL}/{codigo}/matches?season={temporada}&status=FINISHED",
        headers={"X-Auth-Token": os.environ["FOOTBALL_DATA_KEY"]},
    )
    time.sleep(PAUSA)
    try:
        with urllib.request.urlopen(peticion, timeout=60) as respuesta:
            return json.load(respuesta)["matches"]
    except urllib.error.HTTPError as error:
        raise SinRespuesta(f"{codigo} {temporada}: error HTTP {error.code}") from None
    except (urllib.error.URLError, TimeoutError):
        raise SinRespuesta(f"{codigo} {temporada}: sin conexión") from None


def partidos_de(filas):
    jugados = []
    for fila in filas:
        goles = fila["score"]["fullTime"]
        if goles["home"] is not None and goles["away"] is not None:
            jugados.append(Partido(
                date.fromisoformat(fila["utcDate"][:10]),
                fila["homeTeam"]["name"],
                fila["awayTeam"]["name"],
                goles["home"],
                goles["away"],
            ))
    return jugados


def nombres_de(filas):
    nombres = {}
    for fila in filas:
        for equipo in (fila["homeTeam"], fila["awayTeam"]):
            nombres[equipo["name"]] = [n for n in (equipo["name"], equipo.get("shortName")) if n]
    return nombres


def _puntaje(propio, variantes):
    return max(
        (parecido(propio, v), SequenceMatcher(None, nombre_clave(propio), nombre_clave(v)).ratio())
        for v in variantes
    )


def emparejar_equipos(propios, ajenos):
    pares = sorted(
        ((_puntaje(propio, variantes), propio, ajeno) for propio in propios for ajeno, variantes in ajenos.items()),
        reverse=True,
    )
    asignados = {}
    for (puntaje, _), propio, ajeno in pares:
        if puntaje >= PARECIDO_MINIMO and propio not in asignados and ajeno not in asignados.values():
            asignados[propio] = ajeno
    return asignados


def guardar(db, partido_id, probabilidades):
    db.execute("DELETE FROM predictions WHERE match_id = %s AND version_modelo = %s", [partido_id, VERSION])
    for p in probabilidades:
        db.execute(
            """INSERT INTO predictions (match_id, version_modelo, mercado, resultado, linea, probabilidad)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [partido_id, VERSION, p.mercado, p.resultado, p.linea, p.probabilidad],
        )


def actualizar(consultar=None, hoy=None):
    consultar = consultar or pedir_a_football_data
    hoy = hoy or datetime.now(timezone.utc).date()
    total = 0
    for clave, (codigo, por_anio) in COMPETICIONES.items():
        with conectar() as db:
            proximos = db.execute(PROXIMOS, [clave]).fetchall()
            propios = [f["nombre"] for f in db.execute(EQUIPOS, [clave]).fetchall()]
        if not proximos:
            continue
        temporada = hoy.year if por_anio or hoy.month >= 7 else hoy.year - 1
        try:
            filas = consultar(codigo, temporada)
        except SinRespuesta as error:
            print(error)
            continue
        try:
            filas = consultar(codigo, temporada - 1) + filas
        except SinRespuesta as error:
            print(f"Sin temporada anterior: {error}")
        equipos = emparejar_equipos(propios, nombres_de(filas))
        modelo = entrenar(partidos_de(filas), hoy + timedelta(days=1))
        guardados = 0
        with conectar() as db:
            for partido in proximos:
                local, visita = equipos.get(partido["local"]), equipos.get(partido["visita"])
                probabilidades = predecir(modelo, local, visita) if local and visita else None
                if probabilidades:
                    guardar(db, partido["id"], probabilidades)
                    guardados += 1
        total += guardados
        print(f"{codigo}: {guardados} de {len(proximos)} partidos con pronóstico")
        sin_pareja = sorted(
            {p[lado] for p in proximos for lado in ("local", "visita") if p[lado] not in equipos}
        )
        if sin_pareja:
            print(f"{codigo}: equipos sin reconocer: {', '.join(sin_pareja)}")
    print(f"Partidos con pronóstico: {total}")
    return total
