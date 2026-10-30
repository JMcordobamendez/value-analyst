# Ronda final de arreglos — Plan 3 (informe)

Rama `feat/plan3-final`, base `7d4dc2f`. Alcance: el «Ruling, final fix round» de `progress.md`.
Cada punto: prueba roja primero, un commit pequeño, filas de mutación para la lógica nueva.

## I1 — signo tecleado delante de un ancla (`anchor_signed`)

- Commit: `843f762`.
- Pruebas (rojas antes del cambio, 13 casos): `tests/test_notecheck.py::test_a_sign_typed_against_an_anchor_is_a_finding`
  (`-`, `−`, `+`, `–`, `—`, `\-`, `-**`, `+_`, `` -` ``, «fue de -», `(-`, `«+`),
  `test_a_dash_after_a_word_or_a_figure_or_apart_is_not_a_sign` (`2020-`, `a-`, `x−`, `™-`, `_-`, signo
  separado por espacio, viñeta `- `) y `test_a_signed_anchor_says_how_to_fix_it`.
- Arreglo: `notecheck._sign_before` mira el texto original de la nota (no la vista), salta las marcas
  `*_`` ` del énfasis y aplica la regla de `numeric_tokens` (lo de antes normalizado con NFKC no puede ser
  letra, dígito ni `_`). Si el ancla es correcta y lleva signo pegado: hallazgo regla 2 `anchor_signed`,
  token = signo + texto del ancla. Un ancla con valor erróneo sigue dando su código de valor (no se duplica).
- Recorre hacia atrás desde el ancla (no corta el prefijo de la nota: lineal en el número de anclas).
- `render-note` no avisa; el código está en el catálogo de 0007.
- Mutación: 6 filas `p3-11` nuevas, 6 KILLED (assertion).

