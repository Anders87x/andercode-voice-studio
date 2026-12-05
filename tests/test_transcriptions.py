import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app import create_app
from app.services import segments, transcriptions


class TranscriptionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.app = create_app({"TESTING":True,"JOB_DB":root/"jobs.db","AUDIO_DIR":root/"audio"})
        self.client = self.app.test_client()
        self.store = self.app.extensions["voice_imports"]
        source = root/"source.wav"
        source.write_bytes(b"test")
        self.item = self.store.enqueue([str(source)])[0]["id"]
        self.store.claim()
        target = self.store.path(self.item)
        target.parent.mkdir(parents=True)
        target.write_bytes(b"test")
        self.store.finish(self.item,duration=10,audio_bytes=4)
        import uuid
        self.approved = str(uuid.uuid4())
        self.pending = str(uuid.uuid4())
        with self.store.database.connect() as conn:
            for clip_id,review in [(self.approved,"approved"),(self.pending,"pending")]:
                conn.execute("""INSERT INTO voice_segments(id,import_id,start_frame,end_frame,active_ratio,rms_db,clipped_ratio,peak,review)
                 VALUES(?,?,?,?,?,?,?,?,?)""",(clip_id,self.item,0,72000,.9,-20,0,2000,review))
        self.base = "/api/v1/voice-imports/"
        self.headers = {"X-Voice-Studio":"imports"}

    @patch("app.services.transcriptions.available",return_value=True)
    @patch("app.services.transcriptions.transcribe",return_value="Hola muchachos.")
    @patch("app.services.segments.clip_wav",return_value=b"wav")
    def test_queue_approved_only(self, wav, synth, available):
        result = self.client.post(self.base+self.item+"/transcriptions",headers=self.headers)
        self.assertEqual(result.status_code,202)
        self.assertEqual(result.json["queued"],1)
        self.assertTrue(transcriptions.process_one(self.store))
        clip = segments.get_clip(self.store,self.approved)
        self.assertEqual(clip["transcript"],"Hola muchachos.")
        self.assertEqual(clip["transcript_confirmed"],0)
        self.assertEqual(segments.get_clip(self.store,self.pending)["transcript_status"],"not_started")
        self.assertFalse(transcriptions.process_one(self.store))

    def test_manual_confirm_and_reject(self):
        url = self.base+"segments/"+self.approved+"/transcript"
        data={"text":"Hola mundo.","confirmed":True}
        self.assertEqual(self.client.put(url,json=data,headers=self.headers).status_code,200)
        self.assertEqual(segments.get_clip(self.store,self.approved)["transcript_confirmed"],1)
        segments.review(self.store,self.approved,"rejected")
        self.assertEqual(segments.get_clip(self.store,self.approved)["transcript_confirmed"],0)
        self.assertEqual(self.client.put(url,json=data,headers=self.headers).status_code,409)

    def test_active_guard_and_cancel(self):
        transcriptions.enqueue(self.store,self.item)
        with self.assertRaises(ValueError):
            self.store.delete(self.item)
        with self.assertRaises(ValueError):
            segments.review(self.store,self.approved,"rejected")
        self.assertEqual(transcriptions.cancel_queued(self.store,self.item),1)
        self.assertTrue(segments.review(self.store,self.approved,"rejected"))

    def test_failure_and_retry(self):
        transcriptions.enqueue(self.store,self.item)
        with patch("app.services.segments.clip_wav",side_effect=ValueError("bad wav")):
            self.assertTrue(transcriptions.process_one(self.store))
        self.assertEqual(segments.get_clip(self.store,self.approved)["transcript_status"],"failed")
        self.assertEqual(transcriptions.enqueue(self.store,self.item),1)

    def test_pyav_diagnostic(self):
        message = transcriptions.diagnostic_message(TypeError("open() got an unexpected keyword argument 'metadata_errors'"))
        self.assertIn("av<19", message)

    @patch("app.services.transcriptions.version", side_effect=lambda name: {"av":"19.0.2","faster-whisper":"1.2.1"}[name])
    def test_incompatible_decoder(self, mocked):
        with self.assertRaisesRegex(RuntimeError, "metadata_errors"):
            transcriptions.check_decoder_version()

    @patch("app.services.transcriptions.version", return_value="18.1.0")
    def test_compatible_decoder(self, mocked):
        transcriptions.check_decoder_version()
