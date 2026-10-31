# Task 18: pruebas doradas ESEF (informe)

Estado: DONE.

- Creados `tests/golden/esef/SOURCES.md` (solo la cabecera de la tabla) y `tests/test_esef_golden.py`, tal como los da el plan (sin adaptaciones de texto).
- Contrastado con el codigo actual (Tasks 11-14 y sus arreglos): `fetch_esef`, `fetch_sec(..., ifrs_mapping)`, `merge`, `EsefFetchReport.reports/ignored/extension_scan`, claves `integrity`/`integrity_passed`/`basis_events`, `TWIN_CONFLICT = "conflict:twins"`, `Store.gaps/documents`, `Grid(facts, basis_events)` y `YEARLY` coinciden con lo que usan las pruebas. Adaptaciones: ninguna.
- No hace falta nada de la Task 17 (`esef/fixtures.py`): las pruebas no lo importan.
- Resultado en `tests/test_esef_golden.py`: `3 passed, 34 skipped`, como espera el plan. Con `VALOR_REQUIRE_ESEF_GOLDEN=1`: `3 passed, 1 skipped, 33 errors` (los datos que faltan fallan; el `skip` restante es el del 20-F de Unilever sin fixture SEC, que el plan deja como skip).
- Las pruebas que usan datos no se han podido ejecutar (no existen); solo se han revisado estaticamente contra el codigo.
- Mutaciones: ninguna fila (decision 7 del plan); no creo que haga falta ninguna.
- Puerta: suite completa con `VALOR_REQUIRE_GOLDEN=1`: `5314 passed, 34 skipped in 479.26s`; ruff sin salida.
