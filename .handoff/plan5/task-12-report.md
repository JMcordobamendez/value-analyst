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
