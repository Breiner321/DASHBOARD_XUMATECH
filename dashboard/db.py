"""
Capa de acceso a datos compartida por la app Streamlit (app.py, pages/*) y por
la API de ingesta (api.py) usada por n8n. Un unico archivo SQLite (data/xumatech.db)
es la fuente de verdad para ambos procesos.
"""
import os
import sqlite3
from datetime import datetime

import pandas as pd

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "xumatech.db")


def get_connection():
    return sqlite3.connect(DB_PATH)


def ensure_db():
    if not os.path.exists(DB_PATH):
        from data.seed_data import main as seed_main
        seed_main()


# ---------------------------------------------------------------------------
# Lecturas usadas por el dashboard
# ---------------------------------------------------------------------------
def get_capability_df() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT ch.process_code, pc.domain, pc.name_es, ch.period_date, ch.level, ch.source
        FROM capability_history ch
        JOIN process_catalog pc ON pc.process_code = ch.process_code
        ORDER BY ch.process_code, ch.period_date
        """,
        conn,
        parse_dates=["period_date"],
    )
    conn.close()
    return df


def get_latest_capability_df() -> pd.DataFrame:
    df = get_capability_df()
    idx = df.groupby("process_code")["period_date"].idxmax()
    return df.loc[idx].reset_index(drop=True)


def get_awareness_df() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT a.process_code, pc.domain, pc.name_es, a.importance, a.performance,
               a.who, a.audited, a.formal, a.accountable, a.period_date
        FROM awareness a
        JOIN process_catalog pc ON pc.process_code = a.process_code
        """,
        conn,
    )
    conn.close()
    # Indice de criticidad: alta importancia + mal desempeño (recordar: performance 1=muy bien,5=mal)
    df["criticidad"] = df["importance"] * df["performance"]
    return df


def get_eis_df() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM eis_results ORDER BY id", conn)
    conn.close()
    df["pct"] = (df["score"] / df["max_score"] * 100).round(1)
    return df


def get_data_governance_df() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM data_governance", conn)
    conn.close()
    return df


def get_kpi_catalog_df() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM kpi_catalog", conn)
    conn.close()
    return df


def get_ingestion_log_df(limit: int = 50) -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM ingestion_log ORDER BY id DESC LIMIT ?", conn, params=(limit,)
    )
    conn.close()
    return df


# ---------------------------------------------------------------------------
# Escrituras usadas por la API de ingesta (n8n -> API -> aquí)
# ---------------------------------------------------------------------------
def insert_capability_snapshot(process_code: str, level: float, period_date: str = None, source: str = "n8n"):
    period_date = period_date or datetime.utcnow().date().isoformat()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT 1 FROM process_catalog WHERE process_code = ?", (process_code,)
    )
    if cur.fetchone() is None:
        conn.close()
        raise ValueError(f"process_code desconocido: {process_code}")
    cur.execute(
        "INSERT INTO capability_history(process_code, period_date, level, source) VALUES (?,?,?,?)",
        (process_code, period_date, level, source),
    )
    conn.commit()
    conn.close()


def log_ingestion(source: str, payload: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO ingestion_log(source, payload, received_at) VALUES (?,?,?)",
        (source, payload, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()
