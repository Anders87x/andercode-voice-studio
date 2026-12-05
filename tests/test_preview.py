import unittest
from unittest.mock import patch
from app import create_app


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app({"TESTING": True}).test_client()
        self.headers = {"X-Voice-Studio": "preview"}
        self.data = {"text": "Hola", "voice": "ef_dora", "speed": 1.0, "device": "cpu"}

    def post(self, **changes):
        return self.client.post("/api/v1/preview", json={**self.data, **changes}, headers=self.headers)

    def test_catalog(self):
        self.assertEqual(len(self.client.get("/api/v1/voices").json["voices"]), 3)

    def test_invalid_payloads(self):
        for changes in ({"text": ""}, {"text": "x" * 251}, {"voice": "../bad"}, {"speed": True}, {"device": "bad"}):
            self.assertEqual(self.post(**changes).status_code, 400)

    def test_requires_header(self):
        self.assertEqual(self.client.post("/api/v1/preview", json=self.data).status_code, 403)

    def test_foreign_origin(self):
        response = self.client.post("/api/v1/preview", json=self.data,
                                    headers={**self.headers, "Origin": "https://example.com"})
        self.assertEqual(response.status_code, 403)

    @patch("app.routes.api.engine.dependencies_present", return_value=False)
    def test_missing_dependencies(self, mocked):
        self.assertEqual(self.post().status_code, 503)

    @patch("app.routes.api.engine.dependencies_present", return_value=True)
    @patch("app.routes.api.engine.synthesize", return_value=(b"RIFF-test", "cpu"))
    def test_preview_response(self, synthesize, dependencies):
        response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "audio/wav")
        self.assertEqual(response.headers["X-Voice-Device"], "cpu")
        self.assertEqual(response.data, b"RIFF-test")
        synthesize.assert_called_once_with("Hola", "ef_dora", 1.0, "cpu")
