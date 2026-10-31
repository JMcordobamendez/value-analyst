# Revisión independiente, Plan 4, Task 12 (`valor check-delivery`), commit cf28b2c

## Veredicto

**CAMBIOS NECESARIOS.** C 0 / I 1 / m 3.

La puerta cumple casi todo: rechaza, cada una con su código, la nota editada después de check-note o del PDF, la corrida cambiada, el PDF que no es el comprobado, check-pdf fallido, la revisión visual ausente o incompleta, la sección 11 que no es la del motor, la plantilla incompleta y la URL externa sin nivel. Pasa en un análisis completo de Apple hecho de punta a punta. Los 20 tests pasan.

Falta la guarda de la nota tras el interrogatorio, que el ruling de T9 asignó a esta tarea y que la puerta no hace.

## I-1. La nota editada después de `valor interrogation` no se vuelve a comprobar contra el registro

Ubicación: `src/valor/delivery.py::check_delivery`, bloque `written`/`record` (líneas ~155-160).

La spec, paso 10, dice que la nota es final "only when check-note passes on the note as it stands after the interrogation". El ruling de T9 (`progress.md`) dice que volver a comprobar la nota después de `valor interrogation` es cosa de check-delivery.

La puerta solo compara `record_sha256` de la corrida con el hash del fichero de registro. No llama a `check_record` con la nota actual. No mira si existe `<nota>.audited.md`, ni si es el que el registro nombra con `audited_note_sha256`.

Reproducción, con la copia en /home/user/rv4-12:
1. Mundo Apple dorado. Registro con una pregunta q1 de resultado `no_lo_se`, ancla "Apple tiene un foso amplio por su marca." y retirada escrita en la sección 10.
2. Se quita el ancla de la nota y `valor interrogation` sale con 0.
3. Se añade la tabla `{{valor-table:interrogation}}`, y se pasa render-note y check-note.
4. Después, la sesión **restaura** la frase del foso en el resumen y repite render-note, check-note, render-pdf, check-pdf y la revisión visual.
5. `valor check-delivery` sale con 0 y `ok: true`.
6. Si se vuelve a ejecutar `valor interrogation` sobre esa misma nota, falla con `interrogation_invalid`: "the anchored text is still in the note as the auditors read it".

La nota entregada contradice el interrogatorio que dice haberla auditado. Lo mismo ocurre con una corrección (`correction_not_made`) o una retirada (`withdrawn_not_in_section_10`) que se deshacen después.

Sin `audited.md`, borrado o sustituido por "otra cosa", la puerta también devuelve 0. Con el PDF y la revisión ya rehechos, el primer intento de editar la nota solo lo frena `review_of_another_pdf`. Ese código solo existe porque el PDF cambió. No cubre el hueco: una sesión que rehace todo lo pasa.

Arreglo: en `check_delivery`, cuando `written` no está vacío, cargar el registro con `load_record(record_path(note))`. Después ejecutar `check_record(record, run, text, audited, record.parent)`, con `audited` leído de `audited_path(note)` o `None` si falta. Cada `Problem` pasa a un finding con código propio, por ejemplo `interrogation_not_held` con `problems[0].message`. Añadir `audited_note_missing` o `audited_note_changed` si procede.

Tests: añadir el escenario de arriba, que hoy pasa con 0. Añadir además una fila de mutación que cambie `check_record` por `[]`.

## Menores

**m-1. Un ticker distinto en el nombre no se rechaza por test.** Mutante `name["ticker"] != run.get("ticker")` reemplazado por `False`: 20 pasan. `test_the_name_of_the_note_is_company_ticker_and_date` solo prueba el nombre sin paréntesis. Falta un caso `Apple (MSFT) 2026-10-22.md`, o una fila de mutación que lo cubra.

**m-2. Tests de plantilla de cobertura parcial.**
- `judgement_missing` solo se prueba con `fisher.p07`. El mutante `key != "fisher.p15"` sobrevive, igual que cualquier otra clave.
- `table_missing` para `overrides` (cuando la corrida los tiene) tampoco la ve ningún test: el mundo dorado no tiene overrides. El mutante `name != "overrides"` sobrevive.
- Arreglo: parametrizar sobre `REQUIRED_JUDGEMENTS` completa, y un caso con corrida con override.

**m-3. Con `pdf_missing` o `pdf_not_checked` se corta y no salen los hallazgos de la revisión visual.** El plan lo decide para `pdf_missing` (decisión 3). Para `pdf_not_checked` es una elección del código, razonable pero no pedida. Lo anoto solo para que quede dicho.

## Comprobado y correcto

- **Orden de edición real "nota después del PDF".** Sale `note_changed_since_check` y `pdf_of_another_note` (test del plan). Si se rehace check-note y el PDF sin la revisión, sale `review_of_another_pdf`.
- **`report-tables` otra vez después del interrogatorio.** La corrida pierde la sección 11. La puerta devuelve `interrogation_not_written`, `note_not_checked` y `pdf_missing`. Si no se repite check-note, sale `run_changed_since_check`.
- **PDF modificado.** `pdf_not_checked`. PDF sustituido por basura: `pdf_missing`.
- **Revisión visual.** Una sin hoja de contactos o con defectos abiertos da `review_contact_sheet` y `review_open_defects`. Ausente o sin formato: `review_missing`. Una página de menos: `review_pages`.
- **Corrida con claves añadidas.** `run_changed_since_check`.
- **Ruling T1 m-2.** Una reexpresión sin `restated_in` va a `notes` con "documento no identificado" y no bloquea. Hay test.
- **Mutantes que sí mueren.** Orden de secciones, hash del PDF en la nota, `record_sha256`, hash del PDF en pdfcheck, sección 11 ausente, reexpresión no citada, URL desnuda, hueco `<<`, `run_sha256`, salida temprana con `pdf_missing` y el bucle de juicios.
