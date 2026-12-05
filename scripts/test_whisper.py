"""Diagnose Whisper independently of Flask and the worker. No database writes."""
import argparse
import io
import os
import sys
import wave
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio", type=Path, help="Optional local WAV reference to transcribe.")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if args.offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
    print("Python:", sys.version)
    for package in ("faster-whisper", "av", "ctranslate2", "huggingface-hub", "onnxruntime", "numpy"):
        try:
            print(package + ":", version(package))
        except PackageNotFoundError:
            print(package + ": no instalado")
    from app.services.transcriptions import check_decoder_version
    check_decoder_version()
    from faster_whisper import WhisperModel
    from faster_whisper.audio import decode_audio
    print("Importaciones correctas.", flush=True)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        audio.writeframes(b"\0\0" * 24000)
    decoded = decode_audio(io.BytesIO(buffer.getvalue()), sampling_rate=16000)
    if len(decoded) != 16000:
        raise RuntimeError("Longitud de audio decodificado inesperada.")
    print("Decodificación WAV correcta.", flush=True)
    offline = os.environ.get("HF_HUB_OFFLINE", "").upper() in ("1", "TRUE", "YES", "ON")
    print("Cargando Whisper Small (CPU INT8)...", flush=True)
    model = WhisperModel("small", device="cpu", compute_type="int8", local_files_only=offline)
    print("Modelo cargado correctamente.", flush=True)
    source = str(args.audio.resolve(strict=True)) if args.audio else decoded
    parts, _ = model.transcribe(source, language="es", task="transcribe", beam_size=5,
                                condition_on_previous_text=False, vad_filter=False)
    text = " ".join(part.text.strip() for part in parts).strip()
    print("Inferencia correcta.")
    if args.audio:
        print("Texto:", text or "(sin texto)")
    else:
        print("Prueba sintética completada. El silencio no requiere texto.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
