from flask import Blueprint, current_app, render_template
from ..engines.kokoro_engine import VOICES, PREVIEW_LIMIT, dependencies_present

web = Blueprint("web", __name__)


@web.get("/")
def generator():
    return render_template("generator.html", max_text=current_app.config["MAX_TEXT_LENGTH"], voices=VOICES, preview_limit=PREVIEW_LIMIT, installed=dependencies_present())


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
