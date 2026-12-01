"""Cálculos del dashboard: niveles vigentes, series históricas, regresión, críticos y simulación.

Las funciones reciben una conexión sqlite3 y la configuración como dict, sin depender
del contexto de Flask, para poder probarlas de forma aislada.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from data.periods import label_from_index

DOMAIN_ORDER = ["EDM", "APO", "BAI", "DSS", "MEA"]
SOURCE_LABELS = {
    "synthetic_baseline": "Sintético",
    "real_assessment": "Diagnóstico real",
    "n8n": "Inyectado (n8n)",
    "api": "Inyectado (API)",
    "manual": "Registro manual",
}


def semaphore(value, warn: float, good: float, scale: float | None = None) -> tuple[str, str]:
    """Semáforo de la vista ejecutiva: (clase CSS, etiqueta).

    value < warn -> rojo "Critico"; value < good -> ámbar "En progreso"; si no, verde "Adecuado".
    Con `scale`, el valor se expresa primero como porcentaje de esa escala (p. ej. un nivel 0 a 4
    con scale=4) y warn/good se leen como porcentajes.
    """
    if value is None:
        return "tag-gray", "Sin dato"
    if scale:
        value = 100 * value / scale
    if value < warn:
        return "tag-red", "Critico"
    if value < good:
        return "tag-amber", "En progreso"
    return "tag-green", "Adecuado"


# --------------------------------------------------------------------------- lectura

def load_processes(conn) -> list[dict]:
    rows = conn.execute(
        """SELECT p.*, d.name AS domain_name, d.area AS domain_area
           FROM processes p JOIN domains d ON d.code = p.domain_code
           ORDER BY d.sort, p.code""").fetchall()
    processes = []
    for row in rows:
        item = dict(row)
        # Desempeño en escala "más alto es mejor" (supuesto documentado en seed_notes).
        item["performance"] = 6 - item["performance_raw"] if item["performance_raw"] else None
        processes.append(item)
    return processes


def load_series(conn) -> dict[str, list[dict]]:
    """Serie por objetivo: un punto por periodo (si hay varias mediciones, gana la última por id)."""
    rows = conn.execute(
        """SELECT process_code, period_index, period_label, level, source, measured_at, id
           FROM capability_measurements ORDER BY process_code, period_index, id""").fetchall()
    series: dict[str, dict[int, dict]] = defaultdict(dict)
    for row in rows:
        series[row["process_code"]][row["period_index"]] = {
            "period_index": row["period_index"], "period_label": row["period_label"],
            "level": row["level"], "source": row["source"], "measured_at": row["measured_at"],
        }
    return {code: [points[i] for i in sorted(points)] for code, points in series.items()}


# --------------------------------------------------------------------------- regresión

def linear_forecast(points: list[dict], horizon: int) -> dict:
    """Regresión lineal simple (numpy.polyfit grado 1) proyectada `horizon` periodos, acotada a [0, 5]."""
    if not points:
        return {"slope": None, "intercept": None, "points": [], "method": "sin datos"}
    xs = np.array([p["period_index"] for p in points], dtype=float)
    ys = np.array([p["level"] for p in points], dtype=float)
    last = int(xs[-1])
    if len(points) < 2:
        slope, intercept, method = 0.0, float(ys[-1]), "un solo punto: proyección plana"
    else:
        slope, intercept = (float(v) for v in np.polyfit(xs, ys, 1))
        method = "regresión lineal (numpy.polyfit, grado 1)"
    projected = []
    for step in range(1, horizon + 1):
        x = last + step
        projected.append({"period_index": x, "period_label": label_from_index(x),
                          "level": round(float(np.clip(slope * x + intercept, 0, 5)), 2)})
    return {"slope": round(slope, 3), "intercept": intercept, "points": projected, "method": method}


def aggregate_history(series: dict[str, list[dict]], codes: list[str] | None = None) -> list[dict]:
    """Promedio por periodo arrastrando el último valor conocido de cada objetivo."""
    codes = [c for c in (codes if codes is not None else series) if series.get(c)]
    if not codes:
        return []
    start = min(series[c][0]["period_index"] for c in codes)
    end = max(series[c][-1]["period_index"] for c in codes)
    history = []
    for index in range(start, end + 1):
        values, synthetic = [], 0
        for code in codes:
            known = [p for p in series[code] if p["period_index"] <= index]
            if known:
                values.append(known[-1]["level"])
                synthetic += known[-1]["source"] == "synthetic_baseline"
        if values:
            history.append({
                "period_index": index, "period_label": label_from_index(index),
                "level": round(sum(values) / len(values), 3),
                "synthetic_share": round(synthetic / len(values), 3),
                "source": "synthetic_baseline" if synthetic == len(values) else "mixed" if synthetic else "real",
            })
    return history


# --------------------------------------------------------------------------- clasificación

def classify(process: dict, level: float | None, cfg: dict) -> str | None:
    """critico: importancia máxima + (nivel bajo o desempeño bajo); atencion: importancia alta + lo mismo."""
    importance = process.get("importance") or 0
    weak = (level is not None and level <= cfg["LOW_CAPABILITY"]) or \
           (process.get("performance_raw") or 0) >= cfg["LOW_PERFORMANCE_RAW"]
    if not weak:
        return None
    if importance >= cfg["CRITICAL_IMPORTANCE"]:
        return "critico"
    if importance >= cfg["WATCH_IMPORTANCE"]:
        return "atencion"
    return None


def priority_score(process: dict, level: float | None) -> float:
    """Orden de prioridad: importancia x brecha contra la meta, más el desempeño percibido bajo."""
    gap = max(0.0, process["target_level"] - (level if level is not None else 0.0))
    return round((process["importance"] or 0) * gap + ((process["performance_raw"] or 3) - 3), 2)


def average(values) -> float | None:
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 3) if values else None


# --------------------------------------------------------------------------- snapshot

def snapshot(conn, cfg: dict) -> dict:
    """Estado completo del tablero en una sola pasada por la base de datos."""
    processes = load_processes(conn)
    series = load_series(conn)
    for p in processes:
        points = series.get(p["code"], [])
        last = points[-1] if points else None
        p["level"] = last["level"] if last else None
        p["level_source"] = last["source"] if last else None
        p["level_period"] = last["period_label"] if last else None
        p["gap"] = round(p["target_level"] - p["level"], 2) if p["level"] is not None else None
        p["classification"] = classify(p, p["level"], cfg)
        p["priority"] = priority_score(p, p["level"])
        p["has_synthetic"] = any(pt["source"] == "synthetic_baseline" for pt in points)
    by_code = {p["code"]: p for p in processes}
    return {
        "processes": processes,
        "by_code": by_code,
        "series": series,
        "domains": domain_summary(conn, processes),
        "global_avg": average(p["level"] for p in processes),
    }


def domain_summary(conn, processes: list[dict]) -> list[dict]:
    domains = conn.execute("SELECT code, name, area FROM domains ORDER BY sort").fetchall()
    summary = []
    for d in domains:
        items = [p for p in processes if p["domain_code"] == d["code"]]
        summary.append({
            "code": d["code"], "name": d["name"], "area": d["area"],
            "avg": average(p["level"] for p in items),
            "target_avg": average(p["target_level"] for p in items),
            "importance_avg": average(p["importance"] for p in items),
            "assessed": sum(1 for p in items if p["level"] is not None),
            "total": len(items),
        })
    return summary


def critical_list(snap: dict) -> list[dict]:
    items = [p for p in snap["processes"] if p["classification"]]
    return sorted(items, key=lambda p: (p["classification"] != "critico", -p["priority"], p["code"]))


# --------------------------------------------------------------------------- simulación

def simulate(snap: dict, code: str, hypothetical: float, horizon: int, cfg: dict) -> dict:
    """Escenario "qué pasaría si": reemplaza el nivel vigente del objetivo por `hypothetical`.

    No escribe en la base de datos. Compara contra el escenario base.
    """
    process = snap["by_code"][code]
    base_levels = {p["code"]: p["level"] for p in snap["processes"]}
    scen_levels = dict(base_levels, **{code: hypothetical})
    domain_codes = [p["code"] for p in snap["processes"] if p["domain_code"] == process["domain_code"]]

    base_series = snap["series"].get(code, [])
    if base_series:
        scen_series = base_series[:-1] + [dict(base_series[-1], level=hypothetical, source="escenario")]
    else:  # objetivo sin diagnóstico: el escenario parte de un único punto en el periodo vigente
        current = max((s[-1]["period_index"] for s in snap["series"].values() if s), default=0)
        scen_series = [{"period_index": current, "period_label": label_from_index(current),
                        "level": hypothetical, "source": "escenario"}]

    scen_all_series = dict(snap["series"], **{code: scen_series})
    base_global = aggregate_history(snap["series"])
    scen_global = aggregate_history(scen_all_series)

    def block(levels, proc_series, global_hist):
        return {
            "process_level": levels[code],
            "domain_avg": average(levels[c] for c in domain_codes),
            "global_avg": average(levels.values()),
            "classification": classify(process, levels[code], cfg),
            "gap_to_target": round(process["target_level"] - levels[code], 2) if levels[code] is not None else None,
            "process_forecast": linear_forecast(proc_series, horizon)["points"],
            "global_forecast": linear_forecast(global_hist, horizon)["points"],
        }

    base = block(base_levels, base_series, base_global)
    scenario = block(scen_levels, scen_series, scen_global)

    def delta(key):
        a, b = base[key], scenario[key]
        return round(b - a, 3) if a is not None and b is not None else None

    return {
        "process": {"code": code, "name": process["name_es"], "domain": process["domain_code"],
                    "domain_name": process["domain_name"], "importance": process["importance"],
                    "target_level": process["target_level"], "assessed": bool(process["assessed"])},
        "hypothetical_level": hypothetical,
        "horizon": horizon,
        "base": base,
        "scenario": scenario,
        "delta": {"domain_avg": delta("domain_avg"), "global_avg": delta("global_avg"),
                  "process_level": delta("process_level")},
        "history": [{"period_label": p["period_label"], "level": p["level"], "source": p["source"]} for p in base_series],
        "persisted": False,
    }
