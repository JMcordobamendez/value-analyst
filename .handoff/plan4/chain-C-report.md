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

## Ronda de arreglos (rama feat/plan4-Cfix, base 31f7b39)
Tres commits, uno por tarea: 6180a0b (T10), a990517 (T11), y el de T12 (head).
- T10: `run_changed_since_check` (hash de la corrida); la copia se construye en una carpeta temporal hermana y se renombra al final (nada queda si falla: fuente cambiada/ausente, almacen inexistente, `audit_copy_check_failed`); `id` con `../`, separadores, vacio, no-texto o repetido es `audit_copy_bad_id`; `is_relative_to` sobre rutas resueltas (prueba con enlace simbolico) y fichero como `--out` con prueba. El mutante `mode=rw` es equivalente (sqlite no crea con rw), asi que la fila usa `mode=rwc`, que la prueba del almacen inexistente mata. La corrida se comprueba con `check_note` apuntando a la carpeta temporal y se reescribe con las rutas finales.
- T11: `check_review` valida la forma (`review_shape`: pages lista de objetos, `page` entero no booleano, `seen` booleano, `defects` lista de objetos `{what, fixed_in?}`); un defecto abierto es el que no tiene `fixed_in`, que debe ser texto no vacio (cadenas, `true` y listas mal formadas ya no pasan). Interpretacion: «nombra un render posterior» se comprueba como texto no vacio; el motor no puede verificar mas. Mensaje de paginas repetidas/fuera del PDF; PDF inexistente es `io`; pruebas de contenido de la hoja de contactos (tamano y tinta por celda) que matan los mutantes de hoja en blanco y dos columnas.
- T12: I-1 `check_delivery` ejecuta `check_record` sobre la nota actual, el `.audited.md` y la corrida; `audited_note_missing`/`audited_note_changed` con codigo propio, el resto `interrogation_not_held`, `RecordError` con su codigo; m-1 ticker; m-2 `judgement_missing` parametrizado sobre las 33 claves y `table_missing` sobre las cuatro tablas (con un override inyectado); m-3 `pdf_not_checked` ya no corta, salen tambien los hallazgos de la revision.
- Incidente propio: mi primer commit de la ronda (6180a0b) recorto por error `tools/mutations.toml` y perdio las filas p4-11 y p4-12; restauradas desde 31f7b39 y re-ancladas en el commit de T12 (dos filas de p4-11 reescritas porque su `old` cambio).
- Puerta: suite completa VALOR_REQUIRE_GOLDEN=1: 4891 passed in 360.73s (0:06:00). ruff sin salida. p4-10: 15 filas, KILLS by assertion 15, by error 0, unknown 0. p4-11: 15 filas, by assertion 13, by error 2, unknown 0. p4-12: 23 filas, by assertion 23, by error 0, unknown 0. Anclas: 1677 filas, 0 malas. git status limpio.
