# Revisión de la Task 6 (Plan 3): una sola guarda de «deuda sin etiquetar con intereses»

Rango revisado: `6731ae3..5ced35d` (a1f0b4f refactor + 5ced35d re-anclaje de filas) en `.worktrees/plan3-t6`.

## Veredictos

- Cumplimiento de la tarea (contra el brief): **CUMPLE**
- Calidad: **APPROVED** (0 Critical, 0 Important, 3 Minor)

## Qué he comprobado y cómo

1. **El código es el del brief, literal.** Extraje los bloques de código del brief y los busqué en los ficheros: los tests, `debt_interest_reported`, los dos cambios de `financial_debt` y `_long_term_debt`, el import de Graham y las 4 filas `p3-6` están tal cual. El diff toca exactamente los 4 ficheros de «Files». `latest.py` no se toca (decisión 2 del brief).
2. **Equivalencia de comportamiento de las tres antiguas copias (CONFIRMADO).**
   - Lectura: el predicado nuevo es el mismo texto que las dos copias antiguas. El corto-circuito mantiene que `interest_expense_debt` solo se lee cuando antes también se leía (ambas deudas sin etiquetar en `financial_debt`; `lt_debt` sin etiquetar en Graham). Cada sitio conserva su condición de disparo.
   - Diferencial ejecutado: 350 cuadrículas (st_debt × lt_debt ∈ {etiquetada, sin etiquetar, conflicto, cero, hueco con otro motivo} × interés ∈ {positivo, negativo, cero, sin etiquetar, conflicto, hueco, línea ausente} × con y sin historia corta) pasadas por `financial_debt`, `graham._long_term_debt`, `net_debt` y `net_debt_with_noncurrent_securities` en `6731ae3` (git archive) y en `5ced35d`: la salida (`as_dict`, 12 670 líneas, 48 con el motivo `not_tagged_but_interest_expense_reported`) es **byte a byte idéntica**. Cubre interés cero frente a ausente, deuda corriente frente a no corriente, Graham y deuda neta. Los arrendamientos dentro de la deuda y la cobertura de intereses no pasan por este predicado (`ratios.interest_cover` y `leases_inside_debt` no lo usan) y no se tocan.
   - Interino: `latest._balance` no cambia y la prueba nueva lo ejercita (ver 5).
3. **Salidas doradas de AAPL/KO/WMT/MU (CONFIRMADO, con una salvedad).** Con las cachés congeladas y sin red, ejecuté fetch, quote, accounts, gaps, metrics (12 años), graham, latest, report-tables (con pares) y compare en la base y en la cabeza: 33 ficheros JSON, `diff -r` sin diferencias. Salvedad: ninguna de las cuatro empresas dispara la guarda ni usa un cero supuesto de deuda (`grep` de `not_tagged_but_interest_expense_reported` y `assumed_zero:(st|lt)_debt` da 0), así que esta prueba solo demuestra que el camino «no dispara» no cambió; la equivalencia del camino que dispara descansa en el diferencial del punto 2 y en los tests.
4. **Suites.** `VALOR_REQUIRE_GOLDEN=1 pytest` completo en la cabeza: 2419 passed (552 s). `ruff check` sin salida.
5. **Los tests (CONFIRMADO por mutación manual en una copia de `5ced35d`).**
   - `test_the_filer_reports_interest...` falla sin el cambio (ImportError); los dos tests parametrizados caracterizan el comportamiento, como corresponde a un refactor.
   - La prueba de coherencia sí vigila el alimentador interino: si en `latest._balance` se quita `or last_year.get("interest_expense_debt")` (2 fallos: «interest paid» y «unusable»), se deja de añadir el interés (2 fallos) o solo se añade cuando tiene valor (1 fallo, «unusable»), `tests/test_blocks.py` falla. Un `or` en lugar de `and` en el predicado la tumba en 5 casos.
6. **Filas `p3-6`: las 4 KILLED** (`mutate.py --task p3-6`), por fallos de test (código 1), no por error de recogida. Ninguna sobrevive.
7. **Las 6 filas re-ancladas (tasks 7 y 11) conservan la intención.** Cada una cambia el mismo operador con la misma semántica, ahora sobre el predicado compartido (`and`→`or` en la guarda de `financial_debt` con `debt_interest_reported`; `…and False)`; `> 0`→`< 0`; `if True`→`if debt_interest_reported(g, y)`; `> 0`→`>= 0`). Ejecuté `mutate.py --task 7` y `--task 11` en la base y en la cabeza: las salidas son **idénticas línea a línea** (todas KILLED, salvo la fila ya rota de la task 7 «an assumed-zero debt component loses its judgement flag», BROKEN en ambas, que el encargo manda ignorar). El único cambio de matiz: las filas de la task 11 ahora mutan `blocks.py` (el predicado compartido) y las mata `tests/test_graham.py` a través de `_long_term_debt`; la intención («el predicado de Graham») se conserva y es inevitable al compartir el predicado.
8. `git status` limpio en el worktree tras todas las ejecuciones de `mutate.py`. Identidad de git correcta (noreply).

## Hallazgos

Ninguno Critical ni Important.

### Minor 1: la condición de disparo propia de Graham no la fija ningún test (CONFIRMADO)
`src/valor/metrics/graham.py:80`. El brief declara como decisión que Graham dispara con `lt_debt` sola («más conservadora a propósito»), pero el único test nuevo de la asimetría fija el lado de `financial_debt` (`test_the_financial_debt_guard_only_fires_when_both_debt_lines_are_untagged`). El `world()` de `tests/test_graham.py` no tiene línea `st_debt`, así que ningún test prueba el caso «st_debt etiquetada, lt_debt sin etiquetar, intereses declarados». Demostrado: cambiar la línea 80 a `if found.reason == NOT_TAGGED and g.v("st_debt", y).reason == NOT_TAGGED and debt_interest_reported(g, y):` deja pasar `tests/test_blocks.py` + `tests/test_graham.py` (86 passed) en la cabeza; el mismo mutante equivalente en la base también sobrevive (hueco previo, no introducido aquí). Efecto: alguien podría «alinear» Graham con `financial_debt` y ninguna prueba lo notaría, que es justo el riesgo que la tarea quiere cerrar.
Propuesta: un test en `tests/test_graham.py` con `world(lt_debt={}, st_debt=…, interest_expense_debt=[5] * 12)` (añadiendo `st_debt` a `base`) que espere `liquidity` `unknown` con el motivo `missing_input:lt_debt@2023(not_tagged_but_interest_expense_reported)`, y una fila `p3-6` que lo mate.

### Minor 2: referencias que ya no apuntan a donde vive la guarda (CONFIRMADO)
`src/valor/latest.py:339` («see blocks.financial_debt») y el docstring de `graham._long_term_debt` («with the guard of ``financial_debt``») deberían apuntar a `blocks.debt_interest_reported`, que es ahora el sitio único; `latest.py` no estaba en «Files», pero el docstring nuevo de `debt_interest_reported` ya dice que `_balance` aporta el dato, así que la referencia cruzada quedaría completa con una línea de comentario. Sin efecto en ejecución.

### Minor 3: interés negativo sin fijar (CONFIRMADO, previo a la tarea)
`src/valor/metrics/blocks.py:49`. El mutante `interest.value > 0` → `interest.value != 0` sobrevive a `test_blocks`, `test_graham`, `test_latest` y `test_interest_totals`: ningún test dice qué pasa con un gasto por intereses negativo (hoy: «no declarado», como antes del refactor; el diferencial lo muestra idéntico). No es un fallo; si el comportamiento es intencionado, un caso `C(-3)` en `INTEREST_CASES` lo fijaría en los tres sitios a la vez.

## Resumen de cuentas
Critical 0, Important 0, Minor 3.
