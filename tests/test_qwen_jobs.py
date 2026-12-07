import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import uuid
import wave
from app import create_app
from app.services import qwen_jobs, transcriptions, segments


class QwenJobTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root=Path(temp.name)
        self.app=create_app({"TESTING":True,"JOB_DB":root/"jobs.db","AUDIO_DIR":root/"audio"})
        self.store=self.app.extensions["voice_imports"]
        self.client=self.app.test_client()
        source=root/"source.wav"
        with wave.open(str(source),"wb") as wav:
            wav.setparams((1,2,24000,0,"NONE","not compressed"))
            wav.writeframes(b"\x10\x00"*144000)
        item=self.store.enqueue([str(source)])[0]["id"]
        self.store.claim()
        target=self.store.path(item)
        target.parent.mkdir(parents=True)
        target.write_bytes(source.read_bytes())
        self.store.finish(item,duration=6,audio_bytes=target.stat().st_size)
        self.clip=str(uuid.uuid4())
        with self.store.database.connect() as conn:
            conn.execute("""INSERT INTO voice_segments(id,import_id,start_frame,end_frame,active_ratio,rms_db,clipped_ratio,peak,review)
                VALUES(?,?,?,?,?,?,?,?,?)""",(self.clip,item,0,144000,.9,-20,0,2000,"approved"))
        transcriptions.save(self.store,self.clip,"Hola mundo.",True)
        self.url="/api/v1/voice-imports/qwen/jobs"
        self.headers={"X-Voice-Studio":"imports"}
        self.data={"reference":self.clip,"text":"Nueva prueba.","device":"cpu","authorized":True}

    @patch("app.services.qwen_jobs.available",return_value=True)
    def test_api_and_audio(self,mock):
        self.assertEqual(self.client.post(self.url,json=self.data).status_code,403)
        self.assertEqual(self.client.post(self.url,json={**self.data,"authorized":False},headers=self.headers).status_code,400)
        response=self.client.post(self.url,json=self.data,headers=self.headers)
        self.assertEqual(response.status_code,202)
        job=response.json
        def fake(path,device,canceled):
            with wave.open(str(path/"cloned.wav"),"wb") as wav:
                wav.setparams((1,2,24000,0,"NONE","not compressed"))
                wav.writeframes(b"\x01\x00"*2400)
            return True
        with patch("app.services.qwen_jobs.run_child",side_effect=fake):
            self.assertTrue(qwen_jobs.process_one(self.store))
        item=self.client.get(self.url).json["items"][0]
        self.assertEqual(item["status"],"completed")
        self.assertAlmostEqual(item["duration"],.1)
        with self.client.get(item["audio_url"]) as audio:
            self.assertEqual(audio.mimetype,"audio/wav")
        self.assertFalse((qwen_jobs.folder(self.store,job["id"])/"reference.wav").exists())
        self.assertEqual(self.client.delete(item["delete_url"],headers=self.headers).status_code,200)

    def test_revoked_reference(self):
        job=qwen_jobs.enqueue(self.store,self.clip,"Texto","cpu",True)
        segments.review(self.store,self.clip,"rejected")
        with patch("app.services.qwen_jobs.run_child") as child:
            qwen_jobs.process_one(self.store)
            child.assert_not_called()
        self.assertEqual(qwen_jobs.get(self.store,job["id"])["status"],"failed")

    def test_cancel_and_recovery(self):
        job=qwen_jobs.enqueue(self.store,self.clip,"Texto","cpu",True)
        qwen_jobs.cancel(self.store,job["id"])
        self.assertFalse(qwen_jobs.process_one(self.store))
        other=qwen_jobs.enqueue(self.store,self.clip,"Otro","cpu",True)
        qwen_jobs.claim(self.store)
        qwen_jobs.recover(self.store)
        self.assertEqual(qwen_jobs.get(self.store,other["id"])["status"],"failed")


    @patch("app.services.qwen_jobs.available",return_value=True)
    def test_profiles(self,mock):
        url="/api/v1/voice-imports/profiles"
        data={"name":"AnderCode Voice V1","description":"Narraciones","reference":self.clip,"is_default":True,"authorized":True}
        result=self.client.post(url,json=data,headers=self.headers)
        self.assertEqual(result.status_code,201)
        pid=result.json["id"]
        self.assertEqual(self.client.get(url).json["items"][0]["name"],data["name"])
        self.assertEqual(self.client.post(url,json=data,headers=self.headers).status_code,400)
        self.assertEqual(self.client.get("/my-voice/profiles").status_code,200)
        html=self.client.get("/my-voice/qwen").get_data(as_text=True)
        self.assertIn(pid,html)
        self.assertEqual(self.client.post(self.url,json={**self.data,"profile":"invalid"},headers=self.headers).status_code,400)
        response=self.client.post(self.url,json={**self.data,"profile":pid},headers=self.headers)
        self.assertEqual(response.status_code,202)
        self.assertEqual(response.json["profile_name"],data["name"])
        self.assertEqual(self.client.delete(url+"/"+pid,headers=self.headers).status_code,200)
        self.assertEqual(qwen_jobs.get(self.store,response.json["id"])["profile_name"],data["name"])

    def test_profile_default_and_revocation(self):
        from app.services import voice_profiles
        data={"name":"Instructor","reference":self.clip,"is_default":True,"authorized":True}
        first=voice_profiles.save(self.store,data)
        second=voice_profiles.save(self.store,{**data,"name":"Noticias"})
        self.assertEqual(sum(p["is_default"] for p in voice_profiles.list_profiles(self.store)),1)
        self.assertEqual(voice_profiles.list_profiles(self.store)[0]["id"],second)
        voice_profiles.save(self.store,{**data,"name":"Instructor editado"},first)
        self.assertEqual(voice_profiles.list_profiles(self.store)[0]["id"],first)
        segments.review(self.store,self.clip,"rejected")
        self.assertTrue(all(not p["available"] for p in voice_profiles.list_profiles(self.store)))
        with self.assertRaises(ValueError):
            qwen_jobs.enqueue(self.store,self.clip,"Texto","cpu",True,first)


    def test_extended_options(self):
        job=qwen_jobs.enqueue(self.store,self.clip,"Hola. "*100,"auto",True,volume=70,pause_ms=600)
        self.assertEqual(job["volume"],70)
        self.assertEqual(job["pause_ms"],600)
        self.assertEqual(job["format"],"wav")
        self.assertEqual(job["device"],"auto")
        self.assertGreater(len(job["text"]),250)
        with self.assertRaises(ValueError):
            qwen_jobs.enqueue(self.store,self.clip,"Hola","cpu",True,volume=201)
        self.assertEqual(self.client.get(self.url+"/"+job["id"]).status_code,200)


    @patch("app.services.qwen_jobs.available",return_value=True)
    def test_unified_history_and_retry(self,mock):
        kokoro=self.app.extensions["voice_jobs"].enqueue("Narración Kokoro","ef_dora",1,"cpu")
        qwen=qwen_jobs.enqueue(self.store,self.clip,"Narración Qwen","cpu",True,volume=70)
        history=self.client.get("/api/v1/history").json
        self.assertEqual(history["total"],2)
        self.assertEqual(history["stats"]["active"],2)
        self.assertEqual({i["engine"] for i in history["items"]},{"kokoro","qwen"})
        filtered=self.client.get("/api/v1/history?engine=qwen").json
        self.assertEqual(filtered["total"],1)
        item=filtered["items"][0]
        self.assertEqual(item["id"],qwen["id"])
        html=self.client.get(item["edit_url"]).get_data(as_text=True)
        self.assertIn("reference:"+self.clip,html)
        self.assertIn("Narración Qwen",html)
        self.assertEqual(self.client.post(item["retry_url"],json={"authorized":True},headers=self.headers).status_code,409)
        qwen_jobs.cancel(self.store,qwen["id"])
        self.assertEqual(self.client.post(item["retry_url"],json={"authorized":False},headers=self.headers).status_code,400)
        new=self.client.post(item["retry_url"],json={"authorized":True},headers=self.headers)
        self.assertEqual(new.status_code,202)
        self.assertEqual(new.json["volume"],70)
        self.assertNotEqual(new.json["id"],qwen["id"])
        segments.review(self.store,self.clip,"rejected")
        self.assertEqual(self.client.post(item["retry_url"],json={"authorized":True},headers=self.headers).status_code,409)
        self.assertEqual(self.client.get("/api/v1/history?engine=kokoro").json["total"],1)
        self.assertEqual(self.client.get("/api/v1/history?q=Qwen").json["total"],2)


    def test_dashboard_metrics(self):
        jobs=self.app.extensions["voice_jobs"]
        k=jobs.enqueue("Kokoro","ef_dora",1,"cpu")
        jobs.claim()
        jobs.finish(k["id"],actual="cpu",elapsed_seconds=2.5)
        q=qwen_jobs.enqueue(self.store,self.clip,"Qwen","auto",True)
        qwen_jobs.claim(self.store)
        qwen_jobs.finish(self.store,q["id"],duration=1,elapsed_seconds=6.5,actual_device="cpu")
        data=self.client.get("/api/v1/dashboard").json
        self.assertEqual(data["stats"]["total"],2)
        self.assertEqual(data["stats"]["completed"],2)
        self.assertEqual(data["engines"][0]["average_seconds"],2.5)
        self.assertEqual(data["engines"][1]["average_seconds"],6.5)
        self.assertEqual(data["confirmed"],1)
        self.assertEqual(qwen_jobs.get(self.store,q["id"])["actual_device"],"cpu")
        self.assertEqual(self.client.get("/dashboard").status_code,200)
        old=jobs.enqueue("Anterior","ef_dora",1,"cpu")
        jobs.claim()
        jobs.finish(old["id"],actual="cpu")
        data=self.client.get("/api/v1/dashboard").json
        self.assertEqual(data["engines"][0]["completed"],2)
        self.assertEqual(data["engines"][0]["measured"],1)


    def test_audio_edit_security_and_routing(self):
        import io
        jobs=self.app.extensions["voice_jobs"]
        k=jobs.enqueue("Kokoro","ef_dora",1,"cpu")
        jobs.claim()
        jobs.save_audio(k["id"],b"original","wav")
        jobs.finish(k["id"],actual="cpu")
        q=qwen_jobs.enqueue(self.store,self.clip,"Qwen","cpu",True)
        qwen_jobs.claim(self.store)
        folder=qwen_jobs.folder(self.store,q["id"])
        folder.mkdir(parents=True)
        (folder/"cloned.wav").write_bytes(b"original")
        qwen_jobs.finish(self.store,q["id"],duration=1)
        for motor,job in (("kokoro",k),("qwen",q)):
            url="/api/v1/audio-edits/"+motor+"/"+job["id"]
            self.assertEqual(self.client.post(url,json={"speed":1.2,"format":"mp3"}).status_code,403)
            headers={"X-Voice-Studio":"jobs"}
            self.assertEqual(self.client.post(url,json={"speed":3,"format":"wav"},headers=headers).status_code,400)
            with patch("app.services.audio_edit.export_audio",return_value=(io.BytesIO(b"edited"),6)) as mock:
                with self.client.post(url,json={"speed":1.2,"format":"mp3"},headers=headers) as response:
                    self.assertEqual(response.status_code,200)
                    self.assertEqual(response.data,b"edited")
                    self.assertEqual(response.mimetype,"audio/mpeg")
                    self.assertIn("1.20x.mp3",response.headers["Content-Disposition"])
                self.assertEqual(mock.call_args.args[1:],(1.2,"mp3"))
        self.assertEqual((folder/"cloned.wav").read_bytes(),b"original")
        self.assertEqual(jobs.audio_path(k["id"],"wav").read_bytes(),b"original")
