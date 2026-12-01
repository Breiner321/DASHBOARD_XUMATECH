# Fuentes de datos

El dashboard se alimenta de tres diagnósticos COBIT 2019 realizados en XUMA-TECH (archivos en `data/source/`). Los valores se extraen directamente de ellos; no se inventan.

| Archivo | Qué aporta |
|---|---|
| `Diagnostico_Control_TI_COBIT_2019.xlsx` | Nivel de capacidad (0 a 5) y observación de brecha de cada objetivo |
| `COBIT 2019_Management-Awareness-Diagnostic_v1.0.xls` | Los 40 objetivos con importancia, desempeño percibido, quién lo ejecuta, si es formal, si está auditado y responsable |
| `04 - EIS - IT Governance Self-Assessment.xlsx` | Autodiagnóstico de apoyo ejecutivo (31 preguntas, 5 secciones). Se conserva en la base de datos, pero no se muestra en la web |

## Escala de nivel de capacidad

| Nivel | Nombre | Descripción |
|---|---|---|
| 0 | Incompleto | El proceso no alcanza su propósito |
| 1 | Inicial | Se realiza, pero de forma no estandarizada |
| 2 | Gestionado | Se planifica y se gestiona activamente |
| 3 | Establecido | Existe un proceso estándar definido y documentado |
| 4 | Predecible | Opera dentro de límites definidos y medidos |
| 5 | Optimizado | Mejora continua |

## Discrepancias encontradas

El diagnóstico de capacidad trae 37 filas en lugar de 40, y desde APO09 algunos códigos no coinciden con el nombre evaluado. Cada fila se asignó **por el nombre evaluado**, porque la observación describe ese nombre:

| Fila del Excel | Se asignó a |
|---|---|
| APO09 "Gestionar proveedores" | APO10 |
| APO10 "Gestionar calidad" | APO11 |
| APO11 "Gestionar riesgos" | APO12 |
| APO12 "Gestionar seguridad" | APO13 |
| MEA02 "Supervisar cumplimiento" | MEA03 |
| MEA03 "Supervisar sistema de control interno" | MEA02 |
| BAI11 "Gestionar problemas" | Duplica DSS03; se descarta |

Por eso **APO09, APO14, BAI11 y MEA04 no tienen nivel de capacidad** y aparecen como "Sin diagnóstico". Quedan fuera de los promedios hasta que la automatización registre una medición para ellos.

## Mediciones posteriores

Las mediciones nuevas llegan por la [automatización con n8n](../administracion/automatizacion-n8n.md) y se guardan con su origen, de modo que siempre se distingue lo real de lo sintético.
