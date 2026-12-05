"""Persistent transcription of manually approved local reference clips."""
import importlib.util
from importlib.metadata import version, PackageNotFoundError
import io
import logging
import os

from . import segments

log = logging.getLogger(__name__)
MODEL = "small"
MAX_TEXT = 2000
_model = None


def available():
    return importlib.util.find_spec("faster_whisper") is not None


def diagnostic_message(exc):
    detail = str(exc).lower()
    if "metadata_errors" in detail:
        return "PyAV incompatible con Faster Whisper 1.2.1. Instala requirements-whisper.txt de nuevo (av<19)."
    if isinstance(exc, (ImportError, ModuleNotFoundError)) or "dll load failed" in detail or "winerror 126" in detail:
        return "No se pudo importar una dependencia de Whisper. Ejecuta scripts.test_whisper para ver el error."
    if any(word in detail for word in ("offline", "localentrynotfound", "connection", "certificate", "huggingface", "snapshot")) or type(exc).__name__ in ("LocalEntryNotFoundError", "HfHubHTTPError"):
        return "No se pudo acceder al modelo Whisper. Comprueba conexión, caché y modo offline."
    if "no se obtuvo una transcripción válida" in detail:
        return "No se detectó texto válido. Escucha el fragmento o introduce el texto manualmente."
    return "No se pudo transcribir (" + type(exc).__name__ + "). Revisa el detalle en la consola o ejecuta scripts.test_whisper."


def check_decoder_version():
    try:
        installed = version("av")
    except PackageNotFoundError as exc:
        raise RuntimeError("PyAV no instalado.") from exc
    if int(installed.split(".")[0]) >= 19 and version("faster-whisper") == "1.2.1":
        raise RuntimeError("PyAV incompatible: metadata_errors eliminado. Instala av<19.")


def initialize(conn):
    columns = {row[1] for row in conn.execute("PRAGMA table_info(voice_segments)")}
    for name, definition in (
        ("transcript_status", "TEXT NOT NULL DEFAULT 'not_started'"),
        ("transcript", "TEXT NOT NULL DEFAULT ''"),
        ("transcript_confirmed", "INTEGER NOT NULL DEFAULT 0"),
        ("transcript_error", "TEXT"),
        ("transcript_model", "TEXT"),
    ):
        if name not in columns:
            conn.execute(f"ALTER TABLE voice_segments ADD COLUMN {name} {definition}")
    conn.execute("CREATE INDEX IF NOT EXISTS transcript_status_idx ON voice_segments(transcript_status)")


def enqueue(store, import_id, clip_id=None):
    with store.database.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not store.path(import_id).is_file():
            raise ValueError("La grabación extraída no está disponible.")
        sql = """UPDATE voice_segments SET transcript_status='queued',transcript_error=NULL,
                 transcript_confirmed=0 WHERE import_id=? AND review='approved'
                 AND transcript_status IN ('not_started','failed')"""
        params = [import_id]
        if clip_id is not None:
            sql += " AND id=?"
            params.append(clip_id)
        count = conn.execute(sql, params).rowcount
        if not count:
            raise ValueError("No hay fragmentos aprobados pendientes o fallidos para transcribir.")
        return count


def recover(store):
    with store.database.connect() as conn:
        conn.execute("""UPDATE voice_segments SET transcript_status='failed',
            transcript_error='Transcripción interrumpida. Vuelve a intentarlo.'
            WHERE transcript_status='running'""")


def transcribe(wav):
    global _model
    if not available():
        raise RuntimeError("Faster Whisper no está instalado.")
    check_decoder_version()
    if _model is None:
        from faster_whisper import WhisperModel
        offline = os.environ.get("HF_HUB_OFFLINE", "").upper() in ("1", "TRUE", "YES", "ON")
        _model = WhisperModel(MODEL, device="cpu", compute_type="int8", local_files_only=offline)
    parts, _ = _model.transcribe(io.BytesIO(wav), language="es", task="transcribe",
                                beam_size=5, condition_on_previous_text=False, vad_filter=False)
    # The iterator performs actual inference; do not mark finished until consumed.
    return " ".join(part.text.strip() for part in parts if part.text.strip()).strip()


def process_one(store):
    # Claim and commit before inference so web requests stay responsive.
    with store.database.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("""SELECT * FROM voice_segments
            WHERE transcript_status='queued' AND review='approved' ORDER BY rowid LIMIT 1""").fetchone()
        if not row:
            return False
        clip = dict(row)
        conn.execute("UPDATE voice_segments SET transcript_status='running' WHERE id=?", (clip["id"],))
    try:
        text = transcribe(segments.clip_wav(store, clip))
        if not text or len(text) > MAX_TEXT:
            raise ValueError("No se obtuvo una transcripción válida.")
        with store.database.connect() as conn:
            conn.execute("""UPDATE voice_segments SET transcript_status='completed',transcript=?,
                transcript_confirmed=0,transcript_error=NULL,transcript_model=?
                WHERE id=? AND transcript_status='running'""", (text, MODEL, clip["id"]))
    except Exception as exc:
        # Local console only. Traceback is not returned to the browser or uploaded.
        log.exception("Transcripción fallida: %s", clip["id"])
        message = diagnostic_message(exc)
        with store.database.connect() as conn:
            conn.execute("""UPDATE voice_segments SET transcript_status='failed',
                transcript_error=? WHERE id=? AND transcript_status='running'""", (message, clip["id"]))
    return True


def save(store, clip_id, text, confirmed):
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT or type(confirmed) is not bool:
        raise ValueError("Escribe una transcripción de 1 a 2000 caracteres.")
    with store.database.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT review,transcript_status,transcript_model FROM voice_segments WHERE id=?", (clip_id,)).fetchone()
        if not row:
            return False
        if row["review"] != "approved" or row["transcript_status"] in ("queued","running"):
            raise ValueError("Aprueba el fragmento y espera a que finalice la transcripción.")
        model = row["transcript_model"] or "manual"
        conn.execute("""UPDATE voice_segments SET transcript=?,transcript_status='completed',
            transcript_confirmed=?,transcript_error=NULL,transcript_model=? WHERE id=?""",
            (text.strip(), int(confirmed), model, clip_id))
    return True


def cancel_queued(store, import_id):
    with store.database.connect() as conn:
        return conn.execute("""UPDATE voice_segments SET transcript_status='not_started',transcript_error=NULL
            WHERE import_id=? AND transcript_status='queued'""", (import_id,)).rowcount


def confirm_many(store, import_id, items, acknowledged):
    """Confirm exactly the reviewed text snapshots, atomically, within one recording."""
    if acknowledged is not True or not isinstance(items, list) or not 1 <= len(items) <= segments.MAX_CLIPS:
        raise ValueError("Selecciona entre 1 y 40 textos revisados y confirma su exactitud.")
    checked = {}
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Selección inválida.")
        clip_id, text = item.get("id"), item.get("text")
        if not isinstance(clip_id, str) or not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT or clip_id in checked:
            raise ValueError("Selección inválida o duplicada.")
        checked[clip_id] = text
    with store.database.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not store.path(import_id).is_file():
            raise ValueError("La grabación extraída ya no está disponible.")
        for clip_id, text in checked.items():
            row = conn.execute("""SELECT review,transcript_status,transcript,transcript_confirmed
                FROM voice_segments WHERE id=? AND import_id=?""", (clip_id, import_id)).fetchone()
            if not row or row["review"] != "approved" or row["transcript_status"] != "completed" or row["transcript"] != text:
                raise ValueError("Algún fragmento cambió o no es válido. Actualiza la lista y revisa la selección.")
        count = 0
        for clip_id in checked:
            count += conn.execute("""UPDATE voice_segments SET transcript_confirmed=1
                WHERE id=? AND import_id=? AND transcript_confirmed=0""", (clip_id, import_id)).rowcount
    return count
