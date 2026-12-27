from collections import Counter
from dataclasses import dataclass
from datetime import date

from penaltyblog.models import DixonColesGoalModel, dixon_coles_weights

VERSION = "dixon-coles-1"
DECAIMIENTO = 0.0018
MINIMO_PARTIDOS = 60
MINIMO_POR_EQUIPO = 6
ITERACIONES = 3000
LINEAS_GOLES = (1.5, 2.5, 3.5)
LINEAS_HANDICAP = (-1.0, 1.0)


@dataclass(frozen=True)
class Partido:
    fecha: date
    local: str
    visita: str
    goles_local: int
    goles_visita: int


@dataclass(frozen=True)
class Probabilidad:
    mercado: str
    resultado: str
    linea: float | None
    probabilidad: float


@dataclass(frozen=True)
class Modelo:
    ajuste: DixonColesGoalModel
    jugados: Counter


def entrenar(partidos, hasta):
    previos = [p for p in partidos if p.fecha < hasta]
    if len(previos) < MINIMO_PARTIDOS:
        return None
    ajuste = DixonColesGoalModel(
        [p.goles_local for p in previos],
        [p.goles_visita for p in previos],
        [p.local for p in previos],
        [p.visita for p in previos],
        weights=dixon_coles_weights([p.fecha for p in previos], DECAIMIENTO, base_date=hasta),
    )
    try:
        ajuste.fit(minimizer_options={"maxiter": ITERACIONES})
    except ValueError:
        return None
    jugados = Counter(equipo for p in previos for equipo in (p.local, p.visita))
    return Modelo(ajuste, jugados)


def predecir(modelo, local, visita):
    if modelo is None or min(modelo.jugados[local], modelo.jugados[visita]) < MINIMO_POR_EQUIPO:
        return None
    try:
        grilla = modelo.ajuste.predict(local, visita)
    except ValueError:
        return None
    ganador = [float(p) for p in grilla.home_draw_away]
    ambos = float(grilla.btts_yes)
    resultado = [
        Probabilidad("ganador", nombre, None, p) for nombre, p in zip(("local", "empate", "visita"), ganador)
    ]
    resultado += [Probabilidad("ambos_marcan", "si", None, ambos), Probabilidad("ambos_marcan", "no", None, 1 - ambos)]
    for linea in LINEAS_GOLES:
        menos, _, mas = (float(p) for p in grilla.totals(linea))
        resultado += [Probabilidad("total_goles", "mas", linea, mas), Probabilidad("total_goles", "menos", linea, menos)]
    for linea in LINEAS_HANDICAP:
        opciones = grilla.asian_handicap_probs("home", linea)
        resultado += [
            Probabilidad("handicap", "local", linea, float(opciones["win"])),
            Probabilidad("handicap", "empate", linea, float(opciones["push"])),
            Probabilidad("handicap", "visita", linea, float(opciones["lose"])),
        ]
    return resultado
