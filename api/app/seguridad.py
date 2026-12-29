import base64
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.db import Conflicto, DatoInvalido, buscar, conectar

DURACION_SESION = 30 * 24 * 60 * 60
ESPERA_CLAVE_INCORRECTA = 1
INTENTOS_MAXIMOS = 5
VENTANA_INTENTOS = 15 * 60
DEMASIADOS_INTENTOS = "Demasiados intentos. Espera 15 minutos"
MAXIMO_PENDIENTES = 20
SIN_CUPO_DE_REGISTRO = "Hay demasiadas solicitudes pendientes. Inténtalo más tarde"
LARGO_MINIMO_SECRETO = 32
LARGO_MINIMO_CLAVE = 8
CLAVE_CORTA = f"La contraseña debe tener al menos {LARGO_MINIMO_CLAVE} caracteres"
CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CREDENCIALES_MALAS = "Correo o contraseña incorrectos"
ESTADOS_SIN_ACCESO = {
    "pendiente": "Tu cuenta espera la aprobación del administrador",
    "rechazado": "Tu solicitud de acceso fue rechazada",
}

rutas = APIRouter()
portador = HTTPBearer(auto_error=False)
intentos = {}
cerrojo = threading.Lock()


def validar_configuracion():
    if not CORREO.match(os.environ.get("ADMIN_EMAIL", "")):
        raise RuntimeError("Falta ADMIN_EMAIL con un correo válido")
    if len(os.environ.get("APP_SECRET", "")) < LARGO_MINIMO_SECRETO:
        raise RuntimeError(f"APP_SECRET debe tener al menos {LARGO_MINIMO_SECRETO} caracteres")


def correo_admin():
    return os.environ["ADMIN_EMAIL"].strip().lower()


def _derivar(clave, sal):
    return hashlib.scrypt(clave.encode(), salt=sal, n=2**14, r=8, p=1)


def cifrar(clave):
    sal = secrets.token_bytes(16)
    return f"{base64.b64encode(sal).decode()}${base64.b64encode(_derivar(clave, sal)).decode()}"


def coincide(clave, guardada):
    sal, _, derivada = (guardada or "$").partition("$")
    calculada = _derivar(clave, base64.b64decode(sal) if sal else b"sin-usuario")
    return bool(derivada) and hmac.compare_digest(calculada, base64.b64decode(derivada))


def _firmar(texto, clave_hash):
    llave = f"{os.environ['APP_SECRET']}:{clave_hash}".encode()
    return hmac.new(llave, texto.encode(), hashlib.sha256).hexdigest()


def crear_token(usuario, vence=None):
    cuerpo = f"{usuario['id']}.{vence or int(time.time()) + DURACION_SESION}"
    return f"{cuerpo}.{_firmar(cuerpo, usuario['clave_hash'])}"


def usuario_del_token(token):
    partes = token.split(".")
    if len(partes) != 3 or not all(p.isascii() and p.isdigit() for p in partes[:2]):
        return None
    numero, vence, firma = partes
    if len(numero) > 9 or int(vence) <= time.time():
        return None
    with conectar() as db:
        usuario = db.execute("SELECT * FROM users WHERE id = %s", [int(numero)]).fetchone()
    if not usuario or usuario["estado"] != "aprobado" or not usuario["clave_hash"]:
        return None
    esperada = _firmar(f"{numero}.{vence}", usuario["clave_hash"])
    return usuario if hmac.compare_digest(firma.encode(), esperada.encode()) else None


def exigir_sesion(credenciales: HTTPAuthorizationCredentials | None = Depends(portador)):
    usuario = credenciales and usuario_del_token(credenciales.credentials)
    if not usuario:
        raise HTTPException(401, "Inicia sesión", headers={"WWW-Authenticate": "Bearer"})
    return usuario


def exigir_admin(usuario=Depends(exigir_sesion)):
    if usuario["rol"] != "admin":
        raise HTTPException(403, "Solo el administrador puede hacer esto")
    return usuario


def reservar_intento(llave):
    ahora = time.monotonic()
    vigente = ahora - VENTANA_INTENTOS
    with cerrojo:
        for vencida in [otra for otra, marcas in intentos.items() if marcas[-1] <= vigente]:
            del intentos[vencida]
        marcas = [marca for marca in intentos.get(llave, []) if marca > vigente]
        if len(marcas) >= INTENTOS_MAXIMOS:
            raise HTTPException(429, DEMASIADOS_INTENTOS)
        intentos[llave] = [*marcas, ahora]


class Ingreso(BaseModel):
    email: str = Field(max_length=200)
    clave: str = Field(max_length=200)


class CambioDeClave(BaseModel):
    actual: str = Field(max_length=200)
    nueva: str = Field(max_length=200)


class Decision(BaseModel):
    estado: Literal["aprobado", "rechazado"]


def _publico(usuario):
    return {k: usuario[k] for k in ("id", "email", "rol", "estado", "creado_en")}


def _adoptar_datos_sin_dueno(db, usuario_id):
    db.execute("UPDATE slips SET user_id = %s WHERE user_id IS NULL", [usuario_id])
    db.execute("UPDATE settings SET user_id = %s WHERE user_id IS NULL", [usuario_id])


@rutas.get("/estado")
def estado():
    with conectar() as db:
        admin = db.execute(
            "SELECT 1 FROM users WHERE email = %s AND clave_hash IS NOT NULL", [correo_admin()]
        ).fetchone()
    return {"sin_administrador": admin is None}


@rutas.post("/register", status_code=201)
def registrar(ingreso: Ingreso):
    email = ingreso.email.strip().lower()
    if not CORREO.match(email):
        raise DatoInvalido("Escribe un correo válido")
    if len(ingreso.clave) < LARGO_MINIMO_CLAVE:
        raise DatoInvalido(CLAVE_CORTA)
    with conectar() as db:
        if email == correo_admin():
            usuario = db.execute(
                """INSERT INTO users (email, clave_hash, rol, estado) VALUES (%s, %s, 'admin', 'aprobado')
                   ON CONFLICT (email) DO UPDATE
                       SET clave_hash = excluded.clave_hash, rol = 'admin', estado = 'aprobado'
                       WHERE users.clave_hash IS NULL
                   RETURNING *""",
                [email, cifrar(ingreso.clave)],
            ).fetchone()
            if usuario is None:
                raise Conflicto("Ya existe una cuenta con ese correo")
            _adoptar_datos_sin_dueno(db, usuario["id"])
        else:
            pendientes = db.execute("SELECT count(*) AS total FROM users WHERE estado = 'pendiente'").fetchone()
            if pendientes["total"] >= MAXIMO_PENDIENTES:
                raise HTTPException(429, SIN_CUPO_DE_REGISTRO)
            usuario = db.execute(
                "INSERT INTO users (email, clave_hash) VALUES (%s, %s) ON CONFLICT (email) DO NOTHING RETURNING *",
                [email, cifrar(ingreso.clave)],
            ).fetchone()
            if usuario is None:
                raise Conflicto("Ya existe una cuenta con ese correo")
    token = crear_token(usuario) if usuario["estado"] == "aprobado" else None
    return {"estado": usuario["estado"], "token": token}


@rutas.post("/login")
def iniciar_sesion(ingreso: Ingreso, x_cliente_ip: str | None = Header(None)):
    email = ingreso.email.strip().lower()
    llave = (email, x_cliente_ip)
    reservar_intento(llave)
    with conectar() as db:
        usuario = db.execute("SELECT * FROM users WHERE email = %s", [email]).fetchone()
    if not coincide(ingreso.clave, usuario and usuario["clave_hash"]):
        time.sleep(ESPERA_CLAVE_INCORRECTA)
        raise HTTPException(401, CREDENCIALES_MALAS)
    with cerrojo:
        intentos.pop(llave, None)
    if usuario["estado"] != "aprobado":
        raise HTTPException(403, ESTADOS_SIN_ACCESO[usuario["estado"]])
    return {"token": crear_token(usuario)}


@rutas.get("/me")
def yo(usuario=Depends(exigir_sesion)):
    return _publico(usuario)


@rutas.patch("/me/password")
def cambiar_clave(cambio: CambioDeClave, usuario=Depends(exigir_sesion)):
    if len(cambio.nueva) < LARGO_MINIMO_CLAVE:
        raise DatoInvalido(CLAVE_CORTA)
    llave = ("cambio", usuario["id"])
    reservar_intento(llave)
    if not coincide(cambio.actual, usuario["clave_hash"]):
        time.sleep(ESPERA_CLAVE_INCORRECTA)
        raise DatoInvalido("La contraseña actual no es correcta")
    with cerrojo:
        intentos.pop(llave, None)
    with conectar() as db:
        actualizado = db.execute(
            "UPDATE users SET clave_hash = %s WHERE id = %s RETURNING *", [cifrar(cambio.nueva), usuario["id"]]
        ).fetchone()
    return {"token": crear_token(actualizado)}


@rutas.get("/users", dependencies=[Depends(exigir_admin)])
def usuarios():
    with conectar() as db:
        filas = db.execute(
            "SELECT * FROM users ORDER BY (estado = 'pendiente') DESC, creado_en DESC LIMIT 200"
        ).fetchall()
    return [_publico(fila) for fila in filas]


@rutas.patch("/users/{usuario_id}")
def decidir(usuario_id: int, decision: Decision, admin=Depends(exigir_admin)):
    if usuario_id == admin["id"]:
        raise Conflicto("No puedes cambiar tu propio acceso")
    with conectar() as db:
        buscar(db, "SELECT 1 FROM users WHERE id = %s", [usuario_id], "Usuario no encontrado")
        fila = db.execute(
            "UPDATE users SET estado = %s WHERE id = %s RETURNING *", [decision.estado, usuario_id]
        ).fetchone()
    return _publico(fila)
