"""Punto de entrada del dashboard.

Desarrollo local:
    python run.py                 # http://127.0.0.1:5000 (o el puerto de la variable PORT)
    python run.py --host 0.0.0.0  # accesible desde n8n en Docker u otra máquina
    python run.py --reseed        # vuelve a sembrar la base desde los Excel antes de arrancar

Producción (Render, Heroku y similares): NO se ejecuta este archivo directamente.
El Procfile / render.yaml arrancan `gunicorn run:app --bind 0.0.0.0:$PORT`, que importa la variable `app` de
este módulo. El puerto sale de la variable PORT que define la plataforma; debug queda apagado.
"""
import argparse
import os

from cobit_dashboard import create_app

app = create_app()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gobierno de TI, Datos e IA (COBIT 2019) - XUMA-TECH")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 5000)))
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--reseed", action="store_true", help="Recrea la base de datos desde data/source")
    args = parser.parse_args()

    if args.reseed:
        from cobit_dashboard.db import migrate
        from data.seed_data import seed
        seed(app.config["DATABASE"])
        migrate(app.config["DATABASE"])

    app.run(host=args.host, port=args.port, debug=args.debug)
