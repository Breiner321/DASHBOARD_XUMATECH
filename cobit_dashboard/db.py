"""Acceso a SQLite con sqlite3 de la librería estándar."""
import sqlite3
from pathlib import Path

from flask import current_app, g

from data.seed_data import seed

from .services import ai_governance


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, detect_types=0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def migrate(path: str):
    """Migraciones idempotentes sobre bases creadas con versiones anteriores del esquema.

    v2: capability_measurements.source acepta 'manual' (formulario /inyectar-datos).
    SQLite no permite modificar un CHECK, así que se reconstruye la tabla conservando las filas,
    con el procedimiento recomendado por SQLite: crear la tabla nueva con otro nombre, copiar,
    borrar la vieja y renombrar la nueva. (Renombrar primero la tabla vieja haría que SQLite
    reescribiera la llave foránea de ingestion_log hacia la tabla que luego se borra.)
    """
    conn = sqlite3.connect(path)
    try:
        sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='capability_measurements'").fetchone()
        if sql and "'manual'" not in sql[0]:
            new_sql = sql[0].replace("'n8n','api')", "'n8n','api','manual')").replace(
                "CREATE TABLE capability_measurements", "CREATE TABLE _capability_measurements_new", 1)
            conn.executescript(f"""
                PRAGMA foreign_keys = OFF;
                BEGIN;
                {new_sql};
                INSERT INTO _capability_measurements_new SELECT * FROM capability_measurements;
                DROP TABLE capability_measurements;
                ALTER TABLE _capability_measurements_new RENAME TO capability_measurements;
                CREATE INDEX IF NOT EXISTS ix_measurements_process
                    ON capability_measurements(process_code, period_index, id);
                COMMIT;
                PRAGMA foreign_keys = ON;
            """)
            problems = conn.execute("PRAGMA foreign_key_check").fetchall()
            if problems:
                raise RuntimeError(f"Migración con llaves foráneas inválidas: {problems[:5]}")
        # v3: tablas de Gobierno de IA (checklist, bitácora e inventario de modelos).
        ai_governance.ensure_schema(conn)
    finally:
        conn.close()


def init_app(app):
    app.teardown_appcontext(close_db)
    # Primer arranque: si la base no existe, se siembra desde los Excel de data/source.
    if not Path(app.config["DATABASE"]).exists():
        seed(app.config["DATABASE"], verbose=False)
    migrate(app.config["DATABASE"])
