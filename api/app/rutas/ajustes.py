from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from app.db import conectar
from app.seguridad import exigir_sesion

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
        AND slip_id IN (SELECT id FROM slips WHERE user_id = %s)
"""


class Ajustes(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    presupuesto_mensual: float | None = Field(None, ge=0)
    valor_minimo: float = Field(1.05, ge=1)
    modo_papel: bool = True


def leer_ajustes(db, usuario_id):
    db.execute("INSERT INTO settings (user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING", [usuario_id])
    ajustes = db.execute(
        "SELECT presupuesto_mensual, valor_minimo, modo_papel FROM settings WHERE user_id = %s", [usuario_id]
    ).fetchone()
    restante = None
    if ajustes["presupuesto_mensual"] is not None:
        mes = db.execute(CONSULTA_PERDIDA, [usuario_id]).fetchone()
        comprometido = mes["pendiente"] + max(mes["perdida"], 0)
        restante = max(ajustes["presupuesto_mensual"] - comprometido, 0)
    return {**ajustes, "presupuesto_restante": restante}


@rutas.get("/settings")
def ver(usuario=Depends(exigir_sesion)):
    with conectar() as db:
        return leer_ajustes(db, usuario["id"])


@rutas.patch("/settings")
def cambiar(ajustes: Ajustes, usuario=Depends(exigir_sesion)):
    cambios = ajustes.model_dump(exclude_unset=True)
    with conectar() as db:
        leer_ajustes(db, usuario["id"])
        if cambios:
            columnas = ", ".join(f"{columna} = %({columna})s" for columna in cambios)
            db.execute(
                f"UPDATE settings SET {columnas} WHERE user_id = %(usuario)s", {**cambios, "usuario": usuario["id"]}
            )
        return leer_ajustes(db, usuario["id"])
