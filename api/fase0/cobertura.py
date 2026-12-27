import hashlib
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

URL_FUTBOL = "https://v3.football.api-sports.io"
URL_CUOTAS = "https://api.the-odds-api.com/v4"
PAUSA_FUTBOL = 6.5
PAUSA_CUOTAS = 1
TERMINADOS = {"FT", "AET", "PEN"}
RAIZ = Path(__file__).resolve().parents[2]
RUTA_COMPETICIONES = Path(__file__).with_name("competiciones.json")
RUTA_CACHE = Path(__file__).with_name("cache")
RUTA_REPORTE = RAIZ / "docs" / "fase0-resultados.md"


class SinCupo(Exception):
    pass


class SinAcceso(Exception):
    pass


def normalizar(texto):
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(plano.lower().replace("-", " ").split())


def consultar(base, ruta, parametros, cabeceras=None, secretos=None, pausa=0):
    identificador = base + ruta + "?" + urllib.parse.urlencode(sorted(parametros.items()))
    archivo = RUTA_CACHE / (hashlib.sha256(identificador.encode()).hexdigest() + ".json")
    if archivo.exists():
        return json.loads(archivo.read_text(encoding="utf-8"))
    url = base + ruta + "?" + urllib.parse.urlencode({**parametros, **(secretos or {})})
    time.sleep(pausa)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=cabeceras or {}), timeout=60) as respuesta:
            datos = json.load(respuesta)
    except urllib.error.HTTPError as error:
        if error.code == 429:
            raise SinCupo(f"{ruta}: límite de consultas alcanzado") from None
        raise SinAcceso(f"{ruta}: error HTTP {error.code}") from None
    except (urllib.error.URLError, TimeoutError) as error:
        raise SinAcceso(f"{ruta}: sin conexión ({getattr(error, 'reason', error)})") from None
    errores = datos.get("errors") if isinstance(datos, dict) else None
    if errores:
        if isinstance(errores, dict) and {"requests", "rateLimit"} & set(errores):
            raise SinCupo(f"{ruta}: {errores}")
        raise SinAcceso(f"{ruta}: {errores}")
    RUTA_CACHE.mkdir(exist_ok=True)
    archivo.write_text(json.dumps(datos), encoding="utf-8")
    return datos


def futbol(ruta, parametros):
    cabeceras = {"x-apisports-key": os.environ["API_FOOTBALL_KEY"]}
    return consultar(URL_FUTBOL, ruta, parametros, cabeceras=cabeceras, pausa=PAUSA_FUTBOL)["response"]


def cuotas(ruta, parametros):
    secretos = {"apiKey": os.environ["ODDS_API_KEY"]}
    return consultar(URL_CUOTAS, ruta, parametros, secretos=secretos, pausa=PAUSA_CUOTAS)


def buscar_ligas(competicion, ligas):
    nombres = {normalizar(nombre) for nombre in competicion["nombres"]}
    pais = normalizar(competicion["pais"])
    return [
        liga for liga in ligas
        if normalizar(liga["country"]["name"]) == pais and normalizar(liga["league"]["name"]) in nombres
    ]


def candidatas(competicion, ligas):
    pais = normalizar(competicion["pais"])
    return sorted(liga["league"]["name"] for liga in ligas if normalizar(liga["country"]["name"]) == pais)


def rango_del_plan(liga):
    anio = date.today().year
    try:
        futbol("/fixtures", {"league": liga["league"]["id"], "season": anio})
    except SinAcceso as error:
        encontrado = re.search(r"from (\d{4}) to (\d{4})", str(error))
        if not encontrado:
            raise
        return int(encontrado[1]), int(encontrado[2])
    return None


def revisar_liga(liga, rango):
    identificador = liga["league"]["id"]
    temporadas = sorted(liga["seasons"], key=lambda temporada: temporada["year"], reverse=True)
    accesibles = [t for t in temporadas if not rango or rango[0] <= t["year"] <= rango[1]]
    if not accesibles:
        raise SinAcceso("el plan no da acceso a ninguna temporada")
    temporada, terminados = accesibles[0], []
    for opcion in accesibles[:2]:
        partidos = futbol("/fixtures", {"league": identificador, "season": opcion["year"]})
        terminados = [p for p in partidos if p["fixture"]["status"]["short"] in TERMINADOS]
        if terminados:
            temporada = opcion
            break
    anio = temporada["year"]
    lesiones = len(futbol("/injuries", {"league": identificador, "season": anio}))
    xg = None
    if terminados:
        regulares = [p for p in terminados if p["league"]["round"].startswith("Regular Season")]
        ultimo = max(regulares or terminados, key=lambda p: p["fixture"]["date"])
        equipos = futbol("/fixtures/statistics", {"fixture": ultimo["fixture"]["id"]})
        xg = any(
            dato["type"] == "expected_goals" and dato["value"] is not None
            for equipo in equipos
            for dato in equipo["statistics"]
        )
    cobertura = temporada["coverage"]
    return {
        "temporada": anio,
        "partidos": len(terminados),
        "lesiones": lesiones,
        "lesiones_declaradas": cobertura.get("injuries"),
        "alineaciones": cobertura.get("fixtures", {}).get("lineups"),
        "cuotas": cobertura.get("odds"),
        "xg": xg,
    }


def si_no(valor):
    if valor is None:
        return "sin dato"
    return "sí" if valor else "no"


def revisar_futbol(competiciones):
    ligas = futbol("/leagues", {})
    filas, faltantes, rango, rango_conocido, sin_cupo = [], [], None, False, False
    for competicion in competiciones:
        encontradas = buscar_ligas(competicion, ligas)
        if not encontradas:
            faltantes.append((competicion, candidatas(competicion, ligas)))
        for liga in encontradas:
            anios = [temporada["year"] for temporada in liga["seasons"]]
            fila = [
                str(competicion["etapa"]),
                competicion["etiqueta"],
                f"{liga['league']['name']} ({liga['league']['id']})",
                f"{min(anios)}-{max(anios)} ({len(anios)})",
            ]
            detalle = None
            if not sin_cupo:
                try:
                    if not rango_conocido:
                        rango, rango_conocido = rango_del_plan(liga), True
                    detalle = revisar_liga(liga, rango)
                except SinCupo as error:
                    sin_cupo = True
                    print(f"Cupo agotado, vuelve a ejecutar más tarde. {error}", file=sys.stderr)
                except SinAcceso as error:
                    print(f"{competicion['etiqueta']}: {error}", file=sys.stderr)
                    filas.append(fila + ["error"] * 6)
                    continue
            if detalle is None:
                filas.append(fila + ["pendiente"] * 6)
                continue
            filas.append(fila + [
                str(detalle["temporada"]),
                str(detalle["partidos"]),
                f"{detalle['lesiones']} (declara: {si_no(detalle['lesiones_declaradas'])})",
                si_no(detalle["alineaciones"]),
                si_no(detalle["xg"]),
                si_no(detalle["cuotas"]),
            ])
    return filas, faltantes, rango


def revisar_cuotas(competiciones):
    listadas = {deporte["key"]: deporte for deporte in cuotas("/sports", {"all": "true"})}
    filas = []
    for competicion in competiciones:
        clave = competicion["cuotas"]
        if not clave or clave not in listadas:
            estado = "no está en la lista"
        elif not listadas[clave]["active"]:
            estado = "fuera de temporada"
        else:
            try:
                eventos = cuotas(f"/sports/{clave}/odds", {"regions": "eu", "markets": "h2h"})
                casas = {casa["key"] for evento in eventos for casa in evento["bookmakers"]}
                estado = f"{len(eventos)} partidos, {len(casas)} casas"
            except (SinCupo, SinAcceso) as error:
                print(f"{competicion['etiqueta']}: {error}", file=sys.stderr)
                estado = "pendiente"
        filas.append([str(competicion["etapa"]), competicion["etiqueta"], clave or "-", estado])
    return filas


def tabla(encabezados, filas):
    lineas = ["| " + " | ".join(encabezados) + " |", "|" + " --- |" * len(encabezados)]
    lineas += ["| " + " | ".join(fila) + " |" for fila in filas]
    return "\n".join(lineas)


def main():
    competiciones = json.loads(RUTA_COMPETICIONES.read_text(encoding="utf-8"))
    partes = ["# Fase 0: resultados de cobertura", f"Generado: {date.today().isoformat()}."]
    partes.append("## API-Football")
    if not os.environ.get("API_FOOTBALL_KEY"):
        partes.append("Sin revisar: falta `API_FOOTBALL_KEY`.")
    else:
        try:
            filas, faltantes, rango = revisar_futbol(competiciones)
            acceso = f"{rango[0]} a {rango[1]}" if rango else "sin restricción detectada"
            partes.append(f"Temporadas accesibles con el plan actual: {acceso}.")
            partes.append(tabla(
                ["Etapa", "Competición", "Nombre (id)", "Temporadas", "Revisada", "Partidos",
                 "Lesiones", "Alineaciones", "xG", "Cuotas"],
                filas,
            ))
            if faltantes:
                partes.append("### Sin identificar")
                partes.append("\n".join(
                    f"- {c['etiqueta']}. Disponibles en {c['pais']}: {', '.join(nombres) or 'ninguna'}."
                    for c, nombres in faltantes
                ))
        except (SinCupo, SinAcceso) as error:
            print(error, file=sys.stderr)
            partes.append(f"Sin revisar: {error}")
    partes.append("## The Odds API")
    if not os.environ.get("ODDS_API_KEY"):
        partes.append("Sin revisar: falta `ODDS_API_KEY`.")
    else:
        try:
            partes.append("Mercado ganador, región `eu`.")
            partes.append(tabla(["Etapa", "Competición", "Clave", "Estado"], revisar_cuotas(competiciones)))
        except (SinCupo, SinAcceso) as error:
            print(error, file=sys.stderr)
            partes.append(f"Sin revisar: {error}")
    RUTA_REPORTE.parent.mkdir(exist_ok=True)
    RUTA_REPORTE.write_text("\n\n".join(partes) + "\n", encoding="utf-8")
    print(f"Reporte guardado en {RUTA_REPORTE.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
