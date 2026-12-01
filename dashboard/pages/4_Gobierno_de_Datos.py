import plotly.express as px
import streamlit as st

from db import ensure_db, get_data_governance_df, get_latest_capability_df, get_awareness_df

st.set_page_config(page_title="Gobierno de Datos", layout="wide")
ensure_db()

st.title("Gobierno de Datos")
st.caption("APO14 (Gestionar Datos) + checklist complementario de prácticas de gobierno de datos.")

cap_df = get_latest_capability_df()
awa_df = get_awareness_df()
dg_df = get_data_governance_df()

apo14_cap = cap_df.loc[cap_df.process_code == "APO14", "level"].iloc[0]
apo14_awa = awa_df[awa_df.process_code == "APO14"].iloc[0]

status_map = {"Si": 1, "Sí": 1, "Parcial": 0.5, "No": 0}
dg_df["puntaje"] = dg_df["status"].map(status_map)
dg_pct = dg_df["puntaje"].mean() * 100

c1, c2, c3 = st.columns(3)
c1.metric("APO14 · Nivel de capacidad", f"{apo14_cap:.0f} / 5")
c2.metric("APO14 · Importancia percibida", f"{apo14_awa['importance']} / 5")
c3.metric("% Checklist de Gobierno de Datos completado", f"{dg_pct:.0f}%")

st.divider()

col1, col2 = st.columns([2, 3])
with col1:
    st.markdown("#### Estado del checklist")
    color_map = {"Sí": "#2e7d32", "Si": "#2e7d32", "Parcial": "#f9a825", "No": "#c62828"}
    fig = px.bar(
        dg_df.sort_values("puntaje"),
        x="puntaje",
        y="item",
        orientation="h",
        color="status",
        color_discrete_map=color_map,
        labels={"puntaje": "", "item": ""},
    )
    fig.update_layout(height=420, xaxis=dict(showticklabels=False, range=[0, 1]))
    st.plotly_chart(fig, width="stretch")

with col2:
    st.markdown("#### Detalle y evidencia")
    st.dataframe(
        dg_df[["item", "status", "notes"]].rename(
            columns={"item": "Ítem", "status": "Estado", "notes": "Observación"}
        ),
        width="stretch",
        hide_index=True,
        height=420,
    )

st.info(
    "Este tablero complementa el objetivo **APO14 - Gestionar Datos** de COBIT 2019 con una vista "
    "práctica de gobierno de datos (catálogo, calidad, propiedad, cumplimiento, linaje) pensada para "
    "evolucionar junto con el tablero 'Datos' del Dashboard Estratégico del CIO."
)
