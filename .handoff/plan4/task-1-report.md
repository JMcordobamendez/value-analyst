# Informe de la Task 1 (judgements en la corrida)

- Pruebas rojas primero: `tests/test_run_judgements.py` falló en la recogida con `ImportError: cannot import name 'JUDGEMENT_KINDS'`.
- Implementado tal como está en el plan (`runfile.py`, `cli.py`) y cuatro filas de mutación `p4-1`.
- Resultados: `tests/test_run_judgements.py` 5 passed; suite completa con `VALOR_REQUIRE_GOLDEN=1`: 4493 passed (4488 + 5) en 4 min 58 s; `ruff` limpio.
- Mutación `p4-1`: 4 KILLED por aserción, 0 supervivientes (`KILLS by assertion 4, by error 0, unknown 0`).
- Desvío del plan: la fila de mutación existente `task = 14` (src/valor/cli.py) anclaba en `analysis["fiscal_years"])\n    tables`, que el cambio de la Task 1 deja sin aparecer. Adaptada a `...)\n    in_force` (old y new). Vuelve a MORIR (`--task 14`: KILLS by assertion 162, by error 3, unknown 0).
- Comprobación de `old` único de todas las filas de `tools/mutations.toml`: ninguna fuera de sitio tras el ajuste.

## Ronda de arreglos

- I-1: `judgements.overrides` incluye ahora los overrides (vigentes y retirados aún llevados) de las empresas comparables de `--peers`, cada fila con `company`, ordenados por id (ids estables). La tabla `overrides` gana la columna «Empresa» solo cuando hay más de una empresa; sin overrides de comparables el texto de la tabla no cambia (ningún mundo dorado tiene overrides, tablas doradas intactas, suite verde).
- I-2: prueba con un override `applied`, otro `removed` aún llevado y uno `no_effect` de un comparable (AAPL + KO), y prueba del orden de `restated_figures` (línea, luego año numérico).
- m-1: la tautología sustituida por la lista literal. m-3: `load_run` llama a `judgements_of` (error `RunFileError`, no interno).
- Filas nuevas `p4-1` (5): comparables, orden, load_run, orden de años, columna de empresa.
- Ajuste de anclas: dos filas `p3-17` de `report.py` (`text_columns=range(1, 7)`) pasan a `range(1, len(heads))`; siguen muriendo.
- Gate: suite completa 4633 passed (5:21); ruff limpio; `p4-1` 9 KILLED (9 por aserción); `p3-17` KILLS by assertion 16, by error 3, unknown 0; anclas únicas sin fallos; git status limpio tras el commit.
