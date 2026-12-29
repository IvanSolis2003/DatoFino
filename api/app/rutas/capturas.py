import base64
import binascii
import os
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import DatoInvalido, conectar
from app.rutas.cartillas import casa_opcional
from lectura import procesar, vision

rutas = APIRouter()

FIRMAS = {
    "image/png": b"\x89PNG",
    "image/jpeg": b"\xff\xd8\xff",
    "image/webp": b"RIFF",
    "application/pdf": b"%PDF-",
}
MAXIMO_TOTAL = 15_000_000


class Imagen(BaseModel):
    tipo: Literal["image/png", "image/jpeg", "image/webp", "application/pdf"]
    datos: str = Field(min_length=1, max_length=6_000_000)


class Captura(BaseModel):
    bookmaker_id: int | None = None
    imagenes: list[Imagen] = Field(min_length=1, max_length=5)


def _validar(imagenes):
    if sum(len(i.datos) for i in imagenes) > MAXIMO_TOTAL:
        raise DatoInvalido("Los archivos pesan demasiado: sube menos a la vez")
    for imagen in imagenes:
        try:
            contenido = base64.b64decode(imagen.datos, validate=True)
        except binascii.Error:
            contenido = b""
        if not contenido.startswith(FIRMAS[imagen.tipo]):
            raise DatoInvalido("Uno de los archivos no es una imagen ni un PDF válido")


@rutas.get("/captures")
def estado():
    return {"disponible": bool(os.environ.get("VISION_API_KEY"))}


@rutas.post("/captures/read")
def leer(captura: Captura):
    if not os.environ.get("VISION_API_KEY"):
        raise HTTPException(503, "Falta VISION_API_KEY en .env")
    _validar(captura.imagenes)
    with conectar() as db:
        casa = casa_opcional(db, captura.bookmaker_id)
        partidos = db.execute(
            """SELECT m.id, l.nombre AS local, v.nombre AS visita
               FROM matches m
               JOIN competitors l ON l.id = m.local_id
               JOIN competitors v ON v.id = m.visita_id
               WHERE m.fecha > now()"""
        ).fetchall()
        aprendidos = db.execute(
            """SELECT a.nombre, c.nombre AS equipo
               FROM competitor_aliases a
               JOIN competitors c ON c.id = a.competitor_id
               WHERE a.bookmaker_id = %s""",
            [captura.bookmaker_id],
        ).fetchall()
    alias = {fila["nombre"]: fila["equipo"] for fila in aprendidos}
    try:
        lectura = vision.leer([imagen.model_dump() for imagen in captura.imagenes])
        formato = casa["formato_cuota"] if casa else "decimal"
        selecciones = procesar.preparar(lectura, formato, partidos, alias)
    except (vision.SinRespuesta, ValueError) as error:
        raise HTTPException(502, f"No se pudo leer la captura ({error})") from None
    leida = lectura.get("casa")
    return {"casa_leida": leida[:80] if isinstance(leida, str) else None, "selecciones": selecciones}
