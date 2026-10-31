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

## Ronda de correcciones (revision task-16-review.md)

- F1: `tests/test_identity_table.py` gana pruebas por CLI: SEC como principal en un par enlazado (fuente principal SEC, contraste ESEF con id `lei:`, conflictos), ESEF como principal visto del otro lado, `--years 2` (solo los años de la tabla), empresa IFRS solo SEC (NIIF, sin LEI, una fuente) y empresa US por `report-tables` (US GAAP, CIK, fuente y años; se fija el contenido, no solo la posicion). Para el filtro `NO_FILING_FOR_YEAR` ningun escenario por CLI genera un año de relleno dentro de los años del analisis (el mutante era equivalente por CLI), asi que se fija con una prueba que sustituye `cli._facts`. Filas p5-16 nuevas: primary/own invertido, filtro de años quitado, exclusion de NO_FILING quitada, "Fuente principal" fija, norma fija us-gaap.
- F2: sin cambios (decision del coordinador: el guion es una ausencia explicita, el plan lo fija).
- F3: `_identity` toma LEI, ISIN y CIK del par enlazado cuando la empresa no los tiene (el CIK del 20-F en el par `lei:`). Prueba y fila nuevas.
- F4: tres pruebas de texto exacto y tres filas (`other_currency:`, `conflict:sources`, `conflict:twins`).
- F5: reconocido: ningun golden fija la salida del informe; cada informe lleva ahora la tabla identity por la decision 2 del plan; ahora la prueba por CLI fija su contenido en US y en IFRS.

Puerta: suite completa 5324 passed in 497.71s (0:08:17); ruff sin salida; mutate --task p5-16: KILLS by assertion 14, by error 0, unknown 0; anclajes 2050 filas, 0 malas; git status limpio.
