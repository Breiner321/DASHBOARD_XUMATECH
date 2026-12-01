"""
API de ingesta de datos para el flujo de automatización de n8n.

Correr con:  python -m uvicorn api:app --reload --port 8001

n8n llama periódicamente a POST /api/capability para inyectar nuevas mediciones
de nivel de capacidad (0-5) por proceso COBIT. Cada inyección queda registrada
en la tabla ingestion_log.

Esta API escribe en el MISMO archivo SQLite (data/xumatech.db) que lee el
dashboard de Streamlit, así que cualquier dato inyectado aparece en el
dashboard sin reiniciar nada.
"""
import json
from datetime import date

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from db import ensure_db, insert_capability_snapshot, log_ingestion

app = FastAPI(title="XUMA-TECH COBIT 2019 - API de Inyección de Datos")
ensure_db()


class CapabilityIn(BaseModel):
    process_code: str = Field(..., examples=["EDM01"])
    level: float = Field(..., ge=0, le=5)
    period_date: str | None = Field(default=None, description="YYYY-MM-DD; por defecto hoy")
    source: str = Field(default="n8n")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/capability")
def ingest_capability(item: CapabilityIn):
    period_date = item.period_date or date.today().isoformat()
    try:
        insert_capability_snapshot(item.process_code, item.level, period_date, item.source)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    log_ingestion("n8n", json.dumps(item.model_dump()))
    return {"status": "inserted", "process_code": item.process_code, "period_date": period_date}
