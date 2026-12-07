import shutil
import uuid
from flask import Blueprint, current_app, render_template, request, abort
from ..engines.kokoro_engine import VOICES, VOICE_IDS, dependencies_present
from ..services.audio import MAX_TEXT
from ..services.preferences import load_preferences

web = Blueprint("web", __name__)


@web.before_request
def local_web():
    if request.host.split(":")[0] not in ("localhost", "127.0.0.1"):
        abort(403)


@web.after_request
def private_pages(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def store():
    return current_app.extensions["voice_jobs"]


@web.get("/")
def generator():
    prefs = load_preferences(store())
    text = ""
    notice = ""
    job_id = request.args.get("job")
    if job_id:
        try:
            job = store().get(str(uuid.UUID(job_id)))
        except ValueError:
            job = None
        if not job:
            abort(404)
        text = job["text"]
        prefs = {key: job[key] for key in prefs}
        notice = "Texto y opciones recuperados del historial. Generar creará un nuevo trabajo."
    if not job_id and request.args.get("voice") in VOICE_IDS:
        prefs["voice"] = request.args["voice"]
    mp3_available = bool(shutil.which("ffmpeg"))
    if prefs["format"] == "mp3" and not mp3_available:
        prefs["format"] = "wav"
        notice += " FFmpeg no disponible: se seleccionó WAV."
    from ..services import voice_profiles, qwen_jobs
    profiles = [p for p in voice_profiles.list_profiles(current_app.extensions["voice_imports"]) if p["available"]]
    return render_template("generator.html", profiles=profiles, qwen_available=qwen_jobs.available(), max_text=min(MAX_TEXT, current_app.config["MAX_TEXT_LENGTH"]),
                           voices=VOICES, installed=dependencies_present(), mp3_available=mp3_available,
                           prefs=prefs, initial_text=text, edit_notice=notice)


@web.get("/voices")
def voices():
    return render_template("voices.html", voices=VOICES, installed=dependencies_present(), prefs=load_preferences(store()))


@web.get("/history")
def history():
    return render_template("history.html", voices=VOICES)


@web.get("/settings")
def settings():
    return render_template("settings.html", voices=VOICES, prefs=load_preferences(store()))


@web.get("/my-voice")
def my_voice():
    return render_template("my_voice.html")


@web.get("/my-voice/<uuid:item_id>/segments")
def voice_segments(item_id):
    item = current_app.extensions["voice_imports"].get(str(item_id))
    if not item or item["status"] != "completed":
        abort(404)
    return render_template("voice_segments.html", item=item)


@web.get("/my-voice/qwen")
def qwen_test():
    from ..services.qwen_references import list_references
    refs = list_references(current_app.extensions["voice_imports"])
    from ..services.voice_profiles import list_profiles
    profiles = [p for p in list_profiles(current_app.extensions["voice_imports"], refs) if p["available"]]
    requested = request.args.get("profile")
    selected = next((p["id"] for p in profiles if p["id"] == requested), None)
    if not selected and not requested:
        selected = next((p["id"] for p in profiles if p["is_default"]), None)
    return render_template("qwen_test.html", refs=refs, profiles=profiles, selected_profile=selected, max_text=min(MAX_TEXT,current_app.config["MAX_TEXT_LENGTH"]))


@web.get("/my-voice/profiles")
def voice_profiles():
    from ..services.qwen_references import list_references
    return render_template("voice_profiles.html", refs=list_references(current_app.extensions["voice_imports"]))
