"""Verificación end-to-end con el cliente de pruebas de Flask (base temporal recién sembrada).

    python -m unittest -v tests.test_app
"""
import json
import re
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from cobit_dashboard import create_app
from data.seed_data import seed

ROOT = Path(__file__).resolve().parent.parent
REMOVED = ["/decisiones", "/decisiones/nueva", "/inyectar-datos", "/automatizacion", "/alertas", "/eis"]
PAGES = ["/", "/panel-ti", "/gobierno-ia", "/gobierno-ti", "/gobierno-ti?dominio=APO", "/proceso/EDM01", "/proceso/APO14",
         "/gobierno-datos", "/criticos", "/prediccion", "/prediccion?proceso=APO&horizonte=2",
         "/prediccion?proceso=EDM01&horizonte=4", "/prediccion?proceso=APO14", "/simulador",
         "/simulador?proceso=APO14&nivel=2", "/kpis"]


class DashboardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmp.name) / "test.db")
        seed(self.db_path, verbose=False)
        self.app = create_app({"DATABASE": self.db_path, "TESTING": True, "API_KEY": ""})
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def count(self, sql):
        conn = sqlite3.connect(self.db_path)
        try:
            return conn.execute(sql).fetchone()[0]
        finally:
            conn.close()

    # ---------------------------------------------------------------- datos sembrados
    def test_seed_matches_sources(self):
        self.assertEqual(self.count("SELECT COUNT(*) FROM processes"), 40)
        self.assertEqual(self.count("SELECT COUNT(*) FROM processes WHERE assessed = 1"), 36)
        self.assertEqual(self.count("SELECT SUM(score) FROM eis_sections"), 32)
        self.assertEqual(self.count("SELECT SUM(max_score) FROM eis_sections"), 62)
        self.assertEqual(self.count(
            "SELECT level FROM capability_measurements WHERE process_code='APO10' AND source='real_assessment'"), 0)
        self.assertEqual(self.count("SELECT importance FROM processes WHERE code='EDM01'"), 5)
        # Cada objetivo evaluado: 3 sintéticos + 1 real, y el último punto es el real.
        self.assertEqual(self.count("SELECT COUNT(*) FROM capability_measurements WHERE source='synthetic_baseline'"), 108)
        self.assertEqual(self.count("SELECT COUNT(*) FROM capability_measurements WHERE source='real_assessment'"), 36)

    # ---------------------------------------------------------------- páginas
    def test_all_pages_load(self):
        for url in PAGES:
            with self.subTest(url=url):
                res = self.client.get(url)
                self.assertEqual(res.status_code, 200, url)

    def test_home_cards_are_real_links(self):
        html = self.client.get("/panel-ti").get_data(as_text=True)
        links = re.findall(r'<a class="card card-link[^"]*" href="([^"]+)"', html)
        self.assertGreaterEqual(len(links), 4)
        self.client.get("/vista/analista")
        links += re.findall(r'<a class="card card-link[^"]*" href="([^"]+)"', self.client.get("/panel-ti").get_data(as_text=True))
        self.assertGreaterEqual(len(links), 12)
        self.assertNotIn("disabled", html)
        for href in set(links):
            with self.subTest(href=href):
                self.assertNotEqual(href, "#")
                self.assertTrue(href.startswith("/"))
                self.assertEqual(self.client.get(href).status_code, 200, href)

    def test_no_emojis(self):
        emoji = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐✅❌]")
        for url in PAGES:
            with self.subTest(url=url):
                self.assertIsNone(emoji.search(self.client.get(url).get_data(as_text=True)))

    # ---------------------------------------------------------------- alertas
    def test_alert_behaviour(self):
        # 1. Base recién sembrada, sin inyecciones: 0 alertas.
        self.assertEqual(self.client.get("/api/alerts").get_json()["count"], 0)
        self.assertEqual(self.client.get("/api/alerts?status=all").get_json()["count"], 0)

        # 2. Repetir un nivel que ya era bajo NO es un evento nuevo (EDM02 ya estaba en 1).
        r = self.client.post("/api/capability", json={"process_code": "EDM02", "level": 1, "source": "n8n"})
        self.assertEqual(r.status_code, 201)
        self.assertFalse(r.get_json()["alert_triggered"])
        self.assertEqual(self.client.get("/api/alerts").get_json()["count"], 0)

        # 3. EDM01 (importancia 5) cae de 2 a 1: cumple la regla, exactamente 1 alerta.
        r = self.client.post("/api/capability", json={"process_code": "EDM01", "level": 1, "source": "n8n"})
        body = r.get_json()
        self.assertEqual(r.status_code, 201)
        self.assertTrue(body["alert_triggered"])
        self.assertEqual(set(body["alert"]["rules"]), {"zona_critica", "regresion"})
        alerts = self.client.get("/api/alerts").get_json()
        self.assertEqual(alerts["count"], 1)
        self.assertEqual(alerts["alerts"][0]["process_code"], "EDM01")

        # 4. Atender la alerta (vía API) la saca de la bandeja de abiertas.
        self.client.post(f"/api/alerts/{alerts['alerts'][0]['id']}/ack")
        self.assertEqual(self.client.get("/api/alerts").get_json()["count"], 0)
        self.assertEqual(self.client.get("/api/alerts?status=all").get_json()["count"], 1)

    def test_capability_validation(self):
        for payload in ({}, {"process_code": "XXX99", "level": 2}, {"process_code": "APO14", "level": 7},
                        {"process_code": "APO14", "level": "a"}, {"process_code": "APO14", "level": 2, "source": "otro"},
                        {"process_code": "APO14", "level": 2, "period": "2027-5"}):
            with self.subTest(payload=payload):
                self.assertEqual(self.client.post("/api/capability", json=payload).status_code, 400)

    def test_capability_injection_updates_history(self):
        r = self.client.post("/api/capability", json={"process_code": "APO14", "level": 1.5, "period": "2027-Q1"})
        self.assertEqual(r.status_code, 201)
        data = self.client.get("/api/forecast/APO14?horizon=2").get_json()
        self.assertEqual(data["history"][-1]["source"], "api")
        self.assertEqual(len(data["forecast"]["points"]), 2)

    def test_api_key(self):
        app = create_app({"DATABASE": self.db_path, "TESTING": True, "API_KEY": "secreto"})
        client = app.test_client()
        payload = {"process_code": "APO14", "level": 2}
        self.assertEqual(client.post("/api/capability", json=payload).status_code, 401)
        self.assertEqual(client.post("/api/capability", json=payload, headers={"X-API-Key": "secreto"}).status_code, 201)

    def test_health(self):
        body = self.client.get("/api/health").get_json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["processes"], 40)

    # ---------------------------------------------------------------- vistas
    def test_vista_switch(self):
        html = self.client.get("/panel-ti").get_data(as_text=True)
        self.assertNotIn("analyst-charts", html)
        self.assertNotIn("domainChart", html)
        self.assertNotIn('href="/prediccion"', html)  # menú ejecutivo
        r = self.client.get("/vista/analista", headers={"Referer": "http://localhost/criticos"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["Location"].endswith("/criticos"))
        self.assertIn("vista=analista", r.headers["Set-Cookie"])
        html = self.client.get("/panel-ti").get_data(as_text=True)
        for chart in ("domainChart", "trendChart", "matrixChart", "dgChart"):
            self.assertIn(chart, html)
        self.assertIn('href="/prediccion"', html)
        self.assertEqual(self.client.get("/vista/ejecutivo").status_code, 302)
        self.assertNotIn("domainChart", self.client.get("/panel-ti").get_data(as_text=True))
        self.assertEqual(self.client.get("/vista/otro").status_code, 404)
        self.client.set_cookie("vista", "basura")
        self.assertNotIn("domainChart", self.client.get("/panel-ti").get_data(as_text=True))

    # ---------------------------------------------------------------- vista CIO/CTO y gobierno de IA
    def test_cio_cto_is_home(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("Gobierno de TI, Datos e IA", html)
        for pillar in ("Pilar TI", "Pilar Datos", "Pilar IA"):
            self.assertIn(pillar, html)
        self.assertIn("1.11", html)            # madurez global real (36 procesos medidos)
        self.assertIn("32/62 = 51.6 %", html)  # EIS real
        self.assertNotIn("analyst-detail", html)
        self.client.get("/vista/analista")
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("analyst-detail", html)
        self.assertEqual(html.count('<span class="badge badge-info">TI</span>'), 21)  # 21 objetivos críticos de TI

    def test_ai_governance_page_and_toggle(self):
        html = self.client.get("/gobierno-ia").get_data(as_text=True)
        for name in ("MLOps", "Versionado", "Monitoreo y Drift", "Explicabilidad", "Auditoría y Fairness",
                     "Sesgos y Robustez", "Seguridad", "Inventario de modelos de IA", "Ilustrativo"):
            self.assertIn(name, html)
        self.assertNotIn("ai-analyst", html)
        self.assertIn('href="/gobierno-ia"', html)
        self.client.get("/vista/analista")
        html = self.client.get("/gobierno-ia").get_data(as_text=True)
        self.assertIn("ai-analyst", html)
        self.assertIn('href="/gobierno-ia"', html)

    def test_ai_governance_alerts_come_from_log(self):
        # La línea base queda en la bitácora pero no genera alertas.
        self.assertEqual(self.count("SELECT COUNT(*) FROM ai_governance_log"), 7)
        self.assertEqual(self.count("SELECT COUNT(*) FROM ai_governance_log WHERE alert_triggered = 1"), 0)
        self.assertEqual(self.client.get("/api/ai-governance").get_json()["open_alerts"], [])
        # Subir de nivel no es alerta; Seguridad cae de 2 a 1: regresión + nivel bajo.
        r = self.client.post("/api/ai-governance", json={"category": "MLOPS", "level": 3})
        self.assertEqual(r.status_code, 201)
        self.assertFalse(r.get_json()["alert_triggered"])
        r = self.client.post("/api/ai-governance", json={"category": "SECURITY", "level": 1, "source": "n8n"})
        self.assertTrue(r.get_json()["alert_triggered"])
        self.assertEqual(set(r.get_json()["alert"]["rules"]), {"nivel_bajo", "regresion"})
        self.assertEqual(len(self.client.get("/api/ai-governance").get_json()["open_alerts"]), 1)
        for bad in ({}, {"category": "XX", "level": 1}, {"category": "MLOPS", "level": 5},
                    {"category": "MLOPS", "level": 2, "source": "seed"}):
            with self.subTest(payload=bad):
                self.assertEqual(self.client.post("/api/ai-governance", json=bad).status_code, 400)

    # ---------------------------------------------------------------- simulador
    def test_simulator_does_not_persist(self):
        before = self.count("SELECT COUNT(*) FROM capability_measurements")
        r = self.client.post("/api/simulate", json={"process_code": "EDM02", "level": 3, "horizon": 4})
        body = r.get_json()
        self.assertEqual(r.status_code, 200)
        self.assertTrue(body["ok"])
        self.assertFalse(body["persisted"])
        self.assertGreater(body["scenario"]["domain_avg"], body["base"]["domain_avg"])
        self.assertGreater(body["scenario"]["global_avg"], body["base"]["global_avg"])
        self.assertEqual(len(body["scenario"]["process_forecast"]), 4)
        for p in body["scenario"]["process_forecast"] + body["scenario"]["global_forecast"]:
            self.assertTrue(0 <= p["level"] <= 5)
        self.assertEqual(self.count("SELECT COUNT(*) FROM capability_measurements"), before)
        # Objetivo sin diagnóstico también se puede simular.
        r = self.client.post("/api/simulate", json={"process_code": "APO14", "level": 2})
        self.assertTrue(r.get_json()["ok"])
        self.assertEqual(self.client.post("/api/simulate", json={"process_code": "EDM02", "level": 9}).status_code, 400)

    # ---------------------------------------------------------------- decisiones
    def test_removed_sections_not_visible(self):
        for vista in ("ejecutivo", "analista"):
            self.client.get(f"/vista/{vista}")
            html = self.client.get("/").get_data(as_text=True)
            for url in REMOVED:
                with self.subTest(vista=vista, url=url):
                    self.assertNotIn(f'href="{url}"', html)
                    self.assertNotIn(f'href="{url}?', html)
        for url in REMOVED:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
        # La automatización sigue disponible por API.
        self.assertEqual(self.client.post("/api/capability", json={"process_code": "APO14", "level": 2, "source": "n8n"}).status_code, 201)

    def test_governance_edits(self):
        r = self.client.post("/gobierno-datos/1", data={"status": "cumple", "owner": "CIO", "evidence": "Política v1"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.count("SELECT status FROM data_governance_items WHERE id=1"), "cumple")
        r = self.client.post("/kpis/1", data={"periodicity": "Mensual", "owner": "CIO", "target": "2.5"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.count("SELECT is_assumption FROM kpis WHERE id=1"), 0)


class MigrationTest(unittest.TestCase):
    """Base creada con el esquema anterior (sin 'manual') y con ingestiones previas."""

    def test_old_schema_accepts_manual_after_migration(self):
        import data.seed_data as sd
        with tempfile.TemporaryDirectory() as tmp:
            old_schema = Path(tmp) / "old_schema.sql"
            old_schema.write_text(sd.SCHEMA_PATH.read_text(encoding="utf-8").replace(",'manual')", ")"), encoding="utf-8")
            db_path = str(Path(tmp) / "old.db")
            original, sd.SCHEMA_PATH = sd.SCHEMA_PATH, old_schema
            try:
                seed(db_path, verbose=False)
            finally:
                sd.SCHEMA_PATH = original
            app = create_app({"DATABASE": db_path, "TESTING": True, "API_KEY": ""})
            client = app.test_client()
            self.assertEqual(client.post("/api/capability", json={"process_code": "EDM02", "level": 1}).status_code, 201)
            r = client.post("/api/capability", json={"process_code": "EDM05", "level": 1, "source": "manual"})
            self.assertEqual(r.status_code, 201)
            self.assertTrue(r.get_json()["alert_triggered"])
            conn = sqlite3.connect(db_path)
            try:
                self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
                self.assertIn("capability_measurements(id)",
                              conn.execute("SELECT sql FROM sqlite_master WHERE name='ingestion_log'").fetchone()[0])
            finally:
                conn.close()


class N8nWorkflowTest(unittest.TestCase):
    def test_workflow_structure(self):
        wf = json.loads((ROOT / "n8n" / "workflow_inyeccion_capacidad.json").read_text(encoding="utf-8"))
        nodes = {n["name"]: n for n in wf["nodes"]}
        types = {n["type"] for n in wf["nodes"]}
        for t in ("n8n-nodes-base.scheduleTrigger", "n8n-nodes-base.httpRequest", "n8n-nodes-base.if",
                  "n8n-nodes-base.emailSend"):
            self.assertIn(t, types)
        for n in wf["nodes"]:
            for key in ("id", "name", "type", "typeVersion", "position", "parameters"):
                self.assertIn(key, n, n["name"])
        # Todas las conexiones apuntan a nodos existentes.
        for source, outputs in wf["connections"].items():
            self.assertIn(source, nodes)
            for branch in outputs["main"]:
                for link in branch:
                    self.assertIn(link["node"], nodes)
        http = next(n for n in wf["nodes"] if n["type"] == "n8n-nodes-base.httpRequest")
        self.assertEqual(http["parameters"]["method"], "POST")
        self.assertTrue(http["parameters"]["url"].endswith("/api/capability"))
        cond = next(n for n in wf["nodes"] if n["type"] == "n8n-nodes-base.if")
        self.assertEqual(cond["typeVersion"], 2)
        self.assertEqual(cond["parameters"]["conditions"]["options"]["version"], 1)
        # El IF tiene dos ramas: verdadera -> email, falsa -> sin acción.
        if_out = wf["connections"][cond["name"]]["main"]
        self.assertEqual(len(if_out), 2)
        self.assertEqual(nodes[if_out[0][0]["node"]]["type"], "n8n-nodes-base.emailSend")
        self.assertEqual(nodes[if_out[1][0]["node"]]["type"], "n8n-nodes-base.noOp")


if __name__ == "__main__":
    unittest.main()
