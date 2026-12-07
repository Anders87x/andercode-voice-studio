"""Run in a separate terminal: python worker.py."""
from contextlib import contextmanager
from pathlib import Path
import logging
import os
import time

from app.config import Config
from app.engines import kokoro_engine as engine
from app.services.jobs import JobStore
from app.services.audio import generate
from app.services.voice_imports import VoiceImportStore, process_import
from app.services import segments, transcriptions, qwen_jobs

log = logging.getLogger("voice-worker")


@contextmanager
def worker_lock(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as lock:
        lock.seek(0, os.SEEK_END)
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Ya hay un trabajador activo.") from exc
        try:
            yield
        finally:
            lock.seek(0)
            if os.name == "nt":
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def process_one(store):
    job = store.claim()
    if not job:
        return False
    job_id = job["id"]
    started=time.monotonic()
    try:
        wav, actual = generate(job, lambda done, total: store.update_progress(job_id, done, total),
                               lambda: store.cancellation_requested(job_id), synthesize=engine.synthesize)
        if store.cancellation_requested(job_id):
            store.finish(job_id)
            store.cleanup(job_id)
            return True
        store.save_audio(job_id, wav, job["format"])
        if not store.finish(job_id, actual=actual, elapsed_seconds=time.monotonic()-started):
            store.cleanup(job_id)
        log.info("Trabajo finalizado: %s", job_id)
    except engine.GenerationCanceled:
        store.finish(job_id)
        store.cleanup(job_id)
    except Exception as exc:
        log.error("Fallo de generación %s: %s", job_id, type(exc).__name__)
        store.finish(job_id, error="Falló la síntesis o exportación. Revisa FFmpeg si elegiste MP3 y prueba con CPU.")
        store.cleanup(job_id)
    return True


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if not engine.dependencies_present():
        raise SystemExit("Instala requirements-tts.txt antes de iniciar el trabajador.")
    store = JobStore(Config.JOB_DB, Config.AUDIO_DIR)
    with worker_lock(Path(Config.JOB_DB).with_suffix(".lock")):
        store.initialize()
        store.recover_interrupted()
        imports = VoiceImportStore(Config.JOB_DB, Config.AUDIO_DIR.parent / "voice-imports")
        imports.initialize()
        imports.recover_interrupted()
        segments.recover(imports)
        transcriptions.recover(imports)
        qwen_jobs.recover(imports)
        log.info("Trabajador listo. Esperando trabajos.")
        try:
            while True:
                generated = process_one(store)
                imported = process_import(imports)
                analyzed = segments.process_analysis(imports)
                transcribed = transcriptions.process_one(imports)
                cloned = qwen_jobs.process_one(imports, release=engine.release_model)
                if not generated and not imported and not analyzed and not transcribed and not cloned:
                    time.sleep(0.5)
        except KeyboardInterrupt:
            log.info("Trabajador detenido; los trabajos en curso se recuperarán al reiniciar.")


if __name__ == "__main__":
    main()
