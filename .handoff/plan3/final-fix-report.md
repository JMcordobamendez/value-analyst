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

## Menores

### m6 — una tabla pegada dos veces (`duplicate_table` en `check-note`)

- Commit: `16fee58`.
- Prueba: `tests/test_check_bypasses.py::test_a_table_pasted_twice_is_matched_once_and_is_a_finding`.
  **Prueba fijada que cambia:** antes `test_a_table_pasted_twice_is_matched_once` exigía `ok`; ahora exige
  un único hallazgo regla 1 `duplicate_table` en la línea de la segunda copia (y `table_matched` sigue con
  una sola entrada). Con una segunda copia alterada salen `duplicate_table` y `table_changed`.
- Arreglo: `_tables` recuerda los nombres ya pegados; mismo código y motivo que `render-note`.
- Mutación: 1 fila `p3-11`, KILLED. 0007: fila nueva del catálogo.

### m8 — lo que `render-pdf` rechaza de la forma de la nota, `check-note` lo rechaza con el mismo código

- Commits: `37d218c` (arreglo) y `36df9a2` (re-anclaje de tres filas `p3-14`).
- `pdfreport.preflight(text)` reúne las negativas de la nota misma (vacía, `⟦`/`⟧`, sin «Resumen», sin
  informe); `build_html` y `check-note` la llaman. `check-note` da, con línea: `reserved_marker` (línea del
  corchete), `note_without_report`, `table_in_comment`/`unclosed_comment` (como antes) y
  `note_without_summary` **solo** cuando hay un encabezado que empieza por «Resumen» y no es «Resumen»
  (`## Resumen ejecutivo`).
- **Decisión de alcance (desviación consciente):** aplicar `note_without_summary` a toda nota sin encabezado
  «Resumen» rompía 168 pruebas de `check-note`, que leen notas de cualquier forma; no es «barato». Una nota
  sin ningún encabezado de resumen, o vacía, sigue pasando `check-note` y la rechaza `render-pdf` con el
  mismo código (falla cerrado). Queda escrito en 0007.
- Pruebas nuevas: `test_notecheck.py::test_a_summary_heading_that_is_not_resumen_is_the_printers_refusal`
  y `::test_the_brackets_of_the_pdf_marks_are_the_printers_refusal` (rojas antes).
- **Pruebas fijadas que cambian:**
  - `test_check_printed.py::test_a_comment_across_the_end_of_the_summary_is_gone_as_the_printer_drops_it`:
    el comentario se traga el `## Informe`, así que ahora da `note_without_report` (correcto: el impresor
    la rechaza); se añade la misma nota con un segundo «Informe», que pasa limpia y sin números impresos.
  - `test_render_pdf_cli.py::test_a_note_without_a_summary_or_without_a_report_is_an_error_not_a_crash`: la
    nota solo-resumen ya no pasa `check-note` (da `note_without_report`), `render-pdf` dice
    `note_not_checked` y `render_pdf` directo sigue dando `note_without_report`.
  - `test_check_cli.py::test_an_empty_note_fails_...` fija los hallazgos exactos de la nota vacía; por eso
    `empty_note` no se informa en `check-note` (probado: la incluía y fallaba).
- No hice que `cmd_render_pdf` pase `line` en su JSON (no estaba en el fallo de la ronda).
- Mutación: 3 filas `p3-11` y 2 `p3-14` nuevas, 5 KILLED. Re-anclé tres filas `p3-14` cuyo código movió
  m8 («a note can forge the anchors of a table» → `if reserved:`; «a comment never closed is reported
  twice» y «a printer refusal has no line of its own» → el nuevo `_printer_refusal`), 3 KILLED.
- 0007: el catálogo dice qué comando da cada código (`comment_unterminated`, `unclosed_comment`,
  `table_in_comment`, `reserved_marker`, `note_without_summary`, `note_without_report`, `empty_note`).

### m7 — `render-pdf` y `check-pdf` no cargan la configuración

- Commit: `960d09f`.
- Prueba: `test_render_pdf_cli.py::test_render_pdf_and_check_pdf_do_not_read_the_configuration`
  (`VALOR_OFFLINE=maybe`; roja antes con `error: config`).
- Arreglo: `no_config=True` en los dos subcomandos. Mutación: 1 fila `p3-14` y 1 `p3-15`, 2 KILLED.

### m10 — el veredicto de `check-pdf` con la guarda de `render-pdf`; `RecursionError`

- Commits: `3433554` (arreglo) y `8836985` (re-anclaje de la fila «a check result that is not JSON crashes
  the gate instead of closing it», cuyo `except` ahora aparecía tres veces; misma intención, sobre `_checked`).
- Pruebas nuevas en `test_check_pdf_cli.py`: veredicto ajeno no se sobrescribe (`output_not_ours`), enlace en
  su lugar se deja (y su destino intacto), un veredicto de valor se reemplaza, `check.json` anidado en
  exceso da `note_not_checked` (antes `internal`), veredicto anidado en exceso da `output_not_ours` (antes
  `internal`, también en `render-pdf`: `_is_valor_verdict` no capturaba `RecursionError`).
- Mutación: 2 filas `p3-15` y 1 `p3-14`, 3 KILLED.

### m5 / m11 — código muerto y docstrings

- Commit: `4b6d29f`.
- Fuera: `notecheck.COMMENT`, `INLINE_CODE`, `BACKTICKS`, `inline_code_spans`, `_within`; `_citations`
  oculta con `live.in_comment` (ya hay una sola implementación de «¿dentro de estos tramos?» para
  comentarios, más `_Spans`, que mide tramos y no posiciones).
- **Pruebas fijadas que cambian:** `test_cite_check.py::test_a_comment_hides_a_quotation_and_a_citation_but_not_when_it_is_written_as_code`
  pasa a `..._even_when_it_is_written_as_code`: el comentario entre comillas invertidas oculta la cita, como
  la oculta el impresor (antes `citation_unknown_document` por una cita que no se imprime). La prueba
  diferencial de `inline_code_spans` (`test_check_printed.py`) se borra con el código; la de
  `test_check_bypasses.py` que usaba `COMMENT` conserva su afirmación con `comment_spans`.
- Filas: borradas 3 (código que ya no existe: «a comment written as code hides a quotation», «a code span
  that opens inside a longer run…», «a run of backticks inside a code span…»); re-ancladas 2 `p3-13` de
  `_within` a `_Text.in_comment` (misma frontera), 2 KILLED.
- Docstrings sin historia de tareas (notecheck cabecera y `_scan`, pdfreport cabecera, que además mezclaba
  idioma). README: la marca `[externa, no verificada: <URL>]` como dueña de un número, y `anchor_signed`.
- Aparcado según el fallo: m9 (`10-K de 2023 (Item 1A)`, falla cerrado) y `printed_numbers` se queda.

## Puerta final (sobre `4b6d29f`, el último commit de código; después solo cambia este informe)

- Suite completa (`PYTHONPATH=$PWD/src PYTEST_DEBUG_TEMPROOT=/home/user/tmp-fin VALOR_REQUIRE_GOLDEN=1 … pytest -q -p no:cacheprovider`):
  **4488 passed in 433.01s** (en la base `7d4dc2f`… `b7f8306`: 4453 passed).
- `ruff check -q --extend-exclude .handoff .`: limpio.
- `tools/mutate.py --task <etiqueta>` en cada etiqueta con filas añadidas o re-ancladas:
  - `17`: 34/34 KILLED (34 por aserción).
  - `p3-10`: 41/41 KILLED (36 por aserción, 5 por error).
  - `p3-11`: 259/259 KILLED (244 por aserción, 15 por error).
  - `p3-13`: 121 KILLED (116 aserción, 5 error) + 2 TIMEOUT, ambas filas de la memoización de
    `citations.occurs` («a reading that failed once is not tried again», «a failed reading is remembered»),
    las permitidas.
  - `p3-14`: 90/90 KILLED (89 aserción, 1 error).
  - `p3-15`: 40/40 KILLED (34 aserción, 6 error).
- `anchors.py HEAD`: 1526 filas, 0 malas. `git status` limpio tras la mutación.

## Observaciones

- `table_blocks` cambió su búsqueda interna (bisect en vez de `find`) para que ningún mutante pueda colgarla;
  el diferencial con la expresión regular vieja lo cubre.
- m8 se aplicó con alcance reducido (ver arriba): una nota sin ningún encabezado «Resumen» sigue llegando a
  `render-pdf`, que la rechaza con `note_without_summary` sin línea.
- Las filas de `tablesyntax` corren solo `tests/test_tablesyntax.py` (y `test_report.py` las de etiquetas):
  con `test_pdfreport.py` cada mutante tardaba minutos sin matar más.
