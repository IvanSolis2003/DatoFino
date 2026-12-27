import hashlib
import hmac
import os
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

DURACION_SESION = 30 * 24 * 60 * 60
ESPERA_CLAVE_INCORRECTA = 1
LARGO_MINIMO_SECRETO = 32

rutas = APIRouter()
portador = HTTPBearer(auto_error=False)


def validar_configuracion():
    if not os.environ.get("APP_PASSWORD"):
        raise RuntimeError("Falta APP_PASSWORD")
    if len(os.environ.get("APP_SECRET", "")) < LARGO_MINIMO_SECRETO:
        raise RuntimeError(f"APP_SECRET debe tener al menos {LARGO_MINIMO_SECRETO} caracteres")


def _firmar(texto):
    clave = f"{os.environ['APP_SECRET']}:{os.environ['APP_PASSWORD']}".encode()
    return hmac.new(clave, texto.encode(), hashlib.sha256).hexdigest()


def crear_token(vence):
    return f"{vence}.{_firmar(str(vence))}"


def token_valido(token):
    vence, _, firma = token.partition(".")
    if not vence.isdigit() or not hmac.compare_digest(firma.encode(), _firmar(vence).encode()):
        return False
    return int(vence) > time.time()


def exigir_sesion(credenciales: HTTPAuthorizationCredentials | None = Depends(portador)):
    if credenciales is None or not token_valido(credenciales.credentials):
        raise HTTPException(401, "Inicia sesión", headers={"WWW-Authenticate": "Bearer"})


class Ingreso(BaseModel):
    clave: str


@rutas.post("/login")
def iniciar_sesion(ingreso: Ingreso):
    if not hmac.compare_digest(ingreso.clave.encode(), os.environ["APP_PASSWORD"].encode()):
        time.sleep(ESPERA_CLAVE_INCORRECTA)
        raise HTTPException(401, "Clave incorrecta")
    return {"token": crear_token(int(time.time()) + DURACION_SESION)}
