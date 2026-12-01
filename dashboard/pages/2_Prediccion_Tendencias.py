import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from db import ensure_db, get_capability_df

st.set_page_config(page_title="Predicción de Tendencias", layout="wide")
ensure_db()

st.title("Predicción de comportamientos futuros")
st.caption(
    "Proyección basada en el comportamiento histórico de cada proceso (regresión lineal simple "
    "sobre los puntos disponibles)."
)

st.warning(
    "**Nota de transparencia:** hoy solo existe **una medición real** (este diagnóstico). "
    "Los 3 períodos anteriores que ves en el gráfico son una **línea base sintética** "
    "(`source = synthetic_baseline`) generada únicamente para poder mostrar una tendencia desde "
    "el primer día. En cuanto el flujo de n8n empiece a inyectar mediciones periódicas reales "
    "(`source = n8n` / `real_assessment`), el pronóstico se recalculará automáticamente solo con "
    "datos reales y esta nota desaparecerá de forma natural a medida que acumules historial."
)

df = get_capability_df()

domain_names = {
    "EDM": "EDM · Evaluar, Dirigir y Monitorear",
    "APO": "APO · Alinear, Planificar y Organizar",
    "BAI": "BAI · Construir, Adquirir e Implementar",
    "DSS": "DSS · Entregar, Dar Servicio y Soporte",
    "MEA": "MEA · Monitorear, Evaluar y Valorar",
}
df["Dominio"] = df["domain"].map(domain_names)

modo = st.radio("Nivel de análisis", ["Promedio global", "Promedio por dominio", "Proceso individual"], horizontal=True)

if modo == "Promedio global":
    serie = df.groupby("period_date")["level"].mean().reset_index()
    serie["etiqueta"] = "Promedio global COBIT"
    series_list = [serie]
elif modo == "Promedio por dominio":
    dominio_sel = st.selectbox("Dominio", list(domain_names.values()))
    sub = df[df["Dominio"] == dominio_sel]
    serie = sub.groupby("period_date")["level"].mean().reset_index()
    serie["etiqueta"] = dominio_sel
    series_list = [serie]
else:
    proc_sel = st.selectbox(
        "Proceso",
        sorted(df["process_code"].unique()),
        format_func=lambda c: f"{c} - {df[df.process_code == c]['name_es'].iloc[0]}",
    )
    sub = df[df["process_code"] == proc_sel]
    serie = sub[["period_date", "level"]].copy()
    serie["etiqueta"] = proc_sel
    series_list = [serie]

n_forecast = st.slider("Períodos a proyectar hacia adelante (trimestres)", 1, 4, 2)

fig = go.Figure()
for serie in series_list:
    serie = serie.sort_values("period_date").reset_index(drop=True)
    x_numeric = np.arange(len(serie))
    y = serie["level"].values

    fig.add_trace(
        go.Scatter(
            x=serie["period_date"],
            y=y,
            mode="lines+markers",
            name=f"{serie['etiqueta'].iloc[0]} (histórico)",
            line=dict(width=3),
        )
    )

    if len(serie) >= 2:
        coeffs = np.polyfit(x_numeric, y, 1)
        future_x = np.arange(len(serie), len(serie) + n_forecast)
        future_y = np.clip(np.polyval(coeffs, future_x), 0, 5)
        future_dates = pd.date_range(
            serie["period_date"].iloc[-1], periods=n_forecast + 1, freq="90D"
        )[1:]

        fig.add_trace(
            go.Scatter(
                x=[serie["period_date"].iloc[-1]] + list(future_dates),
                y=[y[-1]] + list(future_y),
                mode="lines+markers",
                name=f"{serie['etiqueta'].iloc[0]} (pronóstico)",
                line=dict(width=3, dash="dash"),
            )
        )

        tendencia = "Mejorando" if coeffs[0] > 0.02 else ("Empeorando" if coeffs[0] < -0.02 else "Estable")
        st.metric(
            f"Tendencia detectada — {serie['etiqueta'].iloc[0]}",
            tendencia,
            delta=f"{coeffs[0]:+.2f} niveles/trimestre",
        )

fig.update_layout(
    yaxis=dict(title="Nivel de capacidad (0-5)", range=[0, 5]),
    xaxis_title="Período",
    height=500,
    legend=dict(orientation="h", yanchor="bottom", y=1.02),
)
st.plotly_chart(fig, width="stretch")

st.markdown(
    """
    **Cómo funciona el modelo:** se ajusta una regresión lineal (`numpy.polyfit`, grado 1) sobre los
    puntos históricos disponibles por proceso/dominio y se extrapola `n` períodos hacia adelante,
    acotando el resultado entre 0 y 5. Es intencionalmente simple (línea base interpretable para un
    comité directivo); a medida que haya más historial real inyectado por n8n, se puede reemplazar
    por un modelo de suavizado exponencial o ARIMA sin cambiar el resto del dashboard.
    """
)
