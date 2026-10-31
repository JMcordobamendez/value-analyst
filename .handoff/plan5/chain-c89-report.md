# Informe de la cadena C89 (Tasks 8 y 9 del Plan 5)

## Task 8: NIIF 16 desde las etiquetas (commit 842e61e)
- Aplicada tal como está escrita; las anclas de `basis.py` y `test_chart_closure.py` no se habían movido.
- Pruebas rojas primero (`ImportError: cannot import name 'STANDARD_EVENTS'`), luego `14 passed` (`test_basis_ifrs.py` + `test_chart_closure.py`).
- ruff sin salida. `tools/mutate.py --task p5-8`: 4 KILLED, `KILLS by assertion 4, by error 0, unknown 0`.
- Comprobación de filas de mutaciones: cada `old` aparece exactamente una vez; git status limpio.

## Task 9: NIIF 15 y NIIF 9 como lecturas citadas (commit 811565f)
- Pruebas rojas primero (collection error), luego `30 passed` (`test_basis_reading_ifrs.py` + `test_chart_closure.py`). ruff sin salida.
- `--task p5-9`: 10 KILLED, `KILLS by assertion 10, by error 0, unknown 0`.
- Adaptación (no prevista por el plan): al aplicar los cambios de `report.py` y `readings.py`, 7 filas antiguas de `tools/mutations.toml` dejaron de tener su `old` una sola vez (4 de la tarea 14 en `report.py`, que usaban `asc606_extra(years, ...get("asc606"))`; 3 de `p4-3` en `readings.py`: `names_method(quote, method)`, `STANDARD.search(quote)` y `EVENTS = {"asc606": (2017, 2019)}`). Se actualizaron sus `old`/`new` a las líneas nuevas (`basis_extra(years, analysis)`, `names_method(quote, method, event)`, `STANDARDS[event].search(quote)`, `EVENTS = {"asc606": (2017, 2019), `) conservando la misma mutación. Re-ejecutadas: `p4-3` `KILLS by assertion 22, by error 0, unknown 0`; `14` `KILLS by assertion 162, by error 3, unknown 0` (sin SURVIVED ni BROKEN).
- Comprobación de filas: 1944 filas, ninguna con `old` != 1 aparición; git status limpio.
- Suite completa (VALOR_REQUIRE_GOLDEN=1): `5195 passed in 463.19s (0:07:43)`.
