"""Start and supervise the local web server and worker in one console."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
import webbrowser
from app.config import Config

ROOT = Path(__file__).resolve().parent
URL = "http://127.0.0.1:5001"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="Use cached Hugging Face model files only.")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", 5001))
        except OSError:
            print("Puerto 5001 ocupado. Cierra el servidor anterior antes de iniciar.")
            return 1
    env = os.environ.copy()
    if args.offline:
        env["HF_HUB_OFFLINE"] = "1"
    children = []
    try:
        for script in ("worker.py", "run.py"):
            children.append(subprocess.Popen([sys.executable, str(ROOT / script)], cwd=ROOT, env=env))
        for _ in range(100):
            if any(child.poll() is not None for child in children):
                raise RuntimeError("Un proceso terminó durante el inicio. Revisa los mensajes anteriores.")
            try:
                with urlopen(URL + "/api/v1/health", timeout=0.5) as response:
                    health = json.load(response)
                if health.get("version") == Config.APP_VERSION:
                    break
            except (OSError, ValueError):
                pass
            time.sleep(0.2)
        else:
            raise RuntimeError("El servidor no respondió correctamente.")
        print("Voice Studio listo:", URL, "| Ctrl+C para detener ambos procesos.")
        if not args.no_browser:
            webbrowser.open(URL)
        while all(child.poll() is None for child in children):
            time.sleep(0.5)
        raise RuntimeError("Un proceso se detuvo. Revisa la consola.")
    except KeyboardInterrupt:
        print("Deteniendo Voice Studio...")
        return 0
    except (OSError, RuntimeError) as exc:
        print(exc)
        return 1
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    raise SystemExit(main())
