import io
import unittest
import wave
from app.services.qwen_audio import render

class QwenAudioTests(unittest.TestCase):
    def test_chunks_and_pause(self):
        out=io.BytesIO()
        with wave.open(out,"wb") as wav:
            wav.setparams((1,2,24000,0,"NONE","not compressed"))
            wav.writeframes(b"\x10\x00"*2400)
        calls=[]
        def fake(ref,transcript,text,device):
            calls.append(text)
            return out.getvalue(),.1
        progress=[]
        data={"text":"Hola. "*100+"\n\nAdiós.","transcript":"Hola","speed":1,"volume":50,"pause_ms":400}
        audio=render(data,b"ref","cpu",fake,lambda done,total:progress.append((done,total)))
        self.assertTrue(all(len(t)<=250 for t in calls))
        self.assertEqual(progress[-1],(len(calls),len(calls)))
        with wave.open(io.BytesIO(audio),"rb") as wav:
            self.assertEqual(wav.getnframes(),2400*len(calls)+9600)
