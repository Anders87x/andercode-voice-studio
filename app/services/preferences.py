"""Validated, local generator defaults."""
import json
from .audio import validate_options

DEFAULTS = {"voice": "ef_dora", "speed": 1.0, "device": "auto", "format": "wav",
            "volume": 100, "pause_ms": 400}


def validate_preferences(data):
    if not isinstance(data, dict) or set(data) != set(DEFAULTS):
        raise ValueError("Configuración incompleta o inválida.")
    validate_options("Hola", data["voice"], data["speed"], data["device"],
                     data["format"], data["volume"], data["pause_ms"])
    return {key: data[key] for key in DEFAULTS}


def load_preferences(store):
    raw = store.get_settings()
    if raw:
        try:
            return validate_preferences(json.loads(raw))
        except (ValueError, TypeError):
            pass
    return DEFAULTS.copy()


def save_preferences(store, data):
    values = validate_preferences(data)
    store.save_settings(json.dumps(values, ensure_ascii=False))
    return values
