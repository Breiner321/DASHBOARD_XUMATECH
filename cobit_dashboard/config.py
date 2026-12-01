"""Configuración del dashboard. Los umbrales se pueden ajustar aquí o por variables de entorno."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _float(name: str, default: float) -> float:
    return float(os.environ.get(name, default))


class Config:
    DATABASE = os.environ.get("COBIT_DB_PATH", str(BASE_DIR / "data" / "cobit_xumatech.db"))
    # Si se define, /api/capability exige el encabezado X-API-Key con este valor.
    API_KEY = os.environ.get("DASHBOARD_API_KEY", "")
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "cambiar-en-produccion")
    JSON_SORT_KEYS = False

    # Reglas de alerta del pipeline de ingestión (se evalúan SOLO al recibir una medición).
    ALERT_HIGH_IMPORTANCE = int(os.environ.get("ALERT_HIGH_IMPORTANCE", 4))   # importancia >= este valor
    ALERT_LOW_LEVEL = _float("ALERT_LOW_LEVEL", 1.0)                          # nivel <= este valor
    ALERT_REGRESSION_DELTA = _float("ALERT_REGRESSION_DELTA", 1.0)            # caída >= este valor

    # Clasificación de objetivos críticos (vista del estado actual, no genera alertas).
    CRITICAL_IMPORTANCE = 5        # importancia máxima
    WATCH_IMPORTANCE = 4           # importancia alta
    LOW_CAPABILITY = 1.0           # nivel de capacidad <= 1 se considera bajo
    LOW_PERFORMANCE_RAW = 4        # desempeño original >= 4 (escala 1 bien - 5 mal) se considera bajo

    FORECAST_MAX_HORIZON = 4
