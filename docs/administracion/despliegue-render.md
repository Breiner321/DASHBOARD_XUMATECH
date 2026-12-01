# Publicación en Render

Publica el dashboard en internet para que cualquiera lo abra con una URL, sin instalar nada.

## 1. Subir el proyecto a GitHub

Con **GitHub Desktop** (cuenta `Breiner321`): *File > Add local repository*, elija `C:\Users\Breia\REPOSITORIOS\DASHBOARD_XUMATECH` y pulse **Publish repository** (nombre `DASHBOARD_XUMATECH`).

O desde PowerShell, después de crear en github.com un repositorio vacío llamado `DASHBOARD_XUMATECH` (sin README):

```powershell
cd C:\Users\Breia\REPOSITORIOS\DASHBOARD_XUMATECH
git remote add origin https://github.com/Breiner321/DASHBOARD_XUMATECH.git
git push -u origin main
```

Los Excel de `data/source/` se suben con el proyecto: Render siembra la base a partir de ellos en cada build.

## 2. Crear el servicio en Render

1. Cree una cuenta en [render.com](https://render.com) entrando con GitHub y autorice el acceso al repositorio.
2. En el panel: **New > Blueprint** y elija el repositorio.
3. Render lee `render.yaml` y propone el servicio `dashboard-cobit-xumatech` en plan gratuito.
4. Confirme con **Deploy Blueprint**. Render instala las dependencias, siembra la base (`python -m data.seed_data`) y arranca `gunicorn run:app --bind 0.0.0.0:$PORT`.
5. Al terminar, Render muestra la URL pública (`https://dashboard-cobit-xumatech.onrender.com` o similar).

Cada `git push` a `main` vuelve a publicar automáticamente.

## 3. Variables de entorno

En **Environment** del servicio:

| Variable | Uso |
|---|---|
| `PYTHON_VERSION` | Fijada en `render.yaml` (3.12.8) |
| `DASHBOARD_API_KEY` | Generada por Render. Protege la API; n8n debe enviar el mismo valor en `X-API-Key` |
| `FLASK_SECRET_KEY` | Generada por Render |
| `COBIT_DB_PATH` | Solo con un disco persistente |

## Limitaciones del plan gratuito

{% hint style="warning" %}
* **Se duerme tras unos 15 minutos sin visitas.** La siguiente carga tarda entre 30 y 50 segundos.
* **El disco no es permanente.** Cada despliegue parte de los archivos del repositorio: las mediciones registradas por n8n después del último `git push` se pierden en el siguiente. Para conservarlas hace falta un Persistent Disk (plan de pago), apuntando la variable `COBIT_DB_PATH` a ese disco, o una base de datos administrada.
{% endhint %}
