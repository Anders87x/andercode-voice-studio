"""Persistent local clone queue, processed by the existing serial worker."""
import json
import logging
import os
from pathlib import Path
import shutil
import subprocess
import time
import uuid
import wave

from . import segments, qwen_references
from .qwen_audio import MAX_TEXT
from .audio import validate_options, encode_mp3

ROOT = Path(__file__).resolve().parents[2]
MAX_ACTIVE = 5
TIMEOUT = 7200
log = logging.getLogger(__name__)


def python_path():
    return ROOT / ".venv-qwen" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def available():
    return python_path().is_file()


def initialize(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS qwen_jobs (
        id TEXT PRIMARY KEY, clip_id TEXT NOT NULL, source_name TEXT NOT NULL,
        reference_text TEXT NOT NULL, text TEXT NOT NULL, device TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'queued', cancel_requested INTEGER NOT NULL DEFAULT 0,
        duration REAL, error TEXT,
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
    )""")
    columns = {row[1] for row in conn.execute("PRAGMA table_info(qwen_jobs)")}
    for name, definition in (
        ("profile_name","TEXT"),("format","TEXT NOT NULL DEFAULT 'wav'"),
        ("speed","REAL NOT NULL DEFAULT 1"),("volume","REAL NOT NULL DEFAULT 100"),
        ("pause_ms","INTEGER NOT NULL DEFAULT 400"),("elapsed_seconds","REAL"),("actual_device","TEXT")):
        if name not in columns:
            conn.execute(f"ALTER TABLE qwen_jobs ADD COLUMN {name} {definition}")


def folder(store, job_id):
    if str(uuid.UUID(job_id)) != job_id:
        raise ValueError("ID inválido.")
    return store.root.parent / "qwen-jobs" / job_id


def get(store, job_id):
    with store.database.connect() as conn:
        row = conn.execute("SELECT * FROM qwen_jobs WHERE id=?", (job_id,)).fetchone()
        return dict(row) if row else None


def list_jobs(store):
    with store.database.connect() as conn:
        rows = conn.execute("""SELECT * FROM qwen_jobs ORDER BY
            CASE WHEN status IN ('queued','running') THEN 0 ELSE 1 END,
            created_at DESC,rowid DESC LIMIT 50""").fetchall()
    return [dict(row) for row in rows]


def enqueue(store, clip_id, text, device, authorized, profile_id=None, speed=1.0, volume=100, pause_ms=400, fmt="wav", max_text=MAX_TEXT, expected_reference_text=None):
    if authorized is not True:
        raise ValueError("Confirma que utilizas tu propia voz o tienes autorización.")
    if not isinstance(clip_id, str) or not isinstance(text, str) or not text.strip() or len(text.strip()) > max_text:
        raise ValueError(f"Selecciona una referencia y escribe entre 1 y {max_text} caracteres.")
    validate_options(text.strip(),"ef_dora",speed,device,fmt,volume,pause_ms,max_text)
    if (fmt=="mp3" or speed!=1) and not shutil.which("ffmpeg"):
        raise ValueError("FFmpeg es necesario para MP3 o cambiar la velocidad.")
    if profile_id is not None and (not isinstance(profile_id, str) or not profile_id):
        raise ValueError("Perfil inválido.")
    if device == "auto":
        # Auto is resolved inside the isolated Qwen interpreter.
        pass
    elif device not in ("cpu", "cuda"):
        raise ValueError("Dispositivo no válido.")
    clip = qwen_references.choose_reference(store, clip_id)
    if expected_reference_text is not None and clip["transcript"] != expected_reference_text:
        raise ValueError("La referencia original cambió. Edita el texto y selecciona una voz válida.")
    job_id = str(uuid.uuid4())
    with store.database.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        count = conn.execute("SELECT count(*) FROM qwen_jobs WHERE status IN ('queued','running')").fetchone()[0]
        if count >= MAX_ACTIVE:
            raise ValueError("La cola de clonación está llena.")
        # Check the exact confirmed text again under the write lock.
        row = conn.execute("SELECT review,transcript_status,transcript_confirmed,transcript FROM voice_segments WHERE id=?", (clip_id,)).fetchone()
        if not row or row["review"] != "approved" or row["transcript_status"] != "completed" or not row["transcript_confirmed"] or row["transcript"] != clip["transcript"]:
            raise ValueError("La referencia cambió. Actualiza la página.")
        profile_name = None
        if profile_id is not None:
            profile = conn.execute("SELECT name,clip_id FROM voice_profiles WHERE id=?", (profile_id,)).fetchone()
            if not profile or profile["clip_id"] != clip_id:
                raise ValueError("El perfil cambió. Actualiza la página.")
            profile_name = profile["name"]
        conn.execute("""INSERT INTO qwen_jobs(id,clip_id,source_name,reference_text,text,device,profile_name,speed,volume,pause_ms,format)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)""", (job_id, clip_id, clip["source_name"], clip["transcript"], text.strip(), device, profile_name,speed,volume,pause_ms,fmt))
    return get(store, job_id)


def claim(store):
    with store.database.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT id FROM qwen_jobs WHERE status='queued' ORDER BY created_at,rowid LIMIT 1").fetchone()
        if not row:
            return None
        conn.execute("UPDATE qwen_jobs SET status='running' WHERE id=?", (row[0],))
    return get(store, row[0])


def cancel(store, job_id):
    with store.database.connect() as conn:
        conn.execute("""UPDATE qwen_jobs SET cancel_requested=1,
            status=CASE WHEN status='queued' THEN 'canceled' ELSE status END
            WHERE id=? AND status IN ('queued','running')""", (job_id,))
    return get(store, job_id)


def finish(store, job_id, duration=None, error=None, elapsed_seconds=None, actual_device=None):
    with store.database.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT status,cancel_requested FROM qwen_jobs WHERE id=?", (job_id,)).fetchone()
        if not row or row["status"] != "running":
            return False
        status = "canceled" if row["cancel_requested"] else "failed" if error else "completed"
        conn.execute("UPDATE qwen_jobs SET status=?,duration=?,error=?,elapsed_seconds=?,actual_device=? WHERE id=?",
            (status, duration if status=="completed" else None, error if status=="failed" else None, elapsed_seconds if status=="completed" else None,
             actual_device if status=="completed" else None, job_id))
        return status == "completed"


def recover(store):
    with store.database.connect() as conn:
        conn.execute("""UPDATE qwen_jobs SET status=CASE WHEN cancel_requested=1 THEN 'canceled' ELSE 'failed' END,
            error=CASE WHEN cancel_requested=1 THEN NULL ELSE 'Proceso interrumpido. Genera de nuevo.' END
            WHERE status='running'""")


def delete(store, job_id):
    with store.database.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT status FROM qwen_jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            return False
        if row[0] in ("queued","running"):
            raise ValueError("Cancela el trabajo y espera a que termine.")
        path = folder(store, job_id)
        if path.exists():
            shutil.rmtree(path)
        conn.execute("DELETE FROM qwen_jobs WHERE id=?", (job_id,))
    return True


def run_child(path, device, canceled):
    if not available():
        raise RuntimeError("No se encontró .venv-qwen. Sigue las instrucciones de instalación.")
    # No shell, no user text on command line. Inherit local console for traceback.
    child = subprocess.Popen([str(python_path()), "-m", "scripts.qwen_job",
        "--folder", str(path), "--device", device, "--parent", str(os.getpid())], cwd=ROOT)
    start = time.monotonic()
    try:
        while child.poll() is None:
            if canceled():
                return False
            if time.monotonic()-start > TIMEOUT:
                raise RuntimeError("Qwen superó el límite de 120 minutos. Prueba un texto más corto.")
            time.sleep(.5)
        if child.returncode:
            raise RuntimeError("Qwen no pudo generar audio. Revisa el error en la consola; prueba CPU si falta VRAM.")
        return True
    finally:
        if child.poll() is None:
            # Signal the actual interpreter, including Windows venv redirectors.
            (path/"stop").touch()
            if os.name == "nt":
                try:
                    subprocess.run(["taskkill","/PID",str(child.pid),"/T","/F"],
                                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5,check=False)
                except (OSError,subprocess.TimeoutExpired):
                    pass
            if child.poll() is None:
                child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def process_one(store, release=None):
    job = claim(store)
    if not job:
        return False
    job_id = job["id"]
    path = folder(store, job_id)
    def canceled():
        current = get(store, job_id)
        return not current or bool(current["cancel_requested"])
    success = False
    started=time.monotonic()
    try:
        clip = qwen_references.choose_reference(store, job["clip_id"])
        if clip["transcript"] != job["reference_text"]:
            raise ValueError("La referencia cambió. Vuelve a seleccionarla.")
        if canceled():
            finish(store,job_id)
            return True
        path.mkdir(parents=True, exist_ok=False)
        (path/"reference.wav").write_bytes(segments.clip_wav(store,clip))
        (path/"input.json").write_text(json.dumps({"text":job["text"],"transcript":job["reference_text"],"speed":job["speed"],"volume":job["volume"],"pause_ms":job["pause_ms"]},ensure_ascii=False),encoding="utf-8")
        if release:
            release()
        if not canceled() and run_child(path,job["device"],canceled):
            # Validate the actual output before marking complete.
            with wave.open(str(path/"cloned.wav"),"rb") as wav:
                duration = wav.getnframes()/wav.getframerate()
                if wav.getnchannels()!=1 or wav.getsampwidth()!=2 or not 0 < duration <= 7200:
                    raise RuntimeError("Audio de salida no válido.")
            if job["format"] == "mp3" and not canceled():
                (path/"cloned.mp3").write_bytes(encode_mp3((path/"cloned.wav").read_bytes()))
                (path/"cloned.wav").unlink()
            actual=job["device"] if job["device"] in ("cpu","cuda") else None
            try:
                resolved=(path/"device.txt").read_text(encoding="utf-8").strip()
                if resolved in ("cpu","cuda"):
                    actual=resolved
            except OSError:
                pass
            success = finish(store,job_id,duration=duration,elapsed_seconds=time.monotonic()-started,actual_device=actual)
        else:
            finish(store,job_id,error="Generación interrumpida.")
    except Exception as exc:
        log.exception("Clonación fallida: %s",job_id)
        message = str(exc) if isinstance(exc,(ValueError,RuntimeError)) else "No se pudo generar el audio. Revisa la consola."
        finish(store,job_id,error=message[:300])
    finally:
        # Keep only the generated audio; reference data stays in the existing library.
        for name in ("reference.wav","input.json","cloned.part","progress.json","progress.part","device.txt","stop"):
            try:
                (path/name).unlink(missing_ok=True)
            except OSError:
                log.warning("No se pudo limpiar temporal de %s",job_id)
        if not success:
            try:
                (path/"cloned.wav").unlink(missing_ok=True)
                (path/"cloned.mp3").unlink(missing_ok=True)
            except OSError:
                pass
    return True


def progress_info(store,job):
    if job["status"]=="completed":
        return {"progress":100,"chunks_done":0,"chunks_total":0}
    if job["status"]!="running":
        return {"progress":0,"chunks_done":0,"chunks_total":0}
    try:
        data=json.loads((folder(store,job["id"])/"progress.json").read_text(encoding="utf-8"))
        done,total=data["done"],data["total"]
        if type(done) is int and type(total) is int and 0<=done<=total and total>0:
            return {"progress":int(95*done/total),"chunks_done":done,"chunks_total":total}
    except (OSError,ValueError,KeyError,TypeError):
        pass
    return {"progress":0,"chunks_done":0,"chunks_total":0}
