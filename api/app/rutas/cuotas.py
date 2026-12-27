import os
import threading
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.db import Conflicto, conectar
from app.seguridad import exigir_admin
from ingesta import cuotas

rutas = APIRouter()

ESPERA = timedelta(hours=1)
EN_CURSO = threading.Lock()


def _ultima():
    with conectar() as db:
        return db.execute("SELECT max(capturado_en) AS momento FROM market_odds").fetchone()["momento"]


@rutas.get("/odds")
def estado():
    return {"actualizado_en": _ultima()}


@rutas.post("/odds/refresh", dependencies=[Depends(exigir_admin)])
def actualizar():
    if not os.environ.get("ODDS_API_KEY"):
        raise HTTPException(503, "Falta ODDS_API_KEY en .env")
    if not EN_CURSO.acquire(blocking=False):
        raise Conflicto("Ya hay una actualización en curso")
    try:
        momento = _ultima()
        if momento and datetime.now(timezone.utc) - momento < ESPERA:
            raise Conflicto("Las cuotas se actualizaron hace menos de una hora")
        return cuotas.actualizar()
    except cuotas.SinRespuesta as error:
        raise HTTPException(502, f"The Odds API no respondió ({error})") from None
    finally:
        EN_CURSO.release()
