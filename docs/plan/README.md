# clipcite — plan: hitos, trazabilidad y consultas de operación

El trabajo se ejecuta desde [`tasks.md`](tasks.md), una tarea por sesión. Este archivo guarda lo que no cabe en un bloque de tarea: el orden de los hitos, la trazabilidad de requisitos y decisiones, el resultado de la comprobación de consistencia y las consultas SQL que sustituyen al panel de operación (`docs/testing-strategy.md`, sección 6).

## 1. Hitos

| Hito | Contenido | Tareas | Fecha objetivo | Punto de control |
|---|---|---|---|---|
| M0 | Esqueleto andante | T-001 a T-008 | 6 dic 2026 | Una pregunta recorre web → servicio → base → respuesta citada, en local y desplegada |
| M1 | Supuesto más riesgoso: la alineación | T-009 a T-015 | 20 dic 2026 | `docs/eval/piloto.md` dice "pasa" o "no pasa" frente a E1 |
| M2 | Fundaciones | T-016 a T-020 | 17 ene 2027 (con M3-M4) | Nada de M3 empieza antes de cerrar M2 |
| M3 | US-1 y US-2 en el demo | T-021 a T-026 | 17 ene 2027 | US-1 y US-2 demostrables por sí solas |
| M4 | US-3: tabla de resultados | T-027 a T-030 | 17 ene 2027 | Decisión de la apuesta 1 en `docs/open-questions.md` |
| M5 | US-4: recuperación visual | T-031 a T-033 | 21 feb 2027 | Criterio de promoción de la ADR-0005 aplicado |
| M6 | US-5: grafo de conceptos | T-034 a T-036 | 21 feb 2027 | Umbral de E7 aplicado |
| M7 | US-6 y US-7: tutor | T-037 a T-041 | 21 feb 2027 | E8 reportado |
| M8 | Cierre | T-042, T-043 | 28 feb 2027 | README final con la tabla de prueba |

```mermaid
flowchart LR
    M0 --> M1 --> M2 --> M3 --> M4
    M4 --> M5
    M4 --> M6
    M4 --> M7
    M6 -->|"T-034 → T-038, T-036 → T-040"| M7
    M5 --> M8
    M7 --> M8
```

M5 no comparte tareas previas con M6 ni M7 más allá de T-030; puede avanzar en paralelo. Camino crítico de la apuesta 2: T-034 → T-036 → T-040 → T-041 → T-043.

## 2. Trazabilidad

### Requisitos funcionales → tareas

| FR | Tareas |
|---|---|
| FR-1 | T-009, T-015 |
| FR-2 | T-010, T-012, T-015 |
| FR-3 | T-012, T-031 |
| FR-4 | T-011, T-015 |
| FR-5 | T-002, T-003, T-009 |
| FR-6 | T-013, T-020 |
| FR-7 | T-016, T-026 |
| FR-8 | T-004, T-017, T-018, T-021 |
| FR-9 | T-031, T-032, T-033 |
| FR-10 | T-022 |
| FR-11 | T-004, T-023, T-043 |
| FR-12 | T-023 |
| FR-13 | T-004, T-005, T-025 |
| FR-14 | T-018, T-021, T-025 |
| FR-15 | T-034, T-035 |
| FR-16 | T-036 |
| FR-17 | T-037 |
| FR-18 | T-038, T-041 |
| FR-19 | T-039, T-041 |
| FR-20 | T-040, T-041 |
| FR-21 | T-037, T-042 |
| FR-22 | T-006, T-014, T-015, T-019, T-020, T-027, T-028, T-029, T-030, T-035, T-041 |
| FR-23 | T-024, T-027, T-030, T-042 |
| FR-24 | T-024, T-043 |
| FR-25 | T-001, T-007, T-008, T-026 |

### Historias → hitos

| Historia | Prioridad | Hito |
|---|---|---|
| US-1 | P0 | M3 |
| US-2 | P0 | M1 (canalización), M3 (volcado y arranque) |
| US-3 | P0 | M4 |
| US-4 | P1 | M5 |
| US-5 | P1 | M6 |
| US-6, US-7 | P1 | M7 |
| US-8 | P2 | Sin tarea; condicionada a Q-2 (hallazgo C-1) |

### Decisiones → tareas

| ADR | Tareas que la citan |
|---|---|
| ADR-0001 | T-002, T-003, T-010, T-011, T-015 |
| ADR-0002 | T-002, T-004, T-008, T-017, T-018, T-021, T-029 |
| ADR-0003 | T-001, T-004, T-008, T-017, T-021, T-022, T-023 |
| ADR-0004 | T-003, T-007, T-013, T-016, T-020, T-026, T-034, T-043 |
| ADR-0005 | T-031, T-032, T-033 |
| ADR-0006 | T-037, T-038, T-042, T-043 |

## 3. Comprobación de consistencia

Pasada de solo lectura sobre `docs/prd.md`, `docs/architecture.md`, las ADR y `tasks.md`. Se repite al cerrar cada hito y se anota la fecha.

**Última ejecución: 2026-11-20.**

| ID | Categoría | Severidad | Dónde | Hallazgo | Recomendación | Estado |
|---|---|---|---|---|---|---|
| C-1 | Cobertura | MEDIA | `docs/prd.md` US-8; `docs/evaluation-plan.md` E9 | US-8 (medir sobre el corpus privado publicando solo agregados) no tiene tarea ni FR propio | Abrir una tarea tras M4 cuando Q-2 se resuelva: dorado privado de 50 preguntas, ejecución de `served` y `lexical-fixed60`, informe solo con agregados | Abierto |
| C-2 | Inconsistencia | ALTA | T-015, T-027; ADR-0002 (notas de implementación) | La línea base `lexical-fixed60` necesita ventanas fijas indexadas, pero el esquema solo tiene `moment` y `search_moments` busca sobre momentos. Además T-015 ejecuta `lexical-moments` con `run-local` antes de que exista `search_moments` (T-018), lo que obliga a escribir SQL de recuperación fuera de `db/migrations/`, cosa que la ADR-0002 prohíbe | Antes de T-015, decidir una de dos: (a) cargar `fixed_windows` como paquete de momentos en un corpus sombra (`<slug>-fixed60`) y buscar con la misma consulta léxica; (b) adelantar a M1 una versión léxica de `search_moments`. Registrar la decisión en `docs/open-questions.md` y ajustar "Tocar solo" de T-015 | Resuelto en T-015 con la opción (a), corpus sombra `<corpus>-fixed60`; `search_moments` ya existía (fila de T-015 del 2026-12-21 en `docs/open-questions.md`) |
| C-3 | Inconsistencia | MEDIA | `docs/testing-strategy.md` L2; T-017 | L2 excluía `gpu` e `integration` pero no `live`, así que `pnpm test` y la integración continua habrían ejecutado la prueba de T-017 que exige claves | Excluir `live` en L2 | Corregido en `docs/testing-strategy.md` |
| C-4 | Redacción | BAJA | `tasks.md`, protocolo de sesión, paso 6 | El ejemplo de commit `T-012: constructor de momentos` nombra la tarea equivocada: el constructor es T-011 | Cambiar el ejemplo | Corregido |
| C-5 | Ambigüedad | BAJA | T-004, último punto de "Hecho cuando" | Pide que la decisión de Q-4 quede escrita "por el propio cambio que la resuelve en una tarea aparte", pero T-004 no puede tocar `docs/**`; quien la escribe es T-008 | Quitar ese punto de T-004; T-008 ya lo cubre | Resuelto en T-008: la decisión de Q-4 está escrita en `docs/open-questions.md`. El punto sigue en el bloque de T-004 porque esa tarea ya está cerrada y T-008 no puede editarlo |
| C-6 | Cobertura | MEDIA | `docs/security-baseline.md` TH-20, AR-4; Q-8 | La retención de preguntas por el proveedor de inferencia vence "antes de abrir el demo", pero ninguna tarea la verifica. T-021 es la primera que envía la pregunta a un proveedor | Añadir a T-025 (aviso de privacidad) un punto: Q-8 resuelta y su resultado reflejado en el aviso | Abierto |
| C-7 | Inconsistencia | BAJA | ADR-0005 (notas); T-032 | La ADR pide embeddings de imagen "en una tabla aparte por modelo"; T-032 define una sola tabla `slide_embedding(slide_id, model, embedding vector)` con columna de modelo y dimensión sin fijar | Aclarar en T-032 si es una tabla por modelo o una tabla con columna `model` y dimensión fija por modelo | Abierto |
| C-8 | Cobertura | BAJA | Sección 4 de este archivo; T-024 | Las consultas de operación dependen de columnas que crea `0005_ops.sql` (T-024), pero T-024 no puede tocar este archivo | Añadir `docs/plan/README.md` a "Tocar solo" de T-024 | Abierto |

**Cobertura.** 25 de 25 requisitos funcionales tienen al menos una tarea. 43 de 43 tareas citan un FR; 27 citan además una ADR. Ninguna tarea contradice una ADR aceptada salvo C-2 y, en menor grado, C-7. T-004 consulta texto completo directamente sobre `moment.tsv` fuera de `search_moments`; es una desviación declarada y temporal que T-018 reemplaza.

**Métricas.** Requisitos 25 · Tareas 43 · Cobertura de FR 100 % · Historias sin tarea 1 (US-8, P2) · Hallazgos ALTA 1 · MEDIA 3 · BAJA 4.

## 4. Consultas de operación

Sustituyen al panel. Se ejecutan contra la base alojada con un cliente de PostgreSQL. Los nombres de columna son los previstos para `db/migrations/0005_ops.sql` (T-024): `query_trace(created_at timestamptz, variant text, stage_ms jsonb, tokens_in int, tokens_out int, cost_usd numeric, degraded boolean, abstained boolean)` y `usage_daily(day date, queries int, drafted int, cost_usd numeric)`. [SUPUESTO: si la migración los nombra distinto, estas consultas se corrigen en la misma tarea; ver C-8.]

**Latencia por etapa, últimos 7 días (p50 y p95).**

```sql
select date_trunc('day', created_at) as day,
       stage.key as stage,
       percentile_cont(0.5)  within group (order by stage.value::numeric) as p50_ms,
       percentile_cont(0.95) within group (order by stage.value::numeric) as p95_ms,
       count(*) as n
from query_trace, jsonb_each_text(stage_ms) as stage
where created_at >= now() - interval '7 days'
group by 1, 2
order by 1 desc, 2;
```

**Tráfico y respuestas reducidas por día** (el objetivo de modo reducido es ≤ 10 % semanal).

```sql
select date_trunc('day', created_at) as day,
       count(*) as queries,
       round(avg(degraded::int) * 100, 1)  as degraded_pct,
       round(avg(abstained::int) * 100, 1) as abstained_pct,
       round(sum(cost_usd), 4) as cost_usd
from query_trace
where created_at >= now() - interval '14 days'
group by 1
order by 1 desc;
```

**Saturación: fracción consumida del tope diario** (300 respuestas redactadas o 0,50 USD, lo que llegue antes).

```sql
select day,
       drafted,
       cost_usd,
       greatest(drafted / 300.0, cost_usd / 0.50) as budget_used
from usage_daily
where day >= current_date - 14
order by day desc;
```

Los errores por código salen de los registros estructurados del Worker (`request_id`, ruta, estado, duración), no de la base.
