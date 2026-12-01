"""Filtros de Jinja2 para presentar números y etiquetas."""
from .analytics import SOURCE_LABELS

CLASSIFICATION_LABELS = {"critico": "Crítico", "atencion": "Atención"}
UNIT_SUFFIX = {"%": " %", "dias": " días", "n": "", "nivel": ""}


def num(value, digits: int = 2, empty: str = "Sin dato"):
    if value is None:
        return empty
    text = f"{value:.{digits}f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)
    return text


def register_filters(app):
    app.jinja_env.filters["num"] = num
    app.jinja_env.filters["source_label"] = lambda s: SOURCE_LABELS.get(s, s or "Sin dato")
    app.jinja_env.filters["class_label"] = lambda c: CLASSIFICATION_LABELS.get(c, "")
    app.jinja_env.filters["unit"] = lambda v, u: "Sin dato" if v is None else f"{num(v)}{UNIT_SUFFIX.get(u, '')}"
