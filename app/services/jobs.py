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
        conn.create_function("casefold", 1, lambda value: value.casefold() if value is not None else None)
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def initialize(self):
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, text TEXT NOT NULL, voice TEXT NOT NULL,
                speed REAL NOT NULL, device TEXT NOT NULL,
                status TEXT NOT NULL, progress INTEGER NOT NULL DEFAULT 0,
                cancel_requested INTEGER NOT NULL DEFAULT 0,
                actual_device TEXT, error TEXT,
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
            )""")
            columns = {row[1] for row in conn.execute("PRAGMA table_info(jobs)")}
            for name, definition in (
                ("format", "TEXT NOT NULL DEFAULT 'wav'"),
                ("volume", "REAL NOT NULL DEFAULT 100"),
                ("pause_ms", "INTEGER NOT NULL DEFAULT 400"),
                ("chunks_done", "INTEGER NOT NULL DEFAULT 0"),
                ("chunks_total", "INTEGER NOT NULL DEFAULT 0"),
                ("elapsed_seconds", "REAL"),
            ):
                if name not in columns:
                    conn.execute(f"ALTER TABLE jobs ADD COLUMN {name} {definition}")

            conn.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            conn.execute("CREATE INDEX IF NOT EXISTS jobs_created_idx ON jobs(created_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS jobs_status_idx ON jobs(status)")

    def list_jobs(self, query="", status="", fmt="", voice="", page=1, size=20):
        clauses, params = [], []
        if query:
            clauses.append("instr(casefold(text), casefold(?)) > 0")
            params.append(query)
        for column, value in (("status", status), ("format", fmt), ("voice", voice)):
            if value:
                clauses.append(column + "=?")
                params.append(value)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self.connect() as conn:
            total = conn.execute("SELECT count(*) FROM jobs" + where, params).fetchone()[0]
            pages = max(1, (total + size - 1) // size)
            page = min(max(page, 1), pages)
            rows = conn.execute("SELECT * FROM jobs" + where +
                " ORDER BY created_at DESC,rowid DESC LIMIT ? OFFSET ?", [*params, size, (page-1)*size]).fetchall()
        return [dict(row) for row in rows], total, page, pages

    def file_size(self, job):
        if job["status"] != "completed":
            return None
        try:
            path = self.audio_path(job["id"], job["format"])
            return path.stat().st_size if path.is_file() else None
        except (OSError, ValueError):
            return None

    def statistics(self):
        with self.connect() as conn:
            counts = {row[0]: row[1] for row in conn.execute("SELECT status,count(*) FROM jobs GROUP BY status")}
            completed = [dict(row) for row in conn.execute("SELECT id,status,format FROM jobs WHERE status='completed'")]
        sizes = [self.file_size(job) for job in completed]
        return {"total": sum(counts.values()), "completed": counts.get("completed", 0),
                "active": counts.get("queued", 0) + counts.get("running", 0),
                "failed": counts.get("failed", 0), "canceled": counts.get("canceled", 0),
                "audio_bytes": sum(size for size in sizes if size is not None),
                "missing_files": sum(size is None for size in sizes)}

    def delete(self, job_id):
        """Only terminal jobs; a failed unlink leaves the record available to retry."""
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT status,format FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                return False
            if row["status"] not in TERMINAL:
                raise ValueError("Cancela el trabajo y espera a que termine antes de eliminarlo.")
            for path in (self.audio_path(job_id, "wav"), self.audio_path(job_id, "mp3"),
                         self.audio_path(job_id).with_suffix(".part")):
                path.unlink(missing_ok=True)
            conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))
        return True

    def get_settings(self):
        with self.connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key='generator_defaults'").fetchone()
        return row[0] if row else None

    def save_settings(self, value):
        with self.connect() as conn:
            conn.execute("INSERT INTO settings(key,value) VALUES('generator_defaults',?) "
                         "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (value,))

    def get(self, job_id):
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            return dict(row) if row else None

    def enqueue(self, text, voice, speed, device, fmt='wav', volume=100, pause_ms=400):
        job_id = str(uuid.uuid4())
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            count = conn.execute("SELECT count(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0]
            if count >= MAX_PENDING:
                raise QueueFull("La cola está llena. Espera a que termine un trabajo.")
            conn.execute("INSERT INTO jobs(id,text,voice,speed,device,format,volume,pause_ms,status) VALUES(?,?,?,?,?,?,?,?,'queued')",
                         (job_id, text, voice, speed, device, fmt, volume, pause_ms))
        return self.get(job_id)

    def claim(self):
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created_at,rowid LIMIT 1").fetchone()
            if not row:
                return None
            conn.execute("""UPDATE jobs SET status='running',progress=0,
                         updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?""", (row["id"],))
        return self.get(row["id"])

    def update_progress(self, job_id, done, total):
        with self.connect() as conn:
            conn.execute("""UPDATE jobs SET chunks_done=?,chunks_total=?,progress=?,
                updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=? AND status='running'""",
                (done, total, min(95, int(95 * done / total)), job_id))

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

    def finish(self, job_id, actual=None, error=None, elapsed_seconds=None):
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT status,cancel_requested,progress FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row or row["status"] != "running":
                return False
            status = "canceled" if row["cancel_requested"] else ("failed" if error else "completed")
            conn.execute("""UPDATE jobs SET status=?,progress=?,actual_device=?,error=?,elapsed_seconds=?,
                updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?""",
                (status, 100 if status == "completed" else row["progress"], actual if status == "completed" else None,
                 error if status == "failed" else None, elapsed_seconds if status=="completed" else None, job_id))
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

    def audio_path(self, job_id, fmt="wav"):
        # Only canonical UUIDs, never paths supplied by the client.
        if str(uuid.UUID(job_id)) != job_id:
            raise ValueError("ID inválido")
        if fmt not in ("wav", "mp3"):
            raise ValueError("Formato inválido")
        return self.audio_dir / (job_id + "." + fmt)

    def cleanup(self, job_id):
        for item in (self.audio_path(job_id, "wav"), self.audio_path(job_id, "mp3"), self.audio_path(job_id).with_suffix(".part")):
            try:
                item.unlink(missing_ok=True)
            except OSError:
                pass

    def save_audio(self, job_id, wav, fmt="wav"):
        path = self.audio_path(job_id, fmt)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".part")
        temporary.write_bytes(wav)
        temporary.replace(path)
