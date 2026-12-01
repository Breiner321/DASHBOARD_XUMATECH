# API

Endpoints JSON que usa la automatización. Si está definida la variable `DASHBOARD_API_KEY`, los `POST` exigen el encabezado `X-API-Key`.

## Registrar una medición

`POST /api/capability`

```json
{
  "process_code": "APO14",
  "level": 1.5,
  "source": "n8n",
  "period": "2027-Q1",
  "note": "Autoevaluación del responsable de datos"
}
```

| Campo | Obligatorio | Detalle |
|---|---|---|
| `process_code` | Sí | Código COBIT 2019, de `EDM01` a `MEA04` |
| `level` | Sí | Número de 0 a 5 |
| `source` | No | `n8n` o `api` (por defecto `api`) |
| `period` | No | Trimestre `AAAA-Qn`; si se omite, el de la fecha actual |
| `measured_at` | No | Fecha `AAAA-MM-DD` |
| `note` | No | Texto libre |

Respuesta `201`, con `alert_triggered` (verdadero o falso) y, si aplica, `alert` con `rules`, `severity` y `message`. Si el dato no es válido responde `400` con el motivo y no guarda nada.

## Otros endpoints

| Método y ruta | Uso |
|---|---|
| `GET /api/health` | Estado del servicio y conteos |
| `GET /api/alerts?status=open` | Alertas abiertas (`status=all` para todas) |
| `POST /api/alerts/<id>/ack` | Marca una alerta como atendida |
| `GET /api/processes` | Objetivos con su nivel vigente y clasificación |
| `GET /api/forecast/<código>?horizon=4` | Historial y proyección de un objetivo |
| `POST /api/simulate` | Escenario "qué pasaría si" (no guarda) |

## Ejemplo en PowerShell

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/api/capability `
  -ContentType 'application/json' `
  -Body '{"process_code":"EDM01","level":2.5,"source":"api"}'
```
