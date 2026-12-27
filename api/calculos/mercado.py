from calculos import cuotas

RESULTADOS = {"ganador": ("local", "empate", "visita"), "total_goles": ("mas", "menos")}
MINIMO_CASAS = 3


def referencia(filas):
    mercados = {}
    for fila in filas:
        if fila["linea"] is not None and fila["linea"] % 1 != 0.5:
            continue
        casas = mercados.setdefault((fila["mercado"], fila["linea"]), {})
        casas.setdefault(fila["fuente"], {})[fila["resultado"]] = fila["cuota"]
    resumen = []
    for (mercado, linea), casas in sorted(mercados.items(), key=lambda par: (par[0][0], par[0][1] or 0)):
        resultados = RESULTADOS[mercado]
        completas = [precios for precios in casas.values() if set(precios) == set(resultados)]
        if len(completas) < MINIMO_CASAS:
            continue
        sin_margen = [cuotas.probabilidades_sin_margen([precios[r] for r in resultados]) for precios in completas]
        for indice, resultado in enumerate(resultados):
            probabilidad = sum(p[indice] for p in sin_margen) / len(completas)
            resumen.append(
                {
                    "mercado": mercado,
                    "resultado": resultado,
                    "linea": linea,
                    "probabilidad": probabilidad,
                    "cuota_justa": 1 / probabilidad,
                    "mejor_cuota": max(precios[resultado] for precios in completas),
                    "casas": len(completas),
                }
            )
    return resumen
