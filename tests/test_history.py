import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app import create_app


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.config = {"TESTING": True, "JOB_DB": root / "jobs.db", "AUDIO_DIR": root / "audio"}
        self.app = create_app(self.config)
        self.client = self.app.test_client()
        self.store = self.app.extensions["voice_jobs"]
        self.headers = {"X-Voice-Studio":"jobs"}

    def make_job(self, text="Hola mundo", complete=True):
        job = self.store.enqueue(text, "ef_dora", 1.0, "cpu")
        if complete:
            self.store.claim()
            self.store.save_audio(job["id"], b"RIFF-test")
            self.store.finish(job["id"], actual="cpu")
        return job

    def test_search_and_stats(self):
        self.make_job()
        self.make_job("Otra prueba", False)
        data = self.client.get("/api/v1/history?q=hola&status=completed").json
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["stats"]["total"], 2)
        self.assertEqual(data["stats"]["audio_bytes"], 9)
        self.assertEqual(data["items"][0]["text_preview"], "Hola mundo")

    def test_unicode_search(self):
        self.make_job("ÁRBOL de programación")
        self.assertEqual(self.client.get("/api/v1/history?q=árbol").json["total"], 1)

    def test_delete_and_missing(self):
        job = self.make_job()
        self.assertEqual(self.client.delete("/api/v1/jobs/"+job["id"]).status_code, 403)
        self.assertEqual(self.client.delete("/api/v1/jobs/"+job["id"], headers=self.headers).status_code, 200)
        self.assertIsNone(self.store.get(job["id"]))
        self.assertFalse(self.store.audio_path(job["id"]).exists())

    def test_active_cannot_delete(self):
        job = self.make_job(complete=False)
        self.assertEqual(self.client.delete("/api/v1/jobs/"+job["id"], headers=self.headers).status_code, 409)

    @patch("app.routes.api.engine.dependencies_present", return_value=True)
    def test_retry_preserves_original(self, mocked):
        old = self.make_job()
        response = self.client.post("/api/v1/jobs/"+old["id"]+"/retry", headers=self.headers)
        self.assertEqual(response.status_code, 202)
        self.assertNotEqual(response.json["id"], old["id"])
        self.assertEqual(self.store.get(response.json["id"])["text"], "Hola mundo")
        self.assertEqual(self.store.get(old["id"])["status"], "completed")

    def test_edit_escapes_text(self):
        job = self.make_job("</textarea><script>alert(1)</script>")
        html = self.client.get("/?job="+job["id"]).get_data(as_text=True)
        self.assertIn("&lt;/textarea&gt;", html)
        self.assertNotIn("</textarea><script>alert(1)</script>", html)

    def test_preferences(self):
        defaults = self.client.get("/api/v1/settings").json["defaults"]
        values = {**defaults, "voice":"em_alex","speed":1.2}
        self.assertEqual(self.client.put("/api/v1/settings",json=values,headers=self.headers).status_code,200)
        other = create_app(self.config).test_client()
        self.assertEqual(other.get("/api/v1/settings").json["values"],values)
        self.assertEqual(self.client.put("/api/v1/settings",json={**values,"speed":9},headers=self.headers).status_code,400)

    def test_missing_file(self):
        job = self.make_job()
        self.store.audio_path(job["id"]).unlink()
        data = self.client.get("/api/v1/history").json
        self.assertEqual(data["stats"]["missing_files"],1)
        self.assertNotIn("audio_url",data["items"][0])
