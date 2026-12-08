<div align="center">

# AnderCode Voice Studio

**Tu estudio de voz con inteligencia artificial local.**

Convierte texto en narraciones, clona tu propia voz y edita el audio final desde el navegador.

![Versión](https://img.shields.io/badge/versión-0.3.1-7950c9)
![Python](https://img.shields.io/badge/Python-3.12-3776AB)
![Flask](https://img.shields.io/badge/Flask-3.1-222222)
![Windows](https://img.shields.io/badge/Windows-PowerShell-0078D4)
![IA](https://img.shields.io/badge/IA-Kokoro%20%2B%20Qwen3--TTS-7950c9)

[Instalación](#instalación-rápida-en-windows) · [Clonar mi voz](#cómo-utilizar-tu-propia-voz) · [Documentación](#documentación) · [AnderCode](#aprende-con-andercode)

</div>

## ¿Qué es AnderCode Voice Studio?

Una aplicación web de escritorio en el sentido de que se ejecuta en tu propio equipo y se abre en el navegador local. Utiliza Python, Flask, SQLite y modelos de síntesis de voz para crear contenido en español sin contratar una API de generación de audio.

Está pensada para creadores de contenido, docentes, desarrolladores y narradores. Puedes utilizar las voces de Kokoro o crear un perfil a partir de una grabación autorizada con Qwen3-TTS. No requiere entrenar un modelo nuevo.

**Privacidad:** la síntesis, transcripción y edición se ejecutan localmente. La primera utilización de los modelos requiere conexión para descargar sus archivos; posteriormente se puede probar el modo sin Internet con los modelos ya almacenados en caché. El código no envía las grabaciones a una API de síntesis externa. Los requisitos y licencias de los modelos se aplican por separado.

## Funcionalidades

| Módulo | Capacidades en 0.3.1 |
| --- | --- |
| Generador | Texto en español, importación TXT UTF-8, hasta 10.000 caracteres por defecto, velocidad, volumen y pausas |
| Kokoro | Dora, Alex y Santa; CPU, CUDA o automático |
| Mi voz | Importación de MP4, MKV, WAV y MP3; extracción de audio y selección de referencias |
| Faster Whisper | Transcripción en español, edición manual y confirmación individual o masiva |
| Qwen3-TTS | Clonación por referencia, perfiles persistentes y voz predeterminada |
| Exportación | WAV PCM16 y MP3 a 128 kbps |
| Editor de audio | Vista previa y cambio real de velocidad del audio final, sin nueva inferencia |
| Historial | Búsqueda, filtros, paginación, reproducción, descarga, edición de texto, regeneración y eliminación |
| Dashboard | Estadísticas de ambos motores, tiempos medidos de generación, perfiles y dependencias |
| Interfaz | Tema claro/oscuro, forma de onda real, diseño responsive y navegación local |

La generación utiliza una cola persistente. El modelo Qwen se reutiliza dentro de cada trabajo y se libera al finalizar. El worker intenta liberar la caché de Kokoro antes de iniciar Qwen, reduciendo la presión sobre la VRAM.

## Requisitos

- Windows y PowerShell (entorno de desarrollo y validación principal).
- Python 3.12 de 64 bits y Git.
- FFmpeg y FFprobe en PATH para importaciones, MP3 y edición posterior.
- eSpeak NG para Kokoro.
- Conexión inicial para instalar dependencias y descargar los modelos.
- CPU compatible; GPU NVIDIA con driver compatible si se desea CUDA.
- Espacio libre para dos entornos virtuales, pesos de modelos y archivos de audio.

No se establece un mínimo universal de RAM o VRAM: depende del motor, dispositivo y longitud de los textos. Qwen 0.6B es la variante seleccionada por el proyecto. Linux/macOS no cuentan con validación completa en esta versión. No se necesita instalar Node.js ni configurar una base de datos externa.

## Instalación rápida en Windows

Ejecuta los siguientes comandos en PowerShell. Instala previamente [Python 3.12](https://www.python.org/downloads/), [Git](https://git-scm.com/downloads), [FFmpeg](https://ffmpeg.org/download.html) y [eSpeak NG](https://github.com/espeak-ng/espeak-ng/releases). Reinicia la terminal después de modificar PATH.

### 1. Descargar el proyecto

```powershell
git clone https://github.com/Anders87x/andercode-voice-studio.git
cd andercode-voice-studio
py -3.12 --version
ffmpeg -version
ffprobe -version
espeak-ng --version
```

### 2. Instalar Kokoro (CPU)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-tts.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m scripts.test_tts --device cpu --voice ef_dora
```

La prueba descarga los archivos necesarios del modelo y guarda un WAV en storage/tts-test/. Si prefieres CUDA para Kokoro, consulta la [guía de instalación](docs/installation.md) antes de elegir los wheels de PyTorch.

### 3. Arrancar la aplicación

```powershell
.\start-studio.bat
```

Abre **http://127.0.0.1:5001**. El iniciador ejecuta Flask y el worker, abre el navegador y permite detener ambos con Ctrl+C. Mantén la consola abierta.

### 4. Instalar Whisper y Qwen (opcional para clonar voz)

Puedes utilizar Kokoro sin instalar estos motores. Para la experiencia completa, detén la aplicación y sigue la [instalación de Whisper y Qwen3-TTS](docs/installation.md#instalar-whisper-y-qwen).

**Importante:** Kokoro y Faster Whisper usan .venv; Qwen usa .venv-qwen. No mezcles las dependencias.

## Cómo utilizar tu propia voz

1. Abre **Mi voz** y pega una ruta absoluta por línea a tus grabaciones autorizadas.
2. Confirma la autorización y pulsa **Importar y extraer audio**.
3. Cuando finalice la extracción, entra en **Fragmentos** y analiza la grabación.
4. Escucha y aprueba los fragmentos de voz limpia, sin música ni otras personas.
5. Transcribe los aprobados con Faster Whisper o escribe manualmente el texto exacto.
6. Revisa y confirma las transcripciones individualmente o en lote.
7. En **Administrar perfiles**, crea un perfil con la referencia que mejor resultado te dé. Puedes marcarlo como predeterminado.
8. Regresa a **Generar voz**, selecciona tu perfil, escribe el texto, elige las opciones y confirma la autorización.

Para una primera prueba, utiliza un párrafo corto, velocidad 1.0x, volumen 100%, formato WAV y el dispositivo que hayas validado. Después prueba MP3 y textos largos.

No necesitas muchos perfiles para comenzar: uno general es suficiente. El análisis de fragmentos es heurístico, no identifica hablantes ni elimina automáticamente el ruido.

## Editar y descargar un audio

Después de generar, ve a **Resultado → Editar audio**. Ajusta la velocidad de 0.50x a 2.00x, escucha la vista previa, elige WAV o MP3 y pulsa **Aplicar y descargar audio editado**.

La velocidad se aplica al archivo ya generado mediante FFmpeg, procurando conservar el tono; no vuelve a ejecutarse la IA. Se mantiene el original en el historial y puedes reproducir la copia editada. También puedes abrir el editor desde **Historial → Editar audio**. La vista previa del navegador puede diferir ligeramente de la exportación real.

## Documentación

| Guía | Contenido |
| --- | --- |
| [Instalación completa](docs/installation.md) | Windows, CPU/CUDA, dependencias, Qwen, Whisper, arranque y modo offline |
| [Manual de usuario](docs/user-guide.md) | Flujo completo de creación, clonación, perfiles, historial y edición |
| [Arquitectura y desarrollo](docs/architecture.md) | Estructura, worker, SQLite, almacenamiento y límites |
| [API local](docs/api.md) | Endpoints, seguridad, ejemplos PowerShell y respuestas |
| [Solución de problemas](docs/troubleshooting.md) | Errores frecuentes, diagnósticos y recuperación |
| [Validación y actualización](docs/validation.md) | Pruebas, copias de seguridad y actualización segura |
| [Historial de cambios](CHANGELOG.md) | Evolución de las fases 1 y 2 hasta 0.3.1 |

## Tecnologías

Python 3.12 · Flask · Jinja2 · SQLite · Bootstrap 5.3.3 local · JavaScript · Web Audio · PyTorch · Kokoro 0.9.4 · Faster Whisper 1.2.1 · Qwen3-TTS 0.1.1 · FFmpeg.

Modelos y proyectos externos:

- [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M)
- [Qwen3-TTS 0.6B Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base)
- [Faster Whisper](https://github.com/SYSTRAN/faster-whisper)
- [PyTorch](https://pytorch.org/)
- [FFmpeg](https://ffmpeg.org/)

## Privacidad, respaldo y uso responsable

El servicio está diseñado para 127.0.0.1:5001; no es una aplicación multiusuario ni un servicio listo para exponerse a Internet. No lo abras a redes públicas ni utilices túneles sin implementar autenticación y controles de acceso adecuados.

Tus datos se guardan en instance/ y storage/, directorios excluidos de Git. Respalda ambos con los procesos detenidos. Nunca publiques grabaciones, bases de datos, transcripciones privadas, modelos o archivos de configuración sensibles. Clona únicamente tu voz o voces para las que tengas permiso explícito, respeta los derechos de terceros e identifica contenido sintético cuando corresponda.

No existe una licencia general del repositorio al momento de documentar esta versión. La disponibilidad pública del código no concede por sí misma permisos de redistribución o explotación comercial. Consulta al autor antes de reutilizar o redistribuir el proyecto; revisa también las licencias independientes de bibliotecas, modelos y contenidos. Bootstrap incluye su licencia en app/static/vendor/bootstrap/LICENSE.txt.

## Estado del proyecto

Versión 0.3.1: generador, clonación por referencia, perfiles, historial, dashboard y editor de velocidad implementados. El proyecto se ha probado de forma iterativa en Windows; no se declara certificación general de hardware, rendimiento ni compatibilidad offline. Consulta la [lista de validación](docs/validation.md).

No incluye todavía entrenamiento personalizado, exportación MP4, subtítulos, generación masiva, proyectos de audiolibros ni instalador autónomo. Son posibles ampliaciones futuras, no requisitos de instalación.

---

## Aprende con AnderCode

<div align="center">

### ¡Aprende a crear tus propios proyectos de software e inteligencia artificial!

**AnderCode · Davis Anderson**

Cursos prácticos de programación, desarrollo web, aplicaciones móviles, Python, inteligencia artificial local, automatización y mucho más.

[![Cursos y proyectos](https://img.shields.io/badge/AnderCode-Cursos%20y%20proyectos-7950c9?style=for-the-badge)](https://anderson-bastidas.com/)
[![Cursos gratis y descuentos](https://img.shields.io/badge/Centro%20Educatic-Cupones%20y%20ofertas-008577?style=for-the-badge)](https://centro-educatic.com/)
[![Mi Libro Favorito](https://img.shields.io/badge/Mi%20Libro%20Favorito-Libros-e18a30?style=for-the-badge)](https://milibrofavorito.store/)

¿Te resultó útil el proyecto? Dale una estrella al repositorio, compártelo con otros desarrolladores y descubre nuestros cursos y recursos educativos.

[Más proyectos de AnderCode en GitHub](https://github.com/Anders87x)

</div>
