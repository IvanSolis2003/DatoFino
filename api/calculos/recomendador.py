from dataclasses import dataclass

from calculos import cuotas
from calculos.combinadas import Resumen, resumir

VALOR_MINIMO = 1.05
FRACCION_KELLY = 0.25
TOLERANCIA = 1e-9
MENSAJE_NO_CONVIENE = "No conviene apostar en esta lista"
MENSAJE_LIMITE = "Llegaste al límite del mes: el recomendador vuelve el próximo mes"


@dataclass(frozen=True)
class Propuesta:
    tamano: int
    mayor_valor: Resumen
    mayor_probabilidad: Resumen


@dataclass(frozen=True)
class Resultado:
    propuestas: list
    recomendada: bool
    tamano_destacado: int | None = None
    mensaje: str | None = None


def _mejores_por_partido(selecciones, criterio):
    mejores = {}
    for seleccion in selecciones:
        actual = mejores.get(seleccion.partido)
        if actual is None or criterio(seleccion) > criterio(actual):
            mejores[seleccion.partido] = seleccion
    return sorted(mejores.values(), key=criterio, reverse=True)


def recomendar(
    selecciones,
    monto,
    minimo_selecciones=1,
    valor_minimo=VALOR_MINIMO,
    tamano=None,
    presupuesto_restante=None,
    tope_premio=None,
):
    if presupuesto_restante is not None and presupuesto_restante <= 0:
        return Resultado([], False, mensaje=MENSAJE_LIMITE)
    minimo = max(minimo_selecciones, 1)
    if tamano is not None and tamano < minimo:
        raise ValueError(f"La casa exige al menos {minimo} selecciones")
    disponibles = [s for s in selecciones if s.probabilidad is not None]
    if tamano is None:
        disponibles = [
            s for s in disponibles
            if cuotas.valor(s.probabilidad, s.cuota) >= valor_minimo - TOLERANCIA
        ]
    por_valor = _mejores_por_partido(disponibles, lambda s: cuotas.valor(s.probabilidad, s.cuota))
    por_probabilidad = _mejores_por_partido(disponibles, lambda s: s.probabilidad)
    partidos = len(por_valor)
    if tamano is None:
        if partidos < minimo:
            return Resultado([], False, mensaje=MENSAJE_NO_CONVIENE)
        tamanos = range(minimo, partidos + 1)
    else:
        if tamano > partidos:
            mensaje = f"Solo hay {partidos} partidos con datos para armar {tamano} selecciones"
            return Resultado([], False, mensaje=mensaje)
        tamanos = [tamano]
    propuestas = [
        Propuesta(
            tamano=n,
            mayor_valor=resumir(por_valor[:n], monto, tope_premio),
            mayor_probabilidad=resumir(por_probabilidad[:n], monto, tope_premio),
        )
        for n in tamanos
    ]
    if tamano is not None:
        return Resultado(propuestas, False)
    return Resultado(propuestas, True, tamano_destacado=minimo)


def monto_sugerido(probabilidad, cuota, presupuesto_mensual, presupuesto_restante):
    esperado = cuotas.valor(probabilidad, cuota)
    if esperado <= 1 + TOLERANCIA or presupuesto_restante <= 0:
        return 0
    kelly = (esperado - 1) / (cuota - 1)
    return min(presupuesto_mensual * kelly * FRACCION_KELLY, presupuesto_restante)
