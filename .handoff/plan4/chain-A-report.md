# Informe de la cadena A (Tareas 2, 3, 5, 6)

## Tarea 2: el informe en español

- Aplicada tal como está escrita. Adaptación mínima: en `cli.py`, `pdfreport.py`, `pdfcheck.py` y `test_golden_peers.py` el texto de `sustituye` no coincidía byte a byte por las líneas en blanco finales de los bloques; se hicieron las mismas sustituciones con `sed` sobre las líneas indicadas.
- Pruebas de la tarea: 112 passed. ruff sin salida. Mutaciones p4-2: 4 KILLED (assertion 4, error 0, unknown 0). Anclas de `mutations.toml`: todas exactamente una vez. `git status` limpio tras mutar.
- Suite completa: no se corrió en esta tarea (solo tras las Tareas 3 y 6, por tiempo).
- Corrección posterior: la sustitución de `cmd_report_tables` dejó la línea de `accounts` terminada en `))`, y la fila de mutación existente `task = 14` (`analysis["fiscal_years"])\n    in_force`) dejó de encontrarse. Se ajustó su `old`/`new` a `analysis["fiscal_years"]))` (único cambio en una fila ajena; esa fila sola sigue KILLED).

## Tarea 3: ASC 606, la lectura citada (`valor basis-reading`)

- Aplicada como está escrita. Adaptaciones mínimas: (a) igual que en la Tarea 2, algunas sustituciones se aplicaron sin la línea en blanco final del bloque; (b) las sustituciones de `report.py` y `cli.py` cambian líneas que anclaban seis filas de mutación ajenas (`task = 14`: `crosses_asc606`, `STDEV_NOTE`, `SPLIT_WARNING`, `summary_figures` x2 y `analysis["fiscal_years"]`); se ajustaron sus `old`/`new` a las líneas nuevas (mismo cambio semántico) y se comprobó que las seis siguen KILLED.
- Pruebas de la tarea: 57 passed. ruff sin salida. Mutaciones p4-3: 7 KILLED (assertion 7, error 0, unknown 0). Anclas: todas exactamente una vez. `git status` limpio tras mutar.
- Suite completa (VALOR_REQUIRE_GOLDEN=1): 4558 passed in 302.96s.

## Tarea 5: las fuentes excluidas y la tabla `sources`

- Aplicada como está escrita (el bloque «añade al final» de `report.py` se añadió a mano; las sustituciones sin la línea en blanco final, como antes). Adaptación: la tabla `sources` añade una segunda aparición de `extra, text_columns=range(1, 7),` en `report.py`, que dejó ambigua la fila de mutación existente `p3-17`; se acotó su `old` a `overrides], extra, text_columns=range(1, 7),` (mismo efecto; sigue KILLED).
- Pruebas de la tarea: 172 passed. ruff sin salida. Mutaciones p4-5: 5 KILLED (assertion 5, error 0, unknown 0). Anclas: todas exactamente una vez. `git status` limpio tras mutar.
- Suite completa: no se corrió en esta tarea (solo tras las Tareas 3 y 6, por tiempo).

## Tarea 6: la tabla `unknowns`

- Aplicada como está escrita (el bloque «añade al final» de `report.py` se añadió a mano). Adaptación: `"unknowns"` entra en `TABLE_ORDER`, así que la fila de mutación existente `p3-7` (`"latest_ltm", "latest_balance", ... "compare")`) dejó de encontrarse; se actualizó su `old`/`new` con `"unknowns"` al final (sigue KILLED).
- Pruebas de la tarea: 289 passed. ruff sin salida. Mutaciones p4-6: 4 KILLED (assertion 4, error 0, unknown 0). Anclas: todas exactamente una vez. `git status` limpio tras mutar.
- Suite completa (VALOR_REQUIRE_GOLDEN=1): 4578 passed in 288.06s.
