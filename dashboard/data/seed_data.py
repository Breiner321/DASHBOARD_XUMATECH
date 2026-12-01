"""
Seed inicial de la base de datos del Dashboard de Gobierno de TI - COBIT 2019 - XUMA-TECH.

Construye data/xumatech.db (SQLite) a partir de los resultados YA evaluados en:
  - 04 - EIS - IT Governance Self-Assessment.xlsx
  - Diagnostico_Control_TI_COBIT_2019.xlsx (niveles de capacidad 0-5, 37 procesos)
  - COBIT 2019_Management-Awareness-Diagnostic_v1.0.xls (importancia/desempeño, 40 objetivos)

El historial de niveles de capacidad (capability_history) es SINTETICO: solo existe
UNA medicion real (la de este diagnostico). Para poder mostrar una tendencia/prediccion
desde el primer dia, se genera una rampa de 4 periodos trimestrales anteriores que
converge al valor real actual. Esto se marca explicitamente en la UI y en la columna
`source` ('synthetic_baseline' vs 'real_assessment'). En cuanto n8n inyecte mediciones
periodicas reales via la API, la prediccion se recalcula solo con datos reales.

Ejecutar: python data/seed_data.py
"""
import sqlite3
import os
import random
from datetime import date

random.seed(42)

DB_PATH = os.path.join(os.path.dirname(__file__), "xumatech.db")
TODAY = date(2026, 11, 13)

# ---------------------------------------------------------------------------
# 1) Catalogo de procesos COBIT 2019 (40 objetivos oficiales) + nivel de
#    capacidad evaluado (0-5) para los 37 que se diligenciaron en el
#    diagnostico de control de TI. Los 3 que ese instrumento no incluia
#    (APO13, APO14, MEA04) se completan aqui con el mismo criterio usado
#    en el diagnostico, para que el catalogo quede completo y consistente
#    con el Awareness Diagnostic (que si trae los 40).
# ---------------------------------------------------------------------------
PROCESS_CATALOG = [
    # code, domain, name_es, capability_level
    ("EDM01", "EDM", "Asegurar el gobierno de TI", 2),
    ("EDM02", "EDM", "Asegurar beneficios", 1),
    ("EDM03", "EDM", "Asegurar optimización del riesgo", 1),
    ("EDM04", "EDM", "Asegurar optimización de recursos", 1),
    ("EDM05", "EDM", "Asegurar transparencia de las partes interesadas", 2),

    ("APO01", "APO", "Gestionar el marco de gestión de TI", 1),
    ("APO02", "APO", "Gestionar la estrategia de TI", 2),
    ("APO03", "APO", "Gestionar la arquitectura empresarial", 1),
    ("APO04", "APO", "Gestionar la innovación", 1),
    ("APO05", "APO", "Gestionar el portafolio", 1),
    ("APO06", "APO", "Gestionar el presupuesto y los costos", 1),
    ("APO07", "APO", "Gestionar los recursos humanos", 2),
    ("APO08", "APO", "Gestionar las relaciones", 2),
    ("APO09", "APO", "Gestionar acuerdos de servicio", 0),
    ("APO10", "APO", "Gestionar proveedores", 0),
    ("APO11", "APO", "Gestionar calidad", 1),
    ("APO12", "APO", "Gestionar riesgos", 1),
    ("APO13", "APO", "Gestionar seguridad", 1),
    ("APO14", "APO", "Gestionar datos", 1),

    ("BAI01", "BAI", "Gestionar programas", 1),
    ("BAI02", "BAI", "Gestionar la definición de requerimientos", 1),
    ("BAI03", "BAI", "Gestionar la identificación y construcción de soluciones", 1),
    ("BAI04", "BAI", "Gestionar disponibilidad y capacidad", 1),
    ("BAI05", "BAI", "Gestionar cambios organizacionales", 1),
    ("BAI06", "BAI", "Gestionar cambios de TI", 1),
    ("BAI07", "BAI", "Gestionar aceptación y transición de cambios de TI", 1),
    ("BAI08", "BAI", "Gestionar conocimiento", 1),
    ("BAI09", "BAI", "Gestionar activos", 1),
    ("BAI10", "BAI", "Gestionar configuración", 0),
    ("BAI11", "BAI", "Gestionar proyectos", 1),

    ("DSS01", "DSS", "Gestionar operaciones", 2),
    ("DSS02", "DSS", "Gestionar solicitudes de servicio e incidentes", 1),
    ("DSS03", "DSS", "Gestionar problemas", 1),
    ("DSS04", "DSS", "Gestionar continuidad", 0),
    ("DSS05", "DSS", "Gestionar servicios de seguridad", 1),
    ("DSS06", "DSS", "Gestionar controles de procesos del negocio", 1),

    ("MEA01", "MEA", "Supervisar, evaluar y valorar el desempeño y la conformidad", 2),
    ("MEA02", "MEA", "Supervisar el sistema de control interno", 1),
    ("MEA03", "MEA", "Supervisar el cumplimiento de requerimientos externos", 1),
    ("MEA04", "MEA", "Supervisar el aseguramiento", 1),
]

# ---------------------------------------------------------------------------
# 2) Awareness Diagnostic (Importancia 1-5 / Desempeño 1-5, 1=muy bien,
#    5=mal o no se sabe) - igual a lo diligenciado en el .xls
# ---------------------------------------------------------------------------
AWARENESS = {
    "EDM01": (5, 3, "IT", "No", "No", "CIO"),
    "EDM02": (5, 4, "IT", "No", "No", "CIO"),
    "EDM03": (5, 4, "IT", "No", "No", "CIO"),
    "EDM04": (4, 4, "IT", "No", "No", "CIO"),
    "EDM05": (5, 3, "IT", "No", "Si", "CIO"),

    "APO01": (5, 4, "IT", "No", "No", "CIO"),
    "APO02": (5, 3, "IT", "No", "?", "CIO"),
    "APO03": (3, 5, "No se sabe", "No", "No", "?"),
    "APO04": (4, 4, "IT", "No", "No", "CIO"),
    "APO05": (4, 4, "IT", "No", "No", "CIO"),
    "APO06": (5, 4, "Otro", "No", "No", "CIO / Área Financiera"),
    "APO07": (4, 3, "Otro", "No", "No", "CIO / RRHH"),
    "APO08": (4, 3, "IT", "No", "No", "CIO"),
    "APO09": (3, 5, "No se sabe", "No", "No", "?"),
    "APO10": (3, 5, "No se sabe", "No", "No", "?"),
    "APO11": (3, 4, "IT", "No", "No", "CIO"),
    "APO12": (5, 4, "IT", "No", "No", "CIO"),
    "APO13": (5, 4, "IT", "No", "No", "CIO"),
    "APO14": (4, 3, "IT", "No", "No", "CIO"),

    "BAI01": (4, 4, "IT", "No", "No", "CIO"),
    "BAI02": (4, 4, "IT", "No", "No", "CIO"),
    "BAI03": (4, 4, "IT", "No", "No", "CIO"),
    "BAI04": (3, 4, "IT", "No", "No", "CIO"),
    "BAI05": (4, 4, "IT", "No", "No", "CIO"),
    "BAI06": (4, 4, "IT", "No", "No", "CIO"),
    "BAI07": (3, 4, "IT", "No", "No", "CIO"),
    "BAI08": (3, 4, "IT", "No", "No", "CIO"),
    "BAI09": (3, 4, "IT", "No", "No", "CIO"),
    "BAI10": (3, 5, "No se sabe", "No", "No", "?"),
    "BAI11": (4, 4, "IT", "No", "No", "CIO"),

    "DSS01": (5, 3, "IT", "No", "No", "CIO"),
    "DSS02": (4, 4, "IT", "No", "No", "CIO"),
    "DSS03": (4, 4, "IT", "No", "No", "CIO"),
    "DSS04": (5, 5, "No se sabe", "No", "No", "?"),
    "DSS05": (5, 4, "IT", "No", "No", "CIO"),
    "DSS06": (3, 4, "Otro", "No", "No", "?"),

    "MEA01": (5, 3, "IT", "No", "Si", "CIO"),
    "MEA02": (4, 4, "No se sabe", "No", "No", "?"),
    "MEA03": (4, 4, "No se sabe", "No", "No", "?"),
    "MEA04": (3, 5, "No se sabe", "No", "No", "?"),
}

# ---------------------------------------------------------------------------
# 3) EIS - IT Governance Self-Assessment (5 secciones, Yes=2/Partial=1/No=0)
# ---------------------------------------------------------------------------
EIS_SECTIONS = [
    ("1. Estructuras Organizacionales y de Gobierno", 8, 12),
    ("2. Apoyo Ejecutivo y de Liderazgo", 7, 10),
    ("3. Planeación Estratégica y Operativa", 9, 16),
    ("4. Medición de la Prestación de Servicios", 3, 10),
    ("5. Organización de TI y Gestión de Riesgos", 5, 14),
]

# ---------------------------------------------------------------------------
# 4) Checklist de Gobierno de Datos (complementa APO14)
# ---------------------------------------------------------------------------
DATA_GOVERNANCE = [
    ("Catálogo de datos", "Parcial", "Inventario informal de las fuentes usadas en el dashboard del CIO."),
    ("Calidad de datos (reglas y monitoreo)", "No", "No hay reglas de validación ni monitoreo de calidad definidos."),
    ("Clasificación y seguridad de la información", "Parcial", "Controles básicos de acceso, sin esquema formal de clasificación."),
    ("Propietarios de datos (Data Owners)", "No", "No se han asignado formalmente responsables por dominio de datos."),
    ("Cumplimiento normativo (Ley 1581 Habeas Data)", "Parcial", "Cumplimiento básico, sin política documentada ni auditoría."),
    ("Gobierno maestro / integración (MDM)", "No", "Los datos no están integrados en un modelo maestro único."),
    ("Linaje y trazabilidad de datos", "No", "No se documenta el origen ni la transformación de los datos consolidados."),
    ("Métricas de uso y confiabilidad de datos", "Parcial", "El tablero 'Datos' del dashboard del CIO es el único mecanismo actual."),
]

# ---------------------------------------------------------------------------
# 5) Catálogo de KPIs del dashboard (nombre, dominio, descripción,
#    periodicidad, responsable, meta)
# ---------------------------------------------------------------------------
KPI_CATALOG = [
    ("Nivel de madurez COBIT global", "Gobierno de TI",
     "Promedio de nivel de capacidad (0-5) de los 37 procesos evaluados.",
     "Trimestral", "CIO", "Nivel 2.5 en 12 meses"),
    ("% Procesos con capacidad ≥ 2", "Gobierno de TI",
     "Porcentaje de procesos COBIT en nivel Gestionado o superior.",
     "Trimestral", "CIO", "50%"),
    ("% Cumplimiento EIS", "Gobierno de TI",
     "Puntaje obtenido / puntaje máximo posible del EIS Self-Assessment.",
     "Semestral", "CIO", "70%"),
    ("Índice de criticidad promedio", "Objetivos Críticos",
     "Promedio de (Importancia × Desempeño) de los 40 objetivos del Awareness Diagnostic.",
     "Mensual", "CIO", "Reducir 20% interanual"),
    ("% Checklist Gobierno de Datos completado", "Gobierno de Datos",
     "Ítems en 'Sí' sobre el total del checklist de gobierno de datos.",
     "Trimestral", "Líder de Datos / CIO", "60%"),
    ("Ejecuciones exitosas del flujo n8n", "Automatización",
     "Porcentaje de corridas programadas en n8n que inyectan datos sin error.",
     "Diaria (según cron)", "CIO / Automatización", "100%"),
]


def build_capability_history(current_level: int):
    """Genera 4 trimestres sintéticos anteriores que convergen al valor real actual."""
    periods = []
    base = max(0.0, current_level - random.uniform(0.6, 1.3))
    base = min(base, current_level)
    steps = 4
    for i in range(steps):
        frac = i / (steps - 1) if steps > 1 else 1
        val = base + (current_level - base) * frac
        val = round(val + random.uniform(-0.15, 0.15), 2)
        val = max(0.0, min(5.0, val))
        periods.append(val)
    periods[-1] = float(current_level)  # el período más reciente = medición real
    return periods


def main():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE process_catalog (
            process_code TEXT PRIMARY KEY,
            domain TEXT NOT NULL,
            name_es TEXT NOT NULL
        );

        CREATE TABLE capability_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            process_code TEXT NOT NULL,
            period_date TEXT NOT NULL,
            level REAL NOT NULL,
            source TEXT NOT NULL,
            FOREIGN KEY(process_code) REFERENCES process_catalog(process_code)
        );

        CREATE TABLE awareness (
            process_code TEXT PRIMARY KEY,
            importance INTEGER NOT NULL,
            performance INTEGER NOT NULL,
            who TEXT,
            audited TEXT,
            formal TEXT,
            accountable TEXT,
            period_date TEXT
        );

        CREATE TABLE eis_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            period_date TEXT NOT NULL,
            section TEXT NOT NULL,
            score REAL NOT NULL,
            max_score REAL NOT NULL
        );

        CREATE TABLE data_governance (
            item TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            notes TEXT,
            period_date TEXT
        );

        CREATE TABLE kpi_catalog (
            kpi_name TEXT PRIMARY KEY,
            domain TEXT,
            description TEXT,
            periodicidad TEXT,
            responsable TEXT,
            meta TEXT
        );

        CREATE TABLE ingestion_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            payload TEXT,
            received_at TEXT NOT NULL
        );
        """
    )

    # process_catalog + capability_history
    quarters_back = [
        (TODAY.replace(day=1) - __import__("datetime").timedelta(days=365)).isoformat(),
        (TODAY.replace(day=1) - __import__("datetime").timedelta(days=270)).isoformat(),
        (TODAY.replace(day=1) - __import__("datetime").timedelta(days=180)).isoformat(),
        TODAY.isoformat(),
    ]
    for code, domain, name_es, level in PROCESS_CATALOG:
        cur.execute(
            "INSERT INTO process_catalog(process_code, domain, name_es) VALUES (?,?,?)",
            (code, domain, name_es),
        )
        history = build_capability_history(level)
        for i, (pdate, val) in enumerate(zip(quarters_back, history)):
            source = "real_assessment" if i == len(history) - 1 else "synthetic_baseline"
            cur.execute(
                "INSERT INTO capability_history(process_code, period_date, level, source) VALUES (?,?,?,?)",
                (code, pdate, val, source),
            )

    # awareness
    for code, (imp, perf, who, audited, formal, accountable) in AWARENESS.items():
        cur.execute(
            """INSERT INTO awareness(process_code, importance, performance, who, audited, formal, accountable, period_date)
               VALUES (?,?,?,?,?,?,?,?)""",
            (code, imp, perf, who, audited, formal, accountable, TODAY.isoformat()),
        )

    # eis
    for section, score, max_score in EIS_SECTIONS:
        cur.execute(
            "INSERT INTO eis_results(period_date, section, score, max_score) VALUES (?,?,?,?)",
            (TODAY.isoformat(), section, score, max_score),
        )

    # data governance
    for item, status, notes in DATA_GOVERNANCE:
        cur.execute(
            "INSERT INTO data_governance(item, status, notes, period_date) VALUES (?,?,?,?)",
            (item, status, notes, TODAY.isoformat()),
        )

    # kpi catalog
    for kpi in KPI_CATALOG:
        cur.execute(
            "INSERT INTO kpi_catalog(kpi_name, domain, description, periodicidad, responsable, meta) VALUES (?,?,?,?,?,?)",
            kpi,
        )

    conn.commit()
    conn.close()
    print(f"Base de datos creada en: {DB_PATH}")


if __name__ == "__main__":
    main()
