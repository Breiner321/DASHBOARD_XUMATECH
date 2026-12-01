# Instalación local

Para ejecutar el dashboard en un equipo con Windows.

## Requisitos

* Python 3.10 o superior.
* La carpeta del proyecto `dashboard_cobit_xumatech`.

## Pasos (PowerShell)

```powershell
cd C:\ruta\a\dashboard_cobit_xumatech
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

Abra `http://127.0.0.1:5000`.

{% hint style="info" %}
Si PowerShell bloquea `Activate.ps1`, ejecute antes:
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
{% endhint %}

## Opciones de `run.py`

| Opción | Efecto |
|---|---|
| `--port 8000` | Cambia el puerto (también se lee de la variable `PORT`) |
| `--host 0.0.0.0` | Permite conexiones desde otros equipos o desde n8n en Docker |
| `--reseed` | Recrea la base desde los Excel (borra mediciones posteriores) |

## Base de datos

* Archivo: `data/cobit_xumatech.db` (SQLite).
* Si no existe, se crea sola desde los Excel al arrancar.
* Para recrearla: `python -m data.seed_data`.

## Pruebas

```powershell
python -m unittest -v tests.test_app
```

## Arranque de producción

En producción se usa `gunicorn run:app`. gunicorn no funciona en Windows; para probarlo localmente se necesita WSL o Linux. En Windows basta con `python run.py`.
