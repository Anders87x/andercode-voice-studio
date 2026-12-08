# Instalación completa — AnderCode Voice Studio 0.3.1

[Volver al README](../README.md)

## Preparación

Instala Python 3.12 de 64 bits, Git, FFmpeg/FFprobe con libmp3lame y eSpeak NG. Comprueba que los ejecutables estén en PATH. Reinicia PowerShell tras cambiar PATH. Las rutas relativas de los comandos se resuelven desde la raíz del repositorio. No hace falta activar los entornos: se llama a su Python explícitamente.

```powershell
git clone https://github.com/Anders87x/andercode-voice-studio.git
cd andercode-voice-studio
py -3.12 --version
ffmpeg -version
ffprobe -version
espeak-ng --version
ffmpeg -encoders | Select-String libmp3lame
```

Descargas oficiales: [Python](https://www.python.org/downloads/), [Git](https://git-scm.com/downloads), [FFmpeg](https://ffmpeg.org/download.html), [eSpeak NG](https://github.com/espeak-ng/espeak-ng/releases). No ejecutes instaladores de procedencia desconocida.

## Entorno principal: Kokoro

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
```

Elige **una** opción de PyTorch.

### CPU

```powershell
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
```

### NVIDIA CUDA

Comprueba nvidia-smi. Consulta el selector oficial de [PyTorch](https://pytorch.org/get-started/locally/) para obtener el índice de wheels adecuado a Windows, Python 3.12 y el driver. Usa el Python de .venv con el comando de instalación seleccionado. No instales un wheel CPU después de instalar el CUDA que deseas utilizar. Si cambias de distribución, comprueba las dependencias y la detección de CUDA.

### Instalar dependencias y probar

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-tts.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__); print('CUDA:', torch.cuda.is_available())"
.\.venv\Scripts\python.exe -m scripts.test_tts --device cpu --voice ef_dora
```

Si CUDA está disponible, prueba también:

```powershell
.\.venv\Scripts\python.exe -m scripts.test_tts --device cuda --voice em_alex
```

Escucha los WAV en storage/tts-test/. La primera prueba puede descargar pesos desde Hugging Face. Si falla eSpeak NG, revisa tanto la instalación nativa como PATH.

## Instalar Whisper y Qwen

Detén Voice Studio antes de instalar.

### Whisper en .venv

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-whisper.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m scripts.test_whisper
```

Faster Whisper 1.2.1 usa el modelo small multilingüe en CPU INT8. El archivo limita PyAV a versiones inferiores a 19 por compatibilidad. Esta prueba decodifica un WAV sintético y carga el modelo sin modificar SQLite. Puedes añadir --audio "D:\Audio\referencia.wav" para probar tu propio archivo. Whisper es opcional si se transcribe manualmente.

### Qwen en .venv-qwen

Crea un entorno separado. No instales Qwen en .venv.

```powershell
py -3.12 -m venv .venv-qwen
.\.venv-qwen\Scripts\python.exe -m pip install --upgrade pip
```

Elige una distribución:

**NVIDIA CUDA 12.6 (configuración de referencia del proyecto, requiere driver compatible):**

```powershell
nvidia-smi
.\.venv-qwen\Scripts\python.exe -m pip install torch==2.8.0 torchvision==0.23.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu126
```

**CPU (alternativa más lenta, sin NVIDIA):**

```powershell
.\.venv-qwen\Scripts\python.exe -m pip install torch==2.8.0 torchvision==0.23.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cpu
```

Completa la instalación:

```powershell
.\.venv-qwen\Scripts\python.exe -m pip install -r requirements-qwen.txt
.\.venv-qwen\Scripts\python.exe -m pip check
.\.venv-qwen\Scripts\python.exe -c "import flask, torch, torchaudio; print(torch.__version__); print('CUDA:', torch.cuda.is_available())"
```

Si CUDA muestra False, no fuerces el dispositivo cuda. Verifica el driver y el wheel instalado. No se requiere FlashAttention; se utiliza eager. Si la consola informa de SoX y la inferencia falla por ese motivo, instala SoX de una fuente confiable y añade su carpeta a PATH.

Qwen usa Qwen/Qwen3-TTS-12Hz-0.6B-Base. No se descargan los pesos por instalar el paquete: se obtienen al cargar el modelo. Antes de la prueba CLI, arranca la aplicación, crea y confirma una referencia siguiendo el [manual](user-guide.md), y detén los procesos.

```powershell
.\.venv-qwen\Scripts\python.exe -m scripts.test_qwen --list
.\.venv-qwen\Scripts\python.exe -m scripts.test_qwen --device cuda --confirm-own-voice
```

Para CPU cambia --device cuda a --device cpu. Para una referencia concreta añade --reference UUID. Para texto personalizado añade --text "Hola, esta es mi voz" (máximo 250 caracteres en la prueba CLI). Se guardan reference.wav y cloned.wav en storage/qwen-tests/UUID/. No aparecen en el historial web.

## Arranque y parada

```powershell
.\start-studio.bat
```

Acceso: http://127.0.0.1:5001. Ctrl+C detiene ambos procesos. Opcional: --no-browser evita abrir el navegador. El servidor web solo, para inspeccionar la interfaz sin generar, se inicia con:

```powershell
.\.venv\Scripts\python.exe run.py
```

Para el arranque manual completo, usa dos consolas distintas, una con worker.py y otra con run.py, ambas usando .venv\Scripts\python.exe. No abras otro worker mientras el iniciador esté en ejecución.

## Modo offline

Con Internet, genera una muestra de cada voz, ejecuta Whisper y prueba Qwen si lo utilizas. Detén el programa y reinícialo:

```powershell
.\start-studio.bat --offline
```

El launcher establece HF_HUB_OFFLINE=1 para sus procesos. Desconecta la conexión y comprueba los flujos necesarios. Si falta un peso, vuelve a iniciar conectado sin --offline. El modo depende de la caché disponible y no garantiza que todas las dependencias de terceros sean compatibles con cualquier entorno offline. No elimines cachés que todavía necesitas.

## Configuración de entorno

VOICE_MAX_TEXT permite ajustar el límite configurado del generador principal, con un máximo interno de 10.000. Se establece desde la terminal antes de iniciar, por ejemplo $env:VOICE_MAX_TEXT = "5000". El archivo .env.example es orientativo: el código no carga automáticamente .env. No se requieren claves de API.

Para actualizar, consulta [validación y actualización](validation.md).
