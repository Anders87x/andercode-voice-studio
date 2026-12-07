import hashlib
import shutil
import tempfile
import unittest
import wave
from pathlib import Path
from app.services import audio_edit

class AudioEditTests(unittest.TestCase):
    def test_invalid_options(self):
        for speed,fmt in [(True,"wav"),(float("nan"),"wav"),(.49,"wav"),(2.01,"mp3"),(1,"mp4")]:
            with self.assertRaises(ValueError):
                audio_edit.validate(speed,fmt)

    @unittest.skipUnless(shutil.which("ffmpeg"),"FFmpeg requerido")
    def test_real_export_keeps_original(self):
        import math
        from array import array
        with tempfile.TemporaryDirectory() as temp:
            original=Path(temp)/"source.wav"
            samples=array("h",(int(8000*math.sin(2*math.pi*440*i/24000)) for i in range(48000)))
            import sys
            if sys.byteorder!="little": samples.byteswap()
            with wave.open(str(original),"wb") as wav:
                wav.setparams((1,2,24000,0,"NONE","not compressed"))
                wav.writeframes(samples.tobytes())
            before=hashlib.sha256(original.read_bytes()).digest()
            for speed in (.5,1.25,2):
                stream,size=audio_edit.export_audio(original,speed,"wav")
                with stream:
                    self.assertGreater(size,44)
                    with wave.open(stream,"rb") as wav:
                        self.assertAlmostEqual(wav.getnframes()/wav.getframerate(),2/speed,delta=.12)
            self.assertEqual(hashlib.sha256(original.read_bytes()).digest(),before)
