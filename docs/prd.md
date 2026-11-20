---
artifact: prd
version: 0.1.0
created: 2026-11-19
status: complete
---

# clipcite — especificación de producto

## 1. Resumen

### Problema

Un semestre deja decenas de horas de clase grabada, y la grabación es el único registro completo de lo que el profesor explicó. Encontrar en ella "el momento donde explicó X" hoy significa adivinar la clase, arrastrar la barra de tiempo y escuchar a 2x. La transcripción sola no basta: buena parte de la información está en la diapositiva o en la pantalla compartida (una fórmula, un diagrama, un fragmento de código) y el profesor la señala con un "esto de aquí".

[SUPUESTO A-1: un semestre del autor acumula entre 60 y 90 horas de grabación y localizar una explicación concreta toma entre 5 y 15 minutos. No está medido; se mide en M1 con un cronómetro sobre 10 preguntas reales antes y después.]

La consecuencia es que la grabación se usa poco y solo antes del parcial, y que las dudas se resuelven con un buscador general o un chatbot que responde sin relación con lo que se vio en clase y sin forma de comprobarlo.

**Por qué ahora.** Tres cosas cambiaron: la transcripción con marcas de tiempo por palabra corre en una GPU de portátil; existen recuperadores visuales de documentos de unos 250 millones de parámetros ([ModernVBERT](https://arxiv.org/abs/2510.01149)); y el mercado ya validó el caso de uso en el segmento institucional: Panopto anunció el 23 de julio de 2026 una búsqueda que responde con enlaces al momento exacto de la grabación ([Panopto](https://www.panopto.com/news/introducing-knowledge-intelligence-to-unlock-video-based-knowledge/)). Lo que no existe en abierto es una versión medida, en español, con el conjunto de evaluación a la vista.

### Solución

El estudiante escribe una pregunta sobre un curso grabado y recibe una respuesta corta en español en la que cada afirmación cita un **momento**: la clase, el minuto y segundo, y la **diapositiva** que estaba en pantalla. Un clic lleva el reproductor a ese segundo. Sobre el mismo índice hay un mapa de **conceptos** (qué es prerrequisito de qué y dónde se explica cada uno) y un tutor que recuerda qué preguntó cada estudiante, en qué falló y genera **quizzes** anclados al material.

El resultado principal del proyecto no es la aplicación sino la tabla: cuánto acierta cada variante del buscador frente a una línea base, cuánto cuesta y cuánto tarda cada consulta, y dónde falla.

### Usuarios

| Usuario | Trabajo que quiere hacer | Papel en este proyecto |
|---|---|---|
| **Primario: estudiante universitario hispanohablante** con clases grabadas | Encontrar y comprobar una explicación concreta en minutos; repasar lo que no entendió | Usuario del demo y del corpus privado (el autor) |
| **Secundario: creador de cursos o academia pequeña** con un catálogo de video | Que sus alumnos encuentren respuestas dentro del material sin escribirle | Segmento de monetización; no se construye flujo propio en v1 |
| **Secundario: revisor técnico** (reclutador, ingeniero) | Juzgar en 10 minutos si el sistema está medido y si corre | Lector del README, de la tabla de resultados y del demo |
| **Adversario: visitante anónimo del demo** | Gastar el presupuesto, extraer el prompt, leer el historial de otro perfil | Entrada del modelo de amenazas |

### Apetito

Dos apuestas de seis semanas, con un punto de control entre ambas, a 8-10 horas por semana: unas 55 horas por apuesta. Tiempo fijo, alcance variable. La primera apuesta entrega la búsqueda citada, medida y desplegada; la segunda, la comparación visual, el grafo de conceptos y el tutor. Si la primera apuesta no cierra en sus seis semanas, la segunda no empieza con el plan original: se recorta según la sección 4.

## 2. Objetivos y métricas

### Objetivos, en orden

1. Que la cita sea correcta: el minuto y la diapositiva citados son los que contienen la respuesta.
2. Que todo resultado publicado sea reproducible y comparable contra una línea base.
3. Que el demo público viva sin gasto: costo por consulta acotado y tope diario.
4. Que ninguna grabación de terceros sin consentimiento salga del equipo del autor.

### Métricas de éxito

Todas se miden sobre el **conjunto dorado** público, partición de prueba, salvo indicación. La línea base B0 (búsqueda léxica sobre ventanas fijas de 60 s de transcripción) aún no está medida: se mide en el hito M1 y se escribe aquí.

| ID | Métrica | Línea base | Meta | Plazo |
|---|---|---|---|---|
| SM-1 | Recall@5 del **tramo correcto** (solapamiento temporal ≥ 0,3) | B0, pendiente (M1) | ≥ 0,80 y al menos +0,15 sobre B0 | fin de la apuesta 1 |
| SM-2 | Respuestas cuya cita temporal cae dentro del tramo correcto | pendiente (M1) | ≥ 0,75 | fin de la apuesta 1 |
| SM-3 | Respuestas cuya diapositiva citada es la correcta | pendiente (M1) | ≥ 0,70 | fin de la apuesta 2 |
| SM-4 | **Abstención** correcta en preguntas sin respuesta en el corpus | pendiente | ≥ 0,80 | fin de la apuesta 1 |
| SM-5 | Costo por consulta respondida | 0 (no existe) | ≤ 0,002 USD | fin de la apuesta 1 |
| SM-6 | Latencia p95 de extremo a extremo, medida en el cliente, servicio en caliente | no existe | ≤ 6 s | fin de la apuesta 1 |
| SM-7 | Tiempo del autor para localizar una explicación (10 preguntas cronometradas) | 5-15 min [A-1] | ≤ 1 min | M1 y fin de la apuesta 1 |
| SM-8 | Adopción propia: semanas del semestre en que el autor usa el corpus privado al menos una vez | 0 | ≥ 8 de 16 | semestre 2027-1 |

Como referencia externa, no como meta: en CourseTimeQA (52,3 horas, 902 consultas, seis cursos) la búsqueda léxica sobre transcripción obtiene Recall@5 de 0,41 y el mejor sistema del artículo, 0,74 ([arXiv 2512.00360](https://arxiv.org/abs/2512.00360)). Son otros datos y el artículo no declara el idioma de las clases; sirven para saber en qué orden de magnitud moverse.

### Contramétricas

| ID | Métrica | No debe superar | Contrapesa |
|---|---|---|---|
| SM-C1 | Abstención en preguntas que sí tienen respuesta | 10 % | SM-2 y SM-4: abstenerse siempre sube la fidelidad y la abstención correcta |
| SM-C2 | Ejecuciones registradas sobre la partición de prueba | 5 en total | SM-1 a SM-3: ajustar contra la prueba infla todo |
| SM-C3 | Afirmaciones sin cita o con cita a un momento no recuperado | 0 (validador determinista) | SM-2: una respuesta puede acertar por citar de más |
| SM-C4 | Gasto diario del demo | 0,50 USD | SM-1: más candidatos y modelos mayores suben el recall |
| SM-C5 | Preguntas del conjunto dorado redactadas por un modelo sin revisión humana | 0 | SM-1: preguntas sintéticas que copian la transcripción son fáciles |

### No-objetivos

- No reemplaza ver la clase ni resume cursos completos: responde preguntas puntuales con evidencia.
- No es una plataforma de alojamiento de video: enlaza al video donde ya vive.
- No transcribe en vivo ni graba clases.
- No evalúa ni califica estudiantes para la institución; el progreso es privado del estudiante.
- No cobra: la monetización se especifica (sección 9) pero no se construye pasarela, planes ni facturación.
- No publica, ni en el demo ni en el repositorio, grabaciones, transcripciones o capturas de clases reales del autor.

## 3. Historias de usuario

| ID | Historia | Prioridad | Por qué esta prioridad | Prueba independiente |
|---|---|---|---|---|
| US-1 | Como estudiante quiero preguntar sobre un curso y recibir una respuesta con el minuto y la diapositiva, para comprobarla con un clic | P0 | Es el producto; sin ella no hay nada que medir | Sobre el corpus público, una pregunta del conjunto dorado devuelve una cita cuyo enlace abre el video en el tramo correcto |
| US-2 | Como dueño de grabaciones quiero indexar un video con un comando, para poder buscar en él | P0 | Sin índice no hay US-1; y es donde vive el riesgo técnico (alineación) | Un video nuevo queda consultable tras un comando; repetirlo no duplica nada |
| US-3 | Como revisor quiero ver la tabla de resultados con línea base, ablaciones, costo y latencia, y poder regenerarla, para creer los números | P0 | Es lo que distingue el proyecto de una demo | Un comando regenera la fila de la línea base léxica sin claves de pago |
| US-4 | Como estudiante quiero que el buscador encuentre lo que solo está en la diapositiva, para no perder fórmulas, diagramas y código | P1 | Requiere US-1 funcionando; es la comparación visual frente a OCR | El subconjunto "visual" del conjunto dorado tiene resultados para al menos tres brazos |
| US-5 | Como estudiante quiero ver qué conceptos necesito antes de uno dado y dónde se explica cada uno, para repasar en orden | P1 | Aporta sobre US-1 solo en preguntas de prerrequisito; se mide si ayuda | La página de un concepto lista prerrequisitos con el momento que los evidencia |
| US-6 | Como estudiante quiero quizzes generados del material y que el tutor recuerde en qué fallé, para repasar lo débil | P1 | Depende de US-1 y US-5; es la parte con memoria | Tras fallar un concepto, el siguiente quiz lo prioriza; cada ítem cita un momento |
| US-7 | Como estudiante quiero borrar mi perfil y mi historial, para no dejar rastro | P1 | Obligatoria en cuanto exista US-6 | Tras borrar, ninguna consulta devuelve datos de ese perfil |
| US-8 | Como autor quiero medir también sobre mis clases reales sin publicar su contenido | P2 | Da relevancia de dominio; el demo no depende de ella | Se publican solo números agregados del corpus privado |

## 4. Alcance

**Dentro.** Indexación por lotes de video grabado (transcripción con tiempos por palabra, detección de diapositivas, texto de diapositiva, alineación en momentos). Búsqueda híbrida con reordenamiento. Respuesta citada con abstención. Recuperación visual de diapositivas comparada contra OCR más texto. Grafo de conceptos con prerrequisitos y lugares de explicación. Tutor con memoria por estudiante y quizzes. Conjunto dorado, líneas base, tabla de ablación, costo y latencia por consulta, análisis de fallos. Demo público con tope de gasto. Ejecución local con un comando.

**Fuera.** Cuentas con correo y contraseña, inicio de sesión social, pagos, panel de administración, subida de video por terceros, multiinquilino, aplicación móvil, transcripción en vivo, traducción de respuestas a otros idiomas, diarización de hablantes, edición de transcripciones.

**Futuro, con su razón.**
- Subida de video por creadores: exige moderación, cuotas y aislamiento entre inquilinos; solo tiene sentido si alguien paga (sección 9).
- Respuesta en flujo (token a token): mejora la latencia percibida, no la medida; se evalúa cuando SM-6 esté medido.
- Afinar un modelo de embeddings con el dominio: requiere un conjunto de entrenamiento separado del dorado.

### Madrigueras decididas de antemano

| Madriguera | Decisión |
|---|---|
| Diapositivas con animaciones o viñetas que aparecen una a una | Se tratan como la misma diapositiva si la imagen cambia poco; si no, son dos. No se persigue la fusión perfecta: se mide el F1 de fronteras y se acepta ≥ 0,85 |
| Tramos sin pantalla compartida (solo cámara, pizarra física) | El momento queda sin diapositiva; la cita lleva solo el tiempo. No se intenta leer la pizarra |
| Errores de transcripción en nombres propios y términos técnicos | No se corrigen a mano. Se mide el efecto en recuperación y se documenta como fallo |
| Hablantes distintos (preguntas de compañeros) | No se separan hablantes. Los nombres dichos en voz alta quedan en la transcripción del corpus privado, que no sale del equipo |
| Preguntas que cruzan varias clases | Se responden con varias citas; no se construye razonamiento multi-salto dedicado salvo lo que aporte el grafo |
| Comparar muchos modelos | Máximo tres candidatos por etapa. El cuarto espera a que haya un fallo que lo justifique |
| El grafo de conceptos puede crecer sin fin | Tope de 150 conceptos por curso; prerrequisitos solo con un momento que los evidencie |
| Recorte si la apuesta 1 se desborda | La apuesta 2 se reduce a: comparación visual completa, grafo sin evaluación de prerrequisitos, tutor reducido a quizzes con memoria determinista sin conversación |

## 5. Diseño de la solución

### Requisitos funcionales

**Indexación**

- `FR-1` Dado un video del corpus, cuando se ejecuta la indexación, el sistema deberá producir su transcripción con tiempo de inicio y fin por palabra.
- `FR-2` El sistema deberá detectar los cambios de diapositiva y registrar, para cada diapositiva, los intervalos en que estuvo en pantalla y una imagen representativa.
- `FR-3` El sistema deberá extraer el texto visible de cada diapositiva.
- `FR-4` El sistema deberá dividir cada video en momentos según estas reglas: un momento pertenece a un solo video; no cruza un cambio de diapositiva; dura como máximo 90 s; si dura menos de 15 s se une al vecino; todo instante con habla pertenece a exactamente un momento.
- `FR-5` Cuando se indexa de nuevo un video sin cambios, el sistema no deberá crear registros duplicados ni repetir etapas ya completadas.
- `FR-6` Si un video destinado al **corpus público** no declara una licencia de la lista permitida, la URL de origen, la atribución y la fecha de verificación, entonces el sistema deberá rechazar la construcción del corpus.
- `FR-7` Mientras un corpus esté marcado como **corpus privado**, el sistema no deberá enviar su contenido a servicios externos ni incluirlo en ninguna exportación.

**Búsqueda y respuesta**

- `FR-8` Cuando recibe una pregunta, el sistema deberá recuperar momentos combinando coincidencia léxica y similitud semántica, con cada componente activable por configuración.
- `FR-9` El sistema deberá poder recuperar momentos a partir de la imagen de su diapositiva, como componente adicional activable.
- `FR-10` El sistema deberá poder reordenar los candidatos recuperados con un modelo de relevancia, como etapa activable.
- `FR-11` El sistema deberá responder en español con al menos una **cita** por afirmación; cada cita identifica video, inicio y fin del momento y diapositiva. Si una cita no corresponde a un momento recuperado para esa pregunta, entonces el sistema deberá descartar la respuesta redactada y devolver el **modo extractivo**.
- `FR-12` Si ningún momento recuperado supera el umbral de evidencia, entonces el sistema deberá abstenerse con un mensaje explícito y mostrar los momentos más cercanos sin presentarlos como respuesta.
- `FR-13` Cada cita deberá ofrecer un enlace que abre el video en el segundo de inicio y mostrar la miniatura de la diapositiva.
- `FR-14` El estudiante deberá poder restringir la búsqueda a un curso o a una clase.

**Grafo de conceptos**

- `FR-15` El sistema deberá extraer del material los conceptos de cada curso, los momentos donde cada uno se define o se usa y las relaciones de **prerrequisito**; toda relación deberá apuntar a un momento que la evidencie.
- `FR-16` El estudiante deberá poder consultar un concepto y ver dónde se explica y cuáles son sus prerrequisitos.

**Tutor**

- `FR-17` El sistema deberá mantener un **perfil de estudio** sin datos identificativos y registrar en él las preguntas hechas y los intentos de quiz.
- `FR-18` El sistema deberá generar quizzes a partir del material; cada ítem deberá llevar clave de respuesta y la cita del momento que la sustenta. Si la clave no se puede verificar contra ese momento, entonces el ítem no se publica.
- `FR-19` Cuando el estudiante responde un quiz, el sistema deberá registrar aciertos y fallos por concepto y priorizar en el siguiente quiz los conceptos con peor desempeño, mediante una regla determinista.
- `FR-20` El tutor deberá resolver una petición usando un conjunto cerrado de herramientas, con tope de pasos y de costo por turno, y deberá mostrar qué herramientas usó.
- `FR-21` Cuando el estudiante solicita borrar su perfil, el sistema deberá eliminar el perfil y todo su historial.

**Evaluación y operación**

- `FR-22` El sistema deberá calcular, para cada variante del buscador y sobre un conjunto dorado versionado, las métricas del plan de evaluación y producir la tabla de resultados.
- `FR-23` El sistema deberá registrar por consulta el tiempo de cada etapa, los tokens consumidos y el costo estimado.
- `FR-24` Si el gasto del día alcanza el tope o un visitante supera su cuota, entonces el sistema deberá, respectivamente, responder en modo extractivo sin usar el modelo generador o rechazar la petición indicando cuándo reintentar.
- `FR-25` El sistema deberá poder levantarse en local con un solo comando, con el corpus público ya cargado y sin claves de pago.

### Criterios de aceptación de los flujos principales

- **US-1, flujo principal.** Dado el corpus público indexado, cuando pregunto algo cuyo tramo correcto está etiquetado, entonces recibo una respuesta en español con una o más citas, y el enlace de la primera abre el video dentro del tramo correcto o hasta 10 s antes.
- **US-1, sin evidencia.** Dada una pregunta sobre un tema que el corpus no trata, cuando la envío, entonces recibo "No encontré esto en las grabaciones" y una lista de momentos cercanos marcada como tal.
- **US-1, tope alcanzado.** Dado que el gasto del día llegó al tope, cuando pregunto, entonces recibo los momentos más relevantes con su cita y un aviso de modo reducido, sin texto redactado.
- **US-2, repetición.** Dado un video ya indexado, cuando ejecuto la indexación otra vez, entonces el número de momentos y diapositivas no cambia.
- **US-2, licencia ausente.** Dado un video sin licencia declarada en el corpus público, cuando construyo el corpus, entonces la construcción falla nombrando el video.
- **US-6, memoria.** Dado que fallé dos ítems del concepto C, cuando pido un quiz nuevo, entonces al menos un ítem es de C.
- **US-7, borrado.** Dado un perfil con historial, cuando lo borro, entonces una consulta posterior con su credencial es rechazada y no queda historial asociado.

### Casos límite

| Escenario | Comportamiento esperado |
|---|---|
| Pregunta en inglés sobre material en español | Se busca igual; la respuesta sale en español |
| Pregunta vacía o de más de 500 caracteres | Rechazo con error de validación |
| La respuesta está solo en la diapositiva y el profesor no la lee | La cita apunta al momento en que la diapositiva está en pantalla; se mide en el subconjunto visual |
| La misma diapositiva reaparece más tarde | Se cita el intervalo cuya explicación responde la pregunta, no la primera aparición |
| Momento sin diapositiva | Cita con tiempo y sin miniatura |
| Dos clases explican lo mismo | Ambas citas, ordenadas por relevancia |
| Video retirado de su origen después de indexarlo | La cita sigue mostrando texto y miniatura; el enlace indica que el origen no responde |
| Texto dentro de una diapositiva que intenta dar instrucciones al sistema | Se trata como contenido; no altera el comportamiento (caso de abuso AB-2) |
| Perfil de estudio perdido (el navegador borró su credencial) | No hay recuperación; se crea uno nuevo. Se avisa al crear el perfil |

## 6. Consideraciones técnicas (solo restricciones)

- **Equipo de indexación:** un portátil con GPU de 8 GB de VRAM. Ninguna etapa puede exigir más; las etapas con modelo se ejecutan de una en una.
- **Presupuesto:** cercano a cero. El demo debe caber en capas gratuitas y tener un tope duro de gasto.
- **Idioma:** el material es mayoritariamente español; modelos y análisis léxico se eligen y se miden en español.
- **Datos:** las grabaciones reales contienen voz e imagen de profesores y compañeros. No salen del equipo del autor (FR-7). El demo usa solo video con licencia abierta verificada por video (FR-6).
- **Tamaño esperado:** corpus público de 20 a 25 horas en dos cursos; corpus privado de unas 30 horas. Del orden de 3.000 momentos y 2.000 diapositivas en total.
- **Reproducibilidad:** todo número publicado sale de un comando y de una versión fija del conjunto dorado, de los modelos y de los prompts.
- **Dependencias externas:** el origen del video público (para reproducir), un proveedor de inferencia alojada para el demo.

## 7. Dependencias y riesgos

| Dependencia | Responsable | Estado | Impacto si falla |
|---|---|---|---|
| Fuente de clases en español con licencia abierta | Autor | Sin elegir (Q-1) | No hay demo público en español; se recurre a clases en inglés con licencia verificada |
| Capa gratuita de inferencia alojada | Autor | Precios y límites cambian el 1 de diciembre de 2026 y el 1 de enero de 2027 | Se cambia de proveedor; la arquitectura lo aísla |
| Tiempo de etiquetado (unas 20 horas en total) | Autor | Planificado | Sin conjunto dorado no hay resultado |

Riesgos sembrados por un pre-mortem ("es mayo de 2027 y el proyecto fracasó"):

| # | Modo de fallo | Prob. | Impacto | Señal temprana | Mitigación | Responsable |
|---|---|---|---|---|---|---|
| R-1 | El alcance (búsqueda, visual, grafo, tutor) se come el tiempo y nada queda medido | Alta | Alto | Al final de la semana 4 no hay fila B0 en la tabla | Orden por riesgo: tabla de resultados antes que grafo y tutor; punto de control tras la apuesta 1; recorte predefinido | Autor |
| R-2 | La alineación falla en clases reales: fronteras de diapositiva erróneas, tiempos de palabra desplazados | Media | Alto | F1 de fronteras < 0,80 o deriva > 2 s en el piloto | Hito M1 dedicado, con umbral escrito antes; alternativa: ventanas fijas y diapositiva "más cercana" | Autor |
| R-3 | No aparece una fuente en español con licencia clara y suficiente material | Media | Alto | Dos tardes de búsqueda sin 15 clases verificadas | Verificar licencia por video; alternativa documentada en Q-1 | Autor |
| R-4 | Los números salen bien por fuga: se ajusta contra la prueba o las preguntas copian la transcripción | Media | Alto | Diferencia dev-prueba > 0,10 | Partición congelada con huella, contador de ejecuciones sobre prueba, revisión humana de cada pregunta | Autor |
| R-5 | El demo muere o gasta: capa gratuita agotada, enlace roto, abuso | Media | Medio | Verificación diaria fallida | Tope propio, cuota por visitante, modo extractivo, verificación programada | Autor |
| R-6 | Contenido privado termina en el repositorio o en un servicio externo | Baja | Muy alto | Un archivo de medios o transcripción aparece en el control de versiones | Frontera dura de corpus, exclusiones del repositorio, verificación automática antes de integrar | Autor |
| R-7 | El modelo visual elegido no entiende español o no cabe en 8 GB | Media | Medio | Memoria agotada o resultado igual al azar en 20 preguntas | Tres brazos comparados; el de OCR más texto no depende de un modelo visual | Autor |

## 8. Cronograma

| Hito | Descripción | Fecha objetivo |
|---|---|---|
| M0 | Esqueleto andante desplegado | 6 dic 2026 |
| M1 | Piloto de alineación con veredicto | 20 dic 2026 |
| M2-M4 | Búsqueda citada, demo público, tabla de resultados y análisis de fallos | 17 ene 2027 |
| Control | Decisión: seguir, recortar o parar | 17 ene 2027 |
| M5-M7 | Comparación visual, grafo de conceptos, tutor | 21 feb 2027 |
| M8 | Endurecimiento y cierre | 28 feb 2027 |

Las dos semanas de diciembre con exámenes y festivos están descontadas: son seis semanas de trabajo por apuesta, no seis semanas de calendario.

## 9. Monetización

No se construye. Esta sección fija la hipótesis para que el diseño no la impida.

**Qué se sabe del mercado.** El segmento institucional ya está atendido por las plataformas de captura de clases: Panopto ofrece búsqueda con respuesta sintetizada y enlace al momento, sin precio público en el anuncio ([Panopto](https://www.panopto.com/news/introducing-knowledge-intelligence-to-unlock-video-based-knowledge/)). Echo360 documenta AskEcho, que genera resúmenes, tarjetas y quizzes sobre las grabaciones ([Echo360](https://support.echo360.com/hc/en-us/articles/46417660105485-EchoVideo-Understanding-AskEcho); visto solo en resumen de búsqueda). Existe al menos una extensión de navegador de terceros con chat y marcas de tiempo sobre grabaciones ([LecChat](https://chromewebstore.google.com/detail/lecchat/mplnicccahnbpldlpnmfhaokljahdppd); ídem). No se confirmó el estado actual de funciones equivalentes en YouTube ni en NotebookLM. No se encontraron datos de disposición a pagar de estudiantes ni de academias en Latinoamérica.

**Consecuencia.** Vender a una universidad que ya paga una plataforma de video es competir contra una función incluida. La cuña plausible es donde esas plataformas no llegan: grabaciones que viven en una carpeta compartida de videollamadas, y cursos de creadores y academias que publican en plataformas de video generales.

| Plan | Para quién | Qué incluye | Precio hipotético | Costo variable estimado |
|---|---|---|---|---|
| Estudiante | Individuo con sus propias grabaciones | Hasta 40 h indexadas por semestre, búsqueda citada, quizzes y memoria | 4 USD/mes [SUPUESTO A-9] | Indexación: en el equipo del usuario o alojada (sin costear, Q-9); consultas: ≈ 0,20 USD/mes a 200 consultas y 0,001 USD cada una |
| Creador | Autor de cursos, academia pequeña | Catálogo indexado, buscador incrustable en su sitio, informe de preguntas sin respuesta | 20 USD/mes más 0,50 USD por hora indexada [A-9] | Igual, más almacenamiento de miniaturas |
| Institución | Facultad o programa | Varios cursos, aislamiento por curso, tratamiento de datos acordado, exportación | Cotización anual [A-9] | Dominado por soporte e integración, no por el modelo |

El costo por consulta de 0,001 USD es un cálculo propio a partir de precios publicados (ver `docs/architecture.md`, sección de costo), no una medición; SM-5 lo sustituye por el valor medido.

**Lo que tendría que ser cierto**, en orden de riesgo: (1) los estudiantes pagan por buscar en sus grabaciones en vez de usar un chatbot general gratuito; (2) la institución o el profesor consienten el tratamiento de la grabación, que contiene voz e imagen de personas; (3) el costo de indexar una hora de video alojado deja margen. El experimento más barato para (1) es ofrecer el corpus privado indexado a cinco compañeros del mismo curso, con consentimiento del profesor, y contar quién vuelve la segunda semana. No forma parte de este plan.

**Lo que el diseño conserva para no cerrarse la puerta:** aislamiento por corpus desde el esquema, costo por consulta trazado, y registro de preguntas sin respuesta, que es el dato que un creador pagaría por ver.

## 10. Preguntas abiertas

Viven en `docs/open-questions.md`. Las que bloquean un hito: Q-1 (fuente del corpus público, bloquea M1), Q-2 (consentimiento para el uso del corpus privado en evaluación, bloquea US-8).

## 11. Aclaraciones

### Sesión 2026-11-19

No hubo interlocutor para la compuerta de aclaración. Las cinco preguntas de mayor impacto se resolvieron como supuestos con dueño y prueba de falsación (índice abajo):

- P: ¿El corpus privado puede usarse en la evaluación publicada? → R: solo como números agregados, nunca texto, y solo si Q-2 se resuelve (A-3).
- P: ¿Hace falta identidad real para la memoria del tutor? → R: no; perfil seudónimo sin correo (A-4).
- P: ¿El demo debe aceptar video de visitantes? → R: no; corpus cerrado y curado (A-5).
- P: ¿Qué licencia mínima se acepta para el corpus público? → R: solo atribución (CC BY), CC0 o dominio público; nada con cláusula no comercial (A-2).
- P: ¿Idioma de la interfaz? → R: español, con cadenas externalizadas; el README en inglés (A-6).

## 12. Glosario

| Término | Significado en este sistema | No confundir con |
|---|---|---|
| **Momento** | Tramo continuo de un video, de 15 a 90 s, durante el cual hay una sola diapositiva en pantalla. Unidad de búsqueda y de cita | "Fragmento" genérico de texto; "segmento" de la transcripción |
| **Diapositiva** | Imagen estable de la pantalla compartida entre dos cambios detectados, con su texto extraído | Fotograma muestreado; archivo de presentación original |
| **Cita** | Referencia a un momento: video, segundo de inicio y fin, diapositiva | Enlace a un video completo |
| **Tramo correcto** | Intervalo de tiempo etiquetado a mano donde está la respuesta a una pregunta del conjunto dorado | Momento recuperado |
| **Conjunto dorado** | Preguntas etiquetadas con tramo correcto y diapositiva correcta, con particiones congeladas | Preguntas de quiz |
| **Corpus público** | Videos con licencia abierta verificada; puede publicarse y usar servicios externos | Curso |
| **Corpus privado** | Grabaciones del autor para estudio personal; no sale de su equipo | Datos de un perfil de estudio |
| **Abstención** | Respuesta explícita de que el corpus no contiene evidencia suficiente | Error |
| **Modo extractivo** | Respuesta formada solo por momentos con su cita, sin texto redactado por un modelo | Abstención |
| **Concepto** | Idea nombrada del curso, con definición corta y momentos donde aparece | Palabra clave |
| **Prerrequisito** | Relación dirigida "para entender B conviene A", respaldada por un momento | Orden cronológico de las clases |
| **Perfil de estudio** | Historial seudónimo de un estudiante: preguntas e intentos de quiz | Cuenta de usuario |
| **Quiz** | Conjunto de ítems de opción múltiple generados del material, cada uno con cita | Conjunto dorado |
| **Variante** | Configuración nombrada del buscador que ocupa una fila de la tabla de resultados | Versión del sistema |

## 13. Índice de supuestos

| ID | Supuesto | Dueño | Qué lo falsaría |
|---|---|---|---|
| A-1 | 60-90 h de grabación por semestre; 5-15 min por búsqueda manual | Autor | Cronometrar 10 búsquedas reales en M1 |
| A-2 | Existen al menos 15 clases universitarias en español bajo CC BY, CC0 o dominio público, con diapositivas en pantalla | Autor | No reunirlas tras revisar las fuentes de Q-1 |
| A-3 | El autor puede procesar sus grabaciones para estudio personal y publicar métricas agregadas sin contenido | Autor | Respuesta negativa de la universidad o del profesor (Q-2) |
| A-4 | Un perfil seudónimo guardado en el navegador basta para demostrar memoria por estudiante | Autor | Que un revisor o usuario necesite continuidad entre dispositivos |
| A-5 | El demo con corpus cerrado es suficiente como evidencia; no hace falta subida de video | Autor | Comentarios de revisores pidiendo probar con su propio video |
| A-6 | Interfaz solo en español en v1 | Autor | Revisores no hispanohablantes que no logran usar el demo |
| A-7 | La transcripción local da tiempos por palabra con deriva menor a 1 s en clases de 2 horas | Autor | Medición en M1 sobre 10 minutos verificados a mano |
| A-8 | Unas 100 preguntas etiquetadas bastan para distinguir variantes que difieran en 0,10 o más | Autor | Intervalos de confianza por remuestreo que se solapan entre variantes clave |
| A-9 | Precios de la sección 9 | Autor | Cualquier dato real de disposición a pagar |
