import tempfile
import unittest
import wave
from pathlib import Path
from array import array
from app import create_app
from app.services import segments


class SegmentTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root=Path(temp.name)
        self.app=create_app({"TESTING":True,"JOB_DB":root/"jobs.db","AUDIO_DIR":root/"audios"})
        self.client=self.app.test_client()
        self.store=self.app.extensions["voice_imports"]
        source=root/"source.wav"
        with wave.open(str(source),"wb") as w:
            w.setparams((1,2,24000,0,"NONE","not compressed"))
            w.writeframes(array("h",[0]*24000+[2000,-2000]*72000+[0]*24000).tobytes())
        self.job=self.store.enqueue([str(source)])[0]
        self.store.claim()
        target=self.store.path(self.job["id"])
        target.parent.mkdir(parents=True)
        target.write_bytes(source.read_bytes())
        self.store.finish(self.job["id"],duration=8,audio_bytes=target.stat().st_size)
        self.url="/api/v1/voice-imports/"+self.job["id"]+"/segments"
        self.headers={"X-Voice-Studio":"imports"}

    def test_analysis_and_review(self):
        self.assertEqual(self.client.post(self.url,headers=self.headers).status_code,202)
        self.assertTrue(segments.process_analysis(self.store))
        data=self.client.get(self.url).json
        self.assertEqual(data["state"]["status"],"completed")
        self.assertEqual(len(data["clips"]),1)
        clip=data["clips"][0]
        self.assertEqual(clip["duration"],6)
        self.assertEqual(self.client.put(clip["review_url"],json={"review":"approved"},headers=self.headers).status_code,200)
        self.assertEqual(self.client.get(self.url).json["clips"][0]["review"],"approved")
        with self.client.get(clip["audio_url"]) as response:
            self.assertEqual(response.mimetype,"audio/wav")
        self.assertEqual(self.client.post(self.url,headers=self.headers).status_code,409)

    def test_delete_guard_and_cascade(self):
        segments.enqueue(self.store,self.job["id"])
        with self.assertRaises(ValueError):
            self.store.delete(self.job["id"])
        segments.process_analysis(self.store)
        self.assertTrue(self.store.delete(self.job["id"]))
        self.assertEqual(segments.get_analysis(self.store,self.job["id"])[1],[])
