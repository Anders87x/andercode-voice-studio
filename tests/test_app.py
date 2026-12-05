import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from app import create_app
from app.services.diagnostics import probe


class AppTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.client = create_app({"TESTING": True, "JOB_DB": root / "jobs.db", "AUDIO_DIR": root / "audio"}).test_client()

    def test_pages(self):
        for path, heading in [
            ("/", "Generar voz"), ("/voices", "Voces"),
            ("/history", "Historial"), ("/settings", "Configuración"),
            ("/my-voice", "Mi voz"),
        ]:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(heading, response.get_data(as_text=True))

    def test_health(self):
        response = self.client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "ok")
        self.assertFalse(response.json["tts_ready"])

    @patch("app.routes.api.get_diagnostics", return_value={"python": "3.12"})
    def test_diagnostics(self, mocked):
        response = self.client.get("/api/v1/diagnostics")
        self.assertEqual(response.json["python"], "3.12")
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        mocked.assert_called_once()

    @patch("app.services.diagnostics.shutil.which", return_value=None)
    def test_missing_tool(self, mocked):
        self.assertEqual(probe(["ffmpeg"])["status"], "missing")

    def test_editor_has_limit(self):
        self.assertIn('maxlength="10000"', self.client.get("/").get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
