# Revisión de la Task 5 (Plan 3): `filing_missing`

Rango revisado: `6731ae3..38d16bd` (un commit, rama `feat/plan3-t5`). Revisión sin tocar nada: `git status` limpio al acabar.

## Veredictos

- **Cumplimiento de la tarea: CUMPLE.** El diff es el del brief, línea a línea: `FILING_MISSING` en `model.py`; `Grid.v` y `_null_from` en `calc.py`; las 4 pruebas; las 4 filas `p3-5`. Ficheros tocados = ficheros del brief; nada sobra.
- **Calidad: CHANGES** (0 Critical, 2 Important, 3 Minor, 1 observación fuera del encargo). Ningún fallo de comportamiento: lo que cambia es que las pruebas no fijan dos de las tres decisiones de diseño del brief.

## Lo que he comprobado (y me lo creo)

- Suite completa del worktree con `VALOR_REQUIRE_GOLDEN=1`: **2414 passed**; `ruff check -q .` sin salida. (El informe del implementador habla de un primer pase con 69 fallos en `test_sec_client.py` por carga de la máquina; yo, con `PYTEST_DEBUG_TEMPROOT` propio, no los he visto.)
- `tools/mutate.py --task p3-5` (con `PYTHONPATH=<worktree>/src`): las 4 filas **KILLED**; `git status` limpio después.
- Los dorados de Apple, Coca-Cola, Micron y Walmart no tienen ningún `no_filing_for_year` dentro de sus años cubiertos, así que no cambia ningún byte de ninguna tabla fijada (coincide con que nadie los listara en el brief).
- Un año desplazado por colisión de etiquetas (`_displaced`) sigue saliendo `label_collision` en mitad de la serie: lo protege `test_a_year_displaced_by_a_label_collision_is_a_gap_of_its_own_not_a_short_history` (con `fact.reason` en vez de `found.reason` falla).
- Consumidores, contrastados en una copia de trabajo fuera del repo (base `6731ae3` frente a la cabeza), con una serie sintética de 12 años a la que le quito un informe:
  - **Graham**: solo cambian las cadenas de motivo (`no_figure:filing_missing:eps_diluted@2022`, `filing_missing:eps_diluted@2022` en PER y P/VC en lugar de `insufficient_history:...`). Veredictos, `covered` y la redacción `insufficient_history:12_of_20_years,no_figure_in:[2022]` no cambian: esa cuenta es de años naturales desde el primero y no mira el motivo.
  - **CAGR / crecimiento interanual / FCF**: los motivos pasan a `filing_missing:<cifra>@<año>`; un CAGR cuyo extremo inicial cae en el hueco lo nombra bien, y uno que solo lo cruza por en medio no se ve afectado.
  - **Estabilidad** (`stability`): ahora `filing_missing:revenue@2018` en lugar de `insufficient_history:revenue@2018`.
  - **Informe**: `PLAIN_ABSENCE` solo se aplica a las filas omitidas de las tablas de cuentas (hechos crudos, sin pasar por `Grid`), así que no se confunde; en las tablas de métricas el motivo va tal cual a la nota a pie, que es lo que pedía el brief.
  - **compare**: solo usa `first_year` y `years_with_data` (`len(g.years)`, sin el año hueco). No cambia.
- Cambio de números, no solo de motivo (esperado por la decisión 3, pero conviene que conste): con el hueco en 2018 sobre 2012-2023, `roce`/`roic`/`fcf` "last5" y las rentabilidades FCF "last5" **pasan de tener valor a ser `null` con `filing_missing:...@2018`**. Antes, el 2019 (que lee el balance de 2018) parecía historia corta, `trim_history` lo recortaba en silencio y la ventana "last5" se calculaba con 4 años (`years_used: [2020..2023]`). Ahora la ventana queda anulada. Es lo que dice el brief ("queda anulada nombrando el motivo propio") y es más coherente con "una ventana necesita todos sus años", pero ninguna prueba lo fija a nivel de `analyse` (ver M2).

## Hallazgos

### Important

**I1. La frontera de la decisión 2 (primer/último año cubierto) no está fijada: `<` frente a `<=` sobrevive. CONFIRMADO.**
`src/valor/calc.py:217`. Mutantes que dejan verde `tests/test_calc.py tests/test_windows.py test_growth test_analysis test_graham test_report` (296 passed en ambos casos):
- `self.years[0] <= year < self.years[-1]`
- `self.years[0] < year <= self.years[-1]`

Motivo: en las dos pruebas del brief, los años de los extremos con hueco (2019 y 2022 en la segunda) están *fuera* de `Grid.years`, porque la serie solo tiene la línea `revenue`; ninguna prueba tiene un año que esté en `Grid.years` (cubierto por otra línea) y a la vez tenga la línea en cuestión como `no_filing_for_year`. Ese caso no es raro: el primer año cubierto de una serie suele ser uno que solo aparece como comparativo de una 10-K posterior, con las líneas de resultados con valor y las del balance sin él. Con `<=`, `ppe_net@primer_año` pasaría a `filing_missing` y el ROIC del año siguiente diría "falta un informe" cuando lo que hay es historia corta, justo la confusión inversa a la que se arregla. Las filas `p3-5` del brief solo cubren `years[-1] + 1` y quitar la condición entera, no esta frontera.
Propuesta: una prueba con dos líneas (la segunda da cobertura al año de la frontera) que afirme `no_filing_for_year` en el primer y último año cubiertos y `filing_missing` en uno intermedio, más dos filas de `mutations.toml` (`<` a `<=` en cada extremo). Comprobado que dos pruebas así matan ambos mutantes (copia temporal, fuera del repo):
```python
nf = C(None, reason=NO_FILING_FOR_YEAR)
lines = {"revenue": {2019: nf, 2020: nf, 2021: 12, 2022: nf},
         "ebit": {2019: 1, 2020: 2, 2021: 3, 2022: 4}}
g = Grid(facts_of(lines, years=[2019, 2020, 2021, 2022]))
assert g.v("revenue", 2019).reason == NO_FILING_FOR_YEAR      # primer año cubierto
assert g.v("revenue", 2020).reason == "filing_missing"        # en medio
assert g.v("revenue", 2022).reason == NO_FILING_FOR_YEAR      # último año cubierto
```

**I2. La decisión 3 (`trim_history` no recorta `filing_missing`) no está fijada. CONFIRMADO.**
`src/valor/metrics/windows.py:27`. Mutante: `_is_history` acepta también `filing_missing` (`reason.startswith((INSUFFICIENT_HISTORY, "filing_missing"))`) → 359 passed en `test_calc/test_windows/test_growth/test_analysis/test_graham/test_report/test_returns/test_capex`.
Motivo: en `growth_pairs()` el hueco (2021, que afecta al 2022) viene *después* de un 2020 con valor, así que `trim_history`, que solo mira el principio de la serie, nunca llega a evaluarlo. La decisión 3 solo se ejerce cuando el año afectado por el hueco queda el primero tras recortar la historia corta, y ese caso es justo el que provocaba el engaño (el 2019 de arriba pasaba por historia corta y la ventana se encogía en silencio).
Propuesta: añadir a `tests/test_windows.py` una serie con el hueco justo detrás del primer año con historia corta (revenue 2018 sin informe, 2019 con, 2020 sin, 2021-2023 con): `pairs[1].reason == "filing_missing:revenue@2020"` y `mean_over(...).reason == "filing_missing:revenue@2020"`; y una fila de mutación sobre `_is_history`. Verificado que esa prueba falla con el mutante y pasa sin él.

### Minor

**M1. Sobrevive quitar la guarda `self.years and`. CONFIRMADO (defensivo).** `calc.py:217`. Sin ella, `Grid.v` sobre una rejilla cuyos hechos son todos `no_filing_for_year` lanza `IndexError`; hoy nadie llega ahí (`analyse`, `graham` y `latest` comprueban `g.years` antes), pero ninguna prueba lo ejerce. Una aserción de una línea (`Grid` sin años cubiertos: `v(...)` devuelve `no_filing_for_year`) lo cierra; igual que `_absent`, que sí contempla `first_year is None`.

**M2. Ninguna prueba mira el motivo que llega a `analyse` ni a la nota a pie. PLAUSIBLE → observado en copia temporal.** El brief justifica la tarea por "es el que acaba en la nota a pie de la tabla", pero las pruebas se quedan en `Grid`/`calc`/`windows`. Observado además que hay dos vocabularios para el mismo hueco: las ventanas de FCF pasan por `normalised`, cuyo `_window` mira antes los huecos del conjunto de años y devuelve `non_contiguous_years:fcf_full(2018)` cuando el hueco está *dentro* de la ventana, y `filing_missing:ppe_net@2018` cuando está justo antes. Las dos son ciertas y nombran el hueco, no es un error; pero la frase del brief "una ventana con un hueco así queda anulada nombrando el motivo propio" solo se cumple para `mean_over`/`mean_meaningful` llamadas directamente. Sugerencia (no bloquea): una prueba en `tests/test_analysis.py` con un informe quitado que fije `averages.roic.last5.reason` y `normalised_fcf.fcf.last5.reason`, y que deje por escrito el cambio "valor → null" descrito arriba.

**M3. El año hueco sigue llamándose `no_filing_for_year` en las tablas de cuentas. CONFIRMADO por lectura (`cli._accounts` usa el hecho almacenado).** Por la decisión 1 es intencionado, y es una afirmación cierta; solo que la misma columna se llama de una forma en la tabla de cuentas y de otra en las métricas. Si se quiere uniformar, el sitio sería `report.py` (`PLAIN_ABSENCE`/columnas de cuentas), no `Grid`. No lo pido.

### Fuera del encargo (ya existía, no lo introduce esta tarea)

**O1. `growth.falling_years` compara a través del hueco. CONFIRMADO.** `src/valor/metrics/growth.py:57-68`. Se construye con `Grid.years`, que excluye el año sin informe, así que `zip(values, values[1:])` compara 2017 con 2019 como si fueran años seguidos. Con revenue 2016=100, 2017=100, (2018 sin informe), 2019=90, 2020=95 devuelve `1` con `years_used: [2017, 2019, 2020]` y sin ningún aviso del hueco; lo mismo con la rejilla de `analyse` (cuenta `0` con `years_used` que salta de 2017 a 2019). Idéntico antes y después de la Task 5. Puede merecer su propia tarea: o anular el conteo con `filing_missing` o contar solo pares de años consecutivos.

## Descartado tras intentar refutarlo

- "Un 10-K/A o un cambio de ejercicio parecen un hueco": `build_year_labels` solo da etiqueta propia a las originales; un año con solo enmienda tiene valores (salen de los hechos de la enmienda) y, si le faltan líneas, esas salen `filing_missing` en mitad de la serie, que es cierto (no hay informe original). Los periodos de transición no son de duración anual y no crean año. Una colisión de etiquetas deja el año como `label_collision` (ver arriba). Sin fallo.
- "Dos huecos / huecos consecutivos": cada año es independiente en `Grid.v`; nada depende del número de huecos. Sin fallo (no hay prueba, pero la lógica es la misma).
- "`Grid.opt` convierte el hueco en un cero": no, `opt` solo convierte `not_tagged`; un año hueco con hecho almacenado sale `filing_missing` (nulo). El caso de un año hueco sin ningún hecho almacenado saldría `not_tagged` (viene de `_absent`, ya existía), pero el normalizador genera siempre hechos para todos los años de la ventana, así que no se da.
- `status=found.status` en la hoja: equivalente a `Status.MISSING` (el mutante sobrevive, pero es equivalente, no hueco de prueba).

## Resumen

| Gravedad | Nº |
|---|---|
| Critical | 0 |
| Important | 2 (I1, I2) |
| Minor | 3 (M1, M2, M3) |
| Fuera del encargo | 1 (O1) |

---

# Re-review round 1 (`38d16bd..72faade`)

Revisión acotada de la ronda de arreglos 1. Sin tocar nada: `git status` limpio al acabar; las copias de prueba están fuera del repo.

## Veredictos

- **Cumplimiento: CUMPLE.** Los cinco puntos pedidos (I1, I2, M1, M2 y el arreglo de `falling_years`) están hechos, con prueba y fila de mutación cada uno, y no se ha tocado nada más de `src/` (el único cambio de código de producción es `growth.py`, una línea).
- **Calidad: APPROVED.** 0 Critical, 0 Important, 1 Minor nuevo (M4, sin consecuencias hoy). Los hallazgos de la ronda anterior quedan así: I1, I2, M1, M2 y O1 cerrados; M3 se mantiene tal cual por la decisión 1 del brief.

## Comprobaciones

- Suite completa del worktree con `VALOR_REQUIRE_GOLDEN=1`: **2419 passed** (coincide con el informe del implementador); `ruff check -q .` sin salida.
- `tools/mutate.py --task p3-5` (`PYTHONPATH=<worktree>/src`): **9/9 KILLED**, ninguna SURVIVED ni BROKEN.
- `python3 /tmp/claude-1000/anchors.py 72faade`: 765 filas, **3 malas, las tres conocidas** (`blocks.py` p-7, `latest.py` p-18, `report.py` I5). Las 5 filas nuevas de `p3-5` tienen su texto `old` exactamente una vez.
- **Salidas doradas idénticas byte a byte.** Además de que ningún fichero de `tests/golden` está en el diff y de que pasan todas las pruebas doradas, he calculado `analyse` + `metrics_tables` de Apple, Coca-Cola, Micron y Walmart (caché congelada, sin red) con `growth.py` de `38d16bd` y de `72faade`: los SHA-256 de la salida JSON y de las tablas coinciden en las cuatro; los conteos (`falling_revenue_years`/`falling_eps_years`: AAPL 2/2, KO 2/3, MU 3/3, WMT 0/4) tampoco cambian. Con años contiguos, `range(años[0]-1, años[-1]+1)` es la misma lista que `[años[0]-1, *años]`.

## Los arreglos, uno a uno

- **I1 (frontera del primer/último año cubierto): cerrado.** `test_the_first_and_last_covered_years_of_a_line_with_no_filing_are_a_short_history` da cobertura a los extremos con una segunda línea (`ebit`) y afirma `no_filing_for_year` en el primero y el último y `filing_missing` en uno intermedio. Los mutantes `<=` de cada extremo están en `mutations.toml` y salen KILLED.
- **I2 (`trim_history` no recorta `filing_missing`): cerrado.** `test_a_missing_filing_right_after_the_short_history_is_not_trimmed_away` pone el hueco justo detrás del año de historia corta (`pairs[0]` historia corta recortada, `pairs[1]` `filing_missing:revenue@2020` se queda y anula la media). La fila sobre `_is_history` sale KILLED.
- **M1 (guarda `self.years and`): cerrado.** `test_a_grid_with_no_covered_year_reads_every_year_as_a_short_history` + fila KILLED.
- **M2 (el motivo llega a `analyse` y a la nota): cerrado.** `test_a_missing_report_is_named_in_the_windows_the_counts_and_the_footnotes` fija `averages.roic.last5` (`filing_missing:total_equity@2018`, valor `None`), `normalised_fcf.fcf.last5` (`filing_missing:ppe_net@2018`), el conteo (`filing_missing:revenue@2018`) y que la tabla `metrics_returns` contiene `filing_missing:...` y no `insufficient_history:...`. Deja por escrito el cambio "valor a `null`" que avisé en la primera revisión.
- **O1 (`falling_years` a través del hueco): bien resuelto, y el criterio de anular es el correcto.** Razonado y comprobado en copia temporal (base `38d16bd` frente a cabeza):
  - Con años contiguos el resultado es idéntico. Con un hueco, antes daba un número (`2` con 2018 sin informe, comparando 2017 con 2019) y ahora da `None` con `filing_missing:revenue@2018` y `years_used: []`; con hueco justo tras el primer año, con dos huecos seguidos o separados, nombra el primer año hueco del rango (`filing_missing:revenue@2016`). Un primer año de "historia corta" con línea sin informe sigue recortándose (`years_used` desde 2017).
  - Anular frente a "comparar solo pares consecutivos": anular es lo coherente. El docstring dice "Needs every comparison"; `stability`, `mean_over`, `mean_meaningful` y `normalised` anulan ante cualquier hueco; la spec (línea 389) pide "never computed on fewer years without saying so"; y un conteo sobre menos pares saldría con marca ✓ y subestimaría las caídas justo en los dos pares que no se pueden mirar (2017→2018 y 2018→2019), que es lo que lee la categoría Lynch. El coste, que un solo informe ausente en cualquier punto de los años almacenados anula el conteo de toda la vida de la empresa, es el mismo que ya tienen `stability` y `averages.full`; no es una regresión ni un engaño. Si algún día se quiere un conteo "de los últimos N años", es una función aparte.
  - Consumidores: `falling_years` solo se llama desde `analysis.analyse` (`counts`); ni el informe (`report.py`), ni `compare`, ni `graham`, ni la CLI leen `counts`. Ninguno dice nada engañoso: el JSON dice `status: missing`, `filing_missing:<línea>@<año>`, `years_used: []`. Graham sigue sin cambios respecto a la primera revisión (solo cambian cadenas de motivo).
  - Mutantes extra sobre la línea nueva (copia temporal, `test_growth` + `test_analysis`): quitar el último año del rango, empezar en `años[0]` y quitar `trim_history` salen KILLED. Empezar en `años[0]-2` sobrevive, pero es equivalente para el único llamador (con `años` = todos los almacenados, los dos primeros años son historia corta y se recortan).

## Hallazgo nuevo

### Minor

**M4. `falling_years` ignora los huecos de su argumento `years`. CONFIRMADO en copia temporal; sin llamador afectado hoy.** `src/valor/metrics/growth.py:59`. Ahora recorre todos los años naturales entre `años[0]-1` y `años[-1]`, así que si alguien pasa una lista no contigua (`[2016, 2018, 2020]`) el conteo incluye 2017 y 2019 (con una serie sin huecos, da `2` en vez del `1` anterior y `years_used` lista años que no se pidieron). El único llamador pasa `Grid.years` completo, donde la diferencia solo aparece en el hueco, que es lo que se quiere. Propuesta (no bloquea): decirlo en el docstring ("walks every calendar year from the year before the first of ``years`` to the last") o rechazar `years` no contiguo.

## Resumen de la ronda

| Gravedad | Nº |
|---|---|
| Critical | 0 |
| Important | 0 |
| Minor | 1 (M4) |
