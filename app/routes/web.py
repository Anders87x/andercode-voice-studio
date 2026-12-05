import shutil
from flask import Blueprint, current_app, render_template
from ..engines.kokoro_engine import VOICES, dependencies_present
from ..services.audio import MAX_TEXT

web = Blueprint("web", __name__)


@web.get("/")
def generator():
    return render_template("generator.html", max_text=min(MAX_TEXT, current_app.config["MAX_TEXT_LENGTH"]), voices=VOICES, installed=dependencies_present(), mp3_available=bool(shutil.which("ffmpeg")))


@web.get("/voices")
def voices():
    return render_template("voices.html", voices=VOICES)


@web.get("/history")
def history():
    return render_template("history.html")


@web.get("/settings")
def settings():
    return render_template("settings.html")


@web.get("/my-voice")
def my_voice():
    return render_template("my_voice.html")
