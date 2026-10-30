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

## I2 — «los 7 criterios de Graham» ya no es plantilla

- Commit: `b7f8306`.
- Pruebas rojas nuevas: `test_tokens.py::test_a_pattern_of_the_template_frees_its_number_and_no_more`
  con «Apple cumple los 7 criterios defensivos de Graham.» y «Apple supera 7 pruebas de Graham.»
  (el 7 queda sin dueño), y los mismos dos casos en
  `test_notecheck.py::test_a_figure_cannot_get_past_the_check_by_touching_a_letter_or_borrowing_a_pattern`
  (`uncited_number 7`). Caso de control «Cumple 1 de 7 criterios.» (el 7 libre, el 1 no).
- **Pruebas fijadas que cambian** (el comportamiento debía cambiar):
  - `test_tokens.py`, caso «Mira 5 empresas y 7 criterios nuevos de Graham.»: antes dejaba `["5"]`, ahora
    `["5", "7"]`.
  - `test_notecheck.py::test_dates_pages_years_and_the_template_need_no_source`: la frase
    «Cumple los 7 criterios del Graham…» pasa a «Se mide cada uno de 7 criterios del Graham…» (la
    plantilla sigue libre como denominador).
- Arreglo: `tokens.TEMPLATE_NUMBERS` pierde `\b(7) (?:criterios|pruebas)\b`; queda
  `\bde (7) (?:criterios|pruebas)\b`. «5 fuentes» y «15 puntos de Fisher» siguen aparcados (Plan 4).
- Mutación: 1 fila `p3-11` nueva (volver a aceptar el 7 sin «de»), KILLED. La fila previa
  «every "de 7" is the template» sigue anclada.

