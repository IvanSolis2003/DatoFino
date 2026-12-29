from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from app.db import buscar, conectar
from app.seguridad import exigir_admin

rutas = APIRouter()


class Casa(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    nombre: str = Field(min_length=1)
    pais: str = Field(min_length=1)
    moneda: str = Field(min_length=1)
    formato_cuota: Literal["decimal", "americana", "fraccionaria"]
    minimo_selecciones: int = Field(1, ge=1)
    autorizada_cl: Literal["si", "no", "sin_confirmar"] = "sin_confirmar"
    tope_premio: float | None = Field(None, gt=0)


@rutas.get("/bookmakers")
def listar():
    with conectar() as db:
        return db.execute("SELECT * FROM bookmakers ORDER BY nombre").fetchall()


@rutas.post("/bookmakers", status_code=201, dependencies=[Depends(exigir_admin)])
def crear(casa: Casa):
    with conectar() as db:
        return db.execute(
            """INSERT INTO bookmakers
                   (nombre, pais, moneda, formato_cuota, minimo_selecciones, autorizada_cl, tope_premio)
               VALUES (%(nombre)s, %(pais)s, %(moneda)s, %(formato_cuota)s, %(minimo_selecciones)s,
                       %(autorizada_cl)s, %(tope_premio)s)
               RETURNING *""",
            casa.model_dump(),
        ).fetchone()


@rutas.patch("/bookmakers/{casa_id}", dependencies=[Depends(exigir_admin)])
def editar(casa_id: int, casa: Casa):
    cambios = casa.model_dump(exclude_unset=True)
    columnas = ", ".join(f"{columna} = %({columna})s" for columna in cambios)
    with conectar() as db:
        return buscar(
            db,
            f"UPDATE bookmakers SET {columnas} WHERE id = %(id)s RETURNING *",
            {**cambios, "id": casa_id},
            "Casa no encontrada",
        )
