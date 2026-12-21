# Contribuir a clipcite

El trabajo se hace por tareas de [`docs/plan/tasks.md`](docs/plan/tasks.md), una por sesión, siguiendo su protocolo de sesión. Este archivo reúne los comandos, las convenciones que no se deducen leyendo el código y la definición de hecho. El diseño completo está indexado en [`docs/blueprint.md`](docs/blueprint.md).

Hasta que T-001 cierre, los comandos de abajo son el contrato de lo que esa tarea debe dejar funcionando, no comandos ya ejecutados.

## Requisitos

- Consola POSIX: todos los comandos están escritos para ella (Git Bash en Windows).
- Python 3.12 gestionado con uv; Node con pnpm. Las versiones exactas quedan fijadas en `pyproject.toml` y en `engines` de `package.json` (T-001).
- Docker con Compose, para PostgreSQL con pgvector.
- GPU de 8 GB solo para las pruebas `gpu` y para indexar video real. El embebedor local (`local_st`) necesita además el extra opcional `local-embeddings`, que la integración continua no instala: torch con CUDA 13.4 ocupa unos 4,7 GB en `.venv`, y el modelo, 1,2 GB en la caché de Hugging Face. `uv sync --locked` sin `--extra local-embeddings` lo desinstala; `uv run` no.
- Tesseract 5 con los datos de español, para la etapa de OCR y sus pruebas (también las de `pnpm test`). En Ubuntu, `apt install tesseract-ocr tesseract-ocr-spa`. En Windows, `winget install UB-Mannheim.TesseractOCR`, que instala solo inglés: hay que copiar `spa.traineddata` de [tessdata_fast 4.1.0](https://github.com/tesseract-ocr/tessdata_fast/tree/4.1.0) a `C:\Program Files\Tesseract-OCR\tessdata\`. El instalador no lo añade a `PATH`; la etapa lo busca también en esa carpeta.
- Variables de entorno en `.env`, copiado de `.env.example`. `CLIPCITE_DSN` apunta a la base local. `.env` nunca se versiona.

## Comandos

| Para qué | Comando |
|---|---|
| Instalar desde el archivo de bloqueo | `uv sync --frozen && pnpm install --frozen-lockfile` |
| L1, sintaxis y estilo (tras cada cambio) | `pnpm check` |
| L2, unidad (tras cada unidad de trabajo) | `pnpm test` |
| L3, integración contra PostgreSQL real (antes de dar una tarea por hecha) | `docker compose up -d --wait db && uv run clipcite db migrate && uv run pytest -m integration && pnpm --filter api test:integration` |
| L4, dominio (antes de cerrar un hito) | `docker compose up -d --wait && uv run clipcite-eval run --suite public-dev --pipeline lexical-moments --target http://localhost:8787 --gate && pnpm --filter web test:e2e && uv run pip-audit && pnpm audit --audit-level=high` |
| Instalar el extra del embebedor local | `uv sync --locked --extra local-embeddings` |
| Pruebas con GPU (solo en el equipo del autor) | `uv run pytest -m gpu` |
| Pruebas con proveedor real y clave | `uv run pytest -m live` |
| Levantar todo en local | `docker compose up -d --wait` |
| Aplicar migraciones | `uv run clipcite db migrate` |
| Indexar un video en `data/<corpus>/<video>/` | `uv run clipcite ingest all <video> --corpus <slug> --course <título> --title <título> --visibility public\|private [--source-url <url> --license <id> --attribution <texto>]` |
| Cargar un paquete de video | `uv run clipcite index load <dir>` |
| Embeber los momentos de un corpus | `uv run clipcite index embed --corpus <slug> --embedder fake\|local_st\|workers_ai` |
| Comprobar el manifiesto del corpus público | `uv run clipcite corpus check corpora/public/manifest.yaml` |
| Validar un conjunto dorado | `uv run clipcite-eval validate <archivo>` |
| Suite de humo con compuerta | `uv run clipcite-eval run --suite smoke --target http://localhost:8787 --gate` |
| Paridad laboratorio-servicio | `uv run clipcite-eval parity --suite public-dev --target http://localhost:8787` |
| Comprobar que no hay medios versionados | `uv run python scripts/check_no_media.py` |
| Pruebas de mutación de las métricas (solo en local) | `cd py && uv run mutmut run`, y después `uv run mutmut results` |

`pnpm check` equivale a `uv run ruff check . && uv run ruff format --check . && uv run mypy py && pnpm -r lint && pnpm -r typecheck && uv run lint-imports && uv run python scripts/check_no_media.py`. `pnpm test` equivale a `uv run pytest -m "not gpu and not integration and not live" && pnpm -r test`. La fuente de ambos es [`docs/testing-strategy.md`](docs/testing-strategy.md#1-los-cuatro-niveles-de-validación); si cambian, cambian allí primero.

Desde T-016, `scripts/check_no_media.py` corre también como gancho antes de cada commit, declarado en `.pre-commit-config.yaml`. Cada clon lo instala una vez con `uv run pre-commit install`.

mutmut se ejecuta desde `py/`, la raíz del paquete, porque solo importa el código mutado desde el directorio en que corre; su configuración está en `py/setup.cfg`.

## Convenciones

**Idiomas.** Documentos bajo `docs/` en español; README en inglés. Identificadores de código en inglés. Cadenas de la interfaz en español, siempre en el catálogo `web/src/i18n/es.ts`, nunca en el componente.

**Módulos.** Los nombres son los de la tabla de módulos de [`docs/architecture.md`](docs/architecture.md#5-módulos-y-fronteras). `utils`, `helpers` y `common` no existen.

**Un solo lugar por decisión.**
- SQL de recuperación solo en `db/migrations/`; servicio y laboratorio llaman a `search_moments` y no reimplementan patas ni fusión (ADR-0002).
- Nombres de proveedor e identificadores de modelo solo en `api/src/providers/**` y `py/clipcite/providers/**`; lo comprueban `lint-imports` y una regla de lint.
- Reglas de momento solo en `py/clipcite/align/moments.py`. Precios solo en `api/src/budget/pricing.ts`, con fecha de verificación por entrada.
- Un adaptador de proveedor se obtiene solo con `get_embedder`, `get_reranker` o `get_generator`, pasando la visibilidad del corpus (ADR-0004).

**Código.**
- Núcleo funcional sin E/S: alineación, fusión, métricas, validación de citas y progreso del estudiante. Disco, GPU, red y base viven en el borde.
- Límites que hace cumplir el lint: funciones de 50 líneas, archivos de 400, complejidad ciclomática de 10, anidamiento de 3.
- Python: tipado estricto en `align`, `evals` y `providers`; sin `print` en el paquete, registro estructurado. TypeScript: modo estricto, sin `any`, sin promesas sin esperar.
- Errores de dominio como valor; errores de sistema capturados en el borde, registrados con identificador de petición y etapa, y traducidos al sobre de error o al modo extractivo. Prohibido capturar y devolver vacío.
- Tiempos en segundos con decimales desde el inicio del video; `hh:mm:ss` solo en la capa de presentación. Fechas en UTC.
- Toda semilla es explícita y se registra en el informe. Los umbrales llevan al lado el experimento que los fijó.
- Se extrae a la tercera aparición, no antes.

**Prompts y modelos.** Los prompts son archivos versionados con sufijo (`answer.v1.md`); un modelo se fija por identificador exacto en un archivo por lado. Cambiar un prompt, un modelo o la ruta de consulta exige ejecutar `public-dev` con la variante servida y pegar el resultado en la descripción del cambio.

**API.** El contrato es `api/openapi.yaml` y se actualiza en el mismo cambio que la ruta. Un solo sobre de error; nunca 200 con error. Las rutas de perfil no aceptan identificador de estudiante.

**Migraciones.** Numeradas en `db/migrations/`, cada una en una transacción, solo añaden. Renombrar o eliminar una columna se hace en dos entregas.

**Dependencias.** Instalación siempre congelada. Una dependencia nueva lleva una línea en la descripción del cambio o en su ADR con nombre, licencia, último lanzamiento y costo de salida. Pesos de modelos solo en `safetensors` y con revisión fijada; nada con licencia no comercial llega al demo. Acciones de integración continua fijadas por SHA.

**Decisiones.** Una decisión difícil de revertir se escribe como ADR nueva en `docs/adr/` y se enlaza en su índice; una ADR aceptada no se edita para cambiar la decisión. Una idea mejor que la tarea o un supuesto que cae va a [`docs/open-questions.md`](docs/open-questions.md), no al código.

## Datos privados

1. Nada bajo `data/` ni bajo `evals/golden/private/` se versiona. Los fixtures son sintéticos y viven en `py/tests/fixtures/`.
2. Ningún texto de transcripción privada aparece en una prueba, un registro, un informe o la descripción de un cambio.
3. Los fallos se reproducen con el corpus público antes de pedir ayuda fuera; nunca se pega una transcripción privada en un servicio de terceros.
4. Capturas e informes para el README se hacen con el corpus público.
5. Del corpus privado solo se publican números agregados, y solo si Q-2 lo permite.

## Evaluación

- Los umbrales se ajustan solo en la partición de desarrollo.
- La partición de prueba se ejecuta como máximo 5 veces en toda la vida del proyecto, con `--final`, y cada ejecución se anota en `evals/TEST_RUNS.md` con fecha, variantes y motivo.
- Ninguna pregunta entra al conjunto dorado sin revisión humana. Las preguntas se redactan viendo la clase, antes de ejecutar ningún buscador sobre ella.
- Ningún número entra en la tabla del README sin el comando que lo genera; `scripts/check_results_table.py` lo comprueba desde T-030.

## Commits y ramas

- Una tarea, un commit, con el identificador al principio del mensaje: `T-011: constructor de momentos`. Marcar la casilla de la tarea en el índice de `docs/plan/tasks.md`.
- La rama principal despliega el demo (T-008); solo llega a ella lo que pasa la integración continua.
- Nada fuera de "Tocar solo" de la tarea cambia. Si hace falta otro archivo, se abre una tarea nueva.

## Definición de hecho

Una tarea está hecha cuando se cumple todo esto:

- [ ] Cada punto de "Hecho cuando" está implementado y tiene una prueba que lo comprueba.
- [ ] En los componentes marcados con desarrollo guiado por pruebas en `docs/testing-strategy.md`, la prueba se escribió primero y se vio fallar por la razón esperada.
- [ ] La cobertura de ramas cumple el mínimo de la criticidad del componente (`docs/testing-strategy.md`, sección 2).
- [ ] L1 y L2 pasan. L3 pasa si la tarea toca base, migraciones o rutas.
- [ ] "Verificar" se ejecutó completo y desde cero; se leyeron la salida y el código de salida, y la salida está pegada en la descripción del commit.
- [ ] Nada fuera de "Tocar solo" cambió.
- [ ] No hay contenido del corpus privado en el cambio: ni medios, ni transcripciones, ni fotogramas, ni texto en pruebas o registros.
- [ ] Ningún nombre de proveedor o de modelo fuera de `providers`.
- [ ] Ningún número nuevo sin el comando que lo genera.
- [ ] Si cambió la API, `api/openapi.yaml` cambió en el mismo commit. Si cambió un prompt o un modelo, el resultado de `public-dev` con la variante servida está pegado.
- [ ] Lo que la tarea descubrió y cambia el plan está en `docs/open-questions.md`.
- [ ] Revisión propia tras al menos una pausa, con la lista de `docs/testing-strategy.md` sección 5, leyendo el diff contra el bloque de la tarea.
- [ ] La casilla de la tarea está marcada en `docs/plan/tasks.md`.

Un hito está cerrado cuando además pasa L4, las funciones de aptitud de cierre de hito (`docs/testing-strategy.md`, sección 4) están en verde y la comprobación de consistencia de [`docs/plan/README.md`](docs/plan/README.md#3-comprobación-de-consistencia) se ha vuelto a ejecutar con fecha.
