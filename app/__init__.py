from flask import Flask
from .config import Config


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    from .routes.web import web
    from .routes.api import api

    app.register_blueprint(web)
    app.register_blueprint(api, url_prefix="/api/v1")
    return app
