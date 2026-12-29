import re
import unicodedata
from difflib import SequenceMatcher
from math import isfinite

from calculos import cuotas

MERCADOS = {
    "ganador": ("local", "empate", "visita"),
    "total_goles": ("mas", "menos"),
    "ambos_marcan": ("si", "no"),
    "handicap": ("local", "empate", "visita"),
}
MERCADOS_CON_LINEA = ("total_goles", "handicap")
RELLENO = {"fc", "cf", "cd", "sc", "ac", "afc", "club", "de", "the"}
PARECIDO_MINIMO = 0.75
VENTAJA_MINIMA = 0.05
CONFIANZA_MINIMA = 0.7
MAXIMO_FILAS = 60
NO_RECONOCIDO = "Equipo no reconocido: elige el partido"
POCA_CONFIANZA = "Lectura poco segura: compara con la captura"
SIN_CUOTA = "No se leyó la cuota"
SIN_PRONOSTICO = "No se leyó el pronóstico"
SIN_LINEA = "No se leyó la línea"


def palabras(nombre):
    plano = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode().lower()
    return [p for p in re.findall(r"[a-z0-9]+", plano) if p not in RELLENO]


def nombre_clave(nombre):
    return " ".join(palabras(nombre))


def parecido(uno, otro):
    uno, otro = palabras(uno), palabras(otro)
    if not uno or not otro:
        return 0
    if set(uno) == set(otro):
        return 1
    if set(uno) <= set(otro) or set(otro) <= set(uno):
        return 0.9
    return SequenceMatcher(None, " ".join(uno), " ".join(otro)).ratio()


def emparejar(local, visita, partidos):
    if not local or not visita:
        return None
    puntajes = sorted(
        ((min(parecido(local, p["local"]), parecido(visita, p["visita"])), p["id"]) for p in partidos),
        reverse=True,
    )
    if not puntajes or puntajes[0][0] < PARECIDO_MINIMO:
        return None
    if len(puntajes) > 1 and puntajes[0][0] - puntajes[1][0] < VENTAJA_MINIMA:
        return None
    return puntajes[0][1]


def _texto(valor):
    return valor.strip()[:80] if isinstance(valor, str) else ""


def _numero(valor):
    if isinstance(valor, (int, float)) and not isinstance(valor, bool) and isfinite(valor):
        return float(valor)
    return None


def cuota_leida(texto, formato):
    texto = _texto(texto).replace(" ", "")
    try:
        if formato == "fraccionaria":
            cuotas.fraccionaria_a_decimal(texto)
        elif formato == "americana":
            cuotas.americana_a_decimal(float(texto))
        else:
            decimal = float(texto.replace(",", "."))
            if not isfinite(decimal):
                return ""
            cuotas.probabilidad_implicita(decimal)
    except (ValueError, OverflowError):
        return ""
    return texto


def _fila(dato, formato_casa, partidos, alias):
    avisos = []
    local, visita = _texto(dato.get("local")), _texto(dato.get("visita"))
    mercado = dato.get("mercado")
    pronostico = _texto(dato.get("pronostico"))
    linea = None
    if mercado in MERCADOS:
        pronostico = pronostico.lower() if pronostico.lower() in MERCADOS[mercado] else ""
        if mercado in MERCADOS_CON_LINEA:
            linea = _numero(dato.get("linea"))
            if linea is None:
                avisos.append(SIN_LINEA)
    else:
        mercado = _texto(dato.get("nombre_mercado")) or "Otro mercado"
    if not pronostico:
        avisos.append(SIN_PRONOSTICO)
    formato = dato.get("formato") if dato.get("formato") in ("decimal", "americana", "fraccionaria") else formato_casa
    cuota = ""
    if formato != formato_casa:
        avisos.append(f"La cuota se ve en formato {formato} y la casa usa {formato_casa}")
    else:
        cuota = cuota_leida(dato.get("cuota"), formato)
        if not cuota:
            avisos.append(SIN_CUOTA)
    partido = emparejar(
        alias.get(nombre_clave(local), local), alias.get(nombre_clave(visita), visita), partidos
    )
    if partido is None:
        avisos.append(NO_RECONOCIDO)
    confianza = _numero(dato.get("confianza"))
    if confianza is not None and not 0 <= confianza <= 1:
        confianza = None
    if confianza is None or confianza < CONFIANZA_MINIMA:
        avisos.append(POCA_CONFIANZA)
    return {
        "match_id": partido,
        "mercado": mercado,
        "pronostico": pronostico,
        "linea": linea,
        "cuota": cuota,
        "confianza_lectura": confianza,
        "texto": " – ".join(n for n in (local, visita) if n),
        "local_leido": local,
        "visita_leida": visita,
        "avisos": avisos,
    }


def _encuentro(fila):
    return fila["match_id"] or tuple(palabras(fila["texto"]))


def preparar(lectura, formato_casa, partidos, alias=None):
    if not isinstance(lectura, dict) or not isinstance(lectura.get("selecciones"), list):
        raise ValueError("La lectura no tiene selecciones")
    unicas = {}
    for dato in lectura["selecciones"][:MAXIMO_FILAS]:
        if not isinstance(dato, dict):
            continue
        fila = _fila(dato, formato_casa, partidos, alias or {})
        clave = (_encuentro(fila), fila["mercado"], fila["pronostico"], fila["linea"])
        anterior = unicas.get(clave)
        if anterior is None:
            unicas[clave] = fila
        elif fila["cuota"] and fila["cuota"] != anterior["cuota"]:
            anterior["avisos"].append(f"Las capturas muestran otra cuota: {fila['cuota']}. Elige la correcta")
    filas = list(unicas.values())
    encuentros = [_encuentro(f) for f in filas]
    return [{**fila, "elegida": encuentros.count(_encuentro(fila)) == 1} for fila in filas]
