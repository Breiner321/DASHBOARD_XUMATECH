"""Bitácora de decisiones y acciones."""
from __future__ import annotations

from datetime import date

PRIORITIES = {"alta": "Alta", "media": "Media", "baja": "Baja"}
STATUSES = {"pendiente": "Pendiente", "en_curso": "En curso", "cerrada": "Cerrada"}
ORIGINS = {"manual": "Manual", "critico": "Objetivo crítico", "simulador": "Simulador", "alerta": "Alerta de ingestión"}


class DecisionError(ValueError):
    def __init__(self, errors: dict):
        super().__init__("; ".join(errors.values()))
        self.errors = errors


def validate(conn, data: dict) -> dict:
    errors = {}
    clean = {k: (str(data.get(k) or "").strip()) for k in
             ("title", "description", "process_code", "owner", "due_date", "priority", "status", "origin")}
    if not 5 <= len(clean["title"]) <= 150:
        errors["title"] = "El título debe tener entre 5 y 150 caracteres."
    if len(clean["description"]) > 2000:
        errors["description"] = "La descripción admite máximo 2000 caracteres."
    if not clean["owner"]:
        errors["owner"] = "Indique un responsable."
    try:
        date.fromisoformat(clean["due_date"])
    except ValueError:
        errors["due_date"] = "Indique una fecha límite válida (AAAA-MM-DD)."
    clean["priority"] = clean["priority"] or "media"
    if clean["priority"] not in PRIORITIES:
        errors["priority"] = "Prioridad inválida."
    clean["status"] = clean["status"] or "pendiente"
    if clean["status"] not in STATUSES:
        errors["status"] = "Estado inválido."
    clean["origin"] = clean["origin"] if clean["origin"] in ORIGINS else "manual"
    clean["process_code"] = clean["process_code"].upper() or None
    if clean["process_code"] and not conn.execute(
            "SELECT 1 FROM processes WHERE code = ?", (clean["process_code"],)).fetchone():
        errors["process_code"] = "El proceso COBIT indicado no existe."
    if errors:
        raise DecisionError(errors)
    return clean


def create(conn, data: dict) -> int:
    d = validate(conn, data)
    cur = conn.execute(
        """INSERT INTO decisions (title, description, process_code, owner, due_date, priority, status, origin, closed_at)
           VALUES (?,?,?,?,?,?,?,?, CASE WHEN ? = 'cerrada' THEN datetime('now') END)""",
        (d["title"], d["description"], d["process_code"], d["owner"], d["due_date"], d["priority"],
         d["status"], d["origin"], d["status"]))
    conn.commit()
    return cur.lastrowid


def set_status(conn, decision_id: int, status: str) -> bool:
    if status not in STATUSES:
        raise DecisionError({"status": "Estado inválido."})
    cur = conn.execute(
        """UPDATE decisions SET status = ?, updated_at = datetime('now'),
               closed_at = CASE WHEN ? = 'cerrada' THEN COALESCE(closed_at, datetime('now')) ELSE NULL END
           WHERE id = ?""", (status, status, decision_id))
    conn.commit()
    return cur.rowcount == 1


def _decorate(row, today: str) -> dict:
    item = dict(row)
    item["overdue"] = item["status"] != "cerrada" and item["due_date"] < today
    item["closed_on_time"] = (item["status"] == "cerrada" and item["closed_at"] is not None
                              and item["closed_at"][:10] <= item["due_date"])
    item["priority_label"] = PRIORITIES[item["priority"]]
    item["status_label"] = STATUSES[item["status"]]
    item["origin_label"] = ORIGINS.get(item["origin"], item["origin"])
    return item


def list_decisions(conn, filters: dict | None = None) -> list[dict]:
    filters = filters or {}
    today = date.today().isoformat()
    sql = """SELECT d.*, p.name_es AS process_name, p.domain_code FROM decisions d
             LEFT JOIN processes p ON p.code = d.process_code WHERE 1 = 1"""
    params: list = []
    for key, column in (("status", "d.status"), ("priority", "d.priority"),
                        ("process_code", "d.process_code"), ("domain", "p.domain_code")):
        if filters.get(key):
            sql += f" AND {column} = ?"
            params.append(filters[key])
    if filters.get("owner"):
        sql += " AND d.owner LIKE ?"
        params.append(f"%{filters['owner']}%")
    if filters.get("overdue"):
        sql += " AND d.status != 'cerrada' AND d.due_date < ?"
        params.append(today)
    sql += """ ORDER BY CASE d.status WHEN 'cerrada' THEN 1 ELSE 0 END, d.due_date,
               CASE d.priority WHEN 'alta' THEN 0 WHEN 'media' THEN 1 ELSE 2 END, d.id"""
    return [_decorate(r, today) for r in conn.execute(sql, params).fetchall()]


def summary(conn) -> dict:
    items = list_decisions(conn)
    closed = [d for d in items if d["status"] == "cerrada"]
    open_items = [d for d in items if d["status"] != "cerrada"]
    return {
        "open": len(open_items),
        "by_priority": [{"key": k, "label": v,
                         "open": sum(d["priority"] == k for d in open_items),
                         "overdue": sum(d["priority"] == k and d["overdue"] for d in open_items)}
                        for k, v in PRIORITIES.items()],
        "total": len(items),
        "pendiente": sum(d["status"] == "pendiente" for d in items),
        "en_curso": sum(d["status"] == "en_curso" for d in items),
        "cerrada": len(closed),
        "overdue": sum(d["overdue"] for d in items),
        "closed_on_time": sum(d["closed_on_time"] for d in closed),
        "upcoming": open_items[:5],
    }


def status_tag(summary_data: dict) -> tuple[str, str]:
    """Estado simple de la bitácora para la vista ejecutiva."""
    if summary_data["overdue"]:
        return "tag-red", "Atencion"
    if summary_data["open"]:
        return "tag-amber", "En curso"
    return "tag-green", "Al dia"
