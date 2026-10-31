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
