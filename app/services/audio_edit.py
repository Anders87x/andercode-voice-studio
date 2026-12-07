"""Non-destructive local audio export; no TTS, no GPU, no history writes."""
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from threading import Lock

MAX_BYTES = 128 * 1024 * 1024
TIMEOUT = 180
_export_lock = Lock()


class ExportBusy(RuntimeError):
    pass


def validate(speed, fmt):
    if type(speed) not in (int, float) or not math.isfinite(speed) or not 0.5 <= speed <= 2:
        raise ValueError("Velocidad válida: 0.50x a 2.00x.")
    if fmt not in ("wav", "mp3"):
        raise ValueError("Selecciona WAV o MP3.")


def export_audio(source, speed, fmt):
    """Return a seekable temporary stream and size. Caller owns the stream."""
    validate(speed, fmt)
    source = Path(source)
    if not source.is_file():
        raise FileNotFoundError("El audio original no está disponible.")
    if source.stat().st_size > MAX_BYTES:
        raise ValueError("El audio supera el límite de edición de 128 MiB.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg no está disponible en PATH.")
    if not _export_lock.acquire(blocking=False):
        raise ExportBusy("Ya se está exportando un audio. Inténtalo al terminar.")
    stream = None
    try:
        with tempfile.TemporaryDirectory(prefix="andercode-edit-") as temp:
            target = Path(temp) / ("edited." + fmt)
            cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                   "-i", str(source), "-map", "0:a:0", "-vn", "-sn", "-dn",
                   "-af", f"atempo={speed:.6f}", "-map_metadata", "-1"]
            cmd += ["-c:a", "libmp3lame", "-b:a", "128k"] if fmt == "mp3" else ["-c:a", "pcm_s16le"]
            cmd += ["-fs", str(MAX_BYTES), str(target)]
            try:
                result = subprocess.run(cmd, capture_output=True, timeout=TIMEOUT, check=False)
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError("La exportación superó el tiempo permitido.") from exc
            if result.returncode or not target.is_file():
                raise RuntimeError("FFmpeg no pudo exportar el audio.")
            size = target.stat().st_size
            # -fs can stop encoding at its limit without returning an error.
            # Reject near-limit files rather than deliver a truncated narration.
            if size <= 0 or size >= MAX_BYTES - 1024 * 1024:
                raise ValueError("El audio editado está vacío o supera el límite de exportación.")
            stream = tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024, mode="w+b")
            with target.open("rb") as original:
                shutil.copyfileobj(original, stream)
            stream.seek(0)
            return stream, size
    except BaseException:
        if stream is not None:
            stream.close()
        raise
    finally:
        _export_lock.release()
