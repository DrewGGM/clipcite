---
artifact: blueprint
version: 0.1.0
updated: 2026-11-20
status: ready
---

# clipcite — índice del diseño

Estado: fase de diseño, sin código. Este archivo es un índice: un párrafo y un enlace por sección. El contenido vive en cada documento.

**Orden de lectura.** Para entender el proyecto: PRD → arquitectura → ADR. Para trabajar: [`../CONTRIBUTING.md`](../CONTRIBUTING.md) → [`plan/tasks.md`](plan/tasks.md) → solo lo que el bloque de la tarea nombre en "Leer primero".

## 1. Problema y usuarios → [prd.md](prd.md#1-resumen)

Encontrar una explicación concreta en decenas de horas de clase grabada hoy es adivinar la clase y arrastrar la barra. clipcite responde preguntas en español con citas al minuto y a la diapositiva. Usuario primario: el estudiante con clases grabadas; secundarios: creadores de cursos y el revisor técnico que juzga si el sistema está medido; adversario: el visitante anónimo del demo.

## 2. Especificación → [prd.md](prd.md)

Objetivo rector: que la cita sea correcta, medido como Recall@5 del tramo correcto (SM-1) frente a la línea base léxica B0, con contramétricas de abstención indebida, ejecuciones sobre prueba y gasto. Alcance: indexación por lotes, búsqueda híbrida citada, comparación visual, grafo de conceptos y tutor con memoria; fuera, cuentas, pagos, subida de video y multiinquilino. 25 requisitos funcionales (FR-1 a FR-25), 8 historias, supuestos A-1 a A-9.

- Glosario: [prd.md § 12](prd.md#12-glosario)
- Riesgos y pre-mortem: [prd.md § 7](prd.md#7-dependencias-y-riesgos)
- Monetización (hipótesis, no se construye): [prd.md § 9](prd.md#9-monetización)

## 3. Arquitectura → [architecture.md](architecture.md)

Dos cuantos de despliegue unidos por el esquema del índice como contrato: una canalización Python que corre en local con GPU y un servicio de consulta TypeScript en Cloudflare Workers, sobre un único PostgreSQL con pgvector. Característica rectora: evaluabilidad, es decir, cada etapa activable por configuración y cada número reproducible. La recuperación híbrida existe una sola vez, como función SQL.

- Módulos y fronteras: [architecture.md § 5](architecture.md#5-módulos-y-fronteras)
- Modelo de datos: [architecture.md § 4](architecture.md#modelo-de-datos)
- API (contrato en `api/openapi.yaml`, creado en T-004): [architecture.md § 7](architecture.md#7-api)
- Fallos y degradación: [architecture.md § 8](architecture.md#8-fallos-y-degradación)
- Lo que no se construye todavía: [architecture.md § 12](architecture.md#12-lo-que-deliberadamente-no-se-construye-todavía)
- Decisiones: [adr/README.md](adr/README.md) (ADR-0001 a ADR-0006, todas aceptadas)

## 4. Seguridad y privacidad → [security-baseline.md](security-baseline.md)

ASVS nivel 2 para el servicio de consulta y nivel 1 para la canalización local. Activos por orden: las grabaciones del corpus privado, el presupuesto del demo y el historial de los perfiles. Registro STRIDE TH-1 a TH-20, casos de abuso AB-1 a AB-7 y revisión contra el OWASP Top 10 para LLM. La frontera entre corpus público y privado es la ADR-0004.

## 5. Calidad, fiabilidad y pruebas → [testing-strategy.md](testing-strategy.md)

Reúne lo que en otros proyectos sería una línea base de calidad aparte: los cuatro niveles de validación como comandos literales, pruebas por componente según criticidad, desarrollo guiado por pruebas obligatorio en métricas, alineación, frontera de corpus y validación de citas, funciones de aptitud por característica de arquitectura, reglas de código, objetivos de servicio, política de margen de error, señales e integración continua.

- Niveles de validación: [testing-strategy.md § 1](testing-strategy.md#1-los-cuatro-niveles-de-validación)
- Funciones de aptitud: [testing-strategy.md § 4](testing-strategy.md#4-funciones-de-aptitud)
- Reglas de código: [testing-strategy.md § 5](testing-strategy.md#5-reglas-de-código)
- Objetivos de servicio y operación: [testing-strategy.md § 6](testing-strategy.md#6-fiabilidad-y-operación)

## 6. Evaluación → [evaluation-plan.md](evaluation-plan.md)

El entregable principal es la tabla de resultados. Conjunto dorado público de 100 preguntas con partición por clase congelada, métricas de recuperación con solapamiento temporal, de respuesta, de alineación, de costo y de latencia; líneas base B0 y B-largo; experimentos E1 a E9 con umbrales de decisión fijados antes de medir; análisis de fallos al cerrar M4.

Informes que crean las tareas (no existen todavía): `docs/eval/piloto.md` (T-015), `docs/eval/resultados.md` (T-027), `docs/eval/analisis-de-fallos.md` (T-030), `docs/eval/visual.md` (T-031), `docs/eval/grafo.md` (T-035), `docs/eval/tutor.md` (T-041).

## 7. Plan de implementación → [plan/tasks.md](plan/tasks.md)

43 tareas en 9 hitos. M0 es el esqueleto andante desplegado; M1 ataca el supuesto más riesgoso, la alineación de transcripción y diapositivas, con un veredicto escrito. Después, fundaciones, una historia por hito y cierre. Punto de control obligatorio tras M4.

- Hitos, trazabilidad FR → tareas, comprobación de consistencia y consultas de operación: [plan/README.md](plan/README.md)
- Definición de hecho y comandos: [../CONTRIBUTING.md](../CONTRIBUTING.md)
- Deuda técnica registrada: [plan/tasks.md](plan/tasks.md#registro-de-deuda-técnica)

## 8. Conceptos transversales → [architecture.md § 10](architecture.md#10-reglas-transversales)

Núcleo funcional sin E/S y borde imperativo; un solo lugar por decisión (recuperación en SQL, reglas de momento en `align/moments.py`, precios en `api/src/budget/pricing.ts`); configuración validada al arrancar; tiempos en segundos desde el inicio del video y fechas en UTC; prompts y modelos fijados como código; cadenas de interfaz en un catálogo `es`; lo determinista decide y el modelo redacta (AD-7).

## 9. Riesgos aceptados y deuda

- Riesgos aceptados AR-1 a AR-5: [security-baseline.md § 9](security-baseline.md#9-riesgos-aceptados)
- Deuda D-1 a D-6: [plan/tasks.md](plan/tasks.md#registro-de-deuda-técnica)

## 10. Preguntas abiertas → [open-questions.md](open-questions.md)

Q-1 a Q-9. Bloquean un hito: Q-1 (fuente del corpus público, M1), Q-4 y Q-5 (controlador de base y miniaturas, M0), Q-2 (consentimiento para el corpus privado, US-8).
