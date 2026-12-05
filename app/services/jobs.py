"""Persistent local queue. No model imports or inference in the web process."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3
import uuid

MAX_PENDING = 10
TERMINAL = ("completed", "failed", "canceled")


class QueueFull(Exception):
    pass


class JobStore:
    def __init__(self, db, audio_dir):
        self.db = Path(db)
        self.audio_dir = Path(audio_dir)

    @contextmanager
    def connect(self):
        self.db.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def initialize(self):
        with self.connect() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, text TEXT NOT NULL, voice TEXT NOT NULL,
                speed REAL NOT NULL, device TEXT NOT NULL,
                status TEXT NOT NULL, progress INTEGER NOT NULL DEFAULT 0,
                cancel_requested INTEGER NOT NULL DEFAULT 0,
                actual_device TEXT, error TEXT,
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
            )""")

    def get(self, job_id):
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            return dict(row) if row else None

    def enqueue(self, text, voice, speed, device):
        job_id = str(uuid.uuid4())
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            count = conn.execute("SELECT count(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0]
            if count >= MAX_PENDING:
                raise QueueFull("La cola está llena. Espera a que termine un trabajo.")
            conn.execute("INSERT INTO jobs(id,text,voice,speed,device,status) VALUES(?,?,?,?,?,'queued')",
                         (job_id, text, voice, speed, device))
        return self.get(job_id)

    def claim(self):
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created_at,rowid LIMIT 1").fetchone()
            if not row:
                return None
            conn.execute("""UPDATE jobs SET status='running',progress=10,
                         updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?""", (row["id"],))
        return self.get(row["id"])

    def cancel(self, job_id):
        with self.connect() as conn:
            conn.execute("""UPDATE jobs SET cancel_requested=1,
                status=CASE WHEN status='queued' THEN 'canceled' ELSE status END,
                updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                WHERE id=? AND status IN ('queued','running')""", (job_id,))
        return self.get(job_id)

    def cancellation_requested(self, job_id):
        row = self.get(job_id)
        return not row or bool(row["cancel_requested"])

    def finish(self, job_id, actual=None, error=None):
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT status,cancel_requested FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row or row["status"] != "running":
                return False
            status = "canceled" if row["cancel_requested"] else ("failed" if error else "completed")
            conn.execute("""UPDATE jobs SET status=?,progress=?,actual_device=?,error=?,
                updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?""",
                (status, 100 if status == "completed" else 10, actual if status == "completed" else None,
                 error if status == "failed" else None, job_id))
        return status == "completed"

    def recover_interrupted(self):
        # Call only after acquiring the exclusive worker lock.
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            ids = [row[0] for row in conn.execute("SELECT id FROM jobs WHERE status='running'")]
            conn.execute("""UPDATE jobs SET status=CASE WHEN cancel_requested=1 THEN 'canceled' ELSE 'failed' END,
                error=CASE WHEN cancel_requested=1 THEN NULL ELSE 'El trabajador se interrumpió. Genera de nuevo.' END,
                updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE status='running'""")
        for job_id in ids:
            self.cleanup(job_id)

    def audio_path(self, job_id):
        # Only canonical UUIDs, never paths supplied by the client.
        if str(uuid.UUID(job_id)) != job_id:
            raise ValueError("ID inválido")
        return self.audio_dir / (job_id + ".wav")

    def cleanup(self, job_id):
        path = self.audio_path(job_id)
        for item in (path, path.with_suffix(".part")):
            try:
                item.unlink(missing_ok=True)
            except OSError:
                pass

    def save_audio(self, job_id, wav):
        path = self.audio_path(job_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".part")
        temporary.write_bytes(wav)
        temporary.replace(path)
