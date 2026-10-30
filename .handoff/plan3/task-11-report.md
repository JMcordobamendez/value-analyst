# Informe Tarea 11: `valor check-note`

Estado: DONE. Rama `feat/plan3-t11`, commit `ab01217` (sobre `19a45ab`).

## Qué se hizo
- TDD: copiadas tal cual del encargo las tres pruebas (`tests/test_tokens.py`, `tests/test_notecheck.py`, `tests/test_check_cli.py`); comprobado el rojo (2 errores de recogida, `ModuleNotFoundError: valor.tokens` y `valor.notecheck`); después `src/valor/tokens.py`, `src/valor/notecheck.py` y los cambios de `src/valor/cli.py` (importaciones `check_note`, `check_path`, `sha256_file`; `cmd_check_note`; subcomando `check-note` con `on_files=True`).
- 44 filas `p3-11` añadidas al final de `tools/mutations.toml`.
- API de runfile consumida tal cual está en el árbol (`load_run`, `write_json`, `check_path`, `sha256_file`): coincidía con el encargo.

## Desviaciones
Ninguna. Código y pruebas son los del encargo, sin cambios.

## Resultados de las puertas
- Pruebas nuevas + `test_notes.py` + `test_note_cli.py`: 112 passed.
- Suite completa (`VALOR_REQUIRE_GOLDEN=1`): `2652 passed in 371.27s`.
- `ruff check -q .`: sin salida.
- `tools/mutate.py --task p3-11`: 44 KILLED, ninguna SURVIVED ni BROKEN; `KILLS by assertion 38, by error 6, unknown 0` (exactamente lo esperado).
- `anchors.py HEAD`: `HEAD rows 884 bad 0`.
- `git status` limpio tras mutate y tras el commit; temp root borrado.

## Dudas
Ninguna. Nota: la regla 3 (citas) queda para la Task 13, que se enchufa en `check_note` antes de `_externals`.

---

# Ronda 1 (corrección de la revisión)

Commit `86072fb` sobre `d05a268`, rama `feat/plan3-t11fix`. El tokenizador pasa a ser «denegar por defecto», como pidió el controlador: se normaliza el texto como lo ve un lector (NFKC menos `º`/`ª`, espacios Unicode → espacio, caracteres Cf fuera, dígitos de otras escrituras y caracteres numéricos No/Nl → dígitos, con mapa de posiciones al original), se leen las cifras sobre la nota tal como la imprime el PDF (sin comentarios, con escapes, entidades con nombre y corchetes de enlace deshechos) y toda racha máxima de dígitos (con `.`/`,` y las marcas `*_`` entre ellos) es un número, toque lo que toque. Cada exención es estrecha y tiene sus casi-aciertos negativos en las pruebas.

## Hallazgos → prueba → estado

| Hallazgo | Prueba(s) | Estado |
|---|---|---|
| C-1 `_45 %_`, `__45 %__`, `ROCE_45` | `test_check_bypasses::test_a_figure_touching_an_underscore_a_dot_or_a_letter_is_still_checked`, `test_tokens` (marcas) | Cerrado: todas `uncited_number 45` |
| I-1 `.5 %`, `Total.450 M€`, `,5 %` | misma prueba parametrizada | Cerrado |
| I-2 `x25`, `USD450`, `ROCE-45`, `450-M€`, `45-B` | misma, más `test_names_that_contain_digits_are_numbers_that_a_closed_list_frees` | Cerrado; los nombres van por lista cerrada `NAMES` |
| I-3 «año» con unidad/moneda/cuenta (NBSP, NNBSP, saltos, énfasis, mayúsculas, delante) | `test_an_amount_between_1990_and_2100_is_not_a_year`, `test_tokens` (77 grafías de `UNITS` delante y detrás, listas de año/no año) | Cerrado: los 30 casos de la revisión fallan, y `1995 millones` también |
| I-4 marcador externo dentro de comentario | `test_an_external_marker_inside_a_comment_covers_nothing`, `test_a_misspelt_external_marker_inside_a_comment_is_not_a_finding`, `test_a_comment_before_an_external_marker_does_not_hide_the_marker` | Cerrado |
| I-5 cuerpo libre del marcador | `test_the_body_of_an_external_marker_is_one_url_and_nothing_else`, `test_an_external_url_with_parentheses_is_read_whole` | Cerrado: `external_malformed`; la URL exige host con punto (`http://a` ya no vale) |
| I-6 `<0,1` contra 10^-dec y sin signo | `test_a_bound_is_the_one_the_engine_wrote_and_keeps_its_sign`, `test_a_negative_figure_below_its_digits_is_minus_its_bound`, `test_a_run_whose_bound_does_not_fit_its_value_is_not_trusted`, `test_the_engine_bound_still_passes` | Cerrado: solo pasa la cota exacta del motor con su signo |
| I-7 superíndices, fracciones, círculos | `test_what_the_printer_joins_or_shows_is_read_as_it_prints`, `test_a_vulgar_fraction_is_a_number`, `test_tokens` (escrituras) | Cerrado |
| I-8 `2000<!-- -->2000`, `2000​2000` | misma prueba; `test_a_year_glued_to_the_figure_of_an_anchor_is_a_number_nobody_checked` | Cerrado: se lee `20002000`; los dígitos pegados a una ancla son de nadie |
| I-9 patrones sin validar | `test_a_pattern_does_not_free_a_value_it_could_not_be`, `test_the_patterns_still_free_what_they_name`, y en `test_tokens` páginas, fechas, rótulos, ordinales, listas y títulos con casi-aciertos | Cerrado |
| M-1 mutantes supervivientes | 150 filas `p3-11` nuevas (una por grafía de `UNITS`, cada frontera nueva y cada superviviente del revisor) | 194/194 KILLED |
| M-2 `S&P 500`, `3M`, `7203.T` | `test_a_name_with_digits_off_the_list_is_flagged_and_can_be_marked_external` | Se siguen marcando, a propósito (ver abajo) |
| M-3 corrida incompleta → `internal: 'engine'` | `test_a_run_file_without_one_of_its_parts_is_a_run_file_error` (5 casos) | Cerrado: `run_file` con la clave que falta |
| M-4 `tables.matched` duplicado | `test_a_table_pasted_twice_is_matched_once` | Cerrado |
| M-4 docstring regla 3 | — | Cerrado: dice «not checked yet: Task 13» |
| M-4 doble lectura de la corrida | `test_the_hash_saved_is_of_the_run_that_was_read` | Cerrado: hash antes de `load_run` y después; si difieren, `run_file` |
| M-4 `check.json` viejo si no se puede leer | — | No tratado (no lo pedía la ronda; el PDF lo rechaza por el hash de la nota) |
| M-4 URL con `)` | `test_an_external_url_with_parentheses_is_read_whole` | Cerrado |
| M-5 dígitos en URL sueltas | — | Se deja para la Task 15, como mandó el controlador (siguen pasando) |
| M-6 coste cuadrático | `test_many_unclosed_comments_take_linear_time`, `test_an_unclosed_comment_is_a_finding_and_hides_nothing`, `test_the_live_text_has_no_unclosed_comment_left_for_a_later_pass_to_scan` | Cerrado: 5000 aperturas en 0,075 s (antes 4,94 s); `comment_unterminated` (regla 6) |

## Reproducciones de la revisión, re-ejecutadas al final

Guion contra `86072fb`, con la fixture `run()` de `test_notecheck.py`:
- C-1, I-1, I-2: los 16 casos dan `ok=False`, `uncited_number` con la cifra.
- I-3: los 30 casos (más `1995 millones`) dan `ok=False`.
- I-4: `uncited_number 4,2`. I-5: `external_malformed` en los dos; en el segundo (`http://a`) además `4.500` y `45` sin dueño.
- I-6: `<9,9`, `<0,5`, `<0,9`, `<9`, `<0,0` → `anchor_value`; `<5 %` → `anchor_wrong_line`; signos cruzados → `anchor_value`; `<0,1 % ✓` del motor → `ok=True`.
- I-7: `⁴⁵` → 45, `¾` → 3 y 4, `④⑤` → 45, `１２０` y `١٢٠` → 120.
- I-8: los dos → `uncited_number 20002000`.
- I-9: los 10 casos dan `ok=False`.
- M-2: `S&P 500`, `3M`, `iPhone 15`, `7203.T`, `9988.HK`, `2022,2023` siguen fallando; con marcador externo, `ok=True`.
- M-5: las dos URL siguen pasando (Task 15).
- M-6: 0,075 s.

## Decisiones

- **Año estricto.** Cuatro cifras ASCII, sin signo, 1990-2100, sin unidad detrás (cruzando espacios, un salto de línea y énfasis, o letras pegadas: `2023a` no es año) y sin moneda, unidad ni letras delante (`USD-2000`, `ROCE2023`, `.2023`). La lista `UNITS` incluye sustantivos de cuenta (`acciones`, `títulos`, `empleados`, `unidades`, `tiendas`, `clientes`, `puntos`, `veces`): «2050 empleados» es una cifra, no un año. Delante no cuenta una letra suelta (`a) 2023`, `plan B 2023` siguen siendo años), y una unidad delante debe empezar palabra (`Philipp 2023` es año).
- **`NAMES` cerrada.** `10-K/Q`, `20/40-F`, `6/8-K`, `S-1/F-1`, `Q/T1-4`, `H1-2`, `COVID-19`, `FY` + 2 cifras o año. Lo demás con cifras en el nombre es número.
- **Páginas.** 1-999 (tres cifras como mucho, por la regex; no existe ya la constante `MAX_PAGE`), rango solo hacia delante y sin unidad detrás. **Títulos** numerados 1-20 (`MAX_HEADING = 20`, las secciones de la plantilla). **Listas**: un número de lista solo es libre si cuenta en orden (empieza en 1 o sigue al anterior con la misma sangría y delimitador). **Ordinales**: `er` solo para números que acaban en 1 o 3; nunca si sigue un grado (`30º C`, `30º grados`); `0.º` no vale. **Fechas**: solo fechas reales (febrero bisiesto incluido; «D de mes» contra el año 2024).
- **Pegado.** Un token que cruza lo reclamado (tabla, ancla, marcador, URL) y lo no reclamado, o dos reclamos, es `uncited_number` con un mensaje propio («digits that the PDF prints joined…»).
- **Cero.** Una cifra anclada `0` o `0,0` nunca vale para un valor distinto de cero: el motor escribe `<0,1` en ese caso.
- **Cota.** El `<0,1` se compara con el texto que el motor escribió (cota y signo, `-` o `−`), y además el valor debe ser distinto de cero y menor en valor absoluto que la cota.
- **Forma rara en ancla.** Un número que no es de ninguna forma conocida (`1.2,0`) es `anchor_shape`; fuera de anclas, `parse_number` lanza `ValueError` y el token se trata como número sin dueño con el valor de sus dígitos.
- **Una sola reclamación por región.** Una imagen o entidad dentro de algo ya reclamado (p. ej. un `{{valor:…}}` sin renderizar) se informa una vez, por el reclamo.
- **Cambios en pruebas del encargo.** La prueba de nombres de `test_tokens.py` pasa a `test_names_that_contain_digits_are_numbers_that_a_closed_list_frees` (los nombres ahora son números que libera la lista). La prueba de entidades de `test_notecheck.py` espera además `("uncited_number", "7")`: la `,7` visible ahora es un número.

## Cómo citar `S&P 500`, `3M`, `7203.T`

Siguen marcándose como `uncited_number` a propósito. Dos salidas válidas: escribirlos como referencia que tenga dueño en la corrida (`{{valor:<id>}}` renderizada), o marcar la frase con `[externa, no verificada: <URL>]` con una URL real de la fuente (el marcador cubre su frase, se cuenta en `numbers_in_external` y la URL en `external_unregistered` si no hay instantánea). Ampliar `NAMES` es decisión de quien toque la plantilla.

## Puertas

- `ruff check -q .`: limpio.
- Suite completa (`VALOR_REQUIRE_GOLDEN=1`): `3145 passed in 456.24s`.
- `tools/mutate.py --task p3-11`: 194 KILLED, 0 SURVIVED/BROKEN/TIMEOUT; `KILLS by assertion 182, by error 12, unknown 0`. Las 11 filas antiguas que el cambio rompió se reanclaron conservando su intención.
- `anchors.py HEAD`: `HEAD rows 1045 bad 0`.
- `git status` limpio tras mutate y tras el commit.

## Dudas

- `printed_numbers` no existe en esta rama: la enmienda del plan `85ab361` lo añadió a la Task 11, pero el encargo no lo pedía. Hay que decidir si va aquí o en otra tarea.
- Conflictos esperables con la Task 13 en `notecheck.py`: la línea de la regla 3 del docstring, la cola de `check_note` (desde `_externals` hasta el bucle de tokens, ahora sobre `_Shown`) y `_externals` (filtro de comentarios y cuerpo exacto). `COMMENT` sigue definida y el texto vivo ya no tiene aperturas sin cerrar, así que un `COMMENT.finditer(live.live())` de la Task 13 sigue siendo lineal.
- La regex `ANCHOR` (de `notes.py`) podría ser cuadrática con una línea larga de anclas sin cerrar; no lo he medido.
- 12 muertes son «por error» (`ValueError`, `KeyError`, `IndexError`, `FileNotFoundError`); tres son filas nuevas (cota, cero y forma rara, por `ValueError`). Según `mutate.py`, eso quiere decir que todos los fallos fueron excepciones y ningún assert falló; no he mirado qué prueba lanza cada una.

---

# Ronda 2 (enmienda de 85ab361)

Commit `3a5a3c8` sobre `86072fb`. El encargo de la ronda 0 venía de `58d663d`; la versión que manda es `85ab361` (`task-11-brief-85ab361.md`, `task-11-amendment.diff`). He implementado lo que la enmienda añade y la ronda 1 no cubría, y donde los dos chocan he mantenido la lectura más estricta de la ronda 1.

## Qué se añade

- **`printed_numbers(text, unprinted=None) -> dict[str, int]`** en `notecheck.py`, con el nombre y la firma de 85ab361. Cuenta las cifras por sus dígitos (sin signo) del texto tal como lo lee el impresor:
  - sin los tramos que no se imprimen (`unprinted`; por defecto, cada comentario emparejado como el impresor, de cada `<!--` al primer `-->`, y un `<!--` sin cerrar se imprime);
  - con escapes, entidades (con nombre y numéricas) y destinos de enlace deshechos.
  Lo hace con la misma clase `_Shown` de la ronda 1 (ahora se construye con `(original, unprinted, owner, claims)`), así que «lo que lee check-note» y «lo que se imprime» salen del mismo código.
- **`CheckResult.printed`** y la clave **`printed_numbers`** en `as_dict()`/`check.json` (también en la línea JSON de la CLI). `check_note` la calcula con `printed_numbers(text, live.comments)`.
- **`comment_nested`** (regla 6): un comentario, emparejado como el impresor, que contiene otra apertura `<!--` (una referencia, una tabla, un ancla u otro comentario).
- **ANCHOR** (en `notes.py`), medido sobre una línea de N aperturas sin cerrar: 1000 → 0,82 s, 2000 → 2,88 s, 4000 → 12,5 s, 8000 → 25,7 s. Era cuadrático. Ahora el texto de un ancla no puede contener `<!--` (`((?:(?!<!--).)*?)`): 8000 → 0,023 s. `render_note` y sus pruebas siguen en verde.
- **Pruebas** de la enmienda portadas a `test_tokens.py`, `test_notecheck.py` y `test_check_cli.py`, más:
  - `test_printed_numbers_reads_what_the_printer_joins_and_drops_what_it_does_not_print`;
  - `test_a_long_line_of_unclosed_anchors_takes_linear_time`;
  - `test_an_anchor_ends_at_its_own_closing_tag_and_holds_no_comment`.
- **Mutación**: 8 filas `p3-11` nuevas, adaptadas a este código:
  - `comment_nested`;
  - los comentarios por defecto y los de `check_note` en `printed`;
  - el signo;
  - los escapes y la entidad en `printed`;
  - la clave `printed_numbers`;
  - ANCHOR.
  Además, dos filas reancladas (`_Shown`, `undo_markdown`).

## Dónde la enmienda y la ronda 1 discrepan (se queda la ronda 1)

| Caso de 85ab361 | 85ab361 | Ronda 2 | Por qué |
|---|---|---|---|
| `en FY2023` es año | True | `is_year` False; `FY2023` lo libera `NAMES` como rótulo | letras pegadas delante no dejan que sea año; la nota pasa igual |
| `H2O`, `H-1B`, `### overrides_1`, `### latest_ltm_2` no son números (`NAMED`) | libres | números (fallan) | denegar por defecto: fuera de la lista cerrada `NAMES`, unos dígitos son un número. Si el motor o la plantilla imprimen títulos así, habrá que añadirlos a `NAMES` |
| `http://x.org/a1b2` no da tokens | sin tokens | el tokenizador da `1`, `2`; `check_note` reclama la URL | lo de las URL es de `check_note` (M-5, Task 15) |
| `margen-45 %`, `ROCE-45%`, `top-10 %` | `-45`, `-10` | `45`, `10` | un guion pegado a una palabra es guion, no signo (ronda 1). Fallan igual, y `printed_numbers` cuenta solo los dígitos |
| Comentario que se traga una referencia | solo `comment_nested`, `printed == {}` | `comment_nested` + `uncited_number 87,3`; `printed == {"120,0": 1, "87,3": 1}` | el impresor cierra el comentario en el primer `-->` e imprime el 87,3: se marca, y `printed` dice lo que de verdad sale en el PDF (la nota no pasa, así que no habrá PDF) |
| Comentario que se traga una tabla | solo `comment_nested` | `comment_nested` + `uncited_number 87,3` | igual |
| `<!-- x <!-- 4,2 --> b 7,7 <!-- c` (prueba de la ronda 1) | — | ahora también `comment_nested` | regla nueva |
| Páginas de 1-4 cifras | `\d{1,4}` | 1-3 cifras, rango hacia delante, sin unidad detrás | más estricto; los casos de la enmienda (`p. 394328`, `págs. 12345`) fallan igual |
| `NAMED`, `UNIT_AFTER`, `NO_UNIT_AFTER` y sus filas de mutación | — | no existen | la ronda 1 cubre lo mismo con otro código (`_before`, `unit_after`, `_page`/`_label`); sus filas de mutación no tienen dónde anclarse |
| `_Text.unprint` / `live.unprinted` (privados) | etiquetas de ancla y tabla anotadas aparte | no hacen falta | las etiquetas son comentarios y ya se excluyen al emparejarlos. La API pública (`printed_numbers`, `CheckResult.printed`, `printed_numbers` en el JSON) es la de 85ab361 |

## Puertas

- `ruff check -q .`: limpio.
- Suite completa (`VALOR_REQUIRE_GOLDEN=1`): `3184 passed in 442.13s`.
- `tools/mutate.py --task p3-11`: 202 KILLED, 0 SURVIVED/BROKEN/TIMEOUT; `KILLS by assertion 189, by error 13, unknown 0`.
- `anchors.py HEAD`: `HEAD rows 1053 bad 0`.
- `git status` limpio.

## Dudas

- `check_note` sigue siendo cuadrático en el número de hallazgos: cada `Finding` llama a `line_of`, que cuenta saltos desde el principio. Con 16000 anclas sin cerrar en una línea (432 KB), tarda 2,4 s. No lo he tocado porque `line_of` es de `notes.py` y lo usa todo.
- `printed_numbers` cuenta también los dígitos de una línea de definición de enlace (`[3]: https://…`), que el impresor no imprime. Ese recuento de más solo hace check-pdf algo más permisivo; anotado para la Task 15.
- He cambiado ANCHOR, que es de `notes.py` (Task 10): un ancla cuyo texto contiene `<!--` ya no se reconoce como ancla y sale como ancla suelta.

---

# Ronda 3 (re-revisión rondas 1-2: N-1..N-7, m-1..m-5, residuo de M-3)

Rama `feat/plan3-t11fix3`, sobre `0901710` (T13 fix + T14). Commits:

- `da85452` fix(notes): un año se reconoce por lo que le sigue; los controles invisibles pegan dígitos (tokenizador: N-1, N-2, N-3).
- `204acf9` fix(notes): check-note lee la nota con el mismo Markdown del impresor (vista impresa, N-4..N-7, m-1, m-2, M-3, golden N-6).
- `70b3bd0` test(notes): mata los mutantes de la ronda 3 y reancla las filas p3-11 (m-4).
- `0dac3d2` test(notes): las pruebas de tiempo descuentan el parser del impresor y usan tamaños en los que se ve lo cuadrático.
- `2200b30` test(tokens): cuatro pruebas para las guardas que el año por contexto hacía parecer redundantes (supervivientes de la pasada completa).

No he tocado `pdfreport.py`.

## Diseño: la vista impresa (`src/valor/printview.py`, nuevo)

- Se abandona el modelo regex de enlaces, escapes y entidades (`ESCAPE`, `NAMED_ENTITY`, `INLINE_LINK`, `REF_LINK`, `LINK_LABEL`, `_Shown.edit`, `undo_markdown`, `html.unescape`): ya no existen.
- La nota se corta como la corta el impresor: `pdfreport.split_summary` (si lanza `PdfError`, la nota entera) y `pdfreport.pieces`. Cada pieza se parsea con **el mismo** `pdfreport._md()`, importado, no copiado. Las tablas se renderizan con sus comentarios. En la prosa se quitan los comentarios emparejados como el impresor (de cada `<!--` al primer `-->`) que caen dentro de la pieza.
- **Doble lectura con etiquetas**: cada pieza se parsea tal cual y otra vez con cada dígito (y cada posición sonda) sustituido por 2 caracteres de uso privado (U+E000-U+F8FF) que codifican su posición en la nota. Los números de elemento de lista se dejan sin etiquetar para que las dos lecturas den la misma lista. Si las dos lecturas no coinciden hoja a hoja (etiqueta de enlace de referencia con dígitos, dirección con dígitos codificados), esos caracteres no se colocan y fallan cerrados: hallazgo `markup_unplaced`. Un carácter de uso privado escrito en la nota no puede hacerse pasar por etiqueta (prueba propia).
- De la vista salen: el texto impreso, el origen y la línea de cada carácter, los marcadores de listas ordenadas (numerados como WeasyPrint: siempre desde 1, ignora `start`), los tramos de autoenlace y de prosa, y qué posiciones de la nota se imprimen.
- `printed_numbers` y `CheckResult.printed` salen de `View.numbers()`. El escaneo de cifras sin fuente (`_scan`) recorre los tokens de la vista y mira el dueño (ancla, tabla, cita verificada, URL, autoenlace) de cada dígito por su origen.
- Hallazgos nuevos (regla 6, salvo el primero):
  - `external_not_printed` (regla 4): un marcador `[externa…]` que la página no imprime (dentro del destino de un enlace) no cubre nada;
  - `markup_unplaced`;
  - `comment_across_parts`: un comentario que cruza el final del «Resumen» o una tabla;
  - `bidi_control`;
  - `list_numbering`: una lista ordenada cuyo número escrito no es 1 ni el que imprime el PDF.
- He comprobado contra el PDF real: WeasyPrint vía `render_pdf` y extracción con pymupdf, en `tests/test_check_oracle.py` con un corpus combinado y por fragmento. Comprobado así:
  - las entidades se imprimen tal cual se escriben;
  - los comentarios se quitan también dentro de un code span (`COMMENT.sub` se aplica antes del Markdown);
  - `\f`, U+2028 y `\x1c` salen con anchura cero y pegan dígitos;
  - RLO desaparece y pega;
  - `2000[](u 'x')2000` imprime 20002000.

## Hallazgo por hallazgo

| Hallazgo | Estado | Cómo |
|---|---|---|
| N-1 años por lista negra | FIXED | `Token.after` + `followed()`: solo es año si le sigue fin de línea, un cierre (`CLOSERS`), un guion o barra hacia otra cifra, un inciso que abre con cifra (`2026 (2026-10-22)`), o una palabra de la lista cerrada `FOLLOWERS`. – y — son signos (`SIGNS`, `NEGATIVE`). `\r` pasa a fin de línea; los demás separadores y controles se eliminan y pegan (así los imprime el PDF). La pista del mensaje dice qué necesita un año. |
| N-2 FY/T3/nota al pie/p. N | FIXED | `unit_after` en `NAMES` y `FOOTNOTE`; `_page` exige también `free_after` (`p. 12 filiales` falla) |
| N-3 Default_Ignorable | FIXED | `normalise` elimina todo Default_Ignorable_Code_Point (rangos `IGNORABLE`) y las categorías Cf/Cc/Zl/Zp; un control bidi en lo impreso es hallazgo `bidi_control` |
| N-4 enlaces | FIXED | por construcción (vista del impresor). Las etiquetas de referencia con dígitos dan `markup_unplaced` |
| N-5 entidades | FIXED | se cuentan los dígitos tal cual; toda entidad (numérica o con nombre) en lo vivo es `entity_not_allowed` |
| N-6 ids de máquina | FIXED | `_machine_ids`: exención cerrada con los nombres de `order`, `tables` y `references` de la corrida que tienen dígitos, solo como palabra entera. `tests/test_check_golden.py` monta AAPL, KO, WMT y MU como el `build` de la Task 16 y pasa `check_note` sobre la plantilla `### {name}` (la de `full_note` y del fixture `printed`): 0 hallazgos en las cuatro. Sin la exención, fallan las cuatro (comprobado) |
| N-7 listas | FIXED | marcadores numerados como el impresor; `list_numbering` si el número escrito no es el impreso |
| m-1 sobreconteo | FIXED | definiciones de enlace no se imprimen; un autoenlace se imprime y pega lo que le sigue (`x12000`) |
| m-2 coste cuadrático | FIXED en lo de `check-note` | ver «Rendimiento» |
| m-3 | sin cambios, por dictamen |
| m-4 mutantes | FIXED | ver «Mutación» |
| m-5 tiempos | FIXED | `< 1` → `< 10`, `< 3` → `< 30`, `< 1` → `< 10` (≈10×), con el motivo en un comentario; las pruebas nuevas de tiempo comparan dos tamaños, no tiempos absolutos |
| Residuo de M-3 | FIXED | `check_note` rellena `tables`, `order` y `references` vacíos; ninguna parte que falte lanza `KeyError` (prueba parametrizada; sin `references` la nota no pasa, como debe) |
| Fuga de comentario en code span (aviso T13) | No hay fuga con el impresor actual | el impresor quita los comentarios antes del Markdown, también dentro de code spans y bloques cercados, y `check-note` hace lo mismo pieza a pieza. Lo fija la prueba diferencial contra el PDF (fragmento ``Ventas `<!-- 2000 -->` y `12 %` ``). `_citations` (T13) sigue leyendo una cita escrita en un code span con comentario: es más estricto que el PDF, no una fuga, y no lo he cambiado |

## Rendimiento (m-2)

- He medido 11 notas hostiles. Lo cuadrático propio que encontré y arreglé:
  - `INLINE_CODE` de `_citations` (T13): una línea de 20 000 comillas invertidas tardaba 15 s. Ahora `inline_code_spans` da los mismos tramos que la regex en una pasada (prueba de equivalencia con 4000 cadenas aleatorias).
  - `_externals` hacía `rfind` y releía la línea por cada marcador; ahora es un barrido incremental, más `_closed_markers` lineal.
  - `_tables` lineal.
  - `printed_view` empareja comentarios y piezas con `bisect`.
- `test_check_oracle.py::test_a_hostile_note_sixteen_times_longer…` (7 casos) mide el sobrecoste de `check_note` descontando sus dos lecturas de markdown-it, con 500 y 8000 partes: lineal da ×16 y cuadrático ×256. La cota es 48× + 0,5 s, tomando el mejor de 2-3 ejecuciones porque la máquina va cargada. Comprobado en rojo con la regex vieja de code spans.
- **Fuera de mi alcance (lo apunto):**
  - `pdfreport.pieces` es cuadrático: `TABLE_BLOCK` con referencia hacia atrás. 4000 aperturas `<!-- valor-table:tN -->` sin cerrar tardan 11 s y 8000, 38 s, tanto en `check-note` como en `render-pdf`. Es del agente de la T14.
  - El propio markdown-it-py es algo superlineal en una línea con miles de `[`: 8000 marcadores en una línea, 3,3 s por lectura. `check-note` paga dos lecturas.

## Cambios de comportamiento en pruebas que ya existían (decididos, no silenciosos)

- `En 2050 veremos.` ya no es año (la palabra no está en la lista): pasa a `En 2050 se verá.`
- En las citas de la T13, «in 2024 on» ya no deja libre el 2024 cuando la cita falla: las expectativas suman un `uncited_number`. Lo he dejado así: una cita fallida devuelve sus cifras a la regla 6, y el inglés no está en `FOLLOWERS`.
- `2000&comma;2000`, `&period;`, `&frac12;`: el PDF imprime la entidad tal cual. La prueba pasa a «la entidad es hallazgo». `printed_numbers("3&comma;5")` es `{"3": 1, "5": 1}` y `printed_numbers("&#52;5")` es `{"52": 1, "5": 1}`.
- `42. Vendió algo.` y `99) …` ya no son `uncited_number`, sino `list_numbering`.
- El recuento de patrones de `test_the_patterns_still_free_what_they_name` baja de 17 a 15: los «1.» y «2.» de la lista son la numeración del impresor.
- `Vendió 2000⁠ 2000.`: el word joiner se elimina, así que el primer 2000 queda como número (le sigue otra cifra).
- La definición dentro de una lista (`- [1]: u`) no imprime el 1: `printed == {"200012000": 1}`.

## Pruebas añadidas

- `tests/test_check_printed.py`:
  - reproducciones N-1..N-7 y m-1;
  - hallazgos nuevos;
  - anclas dentro de énfasis, texto de enlace, tablas y destinos;
  - línea del hallazgo tras un comentario multilínea;
  - M-3;
  - equivalencia de code spans;
  - una prueba por rama de m-4 (raya antes de cifra, rango de páginas, fecha de 1850, medio ulp, cota `<0,1`, `<!--<!--`);
  - nombres de la corrida;
  - uso privado;
  - comentario entre partes;
  - autoenlace;
  - Cf no ignorable.
- `tests/test_check_oracle.py`: diferencial contra el PDF real, y tiempos.
- `tests/test_check_golden.py`: N-6 en las cuatro empresas.
- `tests/test_tokens.py`:
  - años con contexto positivo y lista negativa;
  - incisos;
  - separadores y controles;
  - `\r`;
  - rayas;
  - ignorables y bidi;
  - letras numéricas;
  - N-2.

## Mutación

- 24 filas `p3-11` estaban rotas (su `old` ya no existe):
  - 22 reescritas: 16 reancladas con su intención en el código nuevo y 6 del modelo regex (`ESCAPE`, `NAMED_ENTITY`, enlaces, definiciones, `undo_markdown`), convertidas en el mismo fallo sobre la vista impresa;
  - 2 borradas (`undo_markdown`/`html.unescape` de `printed_numbers`), porque ese código ya no existe y su intención la llevan las demás.
- 31 filas nuevas:
  - las de m-4 que siguen aplicando: `Nl`, raya `–`, `first < last`, 1900, medio ulp `<=`, cota `<`, `start + 4`;
  - las del tokenizador: `SIGNS`, `NEGATIVE`, `\r`, controles, inciso, `FOLLOWERS`, `unit_after` en `NAMES`/`FOOTNOTE`, `free_after` de páginas;
  - las de la vista y sus hallazgos.
- Los supervivientes de m-4 cuyo código ya no existe (el `(` de `definition`, la rama `{-~` de `ESCAPE`, `^ {0,3}` de `LINK_LABEL`, el título de `INLINE_LINK`, `html.unescape` y el recorte de URL) no tienen dónde anclarse: los cubre la vista del impresor.
- Una fila candidata la he descartado por equivalente: quitar `if _ignorable(c): continue` en `normalise`. El bucle interior vuelve a mirar `_ignorable(ch)` tras NFKC, y NFKC no convierte un ignorable en algo que no lo sea.
- En la pasada parcial sobrevivían 5 filas nuevas (Cf no ignorable, `comment_across_parts`, medio ulp, autoenlace, nombre seguido de cifras). Les he añadido pruebas y ahora mueren.

## Puertas

- `ruff check -q .`: limpio sobre `2200b30`.
- Suite completa (`VALOR_REQUIRE_GOLDEN=1`):
  - sobre `70b3bd0`: `1 failed, 3628 passed in 908 s`. Falló la prueba de tiempo `closed externals`, porque el sobrecoste incluía la superlinealidad del propio markdown-it. Corregido en `0dac3d2`: ahora se descuenta el tiempo real dentro de `_md().parse`. La prueba la he visto en rojo con la regex vieja de code spans.
  - **sobre el HEAD final `2200b30`: `3634 passed in 730 s`, exit 0.**
- `anchors.py HEAD` (sobre `2200b30`): `HEAD rows 1261 bad 0`.
- `tools/mutate.py`:
  - pasada parcial con las 54 filas nuevas o reescritas: 48 KILLED y 6 SURVIVED. Una se descartó por equivalente; las otras 5 recibieron prueba y salen 5/5 KILLED;
  - `--task p3-13` completa: **68/68 KILLED** (64 por aserción, 4 por error), exit 0;
  - `--task p3-11` completa sobre `0dac3d2`: **227 KILLED (212 por aserción, 15 por error) y 4 SURVIVED**. Las cuatro guardas del tokenizador quedaron sin prueba al pasar el año a reconocerse por lo que le sigue:
    1. «a non-breaking space parts a number from its unit»: la mata `test_a_space_nfkc_keeps_as_it_is_still_parts_a_year_from_the_word_after_it` (`"En 2023\u1680de marzo"` es año);
    2. «a currency at the end of the line before is not seen»: la mata `test_a_currency_at_the_end_of_the_line_before_keeps_a_number_from_being_a_year`, parametrizada con `"Pagó USD \n 2050."` y `"Pagó USD**\n**2050."`. Con `"Pagó USD\n2050."` no moría, porque `UNIT_BEFORE` ya alcanza el salto;
    3. «.2023 is a year»: la mata `test_a_glued_dot_before_four_digits_keeps_them_from_being_a_year` (`"Ver .2023."` no es año);
    4. «p. 12 M€ is a page»: la mata `test_a_page_number_with_a_unit_on_the_next_line_is_an_amount` (`allowed_spans("Ver p. 12\nM€.")` vacío);
  - repetición de esas 4 filas tras `2200b30`: **4/4 KILLED** por aserción. Total p3-11: **231/231 KILLED**.
- `git status`: limpio tras mutate y tras los commits.
- Raíz temporal `/home/josemi/.cache/va-pt/fix11c` borrada.

## Decisiones y dudas

- **Modelo de comentarios**: mientras no exista `strip_comments` (T14), `check-note` quita los comentarios pieza a pieza como el impresor actual, con `comment_across_parts` para el que cruza piezas. Cuando la T14 exporte su función, la vista debería usarla (paso pequeño de unificación, ya previsto en el dictamen).
- **Años**: la lista `FOLLOWERS` es española. Una cita en inglés que falla deja también sus años sin dueño (más estricto). Un año seguido de un nombre propio («En 2023 Mercadona ganó») falla y la pista explica cómo escribirlo («En 2023, Mercadona…»).
- **Inciso tras año**: lo he añadido porque la plantilla existente «de octubre de 2026 (2026-10-22)» fallaba. Solo libera si lo primero del inciso es una cifra, que se lee aparte; `2026 (M€)` sigue siendo número.
- **Exención N-6**: los nombres de `references` con dígitos (`avg.roce.last5`) también se eximen si aparecen enteros en la prosa: son palabras del motor de esa corrida, no cifras.
- **pdfreport cuadrático**: ver «Rendimiento». Conviene arreglarlo en la T14 (`TABLE_BLOCK`).
- **Cf no ignorables** (U+0600, U+FFF9, U+110BD): los elimino y pegan dígitos, por postura de denegar por defecto. No he comprobado en el PDF cómo los dibuja DejaVu.

# Ronda 4 (HEAD `8b2c753`, commits `92b5696` y `8b2c753`; puerta cerrada por un segundo agente)

## Hallazgos de la re-revisión ronda 3 y su cobertura

| Hallazgo | Arreglo | Prueba que reproduce el caso del revisor |
|---|---|---|
| N3-1 letras RTL pegan dígitos | `RTL` (clases bidi R, AL, AN, controles) en `notecheck.py` -> `bidi_control` | `test_a_right_to_left_letter_between_two_numbers_is_a_finding` (א ا ܐ ހ ߊ, con y sin salto) y `test_spanish_text_has_no_right_to_left_character` |
| N3-2 autoenlace de cualquier esquema | solo `http(s)` libera dígitos (`printview.py`) | `test_an_autolink_of_a_scheme_other_than_http_frees_no_digit` (las 5 del revisor) y la de mayúsculas |
| N3-3 URL desnuda se traga la cifra | `URL` solo ASCII gráfico | `test_a_plain_url_ends_at_a_character_the_pdf_draws_blank` (U+2800, U+3164, U+FFA0, U+115F) |
| N3-4 `IndexError` con `㎡`/`㋀` | `_prints_digits` (NFKC) | los 80 símbolos parametrizados, `4500㎡` = 2 números y el ancla seguida de `㋀` |
| N3-5 fila 163 por reloj | aserción `live.live().count("<!--") == 1`, sin reloj | fila 163 ahora KILLED por aserción |
| m-6 (a)-(f) | una prueba y una fila por mutante | contenedores `* > - +`, `1)`, comentario al final, URL en cabecera, parte sin dígito |
| m-8 `S&P500;` | `ENTITY` solo con nombres de `html.entities.html5` | `test_an_ampersand_word_that_is_not_an_entity_is_not_one` y `test_a_real_entity_is_still_a_finding` |

No hizo falta añadir código ni pruebas: todo estaba cubierto.

## Puertas sobre `8b2c753`

- Suite (`VALOR_REQUIRE_GOLDEN=1`): `3754 passed in 587 s`.
- `ruff check -q .`: limpio (código 0).
- `anchors.py HEAD`: `rows 1274 bad 0`.
- `mutate --task p3-11` completa: 244 KILLED (229 por aserción, 15 por error), 0 SURVIVED, exit 0. La fila "an unclosed comment is left in the live text" muere por aserción.
- `mutate --task p3-13` completa: 68 KILLED (64 por aserción, 4 por error), 0 SURVIVED, exit 0.
- `git status` limpio tras todo. Raíz temporal `g11d` borrada.

# Ronda 5 (sobre `8b2c753`; raíz temporal `fix11e`)

## N4-1: autoenlace con un espacio no ASCII dentro (commit `9451697`)

- Arreglo (`notecheck.py`, `_scan`): la autoenlace ya no reclama su tramo entero; reclama solo lo que reclamaría una URL desnuda, con `AUTOLINK_URL = re.compile(URL.pattern, re.I)` (ASCII gráfico, esquema sin distinguir mayúsculas).
- Pruebas (`tests/test_check_printed.py`), vistas en rojo antes del arreglo:
  - `test_an_autolink_with_a_no_break_space_frees_no_figure`: la reproducción del revisor, `Las ventas fueron <https://a.example/ 4500 M€> hoy.` -> `uncited_number 4500`. Nota: con un espacio normal en vez del NBSP tras la cifra la autoenlace no existe y la prueba pasaba ya en rojo por otra razón; la he dejado con NBSP a los dos lados.
  - `test_an_autolink_ends_at_a_character_the_pdf_draws_blank`, parametrizada con U+00A0, U+202F, U+2003, U+3000, U+2800 y U+3164.
  - `test_an_autolink_still_holds_its_ascii_digits` (con query y fragmento); la de mayúsculas ya existía.
- Filas nuevas de `mutations.toml` (2/2 KILLED por aserción): la autoenlace reclama todo su tramo; el esquema en mayúsculas deja de ser dirección.
- Efecto lateral asumido: como `URL` no admite `)`, `]` ni `>`, una autoenlace con `)` en la ruta deja sin dueño lo que va detrás del paréntesis. Es más estricto (falla cerrado), y es lo que pide «reclama solo lo que reclama una URL desnuda».

## m-11: controles, separadores de línea y rellenos hangul (commits `f9222d1` y `a4b1ddf`)

- Arreglo (`tokens.py`, `normalise`): los C0 (salvo tabulador y salto; CR sigue siendo salto), DEL, los `Cc` C1, U+2028/U+2029 y los cuatro rellenos hangul se leen como un espacio, no se descartan. Los rellenos salen de `IGNORABLE` y pasan a `BLANKS`. Los `Cf` y los ignorables por defecto (U+200B, U+2060, U+00AD, U+FEFF…) siguen eliminándose y pegando dígitos. Docstring corregido.
- Pruebas, vistas en rojo antes del arreglo:
  - `test_tokens.py`: la prueba antigua de la línea 258 (que afirmaba que pegaban) reescrita como `test_a_character_the_pdf_draws_as_a_box_a_break_or_a_blank_parts_the_digits` (U+0001, 000B, 000C, 001C, 001F, 007F, 0085, 009F, 2028, 2029 y los cuatro rellenos) -> `["2000", "2000"]`. Los rellenos salen de la prueba de ignorables que pegan. La de «no separa la cifra de su unidad» gana `\x7f`, U+3164 y U+FFA0.
  - `test_check_printed.py`: `test_a_character_the_pdf_draws_between_two_digits_leaves_two_numbers` (`En 20<c>30, la empresa ganó.` -> `uncited_number` 20 y 30, trece caracteres) y `test_an_invisible_character_still_glues_a_year` (U+200B, `ok`).
  - Diferencial contra PDF real (`test_check_oracle.py`, `test_the_tokenizer_parts_two_digits_where_the_real_pdf_draws_something_between_them`): weasyprint + pymupdf `rawdict`; mide el hueco entre la caja del `0` y la del `3` (o el salto de línea) y exige que el tokenizador parta exactamente cuando el PDF parte (umbral 1 pt). Medido: invisibles 0,0 pt, controles 4,71 pt, rellenos 8,28 pt, espacio 2,86 pt, U+2028/2029 salto. Con el `tokens.py` de `8b2c753` fallan 13 de 18; con el nuevo pasan 18/18.
- `mutations.toml`: 4 filas nuevas (C0/DEL vuelve a descartarse; C1 y separadores vuelven a descartarse; los rellenos vuelven a descartarse; los rellenos quedan como letra y separan la cifra de su unidad) y 2 reancladas (la del `Cf` no ignorable, con el mismo propósito; la del control ASCII con la nota corregida, porque ahora el mutante deja el control crudo y muere por la unidad). 6/6 KILLED por aserción.
- m-10: sin cambios, va a la Task 15.
