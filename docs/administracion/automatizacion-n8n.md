# Automatización con n8n

Las mediciones nuevas de nivel de capacidad llegan al dashboard de forma automática mediante un flujo de **n8n**. Esta automatización no tiene pantalla propia en la web: trabaja por detrás y sus resultados se ven en el historial, la predicción y los promedios.

## Qué hace el flujo

Archivo: `n8n/workflow_inyeccion_capacidad.json`.

1. **Programación semanal**: se ejecuta los lunes a las 07:00.
2. **Origen de datos**: lee las mediciones (Google Sheets, Google Forms o Typeform). Viene con un nodo de ejemplo que hay que reemplazar.
3. **POST /api/capability**: envía cada medición al dashboard.
4. **¿La respuesta trae alerta?**: revisa si la medición disparó una alerta.
5. **Enviar alerta por correo** si la hubo; si no, no hace nada.

## Cuándo se dispara una alerta

Solo cuando **llega una medición nueva** que cumple una regla:

* **Zona crítica**: objetivo de importancia 4 o 5 que baja a nivel 1 o menos (y antes estaba por encima).
* **Regresión**: el nivel cae 1 punto o más frente a la medición anterior.

No se generan alertas por el estado actual: eso ya lo muestra la página [Objetivos críticos](../guia/objetivos-criticos.md).

## Instalar e importar

1. Con Node.js 18 o superior: `npx n8n`. Abra `http://localhost:5678` y cree la cuenta local.
2. **Workflows > Create workflow**, menú **...** > **Import from File...** y elija el archivo del flujo.
3. Ajuste los nodos:
   * **Origen de datos (REEMPLAZAR)**: su fuente real, con las columnas `process_code` (por ejemplo `APO14`) y `level` (0 a 5); `period` (AAAA-Qn) y `note` son opcionales.
   * **POST /api/capability**: la URL del dashboard, por ejemplo `https://<su-servicio>.onrender.com/api/capability`, o `http://127.0.0.1:5000/api/capability` en local. Si definió `DASHBOARD_API_KEY`, ponga ese valor en el encabezado `X-API-Key`.
   * **Enviar alerta por correo**: cree la credencial SMTP (host, puerto 587 o 465, usuario y contraseña) y ajuste remitente y destinatario.
4. Pruebe con **Execute workflow** y active el flujo con el interruptor **Active**.

## Consultar las alertas

* Por correo, si el flujo está activo.
* En `GET /api/alerts` (ver [API](api.md)).
