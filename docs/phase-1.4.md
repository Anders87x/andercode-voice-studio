# Fase 1.4 — Historial y preferencias
- Migración aditiva de SQLite: settings e índices. Conserva los WAV/MP3 y trabajos anteriores.
- Historial paginado, filtros, búsqueda, estadísticas, reproducción, edición y regeneración.
- Eliminación irreversible con confirmación; solo trabajos terminales.
- Preferencias persistentes para voz, dispositivo, formato, velocidad, volumen y pausa.
- Tabla nativa sin CDN adicional; DataTables se difiere. No se agrega ORM en esta etapa, se mantiene sqlite3 validado.
- La duración del audio y los títulos personalizados quedan pendientes. Las estadísticas de almacenamiento solo consideran archivos registrados.
- Pruebas de API e integración con almacenamiento temporal; validar en Windows.
