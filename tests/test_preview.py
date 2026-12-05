import tempfile
import io
import wave
import unittest
from pathlib import Path
from unittest.mock import patch
from app import create_app
from app.services.jobs import JobStore
from worker import process_one


def sample_wav():
    output = io.BytesIO()
    with wave.open(output, "wb") as audio:
        audio.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        audio.writeframes(b"\x01\x00" * 240)
    return output.getvalue()


class JobTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.app = create_app({"TESTING": True, "JOB_DB": root / "jobs.db", "AUDIO_DIR": root / "audio"})
        self.client = self.app.test_client()
        self.store = self.app.extensions["voice_jobs"]
        self.headers = {"X-Voice-Studio": "jobs"}
        self.data = {"text": "Hola", "voice": "ef_dora", "speed": 1.0, "device": "cpu"}
        mock = patch("app.routes.api.engine.dependencies_present", return_value=True)
        mock.start()
        self.addCleanup(mock.stop)

    def post(self, **changes):
        return self.client.post("/api/v1/jobs", json={**self.data, **changes}, headers=self.headers)

    def test_catalog(self):
        self.assertEqual(len(self.client.get("/api/v1/voices").json["voices"]), 3)

    def test_invalid(self):
        for changes in ({"text": ""}, {"text": "x"*10001}, {"voice": "../bad"}, {"speed": True}, {"device": "bad"}, {"format":"flac"}, {"volume":201}, {"pause_ms":-1}):
            self.assertEqual(self.post(**changes).status_code, 400)

    def test_security(self):
        self.assertEqual(self.client.post("/api/v1/jobs", json=self.data).status_code, 403)
        self.assertEqual(self.client.post("/api/v1/jobs", json=self.data,
            headers={**self.headers,"Origin":"https://example.com"}).status_code, 403)

    def test_missing_dependencies(self):
        with patch("app.routes.api.engine.dependencies_present", return_value=False):
            self.assertEqual(self.post().status_code, 503)

    @patch("worker.engine.synthesize", return_value=(sample_wav(),"cpu"))
    def test_completion(self, mock):
        response = self.post()
        self.assertEqual(response.status_code, 202)
        job = response.json
        self.assertEqual(job["status"], "queued")
        self.assertTrue(process_one(self.store))
        result = self.client.get(job["status_url"]).json
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["progress"], 100)
        with self.client.get(result["audio_url"]) as audio:
            self.assertEqual(audio.mimetype, "audio/wav")
            self.assertEqual(audio.data, sample_wav())

    @patch("worker.engine.synthesize", return_value=(sample_wav(),"cpu"))
    def test_long_job(self, mock):
        job = self.post(text="Hola mundo. " * 100).json
        process_one(self.store)
        result = self.client.get(job["status_url"]).json
        self.assertEqual(result["status"], "completed")
        self.assertGreater(result["chunks_total"], 1)
        self.assertEqual(result["chunks_done"], result["chunks_total"])
        self.assertEqual(mock.call_count, result["chunks_total"])

    @patch("app.routes.api.shutil.which", return_value=None)
    def test_missing_ffmpeg(self, mock):
        self.assertEqual(self.post(format="mp3").status_code, 503)

    @patch("app.routes.api.shutil.which", return_value="ffmpeg")
    @patch("app.services.audio.encode_mp3", return_value=b"ID3-test")
    @patch("worker.engine.synthesize", return_value=(sample_wav(),"cpu"))
    def test_mp3(self, synth, encoder, which):
        job = self.post(format="mp3").json
        process_one(self.store)
        result = self.client.get(job["status_url"]).json
        self.assertEqual(result["format"], "mp3")
        with self.client.get(result["audio_url"]) as audio:
            self.assertEqual(audio.mimetype, "audio/mpeg")
            self.assertEqual(audio.data, b"ID3-test")

    def test_cancel_queued(self):
        job = self.post().json
        self.assertEqual(self.client.post(job["cancel_url"], headers=self.headers).json["status"], "canceled")
        self.assertIsNone(self.store.claim())

    def test_cancel_running(self):
        job = self.post().json
        self.store.claim()
        self.client.post(job["cancel_url"], headers=self.headers)
        self.assertFalse(self.store.finish(job["id"], actual="cpu"))
        self.assertEqual(self.store.get(job["id"])["status"], "canceled")

    def test_recovery_and_persistence(self):
        job = self.post().json
        self.store.claim()
        other = JobStore(self.app.config["JOB_DB"], self.app.config["AUDIO_DIR"])
        other.initialize()
        other.recover_interrupted()
        self.assertEqual(other.get(job["id"])["status"], "failed")

    def test_queue_limit(self):
        for _ in range(10):
            self.assertEqual(self.post().status_code, 202)
        self.assertEqual(self.post().status_code, 429)

    @patch("worker.engine.synthesize", side_effect=RuntimeError("test"))
    def test_failure(self, mock):
        job = self.post().json
        process_one(self.store)
        self.assertEqual(self.store.get(job["id"])["status"], "failed")
