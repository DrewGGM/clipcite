# ADR-0004: Frontera dura entre corpus público y corpus privado

## Estado
Aceptada — 2026-11-19

## Reversibilidad
- **Tipo de puerta:** de un solo sentido en la dirección peligrosa: lo que se publica no se despublica.
- **Costo de revertir:** relajar la regla es borrar unas líneas; el daño de haberla relajado no tiene arreglo.
- **Disparador de revisión:** consentimiento escrito de la universidad y de los profesores para un uso concreto (Q-2).

## Contexto
El autor graba sus clases y las procesa para estudio personal. Esas grabaciones contienen voz e imagen de profesores y compañeros y, a veces, nombres dichos en voz alta. En Colombia la voz y la imagen se tratan como datos personales bajo la Ley 1581 de 2012 (según resúmenes de conceptos oficiales consultados solo de forma indirecta; ver `docs/security-baseline.md`). No hay consentimiento para publicar ni para ceder ese material a terceros. A la vez, el proyecto necesita un demo público y un conjunto de evaluación publicable.

## Factores de decisión
* **Imprescindible** — ninguna grabación, transcripción o captura de clases reales sale del equipo del autor.
* **Imprescindible** — el demo y el conjunto dorado público se apoyan solo en material con licencia verificada.
* **Deseable** — poder medir sobre las clases reales, que son el caso de uso auténtico.
* **Deseable** — que la regla no dependa de la disciplina del autor a las once de la noche.

## Decisión
Todo video pertenece a un corpus, y todo corpus declara `visibility: public | private`.

**Corpus público.** Solo entra un video si su entrada en `corpora/public/manifest.yaml` trae licencia de la lista permitida (CC BY 4.0, CC BY 3.0, CC0, dominio público), URL de origen, atribución, evidencia de la licencia y fecha de verificación. Se excluyen las licencias con cláusula no comercial o sin obra derivada. La construcción del corpus falla si falta algo. En YouTube la única licencia Creative Commons que un autor puede marcar es CC BY, y el filtro de búsqueda avanzada permite localizarla ([YouTube](https://support.google.com/youtube/answer/2797468?hl=en)); la marca la pone quien sube el video, así que se prefieren canales institucionales y se registra la evidencia por video.

**Corpus privado.** Sus archivos viven en `data/private/`, fuera del control de versiones. Su índice vive solo en el PostgreSQL local. Los adaptadores de proveedores alojados no se pueden obtener para un corpus privado: la función que los entrega recibe la visibilidad y lanza un error. La exportación a la base alojada rechaza corpus privados. De su evaluación se publican únicamente números agregados; sus preguntas, que pueden citar contenido de clase, tampoco se versionan.

## Consecuencias
### Positivas
- La fuga exige saltarse a propósito tres barreras independientes: el registro de proveedores, la exportación y la verificación del repositorio.
- El demo es defendible: cada video tiene su licencia y su atribución a la vista.
- El conjunto dorado público se puede publicar completo.
### Negativas
- El corpus privado solo puede usar modelos que corran en 8 GB; por defecto se evalúa en recuperación y alineación, sin respuesta redactada.
- Dos corpus significan etiquetar dos veces si se quieren números en ambos.
- Excluir licencias no comerciales deja fuera catálogos grandes en español (por ejemplo, el de Khan Academy, que según fuentes secundarias usa CC BY-NC-SA).
### Riesgos
- Que no haya suficiente material en español bajo las licencias permitidas (Q-1). Reserva: clases en inglés con licencia verificada, declarando que el demo no prueba el caso en español.
- Que quien marcó CC BY en un video no tuviera los derechos. Mitigación: canales institucionales, evidencia archivada, retirada inmediata ante reclamo.
- Descargar el video desde una plataforma puede chocar con sus condiciones de uso aunque la licencia permita reutilizar la obra (Q-3).
### Puntos de sensibilidad
- La lista de licencias permitidas determina el tamaño del corpus público posible.
### Puntos de compensación
- **Privacidad frente a evaluabilidad:** el caso de uso real no puede publicarse; se publica uno análogo y se reportan del real solo los números.
- **Privacidad frente a calidad:** el corpus privado renuncia a los modelos alojados, que pueden ser mejores.

## Alternativas consideradas
1. **Anonimizar las grabaciones** (difuminar caras, alterar voces, tachar nombres) — costoso, imperfecto y no resuelve los derechos sobre el contenido de la clase.
2. **Publicar solo transcripciones** — siguen conteniendo nombres y el contenido intelectual del profesor.
3. **Un solo corpus con una bandera por video** — una bandera olvidada publica un video; la separación por corpus, directorio y base reduce los errores posibles.
4. **Pedir consentimiento ahora** — es el camino correcto para ampliar el uso, pero su resultado no se controla y no puede bloquear el proyecto.

## Notas de implementación
- `get_embedder(name, visibility)`, `get_reranker(...)`, `get_generator(...)`: única vía de acceso; prueba con transporte de red sustituido que cuenta cero llamadas para corpus privados.
- `clipcite export` consulta `corpus.visibility` y aborta para `private`.
- `scripts/check_no_media.py` falla si un archivo versionado coincide con extensiones de medios o con rutas de transcripción; corre en cada integración y antes de cada commit.
- `.gitignore` excluye `data/`, medios, transcripciones y volcados.
