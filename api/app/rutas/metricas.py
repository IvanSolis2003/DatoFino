from fastapi import APIRouter, Depends

from app import analisis
from app.db import conectar
from app.seguridad import exigir_sesion
from calculos import cuotas
from calculos.metricas import seguimiento
from calculos.resultados import acierto

rutas = APIRouter()

CONSULTA_PRONOSTICOS = """
    SELECT DISTINCT ON (s.match_id, s.mercado, s.pronostico, s.linea)
           s.match_id, s.mercado, s.pronostico, s.linea, m.marcador
    FROM selections s
    JOIN slips c ON c.id = s.slip_id
    JOIN matches m ON m.id = s.match_id
    WHERE c.user_id = %s AND c.estado = 'confirmada' AND m.marcador IS NOT NULL AND s.creado_en < m.fecha
    ORDER BY s.match_id, s.mercado, s.pronostico, s.linea
"""


def _resumen(apuestas):
    resueltas = [a for a in apuestas if a["resultado"] in ("ganada", "perdida")]
    apostado = sum(a["monto"] for a in resueltas)
    ganancia = sum(a["ganancia"] for a in resueltas)
    cierres = [cuotas.clv(a["cuota_tomada"], a["cuota_cierre"]) for a in apuestas if a["cuota_cierre"]]
    return {
        "apuestas": len(apuestas),
        "resueltas": len(resueltas),
        "apostado": apostado,
        "ganancia": ganancia,
        "retorno": ganancia / apostado if apostado else None,
        "clv_promedio": sum(cierres) / len(cierres) if cierres else None,
    }


def _pronosticos(db, usuario_id):
    referencias, casos = {}, []
    for fila in db.execute(CONSULTA_PRONOSTICOS, [usuario_id]).fetchall():
        partido = fila["match_id"]
        if partido not in referencias:
            referencias[partido] = analisis.referencia_de(db, partido)[0]
        segun = analisis.segun_mercado({**fila, "cuota": None}, referencias)
        ocurrio = acierto(fila["mercado"], fila["pronostico"], fila["linea"], fila["marcador"])
        if segun and ocurrio is not None:
            casos.append((segun["probabilidad"], ocurrio))
    return seguimiento(casos)


@rutas.get("/metrics")
def ver(usuario=Depends(exigir_sesion)):
    with conectar() as db:
        apuestas = db.execute(
            "SELECT b.* FROM bets b JOIN slips s ON s.id = b.slip_id WHERE s.user_id = %s", [usuario["id"]]
        ).fetchall()
        pronosticos = _pronosticos(db, usuario["id"])
    return {
        **{tipo: _resumen([a for a in apuestas if a["tipo"] == tipo]) for tipo in ("papel", "real")},
        "pronosticos": pronosticos,
    }
