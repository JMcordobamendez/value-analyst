# Revisión A del Plan 3 (cabecera, Global Constraints, Review Focus y Tasks 1-8)

Plan: `docs/superpowers/plans/2026-10-23-value-analyst-plan3-report.md` (10459 líneas), `main` en `3495dfd`.
Spec: `docs/superpowers/specs/2026-10-21-value-analyst-design.md`. Lista de arrastres:
`.superpowers/sdd/plan3-planning/carry-over.md`. Las Tasks 9-17 las revisa otra persona; de ellas solo he leído sus
bloques `Consumes`/`Produces` y, donde hacía falta, el código que toca mi parte.

## Veredicto

El tramo 1-8 está bien hecho: aplica, es verde y sus filas de mutación mueren. **0 Critical, 1 Important, 11 Minor.**
Los siete arrastres están hechos de verdad (cuadro más abajo). El único Important es una costura entre la Task 7 y la
Task 9 (las cifras nuevas de la Task 7 no se pueden citar en prosa). Los Minor son sobre todo afirmaciones del texto
que no coinciden con lo que se observa al ejecutar (salidas «esperadas» de los pasos rojos, qué filas mueren por
excepción, qué tablas cambian de bytes, dos números de línea de la spec) y dos huecos de defensa en profundidad.

## Qué he comprobado y cómo (todo en copias bajo `/tmp`; el repo no se ha tocado salvo este fichero)

**Comprobado ejecutando:**

- Copia limpia de `main` (`3495dfd`). Un programa aplica los pasos de código de las Tasks 1-8 en orden, con la
  gramática del plan (`sustituye` con ancla que debe aparecer exactamente una vez, `añade al final`, `Fichero`,
  y el `sed -i` de la Task 8 antes de sus ediciones): **0 anclas fallidas, `ruff` limpio** tras cada tarea.
- Base: la suite completa da 2382 passed (la cifra del plan). Suite completa **tras cada tarea**: T1 2403, T2 2408,
  T3 2414, T4 2420, T5 2424, T6 2433, T7 2444, T8 2459 (todas con `ruff` limpio y ninguna en rojo). **Tras las Tasks 1-8: 2459 passed** (+77 sobre la base), con `VALOR_REQUIRE_GOLDEN=1`.
- Pasos 2 y 4 de cada tarea, con el comando exacto del plan: los pasos 4 pasan todos (T1 52, T2 35, T3 308, T4 186,
  T5 215, T6 197, T7 179, T8 180). Los pasos 2: ver M2.
- `tools/mutate.py --task p3-1 … p3-8` (**44 filas**): las 44 `KILLED`, 41 por aserción y 3 por excepción
  (`p3-2` fila 5 `TypeError`; `p3-4` fila 1 `KeyError` y fila 3 `AttributeError`).
- Las 171 filas `p3-*` del árbol final (Tasks 1-17 aplicadas): todas con su `old` exactamente una vez, ninguna `BROKEN`
  por ancla (comprobado sobre el árbol completo, así que ninguna tarea posterior estropea el ancla de una anterior).
- Cuatro mutaciones a mano sobre pruebas sin fila: quitar la fila «Cobertura de intereses» del resumen o de
  `metrics_solidity` (la prueba fijada en la Task 7 muere en ambas); quitar `redact(...)` del filtro (muere la prueba
  del correo); no pasar `text_columns` a `table` (muere); sacar `fcf_yield_ltm` de `EV_BASED_LATEST` (muere).
- Diferencia de `report-tables` antes/después de las Tasks 1-8 sobre Apple y Coca-Cola (caché dorada): base en
  `.../scratchpad/dumps/base.json`, después en `t18.json` (ver M4).

**No verificado (y por qué):**

- La cifra **2733** y el árbol de las Tasks 9-17: el `.venv` no tiene `markdown_it` (dependencia de la Task 14) y no
  hay red para instalarla; las pruebas de PDF no se pueden correr aquí. Lo de mis tareas llega a 2459.
- Que «una página apaisada admite 43 líneas» (decisión de la Task 8, medida en la Task 14): es de la otra revisión.

## Arrastres (carry-over.md): ¿hechos de verdad?

| # | Arrastre | Tarea | Estado |
|---|---|---|---|
| 1 | Nota de cifra derivada en las métricas anuales | 3 | Hecho. `from_fact` pone `derived:identity` / `derived:sum`; la sacan `figure` y las tablas. Ningún número cambia. Pero cambia más de lo que dice el texto (M4). |
| 2 | Base del LTM en líneas derivadas | 4 | Hecho para datos nuevos. En un almacén ya descargado no hace nada y no avisa (M6). |
| 3 | Motivo propio para el informe que falta en mitad | 5 | Hecho (`filing_missing`, hoja y propagado). |
| 4 | Unificar la guarda deuda/intereses | 6 | Hecho: un predicado, `blocks.debt_interest_reported`, usado por `financial_debt` y `graham._long_term_debt`; `latest._balance` solo aporta el hecho y se fija con una prueba de coherencia de los tres caminos. |
| 5 | `mutate.py` dice cómo mata | 1 | Hecho, probado contra pytest real (las 44 filas salen etiquetadas). |
| 6 | `fcf_yield_ltm` y cobertura de intereses en las tablas | 7 | `fcf_yield_ltm`: hecho (tabla `latest_market`). Cobertura: ya se pintaba (`metrics_solidity` y `summary_figures`, comprobado en la salida); la Task 7 la fija con una prueba que, comprobado a mano, muere si se quita cualquiera de las dos filas. Sin fila de mutación (M7). |
| 7 | Registro de `httpx` sin clave ni contacto | 2 | Hecho en el camino del CLI. Hueco en `quote.http_get` (M3). |

## Hallazgos

### Critical

Ninguno.

### Important

**I1. Las cifras nuevas de la Task 7 no son citables en prosa: faltan en `build_references` de la Task 9.**
*Plan:* Task 7 intro (línea 1851: «no llegan a ninguna tabla y por tanto no pueden entrar en una nota»), decisión 1
(l. 1857) y `Produces` (l. 1863); Task 9 `Consumes` (l. 3171) y `build_references` (l. 3644-3696); Autorrevisión
(l. 10452). *Código:* `src/valor/latest.py:384-393` y `:448-452` (claves `market` y `balance_sheet` de la salida de `latest`).
*Comprobado (leyendo el plan ensamblado):* `build_references` solo recorre `latest["quarter"]`, `latest["year_to_date"]` y
`latest["ltm"]["lines"]` (l. 3683-3696). `grep` de `latest.market`, `latest.balance`, `LATEST_MARKET_ROWS` y `BALANCE_ROWS`
en las Tasks 9-17 no da nada. Las FY sí tienen referencia (`market.per`, `market.fcf_yield_adjusted_last5`…); sus
variantes LTM, no. «Lo que este plan deja fuera» tampoco lo menciona.
*Caso:* la skill del Plan 4 escribe en el resumen «la rentabilidad FCF sobre los últimos doce meses es
`{{valor:latest.market.fcf_yield_ltm}}`» o «deuda neta intermedia `{{valor:latest.balance.net_debt}}`»: `render-note` da
error de referencia desconocida; tecleada a mano la cifra, `check-note` la rechaza por la regla 6. Solo se pueden pegar
las tablas enteras (regla 1). La spec pide mostrarlas (l. 548-549, 555-556) y la Task 7 se justifica por que «puedan
entrar en una nota», así que el resultado es a medias.
*Arreglo:* en la Task 9, tras el bucle de `latest.ltm`, añadir una entrada por cada fila de `BALANCE_ROWS`
(`latest.balance.<clave>`) y de `LATEST_MARKET_ROWS` (`latest.market.<clave>`), `series=False`, con `kind` de la fila y
`CURRENT`; sumar ambas constantes al `Consumes` de la Task 9 y dos pruebas en `test_references.py`
(`latest.market.fcf_yield_ltm` → «5,0 % QJ»; `latest.balance.net_debt` negativa → «Caja neta …»). Si prefiere dejarlo
fuera a propósito, que lo diga una fila en «Lo que este plan deja fuera». (Es de la Task 9, que no es mi parte: lo
marco aquí porque nace de la salida de la Task 7.)

### Minor

**M1. La cabecera dice que las muertes por excepción «están nombradas en el paso de mutaciones de su tarea»; no es cierto.**
*Plan:* l. 15; Task 2 paso 5 (l. 709, «cinco líneas `KILLED`»); Task 4 paso 5 (l. 1320, «La tercera puede salir
`KILLED (error: …)`»). *Comprobado:* mueren por excepción tres filas: `p3-2` fila 5 (`TypeError`, falta
`record.args = ()`), `p3-4` fila 1 (`KeyError`, falta `component_concepts`) y `p3-4` fila 3 (`AttributeError`). El plan
nombra solo la tercera de la Task 4. Las tres son legítimas (la prueba afirma justo esa clave o ese formato), no hay
muertes vacías. *Arreglo:* nombrarlas en esos dos pasos («la quinta saldrá `error: TypeError`», «la primera `error:
KeyError` y la tercera `error: AttributeError`») y suavizar la frase de la cabecera.

**M2. Varios «Esperado» de los pasos rojos no coinciden con lo que sale.**
*Comprobado ejecutando el comando del plan:* (a) Task 1 paso 2 (l. 218) dice «`FAILED` en todas»: salen 20 failed y
1 passed (`test_a_run_with_no_kill_prints_no_kill_summary`, que solo fija que no cambia el comportamiento sin matanzas).
(b) Task 5 paso 2 (l. 1433) dice `4 failed`: salen `3 failed, 1 passed` (pasa la de «antes del primero o después del
último sigue siendo historia corta», que es una prueba de no regresión). (c) Task 3 paso 2 (l. 881) promete
«`AssertionError` en el resto»: el `ImportError` de `test_calc.py` interrumpe la sesión («Interrupted: 1 error during
collection», 163 deselected) y ninguna otra prueba llega a correr. (d) Tasks 3, 6, 7 y 8: el paso rojo es solo un error
de importación, no un fallo de comportamiento (esperable en una refactorización o con nombres nuevos, pero entonces el
texto debería decirlo en vez de «fallan por la razón que dice el texto», l. 15). *Arreglo:* corregir los tres números y
decir en T3, T6, T7 y T8 «error de recopilación» sin prometer aserciones; opcional: `--continue-on-collection-errors`
en el paso 2 de la Task 3 para que se vean las aserciones.

**M3. Task 2: el registro que más importa, `quote.http_get`, queda fuera del restablecimiento por petición.**
*Plan:* decisión 1 (l. 497, «otra vez en cada petición») y `_httpx_transport` (l. 646, 675). *Código:*
`src/valor/quote.py:296-303` (`httpx.get(url, timeout=30.0)`, la URL lleva `apikey`) y `quote.py:26-37` (solo importa
`httpx`, no `valor.http`); el módulo que sí lo importa es `cli.py:28`. *Comprobado leyendo:* el filtro y el nivel se
ponen al importar `valor.http`; la Task 2 prueba el restablecimiento solo a través de `_httpx_transport`
(`test_a_real_request_resets_the_level_somebody_lowered`). *Caso:* un script (o la skill del Plan 4) que hace
`logging.basicConfig(level=logging.INFO)` e importa solo `valor.quote` llama a `fetch_quote`: `httpx` escribe
`HTTP Request: GET …?apikey=<la clave>` y nadie ha instalado el filtro. Por el CLI no ocurre (importa `valor.http`).
*Arreglo:* en `quote.http_get`, llamar a `silence_http_logging()` (importado de `valor.http`) antes de `httpx.get`, y una
prueba que suba el nivel de `httpx` a `INFO`, llame a `http_get` con `httpx.MockTransport` parcheado y compruebe que la
clave no sale. De paso: la prueba del correo (l. 565) no comprueba antes que la línea se escribió (la de la clave sí) y
no tiene fila de mutación; comprobado a mano que muere si se quita `redact(...)`, pero conviene añadir la fila.

**M4. Task 3: el texto subestima qué tablas cambian de bytes y no hay nada que lo fije.**
*Plan:* decisión 15 de la cabecera (l. 70: «Cambian los bytes de algunas tablas ya fijadas y las tareas dicen
cuáles») y la intro de la Task 3 (l. 723-724, solo el margen bruto de Walmart y la deuda financiera de Coca-Cola/Apple).
*Comprobado (diferencia de `report-tables` antes/después de las Tasks 1-8 sobre Apple y Coca-Cola):* con el cambio de la
Task 3 cambian `summary_figures` («ROIC medio (5 años) | 89,2 % ✓J [1] [2]»), `metrics_returns`, `metrics_solidity`,
`metrics_stability`, `market` y `compare` en las dos empresas, con una nota nueva «calculada como suma de filas del
balance» y renumeración de pies, porque cualquier cifra construida sobre la deuda a corto derivada hereda la nota. Es lo
que pide el arrastre 1, pero la suite no lo fija celda a celda (pasó con solo las ediciones que lista la tarea). Además
hay números de nota fuera de orden dentro de una celda (`✓J [6] [5]`), puramente cosmético. *Arreglo:* listar esas seis
tablas en la tarea, y añadir una aserción dorada sobre `summary_figures` (la nota de «ROIC medio» y de «Deuda financiera
neta / EBIT») para que «no cambia ningún número, solo la nota» tenga prueba.

**M5. Task 3: `from_fact` manda a `derived:sum` todo lo que no empiece por «accounting identity».**
*Plan:* l. 916-920 (el `str(how).startswith("accounting identity")`). *Código:* `src/valor/derive.py:46-51` (hoy hay
exactamente cuatro derivaciones, una sola suma). *Caso:* si una quinta derivación futura (p. ej. una diferencia) no
empieza por esas palabras, se pinta «calculada como suma de filas del balance» sin que nada falle. *Arreglo:* clasificar
por las constantes de `derive` (o un diccionario `how → nota`) y que lo desconocido lance error, más una prueba que
recorra los cuatro `_*_HOW`. Dos detalles de coherencia: la `Interfaces` de la Task 3 (l. 738) dice «las tareas 4 y 7
leen estas notas», pero la Task 4 declara que `DERIVED_IDENTITY` «no interviene» (l. 1130); y la prueba
`test_a_derived_note_is_not_an_assumed_zero` solo compara constantes con un prefijo (pasa aunque `from_fact` no hiciera
nada; la que de verdad lo fija es `test_a_derived_debt_component_is_not_a_judgement…` de `test_blocks.py`).

**M6. Task 4: un almacén descargado antes del cambio sigue sin la comprobación de base y nada se lo dice al usuario.**
*Plan:* decisión 2 (l. 1123). *Código:* `src/valor/cli.py:115-123` (la guarda `stale_data` compara solo
`chart.version` y `mapping.version`; `component_concepts` es una clave nueva de `detail` sin subir ninguna). *Caso:*
Apple descargada con el Plan 2 y `valor latest` con el código nuevo: dos derivados «antiguos» coinciden, el
`gross_profit` LTM derivado de un `revenue` que cambió de concepto sale `✓`, que es justo el escenario de m1 del arrastre.
El plan lo asume («una base sin volver a bajar no se rompe») pero no lo cuenta al lector. *Arreglo:* decirlo en la
Task 4 y en el README (Task 16): «tras actualizar, `valor fetch` de nuevo»; o, si se quiere una barrera, subir la versión
del mapeo (cuesta regenerar la caché dorada) o añadir una versión de derivación a la guarda `stale_data`.

**M7. Task 7: la prueba de la cobertura de intereses no tiene fila de mutación, y la prueba dorada de Apple es en parte circular.**
*Plan:* l. 2090 (`test_the_interest_cover_of_every_year…`) y las seis filas `p3-7` (l. 2200-2260). *Comprobado a mano:*
quitando la fila de `summary_figures` (`report.py:214`) o la de `metrics_solidity` (`report.py:335`) la prueba muere, así
que protege lo que dice; el repo pide ver morir cada puerta, y aquí solo lo he visto yo. En
`test_apple_ltm_ratios_are_the_hand_calculation…` el VE se lee de la propia tabla (`ev = number(re.search(…))`) y solo se
exige `ev > cap`, de modo que la rentabilidad FCF queda comprobada contra el VE que el motor imprime, no contra uno
calculado a mano. *Arreglo:* añadir dos filas `p3-7` (una por cada fila de cobertura) y, si se quiere, fijar el VE de
Apple con las cifras del 10-Q como se hace con la capitalización.

**M8. Task 7: dos tablas distintas imprimen filas con el mismo nombre y cifras distintas.**
*Plan:* `LATEST_MARKET_ROWS` (l. 2216-2222) frente a `market_table`. *Comprobado en la salida de Apple:* `market`:
«VE ajustado (M) | 3.692.505,0»; `latest_market`: «VE ajustado (M) | 3.670.490,0»; igual con «VE con arrendamientos (M)». Solo
se distinguen por el título de la tabla y la línea «Balance del 2026-06-27…». La spec pide las dos variantes «both
labelled» (l. 555-556). *Arreglo:* «VE ajustado, balance intermedio (M)» y «VE con arrendamientos, balance intermedio (M)»
(cambia los bytes fijados de `LTM_MARKET_PIN`, que es de esta tarea). Nota relacionada: en Apple los dos VE coinciden
porque el 10-Q no etiqueta arrendamientos y salen tratados como 0 (`J`, con su nota); es honesto, pero el lector verá dos
filas iguales.

**M9. Dos números de línea de la spec están desfasados.**
*Plan:* Task 7 intro (l. 1851, «líneas 548-549 y 545-546») y Task 8 intro (l. 2359, «líneas 833-838»). *Spec:* los
ratios LTM están en 555-556 (548-549 es el balance intermedio, 545-546 no trata ratios) y «Tables are never split» en
839-846 (833-838 es el final de la viñeta del resumen). El texto citado es correcto; solo la numeración. *Arreglo:*
555-556 y 839-846.

**M10. Punteros del libro del Plan 2 que no están en `carry-over.md` y que el plan ni recoge ni deja fuera de forma explícita.**
*Libro:* `.superpowers/archive/2026-10-21-value-analyst-plan2-metrics/progress.md` l. 262 (M6: «Plan 3 decides whether Graham
earnings/dividends show their series»), l. 262 (la skill/`check-note` debe leer `latest_note`), l. 301 (la nota
`leases_inside_debt` tiene dos significados). `latest_note` sí se emite en `report-tables` (Task 9, l. 3892-3899), pero
nada lo traslada a la nota; las otras dos no aparecen en el plan. No son parte de los siete, así que no es un fallo del
plan sino un cabo suelto. *Arreglo:* una fila cada una en «Lo que este plan deja fuera» (quién las recoge: Plan 4).

**M11. Task 1: el clasificador cuenta como «aserción» cualquier `AssertionError`, venga de la prueba o del código.**
*Plan:* `failure_kind` (l. 293-309). *Código:* `src/valor/metrics/capex.py:100`, `periods.py:65`, `pipeline.py:165,273`,
`overrides.py:107` (cinco `assert` de estrechado de tipos) y las guardas de red de las pruebas
(`raise AssertionError("… touched the network")`). *Caso:* un mutante que haga saltar uno de esos `assert` de producción
se etiqueta `(assertion)` y parece una muerte limpia. Con cinco `assert` que no se pueden disparar sin romper antes
`calc`, el riesgo es mínimo; basta decirlo en la docstring («una aserción del código también cuenta»). Sin cambio de
código.

## Cosas que miré y están bien (para que nadie las vuelva a mirar)

- Todas las firmas y nombres del código real que citan las Tasks 1-8 existen tal como se dicen (`from_fact`, `Val`,
  `Grid.v`/`_absent`/`years`, `_null_from`, `blocks._judged`, `financial_debt`, `graham._long_term_debt`,
  `latest._balance`/`_basis_difference`/`_piece`, `derive._build`, `report._price_line`/`_balance_lines`/`table`/`figure`,
  `STATEMENTS`, `Notes`, `windows.trim_history`, `redact.redact(text, secrets, tokens=())`).
- Cobertura de la spec de mi parte: nota de derivado (541-542), LTM y balance intermedio (544-556), tablas que no se
  parten (839-846; el balance en activo / resto y el flujo en operación / inversión / financiación; `SECTION_ENDS` usa
  ids reales de `chart.toml`: `total_assets`, `sbc`, `cfi`, `cff`, `ebit`, `net_profit_attrib`). La partición real de
  Coca-Cola (balance 23+26 líneas de bloque, reexpresiones 55 filas en 2 partes) sale como dice el plan.
- Sin marcadores de posición en el tramo (`TBD`, «igual que la tarea N», pasos sin código): ninguno.
- Los cinco nombres de prueba del Review Focus existen donde el plan dice (Tasks 9, 12, 13, 14, 15).
- Ningún paso de las Tasks 1-8 deja la suite en rojo; ninguna fila de mutación se salta una prueba que la mate.
- Riesgos: no hay migración de base de datos (la Task 4 solo añade una clave de `detail`; ver M6 para el estado viejo);
  concurrencia: `mutate.py` usa un directorio temporal por fila; seguridad: ver M3 (el resto de la Task 2 resiste).
- Pasos de commit: identidad noreply correcta, sin `git push` ni PR, sin leer `~/.config/valor/config.toml`.
