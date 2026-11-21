# clipcite — preguntas abiertas

Documento vivo. Cada pregunta tiene dueño, qué bloquea, la tarea que la resuelve y, cuando se cierre, la resolución con fecha. Una pregunta resuelta no se borra: se marca y se conserva la razón. Lo que cambie el plan durante una tarea se anota aquí antes de tocar el código (protocolo de sesión de `docs/plan/tasks.md`).

Dueño de todas: el autor.

## Abiertas

| ID | Pregunta | Bloquea | Se resuelve en | Fecha límite | Reserva si no se resuelve |
|---|---|---|---|---|---|
| Q-1 | ¿Qué fuente aporta al menos 15 clases universitarias en español, con diapositivas en pantalla y licencia CC BY, CC0 o dominio público verificable por video? | M1 (T-013), demo público, A-2 | T-013 (3 clases); T-020 (15 clases) | Dos sesiones de búsqueda dentro de T-013 | Clases en inglés con licencia verificada (ADR-0004), declarado en el README |
| Q-2 | ¿La universidad y los profesores permiten usar las grabaciones propias en una evaluación cuyos números agregados se publican? | US-8, experimento E9, dorado privado, A-3 | Sin tarea: depende de una respuesta escrita externa | Antes de abrir E9 (tras M4) | Se evalúa solo sobre el corpus público; el corpus privado queda para uso personal |
| Q-3 | ¿Cómo se obtiene el archivo de cada video público sin chocar con las condiciones de uso de la plataforma, aunque la licencia permita reutilizar la obra? | T-013, T-020 | T-013 | Con Q-1 | Solo fuentes que ofrezcan descarga directa del archivo |
| Q-4 | ¿Qué controlador de PostgreSQL usa el Worker, en local y contra la base alojada en la capa gratuita? | T-004 (local), T-008 (desplegado) | T-008 | 6 dic 2026 (M0) | Si no hay camino gratuito: nueva ADR antes de seguir (riesgo de T-008) |
| Q-5 | ¿Dónde viven las miniaturas: almacén de objetos o recursos estáticos del despliegue? | T-008, T-026 | T-008 | 6 dic 2026 (M0) | Recursos estáticos mientras quepan en los límites del despliegue |
| Q-6 | ¿Qué modelo imagen-texto multilingüe, con licencia permisiva y que quepa en 8 GB, sirve para el brazo de vector único? | T-032 | T-032 | Inicio de M5 | API multimodal alojada solo para el corpus público, con su costo anotado (T-032) |
| Q-7 | ¿Hace falta generación local para el corpus privado, o bastan métricas de recuperación y alineación? | Respuestas redactadas sobre el corpus privado | Sin tarea; solo si US-8 lo exige | Tras resolver Q-2 | Corpus privado evaluado sin respuesta redactada (ADR-0004) |
| Q-8 | ¿Qué retienen los proveedores de inferencia de las preguntas que reciben, y durante cuánto tiempo? | Abrir el demo con generación (TH-20, AR-4) | Sin tarea asignada (ver C-6 en `docs/plan/README.md`) | Antes de desplegar T-021, primera tarea que envía preguntas a un proveedor | Aviso de privacidad que lo declara desconocido; solo contenido público y preguntas de demo |
| Q-9 | ¿Cuánto cuesta indexar una hora de video con transcripción y embeddings alojados? | Hipótesis de precios de la sección 9 del PRD (A-9) | Sin tarea: no se construye monetización | Ninguna | Los planes siguen como hipótesis sin costear |

## Resueltas

Ninguna todavía.

## Decisiones del punto de control

La decisión tras cerrar M4 (seguir, aplicar el recorte predefinido de `docs/prd.md` sección 4, o parar) se escribe aquí en T-030, con su razón y los números que la sostienen.

## Ideas aplazadas

Ideas surgidas durante una tarea que no están en su lista "Hecho cuando". Se anotan con la tarea de origen y se convierten en tarea nueva solo si un fallo medido las justifica.

| Fecha | Tarea de origen | Idea | Qué la justificaría |
|---|---|---|---|
| 2026-11-21 | T-001 | Desviación: `eslint.config.js` en la raíz, fuera de "Tocar solo". ESLint 10 solo lee la configuración de un archivo; uno compartido por `api` y `web` aplica las reglas de tipos estrictos y los límites de tamaño, complejidad y anidamiento. | Hecho: sin él, `pnpm -r lint` no tiene reglas que aplicar |
| 2026-11-21 | T-001 | Desviación: `py/clipcite/{align,evals,providers,ingest}/__init__.py` y `py/clipcite/evals/metrics.py` creados solo con su docstring. `lint-imports` rechaza un contrato cuyo módulo no existe, y los cinco archivos están ya en "Tocar solo" de T-006, T-009, T-010 y T-016. | Hecho: sin ellos `pnpm check` no termina en 0 |
| 2026-11-21 | T-001 | Desviación: `py/tests/scripts/test_check_no_media.py` creado aquí y no en T-016. La verificación del repositorio es criticidad ALTA con prueba primero obligatoria (`docs/testing-strategy.md`, sección 2); T-016 la amplía con `data/` y `evals/golden/private/`. | Hecho: la definición de hecho exige una prueba por punto de "Hecho cuando" |
| 2026-11-21 | T-001 | Variable `CLIPCITE_DB_PORT` (por defecto 5432) en `docker-compose.yml` y `.env.example`: en el equipo del autor un PostgreSQL nativo de Windows ocupa 5432 y Docker no puede publicar ese puerto. Su `.env` local usa 55432. | Hecho: sin ella `docker compose up -d --wait db` falla en ese equipo |
| 2026-11-21 | T-001 | Plan: T-002 necesita un controlador de PostgreSQL para Python (psycopg) y T-010 y T-011 necesitan hypothesis para sus pruebas de propiedades, pero su "Tocar solo" no incluye `pyproject.toml` ni `uv.lock`. Añadirlos a esas tareas antes de empezarlas. | Que T-002 no pueda instalar su controlador sin salirse de alcance |
| 2026-11-21 | T-001 | Ruff no tiene regla de líneas por archivo: el límite de 400 líneas lo hace cumplir ESLint en `api` y `web`, pero en Python solo la revisión. Las funciones de Python se limitan a 50 sentencias (PLR0915), no a 50 líneas. | Un archivo de Python que pase de 400 líneas |
| 2026-11-21 | T-002 | Desviación: `pyproject.toml` y `uv.lock` fuera de "Tocar solo", anunciada en la fila de T-001. Dependencia nueva `psycopg[binary]==3.3.9` (LGPL-3.0-only, lanzada el 2026-11-12); arrastra `psycopg-binary` 3.3.9 y, en Windows, `tzdata`. Costo de salida: solo `py/clipcite/db/migrate.py` y su prueba la usan. | Hecho: sin controlador no hay ejecutor de migraciones |
| 2026-11-21 | T-002 | `uv run` no lee `.env`. `clipcite db migrate` y las pruebas `integration` toman `CLIPCITE_DSN` del entorno: sin ella el comando sale con código 2 y las pruebas fallan con `KeyError`. En local hay que exportarla antes (`set -a; . ./.env; set +a`) o fijar `UV_ENV_FILE=.env`. Ni `CONTRIBUTING.md` ni la L3 de `docs/testing-strategy.md` lo dicen. | Una tarea de documentación que lo añada a los comandos de `CONTRIBUTING.md` |
| 2026-11-21 | T-002 | El paquete de T-003 lleva `title` en `video.json`, pero el modelo de datos no tiene `video.title` y `0001_index_core.sql` se ciñe al diagrama. T-003 no puede tocar `db/migrations/**`. | Que T-003 o T-004 necesiten leer el título de la clase desde la base: migración nueva en otra tarea |
| 2026-11-21 | T-002 | Decisiones de esquema que el diagrama no fija: `source_url`, `license` y `attribution` admiten nulo (grabaciones privadas); `slide` es única por `(video_id, idx)`; `video.slug` no es único dentro del corpus; sin `ON DELETE CASCADE` (T-003 borra los hijos antes que el video al reemplazarlo) y sin índices aparte de las restricciones (con unos 3.000 momentos basta el recorrido completo, ADR-0002). | Dos videos con el mismo slug en un corpus, o una carga que necesite borrar en cascada |
| 2026-11-21 | T-002 | La ADR-0002 pide comprobar la versión de pgvector al migrar. `0001_index_core.sql` no usa `vector`, así que la comprobación queda para T-017, que crea la primera columna `halfvec`. | T-017 |
| 2026-11-21 | T-003 | Desviación del formato de paquete: `video.json` lleva además `visibility` (`public` o `private`, obligatorio). La fila de `corpus` exige visibilidad y nadie más la crea antes de la primera carga; deducirla o darla por defecto contradice la ADR-0004 ("todo corpus declara `visibility`"). El cargador crea el corpus con la visibilidad del primer video y rechaza, sin escribir nada, un paquete que la contradiga. T-012 (`write_bundle`) debe escribir el campo. | Hecho: sin él `clipcite index load` no puede crear el corpus `mini` en una base vacía |
| 2026-11-21 | T-003 | Decisiones de carga que el plan no fija: el paquete no trae título de corpus, así que `corpus.title` toma el slug; un video se identifica por corpus y `content_sha256`, y recargarlo conserva su `id` y reemplaza diapositivas, intervalos y momentos en una transacción; `slide.keyframe_key` es `<corpus>/<slug del video>/keyframes/<archivo>`; solo se aceptan fotogramas `png`, `jpg`, `jpeg` o `webp` (un SVG puede llevar script) y slugs `[a-z0-9-]`, porque ambos acaban en claves de miniaturas. `video.json.title` se valida pero no se guarda (fila de T-002). | Q-5 (T-008) elige otra forma de clave, o un corpus necesita título propio |
| 2026-11-21 | T-003 | El fixture `mini` no tiene medios: su `content_sha256` es el SHA-256 de `<corpus>/<slug>` y sus fotogramas los dibuja `py/tests/fixtures/mini/make_keyframes.py` desde `slides.json` (una prueba comprueba que los PNG versionados coinciden píxel a píxel con lo que dibuja). La cobertura de ramas de `py/clipcite/index/` se midió con `uv run --with pytest-cov==7.0.0`, sin añadir la dependencia al proyecto. | Que la cobertura entre en `pnpm test`: añadir `pytest-cov` en una tarea que pueda tocar `pyproject.toml` |
