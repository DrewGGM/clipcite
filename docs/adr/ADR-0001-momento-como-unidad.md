# ADR-0001: El momento alineado a diapositiva es la unidad de búsqueda, cita y etiqueta

## Estado
Aceptada — 2026-11-19

## Reversibilidad
- **Tipo de puerta:** de un solo sentido para el esquema y el índice; de dos sentidos para las etiquetas.
- **Costo de revertir:** reindexar todo el corpus (horas de GPU) y migrar tablas; unas 10 horas de trabajo. Las etiquetas del conjunto dorado no se pierden porque son intervalos de tiempo, no identificadores de momento.
- **Disparador de revisión:** F1 de fronteras de diapositiva por debajo de 0,80 en el piloto (M1), o Recall@5 de la variante con momentos por debajo de la variante con ventanas fijas.

## Contexto
La respuesta debe citar un minuto y una diapositiva. Hay dos señales con relojes distintos: palabras con tiempo de inicio y fin, y fotogramas de la pantalla compartida. Hay que decidir cómo se trocea el video antes de etiquetar nada, porque el troceo define qué se embebe, qué se recupera y qué se muestra.

## Factores de decisión
* **Imprescindible** — la cita lleva una diapositiva sin ambigüedad.
* **Imprescindible** — las etiquetas sobreviven a un cambio de troceo.
* **Deseable** — el trozo cabe en el contexto de un modelo de reordenamiento y es reproducible en menos de dos minutos.
* **Deseable** — reglas deterministas, comprobables con pruebas de propiedades.

## Decisión
El video se divide en **momentos**: tramos continuos que no cruzan un cambio de diapositiva, de 90 s como máximo, cortados en el fin de frase más cercano a los 60 s, y unidos al vecino si duran menos de 15 s. Un momento tiene cero o una diapositiva. Las fronteras de diapositiva se detectan muestreando la pantalla a 1 fotograma por segundo y comparando huellas perceptuales consecutivas; un cambio cuenta si la distancia supera el umbral durante al menos 2 s.

El conjunto dorado etiqueta **intervalos de tiempo** y un índice de diapositiva por video, nunca identificadores de momento. Un momento recuperado acierta si su solapamiento temporal con el tramo correcto supera el umbral.

## Consecuencias
### Positivas
- Cada cita tiene una diapositiva definida; la interfaz no tiene que elegir entre varias.
- Cambiar los parámetros de troceo no invalida el etiquetado.
- El troceo es una función pura: se prueba sin video.
### Negativas
- Una explicación larga sobre una sola diapositiva se parte en varios momentos; la respuesta puede necesitar dos citas contiguas.
- Diapositivas que cambian cada pocos segundos (animaciones) producen momentos cortos que se fusionan y pierden precisión de diapositiva.
- Todo depende de la calidad de la detección de fronteras.
### Riesgos
- Videos sin pantalla compartida quedan troceados solo por duración; se acepta.
- El umbral de la huella perceptual puede no generalizar entre cursos con estilos de diapositiva distintos: se ajusta en videos de desarrollo y se valida en otros.
### Puntos de sensibilidad
- Umbral y tiempo de permanencia de la detección: mueven directamente el F1 de fronteras y, con él, SM-3.
- Duración máxima del momento: mueve recall (trozos cortos, más precisos) contra contexto para el generador.
### Puntos de compensación
- **Precisión de la cita frente a contexto de la respuesta:** momentos cortos citan mejor y responden peor. Se resuelve entregando al generador 8 momentos, que pueden ser contiguos.
- **Evaluabilidad frente a simplicidad:** etiquetar tiempos en vez de identificadores exige calcular solapamientos, pero permite comparar troceos.

## Alternativas consideradas
1. **Ventanas fijas de 60 s sobre la transcripción, diapositiva "más cercana" al citar** — más simple y sin dependencia de la detección; rechazada como diseño principal porque una ventana puede abarcar dos diapositivas. Se conserva como línea base B0 y como plan de reserva si M1 falla.
2. **Una diapositiva = un trozo** — la cita visual es perfecta, pero una diapositiva puede durar 10 minutos y el trozo no cabe en el reordenador ni localiza el minuto.
3. **Troceo semántico por cambio de tema** — depende de un modelo, no es determinista y la evidencia publicada es contradictoria: más recall de recuperación pero menor exactitud de extremo a extremo en los informes de segunda mano revisados ([Firecrawl](https://www.firecrawl.dev/blog/best-chunking-strategies-rag)).

## Notas de implementación
- `build_moments` vive en `py/clipcite/align/moments.py` y no hace E/S.
- Pruebas de propiedades: los momentos de un video no se solapan; toda palabra pertenece a exactamente un momento; ningún momento supera 90 s; ningún momento cruza una frontera.
- La variante `lexical-fixed60` del laboratorio implementa la alternativa 1 para medir la diferencia.
