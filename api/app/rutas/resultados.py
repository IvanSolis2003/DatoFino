import os
import threading

from fastapi import APIRouter, Depends, HTTPException

from app.db import Conflicto, conectar
from app.rutas.apuestas import cerrar_pendientes
from app.seguridad import exigir_admin
from ingesta import cuotas, resultados

rutas = APIRouter()

EN_CURSO = threading.Lock()


@rutas.post("/results/refresh", dependencies=[Depends(exigir_admin)])
def actualizar():
    if not os.environ.get("ODDS_API_KEY"):
        raise HTTPException(503, "Falta ODDS_API_KEY en .env")
    if not EN_CURSO.acquire(blocking=False):
        raise Conflicto("Ya hay una búsqueda en curso")
    try:
        datos = resultados.actualizar()
        with conectar() as db:
            return {**datos, "apuestas_cerradas": cerrar_pendientes(db)}
    except cuotas.SinRespuesta as error:
        raise HTTPException(502, f"The Odds API no respondió ({error})") from None
    finally:
        EN_CURSO.release()
