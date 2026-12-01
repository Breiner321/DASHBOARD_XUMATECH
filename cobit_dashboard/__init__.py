"""Dashboard estratégico de Gobierno de TI, Datos e IA (COBIT 2019) - XUMA-TECH."""
from datetime import date

from flask import Flask, request, url_for

from . import db
from .config import Config

VISTAS = ("ejecutivo", "analista")
DEFAULT_VISTA = "ejecutivo"

# (endpoint, etiqueta, endpoints que marcan el ítem como activo)
NAV_EJECUTIVO = [
    ("views.index", "Vista CIO/CTO", ()),
    ("views.it_panel", "Panel de TI", ()),
    ("views.critical", "Objetivos Criticos", ()),
    ("views.ai_governance_page", "Gobierno de IA", ()),
    ("views.simulator", "Simulador", ()),
]
NAV_ANALISTA = [
    ("views.index", "Vista CIO/CTO", ()),
    ("views.it_panel", "Panel de TI", ()),
    ("views.it_governance", "Gobierno de TI", ("views.process_detail",)),
    ("views.prediction", "Prediccion de Tendencias", ()),
    ("views.critical", "Objetivos Criticos", ()),
    ("views.data_governance", "Gobierno de Datos", ()),
    ("views.ai_governance_page", "Gobierno de IA", ()),
    ("views.simulator", "Simulador", ()),
    ("views.kpi_catalog", "KPIs", ()),
]


def current_vista() -> str:
    value = request.cookies.get("vista", DEFAULT_VISTA)
    return value if value in VISTAS else DEFAULT_VISTA


def build_nav_items(vista: str) -> list[dict]:
    items = NAV_ANALISTA if vista == "analista" else NAV_EJECUTIVO
    endpoint = request.endpoint or ""
    return [{"url": url_for(ep), "label": label, "active": endpoint == ep or endpoint in extra}
            for ep, label, extra in items]


def create_app(config_overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)

    db.init_app(app)

    from .api import bp as api_bp
    from .views import bp as views_bp

    app.register_blueprint(views_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    from .services.formatting import register_filters
    register_filters(app)

    @app.context_processor
    def inject_globals():
        vista = current_vista()
        return {"today": date.today().isoformat(), "vista": vista, "nav_items": build_nav_items(vista)}

    return app
