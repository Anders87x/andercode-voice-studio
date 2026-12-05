# Fase 1.2 — Cola local

- Worker independiente, bloqueo exclusivo de proceso y reserva atómica en SQLite.
- Estados queued, running, completed, failed, canceled; cancelación cooperativa.
- El indicador es indeterminado mientras Kokoro trabaja. Progreso real por fragmentos llega con la fase 1.3.
- WAV persistidos con nombres UUID, escritura temporal y publicación atómica.
- La cola usa sqlite3 estándar como primera implementación; el esquema completo de historial y ORM se evaluará en fase 1.4.
- La etapa sigue limitada a 250 caracteres; no se ha cambiado el motor validado ni sus dependencias.
- No hay todavía limpieza automática ni historial. Los datos permanecen locales.
