# Piloto de alineación (experimento E1)

> **Sobre etiquetas en borrador, no revisadas.** Las fronteras, los tiempos de palabra y las 30 preguntas de este informe son borradores de `evals/drafts/` (fronteras y preguntas de un modelo, tiempos de palabra de un guion) que el autor aún no revisó. Ninguna cifra de aquí es el veredicto de M1: lo es la misma medida repetida sobre `evals/golden/` cuando el autor haya revisado las etiquetas (T-015).

## Umbrales

Los de E1 en `docs/evaluation-plan.md`, sección 6. La lectura de esta tabla se escribió antes de la primera medida sobre los borradores, en el mismo cambio que las cifras, así que solo queda fijada de verdad para la medida sobre `evals/golden/`:

| Medida | Pasa si | Sobre qué |
|---|---|---|
| F1 de fronteras de diapositiva, tolerancia ±2 s | ≥ 0,80 | Las fronteras de `tema-3-3` y `tema-3-4` juntas (micropromedio) |
| Deriva de tiempos de palabra, percentil 95 | ≤ 2 s | 100 palabras de 10 minutos de `tema-3-4` |
| Recall@5 de `lexical-moments` frente a `lexical-fixed60` | La diferencia media pareada (`lexical-moments` − `lexical-fixed60`) es ≥ 0 | Las 27 preguntas con respuesta del piloto, de las tres clases |

Una clase ajusta y dos miden (riesgo de T-015): `tema-3-7` es la de ajuste (partición `dev` del piloto) y `tema-3-3` y `tema-3-4` las de medida (`test`). El detector se usa con el umbral y la permanencia que fijó T-010, sin barrido; el F1 se da también por clase y sobre las tres, como información. La recuperación no se ajusta en el piloto, así que Recall@5 se mide sobre las preguntas de las tres clases. "No pierde" se lee como diferencia puntual no negativa: con 27 preguntas una sola pregunta mueve Recall@5 en 0,037, así que el intervalo de la diferencia se reporta pero no decide.

## Fronteras y tiempos de palabra

Medido el 2026-12-21 con:

```
uv run clipcite-eval alignment --boundaries evals/drafts/boundaries --word-times evals/drafts/word-times.json
```

| Clase | Fronteras etiquetadas | Detectadas | Precisión | Exhaustividad | F1 (±2 s) |
|---|---|---|---|---|---|
| `tema-3-3` (medida) | 6 | 5 | 1,000 | 0,833 | 0,909 |
| `tema-3-4` (medida) | 5 | 5 | 1,000 | 1,000 | 1,000 |
| `tema-3-7` (ajuste) | 5 | 5 | 1,000 | 1,000 | 1,000 |
| Clases de medida juntas (`boundaries test`) | 11 | 10 | 1,000 | 0,909 | **0,952** |
| Las tres | 16 | 15 | 1,000 | 0,938 | 0,968 |

La frontera perdida es la de 123,1 s de `tema-3-3`, la que el borrador marca como dudosa: cambia solo el recuadro superpuesto, con el mismo gráfico y el mismo título, y el número de página pasa de 2 a 3. La huella perceptual de 64 bits no la distingue. Las tres clases tienen pocas diapositivas (5 o 6 cada una) y todos los cambios son cortes, así que estas cifras dicen poco de lo que pasará con un curso de muchas diapositivas o con fundidos.

Deriva de tiempos de palabra sobre 100 palabras de la transcripción de `tema-3-4` entre 120 y 720 s, cada una tomada una sola vez y emparejada con su propia etiqueta: mediana **0,145 s**, percentil 95 **1,085 s**. El borrador toma el arranque de cada palabra de la energía del audio tras una pausa, no de oído (`evals/drafts/README.md`), así que mide el acuerdo con esa señal en las palabras que siguen a una pausa, no la deriva en cualquier palabra.

## Recuperación léxica

<!-- clipcite-eval run-local: begin -->
Suite `pilot-draft`, generado el 2026-12-21 (UTC) con:

```
uv run clipcite-eval run-local --suite pilot-draft --pipeline lexical-fixed60,lexical-moments --report docs/eval/piloto.md
```

Pata léxica de `search_moments` sobre el índice local, 10 resultados por pregunta; un acierto solapa un tramo correcto con tIoU ≥ 0,3, y las preguntas `sin_respuesta` no cuentan. Entre paréntesis, el intervalo del 95 % por remuestreo (1.000 remuestras, semilla 7).

| Variante | Preguntas con respuesta | Recall@1 | Recall@5 | Recall@10 | MRR |
|---|---|---|---|---|---|
| lexical-fixed60 | 27 | 0,185 | 0,296 (0,148 a 0,481) | 0,444 | 0,243 |
| lexical-moments | 27 | 0,296 | 0,444 (0,259 a 0,630) | 0,556 | 0,355 |

Recall@5 de `lexical-moments` − `lexical-fixed60`: +0,148 (IC 95 %: +0,037 a +0,296).
<!-- clipcite-eval run-local: end -->

## Veredicto sobre los borradores

Sobre etiquetas en borrador, no revisadas, los tres umbrales se cumplen: F1 de fronteras 0,952 ≥ 0,80, deriva p95 1,085 s ≤ 2 s, y `lexical-moments` supera a `lexical-fixed60` en Recall@5 por +0,148 (IC 95 %: +0,037 a +0,296). **Pasaría.** No es el veredicto de M1: falta que el autor revise las fronteras recorriendo cada clase, verifique de oído los 100 tiempos de palabra, revise y reescriba las preguntas (al menos 18 de 30 deben ser suyas, `evals/drafts/README.md`) y cronometre 10 búsquedas a mano y 10 con el sistema, que sustituyen al supuesto A-1 de `docs/prd.md`. Con las etiquetas revisadas en `evals/golden/`, se repiten las tres órdenes con `--boundaries evals/golden/boundaries`, `--word-times evals/golden/word-times.json` y `--suite pilot`.

Hallazgo de la medida: con la consulta léxica de T-018, que exigía todos los términos de la pregunta en un mismo momento, 26 de las 27 preguntas con respuesta no encontraban ningún momento y las dos variantes daban Recall@5 de 0,037. La pata léxica busca ahora cualquier término (`db/migrations/0004_lexical_any_term.sql`, fila de T-018 del 2026-12-21 en `docs/open-questions.md`); las cifras de arriba son con ella. El cambio vino de medir con preguntas que incluyen las de la partición de prueba; las ejecuciones sobre borradores no cuentan en `evals/TEST_RUNS.md` (`evals/drafts/README.md`).
