from dataclasses import dataclass

from calculos import cuotas
from calculos.combinadas import Seleccion, resumir

RESULTADOS_POR_MERCADO = {
    "ganador": {"local", "empate", "visita"},
    "total_goles": {"mas", "menos"},
    "ambos_marcan": {"si", "no"},
    "handicap": {"local", "empate", "visita"},
}
MERCADOS_CON_LINEA = {"total_goles", "handicap"}
MERCADOS_CON_MARGEN = {"ganador", "total_goles", "ambos_marcan"}
SIN_DATOS = "No hay datos suficientes"
PIERDE = "A la larga, esta selección pierde dinero"
NO_AUTORIZADA = "Esta casa no está autorizada en Chile"

CONSULTA_SELECCIONES = """
    SELECT s.id, s.match_id, s.mercado, s.pronostico, s.linea, s.cuota, s.confianza_lectura, s.elegida,
           m.fecha, l.nombre AS local, v.nombre AS visita,
           coalesce(c.validada, false) AS validada,
           coalesce(m.fecha <= now(), false) AS iniciado,
           p.probabilidad, p.version_modelo
    FROM selections s
    LEFT JOIN matches m ON m.id = s.match_id
    LEFT JOIN competitors l ON l.id = m.local_id
    LEFT JOIN competitors v ON v.id = m.visita_id
    LEFT JOIN competitions c ON c.id = m.competition_id
    LEFT JOIN LATERAL (
        SELECT probabilidad, version_modelo FROM predictions
        WHERE match_id = s.match_id AND mercado = s.mercado AND resultado = s.pronostico
          AND linea IS NOT DISTINCT FROM s.linea AND creado_en < m.fecha
        ORDER BY creado_en DESC, id DESC
        LIMIT 1
    ) p ON true
    WHERE s.slip_id = %s
    ORDER BY s.id
"""


@dataclass(frozen=True)
class SeleccionCartilla(Seleccion):
    id: int


def selecciones_de(db, cartilla_id):
    return db.execute(CONSULTA_SELECCIONES, [cartilla_id]).fetchall()


def clave_partido(fila):
    return str(fila["match_id"]) if fila["match_id"] else f"sin-partido-{fila['id']}"


def conclusion(valor, valor_minimo):
    if valor is None:
        return SIN_DATOS
    return "Tiene valor" if valor >= valor_minimo - 1e-9 else "No conviene"


def margenes(filas):
    mercados = {}
    for fila in filas:
        if fila["match_id"] and fila["mercado"] in MERCADOS_CON_MARGEN:
            llave = (fila["match_id"], fila["mercado"], fila["linea"])
            mercados.setdefault(llave, {})[fila["pronostico"]] = fila["cuota"]
    resultado = []
    for (partido, mercado, linea), ofrecidas in mercados.items():
        if set(ofrecidas) != RESULTADOS_POR_MERCADO[mercado]:
            continue
        margen = cuotas.margen(ofrecidas.values())
        resultado.append({
            "match_id": partido,
            "mercado": mercado,
            "linea": linea,
            "margen": margen,
            "dudoso": margen <= 0,
        })
    return resultado


def combinada(filas):
    elegidas = [fila for fila in filas if fila["elegida"]]
    if not elegidas:
        return None, "No hay selecciones elegidas"
    if len({clave_partido(f) for f in elegidas}) != len(elegidas):
        return None, "No se permiten dos selecciones del mismo partido"
    if any(f["probabilidad"] is None for f in elegidas):
        return None, SIN_DATOS
    resumen = resumir(
        [Seleccion(clave_partido(f), f["pronostico"], f["cuota"], f["probabilidad"]) for f in elegidas],
        1,
    )
    return {
        "cuota_total": resumen.cuota_total,
        "probabilidad": resumen.probabilidad,
        "valor": resumen.valor,
    }, None


def analizar(filas, casa, valor_minimo):
    selecciones = []
    for fila in filas:
        probabilidad = fila["probabilidad"]
        valor = None if probabilidad is None else cuotas.valor(probabilidad, fila["cuota"])
        selecciones.append({
            **{k: v for k, v in fila.items() if k != "iniciado"},
            "implicita": cuotas.probabilidad_implicita(fila["cuota"]),
            "valor": valor,
            "conclusion": conclusion(valor, valor_minimo),
            "aviso": PIERDE if valor is not None and valor < 1 else None,
        })
    total, motivo = combinada(filas)
    return {
        "advertencia": NO_AUTORIZADA if casa["autorizada_cl"] == "no" else None,
        "selecciones": selecciones,
        "margenes": margenes(filas),
        "combinada": total,
        "combinada_motivo": motivo,
    }
