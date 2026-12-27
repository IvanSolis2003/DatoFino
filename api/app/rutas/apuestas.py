from math import prod
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from app import analisis
from app.db import DatoInvalido, buscar, conectar
from app.rutas.ajustes import leer_ajustes
from app.rutas.cartillas import cartilla_de, casa_de, exigir_casa, exigir_confirmada
from app.seguridad import exigir_sesion
from calculos import cuotas
from calculos.resultados import acierto

rutas = APIRouter()


class ApuestaNueva(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    slip_id: int
    monto: float = Field(gt=0)
    tipo: Literal["papel", "real"] | None = None
    selecciones: list[int] | None = Field(None, min_length=1)


class Cierre(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    resultado: Literal["pendiente", "ganada", "perdida", "anulada"] | None = None
    cuota_cierre: float | None = Field(None, gt=1)


def _con_selecciones(db, apuesta):
    filas = db.execute(
        "SELECT selection_id FROM bet_selections WHERE bet_id = %s ORDER BY selection_id", [apuesta["id"]]
    ).fetchall()
    clv = None
    if apuesta["cuota_cierre"] is not None:
        clv = cuotas.clv(apuesta["cuota_tomada"], apuesta["cuota_cierre"])
    return {**apuesta, "clv": clv, "selecciones": [f["selection_id"] for f in filas]}


@rutas.get("/bets")
def listar(usuario=Depends(exigir_sesion)):
    with conectar() as db:
        apuestas = db.execute(
            """SELECT b.* FROM bets b JOIN slips s ON s.id = b.slip_id
               WHERE s.user_id = %s ORDER BY b.creado_en DESC, b.id DESC""",
            [usuario["id"]],
        ).fetchall()
        return [_con_selecciones(db, apuesta) for apuesta in apuestas]


@rutas.post("/bets", status_code=201)
def crear(nueva: ApuestaNueva, usuario=Depends(exigir_sesion)):
    with conectar() as db:
        cartilla = cartilla_de(db, nueva.slip_id, usuario["id"], bloquear=True)
        exigir_confirmada(cartilla)
        exigir_casa(cartilla)
        casa = casa_de(db, cartilla["bookmaker_id"])
        filas = analisis.selecciones_de(db, cartilla["id"])
        if nueva.selecciones is None:
            elegidas = [f for f in filas if f["elegida"]]
        else:
            elegidas = [f for f in filas if f["id"] in nueva.selecciones]
            if len(elegidas) != len(set(nueva.selecciones)):
                raise DatoInvalido("Hay selecciones que no pertenecen a la cartilla")
        if not elegidas:
            raise DatoInvalido("La apuesta no tiene selecciones")
        if len({analisis.clave_partido(f) for f in elegidas}) != len(elegidas):
            raise DatoInvalido("No se permiten dos selecciones del mismo partido")
        tipo = nueva.tipo or ("papel" if leer_ajustes(db, usuario["id"])["modo_papel"] else "real")
        apuesta = db.execute(
            """INSERT INTO bets (slip_id, tipo, monto, moneda, cuota_tomada)
               VALUES (%s, %s, %s, %s, %s) RETURNING *""",
            [cartilla["id"], tipo, nueva.monto, casa["moneda"], prod(f["cuota"] for f in elegidas)],
        ).fetchone()
        for fila in elegidas:
            db.execute(
                "INSERT INTO bet_selections (bet_id, selection_id) VALUES (%s, %s)",
                [apuesta["id"], fila["id"]],
            )
        advertencia = analisis.NO_AUTORIZADA if casa["autorizada_cl"] == "no" else None
        return {**_con_selecciones(db, apuesta), "advertencia": advertencia}


def _ganancia(apuesta, resultado, tope):
    if resultado == "pendiente":
        return None
    if resultado == "anulada":
        return 0
    if resultado == "perdida":
        return -apuesta["monto"]
    premio = apuesta["monto"] * apuesta["cuota_tomada"]
    if tope is not None:
        premio = min(premio, tope)
    return premio - apuesta["monto"]


def cerrar_pendientes(db):
    apuestas = db.execute(
        """SELECT b.*, k.tope_premio FROM bets b
           JOIN slips s ON s.id = b.slip_id
           JOIN bookmakers k ON k.id = s.bookmaker_id
           WHERE b.resultado = 'pendiente' FOR UPDATE OF b"""
    ).fetchall()
    cerradas = 0
    for apuesta in apuestas:
        filas = db.execute(
            """SELECT s.mercado, s.pronostico, s.linea, m.marcador FROM bet_selections bs
               JOIN selections s ON s.id = bs.selection_id
               LEFT JOIN matches m ON m.id = s.match_id
               WHERE bs.bet_id = %s""",
            [apuesta["id"]],
        ).fetchall()
        aciertos = [acierto(f["mercado"], f["pronostico"], f["linea"], f["marcador"]) for f in filas]
        if False in aciertos:
            resultado = "perdida"
        elif all(aciertos):
            resultado = "ganada"
        else:
            continue
        db.execute(
            "UPDATE bets SET resultado = %s, ganancia = %s, resuelto_en = now() WHERE id = %s",
            [resultado, _ganancia(apuesta, resultado, apuesta["tope_premio"]), apuesta["id"]],
        )
        cerradas += 1
    return cerradas


@rutas.patch("/bets/{apuesta_id}")
def cerrar(apuesta_id: int, cierre: Cierre, usuario=Depends(exigir_sesion)):
    with conectar() as db:
        apuesta = buscar(
            db,
            """SELECT b.* FROM bets b JOIN slips s ON s.id = b.slip_id
               WHERE b.id = %s AND s.user_id = %s FOR UPDATE OF b""",
            [apuesta_id, usuario["id"]],
            "Apuesta no encontrada",
        )
        casa = casa_de(db, cartilla_de(db, apuesta["slip_id"], usuario["id"])["bookmaker_id"])
        resultado = cierre.resultado or apuesta["resultado"]
        apuesta = db.execute(
            """UPDATE bets SET
                   resultado = %(resultado)s,
                   ganancia = %(ganancia)s,
                   cuota_cierre = coalesce(%(cuota_cierre)s, cuota_cierre),
                   resuelto_en = CASE
                       WHEN %(resultado)s = 'pendiente' THEN NULL
                       WHEN resultado = %(resultado)s THEN resuelto_en
                       ELSE now()
                   END
               WHERE id = %(id)s RETURNING *""",
            {
                "resultado": resultado,
                "ganancia": _ganancia(apuesta, resultado, casa["tope_premio"]),
                "cuota_cierre": cierre.cuota_cierre,
                "id": apuesta_id,
            },
        ).fetchone()
        return _con_selecciones(db, apuesta)
