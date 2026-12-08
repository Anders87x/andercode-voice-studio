# Validación, respaldos y actualización

[Volver al README](../README.md)

## Respaldo

Detén Flask y worker con Ctrl+C. Copia instance/ y storage/ a una ubicación privada fuera del repositorio. Mantén también las grabaciones originales. La caché de modelos y los entornos virtuales son independientes; conserva los pesos si quieres utilizar el programa sin conexión. Los archivos descargados por el navegador se guardan fuera del proyecto según su configuración.

No ejecutes git clean -fdx ni borres directorios ignorados para actualizar: podrías eliminar los entornos, la base de datos y los audios. No copies un SQLite activo suponiendo que es un respaldo consistente.

## Actualización normal

```powershell
git status
git switch main
git pull --ff-only origin main
.\start-studio.bat
```

Este flujo presupone que la versión deseada ya fue fusionada a main. Si existen cambios locales, detente y revísalos antes de actualizar. Reinstala dependencias únicamente cuando cambien los archivos requirements o lo requiera un diagnóstico. Al arrancar se aplican migraciones aditivas. No se garantiza que una versión antigua interprete correctamente todos los datos de versiones posteriores.

## Pruebas automatizadas

Desde la raíz, con .venv instalado:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
```

Hay pruebas de rutas, colas, segmentación, transcripción, perfiles, edición y otros servicios; varias usan datos sintéticos o simulaciones de modelos. La prueba real de edición necesita FFmpeg. Una suite verde no demuestra calidad de voz, CUDA ni rendimiento en todos los equipos. No se afirma que toda la suite haya sido ejecutada para esta revisión documental.

## Lista de aceptación manual

- [ ] Instalar desde un clon limpio y comprobar diagnóstico y pip check de ambos entornos.
- [ ] Generar WAV y MP3 con cada voz Kokoro.
- [ ] Importar una grabación autorizada, analizar, aprobar y transcribir fragmentos.
- [ ] Confirmar individualmente y en lote; crear, editar y seleccionar un perfil.
- [ ] Generar con Qwen mediante CPU o CUDA, según el hardware.
- [ ] Probar un texto largo (hasta 10.000 caracteres) y comprobar que no faltan frases.
- [ ] Verificar volumen, pausas y velocidad durante generación.
- [ ] Exportar audio editado a velocidades distintas, comprobar duración, reproducción y original intacto.
- [ ] Comprobar historial, filtros, reproducción, regeneración y eliminación de un audio de prueba.
- [ ] Verificar cancelación de trabajos, cierre y recuperación al reiniciar.
- [ ] Comprobar dashboard y tiempos de nuevos trabajos, tema claro/oscuro y menú móvil.
- [ ] Probar modo offline después de almacenar todos los modelos usados.
- [ ] Medir consumo de RAM/VRAM y tiempos en el propio equipo si interesa documentar rendimiento.
- [ ] Comprobar que ningún archivo privado esté preparado para commit.

No confundas los tiempos del dashboard con comparaciones controladas de rendimiento: cada narración puede tener una longitud distinta y el primer trabajo puede incluir carga del modelo.

## Contribución y cambios de versión

Crea una rama desde main para cambios nuevos. Mantén las pruebas y documentación actualizadas y revisa los diffs antes de confirmar. No añadas audios, bases de datos o pesos. Consulta al propietario las condiciones de contribución y licencia. Los tags pueden marcar una versión validada; no se ha creado un tag por el solo hecho de actualizar estos documentos.
