# Arquitectura y desarrollo

[Volver al README](../README.md)

## Componentes

- Flask app factory en app/__init__.py, blueprints web, API principal y API de importación. run.py escucha exclusivamente en 127.0.0.1:5001, debug desactivado.
- Jinja2, Bootstrap 5.3.3 distribuido localmente, CSS y JS propios, Web Audio para la forma de onda.
- Worker independiente con bloqueo exclusivo, colas persistentes y procesamiento secuencial.
- Kokoro y Faster Whisper en .venv. Qwen en un proceso aislado en .venv-qwen.
- SQLite con migraciones aditivas en el arranque. Los modelos no se cargan en Flask para generar narraciones.
- FFmpeg para extracción, conversión, modificación de velocidad y exportación.

```mermaid
flowchart TD
    UI[Navegador local] --> WEB[Flask / Jinja / API]
    WEB <--> DB[(SQLite)]
    DB <--> W[Worker exclusivo]
    W --> K[Kokoro]
    W --> I[Extracción FFmpeg]
    W --> S[Análisis y Whisper]
    W --> Q[Subproceso Qwen]
    K --> A[Archivos WAV / MP3]
    Q --> A
    I --> R[Referencias WAV]
    R --> S
    R --> Q
    WEB --> E[Editor FFmpeg]
    A --> E
    A --> UI
    E --> UI
```

La edición posterior no usa el worker de síntesis: es una exportación local con FFmpeg desde la API, protegida por un bloqueo de exportación.

## Estructura

```text
app/
  engines/                 Adaptadores Kokoro y Qwen
  routes/                  Web, API y gestión de referencias
  services/                Audio, colas, perfiles, métricas, diagnóstico
  static/css/              Estilos compartidos y por pantalla
  static/js/               Interacciones, polling y forma de onda
  static/vendor/bootstrap/ Bootstrap local y licencia
  templates/               Plantillas y componentes Jinja
docs/                      Documentación y notas históricas de fases
scripts/                   Diagnósticos CLI y proceso Qwen
tests/                     Pruebas unitarias y de API
run.py                     Servidor web
worker.py                  Procesamiento de trabajos
launch.py                  Supervisor del servidor y worker
start-studio.bat            Lanzador Windows
requirements*.txt          Dependencias por entorno
```

## Persistencia y almacenamiento

| Tabla | Contenido |
| --- | --- |
| jobs | Trabajos Kokoro, parámetros, estados, progreso y tiempos |
| qwen_jobs | Clonaciones, referencia, perfil, parámetros y métricas |
| settings | Preferencias del generador |
| voice_imports | Metadatos y ruta local de las grabaciones originales |
| voice_analysis | Estado del análisis de una grabación |
| voice_segments | Intervalos, métricas, revisión y transcripciones |
| voice_profiles | Perfiles, referencia y predeterminado |

| Ruta (generada localmente) | Uso |
| --- | --- |
| instance/jobs.sqlite3 | Base de datos |
| instance/jobs.lock | Bloqueo del trabajador |
| storage/audios/ | Audios Kokoro por UUID |
| storage/voice-imports/ | WAV extraídos por UUID |
| storage/qwen-jobs/ | Resultados y temporales Qwen por trabajo |
| storage/tts-test/ | Pruebas Kokoro CLI |
| storage/qwen-tests/ | Pruebas Qwen CLI |

La caché Hugging Face depende de su configuración local. Las exportaciones del editor son temporales y se entregan al navegador, no se registran en SQLite.

El historial usa UNION ALL sobre jobs y qwen_jobs sin mover los audios. Las estadísticas de bytes cuentan archivos registrados existentes, no todas las carpetas. Eliminar referencias puede invalidar perfiles, pero conserva las narraciones ya generadas. Eliminar registros terminales de generación elimina sus archivos.

## Límites y comportamiento

- Kokoro: hasta 10 trabajos activos. Qwen: hasta 5. Importación: hasta 10.
- Un worker alterna síntesis, extracción, análisis, transcripción y clonación. No es una cola global estrictamente FIFO entre tipos.
- Texto de hasta 10.000 caracteres, fragmentos hasta 250; Qwen CLI hasta 250.
- Referencias de 3–12 segundos, hasta 40 candidatos por grabación; máximo 120 minutos por grabación.
- Whisper small, CPU INT8. Permanece en RAM durante el proceso worker.
- Qwen 0.6B Base con dtype según dispositivo, atención eager, modelo y prompt de referencia reutilizados dentro de cada trabajo, liberados al finalizar el subproceso.
- Qwen tiene timeout de 120 minutos. Importación FFmpeg tiene timeout de 15 minutos. La exportación MP3 y la edición posterior tienen timeout de 180 segundos.
- Edición posterior: 0.50–2.00x, entrada y salida próximas a un máximo de 128 MiB, exportación única por proceso web.
- La forma de onda del navegador tiene límite de decodificación de 64 MiB; el reproductor nativo puede seguir disponible.
- Los trabajos interrumpidos en ejecución se marcan fallidos o cancelados al reiniciar; los pendientes permanecen. La limpieza de archivos parciales es de mejor esfuerzo, no una garantía tras cierres abruptos.
- El tiempo registrado desde 0.3.0 usa reloj monotónico desde que el worker toma el trabajo hasta guardar el resultado. No incluye espera en cola.

## Seguridad

Los blueprints verifican host local, origen cuando está presente y un encabezado específico para escrituras. El servidor no implementa autenticación multiusuario. No debe publicarse detrás de túneles, proxy o IP pública como está. Las rutas de archivos importados son absolutas y locales; no se aceptan rutas arbitrarias para exportar un trabajo. La API de edición recibe UUID, motor, velocidad y formato; FFmpeg recibe una lista de argumentos, no una cadena de shell.

La autorización de voz es declarativa: la aplicación no puede verificar por sí sola identidad o consentimiento. Las copias de seguridad y los archivos descargados requieren el mismo cuidado que las grabaciones originales. No se incluyen datos de usuarios en el repositorio.

## Desarrollo

Consulta [API](api.md) y [validación](validation.md). Mantén CSS y JS separados, pruebas sin modelos pesados cuando sea posible y migraciones aditivas. No confirmes ni publiques resultados de GPU que no hayas medido. Las notas phase-*.md y decisions.md describen hitos anteriores y pueden contener limitaciones ya superadas; este documento y CHANGELOG.md describen el estado acumulado.
