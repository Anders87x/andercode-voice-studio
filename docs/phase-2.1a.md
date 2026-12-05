# Fase 2.1A — Importación local
- Main conserva 0.1.5; rama feature/voice-import, versión de desarrollo 0.2.0.
- Biblioteca SQLite y cola de extracción independiente del historial TTS; mismo worker secuencial.
- Ruta local absoluta, consentimiento explícito, MP4/MKV/WAV/MP3.
- FFprobe comprueba audio/duración; FFmpeg extrae primera pista, WAV PCM mono 24 kHz/16 bits.
- Máximo 120 minutos por archivo y 10 trabajos activos. Sin cargar videos al servidor web.
- Reproducción, descarga, cancelación en cola y eliminación de copias de trabajo.
- No hay limpieza, segmentación, transcripción, clonación ni entrenamiento en esta entrega.
- Siguiente: selección y revisión de fragmentos de voz.
