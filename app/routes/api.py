import shutil
from flask import Blueprint, current_app, jsonify, request, send_file, url_for
from ..services.diagnostics import get_diagnostics
from ..services.jobs import QueueFull
from ..services.audio import validate_options, MAX_TEXT
from ..engines import kokoro_engine as engine

api = Blueprint("api", __name__)


@api.before_request
def local_api():
    if request.host.split(":")[0] not in ("localhost", "127.0.0.1"):
        return jsonify(error="Acceso local requerido."), 403
    origin = request.headers.get("Origin")
    if origin and origin != request.host_url.rstrip("/"):
        return jsonify(error="Origen no permitido."), 403
    if request.method == "POST" and request.headers.get("X-Voice-Studio") != "jobs":
        return jsonify(error="Solicitud no permitida."), 403


@api.after_request
def no_cache(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def store():
    return current_app.extensions["voice_jobs"]


def public_job(job):
    result = {key: job[key] for key in ("id", "status", "progress", "cancel_requested", "actual_device", "error", "created_at", "updated_at", "format", "chunks_done", "chunks_total")}
    if job["status"] == "completed":
        result["audio_url"] = url_for("api.download", job_id=job["id"])
    return result


@api.get("/health")
def health():
    return jsonify(status="ok", version=current_app.config["APP_VERSION"],
                   tts_ready=False, tts_dependencies_present=engine.dependencies_present(),
                   queue_available=True)


@api.get("/diagnostics")
def diagnostics():
    return jsonify(get_diagnostics())


@api.get("/voices")
def voices():
    return jsonify(voices=engine.VOICES, engine="kokoro",
                   preview_limit=engine.PREVIEW_LIMIT,
                   max_text=min(MAX_TEXT, current_app.config["MAX_TEXT_LENGTH"]),
                   mp3_available=bool(shutil.which("ffmpeg")),
                   dependencies_present=engine.dependencies_present())


@api.post("/jobs")
def create_job():
    if not request.is_json:
        return jsonify(error="Se requiere JSON."), 415
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="JSON inválido."), 400
    text, voice = data.get("text"), data.get("voice")
    speed, device = data.get("speed", 1.0), data.get("device", "auto")
    try:
        fmt, volume, pause_ms = data.get("format", "wav"), data.get("volume", 100), data.get("pause_ms", 400)
        validate_options(text, voice, speed, device, fmt, volume, pause_ms, min(MAX_TEXT, current_app.config["MAX_TEXT_LENGTH"]))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    if fmt == "mp3" and not shutil.which("ffmpeg"):
        return jsonify(error="FFmpeg no encontrado. Instálalo o selecciona WAV."), 503
    if not engine.dependencies_present():
        return jsonify(error="Instala requirements-tts.txt y reinicia Flask."), 503
    try:
        job = store().enqueue(text.strip(), voice, speed, device, fmt, volume, pause_ms)
    except QueueFull as exc:
        return jsonify(error=str(exc)), 429
    result = public_job(job)
    result["status_url"] = url_for("api.job_status", job_id=job["id"])
    result["cancel_url"] = url_for("api.cancel_job", job_id=job["id"])
    return jsonify(result), 202


@api.get("/jobs/<uuid:job_id>")
def job_status(job_id):
    job = store().get(str(job_id))
    if not job:
        return jsonify(error="Trabajo no encontrado."), 404
    return jsonify(public_job(job))


@api.post("/jobs/<uuid:job_id>/cancel")
def cancel_job(job_id):
    job = store().cancel(str(job_id))
    if not job:
        return jsonify(error="Trabajo no encontrado."), 404
    return jsonify(public_job(job))


@api.get("/audios/<uuid:job_id>/download")
def download(job_id):
    job = store().get(str(job_id))
    if not job or job["status"] != "completed":
        return jsonify(error="Audio no disponible."), 404
    path = store().audio_path(str(job_id), job["format"])
    if not path.is_file():
        return jsonify(error="Archivo no encontrado."), 404
    fmt = job["format"]
    return send_file(path, mimetype="audio/mpeg" if fmt == "mp3" else "audio/wav", download_name=f"andercode-{job_id}.{fmt}")


@api.post("/preview")
def preview():
    return jsonify(error="Usa POST /api/v1/jobs para generar audio en segundo plano."), 410
