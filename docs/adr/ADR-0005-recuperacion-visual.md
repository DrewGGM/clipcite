# ADR-0005: Recuperación visual — OCR más texto por defecto, imagen bajo criterio de promoción

## Estado
Aceptada — 2026-11-19

## Reversibilidad
- **Tipo de puerta:** de dos sentidos para el experimento; de un solo sentido para lo que se sirve en el demo, porque condiciona tamaño del índice y proveedores.
- **Costo de revertir:** quitar un brazo del demo es una migración y un cambio de configuración; unas 3 horas.
- **Disparador de revisión:** resultados del hito M5.

## Contexto
Parte de la información está solo en la diapositiva. Hay dos familias de solución: extraer el texto y buscarlo como texto, o embeber la imagen. La evidencia publicada no da un ganador claro. En ViDoRe V3 los recuperadores visuales superan a los textuales de tamaño similar y la interacción tardía supera al vector único, pero la mejor cifra del artículo (63,6 NDCG@10) la obtiene un pipeline textual con un reordenador fuerte, que suma 13,2 puntos ([ViDoRe V3](https://arxiv.org/html/2601.08620v1)). Sus documentos fuente están en inglés y francés; el español aparece solo como idioma de consulta. Las diapositivas de clase no son informes corporativos: poco texto, letra grande, diagramas y código.

Restricciones propias: 8 GB de VRAM, 1 GB en la base alojada, y que cualquier modelo servido en línea debe existir como API barata, porque el servicio no ejecuta modelos (ADR-0003). Un modelo de interacción tardía produce cientos de vectores por imagen; servirlo exige un almacén y una consulta que el diseño actual no tiene.

## Factores de decisión
* **Imprescindible** — comparar al menos un brazo de imagen contra OCR más texto con las mismas preguntas.
* **Imprescindible** — todo lo que corre en local cabe en 8 GB.
* **Deseable** — no añadir un segundo proveedor ni un segundo almacén al demo sin evidencia.
* **Deseable** — reportar costo de almacenamiento y de indexación por brazo, no solo calidad.

## Decisión
Se miden tres brazos sobre el subconjunto "visual" del conjunto dorado y sobre el conjunto completo:

1. **OCR más texto** — texto de diapositiva en la pata léxica y dentro del texto que se embebe. Es el brazo por defecto del demo.
2. **Imagen, vector único** — un embedding por diapositiva con un modelo imagen-texto multilingüe, consultado con el texto de la pregunta.
3. **Imagen, interacción tardía** — multivector por diapositiva con puntuación MaxSim, solo en el laboratorio, usado como recuperador y como reordenador de los candidatos de los otros brazos.

**Criterio de promoción al demo**, fijado antes de medir: un brazo de imagen se sirve solo si mejora el acierto de diapositiva en el subconjunto visual en al menos 0,10 absoluto sobre OCR más texto, no empeora Recall@5 global en más de 0,02, y el índice resultante del corpus público cabe en 300 MB. La interacción tardía no se sirve en v1 aunque gane: se reporta como techo y como trabajo futuro.

Máximo dos modelos por brazo de imagen. Candidatos de partida para interacción tardía: ColModernVBERT (250 millones de parámetros, MIT, [ficha](https://huggingface.co/ModernVBERT/colmodernvbert)) y ColQwen2 v1.0 (unos 2.200 millones de parámetros según [sbert.net](https://sbert.net/docs/multi_vector_encoder/pretrained_models.html), visto en resumen de búsqueda). Para el vector único, el candidato se elige al empezar M5 entre modelos imagen-texto multilingües con licencia permisiva; hoy no hay ninguno verificado (Q-6).

## Consecuencias
### Positivas
- El demo no depende de un modelo visual para funcionar.
- La comparación responde una pregunta que la literatura deja abierta para diapositivas en español.
- Se reporta el costo real de cada brazo.
### Negativas
- El brazo que quizá sea mejor (interacción tardía) no llega al usuario en v1.
- La puntuación MaxSim se implementa en el laboratorio y no existe en el servicio.
### Riesgos
- Los modelos de interacción tardía candidatos se entrenaron con datos en inglés; puede que rindan mal con consultas en español. Es un resultado publicable, no un fracaso del experimento.
- No hay cifra publicada de VRAM para los candidatos; puede que el mayor no quepa con el tamaño de imagen por defecto. Se mide primero con 20 diapositivas.
- El subconjunto visual puede quedar pequeño (unas 25 preguntas) y las diferencias, dentro del ruido. Se reportan intervalos por remuestreo.
### Puntos de sensibilidad
- Resolución de entrada de la imagen: mueve VRAM, tiempo de indexación y calidad.
- Calidad del OCR: si el brazo 1 falla por el OCR y no por la búsqueda, la comparación mide el OCR.
### Puntos de compensación
- **Calidad frente a costo de almacenamiento:** multivector frente a un vector o ninguno por diapositiva.
- **Evaluabilidad frente a alcance servido:** se mide más de lo que se despliega.

## Alternativas consideradas
1. **Servir interacción tardía desde el inicio** — exige almacén multivector y cómputo de MaxSim en línea; no cabe en la arquitectura sin servidor ni en la capa gratuita, y no hay evidencia propia de que haga falta.
2. **Solo OCR más texto, sin brazo de imagen** — más barato, pero deja sin medir justo lo que el proyecto promete comparar.
3. **API de embeddings multimodales alojada como brazo principal** — existen (Voyage, Gemini, Cohere), con precios vistos solo en agregadores y contradictorios entre sí; añadir un proveedor de pago al camino crítico sin medición previa va contra el presupuesto. Puede entrar como segundo candidato del brazo 2.
4. **Describir cada diapositiva con un modelo de visión y buscar la descripción** — convierte imagen en texto con un costo por diapositiva; queda como variante futura si el OCR resulta ser el cuello de botella.

## Notas de implementación
- Embeddings de imagen en una tabla aparte por modelo, sin índice aproximado.
- Los vectores de interacción tardía se guardan en archivos locales bajo `data/`, no en la base.
- El informe de M5 incluye, por brazo: acierto de diapositiva, Recall@5, bytes por diapositiva, segundos de indexación por diapositiva y pico de VRAM.
