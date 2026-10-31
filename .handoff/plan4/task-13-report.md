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
