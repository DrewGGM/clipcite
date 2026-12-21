# clipcite — arquitectura

Estado: propuesta, sin código. Fecha: 2026-11-19. Los términos en negrita la primera vez que aparecen son los del glosario de `docs/prd.md`.

## 1. Marco

- **Dominio.** Un video se convierte en una línea de tiempo de **momentos**; cada momento tiene texto hablado, una **diapositiva** opcional y vectores. Invariantes: los momentos de un video no se solapan; todo instante con habla pertenece a exactamente uno; una **cita** siempre referencia un momento que existe.
- **Carga.** Escritura por lotes, rara y pesada (indexar una clase de dos horas toma minutos de GPU). Lectura interactiva y escasa (un demo: decenas de consultas al día, con ráfagas si se comparte el enlace). Tamaño total del orden de 3.000 momentos y 2.000 diapositivas.
- **Fallo.** Todo lo remoto falla o se agota: el proveedor de inferencia, la base en reposo, el origen del video. La respuesta degradada está diseñada: **modo extractivo** (sección 8).

## 2. Características de arquitectura

| # | Característica | Por qué está aquí | Función de aptitud |
|---|---|---|---|
| **1 (rectora)** | **Evaluabilidad**: cada etapa del buscador se activa por configuración y cada número es reproducible | El entregable es la tabla de resultados. Cuando dos decisiones chocan, gana la que deja medir | Prueba de paridad: la variante `served` del laboratorio y la API devuelven los mismos 10 primeros momentos para todo el conjunto dorado de desarrollo (0 diferencias) |
| 2 | Privacidad del **corpus privado** | Voz e imagen de terceros sin consentimiento para publicar | Prueba: pedir un proveedor alojado para un corpus privado lanza error; verificación que falla si hay medios o transcripciones versionados |
| 3 | Eficiencia de costo | Presupuesto cercano a cero y demo público | Prueba: con el tope alcanzado no hay llamada al generador; costo medio por consulta ≤ 0,002 USD en la suite de desarrollo |
| 4 | Instalabilidad | "Un comando" es lo que un revisor prueba | Tarea de integración continua: `docker compose up -d --wait` y la suite `smoke` pasan en una máquina limpia |
| 5 | Rendimiento (latencia de consulta) | Una búsqueda que tarda más que arrastrar la barra no sirve | p95 ≤ 6 s en caliente, medido por el cliente del harness |
| 6 | Sustituibilidad de proveedores | Precios e identificadores de modelos cambian el 1 dic 2026 y el 1 ene 2027 ([Gemini](https://aistudio.google.com/docs/pricing), [AI Search](https://developers.cloudflare.com/ai-search/platform/limits-pricing/)) | Regla de importaciones: solo `api/src/providers/**` y `py/clipcite/providers/**` nombran un proveedor; 0 violaciones |

Disponibilidad, escalabilidad y elasticidad no están en la lista a propósito: con decenas de consultas diarias no influyen en la estructura.

### Árbol de utilidad

```
Utilidad
├── Evaluabilidad
│   ├── Activar/desactivar una etapa sin tocar código ──── (A, A)
│   └── Regenerar la tabla con un comando ───────────────── (A, M)
├── Privacidad
│   └── Corpus privado nunca sale del equipo ────────────── (A, A)
├── Costo
│   ├── Tope diario que no se puede superar ─────────────── (A, M)
│   └── Costo por consulta ≤ 0,002 USD ──────────────────── (M, M)
├── Instalabilidad
│   └── Un comando, sin claves de pago ──────────────────── (A, M)
├── Rendimiento
│   └── p95 ≤ 6 s en caliente ───────────────────────────── (M, M)
└── Sustituibilidad
    └── Cambiar de modelo generador en menos de 1 hora ──── (M, B)
```

### Escenarios de calidad para las hojas (A, A)

- **Evaluabilidad.** El autor *(fuente)* ejecuta el harness con una variante que desactiva el reordenamiento *(estímulo)* sobre el servicio local con el conjunto dorado de desarrollo *(entorno)* contra la ruta de consulta *(artefacto)*; el servicio aplica esa configuración solo a esas peticiones autenticadas con la credencial de evaluación y devuelve el rastro por etapa *(respuesta)*; la variante se añade creando una entrada de configuración, sin cambios en el código de la ruta, y dos ejecuciones seguidas dan métricas de recuperación idénticas *(medida)*.
- **Privacidad.** Un comando de indexación *(fuente)* solicita embeddings a un proveedor alojado *(estímulo)* mientras el corpus activo es privado *(entorno)* a través del registro de proveedores *(artefacto)*; el registro rechaza la solicitud antes de abrir ninguna conexión *(respuesta)*; 0 bytes del corpus privado salen del equipo, verificado por una prueba que sustituye el transporte de red y cuenta llamadas *(medida)*.

## 3. Estilo

**Decisión: canalización por lotes en local más un servicio de consulta monolítico modular, unidos por el esquema del índice como contrato.**

Hay dos cuantos de despliegue y solo dos:

1. **Canalización de indexación** (Python, línea de comandos, corre en el portátil con GPU). Produce el índice.
2. **Servicio de consulta** (TypeScript en Cloudflare Workers, con la interfaz web como recursos estáticos del mismo despliegue). Lee el índice, redacta respuestas, guarda perfiles y rastros.

Comparten una base PostgreSQL. La canalización escribe las tablas del índice; el servicio las lee y es el único que escribe las tablas de estudiantes y rastros. El harness de evaluación no es un tercer cuanto: es un cliente HTTP del servicio más un laboratorio que usa las mismas tablas.

| Criterio | Este proyecto | Veredicto |
|---|---|---|
| Tamaño del equipo | 1 persona | Un solo despliegue en línea; nada de servicios |
| Independencia de despliegue | La indexación corre donde está la GPU; la consulta, donde es gratis y siempre encendida | Dos cuantos, no más |
| Consistencia | El índice se reemplaza por video en una transacción; no hay escrituras concurrentes sobre el mismo dato | Una base relacional |
| Madurez operativa | Sin guardia | Plataforma sin servidores, sin procesos propios que vigilar |

### Alternativas consideradas

| Alternativa | Por qué no |
|---|---|
| Todo en Cloudflare (D1 + Vectorize + AI Search) | Vectorize no tiene búsqueda léxica y limita topK a 50 con metadatos ([límites](https://developers.cloudflare.com/vectorize/platform/limits/)); el híbrido gestionado vive en AI Search, que oculta fragmentación, fusión y reordenamiento, incluye 1.000 consultas al mes y empieza a facturar el 1 de diciembre de 2026 ([AI Search](https://developers.cloudflare.com/ai-search/platform/limits-pricing/)). Oculta justo lo que hay que medir. Queda como posible línea base futura, no como sistema |
| Servicio en Go con recuperador escrito a mano | Es el lenguaje más fuerte del autor, pero exige un anfitrión siempre encendido y gratuito que no se identificó, y duplicaría la lógica de recuperación entre Go y el laboratorio en Python. Se renuncia a Go; el recuperador vive en SQL y lo comparten ambos lados (ADR-0003) |
| Todo en Python (servicio con modelos locales en un servidor) | Un servidor con GPU o CPU suficiente para servir modelos no cabe en presupuesto cero |
| Agente que busca con herramientas como única ruta | Más tokens y latencia por consulta y más difícil de medir por etapa. Se incluye como variante de la tabla (single-shot frente a herramienta del tutor), no como arquitectura |

## 4. Diagramas

### Contexto

```mermaid
C4Context
    title Contexto — clipcite
    Person(student, "Estudiante", "Pregunta, repasa, responde quizzes")
    Person(author, "Autor / dueño del corpus", "Indexa video y ejecuta la evaluación")
    Person(reviewer, "Revisor", "Prueba el demo, lee la tabla")
    System(clipcite, "clipcite", "Búsqueda citada dentro de clases grabadas")
    System_Ext(videohost, "Origen del video público", "Reproduce el video con salto a un segundo")
    System_Ext(inference, "Inferencia alojada", "Embeddings de consulta, reordenamiento, generación")
    System_Ext(recordings, "Grabaciones del autor", "Archivos locales; nunca se publican")

    Rel(student, clipcite, "Pregunta y estudia", "HTTPS")
    Rel(reviewer, clipcite, "Prueba el demo", "HTTPS")
    Rel(author, clipcite, "Indexa y evalúa", "CLI")
    Rel(clipcite, inference, "Solo corpus público", "HTTPS")
    Rel(clipcite, videohost, "Enlaza al segundo citado", "URL")
    Rel(author, recordings, "Lee en local", "Sistema de archivos")
```

### Contenedores

```mermaid
C4Container
    title Contenedores — clipcite
    Person(student, "Estudiante")
    Person(author, "Autor")
    System_Ext(inference, "Inferencia alojada", "Workers AI / API de LLM")
    System_Ext(videohost, "Origen del video")

    Container_Boundary(local, "Portátil del autor (GPU 8 GB)") {
        Container(pipeline, "Canalización de indexación", "Python, CLI", "ASR, diapositivas, OCR, alineación, embeddings, grafo")
        Container(lab, "Harness y laboratorio", "Python, CLI", "Métricas, variantes, jueces, informes")
        ContainerDb(localdb, "PostgreSQL local", "pgvector", "Corpus público y privado")
        ContainerDb(files, "data/", "Sistema de archivos", "Medios, transcripciones, fotogramas. Sin versionar")
    }
    Container_Boundary(cloud, "Demo público") {
        Container(web, "Interfaz web", "React, recursos estáticos", "Pregunta, citas, reproductor, quizzes")
        Container(api, "Servicio de consulta", "TypeScript, Cloudflare Worker", "Recuperación, respuesta citada, tutor, presupuesto")
        ContainerDb(clouddb, "PostgreSQL alojado", "pgvector", "Solo corpus público, perfiles y rastros")
        ContainerDb(thumbs, "Miniaturas", "Almacén de objetos", "Fotogramas de videos con licencia abierta")
    }

    Rel(author, pipeline, "Ejecuta", "CLI")
    Rel(pipeline, files, "Lee y escribe", "Archivos")
    Rel(pipeline, localdb, "Carga el índice", "SQL")
    Rel(pipeline, clouddb, "Exporta solo el corpus público", "SQL")
    Rel(lab, api, "Evalúa por HTTP", "JSON/HTTPS")
    Rel(lab, localdb, "Lee el índice", "SQL")
    Rel(student, web, "Usa", "HTTPS")
    Rel(web, api, "Consulta", "JSON/HTTPS")
    Rel(api, clouddb, "Lee índice, escribe rastros y perfiles", "SQL")
    Rel(api, inference, "Embebe, reordena, genera", "HTTPS")
    Rel(web, thumbs, "Carga miniaturas", "HTTPS")
    Rel(web, videohost, "Incrusta el reproductor", "iframe")
```

### Canalización de indexación

```mermaid
flowchart LR
    V[Video] --> A[Audio 16 kHz]
    V --> F[Fotogramas a 1 fps]
    A --> ASR[Transcripción con tiempo por palabra]
    F --> SB[Detección de cambios de diapositiva]
    SB --> KF[Fotograma clave por diapositiva]
    KF --> OCR[Texto de diapositiva]
    ASR --> AL[Constructor de momentos]
    SB --> AL
    OCR --> AL
    AL --> CTX[Encabezado de contexto por momento]
    CTX --> ET[Embedding de texto]
    KF --> EI[Embedding de imagen]
    ET --> L[Carga transaccional por video]
    EI --> L
    AL --> L
    L --> DB[(PostgreSQL)]
    DB --> G[Extracción de conceptos]
    G --> DB
```

Cada etapa lee y escribe archivos en `data/<corpus>/<video>/` y es una función de (entrada, versión de la etapa) a salida; la clave de caché es la huella SHA-256 del video más la versión de la etapa. Repetir una etapa sin cambios no hace trabajo (FR-5). Solo un modelo ocupa la GPU a la vez.

### Consulta

```mermaid
sequenceDiagram
    autonumber
    actor S as Estudiante
    participant W as Web
    participant A as Servicio de consulta
    participant D as PostgreSQL
    participant I as Inferencia alojada

    S->>W: Escribe la pregunta
    W->>A: POST /v1/ask
    A->>D: Cuota del visitante y gasto del día
    alt Cuota superada
        A-->>W: 429 con Retry-After
    else Dentro de cuota
        A->>I: Embedding de la pregunta
        A->>D: search_moments (léxico + denso, RRF)
        opt Reordenamiento activo
            A->>I: Reordenar 30 candidatos
        end
        alt Evidencia bajo el umbral
            A-->>W: 200 abstained=true + momentos cercanos
        else Presupuesto agotado o proveedor caído
            A-->>W: 200 degraded=true (modo extractivo)
        else Camino normal
            A->>I: Generar con 8 momentos
            A->>A: Validar que cada cita exista entre los recuperados
            A->>D: Guardar rastro (etapas, tokens, costo)
            A-->>W: 200 respuesta + citas
        end
    end
    W-->>S: Respuesta, miniaturas, enlace al segundo
```

### Modelo de datos

```mermaid
erDiagram
    CORPUS ||--o{ VIDEO : contiene
    VIDEO ||--o{ SLIDE : muestra
    VIDEO ||--o{ MOMENT : "se divide en"
    SLIDE ||--o{ SLIDE_INTERVAL : "aparece en"
    SLIDE ||--o{ MOMENT : "en pantalla durante"
    CORPUS ||--o{ CONCEPT : define
    CONCEPT ||--o{ CONCEPT_MENTION : "aparece en"
    MOMENT ||--o{ CONCEPT_MENTION : menciona
    CONCEPT ||--o{ CONCEPT_EDGE : "prerrequisito de"
    MOMENT ||--o{ CONCEPT_EDGE : evidencia
    STUDENT ||--o{ STUDENT_EVENT : registra
    CONCEPT ||--o{ QUIZ_ITEM : evalua
    MOMENT ||--o{ QUIZ_ITEM : sustenta

    CORPUS {
        bigint id PK
        text slug UK
        text visibility "public | private"
        text title
    }
    VIDEO {
        bigint id PK
        bigint corpus_id FK
        text slug
        text source_url
        text license
        text attribution
        numeric duration_s
        text content_sha256 UK
    }
    SLIDE {
        bigint id PK
        bigint video_id FK
        int idx
        text keyframe_key
        text ocr_text
        tsvector tsv
    }
    SLIDE_INTERVAL {
        bigint id PK
        bigint slide_id FK
        numeric t_start_s
        numeric t_end_s
    }
    MOMENT {
        bigint id PK
        bigint video_id FK
        bigint slide_id FK "nullable"
        numeric t_start_s
        numeric t_end_s
        text text
        text context_header
        tsvector tsv
        halfvec embedding "1024 dim"
        text embedding_model
    }
    CONCEPT {
        bigint id PK
        bigint corpus_id FK
        text slug
        text name
        text definition
    }
    CONCEPT_MENTION {
        bigint concept_id FK
        bigint moment_id FK
        text role "defines | uses | example"
    }
    CONCEPT_EDGE {
        bigint from_concept FK
        bigint to_concept FK
        bigint evidence_moment_id FK
        numeric confidence
    }
    STUDENT {
        uuid id PK
        text token_hash UK
        timestamptz last_seen_at
    }
    STUDENT_EVENT {
        bigint id PK
        uuid student_id FK
        text kind "question | quiz_attempt"
        bigint concept_id FK "nullable"
        boolean correct "nullable"
        jsonb payload
    }
    QUIZ_ITEM {
        bigint id PK
        bigint concept_id FK
        bigint moment_id FK
        text stem
        jsonb options
        int answer_idx
        boolean validated
    }
```

Fuera del diagrama, tablas operativas: `query_trace` (identificador de petición, variante, milisegundos por etapa, tokens, costo, `degraded`, `abstained`, texto de la pregunta con purga a 30 días), `usage_daily` (día, consultas, costo), `rate_bucket` (huella de IP con sal diaria, ventana, cuenta), `quiz` y `quiz_attempt`, `idempotency_key`, `schema_migrations`.

## 5. Módulos y fronteras

| Módulo | Vive en | Es dueño de | Interfaz pública |
|---|---|---|---|
| **Ingesta** | `py/clipcite/ingest/` | Audio, fotogramas, transcripción, OCR | `transcribe(media, lang) -> Transcript`, `sample_frames(media, fps)`, `ocr_slide(image) -> str` |
| **Alineación** (núcleo funcional, sin E/S) | `py/clipcite/align/` | Fronteras de diapositiva, construcción de momentos | `detect_boundaries(distances, fps, threshold, min_hold_s) -> list[float]`, `build_moments(words, segments, slide_intervals, max_s, min_s) -> list[Moment]` |
| **Índice** | `py/clipcite/index/`, `db/migrations/` | Esquema, carga por video, exportación | `load_video(dsn, bundle_dir) -> int`, `export_corpus(dsn, slug, out)`, función SQL `search_moments` |
| **Corpus** | `py/clipcite/corpus/`, `corpora/` | Manifiesto, compuerta de licencias, visibilidad | `check_manifest(path) -> list[Problem]`, `corpus_visibility(slug)` |
| **Proveedores** | `py/clipcite/providers/`, `api/src/providers/` | Único lugar que nombra un proveedor o modelo | `Embedder`, `Reranker`, `Generator`; `get_embedder(name, visibility)` |
| **Grafo** | `py/clipcite/graph/` | Extracción de conceptos y prerrequisitos | `extract_concepts(moments) -> ConceptGraph` |
| **Recuperación** | `api/src/retrieval/` | Ejecutar una variante: embeber, `search_moments`, reordenar | `retrieve(question, pipeline, scope) -> MomentHit[]` |
| **Respuesta** | `api/src/answer/` | Prompt, validación de citas, abstención, modo extractivo | `answer(question, hits, budget) -> AnswerResult`, `validateCitations(text, hits) -> CitationCheck` |
| **Presupuesto** | `api/src/budget/` | Cuota por visitante, gasto diario, tabla de precios | `checkQuota(ipHash)`, `checkBudget()`, `recordUsage(trace)` |
| **Tutor** | `api/src/tutor/` | Perfiles, quizzes, progreso, bucle con herramientas | `weakConcepts(events) -> ConceptScore[]` (pura), `runTurn(message, student, caps)` |
| **Evaluación** | `py/clipcite/evals/`, `evals/` | Conjunto dorado, métricas, variantes, jueces, informes | `tiou`, `recall_at_k`, `mrr`, `ndcg_at_k`; CLI `clipcite-eval` |

Relaciones entre contextos:

- **Índice → Recuperación y Evaluación: lenguaje publicado.** El esquema del índice y la firma de `search_moments` son el contrato. Cambiarlos es una migración numerada.
- **Proveedores externos → resto: capa anticorrupción.** Ningún módulo fuera de `providers` conoce nombres de modelos, formatos de petición ni precios.
- **Corpus → Proveedores: regla de control.** `get_embedder` y sus equivalentes reciben la visibilidad del corpus y rechazan adaptadores alojados para corpus privados. No es una convención: es la única vía para obtener un adaptador.
- **Evaluación → Servicio: cliente conforme.** El harness usa la API pública; lo único especial es la credencial de evaluación que permite elegir variante.

## 6. Recuperación y respuesta

**Unidad.** Se busca y se cita por momento (ADR-0001). El texto que se embebe y se indexa léxicamente es `context_header + text`, donde el encabezado es determinista: título del curso, título de la clase y primera línea del texto de la diapositiva. No lo redacta un modelo; la variante con encabezado redactado por modelo es una fila posible de la tabla, no el punto de partida.

**Función `search_moments`** (SQL, una sola implementación):

```
search_moments(p_corpus text, p_query text, p_qvec halfvec(1024), p_k int,
               p_use_lexical boolean, p_use_dense boolean, p_use_slide_text boolean,
               p_video_id bigint default null)
returns table(moment_id bigint, rrf_score double precision, lex_rank int, dense_rank int, slide_rank int)
```

- Pata léxica: búsqueda de texto completo de PostgreSQL con configuración `spanish` sobre `moment.tsv`; basta con que el momento tenga uno de los términos de la pregunta, y `ts_rank` pone primero los que tienen más y más veces. No es BM25; la tabla la nombra "léxica (FTS)" para no atribuirle lo que no es.
- Pata densa: distancia coseno exacta sobre `moment.embedding`. Sin índice aproximado: con menos de 10.000 filas el recorrido completo es exacto y tarda milisegundos. Se añade un índice HNSW cuando una tabla pase de 50.000 filas, no antes.
- Pata de texto de diapositiva: texto completo sobre `slide.tsv`, proyectado a los momentos de esa diapositiva.
- Fusión: Reciprocal Rank Fusion con k = 60, 50 candidatos por pata.

**Etapas después de SQL**, todas activables en el objeto `pipeline` de la petición: reordenamiento de los 30 primeros a 8; expansión por grafo (añade los momentos que definen los prerrequisitos de los conceptos mencionados); generación con esos 8.

**Generación.** El prompt (versionado en `api/prompts/answer.v1.md`) recibe los momentos numerados como datos delimitados y exige que cada oración termine en marcas `[n]`. La salida pasa por `validateCitations`: toda marca debe corresponder a un momento entregado y toda oración debe llevar al menos una; si falla, se devuelve el modo extractivo (FR-11). La **abstención** se decide antes de generar si la mejor puntuación de reordenamiento queda bajo un umbral ajustado en desarrollo, y también si el generador devuelve el marcador `NO_EVIDENCE` (FR-12).

**Recuperación visual** (ADR-0005). Tres brazos sobre las mismas preguntas:

| Brazo | Cómo | Dónde corre | Estado en el demo |
|---|---|---|---|
| OCR + texto | Texto de diapositiva en la pata léxica y en el embedding de texto | Canalización y SQL | Sí, es el brazo por defecto |
| Imagen, vector único | Un embedding por diapositiva con un modelo imagen-texto multilingüe | Canalización; consulta exacta en SQL | Solo si gana por el criterio de la ADR |
| Imagen, interacción tardía | Multivector por diapositiva, puntuación MaxSim | Solo laboratorio, en la GPU local | No en v1: se reporta, no se sirve |

Candidatos para interacción tardía, por ajuste a 8 GB: ColModernVBERT, 250 millones de parámetros, licencia MIT, 128 dimensiones por vector, etiquetado solo para inglés en su ficha ([ficha](https://huggingface.co/ModernVBERT/colmodernvbert)); ColQwen2 v1.0, listado con 2.200 millones de parámetros ([sbert.net](https://sbert.net/docs/multi_vector_encoder/pretrained_models.html), visto en resumen de búsqueda), entrenado con datos en inglés. No se encontró ninguna cifra publicada de VRAM para estos modelos: se mide. jina-embeddings-v4 queda fuera por tamaño (3.800 millones de parámetros) y por licencia no comercial ([ficha](https://huggingface.co/jinaai/jina-embeddings-v4), visto en resumen de búsqueda).

## 7. API

REST, prefijo `/v1`, contrato primero en `api/openapi.yaml`. Un solo sobre de error, nunca 200 con error:

```ts
interface ApiError { error: { code: string; message: string; details?: object } }
```

| Método y ruta | Qué hace | Notas |
|---|---|---|
| `GET /v1/health` | Estado y versión del índice | Sin llamada a proveedores |
| `GET /v1/corpora` · `GET /v1/corpora/{slug}/videos` | Cursos y clases, con licencia y atribución | Solo corpus públicos |
| `POST /v1/ask` | `{question, corpus, video_id?}` → `{answer, citations[], moments[], abstained, degraded, trace_id, usage}` | `pipeline` solo con `X-Eval-Token` válido |
| `GET /v1/concepts?corpus=` · `GET /v1/concepts/{slug}` | Conceptos, prerrequisitos, momentos | |
| `POST /v1/students` | Crea un perfil; devuelve la credencial una sola vez | 201 |
| `GET /v1/students/me/progress` · `DELETE /v1/students/me` | Progreso por concepto; borrado total | `Authorization: Bearer <credencial>` |
| `POST /v1/quizzes` | `{corpus, concept?}` → quiz con ítems sin clave | Prioriza conceptos débiles |
| `POST /v1/quizzes/{id}/attempts` | Registra respuestas y devuelve claves con cita | Requiere `Idempotency-Key` |
| `POST /v1/tutor/turns` | `{message, corpus}` → `{reply, citations[], tool_trace[]}` | Tope de 6 pasos por turno |

Códigos de error estables: `VALIDATION_FAILED` (400), `UNAUTHORIZED` (401), `NOT_FOUND` (404), `IDEMPOTENCY_CONFLICT` (409), `RATE_LIMITED` (429, con `Retry-After`), `UPSTREAM_UNAVAILABLE` (503). El presupuesto agotado no es un error: es `degraded: true`.

**Idempotencia.**

| Operación | Clave | Almacén y vigencia | Repetición |
|---|---|---|---|
| Indexar un video | Huella del contenido + versión de etapa | Archivos de etapa; reemplazo transaccional por video en la base | Misma entrada: sin trabajo ni filas nuevas |
| `POST /v1/quizzes/{id}/attempts` | Cabecera `Idempotency-Key` | Tabla `idempotency_key`, escrita en la misma transacción que el intento; 24 h | Misma clave y cuerpo: respuesta original. Misma clave, otro cuerpo: 409 |
| `POST /v1/ask`, `POST /v1/tutor/turns` | Ninguna | — | Repetir crea otro rastro y consume cuota; no altera el progreso |
| `POST /v1/students` | Ninguna | — | Repetir crea otro perfil vacío; se acepta |
| `DELETE /v1/students/me` | La credencial | — | Segunda llamada: 401 |

## 8. Fallos y degradación

| Punto de integración | Tiempo máximo | Si falla |
|---|---|---|
| Embedding de la consulta | 3 s | Se continúa solo con la pata léxica; `degraded: true` |
| Reordenamiento | 3 s | Se omite la etapa; se usan los 8 primeros de la fusión |
| Generación | 12 s, un reintento solo ante error de red | Modo extractivo |
| Base de datos (puede estar en reposo: la capa gratuita de Neon suspende el cómputo tras 5 minutos sin actividad, [Neon](https://neon.com/pricing)) | 10 s en la primera consulta | 503 `UPSTREAM_UNAVAILABLE`; la interfaz reintenta una vez |
| Origen del video | No lo llama el servicio | La cita conserva texto y miniatura |

**Zona de deformación:** se sacrifica el texto redactado; se conservan la recuperación y las citas. El modo extractivo es a la vez respuesta al tope de gasto, al fallo del generador y a la ejecución local sin claves.

## 9. Costo

Cálculo propio a partir de precios publicados; SM-5 lo reemplaza por la medición.

| Etapa | Supuesto de tamaño | Precio de referencia | Costo por consulta |
|---|---|---|---|
| Embedding de la consulta | 30 tokens | 0,012 USD por millón, `qwen3-embedding-0.6b` en Workers AI ([precios](https://developers.cloudflare.com/workers-ai/platform/pricing/)) | despreciable |
| Reordenamiento | 30 candidatos × 200 tokens | 0,003 USD por millón, `bge-reranker-base` (misma página) | ≈ 0,00002 USD |
| Generación, opción A | 2.500 de entrada, 300 de salida | 0,045 / 0,384 USD por millón, `llama-3.1-8b-instruct-fp8-fast` (misma página) | ≈ 0,00023 USD |
| Generación, opción B | igual | 0,25 / 1,50 USD por millón, Gemini 3.1 Flash-Lite ([precios](https://aistudio.google.com/docs/pricing)) | ≈ 0,0011 USD |

La capa gratuita de Workers AI son 10.000 neuronas al día ([precios](https://developers.cloudflare.com/workers-ai/platform/pricing/)); una respuesta de ese tamaño con la opción A consume del orden de 19 neuronas, es decir, unas 500 respuestas diarias. El tope propio se fija en 300 respuestas redactadas al día y 20 preguntas por visitante al día. La calidad en español de estos modelos no está medida: el generador se elige con una comparación de tres candidatos sobre 30 preguntas (experimento E6 del plan de evaluación).

Indexar es gratis en dinero y caro en tiempo: corre en la GPU local. Los embeddings del corpus público se calculan con el mismo modelo alojado que embebe las consultas, para que índice y consulta compartan espacio vectorial exacto; 25 horas de clase son del orden de 400.000 tokens, menos de un centavo.

## 10. Reglas transversales

- **Núcleo funcional, borde imperativo.** Alineación, fusión, métricas, validación de citas y progreso del estudiante son funciones puras sin E/S. Todo lo que toca disco, GPU, red o base vive en el borde.
- **Un solo lugar por decisión.** La recuperación híbrida existe una vez (SQL). Las reglas de momento existen una vez (`align/moments.py`). Los precios existen una vez (`api/src/budget/pricing.ts`, con fecha de verificación por entrada).
- **Configuración validada al arrancar.** Variables de entorno con esquema; si falta algo, el proceso no arranca.
- **Nombres de dominio.** Prohibidos `utils`, `helpers`, `common`. Los módulos se llaman como en la tabla de la sección 5.
- **Tiempos en segundos con decimales**, relativos al inicio del video, en todo el sistema. Fechas en UTC.
- **Prompts como código:** archivos versionados con sufijo de versión; cambiar un prompt exige ejecutar la suite de desarrollo.
- **Modelos fijados** por identificador exacto en un único archivo de configuración por lado; cambiar un modelo es un cambio de dependencia con su ejecución de evaluación.
- **Cadenas de interfaz externalizadas** en un catálogo `es`, aunque solo haya un idioma.

## 11. Columna de decisiones

### AD-1 — El momento es la unidad de búsqueda, de cita y de etiqueta
- **Vincula:** FR-4, FR-8, FR-11, esquema, conjunto dorado. **Evita:** que cada etapa trocee a su manera. **Regla:** nada se indexa ni se cita por otra unidad; las etiquetas son intervalos de tiempo, independientes del troceo. (ADR-0001)

### AD-2 — PostgreSQL con pgvector es el único almacén; la recuperación híbrida vive en una función SQL
- **Vincula:** todos los módulos que leen el índice. **Evita:** dos implementaciones de la fusión. **Regla:** servicio y laboratorio llaman a `search_moments`; ninguno reimplementa patas ni fusión. (ADR-0002)

### AD-3 — Indexación en Python local; consulta en un Worker de TypeScript
- **Vincula:** estructura del repositorio, despliegue. **Evita:** un tercer lenguaje y un servidor que mantener. **Regla:** ningún modelo se ejecuta en el servicio de consulta; todo modelo en línea es una llamada a un proveedor. (ADR-0003)

### AD-4 — Frontera dura entre corpus público y privado
- **Vincula:** FR-6, FR-7, proveedores, exportación, repositorio. **Evita:** fuga de grabaciones de terceros. **Regla:** la visibilidad del corpus decide qué adaptadores existen; la base alojada solo recibe corpus públicos. (ADR-0004)

### AD-5 — Recuperación visual: OCR más texto por defecto; imagen solo si gana
- **Vincula:** FR-9, US-4, tamaño del índice. **Evita:** servir un modelo visual sin evidencia. **Regla:** un brazo visual entra al demo solo si cumple el criterio de promoción. (ADR-0005)

### AD-6 — Perfiles seudónimos sin cuentas
- **Vincula:** FR-17, FR-21, modelo de amenazas. **Evita:** construir autenticación y guardar datos identificativos. **Regla:** el servicio nunca pide ni guarda correo, nombre o contraseña. (ADR-0006)

### AD-7 — Lo determinista decide; el modelo redacta
- **Vincula:** FR-11, FR-18, FR-19, FR-20. **Evita:** que un modelo decida qué es cita válida, qué concepto es débil o cuánto se gasta. **Regla:** validación de citas, selección de conceptos para un quiz, topes y cuotas son código; el modelo solo produce texto que ese código acepta o rechaza.

| Capacidad | Vive en | Gobernada por |
|---|---|---|
| Troceo en momentos | `py/clipcite/align/` | AD-1 |
| Recuperación híbrida | `db/migrations/`, `api/src/retrieval/` | AD-2 |
| Acceso a proveedores | `*/providers/` | AD-3, AD-4 |
| Brazos visuales | `py/clipcite/index/`, laboratorio | AD-5 |
| Perfiles y progreso | `api/src/tutor/` | AD-6, AD-7 |
| Citas y abstención | `api/src/answer/` | AD-7 |

## 12. Lo que deliberadamente no se construye todavía

- Índices vectoriales aproximados (HNSW, IVF): el recorrido exacto basta hasta 50.000 filas.
- Base de grafos: el grafo de conceptos son tres tablas.
- Colas, trabajadores en segundo plano o flujos de trabajo en la nube: la indexación es un comando local.
- Subida de video, cuentas, pagos, multiinquilino.
- Respuesta en flujo.
- Marco de orquestación para el tutor: el bucle se escribe directamente contra la API del proveedor, con menos de diez herramientas.
- Afinado de modelos.
- Caché de respuestas: se mide primero cuántas preguntas se repiten.
- Diarización, corrección de transcripciones, lectura de pizarra física.

## 13. Aplazado

- Controlador de base de datos del Worker en local y en la nube — se decide en la primera tarea que toca la base (Q-4); lo fuerza el esqueleto andante.
- Dónde viven las miniaturas (almacén de objetos o recursos estáticos) — se decide al desplegar el esqueleto (Q-5).
- Modelo generador del demo — lo decide el experimento E6.
- Generación local para el corpus privado — solo si US-8 necesita respuestas redactadas y no solo métricas de recuperación (Q-7).
