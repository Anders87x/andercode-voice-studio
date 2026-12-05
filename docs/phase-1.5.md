# Fase 1.5 — UX/UI y ejecución
- Diseño responsive, tema local claro/oscuro, sidebar y controles de estudio.
- Bootstrap 5.3.3 vendorizado desde twbs/bootstrap v5.3.3, licencia MIT incluida. Sin CDN; mapa de fuentes omitido.
- Diálogo HTML nativo en lugar de SweetAlert2; tabla nativa conservada.
- Forma de onda real con Web Audio, opción de saltar a una posición, respaldo de audio HTML5. Decodificación limitada a 64 MiB; no se fabrica señal.
- Muestras de voces por cola, registradas en historial; cancelación cooperativa.
- Iniciador Windows start-studio.bat y launch.py, opción --offline para Hugging Face.
- No modifica DB ni motor TTS. Duración persistida y títulos personalizados siguen pendientes.
- Validación local requerida antes del merge.
