# Solución de problemas

[Volver al README](../README.md)

Detén la aplicación antes de instalar dependencias o actualizar. No borres instance/, storage/ ni los modelos como primera medida. Copia los errores de consola sin rutas privadas ni grabaciones.

| Problema | Comprobación |
| --- | --- |
| Puerto 5001 ocupado | Cierra el iniciador o servidor anterior. Usa Get-NetTCPConnection -LocalPort 5001 para identificar el proceso, no lo termines sin comprobar cuál es. |
| No se encuentra .venv | Crea el entorno principal en la raíz y sigue la instalación. |
| ModuleNotFoundError: flask | Instala requirements.txt en el entorno que muestra el error; después completa el archivo de requisitos del motor. |
| Trabajo permanece en cola | Comprueba que launch.py/worker.py sigue activo y que no hay otro worker. |
| CUDA: False | Comprueba nvidia-smi, wheel de PyTorch y driver compatible en el entorno correspondiente. |
| Memoria GPU insuficiente | Cierra otras aplicaciones que usan VRAM, reduce la longitud del texto o prueba CPU. |
| Error eSpeak NG | Comprueba espeak-ng --version y la biblioteca nativa; reinicia la terminal tras ajustar PATH. |
| MP3 no disponible | Comprueba ffmpeg -version y libmp3lame. |
| No se importa un video | Comprueba ffmpeg, ffprobe, ruta absoluta, archivo local, extensión y duración. |
| Error Whisper | Ejecuta scripts.test_whisper y revisa PyAV; requirements-whisper.txt restringe av<19. |
| No aparecen perfiles Qwen | Debe existir una referencia aprobada, transcrita y confirmada con audio disponible. |
| Qwen no disponible | Comprueba .venv-qwen y pip check; no instales sus paquetes en .venv. |
| Audio suena poco parecido | Usa otro fragmento limpio de 3–12 s, corrige su transcripción y compara frases cortas. |
| Generación offline falla | Faltan archivos de modelo o dependencias; inicia conectado y prueba antes de desconectar. |
| El editor no exporta | Comprueba FFmpeg, tamaño del archivo, estado completado y formato. Espera a que termine otra exportación. |
| Forma de onda no disponible | Usa el reproductor nativo; audios grandes pueden superar el límite Web Audio. |
| Windows no permite eliminar | Cierra el reproductor, verifica que el trabajo terminó y reintenta. |

## Diagnóstico del entorno

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.cuda.is_available())"
.\.venv\Scripts\python.exe -m scripts.test_tts --device cpu --voice ef_dora
.\.venv\Scripts\python.exe -m scripts.test_whisper
```

Para Qwen:

```powershell
.\.venv-qwen\Scripts\python.exe -m pip show flask qwen-tts torch
.\.venv-qwen\Scripts\python.exe -m pip check
.\.venv-qwen\Scripts\python.exe -c "import torch; print(torch.__version__, torch.cuda.is_available())"
.\.venv-qwen\Scripts\python.exe -m scripts.test_qwen --list
```

Si Flask falta en .venv-qwen, ejecuta .\.venv-qwen\Scripts\python.exe -m pip install -r requirements-qwen.txt tras instalar los wheels PyTorch apropiados. Para Whisper, vuelve a instalar requirements-whisper.txt en .venv si aparecen incompatibilidades de av. No reinstales todos los paquetes ni borres cachés sin identificar la causa.

## Recuperación

Ctrl+C detiene el iniciador. Al reiniciar, los trabajos que quedaron ejecutándose pasan a error o cancelado; los que siguen en cola pueden procesarse. El historial permite regenerar sin sobrescribir el original. Si se encuentran archivos parciales, conserva un respaldo antes de manipularlos manualmente. La pérdida de la base de datos puede impedir asociar los audios a sus trabajos y perfiles.

Para reportar problemas, incluye versión, sistema operativo, versión Python, motor, dispositivo, formato, pasos de reproducción, resultado esperado y error real. Nunca publiques tus grabaciones ni instance/jobs.sqlite3.
