"""Postprocessing for Qwen output; preserve pitch when changing tempo."""
import io
import shutil
import subprocess
import wave
from .audio import join_wavs, split_text

MAX_TEXT = 10000


def prepare_chunk(data, speed):
    with wave.open(io.BytesIO(data),"rb") as wav:
        if wav.getnchannels()==1 and wav.getsampwidth()==2 and wav.getframerate()==24000 and speed==1:
            return data
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg es necesario para ajustar velocidad o convertir la frecuencia.")
    result=subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-i","pipe:0",
        "-af",f"atempo={speed:.6f}","-ar","24000","-ac","1","-c:a","pcm_s16le","-f","wav","pipe:1"],
        input=data,capture_output=True,timeout=120,check=False)
    if result.returncode or not result.stdout:
        raise RuntimeError("FFmpeg no pudo ajustar el audio.")
    # FFmpeg pipe headers may have an unknown size; rewrite a finite WAV.
    with wave.open(io.BytesIO(result.stdout),"rb") as source:
        frames=source.readframes(source.getnframes())
    out=io.BytesIO()
    with wave.open(out,"wb") as target:
        target.setparams((1,2,24000,0,"NONE","not compressed"))
        target.writeframes(frames)
    return out.getvalue()


def render(data, reference, device, synthesize, progress):
    chunks=split_text(data["text"],250)
    if not chunks:
        raise ValueError("Texto vacío.")
    parts=[]
    progress(0,len(chunks))
    for index,(text,end) in enumerate(chunks,1):
        wav,_=synthesize(reference,data["transcript"],text,device)
        parts.append((prepare_chunk(wav,data.get("speed",1)),end))
        progress(index,len(chunks))
    return join_wavs(parts,data.get("volume",100),data.get("pause_ms",400))
