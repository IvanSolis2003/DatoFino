from dataclasses import asdict
from math import isfinite
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from app import analisis
from app.db import Conflicto, DatoInvalido, buscar, conectar
from app.rutas.ajustes import leer_ajustes
from app.seguridad import exigir_sesion
from calculos import cuotas
from calculos.recomendador import monto_sugerido, recomendar
from lectura.procesar import nombre_clave

rutas = APIRouter()

SIN_VALIDAR = "Competición sin validar"
INICIADO = "El partido ya comenzó"
FALTA_CUOTA = "Con una casa elegida, cada selección necesita su cuota"
FALTA_CASA = "Elige una casa para este análisis"


class SeleccionNueva(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    match_id: int | None = None
    mercado: str = Field(min_length=1)
    pronostico: str = Field(min_length=1)
    linea: float | None = None
    cuota: float | str | None = None
    confianza_lectura: float | None = Field(None, ge=0, le=1)
    elegida: bool = True
    local_leido: str | None = Field(None, max_length=80)
    visita_leida: str | None = Field(None, max_length=80)


class CartillaNueva(BaseModel):
    bookmaker_id: int | None = None
    selecciones: list[SeleccionNueva] = Field(min_length=1)


class Correccion(BaseModel):
    bookmaker_id: int | None = None
    selecciones: list[SeleccionNueva] | None = Field(None, min_length=1)
    confirmar: bool = False
    formato: Literal["decimal", "americana", "fraccionaria"] | None = None


class Pedido(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    monto: float = Field(gt=0)
    tamano: int | None = Field(None, ge=1)


def a_decimal(cuota, formato: Literal["decimal", "americana", "fraccionaria"]):
    try:
        if formato == "fraccionaria":
            return cuotas.fraccionaria_a_decimal(str(cuota))
        if formato == "americana":
            decimal = cuotas.americana_a_decimal(float(cuota))
        else:
            decimal = float(str(cuota).replace(",", "."))
        cuotas.probabilidad_implicita(decimal)
        if not isfinite(decimal):
            raise ValueError
        return decimal
    except ValueError:
        raise DatoInvalido(f"Cuota inválida para formato {formato}: {cuota}") from None


def _validar(seleccion):
    esperados = analisis.RESULTADOS_POR_MERCADO.get(seleccion.mercado)
    if esperados and seleccion.pronostico not in esperados:
        opciones = ", ".join(sorted(esperados))
        raise DatoInvalido(f"Pronóstico inválido para {seleccion.mercado}. Opciones: {opciones}")
    if seleccion.mercado in analisis.MERCADOS_CON_LINEA and seleccion.linea is None:
        raise DatoInvalido(f"El mercado {seleccion.mercado} necesita línea")


def _recordar_nombres(db, casa_id, seleccion):
    equipos = db.execute("SELECT local_id, visita_id FROM matches WHERE id = %s", [seleccion.match_id]).fetchone()
    leidos = ((equipos["local_id"], seleccion.local_leido), (equipos["visita_id"], seleccion.visita_leida))
    for equipo, leido in leidos:
        nombre = nombre_clave(leido or "")
        if nombre:
            db.execute(
                """INSERT INTO competitor_aliases (competitor_id, bookmaker_id, nombre) VALUES (%s, %s, %s)
                   ON CONFLICT (bookmaker_id, nombre) DO UPDATE SET competitor_id = excluded.competitor_id""",
                [equipo, casa_id, nombre],
            )


def _guardar(db, cartilla_id, selecciones, casa, formato=None):
    for seleccion in selecciones:
        _validar(seleccion)
        cuota = None
        if seleccion.cuota not in (None, ""):
            cuota = a_decimal(seleccion.cuota, formato or (casa["formato_cuota"] if casa else "decimal"))
        elif casa:
            raise DatoInvalido(FALTA_CUOTA)
        db.execute(
            """INSERT INTO selections
                   (slip_id, match_id, mercado, pronostico, linea, cuota, confianza_lectura, elegida)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            [
                cartilla_id,
                seleccion.match_id,
                seleccion.mercado,
                seleccion.pronostico,
                seleccion.linea,
                cuota,
                seleccion.confianza_lectura,
                seleccion.elegida,
            ],
        )
        if casa and seleccion.match_id:
            _recordar_nombres(db, casa["id"], seleccion)


def cartilla_de(db, cartilla_id, usuario_id, bloquear=False):
    consulta = "SELECT * FROM slips WHERE id = %s AND user_id = %s" + (" FOR UPDATE" if bloquear else "")
    return buscar(db, consulta, [cartilla_id, usuario_id], "Cartilla no encontrada")


def casa_de(db, casa_id):
    return buscar(db, "SELECT * FROM bookmakers WHERE id = %s", [casa_id], "Casa no encontrada")


def casa_opcional(db, casa_id):
    return None if casa_id is None else casa_de(db, casa_id)


def exigir_casa(cartilla):
    if cartilla["bookmaker_id"] is None:
        raise Conflicto(FALTA_CASA)


def exigir_confirmada(cartilla):
    if cartilla["estado"] != "confirmada":
        raise Conflicto("Confirma la cartilla antes de analizarla")


def _ver(db, cartilla_id, usuario_id):
    cartilla = cartilla_de(db, cartilla_id, usuario_id)
    selecciones = db.execute(
        """SELECT s.*, l.nombre AS local, v.nombre AS visita, m.fecha
           FROM selections s
           LEFT JOIN matches m ON m.id = s.match_id
           LEFT JOIN competitors l ON l.id = m.local_id
           LEFT JOIN competitors v ON v.id = m.visita_id
           WHERE s.slip_id = %s
           ORDER BY s.id""",
        [cartilla_id],
    ).fetchall()
    return {**cartilla, "selecciones": selecciones}


def _analisis(db, cartilla):
    casa = casa_opcional(db, cartilla["bookmaker_id"])
    ajustes = leer_ajustes(db, cartilla["user_id"])
    filas = analisis.selecciones_de(db, cartilla["id"])
    partidos = {fila["match_id"] for fila in filas if fila["match_id"]}
    referencias = {partido: analisis.referencia_de(db, partido)[0] for partido in partidos}
    return analisis.analizar(filas, casa, ajustes["valor_minimo"], referencias)


@rutas.get("/slips")
def listar(usuario=Depends(exigir_sesion)):
    with conectar() as db:
        return db.execute(
            """SELECT c.id, c.bookmaker_id, coalesce(b.nombre, 'Análisis libre') AS casa, c.estado, c.creado_en, count(s.id) AS selecciones
               FROM slips c
               LEFT JOIN bookmakers b ON b.id = c.bookmaker_id
               LEFT JOIN selections s ON s.slip_id = c.id
               WHERE c.user_id = %s
               GROUP BY c.id, b.nombre
               ORDER BY c.creado_en DESC, c.id DESC
               LIMIT 100""",
            [usuario["id"]],
        ).fetchall()


@rutas.post("/slips", status_code=201)
def crear(cartilla: CartillaNueva, usuario=Depends(exigir_sesion)):
    with conectar() as db:
        casa = casa_opcional(db, cartilla.bookmaker_id)
        fila = db.execute(
            "INSERT INTO slips (bookmaker_id, user_id) VALUES (%s, %s) RETURNING id",
            [cartilla.bookmaker_id, usuario["id"]],
        ).fetchone()
        _guardar(db, fila["id"], cartilla.selecciones, casa)
        return _ver(db, fila["id"], usuario["id"])


@rutas.patch("/slips/{cartilla_id}")
def corregir(cartilla_id: int, correccion: Correccion, usuario=Depends(exigir_sesion)):
    with conectar() as db:
        cartilla = cartilla_de(db, cartilla_id, usuario["id"], bloquear=True)
        if db.execute("SELECT 1 FROM bets WHERE slip_id = %s", [cartilla_id]).fetchone():
            raise Conflicto("La cartilla ya tiene apuestas y no se puede modificar")
        casa_id = correccion.bookmaker_id or cartilla["bookmaker_id"]
        casa = casa_opcional(db, casa_id)
        if correccion.selecciones is not None:
            db.execute("DELETE FROM selections WHERE slip_id = %s", [cartilla_id])
            _guardar(db, cartilla_id, correccion.selecciones, casa, correccion.formato)
        sin_cuota = "SELECT 1 FROM selections WHERE slip_id = %s AND cuota IS NULL"
        if casa and correccion.confirmar and db.execute(sin_cuota, [cartilla_id]).fetchone():
            raise DatoInvalido(FALTA_CUOTA)
        if correccion.confirmar or correccion.selecciones is not None or correccion.bookmaker_id is not None:
            estado = "confirmada" if correccion.confirmar else "borrador"
            db.execute("UPDATE slips SET estado = %s, bookmaker_id = %s WHERE id = %s", [estado, casa_id, cartilla_id])
        return _ver(db, cartilla_id, usuario["id"])


@rutas.get("/slips/{cartilla_id}")
def ver(cartilla_id: int, usuario=Depends(exigir_sesion)):
    with conectar() as db:
        cartilla = _ver(db, cartilla_id, usuario["id"])
        analizada = cartilla["estado"] == "confirmada"
        return {**cartilla, "analisis": _analisis(db, cartilla) if analizada else None}


@rutas.post("/slips/{cartilla_id}/analyze")
def analizar(cartilla_id: int, usuario=Depends(exigir_sesion)):
    with conectar() as db:
        cartilla = cartilla_de(db, cartilla_id, usuario["id"])
        exigir_confirmada(cartilla)
        return _analisis(db, cartilla)


def _motivo_exclusion(fila):
    if fila["iniciado"]:
        return INICIADO
    if fila["probabilidad"] is None:
        return analisis.SIN_DATOS
    if not fila["validada"]:
        return SIN_VALIDAR
    return None


@rutas.post("/slips/{cartilla_id}/recommend")
def proponer(cartilla_id: int, pedido: Pedido, usuario=Depends(exigir_sesion)):
    with conectar() as db:
        cartilla = cartilla_de(db, cartilla_id, usuario["id"])
        exigir_confirmada(cartilla)
        exigir_casa(cartilla)
        casa = casa_de(db, cartilla["bookmaker_id"])
        ajustes = leer_ajustes(db, usuario["id"])
        filas = analisis.selecciones_de(db, cartilla_id)
    disponibles, excluidas = [], []
    for fila in filas:
        motivo = _motivo_exclusion(fila)
        if motivo:
            excluidas.append({"selection_id": fila["id"], "motivo": motivo})
            continue
        disponibles.append(analisis.SeleccionCartilla(
            analisis.clave_partido(fila), fila["pronostico"], fila["cuota"], fila["probabilidad"], fila["id"]
        ))
    try:
        resultado = recomendar(
            disponibles,
            pedido.monto,
            minimo_selecciones=casa["minimo_selecciones"],
            valor_minimo=ajustes["valor_minimo"],
            tamano=pedido.tamano,
            presupuesto_restante=ajustes["presupuesto_restante"],
            tope_premio=casa["tope_premio"],
        )
    except ValueError as error:
        raise DatoInvalido(str(error)) from None

    def presentar(resumen):
        datos = asdict(resumen)
        datos["selecciones"] = [s["id"] for s in datos["selecciones"]]
        datos["monto_sugerido"] = None
        if ajustes["presupuesto_mensual"] is not None:
            datos["monto_sugerido"] = monto_sugerido(
                resumen.probabilidad,
                resumen.cuota_total,
                ajustes["presupuesto_mensual"],
                ajustes["presupuesto_restante"],
            )
        return datos

    return {
        "recomendada": resultado.recomendada,
        "tamano_destacado": resultado.tamano_destacado,
        "mensaje": resultado.mensaje,
        "advertencia": analisis.NO_AUTORIZADA if casa["autorizada_cl"] == "no" else None,
        "excluidas": excluidas,
        "propuestas": [
            {
                "tamano": p.tamano,
                "mayor_valor": presentar(p.mayor_valor),
                "mayor_probabilidad": presentar(p.mayor_probabilidad),
            }
            for p in resultado.propuestas
        ],
    }
