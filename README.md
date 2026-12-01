# Gobierno de TI, Datos e IA - XUMA-TECH (COBIT 2019)

Aplicación Flask + SQLite + Chart.js para visualizar los diagnósticos COBIT 2019 de XUMA-TECH y tomar decisiones a partir de ellos:
vista unificada CIO/CTO con los pilares TI, Datos e IA, predicción, objetivos críticos, simulador "qué pasaría si", gobierno de datos, gobierno de IA, KPIs y alertas alimentadas por n8n.

> La carpeta `dashboard/` contiene una versión anterior (Streamlit) que no se usa. El proyecto actual vive en la raíz.

## Estructura

```
run.py                      Punto de entrada único (python run.py)
requirements.txt
cobit_dashboard/            Paquete Flask (app factory create_app())
  __init__.py               create_app(): config, base de datos y blueprints
  config.py                 Rutas y umbrales (alertas, criticidad), configurables por variables de entorno
  db.py                     sqlite3 de la librería estándar; siembra automática si la base no existe
  api.py                    Blueprint /api (ingestión n8n, alertas, simulador, decisiones, salud)
  views.py                  Blueprint de páginas HTML
  services/                 Lógica: analytics (regresión, críticos, simulación), alerts, decisions, governance,
                            ai_governance (checklist de IA, inventario de modelos y su bitácora)
  templates/                Plantillas Jinja2
  static/                   CSS y helpers de Chart.js
data/
  seed_data.py              Siembra la base desde los Excel. Importable SIN Flask
  schema.sql                Esquema SQLite
  periods.py                Utilidades de periodos trimestrales
  source/                   Los tres diagnósticos originales
  cobit_xumatech.db         Base generada
n8n/workflow_inyeccion_capacidad.json   Workflow para importar en n8n
tests/test_app.py           Verificación end-to-end (cliente de pruebas de Flask)
```

## Páginas

| Ruta | Contenido |
|---|---|
| `/` | **Vista CIO/CTO**: semáforo y KPI principal de los pilares TI, Datos e IA, y lista combinada de objetivos críticos |
| `/panel-ti` | Panel de TI (el inicio anterior): madurez global, críticos, proyección y gobierno de datos |
| `/gobierno-ti` | Los 40 objetivos: nivel, meta, importancia, desempeño, formalidad, auditoría, responsable, trazabilidad del sembrado |
| `/proceso/<código>` | Detalle de un objetivo: historial, proyección y mediciones |
| `/criticos` | Matriz importancia frente a desempeño o nivel, y tabla de críticos con acceso al simulador |
| `/prediccion` | Regresión lineal por objetivo, dominio o global (1 a 4 periodos) |
| `/simulador` | "Qué pasaría si": impacto inmediato frente al escenario base, sin guardar nada |
| `/gobierno-datos` | Checklist APO14 editable |
| `/gobierno-ia` | Checklist de madurez de IA (0 a 4) en 7 categorías e inventario de modelos de IA (datos ilustrativos) |
| `/kpis` | Catálogo de KPIs con periodicidad, responsable y meta editables (se ocultan los de EIS, decisiones y alertas) |
| `/vista/ejecutivo`, `/vista/analista` | Cambia el tipo de vista (cookie) y vuelve a la página anterior |

## Vista ejecutiva y vista analista

El selector **Vista: Ejecutiva | Analista** del menú lateral guarda la preferencia en la cookie `vista` (1 año). Sin cookie, o con un valor inválido, se usa la vista **ejecutiva**.

- **Ejecutiva** (por defecto): menú Vista CIO/CTO, Panel de TI, Objetivos Criticos, Gobierno de IA y Simulador. La vista CIO/CTO muestra los tres pilares y los 8 pendientes más urgentes; Gobierno de IA muestra el checklist y el inventario.
- **Analista**: lo mismo con más detalle. En la vista CIO/CTO, la lista combinada completa con su detalle, las secciones EIS, el checklist de datos, la madurez de IA por categoría y las alertas abiertas de ambas bitácoras; en Gobierno de IA, la escala, las alertas y la bitácora de ingesta; en el Panel de TI, cuatro gráficos. Menú: Vista CIO/CTO, Panel de TI, Gobierno de TI, Prediccion de Tendencias, Objetivos Criticos, Gobierno de Datos, Gobierno de IA, Simulador y KPIs.

Semáforo (`semaphore(value, warn, good, scale=None)` en `cobit_dashboard/services/analytics.py`): rojo "Critico" si el valor es menor que `warn`, ámbar "En progreso" si es menor que `good` y verde "Adecuado" en otro caso. Con `scale`, el valor se convierte primero en porcentaje de esa escala (se usa para la madurez de IA, 0 a 4).

| Indicador | Rojo si es menor que | Verde desde |
|---|---|---|
| Madurez global (0 a 5) | 2 | 3,5 |
| Madurez proyectada a 4 periodos (0 a 5) | 2 | 3,5 |
| Gobierno de datos (%) | 50 | 75 |
| Autoevaluación EIS (%) | 50 | 75 |
| Madurez de IA, por categoría y promedio (0 a 4, `scale=4`) | 50 % (nivel 2) | 75 % (nivel 3) |

Objetivos críticos: rojo "Atencion" si hay al menos uno, verde si no hay ninguno.

## Vista CIO/CTO (inicio)

El inicio (`/`) es la vista unificada: entrar al sitio lleva directo a los tres pilares, sin redirecciones, y el panel de TI anterior sigue en `/panel-ti`.

| Pilar | KPI principal | Indicador secundario |
|---|---|---|
| TI | Madurez global de capacidad: 1,11 sobre 36 objetivos medidos | Autoevaluación EIS: 32/62 = 51,6 % |
| Datos | Cobertura ponderada del checklist APO14 | Controles en "No cumple" |
| IA | Madurez promedio de las 7 categorías (0 a 4) | Modelos de riesgo alto en producción |

La lista combinada de objetivos críticos junta: los 21 objetivos COBIT con importancia ≥ 4 y nivel ≤ 1 o desempeño ≥ 4 (escala 1 bien, 5 mal), los controles de datos en "No cumple" y las categorías de IA con nivel menor a 2.

## Gobierno de IA

`/gobierno-ia` evalúa siete categorías en una escala de madurez 0 a 4 (0 Inexistente, 1 Inicial, 2 Definido, 3 Gestionado, 4 Optimizado): MLOps, Versionado, Monitoreo y Drift, Explicabilidad, Auditoría y Fairness, Sesgos y Robustez, y Seguridad. Incluye el inventario de modelos (modelo, propósito, dueño, riesgo, estado y última revisión de sesgo/drift).

> **Datos ilustrativos.** Los diagnósticos de XUMA-TECH no evalúan IA. Los niveles iniciales y el inventario son ejemplos plausibles y la página lo indica.

Persistencia con el mismo patrón que la capacidad: `insert_ai_governance_snapshot()` (en `services/ai_governance.py`) guarda la medición en `ai_governance_snapshots`, evalúa las reglas contra la medición anterior y deja la fila en su propia bitácora `ai_governance_log`. Reglas: el nivel baja a 0 o 1 desde un nivel mayor, o retrocede 1 o más. La línea base ilustrativa queda en la bitácora pero no genera alertas. Las tablas se crean solas al arrancar (también en bases anteriores).

## Secciones que no se muestran en la web

Por decisión de diseño, la interfaz **no** incluye la bitácora de decisiones, el formulario de registro de mediciones, la página de automatización ni el autodiagnóstico de apoyo ejecutivo (EIS). Lo que sigue funcionando por detrás:

- **Automatización**: n8n inyecta las mediciones con `POST /api/capability`, las alertas se registran en `ingestion_log`, se consultan con `GET /api/alerts` y el workflow las envía por correo. Las mediciones nuevas aparecen en el historial, la predicción y los promedios.
- **Datos**: las tablas `decisions`, `eis_sections` y `eis_questions` siguen en la base y se siguen sembrando desde los Excel; `GET/POST /api/decisions` sigue disponible.
- Para volver a mostrar alguna sección hay que restaurar su ruta, su plantilla y su entrada en el menú (`NAV_EJECUTIVO` / `NAV_ANALISTA` en `cobit_dashboard/__init__.py`). Los KPIs ocultos se controlan con `HIDDEN_KPI_METRICS` en `services/governance.py`.

## API

| Método y ruta | Uso |
|---|---|
| `GET /api/health` | Estado y conteos |
| `POST /api/capability` | Inyecta una medición: `{"process_code": "APO14", "level": 1.5, "source": "n8n", "period": "2027-Q1", "note": "..."}`. `period`, `note` y `measured_at` son opcionales; `source` es `n8n` o `api`. Responde `alert_triggered` y `alert` |
| `GET /api/alerts?status=open\|all` | Alertas disparadas por el pipeline |
| `POST /api/alerts/<id>/ack` | Marca una alerta como atendida |
| `POST /api/simulate` | `{"process_code": "EDM02", "level": 3, "horizon": 4}`. No escribe en la base |
| `GET/POST /api/decisions` | Lista o crea decisiones |
| `GET /api/processes`, `GET /api/forecast/<código>?horizon=n` | Datos de consulta |
| `GET /api/ai-governance` | Categorías de IA con nivel y semáforo, inventario de modelos y alertas abiertas |
| `POST /api/ai-governance` | Registra una medición de IA: `{"category": "DRIFT", "level": 2, "source": "n8n"}`. Categorías: `MLOPS`, `VERSION`, `DRIFT`, `EXPLAIN`, `FAIRNESS`, `ROBUST`, `SECURITY` |

Si define la variable `DASHBOARD_API_KEY`, los POST de la API exigen el encabezado `X-API-Key` con ese valor.

## Alertas: eventos del pipeline, no recálculo del estado

Una alerta se registra en `ingestion_log` **solo cuando llega una medición** por la API (normalmente desde n8n) que cumple una regla:

- **Zona crítica**: importancia ≥ 4 y nivel nuevo ≤ 1, cuando la medición anterior estaba por encima de 1 o no existía. Volver a reportar un nivel que ya era bajo no es un evento nuevo.
- **Regresión**: el nivel cae 1 o más frente a la medición anterior.

Una medición que cumple ambas reglas genera una sola alerta. Con la base recién sembrada `GET /api/alerts` devuelve 0 alertas. La vista de "todo lo que está mal ahora" es `/criticos`. Los umbrales se ajustan en `cobit_dashboard/config.py` o con las variables `ALERT_HIGH_IMPORTANCE`, `ALERT_LOW_LEVEL` y `ALERT_REGRESSION_DELTA`.

## Datos: qué sale de los Excel y qué es supuesto

**Extraído de los archivos (`data/seed_data.py`):**

- Awareness (`.xls`, leído con xlrd): los 40 objetivos con código y nombre en inglés, importancia, desempeño, quién lo ejecuta, auditado, formalidad y responsable.
- Diagnóstico de control de TI (`.xlsx`): nivel de capacidad 0 a 5 y observación de brecha. Periodo real: 2026-Q4 (fecha del diagnóstico: 2026-11-13).
- EIS (`.xlsx`): 31 preguntas en 5 secciones con respuesta y comentario. Puntaje Sí = 2, Parcial = 1, No = 0, que da 32/62, el mismo resultado que la hoja `Validation`. Nivel evaluado: 2 (`Results!J4`).

**Discrepancias encontradas en el diagnóstico de capacidad:** el archivo trae 37 filas, no 40, y desde APO09 sus códigos no coinciden con el nombre evaluado. Cada fila se asignó **por el nombre evaluado**, porque la observación describe ese nombre:

| Fila del Excel | Se asignó a |
|---|---|
| APO09 "Gestionar proveedores" | APO10 |
| APO10 "Gestionar calidad" | APO11 |
| APO11 "Gestionar riesgos" | APO12 |
| APO12 "Gestionar seguridad" | APO13 |
| MEA02 "Supervisar cumplimiento" | MEA03 |
| MEA03 "Supervisar sistema de control interno" | MEA02 |
| BAI11 "Gestionar problemas" | Duplica DSS03, se descarta |

Quedan **sin nivel de capacidad: APO09, APO14, BAI11 y MEA04**. No se les inventa un valor: aparecen como "Sin diagnóstico", quedan fuera de los promedios y empiezan a tener historial cuando se les inyecta una medición. Si prefiere asignar por código, edite `CAPABILITY_KEYWORD_RULES` en `data/seed_data.py` y vuelva a sembrar. La tabla `seed_notes` y la página `/gobierno-ti` muestran esta trazabilidad.

**Supuestos (ajustables):**

| Supuesto | Dónde se cambia |
|---|---|
| Historial sintético de 3 trimestres (2026-Q1 a Q3), determinista por código, que converge al valor real. Patrones: mejora 50 %, estable 30 %, leve deterioro 20 %. Marcado `source = synthetic_baseline` y dibujado en gris discontinuo | `SYNTHETIC_PERIODS` y `synthetic_history()` en `seed_data.py` |
| Nivel meta: 3 para importancia ≥ 4 y 2 para el resto | `target_level()` en `seed_data.py` |
| Desempeño del awareness invertido para graficar (6 - valor; original: 1 muy bien, 5 mal) | `analytics.load_processes()` |
| Criticidad: importancia 5 (crítico) o 4 (atención) con nivel ≤ 1 o desempeño ≥ 4 | `config.py` |
| Nombres en español de los 40 objetivos (catálogo oficial COBIT 2019) | `NAMES_ES` en `seed_data.py` |
| Catálogo de 13 KPIs: periodicidad, responsable y meta | `KPI_CATALOG` o la página `/kpis` |
| Checklist de 16 controles de gobierno de datos. Estado inicial distinto de "No evaluado" solo donde hay evidencia: formalidad y auditoría de APO14, pregunta EIS de estandarización de datos y niveles de DSS04, DSS05 y MEA03 | `data_governance_catalog()` o la página `/gobierno-datos` |

## Ejecución en Windows PowerShell (desde cero)

```powershell
cd C:\Users\Breia\REPOSITORIOS\DASHBOARD_XUMATECH
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m data.seed_data
python run.py
```

Abra http://127.0.0.1:5000. Si PowerShell bloquea `Activate.ps1`, ejecute antes `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

- Sembrar es opcional: si la base no existe, la app la crea al arrancar. `python -m data.seed_data` (o `python run.py --reseed`) la **recrea desde cero** y borra decisiones e inyecciones.
- Para que n8n en Docker alcance el servidor: `python run.py --host 0.0.0.0`.
- Pruebas: `python -m unittest -v tests.test_app`.

Inyectar una medición de prueba:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/api/capability -ContentType 'application/json' -Body '{"process_code":"EDM01","level":1,"source":"api"}'
Invoke-RestMethod http://127.0.0.1:5000/api/alerts
```

Arranque de producción: en Render se usa `gunicorn run:app --bind 0.0.0.0:$PORT` (Procfile y `render.yaml`). gunicorn **no funciona en Windows nativo** (depende de `fcntl`, propio de Linux y macOS). Para probarlo en local hace falta WSL o Linux (`gunicorn run:app --bind 127.0.0.1:8777`). En Windows sin WSL, el servidor WSGI equivalente es waitress: `pip install waitress` y `waitress-serve --listen=127.0.0.1:8777 run:app`.

## Publicar el dashboard en internet (Render)

Así el evaluador solo abre una URL, sin instalar nada. Los pasos detallados están en `docs/administracion/despliegue-render.md`.

1. **GitHub** (cuenta `Breiner321`). Con GitHub Desktop: *File > Add local repository* > `C:\Users\Breia\REPOSITORIOS\DASHBOARD_XUMATECH` > *Publish repository* (nombre `DASHBOARD_XUMATECH`; puede dejarlo público). O por consola, después de crear el repositorio vacío en github.com:
   ```powershell
   git remote add origin https://github.com/Breiner321/DASHBOARD_XUMATECH.git
   git push -u origin main
   ```
2. **Render**: cree la cuenta en https://render.com entrando con GitHub y autorice el repositorio.
3. **New > Blueprint**, elija `DASHBOARD_XUMATECH`. Render lee `render.yaml` y propone el servicio `dashboard-cobit-xumatech` (plan free). Pulse **Deploy Blueprint**.
4. Al terminar, la URL pública es `https://dashboard-cobit-xumatech.onrender.com` (o con un sufijo si ese nombre ya está tomado). `autoDeploy: true` publica de nuevo con cada `git push`.

Qué hace `render.yaml`: fija `PYTHON_VERSION`, instala `requirements.txt`, **recrea la base desde los Excel en el build** (`python -m data.seed_data`), arranca `gunicorn run:app --bind 0.0.0.0:$PORT` y revisa `/api/health`. Al arrancar, la app crea las tablas de Gobierno de IA si faltan. `run.py` no activa debug en producción: gunicorn importa `app` y nunca ejecuta el bloque `__main__`.

Variables de entorno (sección **Environment** del servicio):

| Variable | Valor | Para qué |
|---|---|---|
| `PYTHON_VERSION` | `3.12.8` (fijada en `render.yaml`) | Versión de Python del build |
| `FLASK_SECRET_KEY` | generada por Render | Firma de la sesión (mensajes flash) |
| `DASHBOARD_API_KEY` | generada por Render | Protege los POST de `/api`; n8n debe enviar el mismo valor en `X-API-Key`. Cópiela desde **Environment** |
| `COBIT_DB_PATH` | sin definir | Solo si se agrega un disco persistente |
| `ALERT_HIGH_IMPORTANCE`, `ALERT_LOW_LEVEL`, `ALERT_REGRESSION_DELTA` | sin definir | Umbrales de alerta (opcional) |

**Limitaciones del plan gratuito:**

- El servicio **se duerme tras unos 15 minutos sin visitas**. La primera carga después de eso tarda entre 30 y 50 segundos. Conviene abrir la URL un minuto antes de una presentación.
- **El disco es efímero.** Cada despliegue y cada reinicio parten de la base sembrada en el build. Las mediciones, ediciones y alertas registradas después se pierden en el siguiente reinicio. Para conservarlas hay que agregar un Persistent Disk (plan de pago) apuntando `COBIT_DB_PATH` a ese disco, o migrar a una base de datos administrada.

## n8n

1. Con Node.js 18 o superior: `npx n8n` (o Docker: `docker run -it --rm -p 5678:5678 docker.n8n.io/n8nio/n8n`).
2. Abra http://localhost:5678 y cree la cuenta de propietario local.
3. **Workflows > Create workflow**, menú **...** (arriba a la derecha) > **Import from File...** y elija `n8n/workflow_inyeccion_capacidad.json`.
4. Ajuste los nodos:
   - **Origen de datos (REEMPLAZAR)**: reemplácelo por Google Sheets, Forms o Typeform con las columnas `process_code`, `level` y, opcionalmente, `period` y `note`. Mientras tanto envía dos mediciones de ejemplo.
   - **POST /api/capability**: URL `http://127.0.0.1:5000/api/capability` si n8n corre con npx en la misma máquina; `http://host.docker.internal:5000/api/capability` si corre en Docker (y el dashboard con `--host 0.0.0.0`). Si definió `DASHBOARD_API_KEY`, ponga ese valor en el encabezado `X-API-Key`.
   - **Enviar alerta por correo**: en *Credential to connect with* cree una credencial **SMTP** (host, puerto 587 o 465, usuario, contraseña, SSL/TLS) y ajuste *From Email* y *To Email*.
5. Pruebe con **Execute workflow**: la rama verdadera del IF envía correo solo cuando la respuesta trae `alert_triggered: true`.
6. Active el workflow con el interruptor **Active**. Programación por defecto: lunes a las 07:00 (nodo *Programacion semanal*).

## Manual de usuario (GitBook)

El manual está en `docs/` (índice en `docs/SUMMARY.md`) y `.gitbook.yaml` indica a GitBook que use esa carpeta. Se publica conectando el repositorio de GitHub con GitBook mediante Git Sync.
