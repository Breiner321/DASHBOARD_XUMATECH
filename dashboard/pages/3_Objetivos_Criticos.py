import plotly.express as px
import streamlit as st

from db import ensure_db, get_awareness_df

st.set_page_config(page_title="Objetivos Críticos del Sistema", layout="wide")
ensure_db()

st.title("Objetivos críticos del sistema")
st.caption(
    "Fuente: COBIT 2019 Management Awareness Diagnostic. Importancia (1-5) vs. Desempeño "
    "(1=muy bien ... 5=mal o no se sabe). Un objetivo es crítico cuando es muy importante "
    "y además se ejecuta mal o no se conoce su desempeño."
)

df = get_awareness_df()

col1, col2 = st.columns([3, 2])

with col1:
    st.markdown("#### Matriz Importancia vs. Desempeño")
    fig = px.scatter(
        df,
        x="importance",
        y="performance",
        text="process_code",
        color="domain",
        size="criticidad",
        hover_data={"name_es": True, "accountable": True, "formal": True, "audited": True},
        labels={"importance": "Importancia (1-5)", "performance": "Desempeño (1=muy bien, 5=mal)"},
    )
    fig.update_traces(textposition="top center")
    fig.add_vline(x=3.5, line_dash="dot", line_color="gray")
    fig.add_hline(y=3.5, line_dash="dot", line_color="gray")
    fig.add_annotation(x=4.75, y=4.85, text="ZONA CRÍTICA<br>(alta importancia, mal desempeño)",
                        showarrow=False, font=dict(color="crimson", size=12))
    fig.update_xaxes(range=[0.5, 5.5])
    fig.update_yaxes(range=[0.5, 5.5])
    fig.update_layout(height=560)
    st.plotly_chart(fig, width="stretch")

with col2:
    st.markdown("#### Top objetivos críticos")
    criticos = df[(df["importance"] >= 4) & (df["performance"] >= 4)].sort_values(
        "criticidad", ascending=False
    )
    st.dataframe(
        criticos[["process_code", "name_es", "importance", "performance", "accountable"]].rename(
            columns={
                "process_code": "Código",
                "name_es": "Objetivo",
                "importance": "Importancia",
                "performance": "Desempeño",
                "accountable": "Responsable",
            }
        ),
        width="stretch",
        hide_index=True,
        height=560,
    )

st.divider()
st.markdown("#### ¿Quién ejecuta cada objetivo y qué tan formal es?")
tabla = df[["process_code", "name_es", "who", "audited", "formal", "accountable"]].rename(
    columns={
        "process_code": "Código",
        "name_es": "Objetivo",
        "who": "Quién lo hace",
        "audited": "Auditado",
        "formal": "Formalidad",
        "accountable": "Responsable",
    }
)
st.dataframe(tabla, width="stretch", hide_index=True)
