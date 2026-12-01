"""Pipeline de ingestión de mediciones y reglas de alerta.

Diseño: una alerta es un EVENTO que dispara una medición entrante (vía n8n o API) y
queda registrado en ingestion_log. No se recalculan alertas sobre el estado actual:
esa vista ("todo lo que está mal ahora") la cubre la sección de objetivos críticos.

Reglas (configurables en config.py):
  zona_critica: importancia >= ALERT_HIGH_IMPORTANCE y el nuevo nivel <= ALERT_LOW_LEVEL,
                cuando la medición anterior estaba por encima del umbral (o no existía).
                Reportar de nuevo un nivel que ya era bajo no es un evento nuevo.
  regresion:    el nuevo nivel cae ALERT_REGRESSION_DELTA o más frente a la medición anterior.
Una medición que cumple varias reglas genera UNA sola alerta con todas las reglas.
"""
from __future__ import annotations

import json
from datetime import date, datetime

from data.periods import index_from_date, index_from_label, label_from_index

VALID_SOURCES = {"n8n", "api", "manual"}  # manual = formulario /inyectar-datos
RULE_LABELS = {
    "zona_critica": "Entra en zona crítica (importancia alta con nivel bajo)",
    "regresion": "Regresión significativa frente a la medición anterior",
}


class IngestionError(ValueError):
    pass


def _parse_payload(conn, payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise IngestionError("El cuerpo debe ser un objeto JSON.")
    code = str(payload.get("process_code") or payload.get("proceso") or "").strip().upper()
    if not code:
        raise IngestionError("Falta process_code (p. ej. 'APO14').")
    process = conn.execute("SELECT code, name_es, importance FROM processes WHERE code = ?", (code,)).fetchone()
    if process is None:
        raise IngestionError(f"El objetivo {code} no existe en el catálogo COBIT 2019.")
    try:
        level = float(payload.get("level", payload.get("nivel")))
    except (TypeError, ValueError):
        raise IngestionError("level debe ser un número entre 0 y 5.") from None
    if not 0 <= level <= 5:
        raise IngestionError("level debe estar entre 0 y 5.")
    source = str(payload.get("source") or "api").strip().lower()
    if source not in VALID_SOURCES:
        raise IngestionError(f"source debe ser uno de: {', '.join(sorted(VALID_SOURCES))}.")

    measured = payload.get("measured_at")
    try:
        measured_date = datetime.fromisoformat(str(measured)).date() if measured else date.today()
    except ValueError:
        raise IngestionError("measured_at debe tener formato ISO (AAAA-MM-DD).") from None
    try:
        period_index = index_from_label(payload["period"]) if payload.get("period") else index_from_date(measured_date)
    except ValueError as exc:
        raise IngestionError(str(exc)) from None
    return {"process": process, "code": code, "level": round(level, 2), "source": source,
            "measured_at": measured_date.isoformat(), "period_index": period_index,
            "period_label": label_from_index(period_index), "note": str(payload.get("note") or "")[:500]}


def evaluate_rules(importance: int | None, level: float, previous: float | None, cfg: dict) -> list[str]:
    rules = []
    low = cfg["ALERT_LOW_LEVEL"]
    if (importance or 0) >= cfg["ALERT_HIGH_IMPORTANCE"] and level <= low and (previous is None or previous > low):
        rules.append("zona_critica")
    if previous is not None and previous - level >= cfg["ALERT_REGRESSION_DELTA"]:
        rules.append("regresion")
    return rules


def ingest(conn, payload: dict, cfg: dict) -> dict:
    data = _parse_payload(conn, payload)
    previous_row = conn.execute(
        """SELECT level FROM capability_measurements WHERE process_code = ?
           ORDER BY period_index DESC, id DESC LIMIT 1""", (data["code"],)).fetchone()
    previous = previous_row["level"] if previous_row else None

    cur = conn.execute(
        """INSERT INTO capability_measurements (process_code, period_label, period_index, measured_at, level, source, note)
           VALUES (?,?,?,?,?,?,?)""",
        (data["code"], data["period_label"], data["period_index"], data["measured_at"], data["level"],
         data["source"], data["note"] or f"Medición inyectada vía {data['source']}"))
    measurement_id = cur.lastrowid

    importance = data["process"]["importance"]
    rules = evaluate_rules(importance, data["level"], previous, cfg)
    alert = None
    if rules:
        severity = "alta" if len(rules) > 1 or (importance or 0) >= 5 else "media"
        prev_txt = f"{previous:g}" if previous is not None else "sin medición previa"
        message = (f"{data['code']} {data['process']['name_es']}: nivel {data['level']:g} "
                   f"(anterior {prev_txt}, importancia {importance}). "
                   + "; ".join(RULE_LABELS[r] for r in rules) + ".")
        alert = {"rules": rules, "severity": severity, "message": message}

    log = conn.execute(
        """INSERT INTO ingestion_log (process_code, level, previous_level, period_label, source, measurement_id,
               alert_triggered, alert_rules, alert_message, severity, payload)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (data["code"], data["level"], previous, data["period_label"], data["source"], measurement_id,
         1 if alert else 0, ",".join(rules) or None, alert["message"] if alert else None,
         alert["severity"] if alert else None, json.dumps(payload, ensure_ascii=False)))
    conn.commit()

    if alert:
        alert["id"] = log.lastrowid
        alert["process_code"] = data["code"]
    return {
        "ok": True,
        "ingestion_id": log.lastrowid,
        "measurement_id": measurement_id,
        "process_code": data["code"],
        "process_name": data["process"]["name_es"],
        "level": data["level"],
        "previous_level": previous,
        "period": data["period_label"],
        "source": data["source"],
        "alert_triggered": bool(alert),
        "alert": alert,
    }


def list_alerts(conn, only_open: bool = False, limit: int = 200) -> list[dict]:
    sql = """SELECT l.*, p.name_es, p.importance FROM ingestion_log l JOIN processes p ON p.code = l.process_code
             WHERE l.alert_triggered = 1"""
    if only_open:
        sql += " AND l.acknowledged = 0"
    sql += " ORDER BY l.id DESC LIMIT ?"
    alerts = []
    for row in conn.execute(sql, (limit,)).fetchall():
        item = dict(row)
        item["rules"] = (item.pop("alert_rules") or "").split(",") if item.get("alert_rules") else []
        item["rule_labels"] = [RULE_LABELS.get(r, r) for r in item["rules"]]
        item.pop("payload", None)
        alerts.append(item)
    return alerts


def list_ingestions(conn, limit: int = 100) -> list[dict]:
    return [dict(r) for r in conn.execute(
        """SELECT l.id, l.received_at, l.process_code, p.name_es, l.level, l.previous_level, l.period_label,
                  l.source, l.alert_triggered FROM ingestion_log l JOIN processes p ON p.code = l.process_code
           ORDER BY l.id DESC LIMIT ?""", (limit,)).fetchall()]


def acknowledge(conn, alert_id: int) -> bool:
    cur = conn.execute(
        """UPDATE ingestion_log SET acknowledged = 1, acknowledged_at = datetime('now')
           WHERE id = ? AND alert_triggered = 1 AND acknowledged = 0""", (alert_id,))
    conn.commit()
    return cur.rowcount == 1
