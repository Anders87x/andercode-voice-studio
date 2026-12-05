# AnderCode Voice Studio

Aplicación web local de texto a voz con IA. Python 3.12, Flask y Jinja2.

## Fase 1.1 — Prueba de voz Kokoro

Navegación, editor con contador, vistas de catálogo e historial, diagnóstico de entorno. Incluye una prueba WAV de hasta 250 caracteres con tres voces españolas. La clonación de voz está reservada para fase 2.

### Windows / PowerShell

Desde la carpeta del proyecto:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

Abrir http://127.0.0.1:5001 y entrar en Configuración → Ejecutar diagnóstico.

Si el puerto 5001 está ocupado, cerrar el otro servidor antes de iniciar. No es necesario instalar PyTorch, Kokoro ni FFmpeg para abrir la interfaz. Bootstrap se carga desde CDN en esta etapa; los estilos locales permiten una vista básica sin conexión. Los recursos externos se sustituirán por archivos locales antes de cerrar fase 1.

### Pruebas

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

API: GET /api/v1/health, GET /api/v1/diagnostics, GET /api/v1/voices y POST /api/v1/preview. El diagnóstico detecta herramientas en PATH y versiones de paquetes; no confirma compatibilidad CUDA.

### Ramas

main se conserva sin cambios hasta completar las pruebas y el merge final. Desarrollo acumulativo en feature/bootstrap. No guardar muestras, audios, videos, modelos o datos privados en Git.

### Próximo hito

Validar voz y rendimiento real. Después, implementar generación asíncrona, textos largos, MP3, persistencia e historial.


### Instalar motor TTS (fase 1.1)

Detén Flask antes de instalar. Utiliza un entorno Python 3.12 independiente.
Instala eSpeak NG para Windows desde https://github.com/espeak-ng/espeak-ng/releases y añade su carpeta al PATH si es necesario. Reinicia la terminal.

Primera prueba con CPU:
```powershell
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-tts.txt
.\.venv\Scripts\python.exe -m scripts.test_tts --device cpu --voice ef_dora
```

Para CUDA, comprueba primero nvidia-smi y elige la distribución Windows/Pip/CUDA compatible en https://pytorch.org/get-started/locally/. Sustituye el wheel CPU de torch si fuera necesario. Comprueba torch.cuda.is_available() y ejecuta:
```powershell
.\.venv\Scripts\python.exe -m scripts.test_tts --device cuda --voice em_alex
```

La primera prueba descarga pesos y voz desde Hugging Face; necesita internet y espacio en disco. Los WAV de consola se guardan en storage/tts-test/ (ignorado por Git). Si aparece un error de eSpeak NG, comprueba espeak-ng --version y la instalación de la biblioteca nativa. Si el audio sale vacío, conserva el error de consola para diagnosticarlo.

Reinicia Flask y prueba el generador web con un texto breve. La vista no persiste los audios; descárgalos si los necesitas. Es una petición síncrona de validación, no la futura cola de trabajos. Las versiones de las dependencias transitivas y la configuración GPU se fijarán después de la prueba real.
