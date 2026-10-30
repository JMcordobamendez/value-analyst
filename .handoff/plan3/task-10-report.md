# Task 10 report: valor render-note
Status DONE. Commit 19a45ab (branch feat/plan3-t10).
- Brief code applied verbatim (notes.py, runfile.write_text, cli render-note/_read_text/on_files, 9 mutations); the tree matched the brief, no deviations. RunFileError was already imported in cli.
- Red seen first: ModuleNotFoundError valor.notes at collection. Then 17 new tests green.
- Suite: 2557 passed (VALOR_REQUIRE_GOLDEN=1); ruff clean; mutate p3-10: 9 KILLED (8 assertion, 1 error KeyError as expected), git status clean after; anchors.py HEAD: rows 840 bad 0.
- Note: fixed a missing trailing newline in mutations.toml before appending.

## Ronda 1 (correcciones de la revisión)

Trabajo en `.worktrees/plan3-t10fix` (rama `feat/plan3-t10fix`, sobre `d05a268`). No había tocado nada en `plan3-t12` (estaba limpio en `d05a268`), así que no hubo nada que mover.

- I1: `STRAY` sustituye a `ANY_PLACEHOLDER`: barrido sin distinguir mayúsculas de `{{valor...` / `{valor...` (con o sin cierre), `{{` y `}}` sueltos y anclas rotas. Cualquier resto es `malformed_reference` con salida 1 y la nota intacta. Cubre también `valor-table`.
- I2: pruebas que fijan la forma de ids (todos los ids de la corrida, más sintéticos de tres puntos y con dígitos en cada tramo), años de exactamente 4 dígitos y tablas con dígitos (`accounts_bs_2`). Filas de mutación nuevas para los mutantes del revisor (ID de un nivel, sin dígitos, tabla sin dígitos, año `\d+`).
- M1: el cuerpo de `ANCHOR` ya no puede contener `<!--`; una apertura sin cierre, o un cierre sin apertura, es `malformed_reference` y no se traga nada. Las anclas completas se enmascaran antes del barrido (una ancla que no se pudo refrescar da un solo aviso).
- M3: pruebas de la rama `UnicodeDecodeError` (UTF-16), de la escritura atómica (`os.replace` que falla deja el original), de la `}` final (el aviso cita lo escrito) y del texto exacto de la nota con su salto final. Filas de mutación para cada una.
- M4: `duplicate_table` (marcador repetido, marcador con la tabla ya pegada, tabla pegada dos veces aunque no haya marcador) y `table_not_alone` (marcador que no ocupa su línea). Cambio de una prueba existente: su `cinco {{valor-table:nope}}` pasa a ir en su propia línea.
- M5: `write_text` resuelve el enlace simbólico y conserva el modo (`shutil.copymode`).
- M6: `render-note` y `check-note` llevan `no_config=True` y no llaman a `load_config` (ni leen `config.toml`); `snapshot` sigue usándola. `load_run` exige `references`, `tables` y `order` (`NOTE_KEYS`) y da `run_file`. La fila de mutación antigua sobre `on_files` se reancló a `no_config`.
- M2 sin tocar.

Verificación: ver el resultado de la suite abajo; `mutate --task p3-10`: 36 KILLED (31 assertion, 5 error), 0 SURVIVED; ruff limpio; `anchors.py`: 0 filas malas; `git status` limpio tras mutate.
- Suite completa (VALOR_REQUIRE_GOLDEN=1): 2725 passed.
