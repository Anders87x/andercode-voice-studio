from flask import Blueprint, current_app, jsonify, request, send_file, url_for
from ..services.voice_imports import tools_available, MAX_DURATION

imports = Blueprint("voice_imports", __name__)


@imports.before_request
def local_only():
    if request.host.split(":")[0] not in ("localhost", "127.0.0.1"):
        return jsonify(error="Acceso local requerido."), 403
    origin = request.headers.get("Origin")
    if origin and origin != request.host_url.rstrip("/"):
        return jsonify(error="Origen no permitido."), 403
    if request.method in ("POST", "DELETE") and request.headers.get("X-Voice-Studio") != "imports":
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
