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

## R1 — los dos mensajes de `--run` en inglés

- Commit: `25e2827`.
- Prueba: `tests/test_run_cli.py` — `test_the_run_file_must_be_a_json_file` exige que el mensaje empiece
  por «--run must be a .json file»; `test_a_file_that_is_not_json_is_never_replaced` (3 casos) pasa de
  «no es un fichero de ejecución» a «is not a valor run file». Rojas con el `cli.py` anterior (4 fallos),
  verdes con el nuevo.
- Arreglo: textos del revisor en `_guard_run_path`. 0007 anota la regla: la CLI habla inglés; la nota,
  las tablas y el PDF, español.
- Sin fila de mutación (solo cambian dos literales; la prueba los fija).

## T10 N3 — `STRAY` y el mensaje de `table_not_alone`

- Commit: `5955fa8`.
- Pruebas: tres líneas nuevas en el parametrizado de casi-errores de `tests/test_notes.py`
  (`{ valor:…}`, `{valor:… sin cierre`, `x <!--valor:line.revenue@2023 120`), y
  `test_the_table_not_alone_message_says_what_is_checked` (roja antes: el mensaje decía «between blank
  lines»; además fija que `a\n{{valor-table:…}}\nb` se renderiza).
- Arreglo: el mensaje dice «a table marker goes alone on its line, with nothing before or after it on
  that line (no trailing spaces)».
- Mutación: 5 filas `p3-10` nuevas (quitar `|$`, quitar `re.M`, quitar `\s*` de la llave simple, exigir
  cierre en la llave simple, volver al mensaje viejo): 5 KILLED.

## `_EMAIL` lineal

- Commit: `b9b4c46`.
- Pruebas nuevas: `tests/test_redact.py` — equivalencia con `_EMAIL.sub` en 20.000 cadenas aleatorias del
  alfabeto `a.@-+% b_é` (semilla fija), seis casos conocidos (incluido el dominio voraz
  `a@b.c.a@b.c`) y una prueba de tiempo (< 0,1 s) con seis entradas hostiles de 20.000 caracteres.
  Roja antes (la función no existía; el patrón tardaba ~1 s).
- Arreglo: la versión del revisor (`_redact_emails`: cada `@dominio` una vez y el local hacia atrás sin
  pasar del último tapado). `_EMAIL` queda como definición/oráculo (lo usa también `test_run_cli`).
- Etiqueta de mutación: no había filas sobre `src/valor/redact.py`; el módulo nació en la tarea 17 del
  Plan 1 (`008cad1`), así que uso `task = 17`. 4 filas nuevas, 4 KILLED.

## F7 — la sintaxis del bloque de tabla en un solo módulo hoja

- Commit: `fc82efb`.
- `src/valor/tablesyntax.py` (no importa nada de valor): `NAME`, `TABLE_OPEN`, `TABLE_CLOSE`,
  `BLOCK_OPEN`, `BLOCK_CLOSE`, `open_tag`, `close_tag`, `table_blocks`. Lo usan `report` (escribe las
  etiquetas), `notes` (`TABLE_PLACEHOLDER` con `NAME`, `TABLE_OPEN`), `notecheck`, `pdfreport` y
  `printview`. `notes.TABLE_BLOCK` desaparece del código y pasa a `tests/test_tablesyntax.py` como oráculo.
- Comportamiento idéntico, con una diferencia interna: `table_blocks` busca el cierre de cada apertura con
  un `bisect` sobre los cierres de su nombre en vez de `str.find`. Motivo: dos mutantes de la versión movida
  (`BLOCK_CLOSE` sin `\n`, `close_tag` mal escrito) hacían que `find` devolviera -1 y el bucle no acabara
  (pytest muerto con -9, BROKEN). Con el `bisect` no hay camino que no avance.
- Pruebas: `tests/test_tablesyntax.py` — patrones iguales a los viejos, identidad de los objetos en los cinco
  módulos, la tabla que escribe `report.table` es un bloque de su nombre, diferencial contra la expresión
  regular vieja en 20.000 notas aleatorias, seis bordes, y que el módulo es hoja. El diferencial de
  `test_pdfreport.py` (`pieces`, `strip_comments`) sigue y ahora lee el oráculo de `test_tablesyntax`.
- Mutación: la fila `p3-10` «a table name with digits (accounts_bs_2) is not a marker» se re-ancla de
  `notes.TABLE_PLACEHOLDER` a `tablesyntax.NAME` (misma intención; KILLED por `RenderError`, la prueba espera
  que se renderice). 7 filas `p3-14` nuevas sobre `tablesyntax`, 7 KILLED (assertion).
- 0007: el párrafo de la sintaxis dice ahora dónde vive y quién la usa.
- Ninguna fila previa apuntaba al código movido de `table_blocks` (lo comprobé con un script sobre el toml).

