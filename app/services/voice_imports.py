"""Local, read-only source import and persistent extraction queue."""
import json
import logging
import math
import os
from pathlib import Path
import shutil
import subprocess
import uuid
import wave

from .jobs import JobStore
from . import segments, transcriptions, qwen_jobs, voice_profiles

log = logging.getLogger(__name__)
EXTENSIONS = {".mp4", ".mkv", ".wav", ".mp3"}
MAX_DURATION = 7200
MAX_PENDING = 10
SAMPLE_RATE = 24000
TERMINAL = ("completed", "failed", "canceled")


def tools_available():
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def source_file(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 4096 or "\0" in value:
        raise ValueError("Ruta de archivo inválida.")
    value = value.strip().strip('"')
    if value.startswith(("\\\\", "//")):
        raise ValueError("Utiliza archivos de un disco local, no rutas de red.")
    path = Path(value)
    if not path.is_absolute() or path.suffix.lower() not in EXTENSIONS:
        raise ValueError("Indica una ruta absoluta a un MP4, MKV, WAV o MP3.")
    try:
        path = path.resolve(strict=True)
        if str(path).startswith(("\\\\", "//")) or not path.is_file() or path.suffix.lower() not in EXTENSIONS:
            raise ValueError("El archivo no es una grabación local compatible.")
    except (OSError, RuntimeError) as exc:
        raise ValueError("No se encontró el archivo o no es accesible.") from exc
    return path


class VoiceImportStore:
    def __init__(self, db, root):
        self.root = Path(root)
        self.database = JobStore(db, root)

    def initialize(self):
        with self.database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("""CREATE TABLE IF NOT EXISTS voice_imports (
                id TEXT PRIMARY KEY, source_path TEXT NOT NULL, source_name TEXT NOT NULL,
                source_bytes INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'queued',
                duration REAL, audio_bytes INTEGER, error TEXT,
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
            )""")
            conn.execute("CREATE INDEX IF NOT EXISTS voice_import_status_idx ON voice_imports(status,created_at)")
            segments.initialize(conn)
            transcriptions.initialize(conn)
            qwen_jobs.initialize(conn)
            voice_profiles.initialize(conn)

    def get(self, item_id):
        with self.database.connect() as conn:
            row = conn.execute("SELECT * FROM voice_imports WHERE id=?", (item_id,)).fetchone()
        return dict(row) if row else None

    def list(self, page=1, size=20):
        with self.database.connect() as conn:
            total = conn.execute("SELECT count(*) FROM voice_imports").fetchone()[0]
            pages = max(1, (total + size - 1) // size)
            page = max(1, min(page, pages))
            rows = conn.execute("SELECT * FROM voice_imports ORDER BY created_at DESC,rowid DESC LIMIT ? OFFSET ?",
                                (size, (page - 1) * size)).fetchall()
            active = conn.execute("SELECT count(*) FROM voice_imports WHERE status IN ('queued','running')").fetchone()[0]
        return [dict(row) for row in rows], total, page, pages, active

    def enqueue(self, paths):
        if not isinstance(paths, list) or not 1 <= len(paths) <= MAX_PENDING:
            raise ValueError("Indica entre 1 y 10 rutas de archivo.")
        checked = []
        for value in paths:
            path = source_file(value)
            if path in checked:
                continue
            checked.append(path)
        records = [(str(uuid.uuid4()), str(path), path.name, path.stat().st_size) for path in checked]
        with self.database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            count = conn.execute("SELECT count(*) FROM voice_imports WHERE status IN ('queued','running')").fetchone()[0]
            if count + len(records) > MAX_PENDING:
                raise ValueError("La cola de importación admite hasta 10 trabajos activos.")
            conn.executemany("INSERT INTO voice_imports(id,source_path,source_name,source_bytes) VALUES(?,?,?,?)", records)
        return [self.get(row[0]) for row in records]

    def claim(self):
        with self.database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT id FROM voice_imports WHERE status='queued' ORDER BY created_at,rowid LIMIT 1").fetchone()
            if not row:
                return None
            item_id = row[0]
            conn.execute("UPDATE voice_imports SET status='running',updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?",
                         (item_id,))
        return self.get(item_id)

    def finish(self, item_id, duration=None, audio_bytes=None, error=None):
        with self.database.connect() as conn:
            conn.execute("""UPDATE voice_imports SET status=?,duration=?,audio_bytes=?,error=?,
                         updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                         WHERE id=? AND status='running'""",
                         ("failed" if error else "completed", duration, audio_bytes, error, item_id))

    def path(self, item_id):
        if str(uuid.UUID(item_id)) != item_id:
            raise ValueError("ID inválido.")
        return self.root / (item_id + ".wav")

    def cleanup(self, item_id):
        path = self.path(item_id)
        for file in (path, path.with_suffix(".part")):
            file.unlink(missing_ok=True)

    def recover_interrupted(self):
        with self.database.connect() as conn:
            ids = [row[0] for row in conn.execute("SELECT id FROM voice_imports WHERE status='running'")]
            conn.execute("""UPDATE voice_imports SET status='failed',error='Extracción interrumpida; importa el original de nuevo.',
                         updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE status='running'""")
        for item_id in ids:
            try:
                self.cleanup(item_id)
            except OSError:
                log.warning("No se pudo limpiar un archivo temporal: %s", item_id)

    def cancel(self, item_id):
        with self.database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT status FROM voice_imports WHERE id=?", (item_id,)).fetchone()
            if not row:
                return False
            if row[0] != "queued":
                raise ValueError("Solo se pueden cancelar las extracciones en cola.")
            conn.execute("UPDATE voice_imports SET status='canceled',updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?",
                         (item_id,))
        return True

    def delete(self, item_id):
        with self.database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT status FROM voice_imports WHERE id=?", (item_id,)).fetchone()
            if not row:
                return False
            if row[0] not in TERMINAL:
                raise ValueError("Espera a que termine la extracción o cancela el trabajo en cola.")
            analysis = conn.execute("SELECT status FROM voice_analysis WHERE import_id=?", (item_id,)).fetchone()
            if analysis and analysis[0] in ("queued", "running"):
                raise ValueError("Espera a que termine el análisis.")
            active = conn.execute("SELECT 1 FROM voice_segments WHERE import_id=? AND transcript_status IN ('queued','running') LIMIT 1", (item_id,)).fetchone()
            if active:
                raise ValueError("Espera a que termine la transcripción.")
            self.cleanup(item_id)
            conn.execute("DELETE FROM voice_segments WHERE import_id=?", (item_id,))
            conn.execute("DELETE FROM voice_analysis WHERE import_id=?", (item_id,))
            conn.execute("DELETE FROM voice_imports WHERE id=?", (item_id,))
        return True


def extract_audio(source, target):
    """Probe first, then extract the first audio stream; never write to source."""
    if not tools_available():
        raise RuntimeError("Instala FFmpeg y ffprobe y añádelos al PATH.")
    source = source_file(str(source))
    target = Path(target)
    if source == target.resolve():
        raise ValueError("El destino debe ser distinto del archivo original.")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".part")
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-select_streams", "a:0",
             "-show_entries", "format=duration:stream=duration,codec_type", "-of", "json", str(source)],
            capture_output=True, timeout=60, check=False,
        )
        if probe.returncode:
            raise RuntimeError("ffprobe no pudo abrir la grabación.")
        info = json.loads(probe.stdout)
        streams = info.get("streams", [])
        if not streams:
            raise RuntimeError("El archivo no contiene una pista de audio.")
        duration = None
        for candidate in (streams[0].get("duration"), info.get("format", {}).get("duration")):
            try:
                value = float(candidate)
                if math.isfinite(value) and value > 0:
                    duration = value
                    break
            except (TypeError, ValueError):
                pass
        if duration is None or duration > MAX_DURATION:
            raise RuntimeError("Duración desconocida o superior a 120 minutos. Usa una grabación más corta.")
        if shutil.disk_usage(target.parent).free < int((duration + 1) * SAMPLE_RATE * 2) + 50 * 1024**2:
            raise RuntimeError("Espacio insuficiente para extraer el audio.")
        temporary.unlink(missing_ok=True)
        result = subprocess.run(
            ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-n",
             "-protocol_whitelist", "file,pipe", "-i", str(source), "-map", "0:a:0", "-vn",
             "-t", str(MAX_DURATION + 1), "-ac", "1", "-ar", str(SAMPLE_RATE),
             "-c:a", "pcm_s16le", "-f", "wav", str(temporary)],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=900, check=False,
        )
        if result.returncode:
            raise RuntimeError("FFmpeg no pudo extraer la pista de audio.")
        with wave.open(str(temporary), "rb") as wav:
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, SAMPLE_RATE):
                raise RuntimeError("El formato WAV extraído no es el esperado.")
            duration = wav.getnframes() / SAMPLE_RATE
        if not 0 < duration <= MAX_DURATION:
            raise RuntimeError("Audio vacío o superior a 120 minutos.")
        size = temporary.stat().st_size
        temporary.replace(target)
        return duration, size
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("La extracción superó el tiempo permitido.") from exc
    finally:
        temporary.unlink(missing_ok=True)


def process_import(store):
    item = store.claim()
    if not item:
        return False
    item_id = item["id"]
    try:
        duration, size = extract_audio(item["source_path"], store.path(item_id))
        store.finish(item_id, duration=duration, audio_bytes=size)
        log.info("Importación finalizada: %s", item_id)
    except Exception as exc:
        # Avoid logging private paths or ffmpeg stderr.
        message = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else "No se pudo extraer el audio."
        store.finish(item_id, error=message[:300])
        try:
            store.cleanup(item_id)
        except OSError:
            log.warning("No se pudo limpiar la extracción: %s", item_id)
        log.error("Extracción fallida: %s (%s)", item_id, type(exc).__name__)
    return True
