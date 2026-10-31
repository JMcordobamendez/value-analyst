# Informe de la cadena C (Plan 4, Tareas 10, 11, 12)

Rama feat/plan4-C, base f73371d.

## Tarea 10: `valor audit-copy`
- Nuevos: `src/valor/auditcopy.py`, `tests/test_audit_copy.py`; `cli.py` (`cmd_audit_copy`, subcomando); filas `p4-10` en `tools/mutations.toml`.
- Adaptaciones: ninguna al codigo (los manejadores ya reciben `config`). Anadido por mi cuenta un guarda que el plan no tenia: un `check.json` con `ok` distinto de `true` es `note_not_checked` (con su prueba y su fila), porque el interrogatorio empieza cuando la nota pasa.
- Nota: el `check.json` copiado conserva `run_sha256` del original (la corrida de la copia lleva otras rutas); los auditores que corran `check-note` en la copia lo reescriben.
- Pruebas: 10 passed. ruff sin salida. p4-10: 8 filas, KILLS by assertion 8, by error 0, unknown 0. Anclas: 1633 filas, 0 con `old` distinto de una aparicion.

## Tarea 11: `valor pdf-pages` y el registro de la revision visual
- Nuevos: `src/valor/pdfpages.py`, `tests/test_pdf_pages.py`; `cli.py` (`cmd_pdf_pages`, subcomando); filas `p4-11`.
- Adaptaciones: ninguna; el plan se aplico tal cual.
- Pruebas: 10 passed. ruff sin salida. p4-11: 4 filas, KILLS by assertion 4, by error 0, unknown 0. Anclas: 1637 filas, 0 malas.

## Tarea 12: `valor check-delivery`
- Nuevos: `src/valor/delivery.py`, `tests/delivery_support.py`, `tests/test_check_delivery.py`; `cli.py` (`cmd_check_delivery`, subcomando); filas `p4-12`.
- Adaptaciones: el codigo del plan funciono sin cambios sobre `judgements.py`, `template.py`, `interrogation.py` y `runfile.py` actuales (las importaciones, `Marker.key`, `external_unregistered`, `record_sha256` existen).
- Ruling T1 m-2: una reexpresion sin `restated_in` (caso KO st_debt 2018) no falla; `Delivery.notes` dice «documento no identificado» y la salida de la orden lleva `notes`. Prueba y fila de mutacion propias.
- Guardas del review del plan, cada una con prueba que la ve rechazar y fila: hash de `check.json` (nota y corrida cambiadas, `note_changed_since_check`, `run_changed_since_check`; filas anadidas), `pdf_not_checked` (ok false y hash de otro PDF), `external_without_tier` (ademas de la prueba con `check.json` manipulado, una prueba por el camino real: marcador externo con URL sin instantanea pasado por `check-note`), `note_not_checked`, `file_name`.
- Pruebas: 20 passed en test_check_delivery. p4-12: 16 filas (12 del plan + 4), KILLS by assertion 16, by error 0, unknown 0. Anclas: 1653 filas, 0 malas.
- Suite completa (VALOR_REQUIRE_GOLDEN=1): 4736 passed in 314.68s (0:05:14). ruff sin salida.
