# Manual de usuario — 0.3.1

[Volver al README](../README.md) · [Instalación](installation.md)

## Pantallas

| Ruta local | Uso |
| --- | --- |
| / | Generador principal |
| /dashboard | Resumen de actividad |
| /voices | Biblioteca de voces y perfiles |
| /history | Historial unificado |
| /my-voice | Grabaciones y preparación de referencias |
| /my-voice/profiles | Perfiles de voz |
| /my-voice/qwen | Clonación directa con una referencia |
| /settings | Preferencias y diagnóstico |

## Generar narraciones

Escribe texto en español o importa un TXT UTF-8 de hasta 100 KB que respete el límite de caracteres. El editor no trunca silenciosamente un archivo demasiado largo. Selecciona Dora, Alex, Santa o un perfil Qwen disponible. Para Qwen, confirma la autorización en cada generación.

| Control | Valores |
| --- | --- |
| Velocidad | 0.5–2.0x; Kokoro nativa, Qwen mediante FFmpeg |
| Volumen | 0–200%; por encima de 100% puede saturar |
| Pausa entre párrafos | 0–2000 ms |
| Dispositivo | Automático, CPU, CUDA |
| Salida | WAV o MP3 a 128 kbps |

Conservar el tono es un objetivo del procesamiento, no una garantía de identidad acústica perfecta. Los textos se dividen por oraciones y palabras en fragmentos de hasta 250 caracteres; los saltos de línea separan párrafos. La pausa se añade entre párrafos, no después de todos los fragmentos. El límite total por defecto es 10.000 caracteres. Los textos largos pueden mostrar diferencias de entonación o empalmes.

El estado pasa de en cola a procesando y finalmente completado, error o cancelado. El progreso representa fragmentos terminados, no una estimación de tiempo restante. El 95% corresponde a la fase de unión/exportación, el 100% al archivo listo. Mantén la consola abierta. Cancelar puede requerir esperar a una operación activa. Si recargas la pestaña, el generador intenta recuperar el trabajo activo.

Al finalizar, escucha el resultado, explora la forma de onda y descarga el archivo.

## Clonar una voz autorizada

### Importar

En Mi voz, pega las rutas absolutas de grabaciones locales, una por línea, por ejemplo:

```text
D:\Cursos\Clase01.mp4
D:\Grabaciones\voz.wav
```

Confirma autorización y pulsa Importar y extraer audio. Se admiten MP4, MKV, WAV y MP3, hasta 120 minutos por archivo y diez importaciones activas. FFmpeg extrae la primera pista a WAV mono PCM16 de 24 kHz. No modifica ni duplica el video original. Los WAV extraídos se guardan en el almacenamiento local del proyecto.

### Analizar y aprobar

En la biblioteca, pulsa Fragmentos y Analizar grabación. Se proponen hasta 40 candidatos de 3–12 segundos según actividad y energía. El algoritmo no es un detector fiable de hablantes ni un sistema de reducción de ruido. Escucha cada candidato y aprueba solo tu voz autorizada. Rechaza ruido, música, superposición de voces o pronunciaciones poco representativas.

Los clips se recortan y normalizan bajo demanda. No se crean archivos permanentes por cada fragmento aprobado.

### Transcribir y confirmar

Pulsa Transcribir aprobados para procesar los candidatos de la grabación. Faster Whisper transcribe en español. Reproduce el audio y corrige cada texto; debe corresponder literalmente al fragmento, no ser un resumen. También puedes escribirlo manualmente sin Whisper.

Confirma individualmente o selecciona los textos elegibles visibles y confirma el lote. La confirmación masiva no revisa automáticamente la exactitud. Si editas o revocas una referencia, comprueba nuevamente su confirmación. La cola de transcripción permite cancelar pendientes; el fragmento en curso termina.

### Crear un perfil

En Administrar perfiles, elige una referencia confirmada, nombre (1–80 caracteres), descripción opcional (hasta 400 caracteres) y autorización. Puedes definir un perfil predeterminado. Hay un límite de 100 perfiles y los nombres deben ser únicos.

Un perfil contiene una referencia, no un nuevo modelo entrenado. Si esa referencia deja de estar aprobada o disponible, el perfil queda inactivo hasta corregirlo. Eliminar un perfil no elimina las grabaciones ni los resultados generados. Si un único perfil ofrece buen parecido, no necesitas crear otros.

### Generar con Qwen

Usa el perfil desde Voces o Generar voz; también puedes elegir manualmente una referencia confirmada en /my-voice/qwen. Para comenzar, genera una frase corta y compara el parecido, acento, pronunciación y naturalidad. Prueba otra referencia si el resultado no es satisfactorio. No se garantiza que el audio sea idéntico a una voz humana original.

## Editar velocidad después de generar

1. En Resultado, abre Editar audio. También se puede abrir desde el historial.
2. Mueve el control entre 0.50x y 2.00x (paso 0.05x).
3. Escucha el audio a esa velocidad y revisa su duración aproximada.
4. Elige WAV o MP3 y pulsa Aplicar y descargar audio editado.
5. Reproduce el archivo exportado en el segundo reproductor. Puedes descargarlo nuevamente.

El cambio se aplica sobre el audio que ya existe: si generaste originalmente a 1.2x y lo editas a 1.1x, la modificación es relativa a ese archivo. FFmpeg realiza el ajuste real; la vista previa usa el navegador y puede sonar ligeramente diferente. La exportación no utiliza Kokoro ni Qwen ni modifica el original. Los archivos editados no se registran como nuevos trabajos. Límite de edición: aproximadamente 128 MiB y 180 segundos de procesamiento; una exportación simultánea. Si necesitas conservar calidad, evita recomprimir sucesivamente un MP3; utiliza el WAV original cuando sea posible.

## Historial y dashboard

El historial reúne las generaciones web de ambos motores. Busca texto o perfil, filtra por estado, motor y formato y navega las páginas. El filtro de voz Kokoro está separado. Puedes reproducir, descargar, editar audio, recuperar el texto y configuración, cancelar trabajos activos, regenerar o eliminar resultados. Qwen exige autorización y una referencia válida al regenerar. Si la referencia original cambió, selecciona explícitamente otra.

Eliminar un trabajo terminado borra su archivo y registro; es irreversible. Cierra el reproductor si Windows bloquea el archivo. Las muestras de consola no aparecen en el historial.

El dashboard muestra trabajos, completados, activos, espacio de audios registrados, perfiles, dependencias y promedios de tiempos medidos desde 0.3.0. No incluye espera en cola ni estimaciones inventadas de trabajos antiguos. Detectar una dependencia no demuestra que CUDA funcione.

## Preferencias y privacidad

Configuración guarda valores predeterminados del generador Kokoro. El perfil Qwen predeterminado disponible tiene prioridad al abrir la pantalla principal; recuperar un trabajo tiene prioridad sobre ambos. El tema se conserva en el navegador. No compartas almacenamiento privado ni expongas la aplicación a redes públicas. Lee [arquitectura](architecture.md) y [respaldo](validation.md).
