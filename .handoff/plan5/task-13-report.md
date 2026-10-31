# Task 13 - precedence.py (dos fuentes): informe

Estado: DONE.

- Aplicada tal cual el plan (pruebas, `src/valor/precedence.py`, 6 filas `p5-13` en `tools/mutations.toml`). Sin adaptaciones. No hizo falta nada de las Tasks 1-12.
- Rojo comprobado: sin el módulo, `1 error` en la recolección de `tests/test_precedence.py`.
- Pruebas de la tarea: 8 passed. ruff: sin salida.
- `tools/mutate.py --task p5-13`: 6 KILLED, `KILLS by assertion 6, by error 0, unknown 0`.
- Comprobación de unicidad de `old` en mutations.toml: sin avisos.
- Suite completa (VALOR_REQUIRE_GOLDEN=1): 5068 passed in 438.49s.
- Un solo commit, porque el rojo y el verde del paso 3 no pueden dejar la suite verde por separado.
