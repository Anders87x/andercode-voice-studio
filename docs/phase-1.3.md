# Fase 1.3
- Segmentación por oraciones y palabras (máximo 250 caracteres por llamada al motor).
- Pausas entre líneas/párrafos, volumen PCM y ensamblaje WAV 24 kHz mono.
- MP3 mediante FFmpeg libmp3lame, 128 kbps; sin shell, timeout 180 s.
- Progreso de fragmentos hasta 95%; 100% tras persistir el archivo.
- Migración SQLite aditiva; WAV previo conserva ruta y formato.
- Importación TXT UTF-8 en el navegador, rechazo de archivos que exceden el límite.
- Pendiente: validar naturalidad de los empalmes y exportación real en Windows; historial en fase 1.4.
