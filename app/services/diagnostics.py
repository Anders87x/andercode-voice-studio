"""Read-only environment checks; no model downloads or GPU initialization in Flask."""
import importlib.metadata
import platform
import shutil
import subprocess
import sys


def package_version(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def probe(command, timeout=5):
    if not shutil.which(command[0]):
        return {"status": "missing", "detail": "No encontrado en PATH"}
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, errors="replace",
            timeout=timeout, check=False, shell=False,
        )
        lines = result.stdout.strip().splitlines()
        if result.returncode != 0:
            return {"status": "error", "detail": "El comando devolvió un error"}
        return {"status": "ok", "detail": (lines[0] if lines else "Disponible")[:250]}
    except (OSError, subprocess.TimeoutExpired):
        return {"status": "error", "detail": "No se pudo completar la comprobación"}


def get_diagnostics():
    return {
        "python": platform.python_version(),
        "platform": platform.system(),
        "flask": package_version("Flask"),
        "ffmpeg": probe(["ffmpeg", "-version"]),
        "ffprobe": probe(["ffprobe", "-version"]),
        "espeak": probe(["espeak-ng", "--version"]),
        "gpu": probe(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"]),
        "torch": package_version("torch"),
        "kokoro": package_version("kokoro"),
        "cuda": "Ejecuta python -m scripts.test_tts --device cuda para comprobar la síntesis real",
    }
