"""Short, local Spanish synthesis for the stage 1.1 validation."""
import io
import math
import threading
import importlib.util

VOICES = (
    {"id": "ef_dora", "name": "Dora", "gender": "Femenina", "language": "es"},
    {"id": "em_alex", "name": "Alex", "gender": "Masculina", "language": "es"},
    {"id": "em_santa", "name": "Santa", "gender": "Masculina", "language": "es"},
)
VOICE_IDS = {voice["id"] for voice in VOICES}
PREVIEW_LIMIT = 250
SAMPLE_RATE = 24000
_lock = threading.Lock()
_pipelines = {}


class EngineBusy(Exception):
    pass


class GenerationCanceled(Exception):
    pass


def dependencies_present():
    return all(importlib.util.find_spec(name) is not None for name in (
        "kokoro", "torch", "soundfile", "numpy"
    ))


def validate(text, voice, speed, device):
    if not isinstance(text, str) or not text.strip() or len(text) > PREVIEW_LIMIT:
        raise ValueError(f"Escribe entre 1 y {PREVIEW_LIMIT} caracteres.")
    if not isinstance(voice, str) or voice not in VOICE_IDS:
        raise ValueError("Voz no válida.")
    if type(speed) not in (int, float) or not math.isfinite(speed) or not 0.5 <= speed <= 2:
        raise ValueError("Velocidad no válida (0.5 a 2.0).")
    if device not in ("auto", "cpu", "cuda"):
        raise ValueError("Dispositivo no válido.")


def synthesize(text, voice, speed=1.0, device="auto", should_cancel=None):
    """Return WAV bytes and actual device; only one inference at a time."""
    validate(text, voice, speed, device)
    if not _lock.acquire(blocking=False):
        raise EngineBusy("Hay otra generación en curso.")
    try:
        def check_cancel():
            if should_cancel and should_cancel():
                raise GenerationCanceled("Generación cancelada.")

        check_cancel()
        import numpy as np
        import soundfile as sf
        import torch
        from kokoro import KPipeline

        actual = ("cuda" if torch.cuda.is_available() else "cpu") if device == "auto" else device
        if actual == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA no disponible; prueba CPU.")
        # Keep only one model loaded; changing device releases the previous pipeline.
        if actual not in _pipelines:
            _pipelines.clear()
            _pipelines[actual] = KPipeline(lang_code="e", repo_id="hexgrad/Kokoro-82M", device=actual)
        check_cancel()
        pipeline = _pipelines[actual]
        chunks = []
        with torch.inference_mode():
            for _, phonemes, audio in pipeline(text.strip(), voice=voice, speed=float(speed)):
                check_cancel()
                if audio is None or not phonemes:
                    raise RuntimeError("El motor no generó audio para un fragmento.")
                if hasattr(audio, "detach"):
                    audio = audio.detach().cpu().numpy()
                part = np.asarray(audio, dtype=np.float32).reshape(-1)
                if not part.size or not np.isfinite(part).all():
                    raise RuntimeError("El motor devolvió audio inválido.")
                chunks.append(part)
        if not chunks:
            raise RuntimeError("No se generó audio.")
        result = np.concatenate(chunks)
        if np.max(np.abs(result)) < 1e-5:
            raise RuntimeError("El audio está en silencio; revisa eSpeak NG.")
        output = io.BytesIO()
        sf.write(output, result, SAMPLE_RATE, format="WAV", subtype="PCM_16")
        check_cancel()
        return output.getvalue(), actual
    finally:
        _lock.release()


def release_model():
    """Release cached Kokoro pipelines before running the isolated Qwen process."""
    import gc
    import sys
    with _lock:
        _pipelines.clear()
        gc.collect()
        torch = sys.modules.get("torch")
        if torch is not None and torch.cuda.is_initialized():
            torch.cuda.empty_cache()
