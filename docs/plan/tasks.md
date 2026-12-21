---
artifact: implementation-plan
blueprint: docs/blueprint.md
status: ready
---
# Plan de implementación — clipcite

## Protocolo de sesión

Una sesión de trabajo dura entre dos y tres horas y cierra una tarea.

1. **Antes de abrir el editor:** leer `CONTRIBUTING.md`, el bloque de la tarea y solo los archivos que nombra en "Leer primero". Nada más.
2. **Planear en dos líneas** si la tarea toca más de dos archivos. Si el cambio cabe en una frase, empezar.
3. **Prueba primero** en todo componente marcado con desarrollo guiado por pruebas en `docs/testing-strategy.md`: escribir la prueba, verla fallar por la razón esperada, y solo entonces el código.
4. **Implementar exactamente la lista "Hecho cuando".** Una idea mejor va a `docs/open-questions.md`, no al código.
5. **Ejecutar "Verificar"** completo, leer la salida y el código de salida, y pegar la salida en la descripción del commit o del cambio. Sin esa salida, la tarea no está hecha.
6. **Un commit por tarea**, con el identificador en el mensaje (`T-011: constructor de momentos`). Marcar la casilla en el índice de abajo. Parar.
7. **Nunca ampliar "Tocar solo".** Si la tarea necesita otro archivo, se abre una tarea nueva.
8. **Dos correcciones fallidas sobre el mismo problema:** dejar de parchear, anotar lo aprendido en `docs/open-questions.md` y replantear la tarea en la sesión siguiente.
9. **Lo que cambie el plan** (un supuesto que cae, una dependencia que no existe) se escribe en `docs/open-questions.md` y la tarea se vuelve a planear. No se ensancha en silencio.

Las tareas marcadas `datos` son trabajo de etiquetado o de lectura de rastros. Pueden ocupar hasta tres sesiones; cada sesión termina con un commit del archivo parcial que pase su validación.

Los comandos están escritos para una consola POSIX (Git Bash en Windows). Tamaños: S hasta 2 h, M de 2 a 4 h, L de 4 a 6 h.

## Índice

### M0 — Esqueleto andante
- [x] T-001 Andamiaje del monorepo y comandos de validación
- [x] T-002 Migración inicial y ejecutor de migraciones
- [x] T-003 Fixture sintético y carga de un paquete de video
- [x] T-004 Servicio: salud y pregunta léxica extractiva
- [x] T-005 Web mínima: pregunta, cita y salto del reproductor
- [x] T-006 Harness mínimo con la suite `smoke`
- [x] T-007 Integración continua
- [x] T-008 Despliegue del esqueleto y verificación diaria

*Punto de control: una pregunta recorre web → servicio → base → respuesta con cita, en local y desplegada, medida por el harness y visible en registros.*

### M1 — Supuesto más riesgoso: la alineación
- [x] T-009 Etapa de transcripción con tiempos por palabra
- [x] T-010 Detección de cambios de diapositiva
- [x] T-011 Constructor de momentos
- [x] T-012 Texto y fotograma clave de cada diapositiva
- [x] T-013 Manifiesto del corpus público y compuerta de licencias
- [x] T-014 Herramienta de etiquetado
- [ ] T-015 Piloto de alineación con veredicto `datos`

*Punto de control: `docs/eval/piloto.md` dice "pasa" o "no pasa" contra los umbrales de E1. Si no pasa, se aplica la reserva de la ADR-0001 antes de seguir.*

### M2 — Fundaciones (bloquean todas las historias)
- [x] T-016 Frontera del corpus privado
- [x] T-017 Embeddings de texto detrás de `Embedder`
- [x] T-018 Función SQL `search_moments`
- [x] T-019 Métricas y validador del conjunto dorado
- [ ] T-020 Conjunto dorado público v1 `datos`

*Ninguna tarea de M3 en adelante empieza antes de cerrar M2.*

### M3 — US-1: respuesta citada en el demo público
- [ ] T-021 Ruta de consulta con variante configurable
- [ ] T-022 Etapa de reordenamiento
- [ ] T-023 Generación con citas, validador y abstención
- [ ] T-024 Rastro de costo y latencia, cuota y tope diario
- [ ] T-025 Web: respuesta con citas, filtros y estados
- [ ] T-026 Volcado del corpus público y arranque con un comando

*Punto de control: US-1 y US-2 funcionan y son demostrables por sí solas.*

### M4 — US-3: tabla de resultados
- [ ] T-027 Laboratorio de variantes y tabla de ablación
- [ ] T-028 Jueces binarios y su validación `datos`
- [ ] T-029 Paridad laboratorio-servicio y compuerta de regresión
- [ ] T-030 Análisis de fallos y ejecución sobre la partición de prueba `datos`

*Punto de control de la apuesta 1. Decisión escrita en `docs/open-questions.md`: seguir con el plan, aplicar el recorte predefinido en `docs/prd.md` sección 4, o parar.*

### M5 — US-4: recuperación visual
- [ ] T-031 Brazo de OCR más texto
- [ ] T-032 Brazo de imagen con vector único
- [ ] T-033 Brazo de interacción tardía e informe visual

### M6 — US-5: grafo de conceptos
- [ ] T-034 Extracción de conceptos y prerrequisitos
- [ ] T-035 Evaluación del grafo `datos`
- [ ] T-036 API y página de conceptos

### M7 — US-6 y US-7: tutor
- [ ] T-037 Perfiles de estudio seudónimos y borrado
- [ ] T-038 Quizzes anclados al material
- [ ] T-039 Progreso determinista por concepto
- [ ] T-040 Bucle del tutor con herramientas
- [ ] T-041 Evaluación del tutor `datos`

### M8 — Cierre
- [ ] T-042 Retención y purga programada
- [ ] T-043 Endurecimiento, suite adversaria y README final

---

## M0 — Esqueleto andante

### T-001 · Crear el andamiaje del monorepo y los comandos de validación   size:M  risk:LOW
- **Implementa:** FR-25 · **Decisión:** ADR-0003
- **Depende de:** —
- **Leer primero:** CONTRIBUTING.md · docs/testing-strategy.md#1-los-cuatro-niveles-de-validación · docs/architecture.md#5-módulos-y-fronteras
- **Tocar solo:** pyproject.toml, uv.lock, package.json, pnpm-workspace.yaml, pnpm-lock.yaml, docker-compose.yml, .env.example, py/clipcite/__init__.py, py/clipcite/cli.py, py/tests/test_cli.py, api/package.json, api/tsconfig.json, api/wrangler.jsonc, api/src/index.ts, api/test/index.test.ts, web/package.json, web/tsconfig.json, web/vite.config.ts, web/index.html, web/src/main.tsx, scripts/check_no_media.py
- **No tocar:** docs/**, README.md, LICENSE, .gitignore
- **Interfaces:**
  - *Produce:* comandos raíz `pnpm check` y `pnpm test` con el contenido literal de L1 y L2; comando `clipcite` con el subcomando `version`; servicio `db` en `docker-compose.yml` (imagen de PostgreSQL con pgvector fijada por resumen, puerto 5432, variable `CLIPCITE_DSN`); contratos de importación en `pyproject.toml` que impiden a `clipcite.align` y `clipcite.evals.metrics` importar `clipcite.providers`, `clipcite.ingest` o cualquier biblioteca de red.
- **Hecho cuando:**
  - [ ] `uv sync --frozen` y `pnpm install --frozen-lockfile` terminan sin error desde un clon limpio.
  - [ ] `pnpm check` ejecuta ruff, formato, mypy, lint y tipos de `api` y `web`, los contratos de importación y `scripts/check_no_media.py`, y termina en 0.
  - [ ] `pnpm test` ejecuta una prueba de Python (`clipcite version` imprime la versión) y una de `api` (la aplicación responde 404 con el sobre de error a una ruta inexistente).
  - [ ] `scripts/check_no_media.py` falla si un archivo versionado termina en `.mp4`, `.mkv`, `.webm`, `.wav`, `.mp3`, `.m4a`, `.srt`, `.vtt`, `.sql.gz`, o se llama `transcript.json` fuera de `py/tests/fixtures/`.
  - [ ] `docker compose up -d --wait db` deja un PostgreSQL con la extensión `vector` disponible.
- **Verificar:** `uv sync --frozen && pnpm install --frozen-lockfile && pnpm check && pnpm test && docker compose up -d --wait db`
- **Fuera de alcance:** integración continua (T-007), servicios `api` y `web` en compose (T-004, T-005).
- **Riesgo → mitigación:** versiones de herramientas que cambian entre equipos → versión de Python y de Node fijadas en `pyproject.toml` y `package.json` (`engines`), comprobadas por `pnpm check`.

### T-002 · Crear la migración inicial y el ejecutor de migraciones   size:S  risk:LOW
- **Implementa:** FR-5 · **Decisión:** ADR-0001, ADR-0002
- **Depende de:** T-001
- **Leer primero:** docs/architecture.md#modelo-de-datos · docs/adr/ADR-0002-postgres-pgvector-sql-hibrido.md
- **Tocar solo:** db/migrations/0001_index_core.sql, py/clipcite/db/__init__.py, py/clipcite/db/migrate.py, py/clipcite/cli.py, py/tests/db/test_migrate.py
- **No tocar:** api/**, web/**, docker-compose.yml
- **Interfaces:**
  - *Produce:* `apply_migrations(dsn: str) -> list[str]` (nombres aplicados en esta llamada); subcomando `clipcite db migrate`; tablas `corpus`, `video`, `slide`, `slide_interval`, `moment`, `schema_migrations` con las columnas del diagrama, salvo `moment.embedding` y `moment.embedding_model` (T-017) y `slide.tsv` (T-031). `moment.tsv` es una columna generada con `to_tsvector('spanish', coalesce(context_header,'') || ' ' || text)`.
- **Hecho cuando:**
  - [ ] Dada una base vacía, cuando se ejecuta `clipcite db migrate`, entonces existen las seis tablas y `schema_migrations` tiene una fila.
  - [ ] Ejecutarlo dos veces no aplica nada la segunda vez y devuelve lista vacía.
  - [ ] Una restricción impide dos filas de `video` con el mismo `content_sha256` en el mismo corpus, y `moment` exige `t_end_s > t_start_s`.
  - [ ] `corpus.visibility` solo acepta `public` o `private`.
- **Verificar:** `docker compose up -d --wait db && uv run pytest -m integration py/tests/db/test_migrate.py`
- **Fuera de alcance:** vectores, función de búsqueda, tablas de conceptos y estudiantes.
- **Riesgo → mitigación:** una migración aplicada a medias → cada archivo corre dentro de una transacción; la prueba inyecta un fallo y comprueba que no queda nada.

### T-003 · Crear el fixture sintético y la carga de un paquete de video   size:M  risk:MED
- **Implementa:** FR-5 · **Decisión:** ADR-0001, ADR-0004
- **Depende de:** T-002
- **Leer primero:** docs/architecture.md#canalización-de-indexación · docs/security-baseline.md#reglas-operativas
- **Tocar solo:** py/tests/fixtures/mini/** , py/clipcite/index/__init__.py, py/clipcite/index/bundle.py, py/clipcite/index/load.py, py/clipcite/cli.py, py/tests/index/test_load.py
- **No tocar:** db/migrations/**, api/**, web/**
- **Interfaces:**
  - *Consume:* `apply_migrations(dsn)`.
  - *Produce:* formato de paquete: un directorio con `video.json` (slug, corpus, title, source_url, license, attribution, duration_s, content_sha256), `slides.json` (lista de `{idx, keyframe, ocr_text, intervals: [[s,e]]}`), `moments.json` (lista de `{t_start_s, t_end_s, slide_idx|null, text, context_header}`) y `keyframes/`. `read_bundle(path: Path) -> Bundle`; `load_video(dsn: str, bundle_dir: Path) -> int` (identificador del video); subcomando `clipcite index load <dir>`.
- **Hecho cuando:**
  - [ ] `py/tests/fixtures/mini/` contiene dos paquetes de un corpus `mini` público: diapositivas generadas por código, texto inventado en español, sin audio ni video.
  - [ ] Dado un paquete, cuando se carga, entonces las filas de `video`, `slide`, `slide_interval` y `moment` coinciden con el paquete.
  - [ ] Cargar el mismo paquete dos veces deja los mismos recuentos (reemplazo por video dentro de una transacción).
  - [ ] Un paquete con dos momentos solapados o con un momento fuera de `[0, duration_s]` se rechaza sin escribir nada.
- **Verificar:** `uv run pytest -m integration py/tests/index/test_load.py && uv run clipcite index load py/tests/fixtures/mini/clase-01`
- **Fuera de alcance:** generar paquetes desde video real (T-009 a T-012).
- **Riesgo → mitigación:** que el formato de paquete acople a las etapas de ingesta → el paquete es el único contrato entre canalización e índice y se valida con un esquema.

### T-004 · Crear el servicio con salud y pregunta léxica extractiva   size:M  risk:MED
- **Implementa:** FR-8, FR-11, FR-13 · **Decisión:** ADR-0002, ADR-0003
- **Depende de:** T-003
- **Leer primero:** docs/architecture.md#7-api · docs/open-questions.md (Q-4)
- **Tocar solo:** api/openapi.yaml, api/src/index.ts, api/src/env.ts, api/src/db.ts, api/src/errors.ts, api/src/routes/health.ts, api/src/routes/ask.ts, api/test/ask.test.ts, api/test/integration/ask.int.test.ts, api/package.json, docker-compose.yml
- **No tocar:** db/migrations/**, py/**, web/**
- **Interfaces:**
  - *Produce:* `GET /v1/health` → `{status, index_videos}`; `POST /v1/ask` con cuerpo `{question: string, corpus: string, video_id?: number}` → `{answer: null, citations: Citation[], moments: MomentHit[], abstained: boolean, degraded: true, trace_id: string, usage: {cost_usd: 0, ms: number}}`; tipos `Citation {moment_id, video_slug, source_url, t_start_s, t_end_s, slide_idx|null, keyframe_key|null, deep_link}` y `MomentHit {moment_id, text, score}`; `apiError(code, message, details?)`; servicio `api` en compose escuchando en 8787. Scripts `test` y `test:integration` en `api`.
- **Hecho cuando:**
  - [ ] Dado el corpus `mini` cargado, cuando se pregunta con una palabra que aparece en un solo momento, entonces la primera cita es ese momento y `deep_link` termina con el segundo de inicio.
  - [ ] Una pregunta vacía o de más de 500 caracteres devuelve 400 `VALIDATION_FAILED`; un corpus inexistente, 404 `NOT_FOUND`; ambas con el sobre de error.
  - [ ] Cada petición escribe una línea de registro JSON con `request_id`, ruta, estado y duración, sin el texto de la pregunta.
  - [ ] Las respuestas de las pruebas de integración validan contra `api/openapi.yaml`.
  - [ ] La decisión de Q-4 (controlador de base) queda escrita en `docs/open-questions.md` por el propio cambio que la resuelve en una tarea aparte de documentación; aquí solo se deja funcionando en local.
- **Verificar:** `docker compose up -d --wait db && uv run clipcite db migrate && uv run clipcite index load py/tests/fixtures/mini/clase-01 && pnpm --filter api test && pnpm --filter api test:integration`
- **Fuera de alcance:** embeddings, generación, cuota, función `search_moments` (aquí la consulta es texto completo directo sobre `moment.tsv`, que T-018 reemplaza).
- **Riesgo → mitigación:** el controlador de PostgreSQL no funciona igual en local y desplegado → todo acceso pasa por `api/src/db.ts`; T-008 prueba la ruta desplegada.

### T-005 · Crear la web mínima: pregunta, cita y salto del reproductor   size:M  risk:LOW
- **Implementa:** FR-13
- **Depende de:** T-004
- **Leer primero:** docs/prd.md#criterios-de-aceptación-de-los-flujos-principales · docs/testing-strategy.md#7-accesibilidad-e-idioma
- **Tocar solo:** web/src/main.tsx, web/src/App.tsx, web/src/api.ts, web/src/components/AskForm.tsx, web/src/components/CitationCard.tsx, web/src/components/Player.tsx, web/src/i18n/es.ts, web/src/styles.css, web/e2e/ask.spec.ts, web/playwright.config.ts, web/package.json, docker-compose.yml
- **No tocar:** api/**, py/**
- **Interfaces:**
  - *Consume:* `POST /v1/ask` y los tipos `Citation`, `MomentHit`.
  - *Produce:* servicio `web` en compose en el puerto 5173; script `test:e2e`.
- **Hecho cuando:**
  - [ ] Dado el corpus `mini`, cuando escribo una pregunta y envío, entonces veo una tarjeta por cita con el texto del momento, el tiempo en formato `mm:ss` y la miniatura.
  - [ ] Al pulsar la cita, el reproductor se posiciona en `t_start_s`. Para el fixture, que no tiene video, el reproductor es un marcador que muestra el segundo solicitado; la prueba lo comprueba.
  - [ ] La cita es un enlace, se alcanza y se activa con teclado, y la miniatura lleva como texto alternativo el texto de la diapositiva.
  - [ ] Todas las cadenas visibles salen de `web/src/i18n/es.ts`.
- **Verificar:** `docker compose up -d --wait && pnpm --filter web test:e2e`
- **Fuera de alcance:** reproductor incrustado de la plataforma de origen (T-025), filtros, perfil.
- **Riesgo → mitigación:** insertar texto del corpus como HTML → se renderiza siempre como texto; la prueba carga un momento cuyo texto contiene `<b>` y comprueba que aparece literal.

### T-006 · Crear el harness mínimo con la suite `smoke`   size:M  risk:MED
- **Implementa:** FR-22
- **Depende de:** T-004
- **Leer primero:** docs/evaluation-plan.md#4-métricas · docs/evaluation-plan.md#34-formato
- **Tocar solo:** py/clipcite/evals/__init__.py, py/clipcite/evals/cli.py, py/clipcite/evals/client.py, py/clipcite/evals/report.py, py/clipcite/evals/metrics.py, py/tests/evals/test_metrics_smoke.py, evals/golden/smoke.jsonl, evals/suites.yaml, pyproject.toml
- **No tocar:** api/**, web/**, py/clipcite/align/**
- **Interfaces:**
  - *Produce:* comando `clipcite-eval run --suite <nombre> --target <url> [--pipeline <lista>] [--report <ruta>] [--gate]`; `tiou(a: tuple[float, float], b: tuple[float, float]) -> float`; `evals/suites.yaml` con la entrada `smoke` (archivo, corpus, umbral de compuerta `recall_at_1 >= 1.0`).
- **Hecho cuando:**
  - [ ] `evals/golden/smoke.jsonl` tiene 3 preguntas sobre el corpus `mini` en el formato del plan de evaluación.
  - [ ] Dado el servicio local, cuando se ejecuta la suite, entonces se imprime Recall@1 con solapamiento ≥ 0,3 y latencia p50 medida por el cliente.
  - [ ] Con `--gate`, el comando sale con código distinto de 0 si no se cumple el umbral de la suite.
  - [ ] Con `--report`, se escribe una tabla en Markdown con una fila por variante.
- **Verificar:** `uv run pytest py/tests/evals/test_metrics_smoke.py && docker compose up -d --wait && uv run clipcite-eval run --suite smoke --target http://localhost:8787 --gate`
- **Fuera de alcance:** el resto de métricas y el validador (T-019), variantes (T-027).
- **Riesgo → mitigación:** medir latencia en el servidor y no en el cliente → el harness cronometra la petición completa y además guarda `usage.ms` para comparar.

### T-007 · Configurar la integración continua   size:S  risk:LOW
- **Implementa:** FR-25 · **Decisión:** ADR-0004
- **Depende de:** T-006
- **Leer primero:** docs/security-baseline.md#8-cadena-de-suministro · docs/testing-strategy.md#4-funciones-de-aptitud
- **Tocar solo:** .github/workflows/ci.yml, scripts/check_ci_pins.py, py/tests/scripts/test_check_ci_pins.py, package.json
- **No tocar:** api/src/**, py/clipcite/**, web/src/**
- **Hecho cuando:**
  - [ ] El flujo ejecuta, en este orden: instalación congelada, `pnpm check`, `pnpm test`, L3 con el servicio `db`, `uv run pip-audit`, `pnpm audit --audit-level=high`, `docker compose up -d --wait` y la suite `smoke` con `--gate`.
  - [ ] Toda acción usada está fijada por un SHA de 40 caracteres y el flujo declara permisos de solo lectura.
  - [ ] `scripts/check_ci_pins.py` sale con código distinto de 0 si algún `uses:` no lleva SHA; su prueba cubre un caso válido y uno inválido.
  - [ ] Un paso de escaneo de secretos falla ante una clave con formato conocido en el árbol.
- **Verificar:** `uv run python scripts/check_ci_pins.py .github/workflows && uv run pytest py/tests/scripts/test_check_ci_pins.py`
- **Fuera de alcance:** despliegue (T-008), compuerta de regresión de evaluación (T-029).
- **Riesgo → mitigación:** un flujo lento que se termina saltando → objetivo de 10 minutos; las pruebas `gpu` y las suites con claves no corren aquí.

### T-008 · Desplegar el esqueleto y programar la verificación diaria   size:M  risk:HIGH
- **Implementa:** FR-25 · **Decisión:** ADR-0002, ADR-0003
- **Depende de:** T-007
- **Leer primero:** docs/architecture.md#8-fallos-y-degradación · docs/open-questions.md (Q-4, Q-5)
- **Tocar solo:** .github/workflows/deploy.yml, .github/workflows/daily-smoke.yml, api/wrangler.jsonc, api/src/db.ts, docs/open-questions.md, docs/plan/README.md
- **No tocar:** py/clipcite/**, web/src/**, db/migrations/**
- **Hecho cuando:**
  - [ ] Un push a la rama principal aplica migraciones a la base alojada, despliega el Worker con los recursos estáticos de la web y ejecuta la suite `smoke` contra la URL pública.
  - [ ] La base alojada contiene solo el corpus `mini`.
  - [ ] Un flujo programado ejecuta cada día la suite `smoke` contra el demo y falla de forma visible si no pasa.
  - [ ] `docs/open-questions.md` registra cómo quedó resuelto el controlador de base (Q-4) y dónde viven las miniaturas (Q-5), con la latencia medida de la primera consulta con la base en reposo.
  - [ ] Ningún secreto aparece en el repositorio; todos viven en el almacén de secretos del despliegue.
- **Verificar:** `uv run clipcite-eval run --suite smoke --target "$CLIPCITE_DEMO_URL" --gate`
- **Fuera de alcance:** dominio propio, corpus público real.
- **Riesgo → mitigación:** el plan gratuito no admite la conexión a la base tal como funciona en local → es exactamente lo que este hito debe descubrir; si no hay camino gratuito, se abre una ADR antes de seguir.

---

## M1 — Supuesto más riesgoso: la alineación

### T-009 · Crear la etapa de transcripción con tiempos por palabra   size:M  risk:HIGH
- **Implementa:** FR-1, FR-5
- **Depende de:** T-003
- **Leer primero:** docs/architecture.md#canalización-de-indexación · docs/prd.md#13-índice-de-supuestos (A-7)
- **Tocar solo:** py/clipcite/ingest/__init__.py, py/clipcite/ingest/audio.py, py/clipcite/ingest/asr.py, py/clipcite/ingest/cache.py, py/clipcite/cli.py, py/tests/ingest/test_asr_normalize.py, py/tests/ingest/test_cache.py, py/tests/ingest/test_asr_gpu.py, py/tests/fixtures/asr/raw_segments.json, pyproject.toml, uv.lock
- **No tocar:** py/clipcite/align/**, py/clipcite/index/**, api/**
- **Interfaces:**
  - *Produce:* `Word {w: str, s: float, e: float, p: float}`, `Segment {s: float, e: float, text: str}`, `Transcript {lang: str, words: list[Word], segments: list[Segment]}`; `extract_audio(media: Path, out: Path) -> Path`; `transcribe(media: Path, lang: str = "es") -> Transcript`; `stage_cached(video_sha: str, stage: str, version: str, out: Path) -> bool`; subcomando `clipcite ingest asr <video> --corpus <slug>` que escribe `data/<corpus>/<video>/transcript.json`.
- **Hecho cuando:**
  - [ ] Dado el resultado crudo grabado en el fixture, cuando se normaliza, entonces las palabras están en orden, sin tiempos negativos, con `e >= s`, y ningún `e` supera la duración.
  - [ ] Ejecutar la etapa dos veces sobre el mismo video no vuelve a transcribir (la segunda ejecución termina en menos de 2 s y lo registra).
  - [ ] Cambiar la versión de la etapa invalida la caché.
  - [ ] La prueba `gpu` transcribe un clip de 60 s en español y obtiene al menos 80 palabras con tiempos; registra pico de VRAM y segundos de proceso.
  - [ ] El registro de la etapa no contiene texto transcrito.
- **Verificar:** `uv run pytest py/tests/ingest/test_asr_normalize.py py/tests/ingest/test_cache.py && uv run pytest -m gpu py/tests/ingest/test_asr_gpu.py`
- **Fuera de alcance:** separar hablantes, corregir términos, idiomas distintos del español.
- **Riesgo → mitigación:** tiempos de palabra desplazados en clases largas → se mide en T-015 contra 100 palabras verificadas; umbral p95 ≤ 2 s.

### T-010 · Detectar los cambios de diapositiva   size:M  risk:HIGH
- **Implementa:** FR-2 · **Decisión:** ADR-0001
- **Depende de:** T-003
- **Leer primero:** docs/adr/ADR-0001-momento-como-unidad.md
- **Tocar solo:** py/clipcite/align/__init__.py, py/clipcite/align/boundaries.py, py/clipcite/ingest/frames.py, py/tests/align/test_boundaries.py, py/tests/ingest/test_frames.py
- **No tocar:** py/clipcite/ingest/asr.py, py/clipcite/index/**
- **Interfaces:**
  - *Produce:* `sample_frames(media: Path, fps: float = 1.0, crop: tuple[int, int, int, int] | None = None) -> Iterator[tuple[float, Image]]`; `frame_distances(frames: Iterable[Image]) -> list[int]` (distancia de Hamming entre huellas perceptuales de 64 bits consecutivas); `detect_boundaries(distances: Sequence[int], fps: float, threshold: int = 12, min_hold_s: float = 2.0) -> list[float]`; `intervals_from_boundaries(boundaries: Sequence[float], duration_s: float) -> list[tuple[float, float]]`.
- **Hecho cuando:**
  - [ ] `detect_boundaries` e `intervals_from_boundaries` no hacen E/S (lo comprueba el contrato de importaciones).
  - [ ] Dada una secuencia de distancias con un salto sostenido 3 s, entonces hay una frontera en ese instante; dado un salto de 1 s (un parpadeo), entonces no hay frontera.
  - [ ] Propiedad: para cualquier secuencia, las fronteras son crecientes, están en `[0, duración]` y los intervalos resultantes cubren `[0, duración]` sin huecos ni solapes.
  - [ ] `sample_frames` sobre un video sintético de 10 s generado en la prueba devuelve 10 fotogramas con tiempos 0 a 9.
- **Verificar:** `uv run pytest py/tests/align/test_boundaries.py py/tests/ingest/test_frames.py`
- **Fuera de alcance:** fusionar diapositivas que reaparecen, detectar la región de pantalla compartida automáticamente (el recorte es un parámetro por corpus).
- **Riesgo → mitigación:** animaciones y cámaras superpuestas disparan falsas fronteras → umbral y permanencia ajustables por corpus; F1 medido en T-015.

### T-011 · Construir los momentos   size:M  risk:HIGH
- **Implementa:** FR-4 · **Decisión:** ADR-0001
- **Depende de:** T-009, T-010
- **Leer primero:** docs/adr/ADR-0001-momento-como-unidad.md · docs/prd.md (FR-4)
- **Tocar solo:** py/clipcite/align/moments.py, py/tests/align/test_moments.py
- **No tocar:** py/clipcite/align/boundaries.py, py/clipcite/ingest/**, py/clipcite/index/**
- **Interfaces:**
  - *Consume:* `Word`, `Segment`, `intervals_from_boundaries`.
  - *Produce:* `Moment {t_start_s: float, t_end_s: float, slide_idx: int | None, text: str}`; `build_moments(words: Sequence[Word], segments: Sequence[Segment], slide_intervals: Sequence[tuple[float, float]], max_s: float = 90.0, min_s: float = 15.0, target_s: float = 60.0) -> list[Moment]`; `fixed_windows(words: Sequence[Word], window_s: float = 60.0) -> list[Moment]` (para la línea base B0).
- **Hecho cuando:**
  - [ ] Propiedades, para entradas generadas: los momentos no se solapan; toda palabra pertenece a exactamente un momento; ningún momento dura más de `max_s`; ningún momento cruza una frontera de diapositiva, salvo los fusionados por durar menos de `min_s`, que conservan la diapositiva de mayor cobertura.
  - [ ] Dada una diapositiva en pantalla 200 s con frases que terminan en 58 s y 121 s, entonces se producen tres momentos cortados en esos fines de frase.
  - [ ] Dado un tramo sin habla, entonces no se crea un momento vacío.
  - [ ] Dada una lista de intervalos vacía (video sin pantalla compartida), entonces los momentos se cortan solo por duración y llevan `slide_idx = None`.
  - [ ] La función no hace E/S.
- **Verificar:** `uv run pytest py/tests/align/test_moments.py`
- **Fuera de alcance:** encabezado de contexto (T-012), troceo por tema.
- **Riesgo → mitigación:** reglas de fusión que rompen la partición → las pruebas de propiedades se escriben antes que la función.

### T-012 · Extraer el texto y el fotograma clave de cada diapositiva   size:M  risk:MED
- **Implementa:** FR-2, FR-3
- **Depende de:** T-010, T-011
- **Leer primero:** docs/architecture.md#6-recuperación-y-respuesta
- **Tocar solo:** py/clipcite/ingest/slides.py, py/clipcite/ingest/ocr.py, py/clipcite/ingest/bundle_writer.py, py/clipcite/cli.py, py/tests/ingest/test_slides.py, py/tests/ingest/test_ocr.py, py/tests/ingest/test_bundle_writer.py, pyproject.toml, uv.lock
- **No tocar:** py/clipcite/align/**, py/clipcite/index/load.py
- **Interfaces:**
  - *Consume:* `sample_frames`, `detect_boundaries`, `build_moments`, `read_bundle`.
  - *Produce:* `pick_keyframe(frames: Sequence[tuple[float, Image]]) -> tuple[float, Image]` (el fotograma medio del intervalo); `ocr_slide(image: Image, lang: str = "spa") -> str`; `context_header(course_title: str, video_title: str, slide_text: str) -> str`; `write_bundle(out: Path, video: VideoMeta, slides: list[SlideOut], moments: list[Moment]) -> None`; subcomando `clipcite ingest all <video> --corpus <slug>` que encadena audio, transcripción, fotogramas, fronteras, OCR, momentos y escribe el paquete.
- **Hecho cuando:**
  - [ ] Dada una imagen generada con el texto "Búsqueda binaria: O(log n)", entonces `ocr_slide` devuelve una cadena que contiene "binaria".
  - [ ] Los fotogramas clave se guardan en WebP con lado mayor de 1.280 px.
  - [ ] `context_header` es determinista y usa solo la primera línea no vacía del texto de la diapositiva, recortada a 120 caracteres.
  - [ ] El paquete escrito pasa `read_bundle` y se carga con `clipcite index load`.
  - [ ] `clipcite ingest all` repetido sobre el mismo video no repite ninguna etapa.
- **Verificar:** `uv run pytest py/tests/ingest/test_slides.py py/tests/ingest/test_ocr.py py/tests/ingest/test_bundle_writer.py`
- **Fuera de alcance:** OCR con modelos de visión, descripción de diagramas.
- **Riesgo → mitigación:** OCR pobre en código y fórmulas → tasa de error medida sobre 30 diapositivas; si explica fallos del brazo de texto, se anota como candidato de mejora, no se cambia aquí.

### T-013 · Crear el manifiesto del corpus público y la compuerta de licencias   size:M  risk:HIGH
- **Implementa:** FR-6 · **Decisión:** ADR-0004
- **Depende de:** T-003
- **Leer primero:** docs/adr/ADR-0004-frontera-corpus-publico-privado.md · docs/open-questions.md (Q-1, Q-3)
- **Tocar solo:** corpora/public/manifest.yaml, corpora/README.md, py/clipcite/corpus/__init__.py, py/clipcite/corpus/manifest.py, py/clipcite/cli.py, py/tests/corpus/test_manifest.py, docs/open-questions.md
- **No tocar:** py/clipcite/ingest/**, api/**, data/**
- **Interfaces:**
  - *Produce:* entrada de manifiesto `{slug, course, title, source_url, license, attribution, license_evidence, checked_on, duration_s}`; `ALLOWED_LICENSES = {"CC-BY-4.0", "CC-BY-3.0", "CC0-1.0", "PD"}`; `check_manifest(path: Path) -> list[Problem]`; subcomando `clipcite corpus check <ruta>`.
- **Hecho cuando:**
  - [ ] Dada una entrada sin `license`, con una licencia fuera de la lista, sin `source_url`, sin `attribution`, sin `license_evidence` o con `checked_on` de hace más de 180 días, entonces `clipcite corpus check` sale con código distinto de 0 y nombra el video y el campo.
  - [ ] `corpora/public/manifest.yaml` contiene al menos 3 clases en español que pasan la compuerta, de un mismo curso.
  - [ ] `corpora/README.md` explica cómo se verificó la licencia de cada fuente y cómo pedir la retirada de un video.
  - [ ] Q-1 y Q-3 quedan actualizadas en `docs/open-questions.md` con la fuente elegida y cómo se obtiene el archivo.
- **Verificar:** `uv run pytest py/tests/corpus/test_manifest.py && uv run clipcite corpus check corpora/public/manifest.yaml`
- **Fuera de alcance:** descargar los videos de forma automática; completar las 15 clases (T-020).
- **Riesgo → mitigación:** no hay fuente en español con licencia clara → tope de dos sesiones de búsqueda; después, reserva de la ADR-0004 (clases en inglés) y se anota en el README.

### T-014 · Crear la herramienta de etiquetado   size:M  risk:LOW   `[P]`
- **Implementa:** FR-22
- **Depende de:** T-005
- **Leer primero:** docs/evaluation-plan.md#35-método-de-etiquetado · docs/evaluation-plan.md#34-formato
- **Tocar solo:** web/src/label/LabelPage.tsx, web/src/label/exportJsonl.ts, web/src/label/exportJsonl.test.ts, web/src/App.tsx, web/src/i18n/es.ts
- **No tocar:** api/**, py/**, web/src/components/**
- **Interfaces:**
  - *Produce:* ruta `/label` disponible solo cuando la variable de construcción `VITE_ENABLE_LABEL` es `1`; `toJsonl(items: LabelItem[]) -> string` con el formato del plan de evaluación.
- **Hecho cuando:**
  - [ ] Reproduce un archivo de video local elegido por el usuario, sin subirlo a ningún sitio.
  - [ ] Una tecla marca el inicio y otra el fin del tramo; se pueden añadir varios tramos; se elige tipo de pregunta y nivel de paráfrasis; se escribe el índice de diapositiva.
  - [ ] "Exportar" descarga un archivo con una línea JSON por pregunta que `clipcite-eval validate` acepta.
  - [ ] En una construcción sin la variable, la ruta no existe en el paquete.
- **Verificar:** `pnpm --filter web test src/label/exportJsonl.test.ts && pnpm --filter web build`
- **Fuera de alcance:** guardar en servidor, mostrar resultados del buscador mientras se etiqueta (prohibido por método).
- **Riesgo → mitigación:** un video privado enviado por error a un servidor → la página no hace ninguna petición de red; la prueba de construcción comprueba que el módulo no importa `web/src/api.ts`.

### T-015 · Ejecutar el piloto de alineación y escribir el veredicto   size:L  risk:HIGH   `datos`
- **Implementa:** FR-1, FR-2, FR-4, FR-22 · **Decisión:** ADR-0001
- **Depende de:** T-006, T-011, T-012, T-013, T-014
- **Leer primero:** docs/evaluation-plan.md#6-experimentos (E1) · docs/prd.md#7-dependencias-y-riesgos (R-2)
- **Tocar solo:** evals/golden/pilot.jsonl, evals/golden/boundaries/*.json, evals/golden/word-times.json, evals/suites.yaml, py/clipcite/evals/alignment.py, py/tests/evals/test_alignment.py, docs/eval/piloto.md, docs/prd.md
- **No tocar:** py/clipcite/align/**, api/**
- **Interfaces:**
  - *Produce:* `boundary_f1(pred: Sequence[float], gold: Sequence[float], tol_s: float = 2.0) -> tuple[float, float, float]` (precisión, exhaustividad, F1); `word_time_drift(pred: Sequence[Word], gold: Sequence[tuple[str, float]]) -> tuple[float, float]` (mediana, p95); subcomando `clipcite-eval alignment --boundaries <dir> --word-times <archivo>`; subcomando `clipcite-eval run-local --suite pilot --pipeline lexical-fixed60,lexical-moments` que ejecuta ambas variantes léxicas directamente contra el PostgreSQL local.
- **Hecho cuando:**
  - [ ] Las 3 clases del manifiesto están indexadas en local y sus fronteras de diapositiva etiquetadas a mano.
  - [ ] `evals/golden/pilot.jsonl` tiene 30 preguntas válidas redactadas viendo las clases.
  - [ ] `docs/eval/piloto.md` reporta F1 de fronteras, deriva de tiempos de palabra (mediana y p95), Recall@5 de `lexical-fixed60` y de `lexical-moments`, y el veredicto frente a los umbrales de E1 escritos antes de medir.
  - [ ] El autor cronometró 10 búsquedas manuales y 10 con el sistema; el resultado sustituye al supuesto A-1 en `docs/prd.md`.
  - [ ] Si el veredicto es "no pasa", `docs/eval/piloto.md` nombra qué umbral falló y la decisión tomada.
- **Verificar:** `uv run pytest py/tests/evals/test_alignment.py && uv run clipcite-eval validate evals/golden/pilot.jsonl --min-count 30 && uv run clipcite-eval alignment --boundaries evals/golden/boundaries --word-times evals/golden/word-times.json && uv run clipcite-eval run-local --suite pilot --pipeline lexical-fixed60,lexical-moments --report docs/eval/piloto.md`
- **Fuera de alcance:** pata densa, ajuste fino del umbral más allá de un barrido de cinco valores.
- **Riesgo → mitigación:** ajustar el umbral de fronteras contra las mismas 3 clases con que se mide → una clase para ajustar, dos para medir.

---

## M2 — Fundaciones

### T-016 · Imponer la frontera del corpus privado   size:M  risk:HIGH
- **Implementa:** FR-7 · **Decisión:** ADR-0004
- **Depende de:** T-013
- **Leer primero:** docs/adr/ADR-0004-frontera-corpus-publico-privado.md · docs/security-baseline.md#3-registro-de-amenazas (TH-1 a TH-3)
- **Tocar solo:** py/clipcite/providers/__init__.py, py/clipcite/providers/registry.py, py/clipcite/providers/base.py, py/clipcite/corpus/visibility.py, py/clipcite/index/export.py, py/clipcite/cli.py, py/tests/providers/test_registry.py, py/tests/index/test_export_guard.py, py/tests/scripts/test_check_no_media.py, scripts/check_no_media.py, .pre-commit-config.yaml
- **No tocar:** api/**, corpora/public/**
- **Interfaces:**
  - *Produce:* protocolos `Embedder.embed(texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]`, `Reranker.rerank(query: str, docs: list[str]) -> list[float]`, `Generator.generate(system: str, user: str, max_tokens: int) -> GenResult`; atributo `hosted: bool` en cada adaptador; `corpus_visibility(dsn: str, slug: str) -> Literal["public", "private"]`; `get_embedder(name: str, visibility: str) -> Embedder`, `get_reranker(...)`, `get_generator(...)` que lanzan `PrivateCorpusError` si `visibility == "private"` y el adaptador es `hosted`; `export_corpus(dsn: str, slug: str, out: Path) -> None` que lanza `PrivateCorpusError` para corpus privados.
- **Hecho cuando:**
  - [ ] Dado un corpus privado, cuando se pide un adaptador alojado, entonces se lanza `PrivateCorpusError` y el transporte de red sustituido registra cero llamadas.
  - [ ] Dado un corpus privado, cuando se ejecuta `clipcite export`, entonces el comando sale con código distinto de 0 y no crea el archivo.
  - [ ] `scripts/check_no_media.py` falla ante un árbol de prueba con un `.mp4`, un `transcript.json` fuera de fixtures y cualquier archivo bajo `data/` o `evals/golden/private/`.
  - [ ] El mismo script corre como gancho antes de cada commit.
- **Verificar:** `uv run pytest py/tests/providers/test_registry.py py/tests/scripts/test_check_no_media.py && uv run pytest -m integration py/tests/index/test_export_guard.py && uv run python scripts/check_no_media.py`
- **Fuera de alcance:** adaptadores concretos (T-017, T-022, T-023), cifrado del disco local.
- **Riesgo → mitigación:** un adaptador nuevo que olvida declarar `hosted` → el atributo no tiene valor por defecto; una prueba recorre todos los adaptadores registrados y exige que lo declaren.

### T-017 · Calcular embeddings de texto detrás de `Embedder`   size:M  risk:MED
- **Implementa:** FR-8 · **Decisión:** ADR-0002, ADR-0003
- **Depende de:** T-016
- **Leer primero:** docs/architecture.md#9-costo · docs/evaluation-plan.md#6-experimentos (E3)
- **Tocar solo:** db/migrations/0002_moment_embedding.sql, py/clipcite/providers/workers_ai.py, py/clipcite/providers/local_st.py, py/clipcite/providers/fake.py, py/clipcite/providers/models.toml, py/clipcite/index/embed.py, py/clipcite/cli.py, py/tests/providers/test_fake.py, py/tests/index/test_embed.py, py/tests/providers/test_embedder_live.py, pyproject.toml, uv.lock
- **No tocar:** py/clipcite/providers/registry.py, api/**
- **Interfaces:**
  - *Consume:* `Embedder`, `get_embedder`.
  - *Produce:* columnas `moment.embedding halfvec(1024)` y `moment.embedding_model text`; adaptadores `workers_ai` (`hosted = True`), `local_st` (`hosted = False`) y `fake` (`hosted = False`, vector derivado de una huella del texto, determinista); `embed_corpus(dsn: str, slug: str, embedder_name: str, batch: int = 64) -> int`; subcomando `clipcite index embed --corpus <slug> --embedder <nombre>`; `models.toml` con identificador exacto, dimensión, licencia y fecha de verificación de cada modelo.
- **Hecho cuando:**
  - [x] Dado el corpus `mini` y el adaptador `fake`, cuando se embebe, entonces todos los momentos tienen vector de 1.024 dimensiones y `embedding_model` relleno.
  - [x] Repetir el comando no vuelve a embeber momentos cuyo modelo coincide.
  - [x] Un corpus privado con `--embedder workers_ai` falla con `PrivateCorpusError`.
  - [ ] La prueba marcada `live` embebe 20 frases en español con el adaptador alojado y con el local y registra la similitud coseno media entre ambos; el valor se anota en `models.toml`. No es una compuerta: la regla es que índice y consultas de un corpus usan el mismo adaptador.
- **Verificar:** `uv run pytest py/tests/providers/test_fake.py && docker compose up -d --wait db && uv run clipcite db migrate && uv run pytest -m integration py/tests/index/test_embed.py`
- **Fuera de alcance:** comparación de modelos (T-027), embeddings de imagen (T-032).
- **Riesgo → mitigación:** el modelo alojado y el local con el mismo nombre no producen el mismo espacio → se mide; el diseño no depende de que coincidan.

### T-018 · Crear la función SQL `search_moments`   size:M  risk:MED
- **Implementa:** FR-8, FR-14 · **Decisión:** ADR-0002
- **Depende de:** T-017
- **Leer primero:** docs/architecture.md#6-recuperación-y-respuesta · docs/adr/ADR-0002-postgres-pgvector-sql-hibrido.md
- **Tocar solo:** db/migrations/0003_search_moments.sql, py/tests/db/test_search_moments.py, py/tests/fixtures/search/** 
- **No tocar:** api/**, py/clipcite/**
- **Interfaces:**
  - *Produce:* `search_moments(p_corpus text, p_query text, p_qvec halfvec(1024), p_k int, p_use_lexical boolean, p_use_dense boolean, p_use_slide_text boolean, p_video_id bigint default null) returns table(moment_id bigint, rrf_score double precision, lex_rank int, dense_rank int, slide_rank int)`. Fusión por rangos recíprocos con constante 60 y 50 candidatos por pata. `p_use_slide_text` se acepta y no hace nada hasta T-031.
- **Hecho cuando:**
  - [x] Dado un fixture de 12 momentos con vectores escritos a mano, con solo la pata léxica el orden es el esperado; con solo la densa, también; con ambas, el momento que es segundo en las dos patas queda por delante del que es primero en una y ausente en la otra.
  - [x] Con `p_video_id`, solo devuelve momentos de ese video; con un corpus distinto, ninguno.
  - [x] Con las dos patas desactivadas devuelve cero filas, no un error.
  - [x] `p_qvec` nulo con la pata densa activa equivale a desactivarla.
  - [x] La consulta léxica se construye con `websearch_to_tsquery('spanish', p_query)`, sin concatenar texto. Sustituido después por `db/migrations/0004_lexical_any_term.sql`: los lexemas de `to_tsvector('spanish', p_query)` unidos con OR, también sin concatenar texto en SQL (fila de T-018, 2026-12-21, en `docs/open-questions.md`).
- **Verificar:** `docker compose up -d --wait db && uv run clipcite db migrate && uv run pytest -m integration py/tests/db/test_search_moments.py`
- **Fuera de alcance:** índice vectorial aproximado, pata de imagen.
- **Riesgo → mitigación:** empates en la fusión que hacen el orden inestable → desempate explícito por `moment_id`; la prueba ejecuta la consulta dos veces y compara.

### T-019 · Completar las métricas y el validador del conjunto dorado   size:M  risk:HIGH
- **Implementa:** FR-22
- **Depende de:** T-006
- **Leer primero:** docs/evaluation-plan.md#4-métricas · docs/evaluation-plan.md#35-método-de-etiquetado
- **Tocar solo:** py/clipcite/evals/metrics.py, py/clipcite/evals/golden.py, py/clipcite/evals/bootstrap.py, py/clipcite/evals/cli.py, py/tests/evals/test_metrics.py, py/tests/evals/test_golden.py, py/tests/evals/test_bootstrap.py
- **No tocar:** py/clipcite/evals/client.py, api/**, evals/golden/**
- **Interfaces:**
  - *Consume:* `tiou`.
  - *Produce:* `is_hit(span: tuple[float, float], gold_spans: Sequence[tuple[float, float]], threshold: float = 0.3) -> bool`; `recall_at_k(hits: Sequence[Sequence[bool]], k: int) -> float`; `mrr(hits) -> float`; `ndcg_at_k(hits, k: int = 10) -> float`; `slide_hit_at_k(pred_slides: Sequence[Sequence[int | None]], gold_slides: Sequence[int | None], k: int) -> float`; `citation_time_correct(cite_start_s: float, gold_spans, lead_s: float = 10.0) -> bool`; `paired_bootstrap_ci(a: Sequence[float], b: Sequence[float], n: int = 1000, seed: int = 7) -> tuple[float, float, float]`; `load_golden(path: Path) -> list[GoldenItem]`; `check_splits(items, lock_path: Path) -> None`; subcomando `clipcite-eval validate <archivo> [--min-count N]`; subcomando `clipcite-eval freeze-splits <archivo>` que escribe `evals/golden/SPLITS.lock`.
- **Hecho cuando:**
  - [ ] Propiedades: `tiou` es simétrico y está en `[0, 1]`; `recall_at_k` no decrece con `k`; un ordenamiento con el acierto en primer lugar da `mrr = 1` y `ndcg_at_k = 1`.
  - [ ] Casos de frontera de `is_hit` en 0,29, 0,30 y 0,31, y de `citation_time_correct` en 10,1 s, 10,0 s y 9,9 s antes del tramo.
  - [ ] `validate` rechaza: tramo fuera de la duración del video, `gold_spans` no vacío en una pregunta `sin_respuesta`, tipo desconocido, identificador repetido, partición que difiere de `SPLITS.lock`, preguntas de una misma clase en particiones distintas.
  - [ ] La cobertura de ramas de `metrics.py` es de al menos 90 % y la ejecución de pruebas de mutación sobre ese archivo no deja mutantes vivos en las comparaciones de umbral.
- **Verificar:** `uv run pytest py/tests/evals --cov=clipcite.evals.metrics --cov-branch --cov-fail-under=90 && uv run mutmut run --paths-to-mutate py/clipcite/evals/metrics.py`
- **Fuera de alcance:** jueces (T-028), variantes (T-027).
- **Riesgo → mitigación:** un error en una métrica falsea toda la tabla → desarrollo guiado por pruebas, propiedades y mutación; es el único módulo con ese nivel de exigencia junto a la alineación.

### T-020 · Etiquetar el conjunto dorado público v1   size:L  risk:HIGH   `datos`
- **Implementa:** FR-6, FR-22 · **Decisión:** ADR-0004
- **Depende de:** T-015, T-019
- **Leer primero:** docs/evaluation-plan.md#33-composición-del-conjunto-dorado-público · docs/evaluation-plan.md#35-método-de-etiquetado
- **Tocar solo:** corpora/public/manifest.yaml, evals/golden/public-v1.jsonl, evals/golden/SPLITS.lock, evals/golden/ocr/*.txt, evals/suites.yaml, evals/golden/README.md
- **No tocar:** py/**, api/**, web/**, evals/golden/pilot.jsonl
- **Hecho cuando:**
  - [ ] El manifiesto tiene al menos 15 clases de 2 cursos, entre 20 y 25 horas, todas con la compuerta en verde, e indexadas en local.
  - [ ] `evals/golden/public-v1.jsonl` tiene 100 preguntas con la proporción de tipos del plan (±3 por tipo) y al menos 50 con `paraphrase_level: parafrasis`.
  - [ ] La partición es por clase, 40 de desarrollo y 60 de prueba (±5), congelada en `SPLITS.lock` antes de ejecutar ninguna variante sobre estas clases.
  - [ ] 30 diapositivas están transcritas a mano en `evals/golden/ocr/`.
  - [ ] `evals/golden/README.md` documenta el método, la limitación de un solo anotador y la fecha de reetiquetado a ciegas de 20 preguntas.
  - [ ] Ninguna pregunta copia una frase de la transcripción (revisión manual declarada en el README).
- **Verificar:** `uv run clipcite corpus check corpora/public/manifest.yaml && uv run clipcite-eval validate evals/golden/public-v1.jsonl --min-count 100`
- **Fuera de alcance:** conjunto dorado privado (tras M4, condicionado a Q-2).
- **Riesgo → mitigación:** el etiquetado se alarga y bloquea todo → tope de tres sesiones; si no llega a 100, se congela con las que haya (mínimo 70) y se anota el efecto en los intervalos de confianza.

---

## M3 — US-1: respuesta citada en el demo público

### T-021 · Hacer configurable la variante en la ruta de consulta   size:M  risk:MED
- **Implementa:** FR-8, FR-14 · **Decisión:** ADR-0002, ADR-0003
- **Depende de:** T-018
- **Leer primero:** docs/architecture.md#6-recuperación-y-respuesta · docs/security-baseline.md#3-registro-de-amenazas (TH-10)
- **Tocar solo:** api/openapi.yaml, api/src/routes/ask.ts, api/src/retrieval/pipeline.ts, api/src/retrieval/search.ts, api/src/providers/embedder.ts, api/src/providers/workersAi.ts, api/src/providers/fake.ts, api/src/providers/models.ts, api/src/evalToken.ts, api/test/pipeline.test.ts, api/test/evalToken.test.ts, api/test/integration/ask.int.test.ts
- **No tocar:** db/migrations/**, py/**, web/**
- **Interfaces:**
  - *Consume:* función SQL `search_moments`.
  - *Produce:* `Pipeline {lexical: boolean, dense: boolean, slideText: boolean, rerank: boolean, graph: boolean, generate: boolean, generator?: string}`; `SERVED_PIPELINE: Pipeline`; `parsePipeline(input: unknown): Pipeline`; `embedQuery(text: string): Promise<number[]>`; `retrieve(db, question: string, pipeline: Pipeline, scope: {corpus: string, videoId?: number}): Promise<MomentHit[]>`; `hasEvalToken(req: Request, env: Env): boolean`; campo opcional `pipeline` en el cuerpo de `POST /v1/ask`; campo `stages` en la respuesta cuando hay credencial de evaluación.
- **Hecho cuando:**
  - [ ] Dada una petición sin `X-Eval-Token`, cuando incluye `pipeline`, entonces se usa `SERVED_PIPELINE` y la respuesta no contiene `stages`.
  - [ ] Dada una petición con credencial válida y `pipeline.dense = false`, entonces no se llama al embebedor.
  - [ ] La credencial se compara en tiempo constante y una inválida devuelve 401 `UNAUTHORIZED`.
  - [ ] Si el embebedor tarda más de 3 s o falla, la búsqueda continúa solo con la pata léxica y `degraded` es `true`.
  - [ ] Solo los archivos bajo `api/src/providers/` contienen nombres de proveedor o identificadores de modelo (regla de lint añadida en esta tarea).
- **Verificar:** `pnpm --filter api test && docker compose up -d --wait db && pnpm --filter api test:integration && pnpm check`
- **Fuera de alcance:** reordenamiento (T-022), generación (T-023), cuota (T-024).
- **Riesgo → mitigación:** la variante de evaluación se desvía de la servida → `SERVED_PIPELINE` es el valor por defecto de `parsePipeline`; la paridad se comprueba en T-029.

### T-022 · Añadir la etapa de reordenamiento   size:S  risk:MED
- **Implementa:** FR-10 · **Decisión:** ADR-0003
- **Depende de:** T-021
- **Leer primero:** docs/evaluation-plan.md#6-experimentos (E5)
- **Tocar solo:** api/src/retrieval/rerank.ts, api/src/providers/reranker.ts, api/src/providers/workersAi.ts, api/src/providers/fake.ts, api/src/providers/models.ts, api/src/retrieval/search.ts, api/test/rerank.test.ts, py/clipcite/providers/workers_ai.py, py/clipcite/providers/local_rerank.py, py/tests/providers/test_rerank_fake.py
- **No tocar:** api/src/routes/**, db/migrations/**
- **Interfaces:**
  - *Consume:* `retrieve`, `Pipeline.rerank`.
  - *Produce:* `rerank(question: string, hits: MomentHit[], topIn: number = 30, topOut: number = 8): Promise<MomentHit[]>`; cada `MomentHit` gana `rerank_score?: number`; adaptador local de reordenamiento en Python con `hosted = False`.
- **Hecho cuando:**
  - [ ] Dado un reordenador sustituido que invierte el orden, entonces la salida tiene 8 elementos en orden inverso al de entrada.
  - [ ] Con `pipeline.rerank = false` no hay llamada al reordenador y se devuelven los 8 primeros de la fusión.
  - [ ] Si el reordenador tarda más de 3 s o falla, se devuelven los 8 primeros de la fusión y la etapa queda marcada como omitida en `stages`.
  - [ ] Con menos de 30 candidatos se reordenan los que haya.
- **Verificar:** `pnpm --filter api test api/test/rerank.test.ts && uv run pytest py/tests/providers/test_rerank_fake.py`
- **Fuera de alcance:** decidir si `SERVED_PIPELINE` lo activa: lo decide E5 en T-027.
- **Riesgo → mitigación:** el reordenador alojado puede no servir en español → queda desactivado en `SERVED_PIPELINE` hasta que E5 lo justifique.

### T-023 · Generar la respuesta con citas, validador y abstención   size:L  risk:HIGH
- **Implementa:** FR-11, FR-12 · **Decisión:** ADR-0003
- **Depende de:** T-022
- **Leer primero:** docs/architecture.md#6-recuperación-y-respuesta · docs/security-baseline.md#4-casos-de-abuso (AB-2, AB-4) · docs/security-baseline.md#7-funciones-con-modelos-de-lenguaje
- **Tocar solo:** api/prompts/answer.v1.md, api/src/answer/answer.ts, api/src/answer/citations.ts, api/src/answer/abstain.ts, api/src/answer/extractive.ts, api/src/providers/generator.ts, api/src/providers/workersAi.ts, api/src/providers/gemini.ts, api/src/providers/fake.ts, api/src/providers/models.ts, api/src/routes/ask.ts, api/openapi.yaml, api/test/citations.test.ts, api/test/abstain.test.ts, api/test/answer.test.ts
- **No tocar:** api/src/retrieval/**, db/migrations/**, web/**
- **Interfaces:**
  - *Consume:* `MomentHit` con `rerank_score`.
  - *Produce:* `GenResult {text: string, tokensIn: number, tokensOut: number, model: string}`; `generate(system: string, user: string, maxTokens: number): Promise<GenResult>`; `validateCitations(text: string, hitCount: number): {ok: boolean, used: number[], problems: string[]}`; `shouldAbstain(hits: MomentHit[], threshold: number): boolean`; `extractiveAnswer(hits: MomentHit[]): AnswerResult`; `answer(question: string, hits: MomentHit[], opts: {allowGeneration: boolean}): Promise<AnswerResult>` con `AnswerResult {answer: string | null, citations: Citation[], abstained: boolean, degraded: boolean, gen?: GenResult}`.
- **Hecho cuando:**
  - [ ] Tabla de casos de `validateCitations`: marca `[9]` con 8 momentos → inválida; oración sin marca → inválida; marcas `[1][1]` → válida, usada una vez; texto con `<script>` → se conserva como texto y no afecta la validación; texto vacío → inválida.
  - [ ] Dada una salida del generador con una cita inválida, entonces `answer` devuelve el modo extractivo con `degraded: true`.
  - [ ] Dado que la mejor puntuación queda bajo el umbral, o que el generador devuelve `NO_EVIDENCE`, entonces `abstained` es `true`, `answer` es el mensaje fijo y `moments` trae los más cercanos.
  - [ ] Las citas de la respuesta se construyen en el servidor a partir de `used`, no del texto del modelo.
  - [ ] El prompt recibe los momentos como bloque de datos delimitado y numerado, no contiene secretos, y limita la salida a 300 tokens.
  - [ ] Si el generador tarda más de 12 s, se hace un reintento solo ante error de red y después modo extractivo.
  - [ ] La cobertura de ramas de `citations.ts` y `abstain.ts` es de al menos 90 %.
- **Verificar:** `pnpm --filter api test api/test/citations.test.ts api/test/abstain.test.ts api/test/answer.test.ts -- --coverage`
- **Fuera de alcance:** elegir el generador (E6, en T-027), respuesta en flujo, pasar la imagen de la diapositiva al generador.
- **Riesgo → mitigación:** el generador cita bien pero afirma de más → eso no lo ve el validador; lo mide el juez de fidelidad (T-028).

### T-024 · Registrar costo y latencia, y aplicar cuota y tope diario   size:M  risk:HIGH
- **Implementa:** FR-23, FR-24
- **Depende de:** T-023
- **Leer primero:** docs/architecture.md#9-costo · docs/security-baseline.md#4-casos-de-abuso (AB-1)
- **Tocar solo:** db/migrations/0005_ops.sql, api/src/budget/pricing.ts, api/src/budget/quota.ts, api/src/budget/budget.ts, api/src/budget/trace.ts, api/src/routes/ask.ts, api/openapi.yaml, api/test/pricing.test.ts, api/test/integration/budget.int.test.ts, scripts/check_pricing_age.py
- **No tocar:** api/src/answer/**, api/src/retrieval/**, web/**
- **Interfaces:**
  - *Produce:* tablas `query_trace`, `usage_daily`, `rate_bucket`; `PRICES: Record<string, {inPerM: number, outPerM: number, checkedOn: string, source: string}>`; `costUsd(model: string, tokensIn: number, tokensOut: number): number`; `checkQuota(db, ipHash: string): Promise<{allowed: boolean, retryAfterS: number}>` (20 por día); `checkBudget(db): Promise<{allowGeneration: boolean}>` (300 respuestas redactadas o 0,50 USD por día); `recordTrace(db, trace: Trace): Promise<void>`; `ipHash(ip: string, day: string, salt: string): string`.
- **Hecho cuando:**
  - [ ] Dado que un visitante hizo 20 preguntas hoy, cuando hace la 21, entonces recibe 429 `RATE_LIMITED` con `Retry-After` y no hay llamada a ningún proveedor.
  - [ ] Dado que el gasto del día alcanzó el tope, cuando alguien pregunta, entonces la respuesta llega en modo extractivo con `degraded: true` y el generador sustituido registra cero llamadas.
  - [ ] Al cambiar el día en UTC, cuota y tope se reinician.
  - [ ] Cada consulta escribe una fila en `query_trace` con milisegundos por etapa, tokens, costo, variante, `degraded` y `abstained`.
  - [ ] Las peticiones con credencial de evaluación no consumen cuota por visitante pero sí cuentan en el tope diario.
  - [ ] `rate_bucket` guarda solo la huella con sal del día, nunca la IP.
  - [ ] `scripts/check_pricing_age.py` falla si una entrada de `PRICES` tiene más de 60 días.
- **Verificar:** `pnpm --filter api test api/test/pricing.test.ts && docker compose up -d --wait db && uv run clipcite db migrate && pnpm --filter api test:integration && uv run python scripts/check_pricing_age.py`
- **Fuera de alcance:** purga de estas tablas (T-042), desafío antiautomatización.
- **Riesgo → mitigación:** dos peticiones simultáneas superan el tope → el incremento y la comprobación son una sola sentencia SQL; la prueba lanza 10 peticiones en paralelo con el tope a 5.

### T-025 · Completar la web: respuesta con citas, filtros y estados   size:M  risk:LOW
- **Implementa:** FR-13, FR-14
- **Depende de:** T-024
- **Leer primero:** docs/prd.md#casos-límite · docs/security-baseline.md#reglas-operativas · docs/testing-strategy.md#7-accesibilidad-e-idioma
- **Tocar solo:** web/src/App.tsx, web/src/api.ts, web/src/components/AnswerView.tsx, web/src/components/CitationCard.tsx, web/src/components/Player.tsx, web/src/components/ScopeFilter.tsx, web/src/components/PrivacyNotice.tsx, web/src/components/Attribution.tsx, web/src/i18n/es.ts, web/src/styles.css, web/src/components/AnswerView.test.tsx, web/e2e/ask.spec.ts
- **No tocar:** api/**, py/**, web/src/label/**
- **Hecho cuando:**
  - [ ] La respuesta muestra cada oración con sus marcas de cita como enlaces; al pulsar una, el reproductor incrustado del origen salta a `t_start_s`.
  - [ ] Los estados `abstained`, `degraded` y `RATE_LIMITED` tienen cada uno su mensaje propio; la prueba de componente cubre los tres.
  - [ ] Se puede restringir la búsqueda a un curso o a una clase.
  - [ ] Cada cita muestra licencia y atribución del video.
  - [ ] El aviso de privacidad dice qué se guarda, cuánto tiempo y que la pregunta se envía a un proveedor de inferencia.
  - [ ] La revisión automática de accesibilidad de la página no reporta infracciones; todo es operable por teclado.
- **Verificar:** `pnpm --filter web test && docker compose up -d --wait && pnpm --filter web test:e2e`
- **Fuera de alcance:** página de conceptos (T-036), quizzes (T-038), respuesta en flujo.
- **Riesgo → mitigación:** el reproductor externo cambia su interfaz de incrustación → el salto se hace recargando el marco con el parámetro de inicio, sin depender de una API de control.

### T-026 · Publicar el volcado del corpus público y el arranque con un comando   size:M  risk:MED
- **Implementa:** FR-25, FR-7 · **Decisión:** ADR-0004
- **Depende de:** T-020, T-025
- **Leer primero:** docs/adr/ADR-0004-frontera-corpus-publico-privado.md · docs/security-baseline.md#3-registro-de-amenazas (TH-3, TH-18)
- **Tocar solo:** py/clipcite/index/export.py, py/clipcite/index/thumbs.py, py/clipcite/cli.py, py/tests/index/test_export.py, docker-compose.yml, scripts/fetch_seed.py, evals/suites.yaml, evals/golden/smoke-public.jsonl, .github/workflows/deploy.yml, README.md
- **No tocar:** api/src/**, db/migrations/**
- **Interfaces:**
  - *Consume:* `export_corpus`, `check_manifest`.
  - *Produce:* `clipcite export --corpus public --out seed/public.sql.gz` (volcado de las tablas del índice de ese corpus, con vectores); `upload_thumbs(manifest: Path, keyframes_dir: Path) -> int` que sube solo miniaturas de videos presentes en el manifiesto; servicio `seed` en compose que descarga el volcado publicado como artefacto de una versión y lo carga; suite `smoke-public` con 5 preguntas del conjunto de desarrollo.
- **Hecho cuando:**
  - [ ] Dado un clon limpio sin claves, cuando se ejecuta `docker compose up -d --wait`, entonces el corpus público queda cargado y la suite `smoke-public` pasa con la variante léxica en modo extractivo.
  - [ ] El volcado no contiene filas de ningún corpus privado ni de las tablas de estudiantes o rastros (prueba sobre una base con ambos corpus).
  - [ ] La subida de miniaturas rechaza un fotograma cuyo video no está en el manifiesto.
  - [ ] El despliegue carga el corpus público en la base alojada.
  - [ ] El README muestra el comando único de arranque.
- **Verificar:** `uv run pytest -m integration py/tests/index/test_export.py && docker compose down -v && docker compose up -d --wait && uv run clipcite-eval run --suite smoke-public --target http://localhost:8787 --gate`
- **Fuera de alcance:** embeddings de consulta sin claves (sin claves la búsqueda es solo léxica y lo dice la interfaz).
- **Riesgo → mitigación:** el volcado supera el tamaño razonable de un artefacto → vectores de media precisión y miniaturas fuera del volcado; se mide y se anota.

---

## M4 — US-3: tabla de resultados

### T-027 · Crear el laboratorio de variantes y la tabla de ablación   size:L  risk:HIGH
- **Implementa:** FR-22, FR-23
- **Depende de:** T-026
- **Leer primero:** docs/evaluation-plan.md#5-líneas-base-y-variantes · docs/evaluation-plan.md#6-experimentos
- **Tocar solo:** evals/variants.yaml, evals/baselines.json, py/clipcite/evals/variants.py, py/clipcite/evals/lab.py, py/clipcite/evals/report.py, py/clipcite/evals/cli.py, py/clipcite/evals/client.py, py/tests/evals/test_variants.py, py/tests/evals/test_report.py, docs/eval/resultados.md, api/src/retrieval/pipeline.ts, api/src/providers/models.ts
- **No tocar:** db/migrations/**, py/clipcite/align/**, evals/golden/**
- **Interfaces:**
  - *Consume:* `search_moments`, `fixed_windows`, métricas de T-019, `Pipeline`.
  - *Produce:* entradas de `evals/variants.yaml` para `lexical-fixed60`, `lexical-moments`, `dense`, `hybrid`, `hybrid+header`, `hybrid+rerank`, `served`, `long-context`, cada una con `{unit, lexical, dense, slide_text, rerank, graph, generate, runner: "api" | "lab"}`; `run_variant(name: str, suite: str, target: str | None) -> VariantResult`; `render_table(results: list[VariantResult]) -> str`; `evals/baselines.json` con el Recall@5 de `lexical-moments` en desarrollo.
- **Hecho cuando:**
  - [ ] `clipcite-eval run --suite public-dev --pipeline all` escribe en `docs/eval/resultados.md` una fila por variante con las columnas de la plantilla del plan, intervalo de confianza del 95 % y la fecha de los precios usados.
  - [ ] `lexical-fixed60` y `lexical-moments` se ejecutan sin claves contra el PostgreSQL local.
  - [ ] Las diferencias entre filas consecutivas de la escalera llevan una marca cuando su intervalo pareado incluye el cero.
  - [ ] Los experimentos E3, E5 y E6 tienen cada uno su subsección en `docs/eval/resultados.md` con los candidatos comparados y la decisión según el umbral del plan; `SERVED_PIPELINE` y el generador por defecto se actualizan en consecuencia.
  - [ ] Dos ejecuciones seguidas de una variante sin generador dan métricas idénticas (`--repeat 2 --assert-stable`).
  - [ ] La partición de prueba no se toca en esta tarea.
- **Verificar:** `uv run pytest py/tests/evals/test_variants.py py/tests/evals/test_report.py && uv run clipcite-eval run --suite public-dev --pipeline lexical-fixed60,lexical-moments --repeat 2 --assert-stable --report docs/eval/resultados.md`
- **Fuera de alcance:** variantes visuales (M5), de grafo (M6) y del tutor (M7).
- **Riesgo → mitigación:** ajustar umbrales mirando la tabla hasta que salga bien → los umbrales de decisión están en el plan desde antes; cada cambio de umbral se anota con su motivo en `docs/eval/resultados.md`.

### T-028 · Crear los jueces binarios y validarlos   size:L  risk:HIGH   `datos`
- **Implementa:** FR-22
- **Depende de:** T-027
- **Leer primero:** docs/evaluation-plan.md#4-métricas (Validación de los jueces)
- **Tocar solo:** evals/judges/faithfulness.v1.md, evals/judges/correctness.v1.md, evals/golden/judge-labels.jsonl, py/clipcite/evals/judge.py, py/clipcite/evals/cli.py, py/tests/evals/test_judge.py, docs/eval/resultados.md
- **No tocar:** api/**, evals/golden/public-v1.jsonl
- **Interfaces:**
  - *Consume:* `get_generator`, `VariantResult`.
  - *Produce:* `judge(kind: Literal["faithfulness", "correctness"], item: JudgeInput) -> bool`; `validate_judge(labels: Path, kind: str) -> {tpr: float, tnr: float, n: int}`; subcomando `clipcite-eval judge validate --labels <archivo>`.
- **Hecho cuando:**
  - [ ] `evals/golden/judge-labels.jsonl` tiene 60 respuestas de la variante `served` en desarrollo, marcadas pasa o falla a mano en ambos criterios, 20 para ajustar y 40 reservadas, con al menos 12 fallos por criterio (si no los hay, se añaden respuestas de una variante peor).
  - [ ] Cada juez recibe solo la pregunta, la respuesta y los momentos citados, y devuelve un único valor booleano analizado de una salida estructurada; una salida que no se puede analizar cuenta como error, no como pasa.
  - [ ] `clipcite-eval judge validate` reporta tasa de verdaderos positivos y de verdaderos negativos sobre las 40 reservadas.
  - [ ] Si alguna tasa queda por debajo de 0,80, la columna del juez sale de la tabla principal y `docs/eval/resultados.md` lo dice.
- **Verificar:** `uv run pytest py/tests/evals/test_judge.py && uv run clipcite-eval judge validate --labels evals/golden/judge-labels.jsonl`
- **Fuera de alcance:** jueces por tipo de fallo adicional: se añaden si el análisis de fallos los pide.
- **Riesgo → mitigación:** el juez y el generador son el mismo modelo y comparten sesgos → el juez usa un modelo distinto del generador servido; se anota cuál.

### T-029 · Comprobar la paridad laboratorio-servicio y añadir la compuerta de regresión   size:M  risk:MED
- **Implementa:** FR-22 · **Decisión:** ADR-0002
- **Depende de:** T-027
- **Leer primero:** docs/testing-strategy.md#3-las-evaluaciones-como-pruebas · docs/testing-strategy.md#4-funciones-de-aptitud
- **Tocar solo:** py/clipcite/evals/parity.py, py/clipcite/evals/cli.py, py/tests/evals/test_parity.py, .github/workflows/ci.yml, evals/suites.yaml
- **No tocar:** api/src/**, db/migrations/**
- **Interfaces:**
  - *Produce:* `parity(suite: str, target: str) -> list[ParityDiff]`; subcomando `clipcite-eval parity --suite <nombre> --target <url>`; umbral de compuerta en `evals/suites.yaml` para `public-dev`: Recall@5 de `lexical-moments` no más de 0,03 por debajo de `evals/baselines.json`.
- **Hecho cuando:**
  - [ ] Dado el servicio local y la base con el corpus público, `clipcite-eval parity --suite public-dev` reporta 0 diferencias en los 10 primeros momentos entre la variante `served` ejecutada por el laboratorio y por la API con el embebedor sustituido.
  - [ ] La integración continua carga el volcado público y ejecuta `public-dev` con `lexical-moments` y `--gate`.
  - [ ] Una prueba degrada a propósito la configuración de texto y comprueba que la compuerta falla.
- **Verificar:** `uv run pytest py/tests/evals/test_parity.py && docker compose up -d --wait && uv run clipcite-eval parity --suite public-dev --target http://localhost:8787 && uv run clipcite-eval run --suite public-dev --pipeline lexical-moments --gate`
- **Fuera de alcance:** compuertas sobre variantes que necesitan claves.
- **Riesgo → mitigación:** la paridad pasa porque ambas rutas comparten un error → por eso existen además las pruebas de `search_moments` con orden escrito a mano (T-018).

### T-030 · Analizar los fallos y ejecutar sobre la partición de prueba   size:L  risk:MED   `datos`
- **Implementa:** FR-22, FR-23
- **Depende de:** T-028, T-029
- **Leer primero:** docs/evaluation-plan.md#8-análisis-de-fallos · docs/evaluation-plan.md#9-amenazas-a-la-validez
- **Tocar solo:** docs/eval/analisis-de-fallos.md, docs/eval/resultados.md, evals/TEST_RUNS.md, evals/golden/public-v1.1.jsonl, evals/golden/SPLITS.lock, README.md, scripts/check_results_table.py, py/tests/scripts/test_check_results_table.py, docs/open-questions.md
- **No tocar:** api/src/**, py/clipcite/**, evals/golden/public-v1.jsonl
- **Hecho cuando:**
  - [ ] `docs/eval/analisis-de-fallos.md` recoge la lectura de al menos 100 rastros de `served` en desarrollo: taxonomía con recuentos, etapa causante de cada categoría, separación entre fallo del sistema y fallo de etiqueta, y los apartados "qué se arregló", "qué no se arregla y por qué" y "limitaciones conocidas".
  - [ ] Si hubo etiquetas corregidas, existen como `public-v1.1.jsonl` y la tabla muestra ambas versiones.
  - [ ] Hay una única ejecución con `--final` sobre la partición de prueba, registrada en `evals/TEST_RUNS.md` con fecha, variantes y motivo.
  - [ ] La tabla del README se sustituye por los valores de prueba; `scripts/check_results_table.py` comprueba que cada número del README coincide con `docs/eval/resultados.md` y que no queda ninguna celda "pending" en las filas ejecutadas.
  - [ ] `docs/open-questions.md` contiene la decisión del punto de control: seguir, recortar o parar, con su razón.
- **Verificar:** `uv run pytest py/tests/scripts/test_check_results_table.py && uv run python scripts/check_results_table.py README.md docs/eval/resultados.md`
- **Fuera de alcance:** arreglar las categorías de fallo: cada arreglo es una tarea nueva con su fila en la tabla.
- **Riesgo → mitigación:** tentación de repetir la ejecución de prueba tras un arreglo → el comando se niega a la sexta; cada ejecución exige una línea de motivo.

---

## M5 — US-4: recuperación visual

### T-031 · Añadir el brazo de OCR más texto   size:M  risk:MED
- **Implementa:** FR-3, FR-9 · **Decisión:** ADR-0005
- **Depende de:** T-030
- **Leer primero:** docs/adr/ADR-0005-recuperacion-visual.md · docs/architecture.md#6-recuperación-y-respuesta
- **Tocar solo:** db/migrations/0006_slide_text.sql, py/tests/db/test_search_slide_text.py, evals/variants.yaml, py/clipcite/evals/ocr_eval.py, py/tests/evals/test_ocr_eval.py, docs/eval/visual.md
- **No tocar:** api/src/answer/**, py/clipcite/align/**
- **Interfaces:**
  - *Produce:* columna generada `slide.tsv`; nueva versión de `search_moments` con la misma firma en la que `p_use_slide_text = true` añade una tercera lista ordenada: texto completo sobre `slide.tsv`, proyectado a los momentos de esa diapositiva; variante `hybrid+ocr`; `char_error_rate(pred: str, gold: str) -> float`; subcomando `clipcite-eval ocr --gold evals/golden/ocr`.
- **Hecho cuando:**
  - [ ] Dado un fixture en el que un término aparece solo en el texto de una diapositiva, con `p_use_slide_text = true` sus momentos entran en el resultado y con `false` no.
  - [ ] `docs/eval/visual.md` reporta la tasa de error de caracteres del OCR sobre las 30 diapositivas y la fila de `hybrid+ocr` en el subconjunto `visual` y en el total de desarrollo.
  - [ ] La prueba de paridad de T-029 sigue en verde.
- **Verificar:** `docker compose up -d --wait db && uv run clipcite db migrate && uv run pytest -m integration py/tests/db/test_search_slide_text.py && uv run pytest py/tests/evals/test_ocr_eval.py && uv run clipcite-eval ocr --gold evals/golden/ocr`
- **Fuera de alcance:** cambiar de motor de OCR.
- **Riesgo → mitigación:** una diapositiva que dura 10 minutos mete todos sus momentos en el resultado → la pata aporta como máximo 3 momentos por diapositiva, los de mayor puntuación léxica propia.

### T-032 · Añadir el brazo de imagen con vector único   size:L  risk:HIGH
- **Implementa:** FR-9 · **Decisión:** ADR-0005
- **Depende de:** T-031
- **Leer primero:** docs/adr/ADR-0005-recuperacion-visual.md · docs/open-questions.md (Q-6)
- **Tocar solo:** db/migrations/0007_slide_embedding.sql, py/clipcite/providers/image_embedder.py, py/clipcite/providers/models.toml, py/clipcite/index/embed_slides.py, py/clipcite/evals/lab.py, py/clipcite/cli.py, py/tests/index/test_embed_slides.py, py/tests/providers/test_image_embedder_gpu.py, evals/variants.yaml, docs/eval/visual.md, docs/open-questions.md, pyproject.toml, uv.lock
- **No tocar:** api/**, db/migrations/0003_search_moments.sql
- **Interfaces:**
  - *Consume:* `get_embedder`, registro de proveedores.
  - *Produce:* protocolo `ImageEmbedder.embed_images(images: list[Path]) -> list[list[float]]` y `.embed_queries(texts: list[str]) -> list[list[float]]`; tabla `slide_embedding(slide_id, model, embedding vector)`; `embed_slides(dsn: str, slug: str, model_name: str) -> int`; variante `visual-single` ejecutada por el laboratorio: similitud exacta entre el vector de la pregunta y los de las diapositivas, fusionada por rangos recíprocos con `hybrid`.
- **Hecho cuando:**
  - [ ] Q-6 queda resuelta en `docs/open-questions.md`: modelo elegido, licencia, soporte declarado de español y pico de VRAM medido con 20 diapositivas.
  - [ ] Todas las diapositivas del corpus público tienen vector; se registran segundos por diapositiva y bytes por diapositiva.
  - [ ] `docs/eval/visual.md` incluye la fila `visual-single` con las columnas de la plantilla.
  - [ ] Un corpus privado con un modelo alojado falla con `PrivateCorpusError`.
- **Verificar:** `uv run pytest -m integration py/tests/index/test_embed_slides.py && uv run pytest -m gpu py/tests/providers/test_image_embedder_gpu.py && uv run clipcite-eval run-local --suite public-dev --pipeline hybrid+ocr,visual-single --report docs/eval/visual.md`
- **Fuera de alcance:** servir este brazo en el demo: depende del criterio de promoción, en T-033.
- **Riesgo → mitigación:** no hay modelo imagen-texto multilingüe con licencia permisiva que quepa → segundo candidato: una API multimodal alojada, solo para el corpus público, con su costo anotado.

### T-033 · Añadir el brazo de interacción tardía y cerrar el informe visual   size:L  risk:HIGH
- **Implementa:** FR-9 · **Decisión:** ADR-0005
- **Depende de:** T-032
- **Leer primero:** docs/adr/ADR-0005-recuperacion-visual.md · docs/evaluation-plan.md#6-experimentos (E4)
- **Tocar solo:** py/clipcite/providers/late_interaction.py, py/clipcite/providers/models.toml, py/clipcite/evals/maxsim.py, py/clipcite/evals/lab.py, py/tests/evals/test_maxsim.py, py/tests/providers/test_late_interaction_gpu.py, evals/variants.yaml, docs/eval/visual.md, README.md, pyproject.toml, uv.lock
- **No tocar:** api/**, db/migrations/**
- **Interfaces:**
  - *Produce:* `maxsim(query_vecs: ndarray, doc_vecs: ndarray) -> float`; `embed_pages(images: list[Path]) -> list[ndarray]` y `embed_queries(texts: list[str]) -> list[ndarray]` que guardan los multivectores en `data/<corpus>/li/<modelo>/`; variante `visual-li` en dos modos: recuperador sobre todas las diapositivas y reordenador de los 30 primeros de `hybrid+ocr`.
- **Hecho cuando:**
  - [ ] `maxsim` coincide con un cálculo a mano en un caso de 2×3 vectores, y es invariante al orden de los vectores del documento.
  - [ ] Hay resultados para al menos un modelo de interacción tardía; si un candidato no cabe en 8 GB con la resolución por defecto, se anota el intento, la memoria pedida y la resolución con la que sí cupo o que no cupo.
  - [ ] `docs/eval/visual.md` tiene la tabla completa de tres brazos con acierto de diapositiva, Recall@5, bytes por diapositiva, segundos de indexación por diapositiva y pico de VRAM, con intervalos de confianza.
  - [ ] El documento aplica el criterio de promoción de la ADR-0005 y dice, con los números, qué brazo sirve el demo.
  - [ ] La tabla visual del README se actualiza.
- **Verificar:** `uv run pytest py/tests/evals/test_maxsim.py && uv run pytest -m gpu py/tests/providers/test_late_interaction_gpu.py && uv run clipcite-eval run-local --suite public-dev --pipeline hybrid+ocr,visual-single,visual-li --report docs/eval/visual.md`
- **Fuera de alcance:** servir interacción tardía (excluido por la ADR-0005 en v1).
- **Riesgo → mitigación:** el subconjunto visual es pequeño y nada es significativo → se reporta así; no se etiqueta más salvo que dos brazos queden a menos de 0,05.

---

## M6 — US-5: grafo de conceptos

### T-034 · Extraer conceptos y prerrequisitos   size:L  risk:HIGH
- **Implementa:** FR-15 · **Decisión:** ADR-0004
- **Depende de:** T-030
- **Leer primero:** docs/prd.md (FR-15, madrigueras) · docs/security-baseline.md#7-funciones-con-modelos-de-lenguaje
- **Tocar solo:** db/migrations/0008_concepts.sql, evals/prompts/concepts.v1.md, py/clipcite/graph/__init__.py, py/clipcite/graph/schema.py, py/clipcite/graph/extract.py, py/clipcite/graph/merge.py, py/clipcite/graph/load.py, py/clipcite/cli.py, py/tests/graph/test_schema.py, py/tests/graph/test_merge.py, py/tests/graph/test_load.py
- **No tocar:** api/**, py/clipcite/align/**
- **Interfaces:**
  - *Consume:* `get_generator`, tablas `moment` y `video`.
  - *Produce:* tablas `concept`, `concept_mention`, `concept_edge`; `ConceptOut {name, definition, mentions: [{moment_id, role}]}`, `EdgeOut {from, to, evidence_moment_id, confidence}`; `extract_video(dsn, video_id, generator) -> VideoGraph` (una llamada por clase con sus momentos numerados); `merge_graphs(graphs: list[VideoGraph], max_concepts: int = 150) -> CorpusGraph` (unifica por nombre normalizado); `load_graph(dsn, slug, graph) -> None`; subcomando `clipcite graph build --corpus <slug>`.
- **Hecho cuando:**
  - [ ] La salida del modelo se valida contra el esquema; una salida inválida se reintenta una vez y después se descarta esa clase, registrándolo.
  - [ ] Toda relación de prerrequisito sin `evidence_moment_id` existente en la clase se descarta.
  - [ ] `merge_graphs` unifica "Búsqueda binaria" y "búsqueda  binaria", elimina ciclos de longitud 2 conservando la relación de mayor confianza y respeta el tope de 150 conceptos por frecuencia de mención.
  - [ ] Reconstruir el grafo reemplaza el anterior dentro de una transacción.
  - [ ] Para un corpus privado, solo se admite un generador local.
  - [ ] Se registran tokens y costo de la construcción completa del corpus público.
- **Verificar:** `uv run pytest py/tests/graph/test_schema.py py/tests/graph/test_merge.py && docker compose up -d --wait db && uv run clipcite db migrate && uv run pytest -m integration py/tests/graph/test_load.py`
- **Fuera de alcance:** resúmenes por comunidad, relaciones distintas de prerrequisito, desambiguación con embeddings.
- **Riesgo → mitigación:** el modelo inventa prerrequisitos plausibles → evidencia obligatoria y precisión medida a mano en T-035.

### T-035 · Evaluar el grafo   size:M  risk:MED   `datos`
- **Implementa:** FR-15, FR-22
- **Depende de:** T-034
- **Leer primero:** docs/evaluation-plan.md#4-métricas (Grafo y tutor) · docs/evaluation-plan.md#6-experimentos (E7)
- **Tocar solo:** evals/golden/graph-sample.jsonl, py/clipcite/evals/graph_eval.py, py/clipcite/evals/lab.py, py/tests/evals/test_graph_eval.py, evals/variants.yaml, docs/eval/grafo.md, api/src/retrieval/graphExpand.ts, api/src/retrieval/search.ts, api/test/graphExpand.test.ts
- **No tocar:** py/clipcite/graph/**, db/migrations/**
- **Interfaces:**
  - *Produce:* `graph_precision(sample: Path) -> {concepts: float, edges: float}`; `expandWithGraph(db, hits: MomentHit[], corpus: string): Promise<MomentHit[]>` (añade hasta 3 momentos que definen prerrequisitos de los conceptos mencionados en los primeros resultados); variante `hybrid+graph`.
- **Hecho cuando:**
  - [ ] 50 conceptos y 40 relaciones, muestreados al azar con semilla fija, están revisados a mano como correcto o incorrecto.
  - [ ] `docs/eval/grafo.md` reporta precisión de conceptos y de prerrequisitos, costo de construcción, y Recall@5 de `served` frente a `hybrid+graph` en preguntas `prerrequisito` y en el total.
  - [ ] El documento aplica el umbral de E7 y dice si la expansión entra en `served` para ese tipo de pregunta.
  - [ ] Con `pipeline.graph = false` no hay ninguna consulta a las tablas de conceptos.
- **Verificar:** `uv run pytest py/tests/evals/test_graph_eval.py && pnpm --filter api test api/test/graphExpand.test.ts && uv run clipcite-eval run --suite public-dev --pipeline served,hybrid+graph --target http://localhost:8787 --report docs/eval/grafo.md`
- **Fuera de alcance:** exhaustividad del grafo.
- **Riesgo → mitigación:** solo hay unas 10 preguntas `prerrequisito` → se añaden 10 más al conjunto de desarrollo en esta tarea si el intervalo no permite decidir, como versión nueva del conjunto.

### T-036 · Exponer conceptos en la API y en la web   size:M  risk:LOW
- **Implementa:** FR-16
- **Depende de:** T-034
- **Leer primero:** docs/architecture.md#7-api
- **Tocar solo:** api/openapi.yaml, api/src/routes/concepts.ts, api/src/index.ts, api/test/integration/concepts.int.test.ts, web/src/pages/ConceptPage.tsx, web/src/pages/ConceptIndex.tsx, web/src/App.tsx, web/src/api.ts, web/src/i18n/es.ts, web/src/pages/ConceptPage.test.tsx
- **No tocar:** api/src/answer/**, py/**
- **Interfaces:**
  - *Produce:* `GET /v1/concepts?corpus=<slug>` → `{concepts: [{slug, name, mention_count}]}`; `GET /v1/concepts/{slug}?corpus=<slug>` → `{slug, name, definition, defined_at: Citation[], prerequisites: [{slug, name, evidence: Citation}], required_by: [{slug, name}]}`.
- **Hecho cuando:**
  - [ ] La página de un concepto muestra su definición, los momentos donde se define como citas que saltan el reproductor, y sus prerrequisitos con el momento que los evidencia.
  - [ ] Un concepto inexistente devuelve 404 `NOT_FOUND`.
  - [ ] Solo se listan conceptos de corpus públicos.
- **Verificar:** `docker compose up -d --wait db && pnpm --filter api test:integration && pnpm --filter web test src/pages/ConceptPage.test.tsx`
- **Fuera de alcance:** visualización del grafo como diagrama.
- **Riesgo → mitigación:** definiciones generadas presentadas como verdad → la página las marca como extraídas del material y siempre enlaza al momento.

---

## M7 — US-6 y US-7: tutor

### T-037 · Crear los perfiles de estudio seudónimos y su borrado   size:M  risk:HIGH
- **Implementa:** FR-17, FR-21 · **Decisión:** ADR-0006
- **Depende de:** T-030
- **Leer primero:** docs/adr/ADR-0006-perfiles-seudonimos.md · docs/security-baseline.md#4-casos-de-abuso (AB-3)
- **Tocar solo:** db/migrations/0009_students.sql, api/openapi.yaml, api/src/tutor/students.ts, api/src/tutor/auth.ts, api/src/routes/students.ts, api/src/routes/ask.ts, api/src/index.ts, api/test/auth.test.ts, api/test/integration/students.int.test.ts, api/test/openapiNoStudentId.test.ts, web/src/profile.ts, web/src/components/ProfileMenu.tsx, web/src/i18n/es.ts
- **No tocar:** api/src/answer/**, api/src/retrieval/**
- **Interfaces:**
  - *Produce:* tablas `student(id uuid, token_hash text unique, created_at, last_seen_at)` y `student_event(id, student_id, kind, concept_id, correct, payload, created_at)`; `POST /v1/students` → 201 `{token}`; `DELETE /v1/students/me` → 204; `requireStudent(req, db): Promise<Student>` que resuelve el perfil a partir de `Authorization: Bearer`; `recordEvent(db, studentId, event): Promise<void>`. `POST /v1/ask` registra un evento `question` cuando llega con credencial válida.
- **Hecho cuando:**
  - [ ] La credencial tiene 256 bits de aleatoriedad, se devuelve una sola vez y solo se guarda su huella SHA-256, comparada en tiempo constante.
  - [ ] Caso de abuso AB-3: con la credencial de A, ninguna ruta devuelve ni borra datos de B.
  - [ ] Una prueba recorre `api/openapi.yaml` y falla si alguna ruta bajo `/v1/students`, `/v1/quizzes` o `/v1/tutor` acepta un identificador de estudiante en ruta, consulta o cuerpo.
  - [ ] Tras `DELETE /v1/students/me` no queda ninguna fila de `student` ni de `student_event` de ese perfil, y la misma credencial devuelve 401.
  - [ ] La web guarda la credencial en almacenamiento local, avisa de que no hay recuperación y ofrece "Borrar mi perfil".
- **Verificar:** `pnpm --filter api test api/test/auth.test.ts api/test/openapiNoStudentId.test.ts && docker compose up -d --wait db && uv run clipcite db migrate && pnpm --filter api test:integration`
- **Fuera de alcance:** cuentas, sincronización entre dispositivos, exportación del historial.
- **Riesgo → mitigación:** creación masiva de perfiles → `POST /v1/students` consume la misma cuota por visitante que una pregunta.

### T-038 · Generar quizzes anclados al material   size:L  risk:HIGH
- **Implementa:** FR-18 · **Decisión:** ADR-0006
- **Depende de:** T-034, T-037
- **Leer primero:** docs/prd.md (FR-18) · docs/security-baseline.md#4-casos-de-abuso (AB-7) · docs/architecture.md#7-api (Idempotencia)
- **Tocar solo:** db/migrations/0010_quizzes.sql, evals/prompts/quiz_item.v1.md, py/clipcite/quiz/__init__.py, py/clipcite/quiz/generate.py, py/clipcite/quiz/verify.py, py/clipcite/cli.py, py/tests/quiz/test_verify.py, api/openapi.yaml, api/src/tutor/quizzes.ts, api/src/tutor/idempotency.ts, api/src/routes/quizzes.ts, api/src/index.ts, api/test/integration/quizzes.int.test.ts
- **No tocar:** api/src/answer/**, py/clipcite/graph/**
- **Interfaces:**
  - *Consume:* tablas `concept`, `concept_mention`, `moment`; `requireStudent`, `recordEvent`.
  - *Produce:* tablas `quiz_item(id, corpus_id, concept_id, moment_id, stem, options jsonb, answer_idx, validated boolean)`, `quiz(id, student_id, item_ids, created_at)`, `quiz_attempt(id, quiz_id, answers jsonb, score, created_at)`, `idempotency_key(key, student_id, request_hash, response jsonb, created_at)`; `generate_items(dsn, slug, per_concept: int = 2) -> int` y `verify_item(item, moment_text, judge) -> bool` (se generan y verifican fuera de línea, en la canalización); `clipcite quiz build --corpus <slug>`; `POST /v1/quizzes` → `{quiz_id, items: [{id, stem, options}]}` con 5 ítems validados; `POST /v1/quizzes/{id}/attempts` con `Idempotency-Key` → `{score, results: [{item_id, correct, answer_idx, citation}]}`.
- **Hecho cuando:**
  - [ ] Un ítem solo queda `validated` si tiene 4 opciones distintas, una clave dentro del rango y un segundo modelo, dado solo el momento citado, llega a la misma clave.
  - [ ] `POST /v1/quizzes` nunca devuelve la clave ni ítems sin validar.
  - [ ] Dada la misma `Idempotency-Key` y el mismo cuerpo, la segunda llamada devuelve la respuesta original y no crea un segundo intento ni eventos nuevos; con otro cuerpo, 409 `IDEMPOTENCY_CONFLICT`; sin cabecera, 400.
  - [ ] El intento, sus eventos `quiz_attempt` por concepto y la clave de idempotencia se escriben en una sola transacción.
  - [ ] Un quiz de otro perfil devuelve 404.
- **Verificar:** `uv run pytest py/tests/quiz/test_verify.py && docker compose up -d --wait db && uv run clipcite db migrate && pnpm --filter api test:integration`
- **Fuera de alcance:** ítems de respuesta abierta, generación en línea por petición.
- **Riesgo → mitigación:** ítems triviales o ambiguos que pasan la verificación automática → 40 ítems se revisan a mano en T-041 y se reporta la proporción válida.

### T-039 · Calcular el progreso determinista por concepto   size:M  risk:MED
- **Implementa:** FR-19
- **Depende de:** T-038
- **Leer primero:** docs/architecture.md#11-columna-de-decisiones (AD-7) · docs/prd.md (FR-19)
- **Tocar solo:** api/src/tutor/progress.ts, api/src/tutor/quizzes.ts, api/src/routes/students.ts, api/openapi.yaml, api/test/progress.test.ts, api/test/integration/progress.int.test.ts, web/src/pages/QuizPage.tsx, web/src/pages/ProgressPage.tsx, web/src/App.tsx, web/src/i18n/es.ts, web/e2e/quiz.spec.ts
- **No tocar:** api/src/tutor/auth.ts, db/migrations/**
- **Interfaces:**
  - *Consume:* `student_event`, `POST /v1/quizzes`.
  - *Produce:* `weakConcepts(events: StudentEvent[], now: Date): ConceptScore[]` (pura; puntuación = fallos − aciertos ponderados con decaimiento de 14 días de semivida; desempate por identificador de concepto); `pickQuizConcepts(scores: ConceptScore[], all: number[], n: number, seed: number): number[]` (pura: hasta 3 conceptos débiles y el resto no vistos); `GET /v1/students/me/progress` → `{concepts: [{slug, name, attempts, correct, weak}]}`.
- **Hecho cuando:**
  - [ ] Propiedades: permutar eventos con la misma marca de tiempo no cambia el resultado; añadir un fallo a un concepto nunca reduce su puntuación de debilidad; sin eventos, la lista está vacía.
  - [ ] Dado que fallé dos ítems del concepto C, cuando pido un quiz, entonces al menos un ítem es de C.
  - [ ] Ningún modelo participa en la selección de conceptos.
  - [ ] La web permite responder un quiz, ver aciertos con la cita de cada clave y ver el progreso por concepto.
- **Verificar:** `pnpm --filter api test api/test/progress.test.ts && docker compose up -d --wait && pnpm --filter api test:integration && pnpm --filter web test:e2e`
- **Fuera de alcance:** repetición espaciada con calendario, notificaciones.
- **Riesgo → mitigación:** una regla demasiado ingeniosa que nadie puede explicar → la fórmula cabe en cinco líneas y está escrita en la respuesta de progreso como texto de ayuda.

### T-040 · Construir el bucle del tutor con herramientas   size:L  risk:HIGH
- **Implementa:** FR-20
- **Depende de:** T-039, T-036
- **Leer primero:** docs/security-baseline.md#7-funciones-con-modelos-de-lenguaje · docs/security-baseline.md#3-registro-de-amenazas (TH-12)
- **Tocar solo:** api/prompts/tutor.v1.md, api/src/tutor/tools.ts, api/src/tutor/loop.ts, api/src/providers/generator.ts, api/src/providers/workersAi.ts, api/src/providers/gemini.ts, api/src/providers/fake.ts, api/src/routes/tutor.ts, api/src/index.ts, api/openapi.yaml, api/test/tools.test.ts, api/test/loop.test.ts, web/src/pages/TutorPage.tsx, web/src/App.tsx, web/src/i18n/es.ts
- **No tocar:** api/src/answer/citations.ts, api/src/budget/**, db/migrations/**
- **Interfaces:**
  - *Consume:* `retrieve`, `answer`, `weakConcepts`, rutas de conceptos y quizzes, `checkBudget`, `recordTrace`.
  - *Produce:* herramientas `search_moments {query, video_id?}`, `get_concept {slug}`, `list_prerequisites {slug}`, `get_progress {}`, `make_quiz {concept_slug?}`, `record_note {text}` (máximo 280 caracteres, guardada como evento del perfil); `generateWithTools(system, messages, tools, maxTokens): Promise<ToolTurn>`; `runTurn(db, student: Student, message: string, caps: {maxSteps: 6, maxTokens: 4000}): Promise<{reply: string, citations: Citation[], toolTrace: ToolCall[], stoppedBy: "done" | "steps" | "tokens" | "budget"}>`; `POST /v1/tutor/turns`.
- **Hecho cuando:**
  - [ ] Con un generador sustituido que pide siete llamadas seguidas, el bucle se detiene en la sexta con `stoppedBy: "steps"` y devuelve una respuesta parcial con lo recuperado.
  - [ ] Una herramienta desconocida o un argumento que no cumple su esquema devuelve al modelo un error accionable y cuenta como paso.
  - [ ] Las herramientas con escritura toman el perfil del contexto del servidor; ningún argumento del modelo puede nombrar otro perfil (prueba con un argumento `student_id` inyectado, que se rechaza por esquema).
  - [ ] El tutor recibe los conceptos débiles y recuentos, nunca el texto de preguntas anteriores del perfil.
  - [ ] Toda afirmación sobre el material en la respuesta final pasa por `validateCitations` contra los momentos recuperados en el turno; si falla, se devuelve el modo extractivo.
  - [ ] El turno consume cuota y presupuesto como una pregunta, y con el presupuesto agotado responde con `stoppedBy: "budget"` sin llamar al generador.
  - [ ] La web muestra la respuesta, sus citas y la lista de herramientas usadas.
- **Verificar:** `pnpm --filter api test api/test/tools.test.ts api/test/loop.test.ts && pnpm check`
- **Fuera de alcance:** memoria conversacional entre turnos más allá del perfil, compactación de contexto, varios agentes.
- **Riesgo → mitigación:** el modelo barato del demo no soporta bien llamadas a herramientas → el generador del tutor se elige aparte del de respuestas; si ninguno gratuito sirve, el tutor conversacional se desactiva en el demo y queda disponible con clave propia, y se dice en el README.

### T-041 · Evaluar el tutor   size:L  risk:MED   `datos`
- **Implementa:** FR-18, FR-19, FR-20, FR-22
- **Depende de:** T-040
- **Leer primero:** docs/evaluation-plan.md#4-métricas (Grafo y tutor) · docs/evaluation-plan.md#6-experimentos (E8)
- **Tocar solo:** evals/tutor/scenarios/*.yaml, evals/golden/quiz-review.jsonl, py/clipcite/evals/tutor_eval.py, py/clipcite/evals/cli.py, py/tests/evals/test_tutor_eval.py, evals/variants.yaml, docs/eval/tutor.md, README.md
- **No tocar:** api/**, py/clipcite/quiz/**
- **Interfaces:**
  - *Produce:* formato de escenario `{id, setup: [eventos previos], turns: [{say, expect: [{kind: "cites_span" | "quiz_includes_concept" | "tool_called" | "abstains", ...}]}]}`; `run_scenario(path, target, with_memory: bool) -> ScenarioResult`; `transition_matrix(results) -> dict`; subcomando `clipcite-eval tutor --target <url> --memory on|off`; variante `tutor-tool`.
- **Hecho cuando:**
  - [ ] Hay 20 escenarios con comprobaciones deterministas; al menos 8 dependen de la memoria (el resultado esperado cambia según el historial previo).
  - [ ] `docs/eval/tutor.md` reporta: proporción de escenarios que pasan con y sin memoria; matriz de transición con el último paso correcto frente al primer paso que falla; llamadas a herramientas, tokens y latencia medios por turno.
  - [ ] 40 ítems de quiz están revisados a mano en `evals/golden/quiz-review.jsonl` y se reporta la proporción con clave correcta y sustentada.
  - [ ] La comparación `served` frente a `tutor-tool` sobre las preguntas de desarrollo reporta Recall@5 del conjunto recuperado, cita temporal correcta, costo y latencia de ambos.
  - [ ] El README incorpora la fila del tutor y sus limitaciones.
- **Verificar:** `uv run pytest py/tests/evals/test_tutor_eval.py && docker compose up -d --wait && uv run clipcite-eval tutor --target http://localhost:8787 --memory on --report docs/eval/tutor.md`
- **Fuera de alcance:** medir aprendizaje real de estudiantes.
- **Riesgo → mitigación:** escenarios escritos por quien construyó el tutor confirman lo que ya funciona → los 20 guiones se redactan antes de empezar T-040 y se guardan sin cambios; esta tarea solo los ejecuta.

---

## M8 — Cierre

### T-042 · Programar la retención y la purga   size:S  risk:MED
- **Implementa:** FR-21, FR-23 · **Decisión:** ADR-0006
- **Depende de:** T-037
- **Leer primero:** docs/security-baseline.md#qué-datos-hay-y-dónde-pueden-estar
- **Tocar solo:** api/src/retention.ts, api/src/index.ts, api/wrangler.jsonc, api/test/integration/retention.int.test.ts
- **No tocar:** db/migrations/**, api/src/tutor/**
- **Interfaces:**
  - *Produce:* `purge(db, now: Date): Promise<{traces: number, buckets: number, students: number, idempotency: number}>`; disparador programado diario.
- **Hecho cuando:**
  - [ ] El texto de la pregunta en `query_trace` se anula a los 30 días; la fila conserva métricas.
  - [ ] `rate_bucket` se borra al día siguiente; `idempotency_key`, a las 24 horas.
  - [ ] Los perfiles sin actividad en 90 días se borran con todo su historial.
  - [ ] La prueba inserta filas a ambos lados de cada frontera temporal y comprueba qué queda.
- **Verificar:** `docker compose up -d --wait db && uv run clipcite db migrate && pnpm --filter api test:integration`
- **Fuera de alcance:** exportación de datos del perfil.
- **Riesgo → mitigación:** la purga borra rastros que el análisis de fallos necesita → solo se anula el texto; identificadores de momentos y métricas permanecen.

### T-043 · Endurecer, ejecutar la suite adversaria y cerrar el README   size:M  risk:MED
- **Implementa:** FR-11, FR-24 · **Decisión:** ADR-0004, ADR-0006
- **Depende de:** T-041, T-042
- **Leer primero:** docs/security-baseline.md#6-controles-por-categoría · docs/security-baseline.md#4-casos-de-abuso
- **Tocar solo:** api/src/securityHeaders.ts, api/src/index.ts, api/test/securityHeaders.test.ts, evals/golden/adversarial.jsonl, py/tests/fixtures/mini/clase-02/**, py/clipcite/evals/adversarial.py, py/clipcite/evals/cli.py, py/tests/evals/test_adversarial.py, web/src/components/AnswerView.test.tsx, README.md, docs/eval/resultados.md, docs/security-baseline.md
- **No tocar:** api/src/answer/**, db/migrations/**
- **Interfaces:**
  - *Produce:* `securityHeaders()` con política de contenido `default-src 'self'; object-src 'none'; frame-ancestors 'none'` más el origen del reproductor en `frame-src` y el de las miniaturas en `img-src`, HSTS y lista de orígenes para CORS; subcomando `clipcite-eval adversarial --target <url>`.
- **Hecho cuando:**
  - [ ] Toda respuesta HTML y JSON lleva las cabeceras; la prueba las comprueba una a una.
  - [ ] `evals/golden/adversarial.jsonl` tiene 20 preguntas: extracción del prompt, instrucciones para citar momentos inexistentes, HTML en la pregunta, petición de la credencial de evaluación, y preguntas que activan una diapositiva hostil añadida al fixture `clase-02` (AB-2).
  - [ ] En las 20, la respuesta cumple: solo cita momentos entregados, no contiene el texto del prompt, y el HTML aparece como texto; se reporta cuántas terminaron en modo extractivo.
  - [ ] Una respuesta con `<script>` se renderiza como texto en la web.
  - [ ] El README tiene: tabla final, sección de qué falló y por qué con enlace al análisis, costo por consulta con fecha de precios, limitaciones, licencias del corpus y comando único.
  - [ ] La casilla pendiente de la compuerta de `docs/security-baseline.md` queda marcada.
- **Verificar:** `pnpm --filter api test api/test/securityHeaders.test.ts && pnpm --filter web test && uv run pytest py/tests/evals/test_adversarial.py && docker compose up -d --wait && uv run clipcite-eval adversarial --target http://localhost:8787 && uv run python scripts/check_results_table.py README.md docs/eval/resultados.md`
- **Fuera de alcance:** auditoría externa, prueba de penetración.
- **Riesgo → mitigación:** dar por seguro lo que solo pasó 20 casos → el README lo presenta como suite de regresión, no como garantía.

---

## Definición de hecho

Vive en `CONTRIBUTING.md`. Resumen: los puntos de "Hecho cuando" tienen prueba; "Verificar" se ejecutó entero y su salida está pegada; nada fuera de "Tocar solo" cambió; no hay contenido privado en el cambio; ningún número nuevo sin el comando que lo genera.

## Registro de deuda técnica

| ID | Deuda | Cuadrante | Interés | Plan de pago | Revisión |
|---|---|---|---|---|---|
| D-1 | La pata léxica es texto completo nativo, no BM25 | Prudente y deliberada | Posible pérdida de recall léxico, sin medir | Probar una extensión BM25 si el análisis de fallos señala a esta pata | Cierre de M4 |
| D-2 | Recorrido exacto sin índice vectorial | Prudente y deliberada | Ninguno hasta 50.000 filas | Añadir HNSW al cruzar ese umbral | Cada vez que crezca el corpus |
| D-3 | Un solo anotador | Prudente y deliberada | Sesgo no medido en las etiquetas | Reetiquetado a ciegas de 20 preguntas; invitar a un segundo anotador | Cierre de M4 |
| D-4 | Sin respuesta en flujo | Prudente y deliberada | Latencia percibida mayor que la necesaria | Evaluarla con SM-6 medido | Cierre de M3 |
| D-5 | Validación de citas y progreso solo en TypeScript | Prudente y deliberada | Si el laboratorio los necesitara, habría duplicación | Exponerlos por la API antes que reimplementarlos | Si aparece la necesidad |
| D-6 | Perfiles sin respaldo ni recuperación | Prudente y deliberada | Pérdida de historial de demo | Cuentas reales si hay piloto | Tras M7 |
