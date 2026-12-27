from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.db import conectar

rutas = APIRouter()

CONSULTA_PERDIDA = """
    WITH mes AS (
        SELECT date_trunc('month', now() AT TIME ZONE 'America/Santiago') AT TIME ZONE 'America/Santiago' AS inicio
    )
    SELECT
        coalesce(sum(monto) FILTER (WHERE resultado = 'pendiente'), 0) AS pendiente,
        coalesce(-sum(ganancia) FILTER (WHERE resuelto_en >= mes.inicio), 0) AS perdida
    FROM mes
    LEFT JOIN bets ON tipo = 'real' AND (resultado = 'pendiente' OR resuelto_en >= mes.inicio)
"""


class Ajustes(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    presupuesto_mensual: float | None = Field(None, ge=0)
    valor_minimo: float = Field(1.05, ge=1)
    modo_papel: bool = True


def leer_ajustes(db):
    ajustes = db.execute("SELECT presupuesto_mensual, valor_minimo, modo_papel FROM settings").fetchone()
    restante = None
    if ajustes["presupuesto_mensual"] is not None:
        mes = db.execute(CONSULTA_PERDIDA).fetchone()
        comprometido = mes["pendiente"] + max(mes["perdida"], 0)
        restante = max(ajustes["presupuesto_mensual"] - comprometido, 0)
    return {**ajustes, "presupuesto_restante": restante}


@rutas.get("/settings")
def ver():
    with conectar() as db:
        return leer_ajustes(db)


@rutas.patch("/settings")
def cambiar(ajustes: Ajustes):
    cambios = ajustes.model_dump(exclude_unset=True)
    with conectar() as db:
        if cambios:
            columnas = ", ".join(f"{columna} = %({columna})s" for columna in cambios)
            db.execute(f"UPDATE settings SET {columnas}", cambios)
        return leer_ajustes(db)
