from math import log, sqrt
from statistics import mean, stdev

PROBABILIDAD_MINIMA = 1e-10


def _validar(casos):
    if not casos:
        raise ValueError("No hay casos para evaluar")


def perdida_logaritmica(casos):
    _validar(casos)
    return -sum(log(max(probabilidades[real], PROBABILIDAD_MINIMA)) for probabilidades, real in casos) / len(casos)


def brier(casos):
    _validar(casos)
    return sum(
        sum((p - (indice == real)) ** 2 for indice, p in enumerate(probabilidades))
        for probabilidades, real in casos
    ) / len(casos)


def diferencia_perdida(casos, base):
    _validar(casos)
    diferencias = [
        log(max(referencia[real], PROBABILIDAD_MINIMA)) - log(max(probabilidades[real], PROBABILIDAD_MINIMA))
        for (probabilidades, real), (referencia, _) in zip(casos, base, strict=True)
    ]
    return mean(diferencias), stdev(diferencias) / sqrt(len(diferencias))


def calibracion(casos, tramos=10):
    _validar(casos)
    grupos = {}
    for probabilidades, real in casos:
        for indice, p in enumerate(probabilidades):
            grupos.setdefault(min(int(p * tramos), tramos - 1), []).append((p, indice == real))
    return [
        {
            "desde": tramo / tramos,
            "casos": len(pares),
            "predicha": sum(p for p, _ in pares) / len(pares),
            "observada": sum(ocurrio for _, ocurrio in pares) / len(pares),
        }
        for tramo, pares in sorted(grupos.items())
    ]


def seguimiento(casos):
    resumen = {
        "resueltos": len(casos),
        "acertados": sum(ocurrio for _, ocurrio in casos),
        "esperados": None,
        "brier": None,
        "perdida_logaritmica": None,
        "calibracion": [],
    }
    if not casos:
        return resumen
    binarios = [([p, 1 - p], 0 if ocurrio else 1) for p, ocurrio in casos]
    return {
        **resumen,
        "esperados": sum(p for p, _ in casos),
        "brier": brier(binarios),
        "perdida_logaritmica": perdida_logaritmica(binarios),
        "calibracion": calibracion([([p], 0 if ocurrio else 1) for p, ocurrio in casos], 5),
    }
