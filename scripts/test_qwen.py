"""First real Qwen clone test, using only confirmed references from the local DB."""
import argparse
import os
from pathlib import Path
from time import perf_counter
from uuid import uuid4
from app.config import Config
from app.services.voice_imports import VoiceImportStore
from app.services import segments, qwen_references

DEFAULT_TEXT = "Hola muchachos, bienvenidos a AnderCode. Esta es nuestra primera prueba de clonación de voz con inteligencia artificial local."


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list",action="store_true",help="List confirmed reference IDs without loading Qwen.")
    parser.add_argument("--reference",help="UUID of an approved, confirmed fragment.")
    parser.add_argument("--text",default=DEFAULT_TEXT)
    parser.add_argument("--device",choices=["cuda","cpu"],default="cuda")
    parser.add_argument("--offline",action="store_true")
    parser.add_argument("--confirm-own-voice",action="store_true",help="Confirm that the reference is your own authorized voice.")
    args=parser.parse_args()
    store=VoiceImportStore(Config.JOB_DB,Config.AUDIO_DIR.parent/"voice-imports")
    if args.list:
        refs=qwen_references.list_references(store)
        print("Referencias disponibles:",len(refs))
        for item in refs:
            print(item["id"],"|",item["source_name"],"|",round(item["start_frame"]/segments.RATE,1),"s |",round(item["duration"],1),"s")
        return 0
    if not args.confirm_own_voice:
        parser.error("Confirma que utilizas tu propia voz con --confirm-own-voice.")
    if args.offline:
        os.environ["HF_HUB_OFFLINE"]="1"
    from app.engines.qwen_engine import generate_clone, MAX_TEXT
    if not args.text.strip() or len(args.text)>MAX_TEXT:
        parser.error("Texto de 1 a 250 caracteres.")
    clip=qwen_references.choose_reference(store,args.reference)
    print("Referencia:",clip["id"],"|",clip["source_name"],"|",round(clip["duration"],1),"s",flush=True)
    wav=segments.clip_wav(store,clip)
    start=perf_counter()
    output,duration=generate_clone(wav,clip["transcript"],args.text,args.device)
    # Distinct folder per run; never overwrite original or previous samples.
    target=Config.AUDIO_DIR.parent/"qwen-tests"/str(uuid4())
    target.mkdir(parents=True)
    (target/"reference.wav").write_bytes(wav)
    (target/"cloned.wav").write_bytes(output)
    print("Audio generado:",round(duration,2),"s | Tiempo total:",round(perf_counter()-start,2),"s")
    print("Referencia:",target/"reference.wav")
    print("Voz clonada:",target/"cloned.wav")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
