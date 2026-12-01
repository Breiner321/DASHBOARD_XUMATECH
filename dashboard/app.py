import textwrap

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from db import (
    ensure_db,
    get_awareness_df,
    get_capability_df,
    get_data_governance_df,
    get_eis_df,
    get_kpi_catalog_df,
    get_latest_capability_df,
)

st.set_page_config(
    page_title="Gobierno de TI COBIT 2019 - XUMA-TECH",
    layout="wide",
)

ensure_db()

PAGE_GOBIERNO_TI = "pages/1_Gobierno_de_TI.py"
PAGE_PREDICCION = "pages/2_Prediccion_Tendencias.py"
PAGE_CRITICOS = "pages/3_Objetivos_Criticos.py"
PAGE_DATOS = "pages/4_Gobierno_de_Datos.py"

MINI_HEIGHT = 280
DOMAIN_NAMES = {
    "EDM": "EDM · Evaluar, Dirigir y Monitorear",
    "APO": "APO · Alinear, Planificar y Organizar",
    "BAI": "BAI · Construir, Adquirir e Implementar",
    "DSS": "DSS · Entregar, Dar Servicio y Soporte",
    "MEA": "MEA · Monitorear, Evaluar y Valorar",
}
STATUS_MAP = {"Si": 1, "Sí": 1, "Parcial": 0.5, "No": 0}


def mini_chart(fig, key: str, page: str):
    """Grafico en miniatura: un clic sobre cualquier elemento abre la pagina de detalle."""
    fig.update_layout(height=MINI_HEIGHT, margin=dict(l=10, r=10, t=10, b=10))
    event = st.plotly_chart(
        fig,
        width="stretch",
        key=key,
        on_select="rerun",
        selection_mode="points",
        config={"displayModeBar": False},
    )
    if event and event.selection and event.selection.points:
        st.switch_page(page)
    st.page_link(page, label="Ver detalle completo")


# ---------------------------------------------------------------------------
# Datos
# ---------------------------------------------------------------------------
cap_df = get_latest_capability_df()
hist_df = get_capability_df()
eis_df = get_eis_df()
awa_df = get_awareness_df()
dg_df = get_data_governance_df()
dg_df["puntaje"] = dg_df["status"].map(STATUS_MAP)

overall_level = cap_df["level"].mean()
pct_ge2 = (cap_df["level"] >= 2).mean() * 100
eis_pct = eis_df["score"].sum() / eis_df["max_score"].sum() * 100
dg_pct = dg_df["puntaje"].mean() * 100
crit_idx = awa_df["criticidad"].mean()

# ---------------------------------------------------------------------------
# Encabezado y KPIs
# ---------------------------------------------------------------------------
st.title("Dashboard Estratégico de Gobierno de TI — XUMA-TECH")
st.caption("Alineado con COBIT 2019 · EDM / APO / BAI / DSS / MEA")

st.subheader("Resumen ejecutivo")
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Nivel de madurez COBIT (0-5)", f"{overall_level:.2f}")
c2.metric("% Procesos con capacidad ≥ 2", f"{pct_ge2:.0f}%")
c3.metric("% Cumplimiento EIS", f"{eis_pct:.0f}%")
c4.metric("% Gobierno de Datos", f"{dg_pct:.0f}%")
c5.metric(
    "Índice de criticidad promedio",
    f"{crit_idx:.1f}",
    help="Importancia × Desempeño (mayor = más crítico). Escala 1-25.",
)

st.divider()
st.subheader("Panel de indicadores")
st.caption("Haga clic sobre cualquier barra o punto de un gráfico para abrir su detalle completo.")

# ---------------------------------------------------------------------------
# Fila 1: capacidad por dominio · cumplimiento EIS · tendencia
# ---------------------------------------------------------------------------
r1c1, r1c2, r1c3 = st.columns(3)

with r1c1, st.container(border=True):
    st.markdown("**Nivel de capacidad por dominio COBIT**")
    domain_avg = cap_df.groupby("domain")["level"].mean().reset_index().sort_values("domain")
    domain_avg["Dominio"] = domain_avg["domain"].map(DOMAIN_NAMES)
    fig = px.bar(
        domain_avg,
        x="domain",
        y="level",
        range_y=[0, 5],
        text_auto=".2f",
        color="level",
        color_continuous_scale="RdYlGn",
        range_color=[0, 4],
        hover_data={"Dominio": True, "domain": False},
        labels={"level": "Nivel promedio", "domain": ""},
    )
    fig.update_layout(coloraxis_showscale=False)
    mini_chart(fig, "mini_dominios", PAGE_GOBIERNO_TI)

with r1c2, st.container(border=True):
    st.markdown("**Cumplimiento EIS por sección**")
    eis_mini = eis_df.assign(seccion=eis_df["section"].map(lambda s: "<br>".join(textwrap.wrap(s, 24))))
    fig = px.bar(
        eis_mini,
        x="pct",
        y="seccion",
        orientation="h",
        range_x=[0, 100],
        text_auto=".0f",
        color="pct",
        color_continuous_scale="RdYlGn",
        range_color=[0, 100],
        hover_data={"section": True, "seccion": False},
        labels={"pct": "% cumplimiento", "seccion": "", "section": "Sección"},
    )
    fig.update_layout(
        coloraxis_showscale=False,
        yaxis={"categoryorder": "total ascending", "automargin": True, "tickfont": {"size": 10}},
    )
    mini_chart(fig, "mini_eis", PAGE_GOBIERNO_TI)

with r1c3, st.container(border=True):
    st.markdown("**Tendencia y predicción del nivel global**")
    serie = hist_df.groupby("period_date")["level"].mean().reset_index().sort_values("period_date")
    y = serie["level"].values
    fig = go.Figure(
        go.Scatter(x=serie["period_date"], y=y, mode="lines+markers", name="Histórico", line=dict(width=3))
    )
    if len(serie) >= 2:
        n_forecast = 2
        coeffs = np.polyfit(np.arange(len(serie)), y, 1)
        future_y = np.clip(np.polyval(coeffs, np.arange(len(serie), len(serie) + n_forecast)), 0, 5)
        future_dates = pd.date_range(serie["period_date"].iloc[-1], periods=n_forecast + 1, freq="90D")[1:]
        fig.add_trace(
            go.Scatter(
                x=[serie["period_date"].iloc[-1]] + list(future_dates),
                y=[y[-1]] + list(future_y),
                mode="lines+markers",
                name="Pronóstico",
                line=dict(width=3, dash="dash"),
            )
        )
    fig.update_layout(
        yaxis=dict(title="Nivel (0-5)", range=[0, 5]),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0),
    )
    mini_chart(fig, "mini_tendencia", PAGE_PREDICCION)

# ---------------------------------------------------------------------------
# Fila 2: matriz de objetivos críticos · checklist de gobierno de datos
# ---------------------------------------------------------------------------
r2c1, r2c2 = st.columns(2)

with r2c1, st.container(border=True):
    st.markdown("**Matriz de objetivos críticos (importancia vs. desempeño)**")
    fig = px.scatter(
        awa_df,
        x="importance",
        y="performance",
        color="domain",
        size="criticidad",
        hover_data={"process_code": True, "name_es": True},
        labels={
            "importance": "Importancia (1-5)",
            "performance": "Desempeño (1=muy bien, 5=mal)",
            "domain": "Dominio",
        },
    )
    fig.add_vline(x=3.5, line_dash="dot", line_color="gray")
    fig.add_hline(y=3.5, line_dash="dot", line_color="gray")
    fig.update_xaxes(range=[0.5, 5.5])
    fig.update_yaxes(range=[0.5, 5.5])
    fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, title_text=""))
    mini_chart(fig, "mini_criticos", PAGE_CRITICOS)

with r2c2, st.container(border=True):
    st.markdown("**Checklist de gobierno de datos**")
    color_map = {"Sí": "#2e7d32", "Si": "#2e7d32", "Parcial": "#f9a825", "No": "#c62828"}
    # En la miniatura cada item ocupa una barra completa coloreada por estado, para que
    # tambien los items en "No" (puntaje 0) sean visibles y se puedan seleccionar.
    fig = px.bar(
        dg_df.sort_values("puntaje").assign(barra=1),
        x="barra",
        y="item",
        orientation="h",
        color="status",
        text="status",
        color_discrete_map=color_map,
        hover_data={"barra": False, "notes": True},
        labels={"barra": "", "item": "", "status": "Estado", "notes": "Observación"},
    )
    fig.update_traces(textposition="inside", insidetextanchor="middle", textangle=0)
    fig.update_layout(
        xaxis=dict(showticklabels=False, showgrid=False, range=[0, 1]),
        yaxis=dict(automargin=True, tickfont=dict(size=10)),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, title_text=""),
    )
    mini_chart(fig, "mini_datos", PAGE_DATOS)

# ---------------------------------------------------------------------------
# Catálogo de KPIs
# ---------------------------------------------------------------------------
st.divider()
st.markdown("### Catálogo de KPIs, dueños y periodicidad de revisión")
kpi_df = get_kpi_catalog_df().rename(
    columns={
        "kpi_name": "KPI",
        "domain": "Dominio",
        "description": "Descripción",
        "periodicidad": "Periodicidad",
        "responsable": "Responsable",
        "meta": "Meta",
    }
)
st.dataframe(kpi_df, width="stretch", hide_index=True)
