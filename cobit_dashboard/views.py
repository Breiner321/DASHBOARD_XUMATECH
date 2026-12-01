"""Blueprint de vistas HTML (Jinja2)."""
from urllib.parse import urlparse

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

from . import VISTAS
from .db import get_db
from .services import ai_governance, alerts, analytics, governance

bp = Blueprint("views", __name__)


def _snap():
    return analytics.snapshot(get_db(), current_app.config)


def _horizon(default=4):
    try:
        value = int(request.args.get("horizonte", default))
    except ValueError:
        value = default
    return max(1, min(value, current_app.config["FORECAST_MAX_HORIZON"]))


# --------------------------------------------------------------------------- vista ejecutiva / analista

@bp.get("/vista/<modo>")
def set_vista(modo):
    if modo not in VISTAS:
        abort(404)
    target = request.referrer
    # Solo se vuelve a una página de este mismo sitio; si no, al inicio.
    if not target or urlparse(target).netloc not in ("", request.host):
        target = url_for("views.index")
    response = redirect(target)
    response.set_cookie("vista", modo, max_age=365 * 24 * 3600, samesite="Lax")
    return response


# --------------------------------------------------------------------------- vista unificada CIO/CTO (inicio)

def _combined_critical(snap, dg_items_, ai_items):
    """Lista única de pendientes críticos de los tres pilares, ordenada por severidad."""
    rows = []
    for p in analytics.critical_list(snap):
        level = f"{p['level']:g}" if p["level"] is not None else "sin diagnóstico"
        rows.append({"pillar": "TI", "code": p["code"], "name": p["name_es"],
                     "severity": 0 if p["classification"] == "critico" else 1, "badge": p["classification"],
                     "detail": f"Importancia {p['importance']}, nivel {level}, "
                               f"desempeño {p['performance_raw']} (1 bien, 5 mal)",
                     "url": url_for("views.process_detail", code=p["code"])})
    for i in dg_items_:
        if i["status"] == "no_cumple":
            rows.append({"pillar": "Datos", "code": i["cobit_ref"], "name": i["control"], "severity": 0,
                         "badge": "critico", "detail": f"{i['area']}: control en estado No cumple",
                         "url": url_for("views.data_governance") + f"#control-{i['id']}"})
    for c in ai_items:
        if c["sem"][0] == "tag-red":
            rows.append({"pillar": "IA", "code": c["code"], "name": c["name"],
                         "severity": 0 if (c["level"] or 0) == 0 else 1,
                         "badge": "critico" if (c["level"] or 0) == 0 else "atencion",
                         "detail": f"Madurez {c['level']} de 4 ({c['level_label']}); dato ilustrativo",
                         "url": url_for("views.ai_governance_page") + f"#cat-{c['code']}"})
    return sorted(rows, key=lambda r: r["severity"])


@bp.get("/")
def index():
    """Inicio = vista unificada CIO/CTO con los pilares TI, Datos e IA."""
    conn = get_db()
    snap = _snap()
    eis = governance.eis(conn)
    dg_list = governance.dg_items(conn)
    dg = governance.dg_summary(dg_list)
    ai_items = ai_governance.categories(conn)
    ai = ai_governance.summary(ai_items)
    ai_models = ai_governance.models(conn)
    combined = _combined_critical(snap, dg_list, ai_items)
    no_cumple = dg["counts"]["no_cumple"]
    high_risk = sum(m["risk"] == "alto" and m["status"] == "produccion" for m in ai_models)
    pillars = [
        {"name": "TI", "title": "Gobierno de TI (COBIT 2019)",
         "kpi_label": "Madurez global de capacidad (0 a 5)", "kpi": snap["global_avg"],
         "unit": "", "sem": analytics.semaphore(snap["global_avg"], 2, 3.5),
         "sub": f"{sum(p['level'] is not None for p in snap['processes'])} de {len(snap['processes'])} objetivos medidos",
         "second_label": "Autoevaluación EIS", "second": f"{eis['total']}/{eis['max']} = {eis['pct']:g} %",
         "second_sem": analytics.semaphore(eis["pct"], 50, 75), "url": url_for("views.it_panel")},
        {"name": "Datos", "title": "Gobierno de Datos (APO14)",
         "kpi_label": "Cobertura del checklist de datos", "kpi": dg["coverage"], "unit": " %",
         "sem": analytics.semaphore(dg["coverage"], 50, 75),
         "sub": f"{dg['evaluated']} de {dg['total']} controles evaluados",
         "second_label": "Controles que no cumplen", "second": str(no_cumple),
         "second_sem": ("tag-red", "Atencion") if no_cumple else ("tag-green", "Sin brechas"),
         "url": url_for("views.data_governance")},
        {"name": "IA", "title": "Gobierno de IA",
         "kpi_label": "Madurez promedio de IA (0 a 4)", "kpi": ai["avg"], "unit": "",
         "sem": ai["sem"],
         "sub": f"{ai['red']} de {ai['total']} categorías en rojo · datos ilustrativos",
         "second_label": "Modelos de alto riesgo en producción", "second": str(high_risk),
         "second_sem": ("tag-amber", "Revisar") if high_risk else ("tag-green", "Ninguno"),
         "url": url_for("views.ai_governance_page")},
    ]
    return render_template(
        "cio_cto.html", pillars=pillars, combined=combined, snap=snap, eis=eis, dg=dg, ai=ai, ai_items=ai_items,
        ai_models=ai_models, meta=governance.meta(conn),
        ti_alerts=alerts.list_alerts(conn, only_open=True, limit=10),
        ai_alerts=ai_governance.list_alerts(conn, only_open=True, limit=10),
        counts={k: sum(r["pillar"] == k for r in combined) for k in ("TI", "Datos", "IA")})


# --------------------------------------------------------------------------- panel de TI (antes inicio)

@bp.get("/panel-ti")
def it_panel():
    conn = get_db()
    snap = _snap()
    criticals = analytics.critical_list(snap)
    dg = governance.dg_summary(governance.dg_items(conn))
    global_hist = analytics.aggregate_history(snap["series"])
    global_forecast = analytics.linear_forecast(global_hist, 4)
    projected = global_forecast["points"][-1]["level"] if global_forecast["points"] else None
    critical_count = sum(p["classification"] == "critico" for p in criticals)
    return render_template(
        "index.html",
        snap=snap,
        meta=governance.meta(conn),
        criticals=criticals,
        critical_count=critical_count,
        watch_count=sum(p["classification"] == "atencion" for p in criticals),
        dg=dg,
        global_hist=global_hist,
        global_forecast=global_forecast,
        projected=projected,
        sem_global=analytics.semaphore(snap["global_avg"], 2, 3.5),
        sem_projected=analytics.semaphore(projected, 2, 3.5),
        sem_dg=analytics.semaphore(dg["coverage"], 50, 75),
        sem_critical=("tag-red", "Atencion") if critical_count else ("tag-green", "Sin criticos"),
    )


# --------------------------------------------------------------------------- gobierno de TI

@bp.get("/gobierno-ti")
def it_governance():
    conn = get_db()
    snap = _snap()
    domain = request.args.get("dominio", "").upper()
    processes = [p for p in snap["processes"] if not domain or p["domain_code"] == domain]
    return render_template("it_governance.html", snap=snap, processes=processes, domain=domain,
                           notes=governance.seed_notes(conn), meta=governance.meta(conn))


@bp.get("/proceso/<code>")
def process_detail(code):
    snap = _snap()
    process = snap["by_code"].get(code.upper())
    if process is None:
        abort(404)
    series = snap["series"].get(process["code"], [])
    horizon = _horizon()
    return render_template("process_detail.html", p=process, series=series, horizon=horizon,
                           forecast=analytics.linear_forecast(series, horizon))


# --------------------------------------------------------------------------- predicción

@bp.get("/prediccion")
def prediction():
    snap = _snap()
    horizon = _horizon()
    selected = request.args.get("proceso", "GLOBAL").upper()
    domain_codes = {d["code"] for d in snap["domains"]}
    if selected == "GLOBAL":
        series = analytics.aggregate_history(snap["series"])
        title = "Promedio global de capacidad"
    elif selected in domain_codes:
        codes = [p["code"] for p in snap["processes"] if p["domain_code"] == selected]
        series = analytics.aggregate_history(snap["series"], codes)
        title = f"Promedio del dominio {selected}"
    elif selected in snap["by_code"]:
        series = snap["series"].get(selected, [])
        title = f"{selected} {snap['by_code'][selected]['name_es']}"
    else:
        abort(404)
    table = []
    for p in snap["processes"]:
        pts = snap["series"].get(p["code"], [])
        fc = analytics.linear_forecast(pts, horizon)
        table.append({"p": p, "slope": fc["slope"], "next": fc["points"][0]["level"] if fc["points"] else None,
                      "last": fc["points"][-1]["level"] if fc["points"] else None,
                      "synthetic": sum(pt["source"] == "synthetic_baseline" for pt in pts), "total": len(pts)})
    return render_template("prediction.html", snap=snap, selected=selected, title=title, series=series,
                           forecast=analytics.linear_forecast(series, horizon), horizon=horizon, table=table,
                           meta=governance.meta(get_db()))


# --------------------------------------------------------------------------- objetivos críticos

@bp.get("/criticos")
def critical():
    snap = _snap()
    return render_template("critical.html", snap=snap, criticals=analytics.critical_list(snap),
                           cfg=current_app.config)


# --------------------------------------------------------------------------- simulador

@bp.get("/simulador")
def simulator():
    snap = _snap()
    selected = request.args.get("proceso", "").upper()
    if selected not in snap["by_code"]:
        crit = analytics.critical_list(snap)
        selected = crit[0]["code"] if crit else snap["processes"][0]["code"]
    return render_template("simulator.html", snap=snap, selected=selected,
                           level=request.args.get("nivel", ""), horizon=_horizon())


# --------------------------------------------------------------------------- gobierno de datos

@bp.get("/gobierno-datos")
def data_governance():
    conn = get_db()
    snap = _snap()
    items = governance.dg_items(conn)
    return render_template("data_governance.html", items=items, summary=governance.dg_summary(items),
                           apo14=snap["by_code"]["APO14"], statuses=governance.DG_STATUSES,
                           related=[snap["by_code"][c] for c in ("APO14", "APO13", "DSS05", "DSS04", "MEA03", "MEA04")])


@bp.post("/gobierno-datos/<int:item_id>")
def data_governance_update(item_id):
    try:
        ok = governance.dg_update(get_db(), item_id, request.form.get("status", ""),
                                  request.form.get("owner", ""), request.form.get("evidence", ""))
    except ValueError:
        ok = False
    flash("Control actualizado." if ok else "No se pudo actualizar el control.", "ok" if ok else "error")
    return redirect(url_for("views.data_governance") + f"#control-{item_id}")


# --------------------------------------------------------------------------- KPIs

@bp.get("/kpis")
def kpi_catalog():
    conn = get_db()
    return render_template("kpis.html", kpis=governance.kpis(conn, _snap()))


@bp.post("/kpis/<int:kpi_id>")
def kpi_update(kpi_id):
    try:
        ok = governance.kpi_update(get_db(), kpi_id, request.form.get("periodicity", ""),
                                   request.form.get("owner", ""), float(request.form.get("target", "")))
    except ValueError:
        ok = False
    flash("KPI actualizado." if ok else "Revise los datos del KPI.", "ok" if ok else "error")
    return redirect(url_for("views.kpi_catalog"))


# --------------------------------------------------------------------------- gobierno de IA

@bp.get("/gobierno-ia")
def ai_governance_page():
    conn = get_db()
    items = ai_governance.categories(conn)
    return render_template("ai_governance.html", items=items, summary=ai_governance.summary(items),
                           models=ai_governance.models(conn), levels=ai_governance.LEVEL_LABELS,
                           alerts=ai_governance.list_alerts(conn, only_open=False, limit=20),
                           log=ai_governance.list_log(conn, limit=15))


@bp.app_errorhandler(404)
def not_found(_exc):
    return render_template("error.html", message="La página solicitada no existe."), 404
