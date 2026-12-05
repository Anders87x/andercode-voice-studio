import os


class Config:
    APP_VERSION = "0.1.1"
    MAX_TEXT_LENGTH = int(os.environ.get("VOICE_MAX_TEXT", "10000"))
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024
