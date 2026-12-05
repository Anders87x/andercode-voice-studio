from flask import Blueprint, current_app, jsonify
from ..services.diagnostics import get_diagnostics

api = Blueprint("api", __name__)


@api.get("/health")
def health():
    return jsonify(status="ok", version=current_app.config["APP_VERSION"], tts_ready=False)


@api.get("/diagnostics")
def diagnostics():
    response = jsonify(get_diagnostics())
    response.headers["Cache-Control"] = "no-store"
    return response
