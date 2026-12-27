from app.db import conectar
from ingesta.cuotas import pedir_a_odds

DIAS = 3

PENDIENTES = """
    SELECT DISTINCT m.id_externo, c.clave_cuotas
    FROM matches m
    JOIN competitions c ON c.id = m.competition_id
    JOIN selections s ON s.match_id = m.id
    JOIN slips t ON t.id = s.slip_id
    WHERE t.estado = 'confirmada' AND c.tipo = 'liga' AND c.clave_cuotas IS NOT NULL
      AND m.id_externo IS NOT NULL AND m.marcador IS NULL
      AND m.fecha BETWEEN now() - make_interval(days => %s) AND now() - interval '2 hours'
"""


def marcador_de(evento):
    goles = {opcion["name"]: int(opcion["score"]) for opcion in evento["scores"]}
    return f"{goles[evento['home_team']]}-{goles[evento['away_team']]}"


def actualizar(consultar=None):
    consultar = consultar or pedir_a_odds
    with conectar() as db:
        pendientes = db.execute(PENDIENTES, [DIAS]).fetchall()
    buscados = {fila["id_externo"] for fila in pendientes}
    restantes, total = None, 0
    for clave in sorted({fila["clave_cuotas"] for fila in pendientes}):
        eventos, restantes = consultar(f"/sports/{clave}/scores", daysFrom=DIAS)
        with conectar() as db:
            for evento in eventos:
                if evento["id"] not in buscados or not evento["completed"] or not evento["scores"]:
                    continue
                db.execute(
                    "UPDATE matches SET marcador = %s, estado = 'finalizado' WHERE id_externo = %s",
                    [marcador_de(evento), evento["id"]],
                )
                total += 1
    return {"partidos": total, "creditos_restantes": None if restantes is None else int(restantes)}
