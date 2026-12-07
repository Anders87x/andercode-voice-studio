import os
from pathlib import Path


class Config:
    APP_VERSION = "0.3.1"
    MAX_TEXT_LENGTH = int(os.environ.get("VOICE_MAX_TEXT", "10000"))
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024
    JOB_DB = Path(__file__).resolve().parent.parent / "instance" / "jobs.sqlite3"
    AUDIO_DIR = Path(__file__).resolve().parent.parent / "storage" / "audios"
