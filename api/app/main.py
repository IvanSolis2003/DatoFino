from contextlib import asynccontextmanager

import psycopg
from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse

from app import seguridad
from app.db import Conflicto, DatoInvalido, NoEncontrado
from app.rutas import ajustes, apuestas, capturas, cartillas, casas, cuotas, metricas, partidos, resultados

ERRORES = {
    NoEncontrado: (404, None),
    Conflicto: (409, None),
    DatoInvalido: (422, None),
    psycopg.DataError: (422, "Hay un valor fuera de rango"),
    psycopg.errors.UniqueViolation: (409, "Ya existe un registro igual"),
    psycopg.errors.ForeignKeyViolation: (422, "Hace referencia a un registro que no existe"),
}


@asynccontextmanager
async def ciclo(app):
    seguridad.validar_configuracion()
    yield


app = FastAPI(title="DatoFino", lifespan=ciclo)


def _responder(codigo, mensaje):
    async def manejar(request, error):
        return JSONResponse({"detail": mensaje or str(error)}, status_code=codigo)

    return manejar


for tipo, (codigo, mensaje) in ERRORES.items():
    app.add_exception_handler(tipo, _responder(codigo, mensaje))


@app.get("/health")
def salud():
    return {"estado": "ok"}


app.include_router(seguridad.rutas)
for modulo in (casas, partidos, cuotas, capturas, cartillas, apuestas, ajustes, metricas, resultados):
    app.include_router(modulo.rutas, dependencies=[Depends(seguridad.exigir_sesion)])
