from dataclasses import dataclass

from calculos import cuotas, mercado
from calculos.combinadas import Seleccion, probabilidad as probabilidad_conjunta, resumir
from calculos.resultados import acierto

RESULTADOS_POR_MERCADO = {
    "ganador": {"local", "empate", "visita"},
    "total_goles": {"mas", "menos"},
    "ambos_marcan": {"si", "no"},
    "handicap": {"local", "empate", "visita"},
}
MERCADOS_CON_LINEA = {"total_goles", "handicap"}
MERCADOS_CON_MARGEN = {"ganador", "total_goles", "ambos_marcan"}
SIN_DATOS = "No hay datos suficientes"
SIN_CUOTA = "Sin cuota para comparar"
PIERDE = "A la larga, esta selección pierde dinero"
NO_AUTORIZADA = "Esta casa no está autorizada en Chile"

CONSULTA_SELECCIONES = """
    SELECT s.id, s.match_id, s.mercado, s.pronostico, s.linea, s.cuota, s.confianza_lectura, s.elegida,
           m.fecha, m.marcador, l.nombre AS local, v.nombre AS visita,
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

CONSULTA_CUOTAS_POR_CASA = """
    SELECT casa, autorizada_cl, match_id, mercado, pronostico, linea, cuota, creado_en
    FROM (
        SELECT b.nombre AS casa, b.autorizada_cl, s.match_id, s.mercado, s.pronostico, s.linea, s.cuota,
               c.creado_en,
               dense_rank() OVER (PARTITION BY b.id, s.mercado, s.linea ORDER BY c.creado_en DESC, c.id DESC) AS orden
        FROM selections s
        JOIN slips c ON c.id = s.slip_id
        JOIN bookmakers b ON b.id = c.bookmaker_id
        WHERE s.match_id = %s AND c.user_id = %s AND c.estado = 'confirmada' AND s.cuota IS NOT NULL
    ) ultimas
    WHERE orden = 1
    ORDER BY mercado, linea,
             array_position(ARRAY['local', 'empate', 'visita', 'mas', 'menos', 'si', 'no'], pronostico),
             pronostico, cuota DESC, casa
"""


@dataclass(frozen=True)
class SeleccionCartilla(Seleccion):
    id: int


def selecciones_de(db, cartilla_id):
    return db.execute(CONSULTA_SELECCIONES, [cartilla_id]).fetchall()


def referencia_de(db, partido_id):
    filas = db.execute(
        """SELECT fuente, mercado, resultado, linea, cuota, capturado_en FROM market_odds
           WHERE match_id = %(id)s
             AND capturado_en = (SELECT max(capturado_en) FROM market_odds WHERE match_id = %(id)s)""",
        {"id": partido_id},
    ).fetchall()
    return mercado.referencia(filas), filas[0]["capturado_en"] if filas else None


def cuotas_por_casa(db, partido_id, usuario_id):
    return db.execute(CONSULTA_CUOTAS_POR_CASA, [partido_id, usuario_id]).fetchall()


def comparar(filas, referencia):
    justas = {(o["mercado"], o["resultado"], o["linea"]): o["cuota_justa"] for o in referencia}
    opciones, casas = {}, {}
    for fila in filas:
        por_casa = opciones.setdefault((fila["mercado"], fila["pronostico"], fila["linea"]), {})
        if fila["casa"] not in por_casa:
            por_casa[fila["casa"]] = fila
            casas.setdefault(fila["casa"], []).append(fila)
    margen_por_casa = [{"casa": casa, **m} for casa, suyas in casas.items() for m in margenes(suyas)]
    return {
        "opciones": [
            {
                "mercado": llave[0],
                "resultado": llave[1],
                "linea": llave[2],
                "cuota_justa": justas.get(llave),
                "cuotas": [
                    {campo: f[campo] for campo in ("casa", "autorizada_cl", "cuota", "creado_en")}
                    for f in por_casa.values()
                ],
            }
            for llave, por_casa in opciones.items()
        ],
        "margenes": sorted(margen_por_casa, key=lambda m: (m["mercado"], m["linea"] or 0, m["margen"])),
    }


def segun_mercado(fila, referencias):
    buscada = (fila["mercado"], fila["pronostico"], fila["linea"])
    for opcion in referencias.get(fila["match_id"], ()):
        if (opcion["mercado"], opcion["resultado"], opcion["linea"]) == buscada:
            return {
                "probabilidad": opcion["probabilidad"],
                "cuota_justa": opcion["cuota_justa"],
                "casas": opcion["casas"],
                "valor": None if fila["cuota"] is None else cuotas.valor(opcion["probabilidad"], fila["cuota"]),
            }
    return None


def clave_partido(fila):
    return str(fila["match_id"]) if fila["match_id"] else f"sin-partido-{fila['id']}"


def conclusion(valor, valor_minimo):
    if valor is None:
        return SIN_DATOS
    return "Tiene valor" if valor >= valor_minimo - 1e-9 else "No conviene"


def margenes(filas):
    mercados = {}
    for fila in filas:
        if fila["match_id"] and fila["cuota"] is not None and fila["mercado"] in MERCADOS_CON_MARGEN:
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
    selecciones = [Seleccion(clave_partido(f), f["pronostico"], f["cuota"], f["probabilidad"]) for f in elegidas]
    acierto = probabilidad_conjunta(selecciones)
    resumen = resumir(selecciones, 1) if all(f["cuota"] is not None for f in elegidas) else None
    return {
        "cuota_total": resumen and resumen.cuota_total,
        "probabilidad": acierto,
        "cuota_justa": 1 / acierto if acierto else None,
        "valor": resumen and resumen.valor,
    }, None


def analizar(filas, casa, valor_minimo, referencias):
    selecciones = []
    for fila in filas:
        probabilidad = fila["probabilidad"]
        cuota = fila["cuota"]
        valor = None if probabilidad is None or cuota is None else cuotas.valor(probabilidad, cuota)
        selecciones.append({
            **{k: v for k, v in fila.items() if k != "iniciado"},
            "implicita": None if cuota is None else cuotas.probabilidad_implicita(cuota),
            "valor": valor,
            "conclusion": SIN_CUOTA if cuota is None else conclusion(valor, valor_minimo),
            "aviso": PIERDE if valor is not None and valor < 1 else None,
            "referencia": segun_mercado(fila, referencias),
            "acierto": acierto(fila["mercado"], fila["pronostico"], fila["linea"], fila["marcador"]),
        })
    total, motivo = combinada(filas)
    total_mercado, _ = combinada(
        [{**s, "probabilidad": s["referencia"] and s["referencia"]["probabilidad"]} for s in selecciones]
    )
    return {
        "advertencia": NO_AUTORIZADA if casa and casa["autorizada_cl"] == "no" else None,
        "selecciones": selecciones,
        "margenes": margenes(filas),
        "combinada": total,
        "combinada_motivo": motivo,
        "combinada_mercado": total_mercado,
    }
