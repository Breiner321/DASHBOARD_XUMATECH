"""Sembrado de la base de datos SQLite a partir de los tres diagnósticos COBIT 2019.

Es importable y ejecutable SIN Flask:

    python -m data.seed_data            # crea/reemplaza data/cobit_xumatech.db
    python -m data.seed_data --db otra.db

Fuentes (carpeta data/source/):
  1. "04 - EIS - IT Governance Self-Assessment.xlsx"          -> eis_sections, eis_questions, meta
  2. "Diagnostico_Control_TI_COBIT_2019.xlsx"                  -> nivel de capacidad (0-5) real
  3. "COBIT 2019_Management-Awareness-Diagnostic_v1.0.xls"     -> los 40 objetivos, importancia,
                                                                  desempeño, responsable, auditado, formal

Todo valor de diagnóstico sale de esos archivos. Lo que NO está en ellos se marca
como SUPUESTO en este archivo, en la tabla seed_notes y en el README:
  - historial sintético (source = 'synthetic_baseline'),
  - nivel meta por objetivo,
  - nombres oficiales en español de los 40 objetivos (catálogo de referencia COBIT),
  - catálogo de KPIs (periodicidad, responsable, meta),
  - checklist de gobierno de datos y su estado inicial.
"""
from __future__ import annotations

import argparse
import random
import re
import sqlite3
import sys
import unicodedata
import zlib
from datetime import date, datetime
from pathlib import Path

if __package__ in (None, ""):  # permite "python data/seed_data.py"
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from data.periods import index_from_date, label_from_index, start_date_from_index  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent
SOURCE_DIR = DATA_DIR / "source"
SCHEMA_PATH = DATA_DIR / "schema.sql"
DEFAULT_DB_PATH = DATA_DIR / "cobit_xumatech.db"

EIS_FILE = "04 - EIS - IT Governance Self-Assessment.xlsx"
CAPABILITY_FILE = "Diagnostico_Control_TI_COBIT_2019.xlsx"
AWARENESS_FILE = "COBIT 2019_Management-Awareness-Diagnostic_v1.0.xls"

# Número de periodos trimestrales sintéticos previos a la medición real.
SYNTHETIC_PERIODS = 3

DOMAINS = [
    ("EDM", "Evaluar, Orientar y Supervisar", "Gobierno", 1),
    ("APO", "Alinear, Planificar y Organizar", "Gestión", 2),
    ("BAI", "Construir, Adquirir e Implementar", "Gestión", 3),
    ("DSS", "Entregar, Dar Servicio y Soporte", "Gestión", 4),
    ("MEA", "Monitorizar, Evaluar y Valorar", "Gestión", 5),
]

# Catálogo de referencia: nombres en español de COBIT 2019 (no es dato de diagnóstico).
NAMES_ES = {
    "EDM01": "Asegurar el establecimiento y mantenimiento del marco de gobierno",
    "EDM02": "Asegurar la entrega de beneficios",
    "EDM03": "Asegurar la optimización del riesgo",
    "EDM04": "Asegurar la optimización de los recursos",
    "EDM05": "Asegurar el compromiso de las partes interesadas",
    "APO01": "Gestionar el marco de gestión de I&T",
    "APO02": "Gestionar la estrategia",
    "APO03": "Gestionar la arquitectura empresarial",
    "APO04": "Gestionar la innovación",
    "APO05": "Gestionar el portafolio",
    "APO06": "Gestionar el presupuesto y los costos",
    "APO07": "Gestionar los recursos humanos",
    "APO08": "Gestionar las relaciones",
    "APO09": "Gestionar los acuerdos de servicio",
    "APO10": "Gestionar los proveedores",
    "APO11": "Gestionar la calidad",
    "APO12": "Gestionar el riesgo",
    "APO13": "Gestionar la seguridad",
    "APO14": "Gestionar los datos",
    "BAI01": "Gestionar los programas",
    "BAI02": "Gestionar la definición de requisitos",
    "BAI03": "Gestionar la identificación y construcción de soluciones",
    "BAI04": "Gestionar la disponibilidad y la capacidad",
    "BAI05": "Gestionar el cambio organizativo",
    "BAI06": "Gestionar los cambios de TI",
    "BAI07": "Gestionar la aceptación y la transición de los cambios de TI",
    "BAI08": "Gestionar el conocimiento",
    "BAI09": "Gestionar los activos",
    "BAI10": "Gestionar la configuración",
    "BAI11": "Gestionar los proyectos",
    "DSS01": "Gestionar las operaciones",
    "DSS02": "Gestionar las peticiones y los incidentes de servicio",
    "DSS03": "Gestionar los problemas",
    "DSS04": "Gestionar la continuidad",
    "DSS05": "Gestionar los servicios de seguridad",
    "DSS06": "Gestionar los controles de los procesos de negocio",
    "MEA01": "Gestionar la monitorización del desempeño y la conformidad",
    "MEA02": "Gestionar el sistema de control interno",
    "MEA03": "Gestionar el cumplimiento de los requisitos externos",
    "MEA04": "Gestionar el aseguramiento",
}

# El Excel de capacidad etiqueta varias filas con un código que no corresponde al
# nombre evaluado (numeración desplazada desde APO09, MEA02/MEA03 intercambiados,
# BAI11 rotulado "Gestionar problemas"). Se asigna por el NOMBRE evaluado, porque la
# observación de cada fila describe ese nombre. Regla: (dominio del código del archivo
# o None para cualquiera, palabra clave normalizada, código COBIT 2019 destino).
CAPABILITY_KEYWORD_RULES = [
    ("APO", "acuerdos de servicio", "APO09"),
    ("APO", "proveedor", "APO10"),
    ("APO", "calidad", "APO11"),
    ("APO", "riesgo", "APO12"),
    ("APO", "seguridad", "APO13"),
    ("APO", "datos", "APO14"),
    (None, "problemas", "DSS03"),
    ("MEA", "control interno", "MEA02"),
    ("MEA", "cumplimiento", "MEA03"),
    ("MEA", "aseguramiento", "MEA04"),
]

EIS_SCORES = {"Yes": 2, "Partial": 1, "No": 0}
# Traducción de presentación de los títulos de sección del EIS (el original se conserva en title_en).
EIS_SECTION_ES = {
    1: "Estructuras organizacionales y de gobierno",
    2: "Apoyo ejecutivo y de liderazgo",
    3: "Planeación estratégica y operativa",
    4: "Medición de la entrega del servicio",
    5: "Organización de TI y gestión de riesgos",
}
AREA_COLUMNS = {3: "TI", 4: "Otra área", 5: "Externo", 6: "No se sabe"}


# --------------------------------------------------------------------------- utilidades

def _clean(text) -> str:
    """Normaliza espacios y quita el carácter de reemplazo (U+FFFD) que traen los Excel."""
    if text is None:
        return ""
    text = str(text).replace("�", "'").replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def _normalize(text: str) -> str:
    text = str(text).replace("�", "")
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


# --------------------------------------------------------------------------- lectura de fuentes

def read_awareness(path: Path) -> dict[str, dict]:
    """Lee los 40 objetivos del diagnóstico de awareness (.xls) con xlrd."""
    import xlrd

    sheet = xlrd.open_workbook(str(path)).sheet_by_index(0)
    rows: dict[str, dict] = {}
    for r in range(sheet.nrows):
        label = _clean(sheet.cell_value(r, 2))
        match = re.match(r"^([A-Z]{3}\d{2})\s+(.+)$", label)
        if not match:
            continue
        code, name_en = match.group(1), match.group(2)
        area = next((name for col, name in AREA_COLUMNS.items()
                     if _clean(sheet.cell_value(r, col)).upper() == "X"), None)
        importance = sheet.cell_value(r, 0)
        performance = sheet.cell_value(r, 1)
        rows[code] = {
            "code": code,
            "name_en": name_en,
            "importance": int(importance) if importance != "" else None,
            "performance_raw": int(performance) if performance != "" else None,
            "responsible_area": area,
            "audited": _clean(sheet.cell_value(r, 7)) or None,
            "formality": _clean(sheet.cell_value(r, 8)) or None,
            "accountable": _clean(sheet.cell_value(r, 9)) or None,
        }
    return rows


def read_capability(path: Path) -> list[dict]:
    """Lee las filas de nivel de capacidad (0-5) del diagnóstico de control de TI."""
    import openpyxl

    sheet = openpyxl.load_workbook(str(path), data_only=True).worksheets[0]
    rows = []
    for code, name, level, observation in sheet.iter_rows(min_row=1, max_col=4, values_only=True):
        code = _clean(code)
        if not re.match(r"^[A-Z]{3}\d{2}$", code) or level in (None, ""):
            continue
        rows.append({
            "file_code": code,
            "file_label": str(name or "").replace("�", "?").strip(),
            "level": float(level),
            "observation": _clean(observation),
        })
    return rows


def read_eis(path: Path) -> dict:
    """Lee secciones, preguntas y resultados del autodiagnóstico EIS."""
    import openpyxl

    wb = openpyxl.load_workbook(str(path), data_only=True)
    ws = wb["Assessment"]
    sections: list[dict] = []
    current = None
    assessment_date = ws["E4"].value
    for row in range(1, ws.max_row + 1):
        b = ws.cell(row, 2).value
        d = _clean(ws.cell(row, 4).value)
        title_match = re.match(r"^(\d)\.\s*(.+)$", _clean(b)) if b else None
        if title_match:
            current = {"number": int(title_match.group(1)), "title_en": title_match.group(2),
                       "description": _clean(ws.cell(row + 1, 2).value), "questions": []}
            sections.append(current)
        elif current is not None and d in EIS_SCORES:
            current["questions"].append({
                "question": _clean(b),
                "answer": d,
                "score": EIS_SCORES[d],
                "comment": _clean(ws.cell(row, 5).value),
                "risk": _clean(ws.cell(row, 7).value) or None,
                "control": _clean(ws.cell(row, 8).value) or None,
            })

    results = wb["Results"]
    validation = wb["Validation"]
    return {
        "date": assessment_date.date() if isinstance(assessment_date, datetime) else date.today(),
        "agency": _clean(ws["C4"].value) or "XUMA-TECH",
        "assessed_level": results["J4"].value,
        "validation_total": validation["I10"].value,
        "validation_max": validation["I11"].value,
        "sections": sections,
    }


# --------------------------------------------------------------------------- transformación

def map_capability(rows: list[dict], notes: list[tuple[str, str]]) -> dict[str, dict]:
    """Asigna cada fila del Excel de capacidad a su objetivo COBIT 2019 por el nombre evaluado."""
    def target_for(row):
        domain = row["file_code"][:3]
        label = _normalize(row["file_label"])
        for rule_domain, keyword, target in CAPABILITY_KEYWORD_RULES:
            if (rule_domain is None or rule_domain == domain) and keyword in label:
                return target
        return row["file_code"]

    mapped: dict[str, dict] = {}
    # Primera pasada: filas cuyo código ya coincide con el nombre evaluado.
    pending = []
    for row in rows:
        target = target_for(row)
        (mapped.__setitem__(target, row) if target == row["file_code"] else pending.append((target, row)))
    # Segunda pasada: filas con código desplazado.
    for target, row in pending:
        if target in mapped:
            notes.append(("mapeo", f"Fila {row['file_code']} '{row['file_label']}' (nivel {row['level']:g}) "
                                   f"describe {target}, que ya tiene su propia fila; se descarta como duplicada."))
            continue
        mapped[target] = row
        notes.append(("mapeo", f"Fila {row['file_code']} '{row['file_label']}' (nivel {row['level']:g}) "
                               f"asignada a {target} ({NAMES_ES[target]}) según el nombre evaluado."))
    return mapped


def target_level(importance: int | None) -> float:
    """SUPUESTO: nivel meta 3 (Establecido) para importancia >= 4 y 2 (Gestionado) para el resto."""
    return 3.0 if (importance or 0) >= 4 else 2.0


def synthetic_history(code: str, real_level: float, periods: int) -> list[float]:
    """SUPUESTO: historial sintético de `periods` trimestres previos que converge al valor real.

    Determinista por código (crc32). Patrones: mejora (50 %), estable (30 %) o leve
    deterioro (20 %), con ruido de +/-0.15, acotado a [0, 5] y redondeado a 0.1.
    El último punto (la medición real) NO se incluye aquí.
    """
    rng = random.Random(zlib.crc32(code.encode()))
    pattern = rng.random()
    if pattern < 0.5:
        start = real_level - rng.uniform(0.5, 1.2)
    elif pattern < 0.8:
        start = real_level + rng.uniform(-0.25, 0.25)
    else:
        start = real_level + rng.uniform(0.3, 0.8)
    start = min(5.0, max(0.0, start))
    values = []
    for step in range(periods):
        base = start + (real_level - start) * step / periods
        values.append(round(min(5.0, max(0.0, base + rng.uniform(-0.15, 0.15))), 1))
    return values


# --------------------------------------------------------------------------- catálogos supuestos

# SUPUESTO completo: periodicidad, responsable y meta no aparecen en los diagnósticos.
KPI_CATALOG = [
    # code, name, description, formula, metric_key, cobit_ref, periodicity, owner, target, unit, direction
    ("KPI-01", "Nivel promedio de capacidad", "Promedio del nivel de capacidad vigente de los objetivos evaluados.",
     "Suma de niveles vigentes / objetivos evaluados", "avg_capability", "MEA01", "Trimestral", "CIO", 3.0, "nivel", "higher"),
    ("KPI-02", "Objetivos con nivel 2 o superior", "Porcentaje de objetivos evaluados que alcanzan al menos el nivel Gestionado.",
     "Objetivos con nivel >= 2 / objetivos evaluados x 100", "pct_level2", "MEA01", "Trimestral", "CIO", 60.0, "%", "higher"),
    ("KPI-03", "Objetivos críticos abiertos", "Objetivos de importancia máxima con nivel o desempeño bajo.",
     "Conteo de objetivos clasificados como críticos", "critical_count", "EDM03", "Mensual",
     "Comité de Gobierno de TI (propuesto)", 3.0, "n", "lower"),
    ("KPI-04", "Puntaje de madurez EIS", "Puntaje del autodiagnóstico de gobierno de TI (apoyo ejecutivo).",
     "Puntos obtenidos / puntos máximos x 100", "eis_pct", "EDM01", "Semestral", "Alta Dirección y CIO", 70.0, "%", "higher"),
    ("KPI-05", "Objetivos con procedimiento formal", "Objetivos con contrato, SLA o procedimiento documentado.",
     "Objetivos con Formality = Yes / 40 x 100", "pct_formal", "APO01", "Semestral", "CIO", 50.0, "%", "higher"),
    ("KPI-06", "Objetivos auditados", "Objetivos que cuentan con auditoría.",
     "Objetivos con Audited = Yes / 40 x 100", "pct_audited", "MEA04", "Anual", "Auditoría interna", 30.0, "%", "higher"),
    ("KPI-07", "Objetivos con responsable identificado", "Objetivos con responsable nombrado (distinto de '?').",
     "Objetivos con responsable / 40 x 100", "pct_accountable", "APO01", "Trimestral", "CIO", 100.0, "%", "higher"),
    ("KPI-08", "Cobertura del checklist de gobierno de datos", "Cumplimiento ponderado del checklist APO14.",
     "(Cumple + 0.5 x Parcial) / controles x 100", "dg_coverage", "APO14", "Trimestral",
     "Responsable de datos (propuesto)", 80.0, "%", "higher"),
    ("KPI-09", "Decisiones cerradas a tiempo", "Decisiones cerradas en o antes de su fecha límite.",
     "Cerradas a tiempo / decisiones cerradas x 100", "pct_on_time", "BAI01", "Mensual", "CIO", 85.0, "%", "higher"),
    ("KPI-10", "Decisiones vencidas", "Decisiones abiertas con fecha límite superada.",
     "Conteo de decisiones no cerradas con fecha límite < hoy", "overdue_decisions", "EDM01", "Mensual", "CIO", 0.0, "n", "lower"),
    ("KPI-11", "Objetivos sin diagnóstico de capacidad", "Objetivos COBIT 2019 sin nivel de capacidad medido.",
     "40 - objetivos evaluados", "unassessed_count", "MEA01", "Trimestral", "CIO", 0.0, "n", "lower"),
    ("KPI-12", "Alertas de ingestión sin atender", "Alertas disparadas por el pipeline n8n pendientes de atención.",
     "Conteo de alertas con acknowledged = 0", "open_alerts", "MEA01", "Semanal", "CIO", 0.0, "n", "lower"),
    ("KPI-13", "Antigüedad de la última medición", "Días desde la medición real o inyectada más reciente.",
     "Hoy - fecha de la última medición no sintética", "days_since_measurement", "MEA01", "Semanal",
     "Analista de gobierno de TI (propuesto)", 90.0, "dias", "lower"),
]

# SUPUESTO completo: el checklist no existe en los diagnósticos. El estado inicial
# solo se marca distinto de 'no_evaluado' cuando hay evidencia en los archivos.
def data_governance_catalog(awareness: dict, capability: dict, eis_q51: str | None) -> list[tuple]:
    apo14 = awareness.get("APO14", {})
    mea03 = capability.get("MEA03")
    dss05 = capability.get("DSS05")
    dss04 = capability.get("DSS04")
    return [
        ("Estrategia y políticas", "Política de gobierno de datos aprobada",
         "Política formal que define principios, alcance y roles de gestión de datos.", "APO14.01",
         "no_cumple" if apo14.get("formality") == "No" else "no_evaluado", "CIO",
         f"Awareness APO14: Formality = {apo14.get('formality')}"),
        ("Propietarios", "Propietarios de datos designados por dominio",
         "Cada dominio de datos (clientes, finanzas, operación) tiene un propietario de negocio.", "APO14.01",
         "parcial" if apo14.get("accountable") not in (None, "?") else "no_evaluado", "CIO",
         f"Awareness APO14: responsable = {apo14.get('accountable')}; no hay propietarios por dominio"),
        ("Propietarios", "Custodios de datos (data stewards) definidos",
         "Roles operativos que velan por la calidad y el uso correcto de los datos.", "APO14.01",
         "no_evaluado", None, None),
        ("Catálogo y metadatos", "Glosario de negocio mantenido",
         "Definiciones únicas de términos de negocio compartidas por todas las áreas.", "APO14.02",
         "no_evaluado", None, None),
        ("Catálogo y metadatos", "Catálogo de datos y metadatos",
         "Inventario de fuentes, tablas y campos con su descripción y propietario.", "APO14.03",
         "no_evaluado", None, None),
        ("Catálogo y metadatos", "Linaje de datos documentado",
         "Trazabilidad del origen y transformaciones de los datos que alimentan indicadores.", "APO14.03",
         "no_evaluado", None, None),
        ("Calidad", "Reglas y estrategia de calidad de datos",
         "Dimensiones de calidad (exactitud, completitud, oportunidad) con umbrales definidos.", "APO14.04",
         "no_evaluado", None, None),
        ("Calidad", "Medición periódica de calidad (perfilamiento)",
         "Perfilamiento y evaluación recurrente de la calidad de los datos críticos.", "APO14.05 / APO14.06",
         "no_evaluado", None, None),
        ("Calidad", "Procedimiento de corrección y limpieza",
         "Proceso para corregir datos erróneos en el origen.", "APO14.07", "no_evaluado", None, None),
        ("Datos maestros", "Gestión de datos maestros",
         "Fuente única y autorizada para clientes, productos, proveedores y empleados.", "APO14.02 / APO14.08",
         "parcial" if eis_q51 == "Partial" else "no_evaluado", "CIO",
         f"EIS sección 5: datos estandarizados y compartidos = {eis_q51}"),
        ("Datos maestros", "Estandarización e intercambio entre aplicaciones",
         "Formatos y estándares comunes que permiten compartir datos entre sistemas.", "APO14.03",
         "parcial" if eis_q51 == "Partial" else "no_evaluado", "CIO",
         f"EIS sección 5: datos estandarizados y compartidos = {eis_q51}"),
        ("Ciclo de vida", "Retención y archivo de datos",
         "Tiempos de retención y archivo definidos por tipo de dato.", "APO14.08 / APO14.09",
         "no_evaluado", None, None),
        ("Ciclo de vida", "Respaldo y restauración probados",
         "Copias de respaldo con pruebas de restauración documentadas.", "APO14.10",
         "no_cumple" if dss04 and dss04["level"] == 0 else "no_evaluado", None,
         f"Capacidad DSS04 (continuidad) = {dss04['level']:g}" if dss04 else None),
        ("Cumplimiento normativo", "Protección de datos personales",
         "Cumplimiento de la normativa de datos personales aplicable (p. ej. Ley 1581 de 2012 en Colombia).",
         "MEA03", "parcial" if mea03 and mea03["level"] >= 1 else "no_evaluado", None,
         f"Capacidad MEA03 (cumplimiento) = {mea03['level']:g}, gestión reactiva" if mea03 else None),
        ("Seguridad", "Clasificación de datos y control de acceso",
         "Datos clasificados por sensibilidad con accesos según esa clasificación.", "APO14 / DSS05",
         "parcial" if dss05 and dss05["level"] >= 1 else "no_evaluado", None,
         f"Capacidad DSS05 (seguridad) = {dss05['level']:g}, medidas básicas" if dss05 else None),
        ("Aseguramiento", "Auditoría periódica de gobierno de datos",
         "Revisión independiente del cumplimiento de la política de datos.", "MEA04",
         "no_cumple" if apo14.get("audited") == "No" else "no_evaluado", "Auditoría interna",
         f"Awareness APO14: Audited = {apo14.get('audited')}"),
    ]


# --------------------------------------------------------------------------- sembrado

def seed(db_path: Path | str = DEFAULT_DB_PATH, source_dir: Path | str = SOURCE_DIR, verbose: bool = True) -> dict:
    """Crea la base de datos desde cero. Devuelve un resumen del sembrado."""
    db_path, source_dir = Path(db_path), Path(source_dir)
    notes: list[tuple[str, str]] = []

    awareness = read_awareness(source_dir / AWARENESS_FILE)
    capability_rows = read_capability(source_dir / CAPABILITY_FILE)
    eis = read_eis(source_dir / EIS_FILE)
    capability = map_capability(capability_rows, notes)

    if len(awareness) != 40:
        notes.append(("validacion", f"El diagnóstico de awareness trae {len(awareness)} objetivos (se esperaban 40)."))
    missing = sorted(code for code in awareness if code not in capability)
    for code in missing:
        notes.append(("faltante", f"{code} ({NAMES_ES[code]}) no tiene nivel de capacidad en el diagnóstico; "
                                  "queda como 'sin diagnóstico' (sin historial ni proyección) hasta que se inyecte una medición."))
    notes.append(("validacion", f"Diagnóstico de capacidad: {len(capability_rows)} filas leídas, "
                                f"{len(capability)} objetivos asignados, {len(missing)} sin nivel."))

    eis_total = sum(q["score"] for s in eis["sections"] for q in s["questions"])
    eis_max = sum(2 * len(s["questions"]) for s in eis["sections"])
    notes.append(("validacion", f"EIS: {eis_total}/{eis_max} puntos calculados desde las respuestas; "
                                f"hoja Validation = {eis['validation_total']}/{eis['validation_max']}; "
                                f"nivel evaluado (Results!J4) = {eis['assessed_level']}."))
    notes.append(("supuesto", "Escala de desempeño del awareness invertida para graficar: desempeño = 6 - valor original "
                              "(original: 1 = muy bien, 5 = mal o no se sabe)."))
    notes.append(("supuesto", "Nivel meta: 3 para importancia >= 4 y 2 para el resto."))
    notes.append(("supuesto", f"Historial: {SYNTHETIC_PERIODS} trimestres sintéticos previos a la medición real, "
                              "deterministas por código y convergentes al valor real (source = synthetic_baseline)."))

    real_index = index_from_date(eis["date"])
    real_date = eis["date"].isoformat()
    q51 = next((q["answer"] for s in eis["sections"] for q in s["questions"]
                if q["question"].lower().startswith("is data standardized")), None)

    if db_path.exists():
        db_path.unlink()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.executemany("INSERT INTO domains VALUES (?,?,?,?)", DOMAINS)

        for code, row in awareness.items():
            cap = capability.get(code)
            conn.execute(
                """INSERT INTO processes (code, domain_code, name_es, name_en, importance, performance_raw,
                       responsible_area, audited, formality, accountable, target_level, assessed,
                       capability_observation, capability_source_code, capability_source_label)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (code, code[:3], NAMES_ES.get(code, row["name_en"]), row["name_en"], row["importance"],
                 row["performance_raw"], row["responsible_area"], row["audited"], row["formality"],
                 row["accountable"], target_level(row["importance"]), 1 if cap else 0,
                 cap["observation"] if cap else None, cap["file_code"] if cap else None,
                 cap["file_label"] if cap else None))
            if not cap:
                continue
            history = synthetic_history(code, cap["level"], SYNTHETIC_PERIODS)
            for offset, value in enumerate(history):
                index = real_index - SYNTHETIC_PERIODS + offset
                conn.execute(
                    """INSERT INTO capability_measurements (process_code, period_label, period_index, measured_at,
                           level, source, note) VALUES (?,?,?,?,?, 'synthetic_baseline', ?)""",
                    (code, label_from_index(index), index, start_date_from_index(index).isoformat(), value,
                     "Línea base sintética generada para habilitar la regresión; no es una medición."))
            conn.execute(
                """INSERT INTO capability_measurements (process_code, period_label, period_index, measured_at,
                       level, source, note) VALUES (?,?,?,?,?, 'real_assessment', ?)""",
                (code, label_from_index(real_index), real_index, real_date, cap["level"],
                 f"Diagnóstico de control de TI (fila {cap['file_code']} del Excel)."))

        for section in eis["sections"]:
            conn.execute("INSERT INTO eis_sections VALUES (?,?,?,?,?,?)",
                         (section["number"], EIS_SECTION_ES.get(section["number"], section["title_en"]),
                          section["title_en"], section["description"],
                          sum(q["score"] for q in section["questions"]), 2 * len(section["questions"])))
            conn.executemany(
                """INSERT INTO eis_questions (section_number, question, answer, score, comment, risk, control)
                   VALUES (?,?,?,?,?,?,?)""",
                [(section["number"], q["question"], q["answer"], q["score"], q["comment"], q["risk"], q["control"])
                 for q in section["questions"]])

        conn.executemany(
            """INSERT INTO kpis (code, name, description, formula, metric_key, cobit_ref, periodicity, owner,
                   target, unit, direction) VALUES (?,?,?,?,?,?,?,?,?,?,?)""", KPI_CATALOG)
        conn.executemany(
            """INSERT INTO data_governance_items (area, control, description, cobit_ref, status, owner, evidence)
               VALUES (?,?,?,?,?,?,?)""", data_governance_catalog(awareness, capability, q51))

        meta = {
            "agency": eis["agency"],
            "assessment_date": real_date,
            "real_period_label": label_from_index(real_index),
            "eis_assessed_level": str(eis["assessed_level"]),
            "eis_total": str(eis_total),
            "eis_max": str(eis_max),
            "synthetic_periods": str(SYNTHETIC_PERIODS),
            "seeded_at": datetime.now().isoformat(timespec="seconds"),
        }
        conn.executemany("INSERT INTO meta VALUES (?,?)", meta.items())
        conn.executemany("INSERT INTO seed_notes (category, message) VALUES (?,?)", notes)
        conn.commit()
    finally:
        conn.close()

    summary = {"db_path": str(db_path), "processes": len(awareness), "assessed": len(capability),
               "missing": missing, "eis": f"{eis_total}/{eis_max}", "notes": notes}
    if verbose:
        print(f"Base de datos creada en {db_path}")
        print(f"  Objetivos: {len(awareness)} | con nivel de capacidad: {len(capability)} | sin diagnóstico: {', '.join(missing) or 'ninguno'}")
        print(f"  EIS: {eis_total}/{eis_max} puntos | periodo real: {label_from_index(real_index)}")
        for category, message in notes:
            print(f"  [{category}] {message}")
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description="Siembra la base SQLite desde los diagnósticos COBIT 2019.")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="Ruta del archivo SQLite a (re)crear")
    parser.add_argument("--source", default=str(SOURCE_DIR), help="Carpeta con los tres archivos Excel")
    args = parser.parse_args(argv)
    seed(args.db, args.source)


if __name__ == "__main__":
    main()
