import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from calculos import metricas
from modelos.datos import cargar_ligas
from modelos.futbol import MINIMO_PARTIDOS, MINIMO_POR_EQUIPO, VERSION, entrenar, predecir

RAIZ = Path(__file__).resolve().parents[2]
RUTA_CACHE = RAIZ / "api" / "fase0" / "cache"
RUTA_REPORTE = RAIZ / "docs" / "modelo-futbol.md"
GANADOR = ("ganador", None)
TOTAL = ("total_goles", 2.5)
AMBOS = ("ambos_marcan", None)
MERCADOS = {
    GANADOR: ("Ganador", ("local", "empate", "visita")),
    TOTAL: ("Más o menos de 2,5 goles", ("mas", "menos")),
    AMBOS: ("Ambos marcan", ("si", "no")),
}


def resultado_real(mercado, partido):
    if mercado == GANADOR:
        diferencia = partido.goles_local - partido.goles_visita
        return 0 if diferencia > 0 else 1 if diferencia == 0 else 2
    if mercado == TOTAL:
        return 0 if partido.goles_local + partido.goles_visita > TOTAL[1] else 1
    return 0 if partido.goles_local > 0 and partido.goles_visita > 0 else 1


def frecuencias(mercado, partidos):
    conteos = [0] * len(MERCADOS[mercado][1])
    for partido in partidos:
        conteos[resultado_real(mercado, partido)] += 1
    return [conteo / len(partidos) for conteo in conteos]


def recorrer(partidos):
    casos = {mercado: {"modelo": [], "base": []} for mercado in MERCADOS}
    invalidos, sin_ajuste = 0, 0
    semanas = {}
    for partido in partidos:
        semanas.setdefault(partido.fecha - timedelta(days=partido.fecha.weekday()), []).append(partido)
    for lunes, de_la_semana in sorted(semanas.items()):
        modelo = entrenar(partidos, lunes)
        previos = [p for p in partidos if p.fecha < lunes]
        if modelo is None:
            sin_ajuste += len(previos) >= MINIMO_PARTIDOS
            continue
        base = {mercado: frecuencias(mercado, previos) for mercado in MERCADOS}
        for partido in de_la_semana:
            probabilidades = predecir(modelo, partido.local, partido.visita)
            if probabilidades is None:
                invalidos += min(modelo.jugados[partido.local], modelo.jugados[partido.visita]) >= MINIMO_POR_EQUIPO
                continue
            por_opcion = {((p.mercado, p.linea), p.resultado): p.probabilidad for p in probabilidades}
            for mercado, (_, opciones) in MERCADOS.items():
                real = resultado_real(mercado, partido)
                casos[mercado]["modelo"].append(([por_opcion[mercado, o] for o in opciones], real))
                casos[mercado]["base"].append((base[mercado], real))
    return casos, invalidos, sin_ajuste


def numero(valor, decimales=4):
    return f"{valor:.{decimales}f}".replace(".", ",")


def veredicto(diferencia, error):
    if diferencia + 2 * error < 0:
        return "mejor que la base"
    if diferencia - 2 * error > 0:
        return "peor que la base"
    return "sin diferencia clara"


def informe(evaluaciones, invalidos, sin_ajuste, hoy):
    totales = {mercado: {"modelo": [], "base": []} for mercado in MERCADOS}
    for casos in evaluaciones.values():
        for mercado in MERCADOS:
            for fuente in ("modelo", "base"):
                totales[mercado][fuente] += casos[mercado][fuente]
    lineas = [
        "# Modelo de fútbol: primera medición",
        "",
        f"Generado el {hoy.isoformat()} con `{VERSION}`. El modelo se reentrenó cada semana y cada partido se predijo solo con partidos de semanas anteriores.",
        "",
        f"Partidos con datos suficientes en que el ajuste dio probabilidades inválidas y quedaron sin pronóstico: {invalidos}.",
        f"Semanas en que el ajuste no convergió y no hubo pronósticos: {sin_ajuste}.",
        "",
        "La base de comparación es la frecuencia de cada resultado en los partidos anteriores de la misma liga.",
        "En pérdida logarítmica y Brier, menos es mejor. La diferencia es modelo menos base, con su margen de dos errores estándar.",
        "",
        "## Resultado por mercado",
        "",
        "| Mercado | Partidos | Pérdida log. modelo | Pérdida log. base | Diferencia | Brier modelo | Brier base | Lectura |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for mercado, (etiqueta, _) in MERCADOS.items():
        modelo, base = totales[mercado]["modelo"], totales[mercado]["base"]
        diferencia, error = metricas.diferencia_perdida(modelo, base)
        lineas.append(
            f"| {etiqueta} | {len(modelo)} | {numero(metricas.perdida_logaritmica(modelo))} "
            f"| {numero(metricas.perdida_logaritmica(base))} | {numero(diferencia)} ± {numero(2 * error)} "
            f"| {numero(metricas.brier(modelo))} | {numero(metricas.brier(base))} | {veredicto(diferencia, error)} |"
        )
    lineas += [
        "",
        "## Ganador por liga",
        "",
        "| Liga | Partidos | Pérdida log. modelo | Pérdida log. base | Diferencia | Lectura |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for liga, casos in evaluaciones.items():
        modelo, base = casos[GANADOR]["modelo"], casos[GANADOR]["base"]
        if len(modelo) < 2:
            lineas.append(f"| {liga} | {len(modelo)} | | | | pocos partidos |")
            continue
        diferencia, error = metricas.diferencia_perdida(modelo, base)
        lineas.append(
            f"| {liga} | {len(modelo)} | {numero(metricas.perdida_logaritmica(modelo))} "
            f"| {numero(metricas.perdida_logaritmica(base))} | {numero(diferencia)} ± {numero(2 * error)} "
            f"| {veredicto(diferencia, error)} |"
        )
    lineas += ["", "## Calibración", "", "Lo que el modelo dice contra lo que pasó, juntando todas las ligas."]
    for mercado, (etiqueta, _) in MERCADOS.items():
        lineas += ["", f"### {etiqueta}", "", "| Tramo desde | Casos | Predicho | Ocurrió |", "| --- | --- | --- | --- |"]
        lineas += [
            f"| {numero(t['desde'], 1)} | {t['casos']} | {numero(t['predicha'], 3)} | {numero(t['observada'], 3)} |"
            for t in metricas.calibracion(totales[mercado]["modelo"])
        ]
    lineas += [
        "",
        "## Límites",
        "",
        "- Una sola temporada por liga: faltan temporadas anteriores para el comienzo de cada una.",
        "- No se comparó con las cuotas del mercado, que es lo que exige la especificación para validar una competición.",
        "- Ninguna competición queda validada con esta medición.",
        "- Copas, selecciones y hándicap no se midieron.",
        "",
    ]
    return "\n".join(lineas)


def main():
    ligas = cargar_ligas(RUTA_CACHE)
    if not ligas:
        sys.exit("No hay partidos en api/fase0/cache/: ejecutar antes la revisión de la fase 0")
    evaluaciones, invalidos, sin_ajuste = {}, 0, 0
    for liga, partidos in ligas.items():
        print(f"{liga}: {len(partidos)} partidos", flush=True)
        casos, sin_calculo, semanas_sin_ajuste = recorrer(partidos)
        invalidos += sin_calculo
        sin_ajuste += semanas_sin_ajuste
        if casos[GANADOR]["modelo"]:
            evaluaciones[liga] = casos
    if not evaluaciones:
        sys.exit("Ninguna liga tiene partidos suficientes para medir el modelo")
    RUTA_REPORTE.write_text(informe(evaluaciones, invalidos, sin_ajuste, date.today()), encoding="utf-8")
    print(f"Informe en {RUTA_REPORTE.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
