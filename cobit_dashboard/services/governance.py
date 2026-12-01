"""EIS, checklist de gobierno de datos y catálogo de KPIs."""
from __future__ import annotations

from datetime import date

from . import decisions

DG_STATUSES = {"cumple": "Cumple", "parcial": "Parcial", "no_cumple": "No cumple", "no_evaluado": "No evaluado"}
EIS_ANSWERS = {"Yes": "Sí", "Partial": "Parcial", "No": "No"}


def meta(conn) -> dict:
    return {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM meta")}


def seed_notes(conn) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT category, message FROM seed_notes ORDER BY id")]


# --------------------------------------------------------------------------- EIS

def eis(conn) -> dict:
    sections = [dict(r) for r in conn.execute("SELECT * FROM eis_sections ORDER BY number")]
    questions = [dict(r) for r in conn.execute("SELECT * FROM eis_questions ORDER BY section_number, id")]
    for s in sections:
        s["pct"] = round(100 * s["score"] / s["max_score"], 1) if s["max_score"] else 0
        s["questions"] = [q for q in questions if q["section_number"] == s["number"]]
        for q in s["questions"]:
            q["answer_label"] = EIS_ANSWERS.get(q["answer"], q["answer"])
        s["counts"] = {a: sum(q["answer"] == a for q in s["questions"]) for a in EIS_ANSWERS}
    total = sum(s["score"] for s in sections)
    maximum = sum(s["max_score"] for s in sections)
    m = meta(conn)
    return {
        "sections": sections,
        "total": total,
        "max": maximum,
        "pct": round(100 * total / maximum, 1) if maximum else 0,
        "assessed_level": m.get("eis_assessed_level"),
        "date": m.get("assessment_date"),
        "counts": {a: sum(s["counts"][a] for s in sections) for a in EIS_ANSWERS},
    }


# --------------------------------------------------------------------------- gobierno de datos

def dg_items(conn) -> list[dict]:
    items = [dict(r) for r in conn.execute("SELECT * FROM data_governance_items ORDER BY id")]
    for i in items:
        i["status_label"] = DG_STATUSES[i["status"]]
    return items


def dg_summary(items: list[dict]) -> dict:
    counts = {k: sum(i["status"] == k for i in items) for k in DG_STATUSES}
    total = len(items)
    coverage = round(100 * (counts["cumple"] + 0.5 * counts["parcial"]) / total, 1) if total else 0
    evaluated = total - counts["no_evaluado"]
    return {"counts": counts, "total": total, "coverage": coverage, "evaluated": evaluated,
            "evaluated_pct": round(100 * evaluated / total, 1) if total else 0}


def dg_update(conn, item_id: int, status: str, owner: str, evidence: str) -> bool:
    if status not in DG_STATUSES:
        raise ValueError("Estado inválido")
    cur = conn.execute(
        """UPDATE data_governance_items SET status = ?, owner = ?, evidence = ?, updated_at = datetime('now')
           WHERE id = ?""", (status, owner.strip()[:120] or None, evidence.strip()[:500] or None, item_id))
    conn.commit()
    return cur.rowcount == 1


# --------------------------------------------------------------------------- KPIs

def _metric_values(conn, snap: dict) -> dict:
    procs = snap["processes"]
    assessed = [p for p in procs if p["level"] is not None]
    n = len(procs) or 1
    eis_data = eis(conn)
    dg = dg_summary(dg_items(conn))
    dec = decisions.summary(conn)
    last_real = conn.execute(
        "SELECT MAX(measured_at) FROM capability_measurements WHERE source != 'synthetic_baseline'").fetchone()[0]
    days = (date.today() - date.fromisoformat(last_real[:10])).days if last_real else None
    return {
        "avg_capability": snap["global_avg"],
        "pct_level2": round(100 * sum(p["level"] >= 2 for p in assessed) / len(assessed), 1) if assessed else None,
        "critical_count": sum(p["classification"] == "critico" for p in procs),
        "eis_pct": eis_data["pct"],
        "pct_formal": round(100 * sum(p["formality"] == "Yes" for p in procs) / n, 1),
        "pct_audited": round(100 * sum(p["audited"] == "Yes" for p in procs) / n, 1),
        "pct_accountable": round(100 * sum((p["accountable"] or "?") != "?" for p in procs) / n, 1),
        "dg_coverage": dg["coverage"],
        "pct_on_time": round(100 * dec["closed_on_time"] / dec["cerrada"], 1) if dec["cerrada"] else None,
        "overdue_decisions": dec["overdue"],
        "unassessed_count": sum(p["level"] is None for p in procs),
        "open_alerts": conn.execute(
            "SELECT COUNT(*) FROM ingestion_log WHERE alert_triggered = 1 AND acknowledged = 0").fetchone()[0],
        "days_since_measurement": days,
    }


# KPIs de secciones que no se muestran en la web (EIS, decisiones y alertas de la automatización).
# Siguen en la base de datos; basta con quitarlos de este conjunto para volver a mostrarlos.
HIDDEN_KPI_METRICS = {"eis_pct", "pct_on_time", "overdue_decisions", "open_alerts"}


def kpis(conn, snap: dict) -> list[dict]:
    values = _metric_values(conn, snap)
    items = []
    for row in conn.execute("SELECT * FROM kpis ORDER BY code"):
        k = dict(row)
        if k["metric_key"] in HIDDEN_KPI_METRICS:
            continue
        k["value"] = values.get(k["metric_key"])
        if k["value"] is None:
            k["status"] = "sin_dato"
        elif (k["direction"] == "higher" and k["value"] >= k["target"]) or \
             (k["direction"] == "lower" and k["value"] <= k["target"]):
            k["status"] = "cumple"
        else:
            k["status"] = "no_cumple"
        items.append(k)
    return items


def kpi_update(conn, kpi_id: int, periodicity: str, owner: str, target: float) -> bool:
    cur = conn.execute("UPDATE kpis SET periodicity = ?, owner = ?, target = ?, is_assumption = 0 WHERE id = ?",
                       (periodicity.strip()[:40], owner.strip()[:120], float(target), kpi_id))
    conn.commit()
    return cur.rowcount == 1
