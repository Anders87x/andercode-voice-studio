import tempfile
import unittest
import uuid
from pathlib import Path
from app import create_app
from app.services import qwen_references, transcriptions, segments


class QwenReferenceTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root=Path(temp.name)
        self.app=create_app({"TESTING":True,"JOB_DB":root/"jobs.db","AUDIO_DIR":root/"audios"})
        self.store=self.app.extensions["voice_imports"]
        source=root/"source.wav"
        source.write_bytes(b"test")
        self.item=self.store.enqueue([str(source)])[0]["id"]
        self.store.claim()
        target=self.store.path(self.item)
        target.parent.mkdir(parents=True)
        target.write_bytes(b"test")
        self.store.finish(self.item,duration=10,audio_bytes=4)
        self.clip=str(uuid.uuid4())
        with self.store.database.connect() as conn:
            conn.execute("""INSERT INTO voice_segments(id,import_id,start_frame,end_frame,active_ratio,rms_db,clipped_ratio,peak,review)
                VALUES(?,?,?,?,?,?,?,?,?)""",(self.clip,self.item,0,144000,.9,-20,0,2000,"approved"))

    def test_only_confirmed(self):
        self.assertEqual(qwen_references.list_references(self.store),[])
        transcriptions.save(self.store,self.clip,"Hola mundo",True)
        self.assertEqual(qwen_references.choose_reference(self.store)["id"],self.clip)
        self.assertEqual(qwen_references.choose_reference(self.store,self.clip)["duration"],6)
        segments.review(self.store,self.clip,"rejected")
        self.assertEqual(qwen_references.list_references(self.store),[])

    def test_missing_audio(self):
        transcriptions.save(self.store,self.clip,"Hola mundo",True)
        self.store.path(self.item).unlink()
        with self.assertRaises(ValueError):
            qwen_references.choose_reference(self.store)

    def test_page(self):
        transcriptions.save(self.store,self.clip,"Hola mundo",True)
        html=self.app.test_client().get("/my-voice/qwen").get_data(as_text=True)
        self.assertIn(self.clip,html)
        self.assertIn("Hola mundo",html)
