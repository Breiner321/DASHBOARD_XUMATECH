# Supuestos y ajustes

Algunos datos necesarios para el dashboard no estaban en los diagnósticos. Se completaron con propuestas razonables, señaladas en la interfaz y modificables.

| Supuesto | Valor | Dónde se ajusta |
|---|---|---|
| Historial sintético | 3 trimestres previos a la medición real, que terminan en el valor real | `data/seed_data.py` (`SYNTHETIC_PERIODS`, `synthetic_history`) |
| Nivel meta | 3 si la importancia es 4 o 5; 2 en los demás casos | `data/seed_data.py` (`target_level`) |
| Escala de desempeño en gráficos | Se invierte (5 = muy bien) para que "más alto es mejor" | `cobit_dashboard/services/analytics.py` |
| Criterio de criticidad | Importancia 5 (crítico) o 4 (atención) con nivel ≤ 1 o desempeño ≥ 4 | `cobit_dashboard/config.py` |
| Umbrales del semáforo | Madurez: 2 y 3,5. Gobierno de datos: 50 % y 75 % | `cobit_dashboard/views.py` (`index`) |
| Catálogo de KPIs | Periodicidad, responsable y meta propuestos | Página KPIs |
| Checklist de gobierno de datos | 16 controles propuestos | Página Gobierno de datos |
| Nombres en español | Catálogo oficial de COBIT 2019 | `data/seed_data.py` (`NAMES_ES`) |

## Origen de cada medición

| Origen | Significado |
|---|---|
| Sintético | Línea base generada; no es una medición |
| Diagnóstico real | Valor del diagnóstico de control de TI |
| Inyectado (n8n) | Medición registrada por la automatización |
| Inyectado (API) / Registro manual | Medición registrada por otra integración |

{% hint style="warning" %}
Cambiar un supuesto en `data/seed_data.py` requiere volver a sembrar la base (`python -m data.seed_data`), lo que **borra** las mediciones registradas después.
{% endhint %}
