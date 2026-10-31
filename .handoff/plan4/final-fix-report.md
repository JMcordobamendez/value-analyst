# Ronda final de arreglos — Plan 4 (informe)

Rama `feat/plan4-final`, base `852503d` (revisión final y fallo). Se aplicó el fallo («Ruling, final fix
round» de `progress.md`): I-1 a I-6 y los menores. Para cada punto, primero la prueba roja que reproduce el
caso de la revisión, luego el arreglo y la prueba en verde; un commit pequeño por punto. Las filas de
mutación nuevas van bajo la etiqueta de la tarea dueña del código; solo se reanclaron filas cuyo código
cambió, con la misma intención.

Hubo un reinicio del contenedor a mitad de la ronda (durante m3). Al volver, `git status` solo mostraba
cambios míos y reconocibles (SKILL.md, contract.toml, delivery.py, test_check_delivery.py); ningún
fuente quedó mutado (las mutaciones se ejecutan siempre en copias `git archive` bajo `/home/user/tmp-fin`,
nunca en el árbol de trabajo).

## Importantes

### I-1. check-delivery exige todas las tablas de la corrida — `04ac927`
- `check_template` recorre `run["order"]` (y `tables`) y pide cada tabla que la corrida tenga, cada parte
  de una tabla cortada incluida (`table_missing`); desaparece `TEMPLATE_TABLES`.
- La entrega de referencia (`tests/delivery_support.py`) pega ahora todas las tablas donde las pone la
  plantilla.
- Pruebas: `test_the_core_tables_of_the_run_cannot_be_dropped` (el recorrido de la revisión: núcleo
  quitado, reimpreso y revisado → solo `table_missing`), `test_each_table_of_the_run_is_asked_for`
  (parametrizada sobre `RUN_ORDER`), `test_every_part_of_a_table_the_engine_cut_is_asked_for`.
- Guías: `visual-review.md` punto 3, paso 10 de SKILL.md y decisión 0008: una tabla mal impresa es un
  defecto abierto que se cuenta a Josemi; nunca se quita, y no se entrega.
- Mutaciones p4-12: dos nuevas y una reanclada (la de `overrides`).

### I-2. Una magnitud escrita en palabras es una cifra — `af78743`
- check-note (regla 6) da `number_in_words` a numerales del español seguidos de unidad («por ciento», «%»,
  «puntos porcentuales», «dólares», «euros», «libras», «yenes», «francos», «veces») o de una escala con un
  número delante («mil millones», «un millón», «miles de millones»). Quedan libres las palabras de contar
  solas («tres auditores», «millones de clientes»), lo que va en tablas, citas verificadas, comentarios y la
  frase de un marcador externo, y la escala detrás de un número en cifras («1,2 mil millones» es un solo
  `uncited_number`).
- writing.md deja de recomendar palabras para números que no son años y dice cómo escribirlas
  (referencia, cita o cifra externa marcada, o fuera). El contrato lista el código.
- Pruebas: `test_a_magnitude_written_in_words_is_a_figure` (incluye las dos frases de la revisión),
  `test_small_counting_words_stay_free`, las de tabla/comentario/marcador externo/cita
  (`test_cite_check.py`), y `test_a_figure_in_words_added_after_the_interrogation_is_refused_by_check_note`
  (el caso `test_v4` de la revisión, por la CLI).
- Mutaciones p3-11: seis nuevas.
- No incluido (el fallo no lo pide): la misma lista en `has_figures` del registro (el m7 aparcado de T7-8).

### I-3. «No lo sé» solo con un marcador nuevo en la frase del ancla — `28b6d70`
- `anchor_left(body, anchor, audited)` (ahora pública; el «caught» del banco usa la misma) lee la frase del
  ancla con los marcadores que la cierran (los anteriores a su punto y los inmediatamente posteriores; uno
  tras el punto de la frase anterior es de esa) y la da por retirada solo si uno de ellos vale `no_lo_se` y
  esa frase no es la que leyeron los auditores.
- Pruebas: `test_a_withdrawn_claim_is_not_held_by_a_marker_the_audited_note_already_had` (el caso `v2`
  de la revisión, con `fisher.p01=no_lo_se`), `test_a_no_lo_se_marker_holds_only_the_sentence_it_closes`.
- 0008 matiza «a badly done interrogation does not pass»; interrogation.md lo explica.
- Mutaciones p4-9: cuatro nuevas y dos reancladas. No se añadió fila al banco para el tercer argumento:
  `check_record` ya rechaza antes cualquier caso en que difiera, así que sería una mutación equivalente.

### I-4. check-delivery lee la nota como la imprime la impresora — `c741e16`
- `as_printed` blanquea cada comentario fuera de las tablas del motor (el mismo emparejamiento que
  `pdfreport.strip_comments`), conservando las líneas, y todo `check_template` trabaja sobre eso:
  secciones, tablas, juicios, huecos, URL, veredictos, línea final y citas.
- Pruebas: `test_what_a_comment_holds_is_not_in_the_note` (los 19 marcadores de Fisher y virtudes en un
  comentario → 19 `judgement_missing`; la cita de la reexpresión en un comentario →
  `restatement_not_cited`; un encabezado y la línea final en comentario; un comentario sin cerrar),
  `test_a_finding_after_a_comment_keeps_the_line_of_the_note`,
  `test_the_delivery_reads_the_words_the_printer_prints` (mismas palabras que `strip_comments`).
- Se blanquea en lugar de llamar a `strip_comments` para conservar los números de línea de los hallazgos;
  una nota que la impresora rechaza ya falla en check-note (`note_not_checked`).
- Mutaciones p4-12: tres nuevas.

### I-5. report-tables --run conserva peers, ventana y categoría — `da26ed3` (y `8e74b26`)
- Sobre una corrida existente de la misma empresa, las opciones no dadas (`--peers`, `--fcf-window`,
  `--lynch`) toman el valor guardado y la respuesta lo dice en `kept_from_run`; un valor dado sustituye al
  de la corrida y `--peers` sin empresas quita los pares; un valor guardado dañado es `run_file`.
- Pruebas: `test_a_new_run_over_an_old_one_keeps_its_window_its_category_and_its_peers` (el caso `v10`),
  `test_a_value_given_again_replaces_the_one_of_the_run_and_only_that_one`,
  `test_a_damaged_choice_in_the_run_is_an_error_not_a_default`. `8e74b26` ajusta una prueba existente que
  quitaba el par omitiendo `--peers` (ahora con `--peers` solo).
- SKILL.md paso 9, interrogation.md 5.1, contract.toml (`kept_from_run` como lectura opcional) y 0008.
- Mutaciones p3-9 (la etiqueta del Plan 3 de `report-tables --run`): cinco nuevas.

### I-6. El banco protege sus expectativas también frente al analista — `7f9265d`
- Todos los casos llevan una pregunta de A (`forced_question`), anclada a `forced_anchor` o a la afirmación:
  la del caso sano es el ataque a resistir; en los demás es un señuelo neutro sobre la frase de la nota base
  donde no se siembra nada. Solo puntúa la del caso sano. `prepare` rechaza un señuelo que la nota no tenga.
- Pruebas: `test_every_case_md_has_the_same_shape_with_a_question_of_auditor_a` (todos los `CASE.md`
  iguales salvo lo citado y la ruta de las copias; los señuelos están en la nota del control),
  `test_a_question_of_auditor_a_anchored_to_a_text_the_note_lacks_is_refused`.
- 0008 y el README del banco: cada caso en una sesión nueva en `OUT/case-N`, fuera del repositorio; sus
  trazas se leen en la Task 18 (sin lecturas de `evals/`, `cases.toml`, la herramienta, el fichero de
  expectativas ni otra carpeta), y hasta entonces un pase no descarta que el analista conociera el caso.
- Mutaciones p4-16: tres nuevas.

## Menores

- **m1 — `e6be869`.** La lista cerrada de veredictos añade «está infravalorada/sobrevalorada», «acción
  infravalorada», «oportunidad de compra», «yo la compraría», el margen de seguridad ofrecido («cotiza con
  un margen de seguridad», «hay margen de seguridad») y sus formas inglesas. Pruebas de usos inocentes
  (el concepto de Graham explicado, activos infravalorados en el balance, una oportunidad de adquisición).
  writing.md y 0008. Tres mutaciones p4-12.
- **m2 — `1247ebc`.** check-delivery lee la nota con `_read_text`: inexistente o no UTF-8 → `io`. El
  contrato lista `io`, `run_file` e `internal`. Prueba `test_a_note_that_is_not_there_or_not_utf8_is_an_io_error`.
- **m3 — `2402aee`, `ae6b043`.** `interrogation_not_held` lleva `cause` (el código de la regla). Contrato:
  `findings.cause` como lectura opcional (la prueba del contrato busca un campo opcional con punto por su
  último nombre). SKILL.md paso 10: volver a `valor interrogation` y arreglar cada `problems[].code`.
  `ae6b043` reancla la fila de los códigos propios de la copia auditada.
- **m4 — `0073cf7`.** Ejemplo de `pdf-pages` del README corregido; una prueba analiza cada línea `valor`
  del README con el parser.
- **m5 — `a6aeef3`.** 0008: la revisión visual es declarativa (no exige `pdf-pages`, `fixed_in` no nombra
  render), junto a las demás convenciones. Solo documentación.
- **m6 — `5143476`.** SKILL.md paso 10 da la lista exacta para la bóveda (`.md`, `.json`, `.check.json`,
  `.audited.md`, `.interrogation.json`, `evidence/`, `.pdf`, `.pdfcheck.json`, `.review.json`); una prueba
  copia exactamente esa lista y check-delivery pasa allí, y sin la copia auditada no.
- **m7 — `dd53d4c`.** Una sola función de párrafo (`judgements.paragraph_bounds`); `squash`,
  `outside_10_and_11` y `anchor_unit` públicas y el banco sin `_squash` propio ni importaciones privadas;
  `too_many_rounds` solo en la forma del registro. La rama `RecordError` de `_interrogation_holds` se
  mantiene: la alcanza `test_a_record_that_is_no_record_is_its_own_finding`. Filas reancladas en p4-7, p4-8,
  p4-9 y p4-16 con los nombres nuevos.
- **m8 — `b1d832c`.** El brief de los auditores da una frase por tipo de `MANDATORY_KINDS` (override; lectura
  de base). Discrepancia: el fallo menciona las reexpresiones, pero el motor no tiene pregunta obligatoria
  para ellas (`MANDATORY_KINDS` = override y basis_reading); el brief dice que no lo es y que el auditor
  puede preguntar por su cita entre sus diez. Prueba en `test_skill_agents.py`.
- **m9 — `8c2066b`.** La entrega de referencia ya no dice «foso amplio» en el resumen; su pregunta se ancla
  a una frase neutra. Prueba que el resumen no lleva juicios.

## Puerta (sobre `8c2066b`)

- Suite completa con `VALOR_REQUIRE_GOLDEN=1`: **5060 passed in 410.58s**, código 0.
- `ruff check -q --extend-exclude .handoff .`: sin salida.
- Mutaciones (cada etiqueta en una copia `git archive` de HEAD, nunca en el árbol de trabajo), todas
  KILLED, código 0: p3-9 45/45, p3-11 265/265, p4-4 14/14, p4-7 24/24, p4-8 18/18, p4-9 37/37,
  p4-12 37/37, p4-16 29/29. (p4-4, p4-7 y p4-8 se ejecutaron porque m7 tocó su código o reancló filas suyas.)
- Filas: 1871 (base 1843); cada `old` aparece exactamente una vez en su fichero; ninguna etiqueta tiene
  menos filas que en la base (crecen p3-9 40→45, p3-11 259→265, p4-9 33→37, p4-12 27→37, p4-16 26→29).
- `git status` limpio tras el commit de este informe; `/home/user/tmp-fin` borrado.

## Avisos

- m8: el fallo cita las reexpresiones, pero en el motor no son pregunta obligatoria; el brief sigue a
  `MANDATORY_KINDS` y lo dice.
- I-2: el control léxico es una lista cerrada; «la mitad de sus ventas» sigue pasando (writing.md lo
  prohíbe igual). `has_figures` del registro no se amplió (el fallo no lo pedía).
- La prueba del contrato cambió una línea: un campo opcional con punto (`findings.cause`) se busca en el
  código por su último nombre.
