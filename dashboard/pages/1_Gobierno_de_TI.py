import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from db import ensure_db, get_latest_capability_df

st.set_page_config(page_title="Gobierno de TI - COBIT 2019", layout="wide")
ensure_db()

st.title("Gobierno de TI — Niveles de capacidad COBIT 2019")
st.caption("Fuente: Diagnóstico de Control en TI COBIT 2019 (37 de los 40 objetivos; escala ISO/IEC 33000, 0-5).")

df = get_latest_capability_df()

domain_names = {
    "EDM": "EDM · Evaluar, Dirigir y Monitorear",
    "APO": "APO · Alinear, Planificar y Organizar",
    "BAI": "BAI · Construir, Adquirir e Implementar",
    "DSS": "DSS · Entregar, Dar Servicio y Soporte",
    "MEA": "MEA · Monitorear, Evaluar y Valorar",
}
df["Dominio"] = df["domain"].map(domain_names)

dominios_sel = st.multiselect(
    "Filtrar por dominio", options=list(domain_names.values()), default=list(domain_names.values())
)
df_f = df[df["Dominio"].isin(dominios_sel)]

col1, col2 = st.columns([3, 2])

with col1:
    st.markdown("#### Nivel de capacidad por proceso")
    fig = px.bar(
        df_f.sort_values(["domain", "process_code"]),
        x="process_code",
        y="level",
        color="Dominio",
        range_y=[0, 5],
        hover_data={"name_es": True, "level": ":.1f"},
        labels={"level": "Nivel de capacidad", "process_code": "Proceso"},
    )
    fig.update_layout(height=480)
    st.plotly_chart(fig, width="stretch")

with col2:
    st.markdown("#### Radar por dominio (promedio)")
    radar_df = df.groupby("Dominio")["level"].mean().reindex(list(domain_names.values()))
    fig2 = go.Figure()
    fig2.add_trace(
        go.Scatterpolar(
            r=list(radar_df.values) + [radar_df.values[0]],
            theta=list(radar_df.index) + [radar_df.index[0]],
            fill="toself",
            name="Nivel actual",
        )
    )
    fig2.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 5])),
        showlegend=False,
        height=480,
    )
    st.plotly_chart(fig2, width="stretch")

st.divider()
st.markdown("#### Detalle completo por proceso")
tabla = df_f[["process_code", "name_es", "Dominio", "level"]].rename(
    columns={"process_code": "Código", "name_es": "Proceso", "level": "Nivel de capacidad (0-5)"}
).sort_values(["Dominio", "Código"])


def resaltar(val):
    if val < 1:
        return "background-color:#f8d7da"
    if val < 2:
        return "background-color:#fff3cd"
    return "background-color:#d4edda"


st.dataframe(
    tabla.style.map(resaltar, subset=["Nivel de capacidad (0-5)"]),
    width="stretch",
    hide_index=True,
)

st.caption(
    "Rojo: nivel < 1 (incompleto/muy inicial) · Amarillo: nivel 1-2 (realizado de forma no estandarizada) · "
    "Verde: nivel ≥ 2 (gestionado o superior)."
)
