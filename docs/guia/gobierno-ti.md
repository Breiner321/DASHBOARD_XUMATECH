# Gobierno de TI

*Disponible en la vista analista.*

Muestra los 40 objetivos de COBIT 2019 con todos los datos de los diagnósticos.

## Capacidad por dominio

Gráfico de barras con el nivel promedio de cada dominio frente a su meta promedio. **Al hacer clic en una barra** se filtra la tabla por ese dominio.

| Dominio | Nombre |
|---|---|
| EDM | Evaluar, Orientar y Supervisar (gobierno) |
| APO | Alinear, Planificar y Organizar |
| BAI | Construir, Adquirir e Implementar |
| DSS | Entregar, Dar Servicio y Soporte |
| MEA | Monitorizar, Evaluar y Valorar |

## Tabla de objetivos

| Columna | Significado |
|---|---|
| Nivel | Nivel de capacidad vigente (0 a 5). "Sin diagnóstico" si no fue evaluado |
| Meta | Nivel objetivo (ver [Supuestos](../datos/supuestos.md)) |
| Importancia | 1 (nada) a 5 (muy importante) |
| Desempeño | 1 (muy bien) a 5 (mal o no se sabe) |
| Formal | Si existe contrato, SLA o procedimiento documentado |
| Auditado | Si el objetivo ha sido auditado |
| Responsable | Quién rinde cuentas ("No identificado" si se desconoce) |
| Estado | Crítico o Atención |
| Brecha observada | Observación del diagnóstico de capacidad |

Los botones **Todos / EDM / APO / BAI / DSS / MEA** filtran la tabla. Clic en un código abre el detalle del objetivo.

## Detalle de un objetivo

Incluye el nivel vigente y su origen, la meta, la importancia, el desempeño, el historial con su proyección (con selector de horizonte), la tabla de mediciones y el botón **Simular nivel**.

## Trazabilidad del sembrado

Al final de la página, una tabla explica cómo se interpretaron los archivos Excel: qué filas se reasignaron, qué objetivos no tienen diagnóstico y qué supuestos se aplicaron.
