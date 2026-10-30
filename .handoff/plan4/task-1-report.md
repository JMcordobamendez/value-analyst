# Informe de la Task 1 (judgements en la corrida)

- Pruebas rojas primero: `tests/test_run_judgements.py` falló en la recogida con `ImportError: cannot import name 'JUDGEMENT_KINDS'`.
- Implementado tal como está en el plan (`runfile.py`, `cli.py`) y cuatro filas de mutación `p4-1`.
- Resultados: `tests/test_run_judgements.py` 5 passed; suite completa con `VALOR_REQUIRE_GOLDEN=1`: 4493 passed (4488 + 5) en 4 min 58 s; `ruff` limpio.
- Mutación `p4-1`: 4 KILLED por aserción, 0 supervivientes (`KILLS by assertion 4, by error 0, unknown 0`).
- Desvío del plan: la fila de mutación existente `task = 14` (src/valor/cli.py) anclaba en `analysis["fiscal_years"])\n    tables`, que el cambio de la Task 1 deja sin aparecer. Adaptada a `...)\n    in_force` (old y new). Vuelve a MORIR (`--task 14`: KILLS by assertion 162, by error 3, unknown 0).
- Comprobación de `old` único de todas las filas de `tools/mutations.toml`: ninguna fuera de sitio tras el ajuste.
