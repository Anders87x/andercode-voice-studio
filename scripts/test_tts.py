"""Run from the project root: python -m scripts.test_tts --device cpu."""
import argparse
from pathlib import Path
from time import perf_counter
from app.engines.kokoro_engine import synthesize, VOICE_IDS


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    parser.add_argument("--voice", choices=sorted(VOICE_IDS), default="ef_dora")
    parser.add_argument("--text", default="Hola, bienvenidos a AnderCode Voice Studio. Esta es nuestra primera prueba de voz en español.")
    args = parser.parse_args()
    import torch
    import wave
    import io
    print("PyTorch:", torch.__version__, "| CUDA:", torch.cuda.is_available())
    start = perf_counter()
    wav, device = synthesize(args.text, args.voice, device=args.device)
    elapsed = perf_counter() - start
    output = Path("storage") / "tts-test" / (args.voice + "-" + device + ".wav")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(wav)
    with wave.open(io.BytesIO(wav), "rb") as audio:
        duration = audio.getnframes() / audio.getframerate()
    print(f"Dispositivo: {device} | Audio: {duration:.2f}s | Tiempo: {elapsed:.2f}s")
    print("WAV:", output.resolve())


if __name__ == "__main__":
    main()
