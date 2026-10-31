# Task 13 - precedence.py (dos fuentes): informe

Estado: DONE.

- Aplicada tal cual el plan (pruebas, `src/valor/precedence.py`, 6 filas `p5-13` en `tools/mutations.toml`). Sin adaptaciones. No hizo falta nada de las Tasks 1-12.
- Rojo comprobado: sin el módulo, `1 error` en la recolección de `tests/test_precedence.py`.
- Pruebas de la tarea: 8 passed. ruff: sin salida.
- `tools/mutate.py --task p5-13`: 6 KILLED, `KILLS by assertion 6, by error 0, unknown 0`.
- Comprobación de unicidad de `old` en mutations.toml: sin avisos.
- Suite completa (VALOR_REQUIRE_GOLDEN=1): 5068 passed in 438.49s.
- Un solo commit, porque el rojo y el verde del paso 3 no pueden dejar la suite verde por separado.

## Ronda de arreglos

Los cuatro hallazgos menores de la revisión (APROBADA), todos arreglados.

1. Un año del contraste sin fila de la primaria ya no desaparece: va a `not_compared` como `{"fiscal_year": <etiqueta>, "why": "the primary has no row for this year"}` (también con `merge([], secondary)`).
2. El hecho en conflicto conserva `unit` y `currency` de la primaria.
3. Si `_relabel` lleva dos años del contraste a la misma etiqueta, no se sobrescribe: la etiqueta se deja fuera de la comparación y de la toma, se anota `"two cross-check years fall on one label"` y se mantienen los hechos de la primaria.
4. Pruebas nuevas (5): una por arreglo 1-3 (estas tres fallaban antes del arreglo, comprobado), hueco en el contraste frente a valor de la primaria (`twin.value None`), y fila de relleno del contraste como gemelo más ausencia de duplicados en `not_compared`. Estas dos últimas cubren código ya existente, por lo que pasaban antes; las matan las filas de mutación.
5. Cinco filas de mutación nuevas `p5-13` (arreglos 1-3, `twin.value None`, filtro `NO_FILING_FOR_YEAR` del gemelo). La del filtro sobrevivió con la primera versión de la prueba y se reescribió hasta matarla.

Cifras: pruebas de la tarea 13 passed; ruff sin salida; mutate p5-13: `KILLS by assertion 10, by error 1, unknown 0` (11 filas KILLED); `old` único en todas las filas (0 incorrectas); suite completa 5073 passed in 441.39s.
