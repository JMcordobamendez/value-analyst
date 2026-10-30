# Informe Task 17: tabla `overrides` de la Ficha

Estado: DONE.

## Commits
1. `test(report): the overrides table for the sheet of the note (red)`: las dos pruebas nuevas y los tres ajustes de orden (`test_report.py`, `test_report_cli.py`); fallaban en la recogida.
2. `feat(report): the overrides in force as a table of the report, for the sheet of the note`: `report.py` (`TABLE_ORDER`, `EFFECT_TEXT`, `OVERRIDE_WRAP`, `cell_text`, `overrides_tables`, `row_lines`, `wrap` en `paged` y `block_lines`, parámetro `overrides` en `report_tables`) y `cli.py` (`_overrides_in_force`, `RETIRED_WHY`).
3. `test(mutations)`: 19 filas `p3-17` y reanclaje de la fila `p3-8` "the closing lines do not count toward the page".
4. Este informe.

## Gate
- Suite completa (`VALOR_REQUIRE_GOLDEN=1`): 4410 passed in 298.93s.
- `ruff check -q --extend-exclude .handoff .`: sin salida.
- `tools/mutate.py --task p3-17`: 19 KILLED, `KILLS by assertion 16, by error 3, unknown 0` (tres KeyError, como preveía el brief). Además `--task p3-8`: 3 KILLED tras el reanclaje.
- `anchors.py HEAD`: `rows 1489 bad 0`.
- `git status` limpio tras mutate.

## Desviaciones
- El comentario de `TABLE_ORDER` en el árbol está partido en una línea distinta a la del brief; se aplicó el mismo cambio sobre el texto real.
- La fila `p3-8` "the closing lines do not count toward the page" dejó de anclar (`block_lines(...)` ahora lleva `wrap`); se reanció conservando su intención (`..., ()), wrap)`). Esa fila y la `p3-17` "paged() does not pass the wrap on" comparten ahora la misma cadena `old`; cada una aparece una sola vez en el código y ambas mueren.
- Las pruebas nuevas son las del brief sin cambios. `REQUIRED_TABLES` ya incluía `overrides` (Task 9/11), no hizo falta tocar `runfile`/`notecheck`.
- Las tablas doradas de Apple, Coca-Cola, Walmart y Micron no cambian (la tabla solo existe con overrides).

## Concerns
Ninguna. Temp root `/home/user/tmp-t17` queda para borrar por quien integre.
