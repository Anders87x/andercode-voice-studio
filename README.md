# AnderCode Voice Studio

Aplicación web local de texto a voz con IA. Python 3.12, Flask y Jinja2.

## Fase 1.0 — Base web

Navegación, editor con contador, vistas de catálogo e historial, diagnóstico de entorno. No genera audio todavía. La clonación de voz está reservada para fase 2.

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

API de lectura: GET /api/v1/health y GET /api/v1/diagnostics. El diagnóstico detecta herramientas en PATH y versiones de paquetes; no confirma compatibilidad CUDA.

### Ramas

main se conserva sin cambios hasta completar las pruebas y el merge final. Desarrollo acumulativo en feature/bootstrap. No guardar muestras, audios, videos, modelos o datos privados en Git.

### Próximo hito

Validar Kokoro en español, eSpeak NG, FFmpeg y PyTorch/CUDA. Después, implementar generación asíncrona, exportación, persistencia e historial.
