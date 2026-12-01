# Preguntas frecuentes

## ¿Por qué tarda tanto en abrir la primera vez?

El servicio gratuito donde está publicado se duerme tras unos 15 minutos sin visitas. La primera carga lo despierta (30 a 50 segundos); después funciona con normalidad.

## ¿Por qué algunos objetivos dicen "Sin diagnóstico"?

APO09, APO14, BAI11 y MEA04 no tienen nivel en el diagnóstico de capacidad (ver [Fuentes de datos](../datos/fuentes.md)). Tendrán valor cuando la automatización registre una medición para ellos.

## ¿Los datos del historial son reales?

Solo el último punto (2026-Q4) y las mediciones registradas después. Los tres trimestres anteriores son una línea base sintética, marcada en gris discontinuo.

## ¿El simulador cambia los datos?

No. Es solo un análisis; no guarda nada.

## ¿Cómo se registra una medición nueva?

Mediante el flujo de n8n, que la envía a la API. No hay formulario en la web (ver [Automatización con n8n](../administracion/automatizacion-n8n.md)).

## ¿Dónde veo las alertas?

Llegan por correo desde el flujo de n8n y se pueden consultar en `GET /api/alerts`.

## Cambié de vista y no veo una sección

Gobierno de TI, Predicción, Gobierno de datos y KPIs solo aparecen en la **vista analista**. Cámbiela con el selector del menú lateral.

## ¿Puedo cambiar las metas o los umbrales?

Sí. Las metas de los KPIs se editan en la página KPIs. El resto de los supuestos se ajusta en el código (ver [Supuestos y ajustes](../datos/supuestos.md)).
