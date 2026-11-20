# clipcite — calidad, fiabilidad y estrategia de pruebas

Fecha: 2026-11-19. Los comandos están escritos para una consola POSIX (Git Bash en Windows) y se crean en la tarea T-001. Hasta entonces son el contrato de lo que T-001 debe dejar funcionando, no comandos ya ejecutados.

## 1. Los cuatro niveles de validación

| Nivel | Qué prueba | Comando | Cuándo |
|---|---|---|---|
| **L1 — Sintaxis y estilo** | Los archivos están bien formados y cumplen las reglas | `pnpm check` (equivale a `uv run ruff check . && uv run ruff format --check . && uv run mypy py && pnpm -r lint && pnpm -r typecheck && uv run lint-imports && uv run python scripts/check_no_media.py`) | Tras cada cambio de archivo |
| **L2 — Unidad** | La lógica es correcta en aislamiento | `pnpm test` (equivale a `uv run pytest -m "not gpu and not integration and not live" && pnpm -r test`) | Tras cada unidad de trabajo |
| **L3 — Integración** | Las piezas funcionan juntas contra un PostgreSQL real | `docker compose up -d --wait db && uv run clipcite db migrate && uv run pytest -m integration && pnpm --filter api test:integration` | Antes de dar una tarea por hecha |
| **L4 — Dominio** | El sistema hace lo que promete: evaluación con compuerta, recorrido en navegador, auditoría | `docker compose up -d --wait && uv run clipcite-eval run --suite public-dev --pipeline lexical-moments --target http://localhost:8787 --gate && pnpm --filter web test:e2e && uv run pip-audit && pnpm audit --audit-level=high` | Antes de cerrar un hito |

Las pruebas marcadas `gpu` (transcripción real, embeddings de imagen) corren solo en el portátil del autor: `uv run pytest -m gpu`. No bloquean la integración continua; bloquean el cierre de la tarea que las introduce. Las marcadas `live` llaman a un proveedor real con clave (`uv run pytest -m live`) y tampoco corren en integración continua.

## 2. Pruebas por componente

Escala de criticidad: NINGUNA, BAJA, MEDIA, MEDIA-ALTA, ALTA. En este proyecto ALTA no significa dinero: significa "si esto falla en silencio, los números publicados son falsos o se fuga el corpus privado".

| Componente | Criticidad | Tipos activos | Cobertura | Desarrollo guiado por pruebas |
|---|---|---|---|---|
| **Métricas de evaluación** (`evals/metrics.py`: solapamiento temporal, Recall@k, MRR, nDCG) | ALTA | Unidad; basadas en propiedades (el solapamiento es simétrico y está en [0,1]; Recall@k no decrece con k; un ordenamiento perfecto da nDCG = 1) | 90 % de ramas; pruebas de mutación sobre el módulo | Obligatorio |
| **Alineación** (`align/boundaries.py`, `align/moments.py`) | ALTA | Unidad; basadas en propiedades (partición sin solapes, toda palabra en un momento, duración ≤ 90 s, ningún momento cruza una frontera) | 90 % de ramas | Obligatorio |
| **Frontera de corpus** (registro de proveedores, exportación, verificación del repositorio) | ALTA | Unidad; integración con transporte sustituido | 90 % de ramas | Obligatorio |
| **Validación de citas y abstención** (`api/src/answer/`) | ALTA | Unidad con tabla de casos: cita inexistente, oración sin cita, marca duplicada, salida con HTML, marcador `NO_EVIDENCE` | 90 % de ramas | Obligatorio |
| **Presupuesto y cuota** (`api/src/budget/`) | MEDIA-ALTA | Unidad; integración contra PostgreSQL (cuota superada, tope alcanzado, cambio de día) | 80 % de ramas | Obligatorio |
| **Progreso del estudiante** (`api/src/tutor/progress.ts`) | MEDIA-ALTA | Unidad; basadas en propiedades (el orden de los eventos del mismo instante no altera el resultado; más fallos nunca mejoran la puntuación) | 80 % de ramas | Obligatorio |
| **Función SQL `search_moments`** | MEDIA-ALTA | Integración sobre un fixture con ordenamiento conocido, por cada combinación de patas | Por criterio de aceptación | Prueba antes de la migración |
| **Rutas HTTP** | MEDIA-ALTA | Unidad de manejadores; integración; validación de respuestas contra `api/openapi.yaml`; humo tras desplegar | 80 % de ramas | Para rutas de perfil |
| **Etapas de ingesta con modelo** (transcripción, OCR, embeddings) | MEDIA | Unidad sobre el normalizador de salidas con fixtures grabados; una prueba `gpu` por etapa sobre un clip de 60 s | 70 % de ramas en el código propio | No |
| **Carga y exportación del índice** | MEDIA-ALTA | Integración: cargar dos veces el mismo paquete no cambia los recuentos; exportar un corpus privado falla | 80 % de ramas | Sí |
| **Bucle del tutor** | MEDIA-ALTA | Unidad con un generador sustituido que emite llamadas a herramientas guionizadas: tope de pasos, herramienta desconocida, argumento inválido | 80 % de ramas | Sí |
| **Interfaz web** | MEDIA | Un recorrido de extremo a extremo: preguntar, ver la cita, pulsarla y comprobar que el reproductor salta; pruebas de componente para el estado reducido y la abstención; revisión automática de accesibilidad en esa página | Por criterio de aceptación | No |
| **Herramienta de etiquetado** | BAJA | Una prueba de componente del formato exportado | 60 % de líneas | No |
| **Documentos, configuración** | NINGUNA | Solo L1 | — | — |

**Contrato entre servicios: desactivado como tipo de prueba aparte.** Los dos clientes de la API (interfaz web y harness) viven en el mismo repositorio y se despliegan a la vez. Lo que sí se mantiene es la validación de cada respuesta de integración contra el esquema OpenAPI.

**Realismo de dependencias.** PostgreSQL real en contenedor para toda prueba de integración, nunca un sustituto en memoria: la búsqueda de texto en español y la aritmética de vectores son precisamente lo que hay que comprobar. Los proveedores de inferencia se sustituyen en L2 y L3 por adaptadores deterministas (un embebedor que deriva el vector de una huella del texto; un generador que devuelve respuestas guionizadas). Los proveedores reales solo aparecen en L4 y en las suites de evaluación.

**Omisiones deliberadas.** Sin pruebas de extremo a extremo más allá del recorrido único. Sin pruebas de mutación fuera de métricas y alineación. Sin pruebas de carga: la carga esperada es de decenas de consultas al día y la latencia la mide el harness. Sin pruebas de la calidad de modelos en L1-L3: eso es el plan de evaluación.

## 3. Las evaluaciones como pruebas

Las suites de evaluación son el nivel L4 del dominio y tienen su propio documento (`docs/evaluation-plan.md`). Lo que importa aquí es qué bloquea qué:

| Suite | Requiere | Bloquea |
|---|---|---|
| `smoke` (3 preguntas sobre el fixture sintético) | Nada | Toda integración |
| `public-dev` con la variante `lexical-moments` | El volcado del corpus público | Toda integración que toque recuperación, migraciones o prompts: Recall@5 no puede bajar más de 0,03 respecto al valor registrado en `evals/baselines.json` |
| `public-dev` con la variante servida | Claves del proveedor | Todo cambio de prompt, de modelo o de la ruta de consulta; se ejecuta a mano y se pega el resultado en la descripción del cambio |
| `public-test` | Claves | Nada: se ejecuta como máximo 5 veces en toda la vida del proyecto (SM-C2) y el contador vive en `evals/TEST_RUNS.md` |
| Suite adversaria | Claves | Cambios de prompt de respuesta |

## 4. Funciones de aptitud

Una por característica de arquitectura (`docs/architecture.md`, sección 2).

| Característica | Función de aptitud | Herramienta | Disparador | Umbral |
|---|---|---|---|---|
| Evaluabilidad | La variante `served` del laboratorio y la API devuelven los mismos 10 primeros momentos para cada pregunta de `public-dev` | `clipcite-eval parity` | Cambios en recuperación; cierre de hito | 0 diferencias |
| Evaluabilidad | Dos ejecuciones consecutivas de una variante sin generador dan métricas idénticas | `clipcite-eval run --repeat 2 --assert-stable` | Cierre de hito | Diferencia 0 |
| Privacidad | Pedir un adaptador alojado para un corpus privado lanza error y no abre conexiones | pytest | Cada integración | 0 llamadas |
| Privacidad | Ningún archivo versionado es un medio, una transcripción o un volcado | `scripts/check_no_media.py` | Antes de cada commit y en cada integración | 0 archivos |
| Costo | Con el tope alcanzado, la ruta de consulta no llama al generador | Prueba de integración | Cada integración | 0 llamadas |
| Costo | Costo medio por consulta en `public-dev` con la variante servida | Informe del harness | Cierre de hito | ≤ 0,002 USD |
| Instalabilidad | Desde un clon limpio, `docker compose up -d --wait` y la suite `smoke` pasan | Tarea de integración continua | Cada integración a la rama principal | Pasa en menos de 10 min |
| Rendimiento | p95 de extremo a extremo en `public-dev`, servicio en caliente, medido por el cliente | Informe del harness | Cierre de hito | ≤ 6 s |
| Sustituibilidad | Solo `api/src/providers/**` y `py/clipcite/providers/**` contienen nombres de proveedores o identificadores de modelo | `import-linter` y una regla de lint con lista de cadenas prohibidas | Cada integración | 0 violaciones |
| Vigencia (temporal) | Ninguna entrada de la tabla de precios tiene más de 60 días desde su verificación | `scripts/check_pricing_age.py` | Semanal | 0 entradas vencidas |

## 5. Reglas de código

Solo las que difieren del valor por defecto del lenguaje o que alguien discutiría.

- Funciones de 50 líneas como máximo; archivos de 400; complejidad ciclomática de 10; anidamiento de 3. Las hace cumplir el lint.
- Python: tipado estricto en `py/clipcite/align`, `evals` y `providers`; el resto, tipado gradual. Nada de `print` en el paquete: registro estructurado.
- TypeScript: modo estricto, sin `any`, sin promesas sin esperar.
- **Errores.** Dos familias: de dominio (entrada inválida, sin evidencia, cuota) y de sistema (red, base, proveedor). Los de dominio se devuelven como valor; los de sistema se capturan en el borde, se registran con el identificador de petición y la etapa, y se traducen al sobre de error o al modo reducido. Prohibido capturar y devolver vacío.
- **Tiempos.** Todo tiempo es un número de segundos desde el inicio del video. Prohibido mezclar milisegundos, fotogramas o cadenas `hh:mm:ss` fuera de la capa de presentación.
- **Aleatoriedad.** Toda semilla es explícita y se registra en el informe.
- **Comentarios.** Explican por qué. Los umbrales llevan al lado el experimento que los fijó.
- **Duplicación.** Se extrae a la tercera aparición, no antes.
- Los nombres de módulos son los de la tabla de módulos de la arquitectura; `utils`, `helpers` y `common` no existen.

**Lista de revisión propia**, antes de integrar y tras al menos una pausa: ¿cada punto de "Hecho cuando" tiene una prueba? ¿Cambió algo fuera de "Tocar solo"? ¿Hay un número nuevo en la tabla sin el comando que lo genera? ¿Hay texto de transcripción privada en una prueba, un registro o un informe? ¿Algún nombre de modelo fuera de `providers`?

## 6. Fiabilidad y operación

**Qué se promete.** Es un demo de una persona; se promete poco y se cumple.

| Indicador | Objetivo | Cómo se mide |
|---|---|---|
| Disponibilidad de la ruta de consulta en modo extractivo o mejor | 99 % mensual (unas 7 horas de margen) | Verificación programada cada día que ejecuta la suite `smoke` contra el demo |
| Latencia p95 en caliente | ≤ 6 s | Rastro por consulta y medición del cliente del harness |
| Primera consulta con la base en reposo | ≤ 12 s, reportada aparte | Verificación diaria, que casi siempre encuentra la base en reposo |
| Proporción de respuestas en modo reducido | ≤ 10 % semanal | `query_trace` |

**Política de margen de error.** Si la verificación diaria falla dos días en una semana, no se trabaja en ninguna tarea nueva hasta que pase tres días seguidos. Si la proporción de modo reducido supera 10 % una semana, la siguiente sesión se dedica a entender por qué. Decide el autor; no hay excepciones porque no hay a quién pedirlas.

**Señales.** Latencia por etapa, tráfico, errores por código y saturación, que aquí es fracción del presupuesto diario consumida. Todo sale de `query_trace` y de registros estructurados con identificador de petición, variante, etapa y duración. Sin texto de preguntas en los registros. Un panel no se construye: bastan tres consultas SQL guardadas en `docs/plan/README.md`.

**Patrones de estabilidad aplicados** (detalle en la arquitectura, sección 8): tiempo máximo en cada llamada remota; un único reintento y solo ante error de red; fallo rápido por cuota antes de gastar nada; modo extractivo como zona de deformación; estado estacionario mediante purga programada de rastros, cuotas y perfiles inactivos.

**Integración y despliegue.** Instalación congelada → L1 → L2 → L3 → auditoría → construcción → despliegue al demo desde la rama principal → suite `smoke` contra el demo. No hay entorno intermedio: el volumen no lo justifica y la plataforma permite volver a la versión anterior. Las migraciones se aplican antes del despliegue y solo añaden; renombrar o eliminar una columna se hace en dos entregas.

**Recuperación.** El corpus público se reconstruye desde el manifiesto y el volcado publicado. El corpus privado depende de los archivos originales del autor, cuya copia de seguridad es responsabilidad suya y queda fuera del repositorio. Los perfiles del demo no se respaldan (riesgo aceptado AR-1).

**Documentos obligatorios.** README con tabla de resultados y arranque en un comando; `api/openapi.yaml`; las ADR; `docs/eval/analisis-de-fallos.md`; el manifiesto del corpus con licencias.

## 7. Accesibilidad e idioma

La interfaz es pequeña y pública, así que el mínimo se cumple desde el principio: HTML semántico, todo operable por teclado, foco visible, contraste 4,5:1, texto alternativo en las miniaturas (el texto extraído de la diapositiva sirve para eso), y respeto a la preferencia de movimiento reducido. La cita es un enlace real, no un elemento con manejador de clic. La revisión automática corre en el recorrido de extremo a extremo; una pasada manual con lector de pantalla se hace una vez, antes de cerrar M3.

Las cadenas de la interfaz están en un catálogo `es`. No hay segundo idioma en v1.

## 8. Compuerta de la fase

- [x] Modelo de amenazas con responsables (`docs/security-baseline.md`).
- [x] Estrategia de pruebas por componente.
- [x] Niveles de validación escritos como comandos literales.
- [ ] Comandos ejecutados al menos una vez. Imposible antes de T-001; es la primera verificación de esa tarea.
