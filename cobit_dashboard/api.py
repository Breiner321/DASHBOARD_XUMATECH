"""Blueprint de API JSON: ingestión desde n8n, alertas, simulador y decisiones."""
from datetime import datetime
from functools import wraps

from flask import Blueprint, current_app, jsonify, request

from .db import get_db
from .services import ai_governance, alerts, analytics, decisions

bp = Blueprint("api", __name__)


def require_api_key(view):
    """Si DASHBOARD_API_KEY está definida, exige el encabezado X-API-Key."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        expected = current_app.config.get("API_KEY")
        if expected and request.headers.get("X-API-Key") != expected:
            return jsonify(ok=False, error="API key inválida o ausente (encabezado X-API-Key)."), 401
        return view(*args, **kwargs)
    return wrapper


def _json_body():
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else None


@bp.get("/health")
def health():
    conn = get_db()
    counts = conn.execute(
        """SELECT (SELECT COUNT(*) FROM processes) AS processes,
                  (SELECT COUNT(*) FROM capability_measurements) AS measurements,
                  (SELECT COUNT(*) FROM ingestion_log) AS ingestions,
                  (SELECT COUNT(*) FROM ingestion_log WHERE alert_triggered = 1 AND acknowledged = 0) AS open_alerts
        """).fetchone()
    return jsonify(status="ok", time=datetime.now().isoformat(timespec="seconds"), **dict(counts))


@bp.post("/capability")
@require_api_key
def post_capability():
    body = _json_body()
    if body is None:
        return jsonify(ok=False, error="Se esperaba un cuerpo JSON (Content-Type: application/json)."), 400
    try:
        result = alerts.ingest(get_db(), body, current_app.config)
    except alerts.IngestionError as exc:
        return jsonify(ok=False, alert_triggered=False, error=str(exc)), 400
    return jsonify(result), 201


@bp.get("/alerts")
def get_alerts():
    only_open = request.args.get("status", "open") == "open"
    limit = min(int(request.args.get("limit", 100)), 500)
    items = alerts.list_alerts(get_db(), only_open=only_open, limit=limit)
    return jsonify(count=len(items), status="open" if only_open else "all", alerts=items)


@bp.post("/alerts/<int:alert_id>/ack")
@require_api_key
def ack_alert(alert_id):
    ok = alerts.acknowledge(get_db(), alert_id)
    return (jsonify(ok=True), 200) if ok else (jsonify(ok=False, error="Alerta no encontrada o ya atendida."), 404)


@bp.get("/processes")
def get_processes():
    snap = analytics.snapshot(get_db(), current_app.config)
    keys = ("code", "domain_code", "name_es", "importance", "performance_raw", "level", "level_source",
            "level_period", "target_level", "classification")
    return jsonify(processes=[{k: p[k] for k in keys} for p in snap["processes"]],
                   global_avg=snap["global_avg"], domains=snap["domains"])


@bp.get("/forecast/<code>")
def get_forecast(code):
    snap = analytics.snapshot(get_db(), current_app.config)
    code = code.upper()
    if code not in snap["by_code"]:
        return jsonify(ok=False, error="Objetivo inexistente."), 404
    horizon = max(1, min(int(request.args.get("horizon", 4)), current_app.config["FORECAST_MAX_HORIZON"]))
    series = snap["series"].get(code, [])
    return jsonify(code=code, history=series, forecast=analytics.linear_forecast(series, horizon))


@bp.post("/simulate")
def post_simulate():
    """Simulador "qué pasaría si". No escribe nada en la base de datos."""
    body = _json_body() or {}
    snap = analytics.snapshot(get_db(), current_app.config)
    code = str(body.get("process_code") or "").upper()
    if code not in snap["by_code"]:
        return jsonify(ok=False, error="Seleccione un objetivo COBIT válido."), 400
    try:
        level = float(body.get("level"))
        horizon = int(body.get("horizon", 4))
    except (TypeError, ValueError):
        return jsonify(ok=False, error="level debe ser numérico (0 a 5)."), 400
    if not 0 <= level <= 5:
        return jsonify(ok=False, error="level debe estar entre 0 y 5."), 400
    horizon = max(1, min(horizon, current_app.config["FORECAST_MAX_HORIZON"]))
    return jsonify(ok=True, **analytics.simulate(snap, code, level, horizon, current_app.config))


@bp.get("/decisions")
def get_decisions():
    filters = {k: request.args.get(k) for k in ("status", "priority", "process_code", "domain", "owner", "overdue")}
    return jsonify(decisions=decisions.list_decisions(get_db(), filters))


@bp.post("/decisions")
@require_api_key
def post_decision():
    body = _json_body()
    if body is None:
        return jsonify(ok=False, error="Se esperaba un cuerpo JSON."), 400
    try:
        decision_id = decisions.create(get_db(), body)
    except decisions.DecisionError as exc:
        return jsonify(ok=False, errors=exc.errors), 400
    return jsonify(ok=True, id=decision_id), 201


@bp.get("/ai-governance")
def get_ai_governance():
    conn = get_db()
    items = ai_governance.categories(conn)
    summary = ai_governance.summary(items)
    summary["semaphore"] = summary.pop("sem")[1]
    for i in items:
        i["semaphore"] = i.pop("sem")[1]
    return jsonify(categories=items, summary=summary, models=ai_governance.models(conn),
                   open_alerts=ai_governance.list_alerts(conn, only_open=True), illustrative=True)


@bp.post("/ai-governance")
@require_api_key
def post_ai_governance():
    """Registra una medición de madurez de IA (0 a 4). Las alertas salen de ai_governance_log."""
    body = _json_body()
    if body is None:
        return jsonify(ok=False, error="Se esperaba un cuerpo JSON (Content-Type: application/json)."), 400
    if str(body.get("source") or "").lower() == "seed":
        return jsonify(ok=False, error="source 'seed' está reservado para la línea base."), 400
    try:
        result = ai_governance.insert_ai_governance_snapshot(get_db(), body)
    except ai_governance.AIGovernanceError as exc:
        return jsonify(ok=False, alert_triggered=False, error=str(exc)), 400
    return jsonify(result), 201
