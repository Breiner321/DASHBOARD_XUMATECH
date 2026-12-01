-- Esquema SQLite del dashboard de Gobierno de TI (COBIT 2019) - XUMA-TECH
-- Se crea desde data/seed_data.py (no requiere Flask).

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS ai_governance_log;
DROP TABLE IF EXISTS ai_governance_snapshots;
DROP TABLE IF EXISTS ai_governance_categories;
DROP TABLE IF EXISTS ai_models;
DROP TABLE IF EXISTS meta;
DROP TABLE IF EXISTS seed_notes;
DROP TABLE IF EXISTS ingestion_log;
DROP TABLE IF EXISTS capability_measurements;
DROP TABLE IF EXISTS decisions;
DROP TABLE IF EXISTS kpis;
DROP TABLE IF EXISTS data_governance_items;
DROP TABLE IF EXISTS eis_questions;
DROP TABLE IF EXISTS eis_sections;
DROP TABLE IF EXISTS processes;
DROP TABLE IF EXISTS domains;

-- Datos generales (fecha del diagnóstico, nivel EIS evaluado, etc.)
CREATE TABLE meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);

-- Trazabilidad del sembrado: cómo se mapeó cada dato y qué supuestos se tomaron
CREATE TABLE seed_notes (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,          -- mapeo | faltante | supuesto | validacion
    message  TEXT NOT NULL
);

CREATE TABLE domains (
    code  TEXT PRIMARY KEY,          -- EDM, APO, BAI, DSS, MEA
    name  TEXT NOT NULL,
    area  TEXT NOT NULL,             -- Gobierno | Gestión
    sort  INTEGER NOT NULL
);

-- Los 40 objetivos de COBIT 2019 con los datos del diagnóstico de awareness
CREATE TABLE processes (
    code                    TEXT PRIMARY KEY,
    domain_code             TEXT NOT NULL REFERENCES domains(code),
    name_es                 TEXT NOT NULL,
    name_en                 TEXT NOT NULL,
    importance              INTEGER,             -- 1 (nada) a 5 (muy importante)
    performance_raw         INTEGER,             -- 1 (muy bien) a 5 (mal / no se sabe), escala original
    responsible_area        TEXT,                -- TI | Otra área | Externo | No se sabe
    audited                 TEXT,                -- Yes | No | ?
    formality               TEXT,                -- Yes | No | ?
    accountable             TEXT,                -- nombre o "?"
    target_level            REAL NOT NULL,       -- SUPUESTO: nivel meta (ver seed_data.py)
    assessed                INTEGER NOT NULL,    -- 1 si tiene nivel en el diagnóstico de capacidad
    capability_observation  TEXT,
    capability_source_code  TEXT,                -- código como venía en el Excel de capacidad
    capability_source_label TEXT                 -- nombre como venía en el Excel de capacidad
);

-- Historial de nivel de capacidad. source distingue lo real de lo sintético.
CREATE TABLE capability_measurements (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    process_code  TEXT NOT NULL REFERENCES processes(code),
    period_label  TEXT NOT NULL,                 -- p. ej. 2026-Q4
    period_index  INTEGER NOT NULL,              -- año*4 + (trimestre-1), para ordenar y regresión
    measured_at   TEXT NOT NULL,                 -- fecha ISO
    level         REAL NOT NULL CHECK (level >= 0 AND level <= 5),
    source        TEXT NOT NULL CHECK (source IN ('synthetic_baseline','real_assessment','n8n','api','manual')),
    note          TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX ix_measurements_process ON capability_measurements(process_code, period_index, id);

-- Bitácora de ingestión: cada medición recibida por la API. Las alertas son
-- las filas con alert_triggered = 1 (eventos disparados por el pipeline).
CREATE TABLE ingestion_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    received_at     TEXT NOT NULL DEFAULT (datetime('now')),
    process_code    TEXT NOT NULL REFERENCES processes(code),
    level           REAL NOT NULL,
    previous_level  REAL,
    period_label    TEXT NOT NULL,
    source          TEXT NOT NULL,
    measurement_id  INTEGER REFERENCES capability_measurements(id),
    alert_triggered INTEGER NOT NULL DEFAULT 0,
    alert_rules     TEXT,                        -- reglas que se cumplieron, separadas por coma
    alert_message   TEXT,
    severity        TEXT,                        -- alta | media
    acknowledged    INTEGER NOT NULL DEFAULT 0,
    acknowledged_at TEXT,
    payload         TEXT
);

CREATE TABLE eis_sections (
    number      INTEGER PRIMARY KEY,
    title       TEXT NOT NULL,              -- traducción al español (presentación)
    title_en    TEXT NOT NULL,              -- título original del Excel
    description TEXT,
    score       INTEGER NOT NULL,
    max_score   INTEGER NOT NULL
);

CREATE TABLE eis_questions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    section_number INTEGER NOT NULL REFERENCES eis_sections(number),
    question       TEXT NOT NULL,
    answer         TEXT NOT NULL,               -- Yes | Partial | No
    score          INTEGER NOT NULL,            -- 2 | 1 | 0
    comment        TEXT,
    risk           TEXT,
    control        TEXT
);

CREATE TABLE decisions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL,
    description  TEXT,
    process_code TEXT REFERENCES processes(code),
    owner        TEXT NOT NULL,
    due_date     TEXT NOT NULL,                  -- YYYY-MM-DD
    priority     TEXT NOT NULL CHECK (priority IN ('alta','media','baja')),
    status       TEXT NOT NULL DEFAULT 'pendiente' CHECK (status IN ('pendiente','en_curso','cerrada')),
    origin       TEXT NOT NULL DEFAULT 'manual', -- manual | critico | simulador | alerta
    created_at   TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at   TEXT NOT NULL DEFAULT (datetime('now')),
    closed_at    TEXT
);

-- Catálogo de KPIs. Periodicidad, responsable y meta son SUPUESTOS editables.
CREATE TABLE kpis (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    code          TEXT UNIQUE NOT NULL,
    name          TEXT NOT NULL,
    description   TEXT,
    formula       TEXT,
    metric_key    TEXT NOT NULL,                 -- función de cálculo en services/kpis.py
    cobit_ref     TEXT,
    periodicity   TEXT NOT NULL,
    owner         TEXT NOT NULL,
    target        REAL NOT NULL,
    unit          TEXT NOT NULL,                 -- nivel | % | n | dias
    direction     TEXT NOT NULL CHECK (direction IN ('higher','lower')),
    is_assumption INTEGER NOT NULL DEFAULT 1
);

-- Checklist de gobierno de datos (APO14). Contenido y estado inicial: SUPUESTOS editables.
CREATE TABLE data_governance_items (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    area          TEXT NOT NULL,
    control       TEXT NOT NULL,
    description   TEXT,
    cobit_ref     TEXT,
    status        TEXT NOT NULL CHECK (status IN ('cumple','parcial','no_cumple','no_evaluado')),
    owner         TEXT,
    evidence      TEXT,
    is_assumption INTEGER NOT NULL DEFAULT 1,
    updated_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Gobierno de IA: las tablas ai_governance_* y ai_models se crean en
-- cobit_dashboard/services/ai_governance.py (ensure_schema), que también migra bases anteriores.
