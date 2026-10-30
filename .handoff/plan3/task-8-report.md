# Task 8 report: the engine cuts tables that do not fit a page

Status: DONE. Commits: ae02bef (feature), 899c39a (re-anchor of the task 14 mutation row).

Done: brief followed verbatim (sed step run; renamed 10 call sites to `restated_one`; test edits; `paged`, `block_lines`,
`table_base`, `restatements_tables`, `BLOCK_BUDGET`, `SECTION_ENDS`, `Row`; chart-closure `cfi`/`cff` now "metric").
Red verified first: 3 collection ImportErrors (BLOCK_BUDGET / restatements_tables) as the brief expected.
Gate: full suite 2502 passed (VALOR_REQUIRE_GOLDEN=1), ruff clean, mutate --task p3-8: 9 KILLED (assertion), 0 survived/broken,
anchors HEAD: 813 rows, 0 bad, git status clean.

Deviations / notes:
- The brief's code applied cleanly to the tree (Task 3 footnote wording lives in `figure`, untouched); no strings differed.
- The task 14 mutation row "tables do not come in report order" anchored on the old `return {name: built[name] for name in TABLE_ORDER ...}` line,
  which this task replaces; anchors.py reported 1 bad row. Re-anchored to the new sorted return (second commit); verified by hand
  that mutating it (`return built`) fails test_the_restatements_come_right_after_the_accounts_when_there_are_any. Did not run the whole
  `--task 14` batch (slow); only that row, manually.
- Brief step 5 says "nine lines KILLED": there are nine rows, all KILLED.

## Ronda 1 (commit f1fdb6f)

Arreglos según el dictamen del controlador, con TDD (rojo comprobado antes de tocar `src`).

- **I1**: `paged` pasa `extra` a todas las partes (leyenda de reexpresiones, «Sin dato…», nota ASC 606, aviso de splits). Los cortes no cambian porque `fits` ya los reservaba. Pruebas: la antigua «solo la última» se invierte (`[1, 1]`), una cuenta de resultados sintética de 90 líneas con tres partes lleva ASC 606 en las tres, y con KO real todas las partes de `restatements` tienen la leyenda y todas las de `accounts_bs` el «Sin dato en ningún año». Elegí repetir «Sin dato» entero en cada parte (opción permitida por el dictamen), no repartirlo.
- **I2**: `compare_table` pasa a `compare_tables` (devuelve dict, usa `paged` con filas-cierre `_compare_row`); `report_tables` hace `update`. Con los datos congelados AAPL y KO salen `compare_1`/`compare_2`. Añadido `compare` a la prueba «ninguna tabla más alta que una página» y una prueba propia. Ajustes de pruebas existentes que asumían un `compare` único: `test_report.py` y `test_compare.py` (llamadas con `["compare"]`, y una que une partes), `test_golden_peers.py` (`TABLE_NAMES` con `compare_1`, `compare_2`; cifras buscadas en la parte que contiene la fila, porque las notas se renumeran por parte), `test_report_golden.py` (orden y comparación unida por partes).
- **I3**: pruebas sintéticas que fijan la última fila de cada parte del flujo de caja (`sbc`, `cfi`, `cff`: 9, 39, 69, 89) y de la cuenta de resultados (`ebit`, `net_profit_attrib`: 29, 59, 89). Dos filas p3-8 nuevas que mutan esos ids.
- **M1**: si `fits(())` es falso, `paged` devuelve la tabla entera (prueba con un extra de 4400 caracteres y 45 filas: una sola tabla). Fila p3-8 nueva.
- La fila p3-8 «cierres repetidos» se re-ancló al revés (ahora la mutación es devolver al «solo la última»).
- M2 no tocado.

Gate: suite completa 2508 passed (VALOR_REQUIRE_GOLDEN=1); ruff limpio; `mutate --task p3-8`: 12 KILLED por aserción, 0 survived/broken; anchors HEAD: 816 filas, 0 malas; `git status` limpio; temp root borrado. No ejecuté lotes de mutación de otras tareas.
