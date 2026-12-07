"""Standalone Qwen clone smoke test; never imported by the Kokoro worker."""
import hashlib
import io
import math
import os

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
MAX_TEXT = 250


_cached_model = None
_cached_device = None
_cached_prompt = None
_cached_prompt_key = None


def generate_clone(wav, transcript, text, device="cuda"):
    global _cached_model, _cached_device, _cached_prompt, _cached_prompt_key
    if not isinstance(text,str) or not text.strip() or len(text)>MAX_TEXT:
        raise ValueError("El texto nuevo debe contener entre 1 y 250 caracteres.")
    if not isinstance(transcript,str) or not transcript.strip():
        raise ValueError("La referencia necesita una transcripción confirmada.")
    if device not in ("cpu","cuda"):
        raise ValueError("Dispositivo inválido.")
    import numpy as np
    import soundfile as sf
    import torch
    import torchaudio
    from qwen_tts import Qwen3TTSModel

    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA no disponible en .venv-qwen. Comprueba el driver y PyTorch.")
    dtype = torch.float32 if device == "cpu" else (
        torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16)
    audio, rate = sf.read(io.BytesIO(wav),dtype="float32")
    if audio.ndim != 1 or not audio.size or not np.isfinite(audio).all() or not 3 <= len(audio)/rate <= 12:
        raise ValueError("Referencia WAV inválida.")
    print("PyTorch:",torch.__version__,"| TorchAudio:",torchaudio.__version__,flush=True)
    if device == "cuda":
        print("GPU:",torch.cuda.get_device_name(0),flush=True)
    print("Cargando",MODEL_ID,"|",device,"|",dtype,flush=True)
    offline = os.environ.get("HF_HUB_OFFLINE","").upper() in ("1","TRUE","YES","ON")
    # Eager attention avoids optional FlashAttention installation on Windows.
    if _cached_model is None or _cached_device != device:
        _cached_prompt = None
        _cached_prompt_key = None
        _cached_model = None
        _cached_model = Qwen3TTSModel.from_pretrained(MODEL_ID,
            device_map="cuda:0" if device=="cuda" else "cpu",
            dtype=dtype,attn_implementation="eager",local_files_only=offline)
        _cached_device = device
    model = _cached_model
    print("Modelo cargado. Generando voz...",flush=True)
    with torch.inference_mode():
        if callable(getattr(model,"create_voice_clone_prompt",None)):
            key=(hashlib.sha256(wav).digest(),transcript.strip(),device)
            if _cached_prompt is None or _cached_prompt_key!=key:
                _cached_prompt=model.create_voice_clone_prompt(ref_audio=(audio,rate),
                    ref_text=transcript.strip(),x_vector_only_mode=False)
                _cached_prompt_key=key
            waves,sr=model.generate_voice_clone(text=text.strip(),language="Spanish",
                voice_clone_prompt=_cached_prompt,max_new_tokens=1024)
        else:
            waves,sr=model.generate_voice_clone(text=text.strip(),language="Spanish",
                ref_audio=(audio,rate),ref_text=transcript.strip(),
                x_vector_only_mode=False,max_new_tokens=1024)
    if not waves:
        raise RuntimeError("Qwen no devolvió audio.")
    samples=np.asarray(waves[0],dtype=np.float32).reshape(-1)
    if not samples.size or not np.isfinite(samples).all() or np.max(np.abs(samples))<1e-5:
        raise RuntimeError("Qwen devolvió audio vacío o inválido.")
    if not isinstance(sr,(int,np.integer)) or sr<=0 or not math.isfinite(len(samples)/sr):
        raise RuntimeError("Frecuencia de audio inválida.")
    output=io.BytesIO()
    sf.write(output,samples,int(sr),format="WAV",subtype="PCM_16")
    return output.getvalue(),len(samples)/sr
