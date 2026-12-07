import shutil
from flask import Blueprint, current_app, jsonify, request, send_file, url_for
from ..services.diagnostics import get_diagnostics
from ..services.jobs import QueueFull, TERMINAL
from ..services.preferences import load_preferences, save_preferences, DEFAULTS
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
    if request.method in ("POST", "PUT", "DELETE") and request.headers.get("X-Voice-Studio") != "jobs":
        return jsonify(error="Solicitud no permitida."), 403


@api.after_request
def no_cache(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def store():
    return current_app.extensions["voice_jobs"]


def public_job(job):
    result = {key: job[key] for key in ("id", "status", "progress", "cancel_requested", "actual_device", "error", "created_at", "updated_at", "format", "chunks_done", "chunks_total", "elapsed_seconds")}
    if job["status"] == "completed" and store().file_size(job) is not None:
        result["audio_url"] = url_for("api.download", job_id=job["id"])
        result["edit_audio_url"] = url_for("api.edit_audio", motor="kokoro", job_id=job["id"])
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


@api.get("/history")
def history():
    query = request.args.get("q", "")[:200].strip()
    status = request.args.get("status", "")
    fmt = request.args.get("format", "")
    voice = request.args.get("voice", "")
    motor = request.args.get("engine", "")
    if motor not in ("","kokoro","qwen"):
        return jsonify(error="Motor inválido."),400
    if status not in ("", "queued", "running", *TERMINAL) or fmt not in ("", "wav", "mp3") or voice not in ("", *engine.VOICE_IDS):
        return jsonify(error="Filtro inválido."), 400
    try:
        page = max(1, min(1000000, int(request.args.get("page", 1))))
        size = int(request.args.get("size", 20))
        if size not in (10, 20, 50):
            raise ValueError()
    except ValueError:
        return jsonify(error="Paginación inválida."), 400
    from ..services import unified_history, qwen_jobs
    from .voice_imports import public_qwen
    imports_store=current_app.extensions["voice_imports"]
    entries,total,page,pages=unified_history.list_entries(store(),query,status,fmt,voice,motor,page,size)
    result=[]
    for entry in entries:
        if entry["engine"]=="qwen":
            row=qwen_jobs.get(imports_store,entry["id"])
            if not row:
                continue
            item=public_qwen(row)
            item.pop("text",None)
            item.update(engine="qwen",voice=row["profile_name"] or "Mi voz (referencia manual)",
                text_preview=row["text"][:160],text_length=len(row["text"]),
                size_bytes=unified_history.qwen_size(imports_store,row),
                edit_url=url_for("web.generator",qwen_job=row["id"]),
                retry_url=url_for("voice_imports.qwen_retry",job_id=row["id"]))
            result.append(item)
            continue
        row=store().get(entry["id"])
        if not row:
            continue
        item = public_job(row)
        item["engine"]="kokoro"
        item.update(text_preview=row["text"][:160], text_length=len(row["text"]),
                    voice=row["voice"], speed=row["speed"], device=row["device"],
                    volume=row["volume"], pause_ms=row["pause_ms"], size_bytes=store().file_size(row),
                    edit_url=url_for("web.generator", job=row["id"]),
                    delete_url=url_for("api.delete_job", job_id=row["id"]),
                    retry_url=url_for("api.retry_job", job_id=row["id"]),
                    cancel_url=url_for("api.cancel_job", job_id=row["id"]))
        result.append(item)
    return jsonify(items=result, total=total, page=page, pages=pages, stats=unified_history.statistics(store(),imports_store))


@api.get("/settings")
def get_settings():
    return jsonify(values=load_preferences(store()), defaults=DEFAULTS)


@api.put("/settings")
def update_settings():
    if not request.is_json:
        return jsonify(error="Se requiere JSON."), 415
    try:
        values = save_preferences(store(), request.get_json(silent=True))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    return jsonify(values=values, defaults=DEFAULTS)


@api.delete("/jobs/<uuid:job_id>")
def delete_job(job_id):
    try:
        if not store().delete(str(job_id)):
            return jsonify(error="Trabajo no encontrado."), 404
    except ValueError as exc:
        return jsonify(error=str(exc)), 409
    except OSError:
        return jsonify(error="No se pudo eliminar el archivo. Cierra el reproductor y vuelve a intentar."), 409
    return jsonify(deleted=True)


@api.post("/jobs/<uuid:job_id>/retry")
def retry_job(job_id):
    old = store().get(str(job_id))
    if not old:
        return jsonify(error="Trabajo no encontrado."), 404
    if old["status"] not in TERMINAL:
        return jsonify(error="El trabajo todavía está activo."), 409
    return enqueue_payload(old["text"], old["voice"], old["speed"], old["device"],
                           old["format"], old["volume"], old["pause_ms"])


def enqueue_payload(text, voice, speed, device, fmt, volume, pause_ms):
    try:
        validate_options(text, voice, speed, device, fmt, volume, pause_ms,
                         min(MAX_TEXT, current_app.config["MAX_TEXT_LENGTH"]))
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


@api.post("/jobs")
def create_job():
    if not request.is_json:
        return jsonify(error="Se requiere JSON."), 415
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="JSON inválido."), 400
    text, voice = data.get("text"), data.get("voice")
    speed, device = data.get("speed", 1.0), data.get("device", "auto")
    return enqueue_payload(text, voice, speed, device, data.get("format", "wav"),
                           data.get("volume", 100), data.get("pause_ms", 400))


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


@api.get("/dashboard")
def dashboard():
    from ..services.dashboard import overview
    return jsonify(overview(store(),current_app.extensions["voice_imports"]))


@api.post("/audio-edits/<motor>/<uuid:job_id>")
def edit_audio(motor, job_id):
    from ..services import audio_edit, qwen_jobs
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Se requiere JSON."), 400
    speed, fmt = data.get("speed"), data.get("format")
    try:
        audio_edit.validate(speed, fmt)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    key = str(job_id)
    if motor == "kokoro":
        job = store().get(key)
        path = store().audio_path(key, job["format"]) if job and job["status"]=="completed" else None
    elif motor == "qwen":
        imports = current_app.extensions["voice_imports"]
        job = qwen_jobs.get(imports, key)
        path = qwen_jobs.folder(imports,key)/("cloned."+job["format"]) if job and job["status"]=="completed" else None
    else:
        return jsonify(error="Motor inválido."), 404
    if path is None or not path.is_file():
        return jsonify(error="Audio original no disponible."), 404
    try:
        stream, size = audio_edit.export_audio(path,speed,fmt)
    except audio_edit.ExportBusy as exc:
        return jsonify(error=str(exc)), 409
    except FileNotFoundError:
        return jsonify(error="Audio original no disponible."), 404
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except (RuntimeError,OSError) as exc:
        current_app.logger.warning("Audio edit failed: %s", type(exc).__name__)
        return jsonify(error=str(exc) if isinstance(exc,RuntimeError) else "No se pudo leer o escribir el audio."), 503
    try:
        name=f"andercode-{key}-editado-{speed:.2f}x.{fmt}"
        response=send_file(stream,mimetype="audio/mpeg" if fmt=="mp3" else "audio/wav",
                           download_name=name,as_attachment=True,conditional=False)
        response.content_length=size
        return response
    except BaseException:
        stream.close()
        raise
