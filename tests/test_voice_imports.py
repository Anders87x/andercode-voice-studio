import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch
from app import create_app
from app.services.voice_imports import extract_audio, process_import, tools_available


class VoiceImportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "grabacion.wav"
        with wave.open(str(self.source), "wb") as audio:
            audio.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            audio.writeframes(b"\x10\x00" * 2400)
        self.app = create_app({"TESTING":True,"JOB_DB":self.root/"jobs.db","AUDIO_DIR":self.root/"audio"})
        self.client = self.app.test_client()
        self.store = self.app.extensions["voice_imports"]
        self.url = "/api/v1/voice-imports/"
        self.headers = {"X-Voice-Studio":"imports"}

    @patch("app.routes.voice_imports.tools_available", return_value=True)
    def test_consent_and_local_paths(self, mocked):
        self.assertEqual(self.client.post(self.url,json={"paths":[str(self.source)]},headers=self.headers).status_code,400)
        self.assertEqual(self.client.post(self.url,json={"paths":["relative.mp4"],"authorized":True},headers=self.headers).status_code,400)
        self.assertEqual(self.client.post(self.url,json={"paths":[str(self.source)],"authorized":True}).status_code,403)

    @patch("app.routes.voice_imports.tools_available", return_value=True)
    def test_enqueue_cancel_delete(self, mocked):
        original = self.source.read_bytes()
        result = self.client.post(self.url,json={"paths":[str(self.source)],"authorized":True},headers=self.headers)
        self.assertEqual(result.status_code,202)
        item = result.json["items"][0]
        self.assertNotIn("source_path",item)
        self.assertEqual(self.client.delete(item["delete_url"],headers=self.headers).status_code,409)
        self.assertEqual(self.client.post(item["cancel_url"],headers=self.headers).status_code,200)
        self.assertEqual(self.client.delete(item["delete_url"],headers=self.headers).status_code,200)
        self.assertEqual(self.source.read_bytes(),original)

    @unittest.skipUnless(tools_available(), "Requiere FFmpeg y ffprobe")
    def test_real_extraction_and_library(self):
        original = self.source.read_bytes()
        job = self.store.enqueue([str(self.source)])[0]
        self.assertTrue(process_import(self.store))
        item = self.client.get(self.url).json["items"][0]
        self.assertEqual(item["status"],"completed")
        self.assertAlmostEqual(item["duration"],0.1,places=2)
        with self.client.get(item["audio_url"]) as response:
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.mimetype,"audio/wav")
        self.store.delete(job["id"])
        self.assertEqual(self.source.read_bytes(),original)

    def test_recovery(self):
        job = self.store.enqueue([str(self.source)])[0]
        self.store.claim()
        self.store.recover_interrupted()
        self.assertEqual(self.store.get(job["id"])["status"],"failed")
