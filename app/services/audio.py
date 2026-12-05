"""Text segmentation, WAV assembly and optional MP3 encoding."""
import io
import math
import re
import shutil
import subprocess
import wave
from array import array
import sys

from ..engines import kokoro_engine as engine

MAX_TEXT = 10000


def validate_options(text, voice, speed, device, fmt, volume, pause_ms, max_text=MAX_TEXT):
    if not isinstance(text, str) or not text.strip() or len(text) > max_text:
        raise ValueError(f"Escribe entre 1 y {max_text} caracteres.")
    engine.validate("Hola", voice, speed, device)
    if fmt not in ("wav", "mp3"):
        raise ValueError("Formato no válido.")
    if type(volume) not in (int, float) or not math.isfinite(volume) or not 0 <= volume <= 200:
        raise ValueError("Volumen no válido (0 a 200).")
    if type(pause_ms) is not int or not 0 <= pause_ms <= 2000:
        raise ValueError("Pausa no válida (0 a 2000 ms).")


def split_text(text, limit=engine.PREVIEW_LIMIT):
    """Return (text, paragraph_end) chunks, favoring sentence and word boundaries."""
    chunks = []
    paragraphs = re.split(r"\n\s*\n|\r?\n", text.strip())
    for paragraph in paragraphs:
        rest = " ".join(paragraph.split())
        if not rest:
            continue
        start = len(chunks)
        while len(rest) > limit:
            window = rest[:limit+1]
            sentences = list(re.finditer(r"[.!?…](?:[»”\"')\]]*)\s+", window))
            cut = sentences[-1].end() if sentences else 0
            if not 0 < cut <= limit:
                cut = max((m.start() for m in re.finditer(r"\s", window)), default=0)
            if not 0 < cut <= limit:
                cut = limit
            chunks.append((rest[:cut].strip(), False))
            rest = rest[cut:].lstrip()
        if rest:
            chunks.append((rest, True))
        elif len(chunks) > start:
            chunks[-1] = (chunks[-1][0], True)
    return chunks


def join_wavs(parts, volume=100, pause_ms=400):
    """PCM16 mono at 24 kHz; add silence only between paragraphs."""
    out = io.BytesIO()
    with wave.open(out, "wb") as target:
        target.setparams((1, 2, engine.SAMPLE_RATE, 0, "NONE", "not compressed"))
        for index, (data, paragraph_end) in enumerate(parts):
            with wave.open(io.BytesIO(data), "rb") as source:
                if (source.getnchannels(), source.getsampwidth(), source.getframerate()) != (1, 2, engine.SAMPLE_RATE):
                    raise ValueError("Formato WAV inesperado.")
                frames = source.readframes(source.getnframes())
            if volume != 100:
                samples = array("h")
                samples.frombytes(frames)
                if sys.byteorder != "little":
                    samples.byteswap()
                gain = volume / 100
                for i, sample in enumerate(samples):
                    samples[i] = max(-32768, min(32767, round(sample * gain)))
                if sys.byteorder != "little":
                    samples.byteswap()
                frames = samples.tobytes()
            target.writeframesraw(frames)
            if paragraph_end and index < len(parts) - 1:
                target.writeframesraw(b"\0" * (2 * engine.SAMPLE_RATE * pause_ms // 1000))
    return out.getvalue()


def encode_mp3(wav):
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg no está instalado o no está en PATH.")
    try:
        result = subprocess.run(
            ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-f", "wav",
             "-i", "pipe:0", "-c:a", "libmp3lame", "-b:a", "128k", "-f", "mp3", "pipe:1"],
            input=wav, capture_output=True, timeout=180, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("FFmpeg superó el tiempo permitido.") from exc
    if result.returncode or not result.stdout:
        raise RuntimeError("FFmpeg no pudo exportar MP3. Comprueba el codificador libmp3lame.")
    return result.stdout


def generate(job, on_progress, should_cancel, synthesize=engine.synthesize):
    chunks = split_text(job["text"])
    if not chunks:
        raise ValueError("Texto vacío.")
    parts = []
    actual = None
    for index, (text, paragraph_end) in enumerate(chunks, 1):
        if should_cancel():
            raise engine.GenerationCanceled()
        wav, actual = synthesize(text, job["voice"], job["speed"], job["device"],
                                 should_cancel=should_cancel)
        parts.append((wav, paragraph_end))
        on_progress(index, len(chunks))
    if should_cancel():
        raise engine.GenerationCanceled()
    wav = join_wavs(parts, job["volume"], job["pause_ms"])
    result = encode_mp3(wav) if job["format"] == "mp3" else wav
    if should_cancel():
        raise engine.GenerationCanceled()
    return result, actual
