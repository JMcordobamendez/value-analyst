# Task 10 - Almacén: prueba de cada hueco y búsqueda por LEI o ISIN (migración 4)

Estado: DONE.

- Aplicado tal como está en el plan; todos los anclajes coincidieron, sin adaptaciones.
- Pruebas primero: 6 fallidas, 33 correctas (esperado). Después de implementar: 39 passed.
- Cambios: `SCHEMA_V4` (columna `gap.detail`), `replace_gaps`/`gaps` con `detail` JSON, `company()` por LEI/ISIN en mayúsculas y sin espacios (gana el `company_id` exacto), `tests/test_store.py` 3->4 y 4->5, 4 filas `p5-10`.
- Un solo commit de código (los pasos 1-5 no dejan verde por separado: las pruebas rojas no se confirman).
- Gate: ruff sin salida; mutate p5-10: 4 KILLED, "KILLS by assertion 2, by error 2, unknown 0"; 1934 filas de mutations.toml con `old` encontrado exactamente una vez; suite completa 5166 passed in 657.25s; git status limpio.
