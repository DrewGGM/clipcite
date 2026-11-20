# ADR-0006: Perfiles de estudio seudónimos, sin cuentas

## Estado
Aceptada — 2026-11-19

## Reversibilidad
- **Tipo de puerta:** de un solo sentido hacia cuentas reales: en cuanto se guarda un correo, hay datos personales que proteger para siempre.
- **Costo de revertir:** añadir cuentas después son unas 15 horas más un proveedor de identidad; los perfiles seudónimos existentes se podrían vincular a una cuenta presentando su credencial.
- **Disparador de revisión:** usuarios reales que piden continuidad entre dispositivos, o un piloto de pago.

## Contexto
El tutor necesita memoria por estudiante: qué preguntó, qué falló. Eso exige distinguir estudiantes, no identificarlos. El demo es público, lo opera una sola persona y no debe acumular datos personales. Construir autenticación con correo y contraseña es trabajo crítico de seguridad que no aporta al objetivo del proyecto.

## Factores de decisión
* **Imprescindible** — memoria persistente por estudiante entre sesiones del mismo navegador.
* **Imprescindible** — ningún dato identificativo almacenado.
* **Imprescindible** — un perfil no puede leer ni modificar otro.
* **Deseable** — borrado completo con una acción.

## Decisión
Un **perfil de estudio** se crea con una llamada sin datos. El servicio genera un identificador y una credencial aleatoria de 256 bits, guarda solo la huella SHA-256 de la credencial y la devuelve una única vez; el navegador la conserva en almacenamiento local. Toda ruta de perfil exige esa credencial como portador y resuelve el perfil a partir de ella: no hay identificadores de perfil en las rutas. Borrar el perfil elimina sus filas. Los perfiles sin actividad en 90 días se purgan.

No hay correo, nombre, contraseña ni recuperación. Perder la credencial es perder el historial, y la interfaz lo dice al crear el perfil.

## Consecuencias
### Positivas
- No hay contraseñas que proteger ni flujo de recuperación que atacar.
- El dato más sensible que queda es el texto de las preguntas, con retención corta.
- Al no haber identificadores en las rutas, no hay forma de pedir el perfil de otro por su número.
### Negativas
- Sin continuidad entre dispositivos ni recuperación.
- La credencial vive en almacenamiento local: un script inyectado en la página podría leerla. Se mitiga con política de contenido estricta y sin contenido de terceros ejecutable.
- Un visitante puede crear perfiles ilimitados; se acota con la cuota por visitante.
### Riesgos
- El texto libre de una pregunta puede contener datos personales que el propio usuario escribe. Mitigación: aviso en la interfaz, purga a 30 días, y no se envía a ningún sitio salvo al proveedor de inferencia para responderla.
### Puntos de sensibilidad
- La duración de la retención: más días facilitan el análisis de fallos; menos días reducen la exposición.
### Puntos de compensación
- **Privacidad frente a utilidad:** sin identidad no hay sincronización ni recuperación.
- **Seguridad frente a comodidad:** credencial portadora en almacenamiento local en lugar de cookie de sesión, para evitar el manejo de cookies entre orígenes y la protección contra falsificación de peticiones, a cambio de exposición ante scripts inyectados.

## Alternativas consideradas
1. **Proveedor de identidad gestionado** — correcto para un producto, pero introduce datos personales, un tercero y configuración que no se evalúa en este proyecto.
2. **Enlace mágico por correo** — sin contraseña, pero guarda correos y necesita un servicio de envío.
3. **Sin persistencia, memoria solo en la sesión** — no demuestra memoria por estudiante.
4. **Identificador en la URL para compartir entre dispositivos** — la URL se filtra en historiales y capturas.

## Notas de implementación
- La comparación de la huella usa igualdad en tiempo constante.
- Prueba de caso de abuso: con la credencial de A, ninguna ruta devuelve datos de B.
- Las rutas de perfil no aceptan un identificador de estudiante en ruta, consulta ni cuerpo; lo comprueba una prueba sobre el contrato OpenAPI.
