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

## Ronda de correcciones (revisiones de las Tasks 8 y 9)
- Task 8 (aprobada, hallazgos menores): `BASIS_LINES["ifrs16"]` fijada con la tupla completa en una prueba; fila p5-8 nueva que quita `ppe_net`, `other_noncurrent_assets`, `total_current_liabilities` y `total_liabilities`; pruebas de adopción temprana en 2018 y de empresa sin ningún concepto de arrendamiento. `--task p5-8`: `KILLS by assertion 5, by error 0, unknown 0`.
- Task 9, media (cli.py): prueba de `report-tables` con una empresa `ifrs-full` (Acme con el estándar cambiado en el almacén y un evento ifrs16 en `detail`): lleva la nota NIIF 16 y no la de ASC 606. Roja sin el bloque `analysis["basis"] = ...` (comprobado quitándolo). Filas p5-9 sobre `standard` y `events` de ese bloque.
- Task 9, baja (report.py): `basis_extra` da notas IFRS solo a `ifrs-full`; un estándar desconocido no recibe ni las NIIF ni la de ASC 606; us-gaap sin cambios. Prueba parametrizada (roja antes) y dos filas. `ifrs9` se deja como el plan.
- Nota: la prueba de `report-tables` usa Acme (años 2019-2021), que no cruza 2018, así que la ausencia de ASC 606 se vigila por el desvío de estándar (la fila `standard`) y no por cruzar 2018.
- Puerta: `--task p5-9` `KILLS by assertion 14, by error 0, unknown 0`; ruff sin salida; 1949 filas, todas con `old` una vez; suite completa `5202 passed in 437.92s (0:07:17)`; git status limpio.
