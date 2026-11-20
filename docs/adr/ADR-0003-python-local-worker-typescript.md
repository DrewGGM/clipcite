# ADR-0003: Indexación en Python local y consulta en un Worker de TypeScript

## Estado
Aceptada — 2026-11-19

## Reversibilidad
- **Tipo de puerta:** de un solo sentido para el servicio de consulta; la canalización podría reescribirse por etapas.
- **Costo de revertir:** reescribir el servicio en otro lenguaje y otro anfitrión; unas 25 horas.
- **Disparador de revisión:** los límites del plan gratuito de Workers impiden la ruta de consulta (más de 50 subpeticiones o CPU insuficiente), o aparece un anfitrión gratuito y siempre encendido para un binario.

## Contexto
La indexación necesita modelos en GPU (transcripción, embeddings de imagen) cuyo ecosistema está en Python, y solo hay una GPU: la del portátil. El demo debe estar siempre disponible sin costo. El autor es más fuerte en Go, Java y TypeScript; conoce Cloudflare Workers. Un portafolio sin Python queda fuera del filtro de palabras clave de la mayoría de vacantes del área ([Heavybit](https://heavybit.com/library/article/so-you-want-to-be-an-ai-engineer), muestra pequeña).

Límites del plan gratuito de Workers: 10 ms de CPU por petición, 50 subpeticiones, 100.000 peticiones al día ([límites](https://developers.cloudflare.com/workers/platform/limits/)). La ruta de consulta hace 4 a 6 subpeticiones y casi todo su tiempo es espera de red, que no cuenta como CPU.

## Factores de decisión
* **Imprescindible** — el demo vive sin costo y sin procesos que vigilar.
* **Imprescindible** — la indexación usa la GPU local y no exige más de 8 GB.
* **Deseable** — Python visible en el repositorio, en la parte donde es la herramienta correcta.
* **Deseable** — ninguna lógica de recuperación duplicada entre lenguajes.

## Decisión
- **Canalización, laboratorio y harness:** Python 3.12, un solo paquete `clipcite` con dos comandos (`clipcite`, `clipcite-eval`), gestionado con uv.
- **Servicio de consulta:** TypeScript sobre Cloudflare Workers con Hono; la interfaz React se sirve como recursos estáticos del mismo Worker.
- **Ningún modelo corre en el servicio.** Embedding de consulta, reordenamiento y generación son llamadas a un proveedor detrás de las interfaces `Embedder`, `Reranker` y `Generator`.
- La lógica compartida entre ambos lados no se duplica: vive en SQL (ADR-0002).

## Consecuencias
### Positivas
- El demo cuesta cero en reposo y no tiene servidor que parchear.
- Python queda donde aporta: modelos, datos, métricas.
- El servicio es pequeño: orquesta llamadas y valida.
### Negativas
- **Se renuncia a Go**, el lenguaje más fuerte del autor. El proyecto no demuestra esa fortaleza.
- Dos cadenas de herramientas (uv y pnpm) y dos conjuntos de reglas de estilo.
- El espacio vectorial de la consulta depende de un modelo alojado: para el corpus público, índice y consulta deben embeberse con el mismo servicio.
### Riesgos
- El controlador de PostgreSQL desde un Worker, en local y en la nube, no está probado en este proyecto: lo resuelve el esqueleto andante (Q-4).
- Validación de citas y progreso del estudiante existen solo en TypeScript; si el laboratorio necesitara recalcularlos, habría duplicación. Hoy no los necesita: los lee de la respuesta de la API.
### Puntos de sensibilidad
- El límite de 10 ms de CPU: cualquier cómputo propio (fusionar, ordenar, validar) debe ser lineal y pequeño; por eso la fusión está en SQL.
### Puntos de compensación
- **Costo frente a control:** un proveedor alojado decide precios, límites y disponibilidad de modelos. Se compensa con interfaces estrechas y el modo extractivo.
- **Ajuste al autor frente a ajuste al anfitrión:** se elige el lenguaje que el anfitrión gratuito ejecuta de forma nativa.

## Alternativas consideradas
1. **Servicio en Go** — exige un anfitrión de contenedores o máquina virtual; no se identificó uno gratuito y siempre encendido, y obligaría a reimplementar o a exponer por red la recuperación.
2. **Servicio en Java con Spring** — mismo problema de anfitrión, con arranque más lento.
3. **Todo en Python con un servidor web** — permitiría modelos locales en línea, pero necesita una máquina con memoria suficiente todo el tiempo.
4. **Indexación en la nube** — la transcripción alojada no se costeó, y el corpus privado no puede salir del equipo (ADR-0004).

## Notas de implementación
- Regla de importaciones: solo `api/src/providers/**` puede nombrar un proveedor o un identificador de modelo; se comprueba en cada integración.
- El Worker no importa bibliotecas de modelos ni de tokenización pesada.
- Identificadores de modelo y precios viven en un archivo por lado, con la fecha en que se verificaron.
