# Informe Tarea 7 (Plan 5): detección financiera fuera de la SEC

- Aplicada tal cual el plan: `tests/test_esef_scope.py`, `src/valor/data/financial_concepts.toml`, `src/valor/esef/scope.py`, 3 filas `p5-7` en `tools/mutations.toml`. Sin anclas movidas ni adaptaciones.
- Commits: pruebas en rojo (ModuleNotFoundError/error de colección verificado) y luego implementación con las filas de mutación.
- Puerta: 7 passed en las pruebas de la tarea; ruff sin salida; `mutate.py --task p5-7`: 3 KILLED, "KILLS by assertion 3, by error 0, unknown 0"; 1933 filas de mutations.toml, todas con `old` exactamente una vez.
- Suite completa: 5170 passed in 457.26s (0:07:37).
