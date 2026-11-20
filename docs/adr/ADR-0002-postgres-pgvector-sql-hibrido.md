# ADR-0002: PostgreSQL con pgvector como único almacén y recuperación híbrida en SQL

## Estado
Aceptada — 2026-11-19

## Reversibilidad
- **Tipo de puerta:** de un solo sentido.
- **Costo de revertir:** reescribir la recuperación en otro motor, las migraciones y la exportación; unas 20 horas.
- **Disparador de revisión:** el corpus supera 1 GB en la base alojada, o la pata léxica nativa resulta claramente peor que BM25 en el conjunto de desarrollo y eso explica fallos del análisis.

## Contexto
Hacen falta: búsqueda léxica en español, búsqueda vectorial, filtros por curso y clase, tablas relacionales para conceptos, perfiles y rastros, y un lugar gratuito donde viva el demo. El corpus es pequeño: unos 3.000 momentos. El autor domina PostgreSQL. La característica rectora es la evaluabilidad: la misma recuperación debe ejecutarse desde el servicio y desde el laboratorio.

## Factores de decisión
* **Imprescindible** — una sola implementación de la recuperación híbrida, llamable desde TypeScript y desde Python.
* **Imprescindible** — capa gratuita que no exija intervención manual para seguir viva.
* **Deseable** — léxico y vectores en el mismo motor, para fusionar en una consulta.
* **Deseable** — motor conocido por el autor.

## Decisión
Un solo PostgreSQL con la extensión pgvector. En local, un contenedor. En el demo, Neon en su capa gratuita: 1 GB por proyecto, pgvector incluido, suspensión del cómputo tras 5 minutos sin actividad ([Neon](https://neon.com/pricing)).

La recuperación híbrida es la función SQL `search_moments`: texto completo con configuración `spanish`, distancia coseno exacta sobre vectores de media precisión de 1.024 dimensiones, y fusión por rangos recíprocos. Sin índice vectorial aproximado mientras ninguna tabla pase de 50.000 filas.

## Consecuencias
### Positivas
- Servicio y laboratorio ejecutan exactamente la misma consulta; la prueba de paridad es trivial.
- Recall exacto en la pata densa: un factor menos que explicar en la tabla.
- Filtros por curso y clase son un `WHERE`.
- Un solo servicio que respaldar, migrar y exportar.
### Negativas
- La pata léxica no es BM25: no normaliza por longitud de documento de la misma forma. La tabla debe decirlo.
- La primera consulta tras un rato de inactividad paga el arranque de la base. Se mide y se reporta aparte.
- Se renuncia a usar D1 y Vectorize, que el autor ya conoce.
### Riesgos
- La versión de pgvector disponible en el proveedor puede no coincidir con la local; se fija la imagen local y se comprueba la versión al migrar.
- Cambios en la capa gratuita del proveedor. Mitigación: el índice se exporta a un volcado SQL que se carga en cualquier PostgreSQL con pgvector.
### Puntos de sensibilidad
- La configuración de texto `spanish` (lematización y palabras vacías) afecta directamente la línea base B0.
- Si el corpus crece 20 veces, el recorrido exacto deja de ser gratis y entra el índice aproximado.
### Puntos de compensación
- **Evaluabilidad frente a rendimiento léxico:** se acepta una pata léxica más simple a cambio de una sola implementación.
- **Costo frente a latencia en frío:** escalar a cero es lo que hace gratis el demo y lo que hace lenta la primera consulta.

## Alternativas consideradas
1. **Cloudflare Vectorize + D1** — Vectorize ofrece 5 millones de dimensiones almacenadas gratis (unos 4.880 vectores de 1.024 dimensiones, justo en el límite de este corpus), solo búsqueda vectorial con filtro de metadatos, topK de 50 como máximo con metadatos ([Vectorize](https://developers.cloudflare.com/vectorize/platform/limits/)). No se confirmó que D1 ofrezca búsqueda de texto completo. Obligaría a mantener un segundo índice léxico y a fusionar en la aplicación, es decir, dos implementaciones.
2. **Qdrant Cloud, capa gratuita** — 1 GB de RAM gratis ([Qdrant](https://qdrant.tech/pricing/)); seguiría haciendo falta una base relacional para conceptos, perfiles y rastros. Dos almacenes para 3.000 filas.
3. **Supabase** — PostgreSQL con pgvector, pero la capa gratuita pausa el proyecto tras una semana sin uso ([Supabase](https://supabase.com/pricing)), y un enlace de portafolio se abre de forma esporádica.
4. **Extensión BM25 para PostgreSQL** — no se investigó ninguna; queda como experimento si el análisis de fallos señala a la pata léxica.

## Notas de implementación
- Migraciones SQL numeradas en `db/migrations/`, aplicadas por `clipcite db migrate`.
- La función de aptitud es la prueba de paridad laboratorio-API (tarea T-029).
- Ningún archivo fuera de `db/migrations/` contiene SQL de recuperación; el servicio y el laboratorio solo invocan la función.
