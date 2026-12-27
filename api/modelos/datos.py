import json
from datetime import date

from modelos.futbol import Partido

TERMINADOS = {"FT", "AET", "PEN"}


def _respuestas(cache):
    for archivo in sorted(cache.glob("*.json")):
        datos = json.loads(archivo.read_text(encoding="utf-8"))
        if isinstance(datos, dict) and "get" in datos:
            yield datos["get"], datos["response"]


def cargar_ligas(cache):
    respuestas = list(_respuestas(cache))
    ligas = {
        fila["league"]["id"]
        for consulta, filas in respuestas if consulta == "leagues"
        for fila in filas if fila["league"]["type"] == "League"
    }
    partidos = {}
    for consulta, filas in respuestas:
        if consulta != "fixtures":
            continue
        for fila in filas:
            liga, goles = fila["league"], fila["score"]["fulltime"]
            if liga["id"] not in ligas or fila["fixture"]["status"]["short"] not in TERMINADOS:
                continue
            if goles["home"] is None or goles["away"] is None:
                continue
            nombre = f"{liga['country']}, {liga['name']} {liga['season']}"
            partidos.setdefault(nombre, {})[fila["fixture"]["id"]] = Partido(
                date.fromisoformat(fila["fixture"]["date"][:10]),
                str(fila["teams"]["home"]["id"]),
                str(fila["teams"]["away"]["id"]),
                goles["home"],
                goles["away"],
            )
    return {
        nombre: sorted(por_id.values(), key=lambda p: (p.fecha, p.local))
        for nombre, por_id in sorted(partidos.items())
    }
