# clipcite — preguntas abiertas

Documento vivo. Cada pregunta tiene dueño, qué bloquea, la tarea que la resuelve y, cuando se cierre, la resolución con fecha. Una pregunta resuelta no se borra: se marca y se conserva la razón. Lo que cambie el plan durante una tarea se anota aquí antes de tocar el código (protocolo de sesión de `docs/plan/tasks.md`).

Dueño de todas: el autor.

## Abiertas

| ID | Pregunta | Bloquea | Se resuelve en | Fecha límite | Reserva si no se resuelve |
|---|---|---|---|---|---|
| Q-1 | ¿Qué fuente aporta al menos 15 clases universitarias en español, con diapositivas en pantalla y licencia CC BY, CC0 o dominio público verificable por video? | M1 (T-013), demo público, A-2 | T-013 (3 clases); T-020 (15 clases) | Dos sesiones de búsqueda dentro de T-013 | Clases en inglés con licencia verificada (ADR-0004), declarado en el README |
| Q-2 | ¿La universidad y los profesores permiten usar las grabaciones propias en una evaluación cuyos números agregados se publican? | US-8, experimento E9, dorado privado, A-3 | Sin tarea: depende de una respuesta escrita externa | Antes de abrir E9 (tras M4) | Se evalúa solo sobre el corpus público; el corpus privado queda para uso personal |
| Q-3 | ¿Cómo se obtiene el archivo de cada video público sin chocar con las condiciones de uso de la plataforma, aunque la licencia permita reutilizar la obra? | T-013, T-020 | T-013 | Con Q-1 | Solo fuentes que ofrezcan descarga directa del archivo |
| Q-4 | ¿Qué controlador de PostgreSQL usa el Worker, en local y contra la base alojada en la capa gratuita? | T-004 (local), T-008 (desplegado) | T-008 | 6 dic 2026 (M0) | Si no hay camino gratuito: nueva ADR antes de seguir (riesgo de T-008) |
| Q-5 | ¿Dónde viven las miniaturas: almacén de objetos o recursos estáticos del despliegue? | T-008, T-026 | T-008 | 6 dic 2026 (M0) | Recursos estáticos mientras quepan en los límites del despliegue |
| Q-6 | ¿Qué modelo imagen-texto multilingüe, con licencia permisiva y que quepa en 8 GB, sirve para el brazo de vector único? | T-032 | T-032 | Inicio de M5 | API multimodal alojada solo para el corpus público, con su costo anotado (T-032) |
| Q-7 | ¿Hace falta generación local para el corpus privado, o bastan métricas de recuperación y alineación? | Respuestas redactadas sobre el corpus privado | Sin tarea; solo si US-8 lo exige | Tras resolver Q-2 | Corpus privado evaluado sin respuesta redactada (ADR-0004) |
| Q-8 | ¿Qué retienen los proveedores de inferencia de las preguntas que reciben, y durante cuánto tiempo? | Abrir el demo con generación (TH-20, AR-4) | Sin tarea asignada (ver C-6 en `docs/plan/README.md`) | Antes de desplegar T-021, primera tarea que envía preguntas a un proveedor | Aviso de privacidad que lo declara desconocido; solo contenido público y preguntas de demo |
| Q-9 | ¿Cuánto cuesta indexar una hora de video con transcripción y embeddings alojados? | Hipótesis de precios de la sección 9 del PRD (A-9) | Sin tarea: no se construye monetización | Ninguna | Los planes siguen como hipótesis sin costear |

## Resueltas

Ninguna todavía.

## Decisiones del punto de control

La decisión tras cerrar M4 (seguir, aplicar el recorte predefinido de `docs/prd.md` sección 4, o parar) se escribe aquí en T-030, con su razón y los números que la sostienen.

## Ideas aplazadas

Ideas surgidas durante una tarea que no están en su lista "Hecho cuando". Se anotan con la tarea de origen y se convierten en tarea nueva solo si un fallo medido las justifica.

| Fecha | Tarea de origen | Idea | Qué la justificaría |
|---|---|---|---|
