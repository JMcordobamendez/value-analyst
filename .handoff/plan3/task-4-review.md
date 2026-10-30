# Revisión de la Task 4 (plan 3): la base del LTM en las líneas derivadas

Rama `feat/plan3-t4`, `6731ae3..db0f28b` (un commit, 5 ficheros, +112). Revisor independiente, sin haber visto cómo se hizo.

## Veredictos

- **Cumplimiento (contra el brief): CUMPLE.**
- **Calidad: APPROVED** (0 Critical, 0 Important, 3 Minor, 1 observación de diseño ya decidida por el brief).

## Qué se ha comprobado y cómo

1. **El diff es el del brief, literal.** `derive.py` (+2), `latest.py` (+10), las 6 pruebas, las 4 filas de `mutations.toml`: coinciden con el texto del brief carácter a carácter y no hay ficheros de más ni de menos (los 5 de «Files»).
2. **Las pruebas fallan sin la función (CONFIRMADO).** Copia temporal con `derive.py` y `latest.py` de `6731ae3` y las pruebas nuevas: `4 failed, 144 passed`, exactamente lo que predice el brief (`KeyError: 'component_concepts'` y tres `AssertionError`). Las dos que pasan sin la función (`..._on_one_basis_in_all_three_pieces...` y `two_derived_lines_recorded_before...still_agree`) son controles positivos legítimos: fijan que no se rechaza de más y que un almacén antiguo no se rompe.
3. **Suite completa (CONFIRMADO).** `VALOR_REQUIRE_GOLDEN=1 pytest` en el worktree, con el `pyproject.toml` del worktree (comprobado que importa `valor` desde `.worktrees/plan3-t4/src`, no desde el editable del repo principal): 2416 pasan, 0 fallan, 0 saltadas. `ruff check -q .`: sin salida. Sin fallos masivos en esta corrida (el 60F/63E del informe del implementador es la interferencia de `basetemp` ya diagnosticada en `progress.md`; no se reprodujo).
4. **Salidas doradas (CONFIRMADO).** Volcado de `accounts`, `gaps`, `metrics`, `latest` y `graham` de AAPL, KO, WMT y MU sobre la caché congelada, con el `src` de la base y con el de la cabeza, y comparación byte a byte: `gaps`, `metrics`, `latest` y `graham` son **idénticos**; `accounts` (AAPL, KO, WMT) difiere solo en que cada celda derivada lleva la clave nueva `detail.component_concepts` (quitada esa clave, el JSON es igual a la base). Ninguna cifra cambia. El LTM de `gross_profit` de Walmart (178.283, derivado) sigue saliendo con ✓: el dato real tiene el mismo concepto de ingresos en el año, el acumulado y el acumulado previo.
5. **El dato llega hasta el almacén (CONFIRMADO).** En el almacén de Walmart tras `fetch`, los 10 `gross_profit` anuales y los 6 interinos derivados llevan `component_concepts` con `revenue` y `cost_of_sales`; 0 derivados sin registrar en AAPL, KO, WMT, MU. Solo `derive._build` crea hechos con `detail["derived"]`, así que «todo hecho derivado» del brief se cumple.
6. **Mutaciones del brief (CONFIRMADO).** `tools/mutate.py --task p3-4` (sobre una copia en el scratchpad, `PYTHONPATH=<copia>/src`; el worktree sigue con `git status` limpio): 4 KILLED, 0 SURVIVED, 0 BROKEN. Nota de integración: el `mutate.py` de esta rama (`6731ae3`) aún no tiene la clasificación «by assertion / by error» de la Task 1, así que no imprime `KILLED (error: …)` ni la línea `KILLS by assertion 2, by error 2`; el brief la da por hecha. No es un fallo de la Task 4, pero la comprobación del paso 5 del brief solo se puede cumplir tal cual tras integrar la Task 1.
7. **El hueco sale con motivo, no se imprime (CONFIRMADO).** `test_a_derived_line_is_refused_when_a_component_changed_concept_in_one_piece` exige `value is None` y el motivo exacto `ltm_basis_differs:component:revenue:us-gaap:Revenues!=us-gaap:SalesRevenueNet` (con la orientación anual/acumulado); la del trimestre derivado exige `value is None` y el prefijo `derived_basis_differs:component:revenue:`. Ambas rutas usan la misma función. El mutante que da la vuelta a la orientación del motivo muere.

## Hallazgos

Ninguno Critical ni Important. Intenté refutar cada uno antes de ponerlo.

### Minor

**m1. Prueba que falta: la orientación inversa de `components:not_recorded` (y esa rama en el trimestre derivado). CONFIRMADO por mutación.**
`tests/test_latest.py:1000` solo prueba «el anual está registrado y el acumulado actual no». Mutante de copia temporal: en `latest.py:135`, `if mine is None or theirs is None` por `if theirs is None` ⇒ las 148 pruebas pasan (SURVIVED). Con ese mutante, un anual sin registrar frente a un acumulado registrado (`mine is None`) llegaría a `mine.keys()` y reventaría con `AttributeError` en `valor latest` en vez de dar un hueco con motivo. El código del repo es correcto (`components:not_recorded` en ambas orientaciones, comprobado a mano); solo no hay prueba que lo fije. Tampoco hay prueba de `derived_basis_differs:components:not_recorded`. Corrección: una prueba parametrizada sobre `which piece is old` (anual, acumulado actual, acumulado previo) y una fila de mutación `theirs is None` solamente.

**m2. Prueba que falta: solo se varía el concepto de `revenue`; `cost_of_sales` nunca. CONFIRMADO por mutación.**
Mutante: `if mine.get(name) != theirs.get(name) and name != "cost_of_sales"` ⇒ 148 pasan (SURVIVED). La fila 4 de `mutations.toml` es el mismo mutante con `"revenue"`; el análogo con el otro componente sobrevive. Comprobado a mano que el código sí rechaza (`component:cost_of_sales:us-gaap:Cost!=us-gaap:Other`). Corrección: parametrizar la prueba del LTM sobre el componente que cambia (`revenue`, `cost_of_sales`) y añadir la fila gemela.

**m3. Los conjuntos de componentes distintos no se tratan como diferencia cuando el componente extra tiene concepto `None`; y esa parte del código no tiene ninguna prueba. CONFIRMADO el comportamiento; el impacto es PLAUSIBLE y hoy no alcanzable.**
`_basis_difference({'revenue': R, 'cost_of_sales': C, 'x': None}, {'revenue': R, 'cost_of_sales': C})` devuelve `None` (coinciden), porque el bucle compara con `.get` y `None == None`; la última línea `return None` del bucle solo se alcanza en ese caso. Mutantes que SOBREVIVEN: `sorted(mine.keys())` solo, `sorted(theirs.keys())` solo, sin `sorted`, y cambiar ese `return None` final por una cadena. Hoy no puede morder en un LTM: la única línea derivada de `FLOWS` es `gross_profit` y siempre tiene los mismos dos componentes. Sí podría con las derivadas de balance si una tarea futura las compara (en Walmart `total_liabilities` gana `temporary_equity` desde el FY2022, y `st_debt` cambia de componentes según qué etiquete el emisor). Corrección: comparar también `mine.keys() != theirs.keys()` y devolver `components:<lista>` (o usar `name in mine`), y una prueba directa de `_basis_difference` con conjuntos distintos.

### Observación (decisión del brief, no hallazgo)

**O1. Un almacén antiguo no se comprueba y no lo dice.** Dos derivados antiguos «coinciden» (decisión 2 del brief, a propósito: no romper una base sin volver a bajar). Consecuencia: en un almacén bajado antes de este cambio, el escenario original (el revenue del acumulado cambia de concepto, `gross_profit[ltm]` sale 180) sigue imprimiéndose hasta el siguiente `valor fetch`, y `valor latest` no avisa. Está documentado en el brief y en el README previsto de la Task 16 (la frase está en el plan, línea 10573). Mejora opcional, no bloqueante: un `warnings` de `latest` cuando un derivado de las `FLOWS` no lleva `component_concepts`.

## Lo que se miró y no es un fallo

- **Mezcla de bases que aún pasa.** No encuentro una entrada realista que pase con componentes de conceptos distintos: derivado frente a leído directamente (concepto `None` frente a `us-gaap:...`) ya lo rechazaba la comprobación previa; derivado frente a derivado se compara por componentes; un hecho sin concepto ni componentes (a mano) frente a un derivado da `components:not_recorded`, que es un rechazo correcto con un motivo algo impreciso. Lo que la comprobación **no** cubre, y no pretendía cubrir: componentes tomados de filings distintos dentro de un mismo derivado (`detail.documents` con más de uno; existe hoy en `total_liabilities`/`st_debt` de Walmart y Coca-Cola, no en los flujos de ninguna de las cuatro empresas), reexpresado frente a original y calendarios fiscales distintos. Los dos últimos los cubren `basis_break`/`follows`/`period_start`, ya existentes; el primero queda fuera del alcance del carry-over.
- **`(a.detail or {})`.** Parece código muerto, pero no lo es: los `Fact` anuales de `metric_support.facts_of` llevan `detail=None` (quitar el guardián de `a` rompe 83 pruebas). El comentario del código es cierto.
- **Estilo y encaje.** Nombres y mensajes siguen el patrón de `concept:`/`unit:`; comentarios en inglés; `ruff` limpio. Único fleco: el docstring del módulo `derive.py` («all recorded on the figure (`detail.derived` and `detail.components`)») no nombra `detail.component_concepts`.

## Ficheros

- `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t4/src/valor/derive.py` (línea 97)
- `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t4/src/valor/latest.py` (líneas 125-140)
- `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t4/tests/test_latest.py` (desde la línea 951)
- `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t4/tests/test_derive.py` (línea 549)
- `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t4/tools/mutations.toml` (filas `p3-4`)
