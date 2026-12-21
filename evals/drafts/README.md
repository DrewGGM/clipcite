# Borradores de etiquetas

**Todo lo de este directorio es un borrador pendiente de revisión del autor.** No es conjunto dorado: ninguna cifra calculada sobre estos archivos vale como resultado, y toda la que se publique va rotulada "sobre etiquetas en borrador, no revisadas". El conjunto dorado vive en `evals/golden/` y solo entra en él lo que el autor revisó (`docs/evaluation-plan.md`, sección 3.5, y SM-C5).

Las fronteras y las preguntas las redactó un modelo, y los tiempos de palabra los generó un guion; ninguno es del autor. La sección 3.5 permite que hasta un 40 % de las preguntas parta de borradores de un modelo, cada una reescrita y verificada a mano. Estos borradores cubren el 100 %: al pasarlos a `evals/golden/`, el autor reescribe o sustituye por preguntas propias al menos el 60 % de ellas, y verifica todas.

**Ya se buscó con estas preguntas.** `clipcite-eval run-local` corrió sobre ellas, también sobre las de `tema-3-3` y `tema-3-4`, que son la partición de prueba del piloto, y esa medida motivó el cambio de la pata léxica de `db/migrations/0004_lexical_any_term.sql`. Por eso: las ejecuciones sobre borradores no cuentan entre las 5 de `evals/TEST_RUNS.md`; las preguntas que el autor escriba o reescriba se redactan viendo la clase y sin mirar los resultados de `docs/eval/piloto.md`; y el informe del piloto revisado dice que la pata léxica se cambió a raíz de preguntas de prueba.

| Archivo | Sustituye a | Qué falta para promoverlo |
|---|---|---|
| `boundaries/<video>.json` | `evals/golden/boundaries/<video>.json` (T-015) | Recorrer cada clase y corregir cada frontera: el instante en que aparece la diapositiva nueva |
| `word-times.json` | `evals/golden/word-times.json` (T-015) | Escuchar cada instante y corregirlo al arranque audible de la palabra |
| `pilot.jsonl` | `evals/golden/pilot.jsonl` (T-015) | Revisar cada pregunta viendo la clase, reescribir al menos 18, poner `gold_slide_idx` y quitar la marca de borrador de `notes` |

## Formato de los archivos de alineación

`boundaries/<video>.json` es un objeto con `corpus`, `video`, `boundaries_s` (segundos, en orden), `builds_s`, `labeled_on`, `status` y `notes`. Una frontera es el instante en que la pantalla empieza a mostrar otra diapositiva, o pasa de una diapositiva a algo que no lo es; el comienzo del video no cuenta. Lo que aparece sobre la misma diapositiva (una viñeta, una flecha, un paso de animación) no es frontera y va en `builds_s`, que `clipcite-eval alignment` no lee: así se puede recalcular el F1 con la otra definición sin volver a etiquetar.

`word-times.json` es un objeto con `corpus`, `video`, `words` (lista de `{"w": palabra, "t": segundos}`, el instante en que empieza), `labeled_on`, `status` y `notes`. `clipcite-eval alignment` empareja las etiquetas de cada texto (sin mayúsculas ni puntuación) una a una con palabras de ese texto en la transcripción, con el menor error total.

`boundaries/<video>.json` lleva además `split`: `dev` para la clase con que se ajusta el detector (`tema-3-7`) y `test` para las que lo miden. `clipcite-eval alignment` da el F1 de cada clase, el agrupado de las de `test`, que es el que decide E1, y el de todas.

`notes` de cada archivo dice qué es dudoso en él.

## Cómo se hizo cada borrador

- **Fronteras.** Hojas de contacto con un fotograma cada 2 s de cada clase completa, todas revisadas; en cada candidata, fotogramas cada 0,2 s a los dos lados (fotograma a fotograma en 74,9 s de `tema-3-3` y 12,8 s de `tema-3-7`) y la frontera en el primero que muestra la diapositiva nueva, redondeado a 0,1 s. Una señal propia de diferencia entre fotogramas solo sirvió para señalar candidatas: ninguna frontera se aceptó sin ver los fotogramas de antes y de después. Sin mirar nada de `data/public/` ni el código del detector. Las anotaciones a mano del profesor (tinta roja) no cuentan como frontera ni van en `builds_s`. En las tres clases todos los cambios son cortes, sin cámara ni otras ventanas; una diapositiva de menos de 2 s solo se habría visto en la señal, que no mostró ninguna.
- **Tiempos de palabra.** Para cada pausa de al menos 250 ms entre 120 y 720 s de `tema-3-4`, el instante `t` es el primer bloque de 10 ms cuya energía en `audio.wav` supera el nivel de pausa más un 10 % de la distancia hasta el nivel típico del habla (percentiles 10 y 50 de la energía del tramo), y la palabra es la primera de la transcripción que empieza después de la mitad de la pausa, si tiene cuatro letras o más y no se tomó ya. Sesgo conocido: solo hay palabras tras una pausa, donde el arranque se ve en la señal y donde la transcripción suele acertar más, y la identidad de la palabra sale de la propia transcripción.
- **Preguntas.** Redactadas desde la transcripción con tiempos de palabra y fotogramas decodificados del video, sin ver `moments.json`, `slides.json`, `ocr.json` ni ejecutar búsquedas en ese momento. Cada respuesta `visual` se leyó en un fotograma. Ninguna repite cuatro palabras seguidas de la transcripción (comprobado con un guion), y en las `parafrasis` ninguna palabra de contenido coincide con la del tramo. `gold_slide_idx` es nulo: el índice de diapositiva sale del índice, que el borrador no podía ver.

## Cómo se usan

```
uv run clipcite-eval alignment --boundaries evals/drafts/boundaries --word-times evals/drafts/word-times.json
uv run clipcite-eval validate evals/drafts/pilot.jsonl --min-count 30
uv run clipcite-eval run-local --suite pilot-draft --pipeline lexical-fixed60,lexical-moments --report docs/eval/piloto.md
```
