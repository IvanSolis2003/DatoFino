import os
from pathlib import Path

import psycopg

RUTA_MIGRACIONES = Path(__file__).resolve().parents[1] / "db"


def migrar(url):
    with psycopg.connect(url) as db:
        db.execute("CREATE TABLE IF NOT EXISTS schema_migrations (nombre text PRIMARY KEY)")
        aplicadas = {fila[0] for fila in db.execute("SELECT nombre FROM schema_migrations")}
        for archivo in sorted(RUTA_MIGRACIONES.glob("*.sql")):
            if archivo.name in aplicadas:
                continue
            db.execute(archivo.read_text(encoding="utf-8"))
            db.execute("INSERT INTO schema_migrations (nombre) VALUES (%s)", [archivo.name])
            print(f"Migración aplicada: {archivo.name}")


if __name__ == "__main__":
    migrar(os.environ["DATABASE_URL"])
