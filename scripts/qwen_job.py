"""Child process for one Qwen request. Runs only in .venv-qwen."""
import argparse
import json
import os
from pathlib import Path
import threading
import time


def watch_parent(pid, stop):
    # Windows: hold a process handle and wait for parent exit, even if the
    # launcher terminates the worker abruptly. POSIX: observe reparenting.
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE,wintypes.DWORD]
        kernel.WaitForSingleObject.restype = wintypes.DWORD
        handle = kernel.OpenProcess(0x00100000,False,pid)
        if not handle:
            os._exit(2)
        while not stop.exists():
            result = kernel.WaitForSingleObject(handle, 250)
            if result != 0x102:  # WAIT_TIMEOUT
                os._exit(2)
        os._exit(2)
    else:
        while os.getppid() == pid and not stop.exists():
            time.sleep(.5)
        os._exit(2)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--folder",type=Path,required=True)
    parser.add_argument("--device",choices=["cpu","cuda"],required=True)
    parser.add_argument("--parent",type=int,required=True)
    args=parser.parse_args()
    # On Windows a venv redirector may be the immediate parent.
    if os.name != "nt" and os.getppid()!=args.parent:
        return 2
    threading.Thread(target=watch_parent,args=(args.parent,args.folder/"stop"),daemon=True).start()
    from app.engines.qwen_engine import generate_clone
    data=json.loads((args.folder/"input.json").read_text(encoding="utf-8"))
    audio,_=generate_clone((args.folder/"reference.wav").read_bytes(),data["transcript"],data["text"],args.device)
    temp=args.folder/"cloned.part"
    temp.write_bytes(audio)
    temp.replace(args.folder/"cloned.wav")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
