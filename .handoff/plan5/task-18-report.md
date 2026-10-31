# Task 18: pruebas doradas ESEF (informe)

Estado: DONE.

- Creados `tests/golden/esef/SOURCES.md` (solo la cabecera de la tabla) y `tests/test_esef_golden.py`, tal como los da el plan (sin adaptaciones de texto).
- Contrastado con el codigo actual (Tasks 11-14 y sus arreglos): `fetch_esef`, `fetch_sec(..., ifrs_mapping)`, `merge`, `EsefFetchReport.reports/ignored/extension_scan`, claves `integrity`/`integrity_passed`/`basis_events`, `TWIN_CONFLICT = "conflict:twins"`, `Store.gaps/documents`, `Grid(facts, basis_events)` y `YEARLY` coinciden con lo que usan las pruebas. Adaptaciones: ninguna.
- No hace falta nada de la Task 17 (`esef/fixtures.py`): las pruebas no lo importan.
- Resultado en `tests/test_esef_golden.py`: `3 passed, 34 skipped`, como espera el plan. Con `VALOR_REQUIRE_ESEF_GOLDEN=1`: `3 passed, 1 skipped, 33 errors` (los datos que faltan fallan; el `skip` restante es el del 20-F de Unilever sin fixture SEC, que el plan deja como skip).
- Las pruebas que usan datos no se han podido ejecutar (no existen); solo se han revisado estaticamente contra el codigo.
- Mutaciones: ninguna fila (decision 7 del plan); no creo que haga falta ninguna.
- Puerta: suite completa con `VALOR_REQUIRE_GOLDEN=1`: `5314 passed, 34 skipped in 479.26s`; ruff sin salida.

## Ronda de correcciones (review task-18-review.md)

1. Media (twins): ahora solo se afirma la implicacion "un hecho conflict:twins implica un desacuerdo" (`twins_are_consistent`). Prueba de regresion sintetica (`test_a_twin_disagreement_on_an_unmapped_concept_is_not_a_failure`, mundo de esef_support en tmp_path, desacuerdo en un concepto ifrs-full sin mapear): pasa sin datos reales.
2. Media (SEC): `_sec_cache(ticker)`: con `VALOR_REQUIRE_ESEF_GOLDEN=1` falta de `tests/golden/DEO|UL/cache` falla (cruce 20-F y NIIF 16 de Unilever); sin la variable se salta, con el motivo diciendo que falta.
3. Baja: la prueba de cifras comprobadas a mano usa `.get` y un mensaje que nombra linea y anio.
4. Baja: `assert with_balance` en la identidad del balance.

Cifras: fichero sin variable `4 passed, 34 skipped`; con `VALOR_REQUIRE_ESEF_GOLDEN=1` `1 failed, 4 passed, 33 errors`; con `VALOR_REQUIRE_GOLDEN=1` `4 passed, 34 skipped`. Suite completa (antes del ajuste de imports de ruff) `5315 passed, 34 skipped in 473.80s`; ruff limpio.
