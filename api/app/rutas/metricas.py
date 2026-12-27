from fastapi import APIRouter

from app.db import conectar
from calculos import cuotas

rutas = APIRouter()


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


@rutas.get("/metrics")
def ver():
    with conectar() as db:
        apuestas = db.execute("SELECT * FROM bets").fetchall()
    return {tipo: _resumen([a for a in apuestas if a["tipo"] == tipo]) for tipo in ("papel", "real")}
