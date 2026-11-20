# Registro de decisiones de arquitectura

Solo las decisiones difíciles de revertir tienen ADR. Las reversibles se toman en la tarea que las necesita y se anotan en `docs/open-questions.md` si quedan pendientes.

| ID | Título | Estado | Fecha |
|---|---|---|---|
| [ADR-0001](ADR-0001-momento-como-unidad.md) | El momento alineado a diapositiva es la unidad de búsqueda, cita y etiqueta | Aceptada | 2026-11-19 |
| [ADR-0002](ADR-0002-postgres-pgvector-sql-hibrido.md) | PostgreSQL con pgvector como único almacén y recuperación híbrida en SQL | Aceptada | 2026-11-19 |
| [ADR-0003](ADR-0003-python-local-worker-typescript.md) | Indexación en Python local y consulta en un Worker de TypeScript | Aceptada | 2026-11-19 |
| [ADR-0004](ADR-0004-frontera-corpus-publico-privado.md) | Frontera dura entre corpus público y corpus privado | Aceptada | 2026-11-19 |
| [ADR-0005](ADR-0005-recuperacion-visual.md) | Recuperación visual: OCR más texto por defecto, imagen bajo criterio de promoción | Aceptada | 2026-11-19 |
| [ADR-0006](ADR-0006-perfiles-seudonimos.md) | Perfiles de estudio seudónimos, sin cuentas | Aceptada | 2026-11-19 |

Para añadir una: copiar la estructura de cualquiera de las existentes, numerar en secuencia y enlazarla aquí. Una ADR no se edita para cambiar la decisión: se escribe otra que la reemplaza y se marca la anterior como "Reemplazada por ADR-XXXX".
