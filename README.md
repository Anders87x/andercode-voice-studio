# AnderCode Voice Studio

Aplicación web local de texto a voz con IA. Python 3.12, Flask y Jinja2.

## Fase 2.1C — Transcripción de referencias

Navegación, editor con contador, vistas de catálogo e historial, diagnóstico de entorno. Incluye generación WAV o MP3 en segundo plano de hasta 10.000 caracteres con tres voces españolas. La fase 2 empieza con importación y extracción de grabaciones; aún no clona voces.

### Windows / PowerShell

Desde la carpeta del proyecto:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

Abrir http://127.0.0.1:5001 y entrar en Configuración → Ejecutar diagnóstico.

Si el puerto 5001 está ocupado, cerrar el otro servidor antes de iniciar. No es necesario instalar PyTorch, Kokoro ni FFmpeg para abrir la interfaz. Bootstrap 5.3.3 se distribuye localmente con licencia MIT; la interfaz no necesita CDN.

### Pruebas

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

API: GET /api/v1/health, GET /api/v1/diagnostics, GET /api/v1/voices, POST /api/v1/jobs, GET /api/v1/jobs/{id}, POST /api/v1/jobs/{id}/cancel y GET /api/v1/audios/{id}/download. El diagnóstico detecta herramientas en PATH y versiones de paquetes; no confirma compatibilidad CUDA.

### Ramas

main contiene el generador 0.1.5. La fase 2 se desarrolla en feature/voice-import. No guardar muestras, audios, videos, modelos o datos privados en Git.

### Próximo hito

Validar importación y extracción antes de segmentar y transcribir.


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

Inicia Flask y el trabajador en terminales separadas. La cola y los WAV se guardan en el disco local. Las versiones de las dependencias transitivas y la configuración GPU se fijarán después de la prueba real.


### Ejecutar el generador asíncrono

Si ya funciona la prueba Kokoro, no reinstales dependencias. Abre dos terminales en la raíz:
```powershell
# Terminal 1
.\.venv\Scripts\python.exe worker.py
# Terminal 2
.\.venv\Scripts\python.exe run.py
```
Mantén ambas abiertas. El trabajador procesa un trabajo a la vez, recupera los pendientes y marca los interrumpidos como fallidos al reiniciar. La cancelación es cooperativa; puede esperar a la descarga/carga del modelo o al fragmento actual. La barra refleja fragmentos procesados: 95% durante unión/exportación, 100% cuando el archivo está listo. Recargar la misma pestaña permite recuperar un trabajo activo. El historial permite recuperar, escuchar, descargar, regenerar y eliminar trabajos terminados.

SQLite utiliza la biblioteca estándar sqlite3, sin nuevas dependencias. Base: instance/jobs.sqlite3. Audios: storage/audios/{id}.wav o .mp3. Ambas rutas están ignoradas por Git. No compartas esos archivos. La API síncrona previa se retira para que no haya dos procesos de inferencia simultáneos.


### Textos largos y exportación (fase 1.3)

No hay nuevas dependencias Python. Para MP3, instala FFmpeg con libmp3lame y comprueba `ffmpeg -version` y `ffmpeg -encoders`. WAV funciona sin FFmpeg. Reinicia las dos terminales después de actualizar.

El límite inicial es 10.000 caracteres. Los textos se dividen preferentemente por oraciones y palabras en fragmentos de hasta 250 caracteres. Las líneas nuevas se consideran separadores de párrafo; se añade la pausa seleccionada únicamente entre ellos. El progreso refleja fragmentos completos, no tiempo restante. La cancelación durante la exportación espera a que FFmpeg termine o alcance su timeout de 180 segundos.

Importa TXT UTF-8 desde el navegador; no se sube el archivo, solo se utiliza el texto al generar. El volumen se aplica a PCM antes de exportar; valores superiores al 100% pueden causar saturación. MP3 utiliza 128 kbps. La migración SQLite agrega columnas con valores por defecto y conserva los trabajos WAV anteriores. Detén ambos procesos antes de actualizar.


### Historial y preferencias (fase 1.4)

Detén ambos procesos antes de actualizar. La inicialización crea la tabla settings y dos índices sin eliminar registros anteriores. Historial ofrece búsqueda por texto, filtros de voz/estado/formato, paginación, actualización automática mientras hay trabajos activos, reproducción, descarga, edición y regeneración con las opciones originales. Eliminar un trabajo terminal borra su texto, registro y audio; es irreversible. No se permite borrar trabajos activos: cancélalos primero. Si Windows tiene un archivo abierto, cierra el reproductor y reintenta.

Configuración guarda los valores predeterminados del generador en SQLite. No cambia los trabajos ya creados. Si FFmpeg no está disponible, el generador usa WAV al abrirse aunque la preferencia guardada sea MP3. Las estadísticas cuentan bytes de audios registrados existentes, no toda la carpeta storage. No hay nuevas dependencias Python.

Se utiliza una tabla nativa con paginación y filtros en el servidor, sin DataTables por ahora, para no agregar otra dependencia CDN. El diseño se renueva en fase 1.5.


### Interfaz y arranque (fase 1.5)

En Windows, detén ambas terminales antiguas y haz doble clic en start-studio.bat desde el explorador. El iniciador ejecuta Flask y worker en una consola, abre el navegador cuando responde el servidor y detiene ambos con Ctrl+C. También puedes ejecutar `.` seguido de `start-studio.bat` desde PowerShell. El arranque manual sigue disponible.

Tema claro/oscuro guardado en el navegador. Forma de onda basada en Web Audio (WAV/MP3 decodificado) con reproducción nativa como respaldo. Catálogo con muestras generadas bajo demanda mediante la cola; quedan en historial y pueden eliminarse. Confirmaciones mediante dialog HTML local, sin SweetAlert2. Bootstrap local, sin nuevas dependencias Python.

Para comprobar funcionamiento offline, genera primero una muestra con cada voz mientras tienes internet. Detén el programa y ejecuta `.\start-studio.bat --offline` para configurar HF_HUB_OFFLINE=1; desconecta internet y genera audios de las tres voces. Los archivos de modelo deben estar en caché. Si falta alguno, vuelve a iniciar conectado sin --offline. No se garantiza la síntesis offline hasta validarla en el equipo.

Pendiente de aceptación: pruebas de navegador, CUDA si corresponde, audios largos y MP3, migración, inicio/cierre y prueba sin Internet. No fusionar main antes de validar.


### Mi voz — Fase 2.1A

No se requieren nuevas dependencias Python. Comprueba ffmpeg y ffprobe en PATH. Detén el iniciador anterior, actualiza la rama feature/voice-import y ejecuta start-studio.bat. En Mi voz, pega las rutas absolutas de archivos propios (Explorador de Windows → Copiar como ruta de acceso, una ruta por línea), confirma autorización e importa. No se suben los MP4 al navegador ni se duplican los originales. Se extrae la primera pista de audio a WAV PCM 16 bits mono de 24 kHz. Se admiten MP4, MKV, WAV, MP3 y hasta 120 minutos por archivo; diez trabajos activos como máximo.

La tabla voice_imports se crea en instance/jobs.sqlite3. Las copias de trabajo se guardan en storage/voice-imports/ bajo UUID; ambas rutas están ignoradas por Git. El mismo worker alterna trabajos de síntesis e importación. Las extracciones en cola pueden cancelarse; durante FFmpeg se espera a que termine (timeout 15 min). Si se interrumpe el proceso, al reiniciar se marcan fallidas y se limpia la copia parcial cuando sea posible. Eliminar una importación solo afecta el registro y WAV de trabajo; conserva el original.

No se eliminan ruido ni silencios, ni se transcribe o clona la voz todavía. Es necesario escuchar las pistas y validar el flujo en Windows. Las rutas completas se conservan solo en la base local, no se muestran en la API. El repositorio es público: no subir grabaciones ni datos personales.


### Fragmentos (2.1B)
En Mi voz, pulsa Fragmentos en una grabación extraída y luego Analizar grabación. El worker calcula energía RMS en ventanas de 100 ms, agrupa actividad separada por pausas y selecciona hasta 40 candidatos de 3 a 12 segundos por grabación. No es detección de voz con IA ni identificación de hablante: música, ruido o voces ajenas pueden pasar el filtro. Escucha y aprueba únicamente tu voz autorizada. El WAV de referencia se genera bajo demanda con recorte, normalización de pico (-3 dB objetivo, máximo +12 dB) y fundido de 10 ms. No se reduce ruido ni se crean copias permanentes todavía. Las decisiones se guardan en SQLite. Eliminar una importación elimina también sus candidatos; durante análisis activo se bloquea esa acción. No hay dependencias nuevas. Los archivos previos permanecen disponibles.


### Faster Whisper (2.1C)

Detén Flask y worker. Instala la dependencia opcional en el mismo entorno virtual:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-whisper.txt
.\.venv\Scripts\python.exe -m pip check
.\start-studio.bat
```

En Mi voz → Fragmentos, pulsa Transcribir aprobados para encolar solo fragmentos aprobados sin texto o fallidos de esa grabación. El worker usa Faster Whisper 1.2.1, modelo multilingüe small, español y CPU INT8. La primera ejecución descarga pesos; las grabaciones no se envían a servicios externos. El modo --offline exige que el modelo esté en caché. No se modifica PyTorch explícitamente ni se necesita CUDA para Whisper. La compatibilidad de dependencias transitivas debe comprobarse con pip check.

Reproduce cada referencia, corrige el texto si es necesario y marca la confirmación antes de guardar. También puedes introducir una transcripción manual sin instalar Whisper. El texto es literal, no traducción. Las transcripciones automáticas no se confirman solas. Si rechazas un fragmento, pierde la confirmación. La migración añade columnas a voice_segments sin borrar aprobaciones. La cancelación solo afecta los pendientes; el que se está procesando termina. El modelo permanece en RAM en el worker. Qwen3-TTS y los perfiles aún no se han implementado.


### Corrección de transcripción (0.2.3)

Faster Whisper 1.2.1 pasa metadata_errors a av.open; PyAV 19 retiró ese argumento (https://github.com/SYSTRAN/faster-whisper/issues/1589). Se restringe av<19. Detén el programa, ejecuta pip install -r requirements-whisper.txt en .venv, pip check y python -m scripts.test_whisper. El diagnóstico comprueba importaciones, decodificación, carga del modelo e inferencia de silencio sin modificar SQLite. Opcionalmente usa --audio con la ruta de un WAV de referencia. No se necesita borrar la caché, el historial ni las aprobaciones. Reinicia y reintenta un fragmento fallido; los errores detallados están en la consola local. No publiques trazas con rutas o datos personales.


### Confirmación masiva (0.2.4)

En Mi voz → Fragmentos, se muestran las transcripciones completas. Selecciona los textos correctos individualmente o con Seleccionar todos los elegibles visibles, pulsa Confirmar seleccionados y acepta una sola confirmación. El lote se limita a una grabación y a fragmentos aprobados, transcritos y con texto no vacío; no cambia los textos ni confirma los que están en error. El backend comprueba que el texto seleccionado no haya cambiado y aplica todo el lote en una transacción. La edición individual sigue disponible. No hay migración ni nuevas dependencias.


### Qwen3-TTS: primera clonación (2.2A / 0.2.5)

Se utiliza el modelo oficial Qwen/Qwen3-TTS-12Hz-0.6B-Base con qwen-tts 0.1.1. No instales Qwen en .venv. Detén Voice Studio antes de probar para liberar VRAM. En PowerShell, desde la raíz:

```powershell
py -3.12 -m venv .venv-qwen
.\.venv-qwen\Scripts\python.exe -m pip install --upgrade pip
nvidia-smi
.\.venv-qwen\Scripts\python.exe -m pip install torch==2.8.0 torchvision==0.23.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu126
.\.venv-qwen\Scripts\python.exe -m pip install -r requirements-qwen.txt
.\.venv-qwen\Scripts\python.exe -m pip check
.\.venv-qwen\Scripts\python.exe -c "import torch, torchaudio; print(torch.__version__, torch.cuda.is_available())"
```

La distribución CUDA 12.6 requiere un driver NVIDIA compatible. Si CUDA no está disponible, comprueba el driver antes de instalar otros paquetes. CPU es una alternativa más lenta: utiliza los wheels CPU de las mismas versiones en un entorno nuevo y pasa --device cpu. No requiere FlashAttention; se usa eager. Si Qwen advierte que falta SoX, comprueba si la síntesis termina; si no, instala SoX y añádelo al PATH.

```powershell
.\.venv-qwen\Scripts\python.exe -m scripts.test_qwen --list
.\.venv-qwen\Scripts\python.exe -m scripts.test_qwen --device cuda --confirm-own-voice
```

La lista se obtiene de SQLite en solo lectura. Por defecto se selecciona una referencia confirmada de 3–12 s según duración/actividad, no una medida de identidad. Para elegir otra usa --reference UUID. Puedes copiar el comando exacto desde Mi voz → Ver referencias para Qwen. Usa --text "Tu texto" para cambiar la narración (máximo 250 caracteres). Primera carga requiere Internet para descargar pesos; --offline usa caché. Los audios y transcripciones no se envían a una API. Compara reference.wav y cloned.wav en la carpeta indicada de storage/qwen-tests/ (ignorada por Git). No se modifica el historial ni la base de datos. Todavía no se integra la síntesis web, perfiles, textos largos ni entrenamiento. Validación real de GPU y calidad pendiente.


### Clonación web (2.2B / 0.2.6)

Detén el programa, actualiza feature/voice-import y ejecuta start-studio.bat normalmente. No hay nuevas dependencias si la prueba Qwen de consola funcionó. En Mi voz → Abrir generador de mi voz, selecciona una referencia confirmada, escribe hasta 250 caracteres, elige CUDA o CPU, confirma autorización y genera. El worker existente procesa las clonaciones en serie y libera la caché de Kokoro antes de lanzar un proceso de .venv-qwen. Qwen se carga por trabajo y se libera al terminar. No se requiere otra terminal. La primera carga puede necesitar conexión si faltan pesos; --offline se hereda del launcher.

La tabla qwen_jobs se agrega sin modificar las tablas previas. La cola admite cinco trabajos activos, muestra estados y permite cancelar (incluido el proceso Qwen en ejecución), reproducir, descargar y eliminar resultados terminados. El historial muestra hasta 50 trabajos. Las salidas WAV quedan en storage/qwen-jobs/ y no se integran todavía al historial de Kokoro. Si la referencia se revoca, cambia o desaparece antes de procesar, el trabajo falla. La consola muestra errores técnicos. No se estima porcentaje ni tiempo restante. Timeout 15 minutos por trabajo. Si se interrumpe el worker, se marca el trabajo fallido al reiniciar; los temporales de interrupciones abruptas pueden permanecer en storage. Pruebas de Windows, cancelación y uso de VRAM pendientes de aceptación. No entrenamos pesos ni creamos perfiles todavía.


### Perfiles personalizados (2.2C / 0.2.7)

En Mi voz → Administrar perfiles, elige una referencia aprobada y confirmada, asigna un nombre y una descripción opcional. Puedes escuchar la referencia, crear hasta 100 perfiles, editar, eliminar y elegir uno predeterminado. En el generador Qwen se selecciona el perfil predeterminado disponible al abrir la página. También se puede usar una referencia manual. La selección y el nombre se validan al encolar; el nombre queda registrado en el historial aunque el perfil se renombre o elimine. Eliminar un perfil no borra su referencia ni sus audios generados. Si se elimina/rechaza la referencia, el perfil queda inactivo. Las migraciones son aditivas y no hay dependencias nuevas. No se entrena un modelo ni se cambian los pesos. El generador principal Kokoro conserva sus controles; integración, textos largos, velocidad mediante posprocesamiento, volumen, pausas y MP3 para Qwen quedan pendientes. MP4 es un contenedor de video y queda como posible exportación adicional, no se incluye todavía.


### Generador unificado (0.2.8)
Desde Generar voz selecciona tu perfil Qwen o una voz Kokoro. El perfil debe estar disponible y la autorización se confirma por generación. Se conserva el historial independiente por motor; el enlace en Resultado abre el historial Qwen. Qwen admite hasta 10.000 caracteres, importación TXT desde el generador principal, WAV o MP3, velocidad 0.5–2x mediante FFmpeg atempo, volumen y pausas entre párrafos. Se divide en fragmentos de hasta 250 caracteres y se reutiliza el modelo dentro de cada proceso, no entre trabajos. El progreso corresponde a fragmentos completados; 95% durante unión/exportación. FFmpeg es obligatorio para MP3 o velocidad distinta de 1x. El límite de ejecución Qwen es 120 minutos; prueba primero textos cortos. No se añade ninguna dependencia. Migración aditiva de qwen_jobs. MP4, historial completamente unificado y configuración de perfil predeterminado en generador principal quedan pendientes. Los trabajos anteriores siguen siendo WAV.


### Historial unificado (0.2.9)

Historial muestra trabajos Kokoro y Qwen en una misma consulta SQLite UNION ALL, con paginación global, búsqueda de texto o nombre, filtro de motor/estado/formato y estadísticas totales de ambos motores. Los archivos y tablas originales no se trasladan. Las pruebas CLI de 0.2.5 (storage/qwen-tests) no son trabajos SQLite y quedan fuera. Se puede reproducir, descargar, cancelar, editar, regenerar y eliminar. Regenerar Qwen exige autorización explícita y la referencia original todavía confirmada con el mismo texto; si se cambió o eliminó, se debe elegir una voz de nuevo. Editar recupera los parámetros y, si sigue disponible, el perfil original o su referencia manual. El perfil marcado predeterminado se selecciona en la pantalla principal cuando está disponible; las recuperaciones del historial tienen prioridad.

Optimización: Qwen reutiliza la representación de la misma referencia dentro del proceso de una narración mediante create_voice_clone_prompt y voice_clone_prompt. No se guarda en disco ni se mantiene el modelo cargado entre trabajos. No hay nuevas dependencias ni migración de datos. Rendimiento y calidad real deben comprobarse localmente. MP4 sigue como opción futura.


### Dashboard y acabado de fase 2 (0.3.0)
Dashboard en /dashboard, accesible desde el menú. El generador continúa como pantalla inicial. Estadísticas reales de SQLite: trabajos por motor, completados, activos, tamaño de archivos registrados, grabaciones, referencias confirmadas y perfiles. Se actualiza cada 10 segundos o manualmente. Las comprobaciones de dependencias son ligeras y no prueban CUDA. Los tiempos se miden con reloj monotónico desde que el worker toma el trabajo hasta guardar el resultado, sin tiempo de cola. Solo trabajos completados a partir de 0.3.0 tienen mediciones; los anteriores muestran —. Qwen registra el dispositivo real para nuevas generaciones automáticas. Biblioteca de voces incluye perfiles Qwen y navegación directa al generador; menú móvil plegable y estilos de estados compartidos. No se modifican audios existentes, no se añaden dependencias, las migraciones SQLite son aditivas. Validación final en Windows y merge a main pendientes. MP4 y entrenamiento no forman parte de esta versión.


### Editor de audio posterior a la generación (0.3.1)

En Generar voz → Resultado, ajusta la velocidad de reproducción (0.50–2.00x, pasos de 0.05), escucha la vista previa y selecciona WAV o MP3. Aplicar y descargar exporta con FFmpeg atempo, conserva el tono en lo posible y no vuelve a ejecutar Kokoro ni Qwen. El resultado exacto puede escucharse en el segundo reproductor o descargarse nuevamente. En Historial → Editar audio se usa el mismo editor, también para audios anteriores. La velocidad es relativa al archivo ya generado, no al texto original. El archivo original y el historial quedan intactos; las exportaciones se descargan al navegador, no se registran como trabajos nuevos. Requiere FFmpeg en PATH, un máximo de 128 MiB por entrada/salida (se rechazan salidas cercanas al límite para evitar truncado), una exportación simultánea y hasta 180 segundos de proceso. No se añade dependencia Python. WAV y MP3 son los únicos formatos de salida de esta versión. Antes del merge, comprobar ambos motores y exportaciones en Windows.
