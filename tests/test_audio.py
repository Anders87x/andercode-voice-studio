import io
import sqlite3
import tempfile
import unittest
import wave
from pathlib import Path
from app.services.audio import split_text, join_wavs
from app.services.jobs import JobStore


class AudioTests(unittest.TestCase):
    def test_split(self):
        original = ("Hola mundo. " * 100) + "\n\n" + ("a" * 600)
        chunks = split_text(original)
        self.assertTrue(all(0 < len(text) <= 250 for text, _ in chunks))
        self.assertEqual("".join("".join(text.split()) for text, _ in chunks),
                         "".join(original.split()))
        self.assertEqual(sum(end for _, end in chunks), 2)

    def test_pause_and_volume(self):
        source = io.BytesIO()
        with wave.open(source, "wb") as audio:
            audio.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            audio.writeframes((1000).to_bytes(2, "little", signed=True) * 240)
        result = join_wavs([(source.getvalue(), True), (source.getvalue(), True)], 50, 100)
        with wave.open(io.BytesIO(result), "rb") as audio:
            self.assertEqual(audio.getnframes(), 2880)
            self.assertEqual(int.from_bytes(audio.readframes(1), "little", signed=True), 500)

    def test_migrate_previous_db(self):
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "jobs.db"
            with sqlite3.connect(db) as conn:
                conn.execute("CREATE TABLE jobs (id TEXT PRIMARY KEY, created_at TEXT, status TEXT)")
                conn.execute("INSERT INTO jobs(id) VALUES ('old')")
            store = JobStore(db, Path(temp) / "audio")
            store.initialize()
            store.initialize()
            row = store.get("old")
            self.assertEqual(row["format"], "wav")
            self.assertEqual(row["volume"], 100)
            self.assertEqual(row["pause_ms"], 400)
