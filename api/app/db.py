import os

import psycopg
from psycopg.rows import dict_row
from psycopg.types.numeric import FloatLoader

psycopg.adapters.register_loader("numeric", FloatLoader)


def conectar():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def buscar(db, consulta, parametros, detalle):
    fila = db.execute(consulta, parametros).fetchone()
    if fila is None:
        raise NoEncontrado(detalle)
    return fila


class NoEncontrado(Exception):
    pass


class Conflicto(Exception):
    pass


class DatoInvalido(Exception):
    pass
