import json
import os

import pandas as pd
import streamlit as st

from db import ensure_db, get_capability_df, get_ingestion_log_df

st.set_page_config(page_title="Inyección de Datos con n8n", layout="wide")
ensure_db()

st.title("Inyección periódica de datos con n8n")
st.caption(
    "Las nuevas mediciones de capacidad COBIT llegan al dashboard sin edición manual: "
    "n8n las envía de forma programada a la API de ingesta, que las guarda en la base compartida."
)

WORKFLOW_FILE = "workflow_inyeccion_datos.json"
WORKFLOW_PATH = os.path.join(os.path.dirname(__file__), "..", "n8n", WORKFLOW_FILE)

# ---------------------------------------------------------------------------
# Indicadores de la inyección
# ---------------------------------------------------------------------------
log_df = get_ingestion_log_df(limit=200)
cap_df = get_capability_df()
n8n_rows = int((cap_df["source"] == "n8n").sum())
procesos_n8n = cap_df.loc[cap_df["source"] == "n8n", "process_code"].nunique()

c1, c2, c3 = st.columns(3)
c1.metric("Inyecciones registradas (últimas 200)", len(log_df))
c2.metric("Mediciones aportadas por n8n", n8n_rows)
c3.metric(
    "Última inyección recibida (UTC)",
    log_df["received_at"].iloc[0][:16].replace("T", " ") if not log_df.empty else "Sin datos",
)
st.caption(f"Procesos COBIT con al menos una medición inyectada por n8n: {procesos_n8n}.")

st.divider()

# ---------------------------------------------------------------------------
# Flujo de datos
# ---------------------------------------------------------------------------
st.markdown("### Flujo de datos")
st.graphviz_chart(
    """
    digraph G {
        rankdir=LR;
        node [shape=box, style="rounded,filled", fillcolor="#eef3fb", fontname="Helvetica"];
        Fuentes [label="Fuente periódica\\n(Google Sheets / Forms /\\nnueva corrida del diagnóstico)"];
        n8n [label="n8n\\n(Schedule Trigger + HTTP Request)", fillcolor="#fde9d9"];
        API [label="API de ingesta\\n(FastAPI · api.py)", fillcolor="#e2f0d9"];
        DB [label="xumatech.db\\n(capability_history + ingestion_log)", shape=cylinder, fillcolor="#fff2cc"];
        Dash [label="Dashboard\\n(Streamlit)", fillcolor="#d9e2f3"];

        Fuentes -> n8n;
        n8n -> API [label="  POST /api/capability"];
        API -> DB -> Dash;
    }
    """
)

col_api, col_wf = st.columns(2)

with col_api:
    st.markdown("### Endpoint de ingesta")
    st.code(
        """POST /api/capability
Content-Type: application/json

{
  "process_code": "EDM01",     // código COBIT existente en process_catalog
  "level": 2.5,                // nivel de capacidad 0-5
  "period_date": "2027-02-15", // opcional; por defecto la fecha de hoy
  "source": "n8n"              // opcional; por defecto "n8n"
}

Respuesta 200: {"status": "inserted", "process_code": "EDM01", "period_date": "2027-02-15"}
Respuesta 400: process_code desconocido
Respuesta 422: level fuera del rango 0-5 o cuerpo inválido""",
        language="text",
    )
    st.caption(
        "Cada llamada inserta una fila en `capability_history` y deja constancia del payload en "
        "`ingestion_log`. `GET /api/health` permite verificar que la API está disponible."
    )

with col_wf:
    st.markdown("### Workflow de n8n")
    st.markdown(f"Archivo: `n8n/{WORKFLOW_FILE}`")
    if os.path.exists(WORKFLOW_PATH):
        with open(WORKFLOW_PATH, encoding="utf-8") as f:
            wf_raw = f.read()
        wf = json.loads(wf_raw)
        nodos = pd.DataFrame(
            [
                {
                    "Paso": i + 1,
                    "Nodo": n["name"],
                    "Tipo": n["type"].replace("n8n-nodes-base.", ""),
                }
                for i, n in enumerate(sorted(wf["nodes"], key=lambda n: n["position"][0]))
            ]
        )
        st.dataframe(nodos, width="stretch", hide_index=True)
        st.caption(
            "Programación trimestral. El nodo de fuente de datos es un ejemplo y debe reemplazarse "
            "por el origen real de las respuestas del diagnóstico; el nodo HTTP Request apunta por "
            "defecto a `http://127.0.0.1:8001/api/capability`."
        )
        st.download_button(
            f"Descargar {WORKFLOW_FILE}",
            wf_raw,
            file_name=WORKFLOW_FILE,
            mime="application/json",
        )
    else:
        st.error(f"No se encontró n8n/{WORKFLOW_FILE}.")

st.divider()

# ---------------------------------------------------------------------------
# Registro de inyecciones
# ---------------------------------------------------------------------------
st.markdown("### Últimas inyecciones recibidas (tabla `ingestion_log`)")
if log_df.empty:
    st.caption(
        "Aún no se ha recibido ninguna inyección de datos desde n8n. Esta tabla se llena "
        "automáticamente cuando la API recibe un POST en /api/capability."
    )
else:
    def _parse(payload):
        try:
            return json.loads(payload)
        except (TypeError, ValueError):
            return {}

    payload_cols = {"process_code": "Proceso", "level": "Nivel", "period_date": "Período", "source": "Origen"}
    detalle = pd.json_normalize(log_df["payload"].map(_parse).tolist()).reindex(columns=list(payload_cols))
    tabla = pd.concat(
        [log_df[["id", "received_at"]].rename(columns={"id": "ID", "received_at": "Recibido (UTC)"}),
         detalle.rename(columns=payload_cols)],
        axis=1,
    )
    st.dataframe(tabla, width="stretch", hide_index=True)
