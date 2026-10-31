# Informe Tarea 7 (Plan 5): detección financiera fuera de la SEC

- Aplicada tal cual el plan: `tests/test_esef_scope.py`, `src/valor/data/financial_concepts.toml`, `src/valor/esef/scope.py`, 3 filas `p5-7` en `tools/mutations.toml`. Sin anclas movidas ni adaptaciones.
- Commits: pruebas en rojo (ModuleNotFoundError/error de colección verificado) y luego implementación con las filas de mutación.
- Puerta: 7 passed en las pruebas de la tarea; ruff sin salida; `mutate.py --task p5-7`: 3 KILLED, "KILLS by assertion 3, by error 0, unknown 0"; 1933 filas de mutations.toml, todas con `old` exactamente una vez.
- Suite completa: 5170 passed in 457.26s (0:07:37).

## Ronda de correccion (revision APROBADA, 2 medias y 3 bajas)

- 1: `financial_kind` solo lee la ultima fecha de balance (max `end` de los hechos ifrs-full); docstring actualizado.
- 2: sin cambio de codigo; prueba que fija que una industrial con LoansAndAdvancesToCustomers para como banco; la filial cautiva queda como falso positivo conocido, sin anulacion, en el docstring.
- 3: la evidencia usa el orden (end, concepto) y toma el ultimo.
- 4: si `Assets` tiene dos valores distintos en una fecha, esa fecha no cuenta para inmobiliaria; iguales, bien.
- 5: prueba parametrizada con los 5 conceptos de banco/aseguradora sin cubrir; se deja el filtro startswith.
- Pruebas en rojo primero (3 fallaban contra el codigo anterior); 3 filas de mutacion nuevas (1, 3, 4); la fila 1 original se ajusto al nuevo orden de la tupla.
- Puerta: 16 passed en la tarea; ruff sin salida; mutate p5-7: `KILLS by assertion 6, by error 0, unknown 0`; 1936 filas, 0 malas; suite completa `5179 passed in 454.65s (0:07:34)`.
