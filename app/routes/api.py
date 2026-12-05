from io import BytesIO
from flask import Blueprint, current_app, jsonify, request, send_file
from ..services.diagnostics import get_diagnostics
from ..engines import kokoro_engine as engine

api = Blueprint("api", __name__)


@api.get("/health")
def health():
    return jsonify(status="ok", version=current_app.config["APP_VERSION"],
                   tts_ready=False, tts_dependencies_present=engine.dependencies_present())


@api.get("/diagnostics")
def diagnostics():
    response = jsonify(get_diagnostics())
    response.headers["Cache-Control"] = "no-store"
    return response


@api.get("/voices")
def voices():
    return jsonify(voices=engine.VOICES, engine="kokoro",
                   preview_limit=engine.PREVIEW_LIMIT,
                   dependencies_present=engine.dependencies_present())


@api.post("/preview")
def preview():
    # Local JSON requests only; no cross-origin synthesis.
    if request.host.split(":")[0] not in ("localhost", "127.0.0.1"):
        return jsonify(error="Acceso local requerido."), 403
    origin = request.headers.get("Origin")
    if origin and origin != request.host_url.rstrip("/"):
        return jsonify(error="Origen no permitido."), 403
    if request.headers.get("X-Voice-Studio") != "preview":
        return jsonify(error="Solicitud no permitida."), 403
    if not request.is_json:
        return jsonify(error="Se requiere JSON."), 415
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="JSON inválido."), 400
    text = data.get("text")
    voice = data.get("voice")
    speed = data.get("speed", 1.0)
    device = data.get("device", "auto")
    try:
        engine.validate(text, voice, speed, device)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    if not engine.dependencies_present():
        return jsonify(error="Instala las dependencias de requirements-tts.txt y reinicia Flask."), 503
    try:
        wav, actual = engine.synthesize(text, voice, speed, device)
    except engine.EngineBusy as exc:
        return jsonify(error=str(exc)), 409
    except Exception as exc:
        current_app.logger.error("Kokoro preview failed: %s", type(exc).__name__)
        return jsonify(error="No se pudo sintetizar. Comprueba eSpeak NG, los modelos descargados y PyTorch; prueba CPU. Ejecuta la prueba de consola para ver el error técnico."), 503
    response = send_file(BytesIO(wav), mimetype="audio/wav", download_name="andercode-preview.wav")
    response.headers["X-Voice-Device"] = actual
    response.headers["Cache-Control"] = "no-store"
    return response
