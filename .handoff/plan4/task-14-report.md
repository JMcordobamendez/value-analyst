# Task 14 — la plantilla de la nota y las guías de investigación y redacción

Rama feat/plan4-t14, base 005e9fb. Etiqueta de mutación p4-14.

## Qué se hizo
- `plugin/skills/value-analyst/templates/note.md`, `references/research.md`, `references/writing.md` y `tests/test_skill_template.py`, tal como el plan; 8 filas p4-14 (las 5 del plan y 3 propias).
- Aplicado el plan tal cual; los ficheros y las pruebas se escribieron a la vez (el rojo se vio solo como falta de temp root, no por ausencia de fichero). Las 7 pruebas del plan pasaron a la primera, también la del paso 7 (sin ningún marcador de la sección 11 que `render-note` no pueda rellenar: B-I2).
- Cambios sobre el plan, por el motor actual y los acuerdos:
  - research.md: regla 7 en una línea (A solo; o dos fuentes B/C independientes y con fecha, una C; D nunca sola); independencia por dominio registrable; fuente web sin fecha = débil; fuentes excluidas (resúmenes de IA, granjas de contenido, sin autor ni fecha) con `snapshot_excluded`; virtudes estoicas como juicio con evidencia o `no_lo_se`.
  - writing.md: una ancla de pregunta sobre una frase con cifras copia los comentarios `<!--valor:...-->` y `<!--/valor-->` de la nota renderizada (`anchor_not_in_note`); `references` sin formato de código (la prueba de contrato no lo conoce como palabra).
  - Una prueba nueva (`test_the_guides_say_what_rule_7_and_the_anchors_need`) ata esos puntos; tres filas de mutación para ellos.
- contract.toml no se tocó.

## Puerta
- Suite completa: 4837 passed in 362.29s. ruff: sin salida. p4-14: 8/8 KILLED (by assertion 8, by error 0, unknown 0). Filas de mutations.toml: 1727, todas con `old` una vez. git status limpio.

## Ronda de arreglos (rama feat/plan4-t14fix)
- I1: pruebas que atan los cinco `###` de la plantilla, los puntos obligatorios de la guía de investigación (dirección y propiedad, banderas rojas, solo transcripción, fila D, tipo de propietario, cifras de la web...) y las reglas de la guía de redacción. 19 filas p4-14 nuevas (las 13 mutaciones del revisor y otras): todas mueren.
- I2: la guía se limita a emisores de EE. UU. (10-K, DEF 14A, Form 4) y dice que lo no estadounidense llega con el Plan 5.
- m1/m2: los ejemplos de la guía de redacción se prueban ejecutando check-note (`hay 2000 en total` pasa, `2000 empleados`, `ROCE45`, `top-10` se rechazan; `Q4`, `FY23`, `10-K`, `Item 1A` y `1)` pasan). Textos corregidos.
- m3/m4: podcasts, otros consejos, generación y sucesión familiar, informe de remuneración (DEF 14A); marcador `voz.*` en el hueco de la plantilla. Hallazgo: un marcador `voz.*` pide muestra y dos sitios incluso con `no_lo_se` (`voice_sample`, `voice_one_site`); por eso el marcador va dentro del hueco `<<...>>` y la guía dice que sin muestra no hay marcador ni reseña citada. `fuentes:` puede ir vacío con `no_lo_se` en el resto de marcadores.
- m6: `check-delivery` da el hallazgo nuevo `verdict_in_note` (lista cerrada de frases en español e inglés, fuera de tablas, citas «...» y la línea de no veredicto). Pruebas de aciertos y de usos inocentes. 4 filas p4-12. La guía lo dice con el código sin formato de código (el contrato aún no lo conoce): Task 13 debe añadir `verdict_in_note` a `[findings.check-delivery]` y la guía puede ponerlo entonces entre comillas de código.
- m7: la guía dice que la regla de tendencias no la comprueba ningún comprobador, la hace cumplir el interrogatorio.
- Puerta: suite completa 4930 passed in 334.35s; ruff sin salida; p4-14 28/28 KILLED; p4-12 27/27 KILLED; 1785 filas, anchors únicos, ningún label con menos filas que la base; git status limpio tras el commit.
