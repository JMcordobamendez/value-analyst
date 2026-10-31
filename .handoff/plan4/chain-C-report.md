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
