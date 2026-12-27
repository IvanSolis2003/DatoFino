def _validar_cuota(cuota):
    if not cuota > 1:
        raise ValueError(f"Cuota decimal inválida: {cuota}")


def americana_a_decimal(cuota):
    if abs(cuota) < 100:
        raise ValueError(f"Cuota americana inválida: {cuota}")
    return 1 + cuota / 100 if cuota > 0 else 1 + 100 / abs(cuota)


def fraccionaria_a_decimal(fraccion):
    partes = fraccion.split("/")
    if len(partes) != 2:
        raise ValueError(f"Cuota fraccionaria inválida: {fraccion}")
    numerador, denominador = int(partes[0]), int(partes[1])
    if numerador <= 0 or denominador <= 0:
        raise ValueError(f"Cuota fraccionaria inválida: {fraccion}")
    return 1 + numerador / denominador


def probabilidad_implicita(cuota):
    _validar_cuota(cuota)
    return 1 / cuota


def margen(mercado):
    return sum(probabilidad_implicita(cuota) for cuota in mercado) - 1


def probabilidades_sin_margen(mercado):
    implicitas = [probabilidad_implicita(cuota) for cuota in mercado]
    total = sum(implicitas)
    return [implicita / total for implicita in implicitas]


def valor(probabilidad, cuota):
    if not 0 <= probabilidad <= 1:
        raise ValueError(f"Probabilidad fuera de rango: {probabilidad}")
    _validar_cuota(cuota)
    return probabilidad * cuota


def clv(cuota_tomada, cuota_cierre):
    _validar_cuota(cuota_tomada)
    _validar_cuota(cuota_cierre)
    return cuota_tomada / cuota_cierre - 1
