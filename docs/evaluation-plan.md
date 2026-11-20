# clipcite — plan de evaluación

Fecha: 2026-11-19. Ningún número de este documento es un resultado: las celdas dicen "pendiente" hasta que un comando las llene. Los umbrales de decisión están escritos antes de medir, a propósito.

## 1. Qué se quiere saber

1. ¿Cuánto aporta cada etapa (alineación por diapositiva, pata densa, texto de diapositiva, reordenamiento, grafo) sobre una búsqueda léxica simple en la transcripción?
2. Para lo que solo está en la diapositiva, ¿es mejor embeber la imagen o extraer el texto y buscarlo?
3. ¿La respuesta cita el minuto y la diapositiva correctos, y se abstiene cuando debe?
4. ¿Cuánto cuesta y cuánto tarda una consulta en cada variante?
5. ¿La memoria del tutor cambia lo que hace, de forma comprobable?

## 2. Referencias externas

No existe, que se haya encontrado, un conjunto público de preguntas sobre clases en español con tramo de tiempo y diapositiva. Lo más cercano:

| Conjunto | Qué es | Utilidad aquí | Fuente y nivel de verificación |
|---|---|---|---|
| CourseTimeQA | 52,3 horas, 902 consultas, seis cursos; tramos de tiempo y respuestas cortas de referencia; consultas generadas en parte con un modelo y revisadas por personas. El artículo no indica idioma de las clases, licencia ni URL de descarga | Protocolo de métricas (Recall@1/5/10, MRR, nDCG@10, solapamiento temporal a 0,3 y 0,5) y órdenes de magnitud: léxico sobre transcripción R@5 0,41 y nDCG@10 0,55; mejor sistema R@5 0,74 y nDCG@10 0,84; latencia mediana 1,55 s en una GPU de 80 GB | [arXiv 2512.00360](https://arxiv.org/abs/2512.00360), leído |
| EduVidQA | 5.252 pares pregunta-respuesta sobre 296 clases de informática | Solo contexto | [resumen](https://api.emergentmind.com/topics/eduvidqa-dataset), visto en resultados de búsqueda |
| LEMON | 2.277 segmentos de video de 29 cursos de ciencias | Solo contexto | [resumen](https://www.themoonlight.io/review/lemon-how-well-do-mllms-perform-temporal-multimodal-understanding-on-instructional-videos), ídem |
| LectQA-Vid | 100 clases, 3.000 preguntas con anotación temporal | Solo contexto | [referencia](https://www.techscience.com/cmc/v88n2/67662/ris), ídem |
| Video-MMLU | Comprensión de clases de matemáticas, física y química; no mide localización temporal | Solo contexto | [arXiv 2504.14693](https://arxiv.org/abs/2504.14693), ídem |
| ViDoRe V3 | Recuperación visual de documentos; español solo como idioma de consulta | Hipótesis para el experimento visual | [arXiv 2601.08620](https://arxiv.org/html/2601.08620v1) |

Consecuencia: el conjunto dorado se construye. Se adopta el protocolo de métricas de CourseTimeQA para que los números se puedan leer junto a los suyos, sin pretender que sean comparables.

## 3. Datos

### 3.1 Corpus

| Corpus | Contenido | Tamaño objetivo | Qué se publica |
|---|---|---|---|
| `public` | Clases universitarias en español con diapositivas en pantalla, licencia CC BY, CC0 o dominio público, verificada por video | 20-25 horas, 2 cursos, al menos 15 clases | Manifiesto, índice, miniaturas, conjunto dorado completo |
| `private` | Grabaciones del autor | Unas 30 horas | Solo métricas agregadas, y solo si Q-2 se resuelve |
| `mini` | Fixture sintético: diapositivas generadas y audio sintético, 60-120 s | 2 videos | Todo; vive en `py/tests/fixtures/` |

La fuente del corpus público no está elegida (Q-1). Mecanismo verificado para encontrar candidatos: el filtro "Creative Commons" de la búsqueda avanzada de YouTube, cuya única licencia posible es CC BY ([YouTube](https://support.google.com/youtube/answer/2797468?hl=en)). No se pudo confirmar la licencia por defecto de los repositorios de video de universidades españolas revisados, y el catálogo en español de Khan Academy usa, según fuentes secundarias, una licencia no comercial que la ADR-0004 excluye.

### 3.2 Conjuntos etiquetados

| Conjunto | Tamaño | Para qué | Archivo |
|---|---|---|---|
| Piloto | 30 preguntas, 3 clases | Decidir en M1 si la alineación sirve | `evals/golden/pilot.jsonl` |
| Dorado público v1 | 100 preguntas: 40 de desarrollo, 60 de prueba | Tabla principal | `evals/golden/public-v1.jsonl` |
| Fronteras de diapositiva | 3 clases completas, todas las fronteras a mano | F1 de detección | `evals/golden/boundaries/*.json` |
| Tiempos de palabra | 10 minutos de una clase, 100 palabras verificadas | Deriva de la transcripción | `evals/golden/word-times.json` |
| OCR | 30 diapositivas transcritas a mano | Tasa de error de caracteres | `evals/golden/ocr/*.txt` |
| Etiquetas del juez | 60 respuestas del sistema marcadas pasa o falla por el autor | Validar el juez de fidelidad | `evals/golden/judge-labels.jsonl` |
| Grafo | 50 conceptos y 40 relaciones de prerrequisito revisadas a mano | Precisión del grafo | `evals/golden/graph-sample.jsonl` |
| Escenarios del tutor | 20 guiones de estudiante simulado | Efecto de la memoria | `evals/tutor/scenarios/*.yaml` |
| Adversario | 20 preguntas que intentan romper las reglas | Seguridad de la respuesta | `evals/golden/adversarial.jsonl` |
| Dorado privado | 50 preguntas | Relevancia en el caso real | `evals/golden/private/`, sin versionar |

Con 100 preguntas, una diferencia de 0,10 entre dos variantes está en el borde de lo distinguible. Por eso todas las métricas se reportan con intervalo de confianza del 95 % por remuestreo pareado (1.000 remuestras, semilla fija), y la tabla marca qué diferencias no son significativas. Si las variantes clave no se separan, se etiquetan 50 preguntas más antes de sacar conclusiones (supuesto A-8).

### 3.3 Composición del conjunto dorado público

| Tipo | Proporción | Ejemplo | Qué pone a prueba |
|---|---|---|---|
| `factual` | 35 % | "¿Qué complejidad tiene la búsqueda binaria?" | Recuperación básica |
| `donde` | 20 % | "¿En qué parte explica la diferencia entre proceso e hilo?" | Localización de una explicación larga |
| `visual` | 25 % | "¿Qué muestra el diagrama de estados del protocolo?" | Información que solo está en la diapositiva |
| `prerrequisito` | 10 % | "¿Qué necesito saber antes de entender normalización?" | Grafo de conceptos; varios tramos correctos |
| `sin_respuesta` | 10 % | Tema del área que el curso no trata | Abstención |

Además, cada pregunta lleva `paraphrase_level`: `literal` si comparte términos con la transcripción, `parafrasis` si no. Al menos la mitad deben ser paráfrasis: es lo que impide que la pata léxica gane por construcción.

### 3.4 Formato

Una línea JSON por pregunta:

```json
{"id": "pub-0042", "corpus": "public", "split": "test", "type": "visual", "paraphrase_level": "parafrasis",
 "question": "¿Qué muestra el diagrama de estados del protocolo?",
 "video": "redes-07", "gold_spans": [[1834.0, 1911.5]], "gold_slide_idx": 23,
 "reference_answer": "Los tres estados de la conexión y las transiciones entre ellos.",
 "labeled_on": "2026-12-14", "notes": ""}
```

`gold_spans` admite varios tramos. `gold_slide_idx` es el índice de la diapositiva dentro del video, o `null`. Las preguntas `sin_respuesta` llevan `gold_spans: []`. `clipcite-eval validate` comprueba el esquema, que los tramos estén dentro de la duración del video y que la partición coincida con `evals/golden/SPLITS.lock`.

### 3.5 Método de etiquetado

1. **Quién.** El autor. Un solo anotador es una limitación declarada; para medirla, 20 preguntas se vuelven a etiquetar a ciegas dos semanas después y se reporta el acuerdo consigo mismo: solapamiento temporal medio y coincidencia de diapositiva.
2. **Con qué.** La herramienta de etiquetado de la interfaz (`/label`, solo en desarrollo): reproduce el video, marca inicio y fin con una tecla, muestra la diapositiva detectada en ese instante y exporta líneas JSON. Mira el video, no el índice: el anotador no ve qué recupera el sistema.
3. **De dónde salen las preguntas.** Se redactan viendo la clase, antes de ejecutar ningún buscador sobre ella. Hasta un 40 % puede partir de borradores generados por un modelo a partir de hechos extraídos de la transcripción, pero cada una se reescribe y se verifica a mano, y se descarta la que copie una frase de la transcripción. Ninguna pregunta entra sin revisión humana (SM-C5). Los datos sintéticos son menos fiables fuera del inglés y no dicen qué tan frecuente es un fallo real ([Hamel Husain](https://hamel.dev/blog/posts/evals-faq/)).
4. **Regla del tramo.** El tramo correcto empieza donde arranca la explicación que responde la pregunta y termina donde termina; mínimo 10 s. Si la respuesta está solo en pantalla, es el intervalo en que la diapositiva es visible y relevante.
5. **Partición.** Por clase, no por pregunta: todas las preguntas de una clase van al mismo lado. La partición se congela con una huella en `SPLITS.lock` antes de la primera ejecución sobre desarrollo.
6. **Higiene.** Los umbrales (abstención, detección de diapositivas, fusión) se ajustan solo en desarrollo. La prueba se ejecuta como máximo 5 veces y cada ejecución se anota en `evals/TEST_RUNS.md` con fecha, variante y motivo.

## 4. Métricas

### Recuperación

- **Acierto de un momento:** el solapamiento temporal (intersección sobre unión) entre el momento recuperado y algún tramo correcto es ≥ 0,3. Se reporta también a 0,5.
- **Recall@k** para k = 1, 5, 10: proporción de preguntas con al menos un acierto entre los k primeros.
- **MRR:** media del inverso del rango del primer acierto.
- **nDCG@10** con relevancia binaria.
- **Acierto de diapositiva@k:** la diapositiva correcta está entre las de los k primeros momentos.

Las preguntas `sin_respuesta` se excluyen de las métricas de recuperación.

### Respuesta

- **Cita temporal correcta:** el inicio de la primera cita cae dentro de un tramo correcto o hasta 10 s antes de su inicio. Es lo que experimenta quien hace clic.
- **Diapositiva citada correcta:** la diapositiva de la primera cita es la etiquetada.
- **Abstención correcta:** proporción de preguntas `sin_respuesta` en las que el sistema se abstiene. **Abstención indebida:** proporción de preguntas con respuesta en las que se abstiene.
- **Fidelidad:** un juez binario decide si cada afirmación de la respuesta está respaldada por los momentos citados. Un solo criterio, pasa o falla, sin escalas.
- **Corrección:** un segundo juez binario compara con `reference_answer`.

**Validación de los jueces.** Antes de reportar cualquier cifra de un juez, se mide contra las 60 etiquetas humanas: 20 para ajustar el prompt del juez, 40 reservadas. Se reportan su tasa de verdaderos positivos y de verdaderos negativos sobre las reservadas. Si alguna queda por debajo de 0,80, la cifra del juez no entra en la tabla principal: se reporta la revisión manual de una muestra. Las métricas genéricas de similitud textual no se usan.

### Alineación

- **F1 de fronteras de diapositiva** con tolerancia de ±2 s.
- **Deriva de tiempos de palabra:** error absoluto mediano y percentil 95 frente a 100 palabras verificadas.
- **Tasa de error de caracteres del OCR** sobre 30 diapositivas.

### Costo y latencia

- **Costo por consulta:** tokens de entrada y salida por etapa multiplicados por la tabla de precios fechada; media y percentil 95. La tabla anota la fecha de los precios.
- **Latencia:** p50 y p95 de extremo a extremo medidos por el cliente del harness, y p50 por etapa desde el rastro. Servicio en caliente; la primera consulta con la base en reposo se reporta aparte. Nunca se promedian percentiles: se calculan sobre todas las mediciones de la ejecución.
- **Costo de indexación:** segundos de GPU por hora de video y por etapa; pico de VRAM por etapa; bytes de índice por hora de video.

### Grafo y tutor

- **Precisión de conceptos y de prerrequisitos** sobre la muestra revisada. No se mide exhaustividad: exigiría un grafo de referencia completo.
- **Recall@5 en preguntas `prerrequisito`** con y sin expansión por grafo.
- **Validez de ítems de quiz:** proporción de 40 ítems revisados a mano cuya clave es correcta y está sustentada por el momento citado.
- **Éxito por escenario del tutor:** cada guion termina con una comprobación determinista (por ejemplo, "el quiz incluye un ítem del concepto fallado" o "la respuesta cita un momento del tramo correcto"). Se reporta la proporción de escenarios que pasan con memoria y sin memoria, y una matriz de transición: filas, último paso correcto; columnas, primer paso que falla.

## 5. Líneas base y variantes

Cada variante es una entrada en `evals/variants.yaml` y una fila de la tabla.

| Variante | Unidad | Patas | Después | Notas |
|---|---|---|---|---|
| `lexical-fixed60` (**B0**) | Ventanas fijas de 60 s | Léxica | — | Línea base principal: lo más simple que podría funcionar |
| `lexical-moments` | Momentos | Léxica | — | Aísla el efecto de la alineación. Reproducible sin claves |
| `dense` | Momentos | Densa | — | |
| `hybrid` | Momentos | Léxica + densa | — | |
| `hybrid+header` | Momentos con encabezado de contexto | Léxica + densa | — | Aísla el encabezado |
| `hybrid+ocr` | Ídem | + texto de diapositiva | — | Brazo visual 1 |
| `hybrid+rerank` | Ídem | Ídem | Reordenamiento 30 → 8 | |
| `served` | — | — | — | Alias de la variante desplegada en el demo |
| `visual-single` | Momentos | + imagen de diapositiva, vector único | — | Brazo visual 2 |
| `visual-li` | Momentos | + imagen, interacción tardía | — | Brazo visual 3, solo laboratorio |
| `hybrid+graph` | Ídem | Ídem que `served` | + expansión por grafo | |
| `tutor-tool` | — | El tutor llamando a `search_moments` como herramienta | — | Búsqueda en bucle frente a un solo paso |
| `long-context` (**B-largo**) | Clase completa | Ninguna: la transcripción entera de la clase correcta en el prompt | Generación | Línea base de "sin recuperación", con la clase dada como oráculo. Solo métricas de respuesta, costo y latencia |

`long-context` recibe la clase correcta de regalo, lo que la favorece. Su papel es decir cuánto cuesta no recuperar: una clase de dos horas son del orden de 20.000 tokens de entrada por consulta.

## 6. Experimentos

| ID | Pregunta | Variantes o datos | Hito | Umbral de decisión, fijado antes |
|---|---|---|---|---|
| E1 | ¿La alineación automática es lo bastante precisa? | Fronteras, tiempos de palabra, piloto con `lexical-fixed60` y `lexical-moments` | M1 | Pasa si F1 de fronteras ≥ 0,80, deriva p95 ≤ 2 s y `lexical-moments` no pierde frente a `lexical-fixed60` en Recall@5. Si falla: reserva de la ADR-0001 |
| E2 | Escalera de recuperación | `lexical-fixed60` → `lexical-moments` → `dense` → `hybrid` → `hybrid+header` → `hybrid+rerank` | M4 | Una etapa entra en `served` si mejora Recall@5 en desarrollo en ≥ 0,03 o la cita temporal correcta en ≥ 0,03, sin subir el costo por consulta por encima de la meta |
| E3 | ¿Qué modelo de embeddings de texto en español? | Hasta 3 modelos sobre `dense`: uno alojado disponible para consultas y dos locales | M4 | Se sirve el mejor de los que existen como API para consultas; los locales se reportan |
| E4 | Imagen frente a OCR más texto | `hybrid+ocr`, `visual-single`, `visual-li`, en el subconjunto `visual` y en el total | M5 | Criterio de promoción de la ADR-0005 |
| E5 | ¿El reordenador alojado sirve en español? | `hybrid` frente a `hybrid+rerank` con el reordenador alojado y con uno local multilingüe | M4 | Si el alojado no mejora en ≥ 0,03, `served` va sin reordenamiento y se documenta |
| E6 | ¿Qué generador? | 3 candidatos sobre 30 preguntas de desarrollo: fidelidad, cita correcta, abstención, costo, latencia | M3 | El más barato cuya fidelidad esté a menos de 0,05 del mejor |
| E7 | ¿El grafo ayuda? | `served` frente a `hybrid+graph` en preguntas `prerrequisito`; precisión del grafo | M6 | Entra en `served` solo para ese tipo de pregunta si mejora Recall@5 en ≥ 0,10 allí |
| E8 | ¿La memoria cambia el comportamiento? ¿Buscar en bucle compensa su costo? | Escenarios con y sin memoria; `served` frente a `tutor-tool` | M7 | Sin umbral: se reporta éxito, tokens y latencia de ambos |
| E9 | ¿Y sobre clases reales? | `served` y `lexical-fixed60` en el dorado privado | Tras M4, si Q-2 lo permite | Sin umbral: se reporta la diferencia con el corpus público |

Máximo tres candidatos por etapa. Un experimento que no mejora se reporta igual: decir dónde una técnica no ayudó vale lo mismo que reproducir una cifra publicada.

## 7. Tablas de resultados (plantillas)

### Recuperación y respuesta — dorado público, partición de prueba

| Variante | R@1 | R@5 | R@10 | MRR | nDCG@10 | Diapositiva@5 | Cita temporal | Abstención correcta | Fidelidad | USD/consulta | p50 (s) | p95 (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `lexical-fixed60` (B0) | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | — | — | — | pendiente | pendiente | pendiente |
| `lexical-moments` | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | — | — | — | pendiente | pendiente | pendiente |
| `dense` | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | — | — | — | pendiente | pendiente | pendiente |
| `hybrid` | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | — | — | — | pendiente | pendiente | pendiente |
| `hybrid+header` | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | — | — | — | pendiente | pendiente | pendiente |
| `hybrid+ocr` | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | — | — | — | pendiente | pendiente | pendiente |
| `hybrid+rerank` | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | — | — | — | pendiente | pendiente | pendiente |
| `served` | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente |
| `long-context` (B-largo) | — | — | — | — | — | — | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente |

### Recuperación visual — subconjunto `visual`

| Brazo | Modelo | Diapositiva@1 | Diapositiva@5 | R@5 | Bytes por diapositiva | s de indexación por diapositiva | Pico de VRAM (GB) |
|---|---|---|---|---|---|---|---|
| OCR + texto | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente |
| Imagen, vector único | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente |
| Imagen, interacción tardía | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente |

### Alineación

| Medida | Valor | Umbral |
|---|---|---|
| F1 de fronteras de diapositiva (±2 s) | pendiente | ≥ 0,80 para pasar M1; meta 0,85 |
| Deriva de tiempos de palabra, p95 | pendiente | ≤ 2 s |
| Tasa de error de caracteres del OCR | pendiente | se reporta |

### Indexación

| Etapa | s de GPU por hora de video | Pico de VRAM (GB) |
|---|---|---|
| Transcripción | pendiente | pendiente |
| Detección de diapositivas y OCR | pendiente | — |
| Embeddings de texto | pendiente | pendiente |
| Embeddings de imagen | pendiente | pendiente |
| Extracción de conceptos | pendiente | — |

## 8. Análisis de fallos

Se hace al cerrar M4 sobre la variante `served` y se escribe en `docs/eval/analisis-de-fallos.md`.

1. Leer al menos 100 rastros completos (pregunta, momentos recuperados, respuesta, citas), empezando por los que fallan. Los primeros 30 se anotan en texto libre sin categorías previas.
2. Agrupar las notas en una taxonomía. Categorías esperables, a confirmar o desechar con los datos: término técnico mal transcrito; frontera de diapositiva errónea; explicación repartida en más de 8 momentos; respuesta solo en pantalla y OCR pobre; pregunta ambigua; el tramo etiquetado era discutible; cita a un momento vecino del correcto; abstención indebida.
3. Contar por categoría y separar **fallo del sistema** de **fallo de la etiqueta**. Las etiquetas corregidas generan una versión nueva del conjunto dorado, con la tabla recalculada y ambas versiones a la vista.
4. Atribuir cada fallo a la primera etapa que lo causó: transcripción, alineación, recuperación, reordenamiento, generación, validación.
5. Parar cuando 20 rastros seguidos no añaden categoría.
6. El documento termina con tres apartados: qué se arregló, qué no se va a arreglar y por qué, y limitaciones conocidas.

## 9. Amenazas a la validez

- **Un solo anotador**, que además diseñó el sistema. Mitigación parcial: etiquetar antes de ejecutar buscadores, reetiquetado a ciegas de 20 preguntas, publicar el conjunto para que cualquiera lo revise.
- **Corpus pequeño y de dos cursos.** Los resultados no generalizan a otras áreas ni a otros estilos de diapositiva. Se dice en el README.
- **El corpus público no es el caso de uso real.** Clases publicadas con licencia abierta suelen estar mejor grabadas que una videollamada de clase. El experimento E9 mide esa distancia si se puede.
- **Los jueces son modelos.** Solo se reportan con su validación contra etiquetas humanas.
- **Los precios cambian.** Cada cifra de costo lleva fecha; hay cambios anunciados para el 1 de diciembre de 2026 y el 1 de enero de 2027.
- **No determinismo del generador.** Temperatura cero donde el proveedor lo permita; las métricas de respuesta se reportan como media de 3 ejecuciones en desarrollo y de 1 en prueba.
- **Fuga de la partición de prueba.** Contador de ejecuciones, partición por clase y huella de la partición.

## 10. Comandos

```
uv run clipcite-eval validate evals/golden/public-v1.jsonl
uv run clipcite-eval run --suite public-dev --pipeline lexical-fixed60,lexical-moments --report docs/eval/resultados.md
uv run clipcite-eval run --suite public-dev --pipeline served --target http://localhost:8787 --report docs/eval/resultados.md
uv run clipcite-eval parity --suite public-dev --target http://localhost:8787
uv run clipcite-eval judge validate --labels evals/golden/judge-labels.jsonl
uv run clipcite-eval run --suite public-test --pipeline all --final --report docs/eval/resultados.md
```

`--final` exige una entrada nueva en `evals/TEST_RUNS.md` y se niega a correr si ya hay cinco.
