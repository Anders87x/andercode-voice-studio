from io import BytesIO
from flask import Blueprint, current_app, jsonify, request, send_file, url_for
from ..services.voice_imports import tools_available, MAX_DURATION
from ..services import segments, transcriptions, qwen_jobs, voice_profiles

imports = Blueprint("voice_imports", __name__)


@imports.before_request
def local_only():
    if request.host.split(":")[0] not in ("localhost", "127.0.0.1"):
        return jsonify(error="Acceso local requerido."), 403
    origin = request.headers.get("Origin")
    if origin and origin != request.host_url.rstrip("/"):
        return jsonify(error="Origen no permitido."), 403
    if request.method in ("POST", "PUT", "DELETE") and request.headers.get("X-Voice-Studio") != "imports":
        return jsonify(error="Solicitud no permitida."), 403


@imports.after_request
def private(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def store():
    return current_app.extensions["voice_imports"]


def public(item):
    row = {key: item[key] for key in ("id", "source_name", "source_bytes", "status", "duration", "audio_bytes", "error", "created_at")}
    if item["status"] == "completed" and store().path(item["id"]).is_file():
        row["audio_url"] = url_for("voice_imports.audio", item_id=item["id"])
    row["segments_url"] = url_for("web.voice_segments", item_id=item["id"])
    row["delete_url"] = url_for("voice_imports.delete", item_id=item["id"])
    row["cancel_url"] = url_for("voice_imports.cancel", item_id=item["id"])
    return row


@imports.get("/")
def index():
    try:
        page = int(request.args.get("page", 1))
    except ValueError:
        return jsonify(error="Página inválida."), 400
    rows, total, page, pages, active = store().list(page=page)
    return jsonify(items=[public(row) for row in rows], total=total, page=page, pages=pages,
                   active=active, tools_available=tools_available(), max_duration=MAX_DURATION)


@imports.post("/")
def create():
    if not request.is_json:
        return jsonify(error="Se requiere JSON."), 415
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or data.get("authorized") is not True:
        return jsonify(error="Confirma que las grabaciones son tuyas o tienes autorización."), 400
    if not tools_available():
        return jsonify(error="Se requieren FFmpeg y ffprobe en PATH."), 503
    try:
        rows = store().enqueue(data.get("paths"))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except OSError:
        return jsonify(error="No se pudo acceder a un archivo local."), 400
    return jsonify(items=[public(row) for row in rows]), 202


@imports.get("/<uuid:item_id>/audio")
def audio(item_id):
    item = store().get(str(item_id))
    if not item or item["status"] != "completed":
        return jsonify(error="Audio no disponible."), 404
    path = store().path(str(item_id))
    if not path.is_file():
        return jsonify(error="Archivo no encontrado."), 404
    return send_file(path, mimetype="audio/wav", download_name=f"referencia-{item_id}.wav")


@imports.post("/<uuid:item_id>/cancel")
def cancel(item_id):
    try:
        if not store().cancel(str(item_id)):
            return jsonify(error="Importación no encontrada."), 404
    except ValueError as exc:
        return jsonify(error=str(exc)), 409
    return jsonify(canceled=True)


@imports.delete("/<uuid:item_id>")
def delete(item_id):
    try:
        if not store().delete(str(item_id)):
            return jsonify(error="Importación no encontrada."), 404
    except (ValueError, OSError):
        return jsonify(error="No se puede eliminar todavía. Cierra el reproductor y comprueba el estado."), 409
    return jsonify(deleted=True)


@imports.get("/<uuid:item_id>/segments")
def analysis(item_id):
    item = store().get(str(item_id))
    if not item:
        return jsonify(error="Grabación no encontrada."), 404
    state, clips = segments.get_analysis(store(), str(item_id))
    for clip in clips:
        clip["start"] = clip["start_frame"] / segments.RATE
        clip["duration"] = (clip["end_frame"]-clip["start_frame"]) / segments.RATE
        clip["audio_url"] = url_for("voice_imports.segment_audio", clip_id=clip["id"])
        clip["review_url"] = url_for("voice_imports.segment_review", clip_id=clip["id"])
        clip["transcript_url"] = url_for("voice_imports.transcript", clip_id=clip["id"])
    return jsonify(state=state, clips=clips, whisper_available=transcriptions.available(),
                   model=transcriptions.MODEL, transcribe_url=url_for('voice_imports.transcribe_all', item_id=item_id),
                   cancel_transcripts_url=url_for('voice_imports.cancel_transcripts', item_id=item_id),
                   confirm_many_url=url_for('voice_imports.confirm_transcripts', item_id=item_id))


@imports.post("/<uuid:item_id>/segments")
def analyze(item_id):
    try:
        segments.enqueue(store(), str(item_id))
    except ValueError as exc:
        return jsonify(error=str(exc)), 409
    return jsonify(status="queued"), 202


@imports.get("/segments/<uuid:clip_id>/audio")
def segment_audio(clip_id):
    clip = segments.get_clip(store(), str(clip_id))
    if not clip:
        return jsonify(error="Fragmento no encontrado."), 404
    try:
        data = segments.clip_wav(store(), clip)
    except (OSError, ValueError, EOFError):
        return jsonify(error="El audio original extraído no está disponible."), 404
    return send_file(BytesIO(data), mimetype="audio/wav", download_name=f"fragmento-{clip_id}.wav")


@imports.put("/segments/<uuid:clip_id>/review")
def segment_review(clip_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="JSON inválido."), 400
    try:
        found = segments.review(store(), str(clip_id), data.get("review"))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    if not found:
        return jsonify(error="Fragmento no encontrado."), 404
    return jsonify(review=data["review"])


@imports.post("/<uuid:item_id>/transcriptions")
def transcribe_all(item_id):
    if not transcriptions.available():
        return jsonify(error="Instala requirements-whisper.txt y reinicia el programa."), 503
    try:
        count = transcriptions.enqueue(store(), str(item_id))
    except ValueError as exc:
        return jsonify(error=str(exc)), 409
    return jsonify(queued=count), 202


@imports.post("/<uuid:item_id>/transcriptions/cancel")
def cancel_transcripts(item_id):
    return jsonify(canceled=transcriptions.cancel_queued(store(), str(item_id)))


@imports.route("/segments/<uuid:clip_id>/transcript", methods=["POST","PUT"])
def transcript(clip_id):
    clip = segments.get_clip(store(), str(clip_id))
    if not clip:
        return jsonify(error="Fragmento no encontrado."), 404
    try:
        if request.method == "POST":
            if not transcriptions.available():
                return jsonify(error="Instala requirements-whisper.txt y reinicia el programa."), 503
            return jsonify(queued=transcriptions.enqueue(store(), clip["import_id"], str(clip_id))), 202
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify(error="JSON inválido."), 400
        if not transcriptions.save(store(), str(clip_id), data.get("text"), data.get("confirmed")):
            return jsonify(error="Fragmento no encontrado."), 404
    except ValueError as exc:
        return jsonify(error=str(exc)), 409
    return jsonify(saved=True)


@imports.post("/<uuid:item_id>/transcriptions/confirm")
def confirm_transcripts(item_id):
    if not store().get(str(item_id)):
        return jsonify(error="Grabación no encontrada."), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="JSON inválido."), 400
    try:
        count = transcriptions.confirm_many(store(), str(item_id), data.get("items"), data.get("acknowledged"))
    except ValueError as exc:
        return jsonify(error=str(exc)), 409
    return jsonify(confirmed=count)


def public_qwen(job):
    result = {key: job[key] for key in ("id","source_name","text","device","status","cancel_requested","duration","error","created_at","profile_name","format","speed","volume","pause_ms","elapsed_seconds")}
    result.update(qwen_jobs.progress_info(store(),job))
    result["status_url"]=url_for("voice_imports.qwen_status",job_id=job["id"])
    result["actual_device"]=job["actual_device"] or ("automático (sin registro)" if job["device"]=="auto" else job["device"])
    if job["status"]=="completed" and (qwen_jobs.folder(store(),job["id"])/("cloned."+job["format"])).is_file():
        result["audio_url"]=url_for("voice_imports.qwen_audio",job_id=job["id"])
        result["edit_audio_url"]=url_for("api.edit_audio",motor="qwen",job_id=job["id"])
    result["cancel_url"]=url_for("voice_imports.qwen_cancel",job_id=job["id"])
    result["delete_url"]=url_for("voice_imports.qwen_delete",job_id=job["id"])
    return result


@imports.get("/qwen/jobs")
def qwen_list():
    return jsonify(items=[public_qwen(job) for job in qwen_jobs.list_jobs(store())], available=qwen_jobs.available())


@imports.post("/qwen/jobs")
def qwen_create():
    if not request.is_json:
        return jsonify(error="Se requiere JSON."),415
    data=request.get_json(silent=True)
    if not isinstance(data,dict):
        return jsonify(error="JSON inválido."),400
    if not qwen_jobs.available():
        return jsonify(error="No se encontró .venv-qwen. Instala el motor primero."),503
    try:
        job=qwen_jobs.enqueue(store(),data.get("reference"),data.get("text"),data.get("device"),data.get("authorized"),data.get("profile"),
            data.get("speed",1),data.get("volume",100),data.get("pause_ms",400),data.get("format","wav"),
            min(qwen_jobs.MAX_TEXT,current_app.config["MAX_TEXT_LENGTH"]))
    except ValueError as exc:
        return jsonify(error=str(exc)),400
    return jsonify(public_qwen(job)),202


@imports.get("/qwen/jobs/<uuid:job_id>")
def qwen_status(job_id):
    job=qwen_jobs.get(store(),str(job_id))
    if not job:
        return jsonify(error="Trabajo no encontrado."),404
    return jsonify(public_qwen(job))


@imports.post("/qwen/jobs/<uuid:job_id>/cancel")
def qwen_cancel(job_id):
    job=qwen_jobs.cancel(store(),str(job_id))
    if not job:
        return jsonify(error="Trabajo no encontrado."),404
    return jsonify(public_qwen(job))


@imports.delete("/qwen/jobs/<uuid:job_id>")
def qwen_delete(job_id):
    try:
        if not qwen_jobs.delete(store(),str(job_id)):
            return jsonify(error="Trabajo no encontrado."),404
    except (ValueError,OSError):
        return jsonify(error="No se puede eliminar. Espera a que termine o cierra el reproductor."),409
    return jsonify(deleted=True)


@imports.get("/qwen/jobs/<uuid:job_id>/audio")
def qwen_audio(job_id):
    job=qwen_jobs.get(store(),str(job_id))
    if not job or job["status"]!="completed":
        return jsonify(error="Audio no disponible."),404
    path=qwen_jobs.folder(store(),str(job_id))/("cloned."+job["format"])
    if not path.is_file():
        return jsonify(error="Archivo no encontrado."),404
    return send_file(path,mimetype="audio/mpeg" if job["format"]=="mp3" else "audio/wav",download_name=f"andercode-qwen-{job_id}.{job['format']}")


@imports.get("/profiles")
def profiles_list():
    return jsonify(items=voice_profiles.list_profiles(store()))


@imports.post("/profiles")
def profiles_create():
    try:
        profile_id = voice_profiles.save(store(),request.get_json(silent=True))
    except ValueError as exc:
        return jsonify(error=str(exc)),400
    return jsonify(id=profile_id),201


@imports.put("/profiles/<uuid:profile_id>")
def profiles_update(profile_id):
    try:
        voice_profiles.save(store(),request.get_json(silent=True),str(profile_id))
    except ValueError as exc:
        return jsonify(error=str(exc)),400
    return jsonify(saved=True)


@imports.delete("/profiles/<uuid:profile_id>")
def profiles_delete(profile_id):
    if not voice_profiles.delete(store(),str(profile_id)):
        return jsonify(error="Perfil no encontrado."),404
    return jsonify(deleted=True)


@imports.post("/qwen/jobs/<uuid:job_id>/retry")
def qwen_retry(job_id):
    old=qwen_jobs.get(store(),str(job_id))
    if not old:
        return jsonify(error="Trabajo no encontrado."),404
    if old["status"] in ("queued","running"):
        return jsonify(error="El trabajo sigue activo."),409
    data=request.get_json(silent=True)
    if not isinstance(data,dict) or data.get("authorized") is not True:
        return jsonify(error="Confirma la autorización de la voz."),400
    if not qwen_jobs.available():
        return jsonify(error="No se encontró .venv-qwen."),503
    profiles=voice_profiles.list_profiles(store())
    profile=next((p["id"] for p in profiles if p["available"] and p["clip_id"]==old["clip_id"] and p["name"]==old["profile_name"]),None)
    try:
        job=qwen_jobs.enqueue(store(),old["clip_id"],old["text"],old["device"],True,profile,
            old["speed"],old["volume"],old["pause_ms"],old["format"],
            min(qwen_jobs.MAX_TEXT,current_app.config["MAX_TEXT_LENGTH"]),
            expected_reference_text=old["reference_text"])
    except ValueError as exc:
        return jsonify(error=str(exc)),409
    return jsonify(public_qwen(job)),202
