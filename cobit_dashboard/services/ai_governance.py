"""Gobierno de IA: checklist de madurez (0 a 4), inventario de modelos y su bitácora de ingestión.

Sigue el mismo patrón que la capacidad COBIT (services/alerts.py):
  - cada medición entra por insert_ai_governance_snapshot(), que guarda el snapshot,
    evalúa las reglas contra la medición anterior y deja una fila en ai_governance_log;
  - una alerta es un EVENTO registrado en ai_governance_log (alert_triggered = 1);
    nunca se recalcula "lo que está bajo el umbral" en vivo.

Escala de madurez 0 a 4:
  0 Inexistente · 1 Inicial (ad hoc) · 2 Definido (documentado) · 3 Gestionado (medido) · 4 Optimizado.

DATOS ILUSTRATIVOS: el diagnóstico de XUMA-TECH no evaluó IA. Los niveles iniciales y el
inventario de modelos son ejemplos plausibles para demostrar la sección y se marcan como tales.
"""
from __future__ import annotations

import json
from datetime import date, datetime

MAX_LEVEL = 4
LEVEL_LABELS = {0: "Inexistente", 1: "Inicial", 2: "Definido", 3: "Gestionado", 4: "Optimizado"}
VALID_SOURCES = {"seed", "api", "n8n", "manual"}
RISK_LABELS = {"bajo": "Bajo", "medio": "Medio", "alto": "Alto"}
STATUS_LABELS = {"desarrollo": "Desarrollo", "produccion": "Producción", "retirado": "Retirado"}
RULE_LABELS = {
    "nivel_bajo": "La categoría baja a nivel inicial o inexistente",
    "regresion": "Regresión frente a la medición anterior",
}

# (código, nombre, descripción corta, nivel inicial ilustrativo)
CATEGORIES = [
    ("MLOPS", "MLOps", "Ciclo de vida automatizado: entrenamiento, despliegue y reentrenamiento reproducibles.", 2),
    ("VERSION", "Versionado", "Versiones trazables de datos, código, modelos y parámetros de cada entrega.", 3),
    ("DRIFT", "Monitoreo y Drift", "Seguimiento del desempeño en producción y detección de deriva de datos o concepto.", 2),
    ("EXPLAIN", "Explicabilidad", "Capacidad de justificar las predicciones ante usuarios, auditores y reguladores.", 1),
    ("FAIRNESS", "Auditoría y Fairness", "Revisiones periódicas e independientes de equidad entre grupos afectados.", 1),
    ("ROBUST", "Sesgos y Robustez", "Pruebas de sesgo en los datos y de resistencia ante entradas atípicas o adversas.", 2),
    ("SECURITY", "Seguridad", "Control de acceso a modelos y datos, protección frente a fuga y manipulación.", 3),
]

# (modelo, propósito, dueño, riesgo, estado, última revisión de sesgo/drift) — ILUSTRATIVO
MODELS = [
    ("Clasificador de tickets de soporte", "Enrutar solicitudes de la mesa de ayuda al equipo correcto",
     "Jefatura de Soporte TI", "bajo", "produccion", "2026-09-15"),
    ("Pronóstico de demanda de servicios", "Estimar la carga mensual de solicitudes para planificar personal",
     "Gerencia de Operaciones", "medio", "produccion", "2026-06-30"),
    ("Detección de anomalías en accesos", "Alertar inicios de sesión y accesos fuera de patrón",
     "Oficial de Seguridad de la Información", "alto", "produccion", "2026-04-10"),
    ("Puntaje de riesgo de proveedores", "Priorizar la revisión de contratos y proveedores críticos",
     "Gerencia de Compras", "alto", "desarrollo", None),
    ("Asistente de consultas internas (LLM)", "Responder preguntas sobre políticas y procedimientos internos",
     "Oficina del CIO", "medio", "desarrollo", None),
    ("Clasificador de correo (reglas + ML)", "Filtrar correo no deseado en la versión anterior del servicio",
     "Infraestructura TI", "bajo", "retirado", "2025-11-20"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS ai_governance_categories (
    code        TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    description TEXT NOT NULL,
    sort        INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_governance_snapshots (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    category_code TEXT NOT NULL REFERENCES ai_governance_categories(code),
    level         INTEGER NOT NULL CHECK (level >= 0 AND level <= 4),
    measured_at   TEXT NOT NULL,
    source        TEXT NOT NULL CHECK (source IN ('seed','api','n8n','manual')),
    is_illustrative INTEGER NOT NULL DEFAULT 0,
    note          TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_ai_snapshots_category ON ai_governance_snapshots(category_code, id);
CREATE TABLE IF NOT EXISTS ai_governance_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    received_at     TEXT NOT NULL DEFAULT (datetime('now')),
    category_code   TEXT NOT NULL REFERENCES ai_governance_categories(code),
    level           INTEGER NOT NULL,
    previous_level  INTEGER,
    source          TEXT NOT NULL,
    snapshot_id     INTEGER REFERENCES ai_governance_snapshots(id),
    alert_triggered INTEGER NOT NULL DEFAULT 0,
    alert_rules     TEXT,
    alert_message   TEXT,
    severity        TEXT,
    acknowledged    INTEGER NOT NULL DEFAULT 0,
    acknowledged_at TEXT,
    payload         TEXT
);
CREATE TABLE IF NOT EXISTS ai_models (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT NOT NULL,
    purpose          TEXT NOT NULL,
    owner            TEXT NOT NULL,
    risk             TEXT NOT NULL CHECK (risk IN ('bajo','medio','alto')),
    status           TEXT NOT NULL CHECK (status IN ('desarrollo','produccion','retirado')),
    last_bias_review TEXT,
    is_illustrative  INTEGER NOT NULL DEFAULT 1
);
"""


class AIGovernanceError(ValueError):
    pass


# --------------------------------------------------------------------------- esquema y sembrado

def ensure_schema(conn):
    """Crea las tablas si faltan y siembra la línea base ilustrativa la primera vez (idempotente)."""
    conn.executescript(SCHEMA)
    if conn.execute("SELECT COUNT(*) FROM ai_governance_categories").fetchone()[0] == 0:
        conn.executemany("INSERT INTO ai_governance_categories (code, name, description, sort) VALUES (?,?,?,?)",
                         [(c, n, d, i) for i, (c, n, d, _lvl) in enumerate(CATEGORIES)])
        for code, _n, _d, level in CATEGORIES:
            insert_ai_governance_snapshot(conn, {"category": code, "level": level, "source": "seed",
                                                 "note": "Línea base ilustrativa (no proviene del diagnóstico)."},
                                          commit=False)
    if conn.execute("SELECT COUNT(*) FROM ai_models").fetchone()[0] == 0:
        conn.executemany(
            """INSERT INTO ai_models (name, purpose, owner, risk, status, last_bias_review, is_illustrative)
               VALUES (?,?,?,?,?,?,1)""", MODELS)
    conn.commit()


# --------------------------------------------------------------------------- ingestión

def _parse(conn, payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise AIGovernanceError("El cuerpo debe ser un objeto JSON.")
    code = str(payload.get("category") or payload.get("categoria") or "").strip().upper()
    row = conn.execute("SELECT code, name FROM ai_governance_categories WHERE code = ?", (code,)).fetchone()
    if row is None:
        valid = ", ".join(c for c, *_ in CATEGORIES)
        raise AIGovernanceError(f"category debe ser una de: {valid}.")
    try:
        level = int(payload.get("level", payload.get("nivel")))
    except (TypeError, ValueError):
        raise AIGovernanceError("level debe ser un entero entre 0 y 4.") from None
    if not 0 <= level <= MAX_LEVEL:
        raise AIGovernanceError("level debe estar entre 0 y 4.")
    source = str(payload.get("source") or "api").strip().lower()
    if source not in VALID_SOURCES:
        raise AIGovernanceError(f"source debe ser uno de: {', '.join(sorted(VALID_SOURCES - {'seed'}))}.")
    measured = payload.get("measured_at")
    try:
        measured_date = datetime.fromisoformat(str(measured)).date() if measured else date.today()
    except ValueError:
        raise AIGovernanceError("measured_at debe tener formato ISO (AAAA-MM-DD).") from None
    return {"code": code, "name": row[1], "level": level, "source": source,
            "measured_at": measured_date.isoformat(), "note": str(payload.get("note") or "")[:500]}


def evaluate_rules(level: int, previous: int | None) -> list[str]:
    rules = []
    if level <= 1 and (previous is None or previous > 1):
        rules.append("nivel_bajo")
    if previous is not None and previous - level >= 1:
        rules.append("regresion")
    return rules


def insert_ai_governance_snapshot(conn, payload: dict, commit: bool = True) -> dict:
    """Guarda una medición de una categoría, evalúa las reglas y la registra en ai_governance_log.

    La línea base (source = 'seed') se registra en la bitácora pero no dispara alertas:
    no es un cambio observado, es el punto de partida.
    """
    data = _parse(conn, payload)
    prev_row = conn.execute("SELECT level FROM ai_governance_snapshots WHERE category_code = ? ORDER BY id DESC LIMIT 1",
                            (data["code"],)).fetchone()
    previous = prev_row[0] if prev_row else None
    cur = conn.execute(
        """INSERT INTO ai_governance_snapshots (category_code, level, measured_at, source, is_illustrative, note)
           VALUES (?,?,?,?,?,?)""",
        (data["code"], data["level"], data["measured_at"], data["source"], 1 if data["source"] == "seed" else 0,
         data["note"] or f"Medición registrada vía {data['source']}"))
    snapshot_id = cur.lastrowid

    rules = [] if data["source"] == "seed" else evaluate_rules(data["level"], previous)
    alert = None
    if rules:
        prev_txt = str(previous) if previous is not None else "sin medición previa"
        alert = {"rules": rules, "severity": "alta" if len(rules) > 1 else "media",
                 "message": f"{data['name']}: nivel {data['level']} (anterior {prev_txt}). "
                            + "; ".join(RULE_LABELS[r] for r in rules) + "."}
    log = conn.execute(
        """INSERT INTO ai_governance_log (category_code, level, previous_level, source, snapshot_id, alert_triggered,
               alert_rules, alert_message, severity, payload) VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (data["code"], data["level"], previous, data["source"], snapshot_id, 1 if alert else 0,
         ",".join(rules) or None, alert["message"] if alert else None, alert["severity"] if alert else None,
         json.dumps(payload, ensure_ascii=False)))
    if commit:
        conn.commit()
    if alert:
        alert["id"] = log.lastrowid
    return {"ok": True, "log_id": log.lastrowid, "snapshot_id": snapshot_id, "category": data["code"],
            "category_name": data["name"], "level": data["level"], "previous_level": previous,
            "source": data["source"], "alert_triggered": bool(alert), "alert": alert}


# --------------------------------------------------------------------------- lectura

def categories(conn) -> list[dict]:
    """Nivel vigente (último snapshot) de cada categoría, con su semáforo."""
    from .analytics import semaphore
    rows = conn.execute(
        """SELECT c.code, c.name, c.description, s.level, s.measured_at, s.source, s.is_illustrative
           FROM ai_governance_categories c
           LEFT JOIN ai_governance_snapshots s ON s.id = (
               SELECT id FROM ai_governance_snapshots WHERE category_code = c.code ORDER BY id DESC LIMIT 1)
           ORDER BY c.sort""").fetchall()
    items = []
    for r in rows:
        item = dict(r)
        item["level_label"] = LEVEL_LABELS.get(item["level"], "Sin dato")
        item["sem"] = semaphore(item["level"], 50, 75, scale=MAX_LEVEL)
        items.append(item)
    return items


def summary(items: list[dict]) -> dict:
    levels = [i["level"] for i in items if i["level"] is not None]
    avg = round(sum(levels) / len(levels), 2) if levels else None
    from .analytics import semaphore
    return {"avg": avg, "pct": round(100 * avg / MAX_LEVEL, 1) if avg is not None else None,
            "sem": semaphore(avg, 50, 75, scale=MAX_LEVEL),
            "total": len(items), "red": sum(i["sem"][0] == "tag-red" for i in items),
            "illustrative": any(i["is_illustrative"] for i in items)}


def models(conn) -> list[dict]:
    items = []
    for r in conn.execute("SELECT * FROM ai_models ORDER BY CASE status WHEN 'produccion' THEN 0 "
                          "WHEN 'desarrollo' THEN 1 ELSE 2 END, CASE risk WHEN 'alto' THEN 0 WHEN 'medio' THEN 1 "
                          "ELSE 2 END, name"):
        m = dict(r)
        m["risk_label"] = RISK_LABELS[m["risk"]]
        m["status_label"] = STATUS_LABELS[m["status"]]
        items.append(m)
    return items


def list_alerts(conn, only_open: bool = True, limit: int = 50) -> list[dict]:
    sql = """SELECT l.id, l.received_at, l.category_code, c.name, l.level, l.previous_level, l.alert_message,
                    l.severity, l.acknowledged FROM ai_governance_log l
             JOIN ai_governance_categories c ON c.code = l.category_code WHERE l.alert_triggered = 1"""
    if only_open:
        sql += " AND l.acknowledged = 0"
    return [dict(r) for r in conn.execute(sql + " ORDER BY l.id DESC LIMIT ?", (limit,))]


def list_log(conn, limit: int = 20) -> list[dict]:
    return [dict(r) for r in conn.execute(
        """SELECT l.id, l.received_at, l.category_code, c.name, l.level, l.previous_level, l.source, l.alert_triggered
           FROM ai_governance_log l JOIN ai_governance_categories c ON c.code = l.category_code
           ORDER BY l.id DESC LIMIT ?""", (limit,))]
