from dataclasses import dataclass
from math import prod

from calculos import cuotas


@dataclass(frozen=True)
class Seleccion:
    partido: str
    pronostico: str
    cuota: float
    probabilidad: float | None


@dataclass(frozen=True)
class Resumen:
    selecciones: tuple
    cuota_total: float
    probabilidad: float
    valor: float
    premio: float
    ganancia: float
    retorno_esperado: float


def _validar(selecciones):
    if not selecciones:
        raise ValueError("La combinada no tiene selecciones")
    if len({s.partido for s in selecciones}) != len(selecciones):
        raise ValueError("No se permiten dos selecciones del mismo partido")
    if any(s.probabilidad is None for s in selecciones):
        raise ValueError("Hay selecciones sin datos")


def probabilidad(selecciones):
    _validar(selecciones)
    return prod(s.probabilidad for s in selecciones)


def resumir(selecciones, monto, tope_premio=None):
    if not monto > 0:
        raise ValueError(f"Monto inválido: {monto}")
    acierto = probabilidad(selecciones)
    valor = prod(cuotas.valor(s.probabilidad, s.cuota) for s in selecciones)
    cuota_total = prod(s.cuota for s in selecciones)
    premio = monto * cuota_total
    if tope_premio is not None:
        premio = min(premio, tope_premio)
    return Resumen(
        selecciones=tuple(selecciones),
        cuota_total=cuota_total,
        probabilidad=acierto,
        valor=valor,
        premio=premio,
        ganancia=premio - monto,
        retorno_esperado=premio * acierto,
    )
