# Task 13 — el plugin, `SKILL.md` y el contrato con el motor

Rama feat/plan4-t13, base 31f7b39. Etiqueta de mutación p4-13.

## Qué se hizo
- Plugin como en el plan: `.claude-plugin/marketplace.json`, `plugin/.claude-plugin/plugin.json`, `plugin/skills/value-analyst/SKILL.md` y `contract.toml`, más `tests/test_skill_contract.py`. Las 6 pruebas del plan pasaron tal cual sobre el motor actual antes de tocar nada; después se adaptó el contrato (ver abajo).
- Contrato 2026.2 al día con las rondas de corrección: `record_shape`, `reading_quote_standard`, `reading_quote_method`, `reading_filing_year`, `citation_quote_too_short`, `override_not_removed`, `basis_reading_not_removed`, `section_10_missing`, `audited_note_missing`, `audited_note_changed`, `judgement_malformed`, `judgement_d_alone`, `Delivery.notes` (lectura `notes` de check-delivery), `company` de los overrides de los pares (`judgements.overrides.company`), `problems.where`, y los códigos completos de cada grupo de hallazgos (render-note, check-note, interrogation, check-pdf, check-delivery).
- SKILL.md: nombra ya los códigos de basis-reading, `valor override remove` / `valor basis-reading remove`, los `problems[].code` de la interrogación, `judgement_malformed`, `findings[].code` de `not_deliverable` y `notes` de check-delivery, y los overrides de los pares.

## Cambios respecto al plan (el motor y la revisión B-I1 los piden)
1. Cada comando y cada grupo de hallazgos del contrato lleva `modules`: un código se busca solo en `cli.py` y en los módulos de su propio comando (antes, en todo el código fuente). Añadir un código después es una palabra en `errors`/`codes`. `[findings]` pasó de listas a tablas `[findings.<orden>]` con `modules` y `codes`.
2. Residuo m1 (campos de una palabra): la prueba `test_every_field_and_code_the_skill_names...` ya no ignora los `code spans` de una sola palabra (`ok`, `order`, `hint`, `notes`...): deben ser campo/código del contrato o del motor, o estar en `vocabulary.prose`. Un nombre de orden suelto (`` `snapshot` refuses``) cuenta como palabra conocida.
3. Respuesta nueva `check-delivery (failed)` en la fixture (nota rota) para que `findings`/`findings.code` de `not_deliverable` se lean en una respuesta real.
4. `fetch` tiene `not_found`/`ambiguous`; `report-tables` `no_data`/`not_fetched`/`stale_data`; `override` `not_fetched`; `check-note` `run_file`; `check-pdf` `pdf_unreadable`; `pdf-pages` `usage`.
5. 9 filas de mutación p4-13 (las 5 del plan, adaptadas, + campo de una palabra, código bajo un comando que no lo define, código que el contrato deja de listar, código inexistente en SKILL.md).

## Limitaciones conocidas de la prueba
- La comprobación de campos de una palabra es global (un campo conocido de otra orden pasa en cualquier sitio); una fila de mutación que lo probaba (`notes` de check-delivery) sobrevivía y se retiró. Las listas por orden se comprueban solo en `reads`, contra las respuestas reales.
- `audit-copy` en el golden no usa `--store`: `read_only_commands` sale `null`; solo se comprueba que la clave exista.

## Códigos que aún no pude incluir (ronda de corrección de las Tareas 10-12 en paralelo)
- audit-copy: `run_changed_since_check` (I1 de T10-11).
- check-delivery: el código de `audited.md` ausente o alterado (I-1 de T12) y los de la forma del registro de revisión visual (I3/I4 de T10-11, p. ej. un `review_shape`); también el nombre de cualquier código de «id con ../» o «--out es un fichero» de pdf-pages.
- Al llegar, cada uno es una palabra en `errors` de `[commands.audit-copy]` o en `codes` de `[findings.check-delivery]` (con su módulo ya en `modules`).

## Puerta
- Suite completa: 4829 passed in 332.66s. ruff: sin salida. p4-13: 9/9 KILLED (by assertion 9, by error 0, unknown 0). Todas las filas de mutations.toml (1719): su old aparece una vez. git status limpio.

## Ronda de arreglos (revisión de la Task 13)
Rama feat/plan4-t13fix.

- I1 (filial financiera cautiva): paso 6 de SKILL.md con un punto «Captive finance arm»: leer la nota de segmentos del último informe anual (el texto está en `documents[].text_path` del fichero de la corrida), avisar a Josemi, seguir analizando y dejar la limitación como `[juicio: limite.financiera_cautiva=material|no_material|no_lo_se; fuentes: <accession>]` en el párrafo de apalancamiento y EV y en «Lo que no sé». Clave nueva `limite.financiera_cautiva` (material, no_material, no_lo_se) en `judgements.KEYS`; pruebas en `tests/test_judgements.py` (la regla 7 la acepta con una fuente A y con `no_lo_se`, rechaza B sola, sin fuente y valores desconocidos). La prueba del contrato comprueba que los marcadores `[juicio: ...]` de SKILL.md usan claves y valores de `KEYS`.
- I2 (estados de `quote`): `quote.STATUSES` (nueva constante, `agreed`, `manual`, `disagree`, `single_source`, `unavailable`); SKILL.md da una instrucción por estado y una para cualquier otro; la prueba exige que cada estado esté nombrado y que los `Decision(...)` del fuente estén en la constante.
- I3 (nombres por orden): cada campo o código escrito en un code span se atribuye a la última orden nombrada (`valor <orden>` o el nombre solo de una orden) desde el último encabezado, y debe ser de esa orden (`reads`, `optional_reads`, `errors`, códigos de `[findings.<orden>]`) o del vocabulario del motor que no es de ninguna (registro, corrida, claves de juicio, estados). Los flags se comprueban contra `build_parser` (también los escritos solos detrás de una orden) y el contrato ya no lleva `options`. Los valores salen del motor: `--method` de `readings.METHODS`, `--tier` de `snapshots.TIERS`, `--sign` de las `choices` del parser, `--years` contra `MAX_YEARS`, el mínimo de ventana FCF de `WINDOW_MIN`, los códigos de salida de `EXIT_*` de `cli.py`. SKILL.md reescrito con una viñeta por caso para que la atribución sea inequívoca. Las 8 mutaciones del revisor y las de valores/salida/mínimo mueren (filas nuevas).
- Menores: `find.errors` vacío (nunca falla); el contrato lista todos los códigos del motor de las órdenes que la skill ejecuta, con dos pruebas en sentido contrario (códigos de hallazgos por regex sobre los módulos y errores de cada orden por AST de `cli.py` más las excepciones de sus módulos); `check-delivery` lee `findings`, `findings.code` y `findings.message`; fixture nueva `check-pdf (failed)` (PDF contra una corrida cuyo check-note falló) para leer `findings.code` de verdad; paso 3 dice que el hueco `no_mapping` está en `unavailable_or_disputed[].reason`; paso 2 dice qué hacer con cada campo; paso 5 usa `valor graham` y `valor compare`; paso 1 trata `total` 0 y lo que sigue a la elección.
- Prueba extra: las palabras de `vocabulary.engine` deben estar en el fuente.
- Filas p4-13: 24, todas KILLED.

### Puerta
Suite completa 4841 passed in 328.51s; ruff sin salida; p4-13 24/24 KILLED (by assertion 24, by error 0, unknown 0); p4-4 14/14 KILLED (judgements.py tocado); 1734 filas de mutations.toml con `old` único; git status limpio tras commit.

### Códigos de la ronda T10-12 aún sin incluir (esa ronda no está integrada en esta base)
- audit-copy: `run_changed_since_check` (a `errors` de `[commands.audit-copy]`).
- check-delivery: el código de `audited.md` ausente/alterado y el de forma del registro de revisión visual (a `codes` de `[findings.check-delivery]`).
- pdf-pages: los de id con `../` y `--out` que es un fichero (a `errors` de `[commands.pdf-pages]`).
Al integrarlos, `test_the_contract_lists_every_*` los exigirá: es una palabra por código.

## Contrato completo tras todas las rondas (rama feat/plan4-contract)
- Códigos añadidos: audit-copy `audit_copy_bad_id`, `run_changed_since_check`; check-delivery `review_shape`, `verdict_in_note`, `audited_note_missing`, `audited_note_changed`, `interrogation_not_held`; pdf-pages `io`.
- Guías atribuibles sin debilitar la prueba por orden: en `references/*.md` cada código va tras la orden que lo da (`valor interrogation`, `valor check-note`, `valor render-note`, `valor report-tables`, `pdf-pages`); `ok` del registro de revisión y `render-pdf` sin backticks donde cambiaban de dueño. `[vocabulary].interrogation_codes` (thesis_length) se retira (ya es código de `findings.interrogation`) y `judgements` se quita de `interrogation`.
- research.md nombra `limite.financiera_cautiva` (lo exige test_skill_template).
- Filas p4-13: 28 (4 nuevas: guía con la orden equivocada, código de render-note como de check-note, código de audit-copy retirado, código de entrega inexistente; la fila de pdf-pages actualizada).
- Puerta: suite completa 4945 passed in 332.34s; ruff sin salida; p4-13 KILLS by assertion 28, by error 0, unknown 0; 1817 filas con `old` único; git status limpio.
