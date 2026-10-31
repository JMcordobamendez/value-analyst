# Tarea 16: la Ficha del motor (tabla `identity`) - informe

Estado: DONE.

## Hecho
- Pruebas rojas primero (`ImportError: identity_tables`), luego el código, tal como el plan: `tests/test_identity_table.py` (nuevo), `tests/delivery_support.py`, `tests/test_golden_peers.py`, `tests/test_report_cli.py`.
- `report.py`: `identity_tables`, `STANDARD_NAME`, `SOURCE_NAME`, `RUN_ORDER` con `identity` tras `summary_figures` y `overrides`, `SOURCE_KIND["esef_report"]`, cuatro motivos nuevos en `GAP_TEXT`.
- `cli.py`: `_identity(ctx, company, years)` y `made.update(identity_tables(...))` en `cmd_report_tables`.
- `templates/note.md`: marcador `{{valor-table:identity}}` en la Ficha.
- `tools/mutations.toml`: 5 filas `p5-16` añadidas al final; ninguna fila de otra tarea tocada.

## Adaptaciones
Ninguna: todos los anclajes del plan (`_facts`, `_linked`, `_own_facts`, `_source_of`, `merge`, `report_tables(...)`, `RUN_ORDER`, `SOURCE_KIND`, `GAP_TEXT`, plantilla) coincidían con el código actual. `NO_FILING_FOR_YEAR` ya estaba importado en `cli.py`. No hace falta tocar `basis_extra` ni `--primary`.

## Filas de otras tareas
Ningún anclaje ajeno desaparece: comprobadas las 2041 filas, cada `old` aparece exactamente una vez (0 malas). No hubo que reanclar nada.

## Golden
Sin cambios en ficheros golden. `VALOR_REQUIRE_GOLDEN=1` pasa; el golden de peers comparaba el orden descontando tablas de la corrida y `identity` se aparta igual que `sources`.

## Puerta
- Pruebas dirigidas: 26 passed.
- Suite completa: 5316 passed in 484.44s (0:08:04).
- ruff: sin salida.
- mutate `--task p5-16`: KILLS by assertion 5, by error 0, unknown 0 (todas KILLED).
- Anclajes de mutations.toml: 2041 filas, 0 malas.
- `git status` limpio tras mutate.
