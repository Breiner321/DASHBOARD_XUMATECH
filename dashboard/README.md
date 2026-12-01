# Dashboard Estratégico de Gobierno de TI — COBIT 2019 · XUMA-TECH

Dashboard interactivo en Python (Streamlit) que consolida los tres diagnósticos COBIT 2019
ya diligenciados para XUMA-TECH:

- `04 - EIS - IT Governance Self-Assessment.xlsx` (apoyo ejecutivo/liderazgo)
- `Diagnostico_Control_TI_COBIT_2019.xlsx` (nivel de capacidad 0-5, 37 de 40 procesos)
- `COBIT 2019_Management-Awareness-Diagnostic_v1.0.xls` (importancia/desempeño, 40 objetivos)

y añade: predicción de tendencias, matriz de objetivos críticos, un tablero de gobierno de
datos, y un flujo de automatización con **n8n** para inyectar datos periódicos de forma
automática.

## Estructura del proyecto

```
dashboard/
├── app.py                        # Panel principal: KPIs + miniaturas navegables de cada página
├── pages/
│   ├── 1_Gobierno_de_TI.py       # Nivel de capacidad por proceso/dominio (EDM/APO/BAI/DSS/MEA)
│   ├── 2_Prediccion_Tendencias.py# Predicción basada en comportamiento histórico
│   ├── 3_Objetivos_Criticos.py   # Matriz Importancia vs. Desempeño
│   ├── 4_Gobierno_de_Datos.py    # APO14 + checklist de gobierno de datos
│   └── 5_Automatizacion_n8n.py   # Inyección periódica vía n8n: endpoint, workflow e ingestion_log
├── db.py                         # Capa de acceso a datos (SQLite), compartida por app y API
├── api.py                        # API FastAPI de ingesta de datos para n8n
├── data/
│   └── seed_data.py              # Crea data/xumatech.db con los datos ya evaluados
├── n8n/
│   └── workflow_inyeccion_datos.json
├── requirements.txt
└── README.md
```

## Cómo correrlo localmente

```powershell
python -m pip install -r requirements.txt
python data/seed_data.py                         # crea data/xumatech.db (una sola vez)

# Terminal 1
python -m streamlit run app.py                   # dashboard -> http://localhost:8501

# Terminal 2 (para la inyección de datos con n8n)
python -m uvicorn api:app --reload --port 8001   # API -> http://localhost:8001

# Terminal 3 (n8n local, requiere Node.js)
npx n8n                                          # editor -> http://localhost:5678
```

Si vuelves a correr `python data/seed_data.py`, se reinicia la base de datos desde cero
(borra lo inyectado por n8n). Para desarrollo normal no hace falta volver a correrlo.

## Integración con n8n

1. Abre tu instancia de n8n → **Import from File** → selecciona `n8n/workflow_inyeccion_datos.json`
   (también se puede descargar desde la página **Automatización n8n** del propio dashboard).
2. Ajusta la URL del nodo *HTTP Request* para que apunte a donde quede corriendo `api.py`
   (por defecto asume `http://127.0.0.1:8001`; se usa la IP y no `localhost` porque n8n resuelve `localhost` por IPv6 y uvicorn escucha solo en IPv4; en producción sería la URL pública del servicio).
3. En el workflow de inyección, reemplaza el nodo "Fuente de datos (reemplazar)" por el
   origen real de las respuestas periódicas (Google Sheets, Google Forms, Typeform, otra
   hoja de cálculo, etc.).

La API y el dashboard comparten el mismo archivo `data/xumatech.db`: cualquier dato que
n8n inyecte vía `POST /api/capability` aparece inmediatamente en el dashboard, sin tocar
ningún Excel ni reiniciar nada.

## Supuestos y transparencia de los datos

- **Historial para la predicción:** hoy solo existe una medición real por proceso (el
  diagnóstico ya entregado). Para poder mostrar una tendencia desde el primer día, se generó
  un historial sintético de 3 trimestres anteriores que converge al valor real actual
  (`source = synthetic_baseline` en la tabla `capability_history`, vs. `real_assessment`/`n8n`
  para mediciones reales). Esto se explica también dentro de la página **Predicción de
  Tendencias** del dashboard.
- **Gobierno de Datos:** el checklist adicional (catálogo, calidad, propietarios, cumplimiento,
  MDM, linaje) es un complemento razonado al objetivo APO14, consistente con el resto de
  diagnósticos de esta sesión; ajústalo libremente en `data/seed_data.py` (tabla
  `DATA_GOVERNANCE`) si tienes evidencia distinta.
- **Catálogo de KPIs:** periodicidad, responsable y meta son una propuesta inicial razonable
  (tabla `KPI_CATALOG` en `data/seed_data.py`); edítala para que refleje lo que XUMA-TECH
  decida formalmente.

## Modelo de predicción

`pages/2_Prediccion_Tendencias.py` ajusta una regresión lineal simple (`numpy.polyfit`,
grado 1) sobre los puntos históricos de cada proceso/dominio y proyecta de 1 a 4 trimestres
hacia adelante, acotando el resultado entre 0 y 5. Es deliberadamente simple e interpretable
para un comité directivo; cuando haya más historial real se puede sustituir por suavizado
exponencial o ARIMA sin tocar el resto del dashboard (todo pasa por `get_capability_df()`
en `db.py`).

## Despliegue

Para que el comité pueda verlo sin instalar nada localmente, el `app.py` puede publicarse
tal cual en [Streamlit Community Cloud](https://streamlit.io/cloud) (gratis para repos
públicos/privados pequeños) o en cualquier servidor con Python 3.11+. La API (`api.py`)
necesita quedar accesible por HTTP desde donde corra n8n (puede ser el mismo servidor, un
contenedor aparte, o un servicio como Render/Railway).
