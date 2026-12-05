from pathlib import Path
from flask import Flask
from .config import Config


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    from .services.jobs import JobStore
    store = JobStore(app.config["JOB_DB"], app.config["AUDIO_DIR"])
    store.initialize()
    app.extensions["voice_jobs"] = store

    from .services.voice_imports import VoiceImportStore
    import_store = VoiceImportStore(app.config["JOB_DB"], Path(app.config["AUDIO_DIR"]).parent / "voice-imports")
    import_store.initialize()
    app.extensions["voice_imports"] = import_store

    from .routes.voice_imports import imports
    from .routes.web import web
    from .routes.api import api

    app.register_blueprint(web)
    app.register_blueprint(api, url_prefix="/api/v1")
    app.register_blueprint(imports, url_prefix="/api/v1/voice-imports")
    return app
