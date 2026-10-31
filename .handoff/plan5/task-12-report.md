# Informe Task 12: emisores IFRS de la SEC (20-F)

Estado: DONE_WITH_CONCERNS (hay tres filas de mutación de otras tareas rotas por los anclajes del plan; no las he tocado).

## Hecho
- Pruebas rojas primero (3 fallan, 181 pasan), luego el código del plan tal cual: `fetch_sec(..., ifrs_mapping=)`, `Context.ifrs`, `Context.mapping_for(company)`, `stale_data`, `latest`, versión del motor y signo de override por la tabla de la empresa.
- Los 18 anclajes del plan (cli.py, pipeline.py, test_pipeline_cli.py) casaron exactamente una vez; el código de Task 9 (`analysis["basis"]`, `basis_extra`) no los afectaba. No hizo falta adaptar ningún anclaje del plan.
- `detect_basis_events(..., standard)` y `basis_coverage(facts, standard)` ya aceptaban el estándar.
- 5 filas `p5-12` añadidas al final de `tools/mutations.toml`: 5 KILLED por aserción, 0 por error.

## Adaptaciones
1. `tests/test_basis_reading_ifrs.py::test_report_tables_gives_an_ifrs_filer_...` (Task 9) fabrica una empresa `ifrs-full` a partir de una ACME US GAAP sin volver a descargar; con la Task 12 se lee con la tabla IFRS y daba `stale_data`. Fix mínimo: la empresa fabricada lleva `mapping_version = load_ifrs()[1].version` (más el import). No cambia lo que prueba.

## Concern: filas de otras tareas rotas por mis anclajes
Tres filas existentes ya no encuentran su `old` en `src/valor/cli.py` porque el plan sustituye esas líneas (`ctx.mapping` pasa a `ctx.mapping_for(company)` / `mapping`). No las he reescrito, según la instrucción:
- task = 12 (Plan 1), `old = "                     ctx.mapping, today=market.now().astimezone(...).date()))"` (tests/test_latest_cli.py), unas 2779.
- task = 14 (Plan 1), `old = '''ctx.chart, ctx.mapping, today=today)\n        comparison'''` (tests/test_report_cli.py), unas 4401.
- task = "final", `old = '    if stored != (ctx.chart.version, ctx.mapping.version):'` (tests/test_pipeline_cli.py), unas 5702.
Hay que decidir quién las actualiza (cada `old`/`new` debe llevar `mapping_for(company)` / `mapping`). Hasta entonces la comprobación "cada `old` aparece una vez" da 1986 filas, 3 malas, y `mutate.py` de esas tareas daría BROKEN.

## Gate
- pytest completo: 5254 passed in 448.26s (tras el fix; antes del fix 1 failed, 5253 passed).
- ruff: sin salida.
- mutate --task p5-12: 5 KILLED, `KILLS by assertion 5, by error 0, unknown 0`.
- Comprobación de anclajes: 1986 filas, 3 malas (las anteriores).

## Actualización: filas reescritas por orden del coordinador
Cambiado solo `old`/`new` de 3 filas de `tools/mutations.toml` (misma intención, misma `note`/`tests`), en `src/valor/cli.py`:
- task 12: old `"                     ctx.mapping, today=market.now().astimezone(market.EXCHANGE_TZ).date()))"` -> `"                     ctx.mapping_for(company), today=market.now().astimezone(market.EXCHANGE_TZ).date()))"`; new `"                     ctx.mapping, today=market.now().date()))"` -> `"                     ctx.mapping_for(company), today=market.now().date()))"`.
- task 14: old `ctx.chart, ctx.mapping, today=today)\n        comparison` -> `ctx.chart, ctx.mapping_for(company), today=today)\n        comparison`; new `...ctx.mapping, today=date(2000, 1, 1))\n        comparison` -> `...ctx.mapping_for(company), today=date(2000, 1, 1))\n        comparison`.
- task final: old `    if stored != (ctx.chart.version, ctx.mapping.version):` -> `    if stored != (ctx.chart.version, mapping.version):`; new `    if False:` sin cambio.

Resultados: comprobación de anclajes 1986 filas, 0 malas. mutate --task 12: KILLS by assertion 54, by error 2, unknown 0. --task 14: by assertion 162, by error 3, unknown 0. --task final: by assertion 44, by error 5, unknown 0 (la fila reescrita KILLED). Sin SURVIVED ni BROKEN. Estado de los 3 concerns anteriores: resuelto.

## Ronda de ajuste (2 huecos LOW de la revisión)
Solo pruebas y filas p5-12; sin cambios de código.
- Los dos mappings tienen las mismas `options`, y `latest` solo usa el mapping para las identidades, así que un resultado de `latest` no distingue las tablas. Las pruebas espían por tanto el argumento `mapping` que recibe `cli.latest` (comando `latest` y `report-tables`) y comprueban la versión IFRS, y leen `engine` de un `--run` de `report-tables`.
- Nuevas en `tests/test_sec_ifrs.py` (4): `test_latest_reads_a_20_f_filer_with_the_ifrs_mapping`, `test_report_tables_reads_a_20_f_filer_latest_with_the_ifrs_mapping`, `test_the_run_of_a_20_f_filer_names_the_ifrs_mapping_in_its_engine`, `test_fetch_sec_without_the_ifrs_mapping_keeps_an_ifrs_filer_out_of_scope` (llamada directa a `fetch_sec` con `ifrs_mapping=None`: `OutOfScope`, y la empresa no se guarda).
- 3 filas p5-12 nuevas (cmd_latest, latest de report-tables, cadena `engine`): las 3 KILLED.
- Gate: test_sec_ifrs + test_pipeline_cli 188 passed; mutate --task p5-12: `KILLS by assertion 8, by error 0, unknown 0`; comprobación de anclajes 1989 filas, 0 malas; ruff sin salida.
