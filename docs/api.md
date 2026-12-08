# API local — 0.3.1

[Volver al README](../README.md)

Base: http://127.0.0.1:5001/api/v1. Diseñada para uso local en el mismo equipo. No es una API pública autenticada ni tiene estabilidad contractual externa garantizada. UUID identifica cada trabajo, grabación o fragmento. Las respuestas JSON de error incluyen normalmente error. Para escrituras usa Content-Type: application/json cuando hay cuerpo JSON.

- Rutas principales POST/PUT/DELETE: X-Voice-Studio: jobs.
- Rutas /voice-imports POST/PUT/DELETE: X-Voice-Studio: imports.
- El editor de audio utiliza jobs para ambos motores.
- Host debe ser localhost o 127.0.0.1; Origin, si se proporciona, debe coincidir con el origen del servidor.

## Generador e historial

| Método | Ruta relativa a /api/v1 | Función |
| --- | --- | --- |
| GET | /health | Estado y versión |
| GET | /diagnostics | Diagnóstico de dependencias |
| GET | /voices | Voces Kokoro, límites y disponibilidad |
| GET | /dashboard | Estadísticas y actividad |
| GET | /history | Historial unificado |
| GET / PUT | /settings | Consultar/guardar preferencias |
| POST | /jobs | Encolar Kokoro |
| GET / DELETE | /jobs/{id} | Consultar/eliminar trabajo |
| POST | /jobs/{id}/cancel | Cancelar |
| POST | /jobs/{id}/retry | Regenerar |
| GET | /audios/{id}/download | Audio original |
| POST | /audio-edits/{motor}/{id} | Exportar edición WAV/MP3 |

El historial acepta q, engine (kokoro/qwen), status, format, voice (solo ID Kokoro), page y size (10/20/50). La respuesta incluye items, total, page, pages y stats. Los trabajos exponen URLs de acciones según estado. La ruta antigua POST /preview responde 410; utiliza la cola.

### Ejemplo PowerShell: Kokoro

```powershell
$base = "http://127.0.0.1:5001/api/v1"
$headers = @{"X-Voice-Studio"="jobs"}
$body = @{
  text="Hola desde AnderCode Voice Studio"
  voice="ef_dora"
  speed=1.0
  device="auto"
  format="wav"
  volume=100
  pause_ms=400
} | ConvertTo-Json
$job = Invoke-RestMethod "$base/jobs" -Method Post -Headers $headers -ContentType "application/json" -Body $body
$job
Invoke-RestMethod "http://127.0.0.1:5001$($job.status_url)"
```

La creación exitosa responde 202. Consulta el estado hasta completed, failed o canceled. Cuando completed incluye audio_url y el archivo está presente, descárgalo:

```powershell
$result = Invoke-RestMethod "http://127.0.0.1:5001$($job.status_url)"
if ($result.status -eq "completed" -and $result.audio_url) {
  Invoke-WebRequest "http://127.0.0.1:5001$($result.audio_url)" -OutFile "narracion.wav"
}
```

### Editar un audio ya generado

```powershell
if ($result.edit_audio_url) {
  Invoke-WebRequest "http://127.0.0.1:5001$($result.edit_audio_url)" -Method Post -Headers $headers -ContentType "application/json" -Body '{"speed":1.15,"format":"mp3"}' -OutFile "narracion-editada.mp3"
}
```

Motor kokoro o qwen. El endpoint devuelve el archivo binario editado (200), no un nuevo trabajo. Requiere FFmpeg, velocidad finita 0.5–2, formato wav/mp3, trabajo completado y archivo original existente.

## Importaciones, referencias y perfiles

Las siguientes rutas son relativas a /api/v1/voice-imports.

| Método | Ruta | Cuerpo / función |
| --- | --- | --- |
| GET | / | Listar grabaciones (page) |
| POST | / | paths: lista de rutas absolutas, authorized: true |
| GET | /{id}/audio | WAV extraído |
| POST | /{id}/cancel | Cancelar extracción |
| DELETE | /{id} | Eliminar copia local y registros asociados |
| GET / POST | /{id}/segments | Consultar / encolar análisis |
| GET | /segments/{clip}/audio | Escuchar clip |
| PUT | /segments/{clip}/review | review: pending/approved/rejected |
| POST | /{id}/transcriptions | Transcribir aprobados elegibles |
| POST | /{id}/transcriptions/cancel | Cancelar transcripciones pendientes |
| POST | /segments/{clip}/transcript | Encolar transcripción individual |
| PUT | /segments/{clip}/transcript | text, confirmed |
| POST | /{id}/transcriptions/confirm | items: lista de {id,text}, acknowledged: true |
| GET / POST | /profiles | Listar / crear perfil |
| PUT / DELETE | /profiles/{id} | Actualizar / eliminar perfil |
| GET / POST | /qwen/jobs | Listar / encolar Qwen |
| GET / DELETE | /qwen/jobs/{id} | Estado / eliminar |
| POST | /qwen/jobs/{id}/cancel | Cancelar |
| POST | /qwen/jobs/{id}/retry | Regenerar con authorized: true |
| GET | /qwen/jobs/{id}/audio | Descargar resultado |

### Perfil y generación Qwen

Para crear un perfil usa name, description, reference (UUID de clip), is_default y authorized. Para generar, usa una referencia aprobada con transcripción confirmada; profile es opcional y debe coincidir con reference.

```json
{
  "reference": "UUID-DEL-FRAGMENTO",
  "profile": "UUID-DEL-PERFIL",
  "text": "Esta es una narración de ejemplo.",
  "device": "auto",
  "authorized": true,
  "speed": 1.0,
  "volume": 100,
  "pause_ms": 400,
  "format": "wav"
}
```

Sustituye ambos UUID por los identificadores reales; omite profile para referencia manual. Usa POST /voice-imports/qwen/jobs con el encabezado imports. El estado responde con status_url, cancel_url y, cuando el archivo está disponible, audio_url y edit_audio_url. No se aceptan rutas de salida arbitrarias.

## Estados y errores

queued, running, completed, failed, canceled. El backend valida parámetros, autorización, capacidad de cola y existencia de los archivos. 400 indica entrada inválida; 403 origen/host/encabezado no permitido; 404 recurso ausente; 409 conflicto de estado o edición ocupada; 415 JSON requerido cuando corresponde; 429 cola Kokoro llena; 503 dependencia o procesamiento no disponible. Algunos errores de cola Qwen usan 400. Lee el mensaje error y los registros locales de consola. No reintentes sin comprobar la causa ni borres la base de datos para resolver un problema de instalación.
