# Task 10 - Almacén: prueba de cada hueco y búsqueda por LEI o ISIN (migración 4)

Estado: DONE.

- Aplicado tal como está en el plan; todos los anclajes coincidieron, sin adaptaciones.
- Pruebas primero: 6 fallidas, 33 correctas (esperado). Después de implementar: 39 passed.
- Cambios: `SCHEMA_V4` (columna `gap.detail`), `replace_gaps`/`gaps` con `detail` JSON, `company()` por LEI/ISIN en mayúsculas y sin espacios (gana el `company_id` exacto), `tests/test_store.py` 3->4 y 4->5, 4 filas `p5-10`.
- Un solo commit de código (los pasos 1-5 no dejan verde por separado: las pruebas rojas no se confirman).
- Gate: ruff sin salida; mutate p5-10: 4 KILLED, "KILLS by assertion 2, by error 2, unknown 0"; 1934 filas de mutations.toml con `old` encontrado exactamente una vez; suite completa 5166 passed in 657.25s; git status limpio.

## Ronda de correcciones (3 hallazgos bajos de la revisión)

1. Referencia vacía: `company('')` y `company('  ')` devuelven `None`; LEI/ISIN en blanco se guardan como `None` (`_code`).
2. LEI/ISIN en más de una empresa: lanza `AmbiguousCompany` (la excepción que ya existía en el almacén, antes solo para tickers; docstring ampliado). El `company_id`/CIK exacto se resuelve antes, en una primera consulta con `ORDER BY company_id = ? DESC`; el LEI/ISIN en una segunda.
3. LEI e ISIN se normalizan a mayúsculas y sin espacios al escribir (`upsert_company`) y al buscar.
- Pruebas nuevas (4 rojas antes del cambio + 1 de prioridad de CIK frente a company_id): 44 passed en test_store + test_store_esef.
- Mutación: las 2 filas antiguas se reescribieron (su `old` ya no existe tras el refactor) y se añadieron 4: 8 KILLED, "KILLS by assertion 8, by error 0, unknown 0"; 1938 filas, todas con `old` una vez.
- ruff sin salida; suite completa 5171 passed in 439.88s (0:07:19).
