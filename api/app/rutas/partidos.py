from fastapi import APIRouter
from pydantic import AwareDatetime, BaseModel, Field

from app.analisis import SIN_DATOS
from app.db import DatoInvalido, buscar, conectar

rutas = APIRouter()

CONSULTA_PARTIDOS = """
    SELECT m.id, m.deporte, m.fecha, m.marcador, m.estado, l.nombre AS local, v.nombre AS visita,
           c.nombre AS competicion, c.pais AS pais, coalesce(c.validada, false) AS validada
    FROM matches m
    JOIN competitors l ON l.id = m.local_id
    JOIN competitors v ON v.id = m.visita_id
    LEFT JOIN competitions c ON c.id = m.competition_id
"""


class Partido(BaseModel):
    local: str = Field(min_length=1)
    visita: str = Field(min_length=1)
    fecha: AwareDatetime
    competition_id: int | None = None


@rutas.get("/competitions")
def competiciones():
    with conectar() as db:
        return db.execute("SELECT * FROM competitions ORDER BY etapa, pais, nombre").fetchall()


@rutas.get("/matches")
def listar(q: str = ""):
    with conectar() as db:
        return db.execute(
            CONSULTA_PARTIDOS
            + " WHERE l.nombre ILIKE %(q)s OR v.nombre ILIKE %(q)s ORDER BY m.fecha DESC LIMIT 50",
            {"q": f"%{q}%"},
        ).fetchall()


def _equipo(db, nombre):
    return db.execute(
        """INSERT INTO competitors (nombre) VALUES (%s)
           ON CONFLICT (deporte, nombre) DO UPDATE SET nombre = excluded.nombre
           RETURNING id""",
        [nombre.strip()],
    ).fetchone()["id"]


@rutas.post("/matches", status_code=201)
def crear(partido: Partido):
    if partido.local.strip().lower() == partido.visita.strip().lower():
        raise DatoInvalido("El local y la visita deben ser distintos")
    with conectar() as db:
        fila = db.execute(
            """INSERT INTO matches (competition_id, local_id, visita_id, fecha)
               VALUES (%s, %s, %s, %s) RETURNING id""",
            [partido.competition_id, _equipo(db, partido.local), _equipo(db, partido.visita), partido.fecha],
        ).fetchone()
        return buscar(db, CONSULTA_PARTIDOS + " WHERE m.id = %s", [fila["id"]], "Partido no encontrado")


@rutas.post("/matches/{partido_id}/analyze")
def analizar(partido_id: int):
    with conectar() as db:
        partido = buscar(db, CONSULTA_PARTIDOS + " WHERE m.id = %s", [partido_id], "Partido no encontrado")
        probabilidades = db.execute(
            """SELECT DISTINCT ON (p.mercado, p.linea, p.resultado)
                      p.mercado, p.linea, p.resultado, p.probabilidad, p.version_modelo, p.creado_en
               FROM predictions p
               JOIN matches m ON m.id = p.match_id
               WHERE p.match_id = %s AND p.creado_en < m.fecha
               ORDER BY p.mercado, p.linea, p.resultado, p.creado_en DESC, p.id DESC""",
            [partido_id],
        ).fetchall()
    return {
        "partido": partido,
        "probabilidades": probabilidades,
        "mensaje": None if probabilidades else SIN_DATOS,
    }
