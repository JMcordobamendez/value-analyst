# value-analyst — Plan 2: métricas, cotización, divisas, Graham, comparación y tablas del informe (vía SEC)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Convertir las cifras que el Plan 1 guarda (diez años por empresa SEC y los hechos `interim`) en lo que el análisis enseña, todo determinista y sin red al leer: las métricas de la spec año a año (rentabilidades, flujo de caja con el capex de mantenimiento de Greenwald, solidez, crecimiento, por acción), la cotización y los tipos del BCE, los valores de empresa y los rendimientos del FCF, los siete criterios defensivos de Graham, `valor latest` (trimestre, acumulado y doce últimos meses, nunca anualizados), `valor compare` en euros y `valor report-tables` (las tablas del informe en Markdown byte a byte reproducible). Cierra además lo que la hoja de ruta del Plan 1 le encargó: el registro de cambios de base de US GAAP (ASC 842), las reglas de suma de la deuda, la lista final de líneas del plan de cuentas (89 líneas, versión `2026.3`) con su tabla de comprobaciones, la empresa cíclica de la SEC (Micron) y una tercera empresa dorada (Walmart) que obliga a corregir lo que el dato real demuestra mal.

**Architecture:** Sobre el paquete `valor` del Plan 1, módulos pequeños y puros. `derive` (identidades contables aplicadas **después** de comprobar la integridad), `cover` y `basis` (estado presente de la empresa: recuento de acciones, último informe anual, cambios de base), `quote` y `fx` (los únicos que traen datos de mercado, con órdenes de escritura propias: `valor quote`, `valor fx`), `calc` (`Val` y `Grid`: el número, su estado, sus banderas, su motivo y las cifras de las que sale; un nulo se propaga nombrando la entrada) y `metrics/` (`blocks`, `returns`, `capex`, `windows`, `ratios`, `growth`, `market`, `eur`, `graham`). Encima, `analysis` (todas las métricas de una empresa), `latest`, `compare` y `report`, y en `cli` las órdenes `metrics`, `graham`, `latest`, `compare` y `report-tables`, que **solo leen el almacén**. El plan se cierra con pruebas doradas sobre datos reales congelados de cuatro empresas (Apple, Coca-Cola, Walmart y Micron), con los cálculos a mano a partir de cifras impresas en los informes.

**Tech Stack:** el del Plan 1 (Python >= 3.11, `httpx`, `lxml`, SQLite, `pytest`, `ruff`). Ninguna dependencia nueva.

**Spec:** `docs/superpowers/specs/2026-10-21-value-analyst-design.md` (commit `fdf3317`). **Base:** `main` en `56af191`, con el Plan 1 fusionado (1149 pruebas con `VALOR_REQUIRE_GOLDEN=1`). Este plan parte de ese código y no edita el texto del Plan 1 (`docs/superpowers/plans/2026-10-21-value-analyst-phase1.md`); donde ese texto queda desfasado lo dice la sección «Estado tras el Plan 1».

> **Revalidado el 2026-10-22 contra el Plan 1 fusionado.** Cuatro auditorías independientes (tareas 1 a 4C, 5 a 9, 10A a 14B y 15 a 20) leyeron cada paso contra el código real (`src/`, `tests/`, `README.md`, `tools/`) y este texto recoge todos sus hallazgos: anclas de los pasos «sustituye … por …» y de `tools/mutations.toml`, orden de importaciones de `ruff`, `marks.py` (que **existe** en el Plan 1 y la Task 6 amplía), `config.py`, `integrity.py`, `cli.py`, `pipeline.py` y las celdas doradas que dependen de lo que el Plan 1 produce de verdad. Lo que sigue **sin demostrarse** y el implementador debe tener presente: (1) los recuentos de cada `Esperado: N passed` salen de sumar (véase «Cómo se cuentan las pruebas»), no de ejecutar el plan entero; (2) las cifras doradas de Walmart y Micron son **provisionales** hasta que el controlador congele sus datos y las relea en el informe (véase «Pasos solo del controlador»); (3) el código nuevo de las tareas 1 a 9 y 15 a 20 se ejecutó en las auditorías solo en parte. Si un ancla no coincide con el fichero, **manda el fichero**: se corrige el ancla y se anota, no se fuerza el cambio.

**Cómo se ha comprobado este plan.** La primera redacción se ejecutó **tal como estaba escrita**, tarea por tarea, sobre el código que dejaba el Plan 1 reconstruido a partir de su propio texto (314 a 710 pruebas) y `ruff` limpio. La revisión de 2026-10-21 cambió después, sin reejecutarlas, las tareas 4 (ahora 4A, 4B y 4C), 5, 6, 9, 10 (ahora 10A y 10B), 14, 15, 17, 19 y 20. La revalidación de 2026-10-22 sí aplicó el texto sobre una copia del Plan 1 fusionado: cada auditor aplicó sus tareas (las anteriores ya reparadas), corrió las pruebas que cada tarea nombra y la herramienta de mutaciones sobre las filas de su rango (todas murieron salvo las que añadió como superviviente y este texto ya incluye), y capturó contra el almacén dorado de Apple y Coca-Cola el efecto de las marcas, de `shadowed` y de `history`. Después de esa revalidación se reescribieron, sin reejecutar, los fragmentos que los hallazgos tocaban (marcas Q y M en `marks.py`, propagación de G, S y N, validación de las divisas, líneas de Coca-Cola de 2017 y 2018, pasos solo del controlador). El total de **174 mutaciones** de `tools/mutations.toml` y los recuentos de la suite salen de sumar las entradas del texto. Los números de las pruebas doradas se calcularon a mano desde las cifras impresas de los informes, no desde el motor.

**Cómo se cuentan las pruebas.** La base es **1149**: `VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest` sobre `main` (`56af191`) con el extra `[spikes]` instalado y sin ningún fallo. Cada `Esperado: N passed` es la base más las pruebas que añaden las tareas hasta esa, **acumulado**: cada `def test_` nuevo suma 1, cada fila de `parametrize` suma 1, y lo que un paso «sustituye» (una prueba existente que cambia) suma 0. Quien ejecute un paso y obtenga otra cifra no la da por buena ni toca el código para que coincida: cuenta las pruebas recogidas antes y después de la tarea con `VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest --collect-only -q | tail -1`, anota la diferencia en su informe y, si falta o sobra una prueba, lo dice. Las pasadas de fallo (`N failed, M passed`) cuentan solo los ficheros que el paso nombra.

**Pasos solo del controlador.** Los pasos marcados `CONTROLLER-ONLY` (Tasks 2, 4B, 5, 16, 17, 18 y 19: capturar las respuestas reales de cotizaciones y tipos con `tools/capture_quotes.py`, los datos congelados de Walmart y Micron con `tools/capture_golden.py`, y releer cada cifra con `tools/verify_golden_sources.py`) necesitan la red y el User-Agent de la SEC de Josemi. El implementador **no los ejecuta, no usa la red y no abre `~/.config/valor/config.toml`**: se detiene en ellos y devuelve `NEEDS_CONTROLLER`; el controlador los hace y reanuda. Las cifras de Walmart y Micron (y las líneas de Coca-Cola de 2017 y 2018 de la Task 2) son **provisionales** hasta que el controlador las relee en el informe: si una difiere, se corrige la celda o el valor a mano de la prueba, nunca el motor.

## Prerrequisitos (los pone una persona, no el plan)

1. **Plan 1 ejecutado y fusionado**, con las decisiones `0001` (cotizaciones) y `0002` (filings.xbrl.org) escritas. Este plan **no** necesita el resultado de los otros dos spikes.
2. **User-Agent de la SEC** como en el Plan 1 (`sec_user_agent` en `~/.config/valor/config.toml` o `VALOR_SEC_USER_AGENT`), y **red**, solo para el **controlador**, en los pasos `CONTROLLER-ONLY` de las tareas 2, 4B, 5, 16, 17, 18 y 19: capturar las respuestas de cotizaciones y tipos (`tools/capture_quotes.py`), los datos congelados de Walmart y Micron (`tools/capture_golden.py`) y releer cada cifra dorada en su informe (`tools/verify_golden_sources.py`). Las pruebas **nunca** usan la red; solo las dos herramientas, y solo las lanza el controlador.
3. **Clave gratuita de Alpha Vantage** (`VALOR_ALPHAVANTAGE_KEY` o `alpha_vantage_key` en `~/.config/valor/config.toml`): **no hace falta para ejecutar el plan** (las pruebas usan respuestas congeladas, y `tools/capture_quotes.py` funciona con la clave de demostración, que solo vale para IBM). Sí hace falta para tener cotizaciones en vivo. **Josemi decidió el 2026-10-21 aceptar una sola fuente (Alpha Vantage) con confirmación a mano, siempre que la cotización sea correcta** (cierre de la última sesión completada con su fecha, confirmado contra una fuente independiente como Google Finance o su bróker, sin eco de la cifra de Alpha Vantage), sin vínculo de ninguna fuente con un asesor, un banco o un bróker suyo, y para uso personal: véase la decisión 1. Sin clave, `valor quote` lo dice y las métricas con precio salen `missing:price(quote_not_stored)` con su motivo. Quien ponga la clave no la imprime ni la pega en el chat.

## Global Constraints

Todas las tareas las cumplen implícitamente; las del Plan 1 siguen vigentes (procedencia en cada cifra, `Decimal` siempre, nada rellena un hueco con una estimación, modo `offline`, pruebas sin red, JSON por stdout con códigos de salida 0, 1, 2 y 3, una `override` sin aprobación y visible, commits con la dirección noreply de GitHub y los trailers del encargo, nunca `git push` ni abrir PR). Este plan añade:

- **Las lecturas no tocan la red.** `metrics`, `graham`, `latest`, `compare` y `report-tables` solo leen el almacén. Los datos de mercado entran por dos órdenes de escritura, `valor quote` y `valor fx`; el modo `offline` (`VALOR_OFFLINE=1`) no pide cotizaciones (guarda una fila `unavailable` con el motivo `offline`).
- **Una cifra sale o es un hueco con su motivo, nunca un cero silencioso.** Una métrica con una entrada nula es nula y nombra la entrada que falta; un denominador ≤ 0 da `not_meaningful`; la marca de una métrica es la más débil de sus entradas. Un cero asumido (línea que el emisor no etiqueta y la spec manda tratar como 0) lleva la nota `assumed_zero:<línea>@<año>` y la marca J cuando afecta a una cifra de cabecera.
- **Marcas, en este orden: `✓ ✓! Q E J R G S N M —`.** `✓` oficial, `✓!` oficial pero su estado falla una identidad, `Q` dato de mercado (cotización, tipo de cambio o algo calculado con ellos; `Q!` si además su estado falla una identidad), `E` estimación (solo el capex de mantenimiento y lo que se calcula con él), `J` juicio, `R` cifra reexpresada (la corrige el último informe; el valor original va en la tabla `restatements`), `G`, `S` y `N` las del Plan 1 (puerta de identidad sin comprobar, base original desconocida, cifra que el último informe que presenta su año ya no trae), `M` media que cruza un cambio de base contable (la letra es **M**, no B; la produce `Grid.average`) y `—` sin valor. La `Q` es la cadena `"market"` dentro de las banderas de una cifra calculada, **no** un valor nuevo de `Flag`; `G` y `S` viajan como las pseudo-banderas `"gate_unchecked"` y `"basis_unknown"` que `caveats(fact)` saca del `detail` del hecho. **Una métrica lleva la unión de las marcas de todas las cifras de las que sale** (también `G`, `S` y `N`), y una cifra derivada que hereda `N` lleva en su `detail` la evidencia (`latest_presentation`, `filed`) que `valor gaps` lee.
- **Una cifra derivada nunca cuenta como identidad superada**, ni en la serie anual (`derive` se ejecuta después de `check_integrity`) ni en un periodo intermedio (`latest` deja fuera las derivadas antes de comprobar).
- **Nada se anualiza.** El trimestre suelto es el declarado o la resta de dos acumulados de la misma base; el LTM es el último ejercicio más el acumulado menos el acumulado anterior, con los tres de la misma base y sin cambio de base contable de por medio; si no, `missing` con el motivo.
- **Importes en euros:** los flujos al tipo medio del ejercicio (solo si las filas del BCE cubren el periodo), los saldos al de cierre del balance, los de mercado al de la fecha del precio, y **los ratios nunca se convierten**.
- **Las tablas del informe son deterministas:** dos ejecuciones dan el mismo texto byte a byte, cada tabla va entre `<!-- valor-table:<nombre> -->` y `<!-- /valor-table:<nombre> -->`, los números van en formato español y cada cifra con su marca.
- **La clave de cotizaciones no sale de la memoria:** no se guarda en caché de disco, la configuración la oculta de `repr` y **ningún error, ni uno inesperado, la contiene**: `cli.main` la incluye en `secrets` junto al User-Agent de la SEC, de modo que `redact` la tapa en cualquier mensaje (Task 4C).
- **El valor de una cifra por acción que se mezcla con un precio** se niega (`per_share_refused:<motivo>`) si el recuento de acciones de la portada no es utilizable (`share_count_check` distinto de `ok`) (no hay otra defensa: un split posterior al último documento presentado, o de cociente menor que 1,4, no se ve y se declara en la Task 10).
- Los hallazgos del dato real son pruebas: cada corrección de este plan nace de una cifra impresa en un informe, y su prueba la nombra.

## Decisiones fuera de la spec (o que la precisan)

Cada tarea detalla las suyas en su cabecera; estas son las que cambian algo que el lector podría dar por hecho.

1. **Cotizaciones: Alpha Vantage, una sola fuente, y su cierre no vale hasta confirmarlo contra otra independiente (Task 4).** La decisión `0001` del Plan 1 excluyó Yahoo y Nasdaq (sus condiciones prohíben el acceso automatizado) y Twelve Data gratuito (solo pruebas): la única fuente permitida es Alpha Vantage con clave gratuita (25 peticiones al día), para EE. UU. en este plan. **Josemi decidió el 2026-10-21 aceptar una sola fuente con confirmación a mano, con estas condiciones, que el código y la documentación recogen:** (a) la cotización tiene que ser **correcta**: el precio es el **cierre de la última sesión completada**, con su fecha, de `TIME_SERIES_DAILY` (clave gratuita, `outputsize=compact`), nunca el `price` de `GLOBAL_QUOTE`, que durante la sesión es un cruce intradía; si el plan gratuito rechaza esa serie, se cae a `previous close` de `GLOBAL_QUOTE` con su fecha y se dice; (b) la confirmación es contra una **fuente independiente** (la ayuda de la orden nombra Google Finance o el bróker), con fecha y moneda, y **no puede ser un eco**: quien confirma teclea el cierre que él lee, el motor lo compara con el de Alpha Vantage (misma fecha y moneda, tolerancia del 1 %) y guarda lo que se tecleó; la ayuda no repite la cifra de Alpha Vantage; (c) ninguna fuente de datos ni de precios tiene vínculo con un asesor, un banco ni un bróker de Josemi, y el uso es personal: no se publica nada de lo que devuelve. **Incertidumbre declarada:** que `TIME_SERIES_DAILY` compacto sea gratuito y el texto de las negativas no se han podido comprobar con una clave gratuita real; el primer `valor quote` con la clave real lo zanja. Con una sola fuente, `decide` da cotización nula `single_source`, guarda el cierre sin comprobar en `detail.sources` y dice cómo confirmarlo (`valor quote <T> --price <cierre leído allí> --date D --currency USD --source <fuente>`, que queda como precio de Josemi). La regla de dos fuentes (1 % de tolerancia, GBX frente a GBP, ADR, discrepancia) está implementada y probada para cuando exista la segunda. La clave vive en `~/.config/valor/config.toml` como `alpha_vantage_key` (nivel superior) o en `VALOR_ALPHAVANTAGE_KEY`; nadie la imprime.
2. **Solo EE. UU. en este plan:** la moneda de Alpha Vantage no viene en la respuesta (se toma USD para un símbolo de 1 a 5 letras, anotado), y la unidad de Londres (¿peniques o libras?) y el símbolo de las clases (`BRK-B`) necesitan una comprobación en vivo con clave; un ticker fuera de esa forma da `symbol_not_mapped` y se usa `--price`. España, Francia y Países Bajos no tienen fuente: `quote: null`. Plan 5.
3. **`valor quote` y `valor fx` son órdenes de escritura aparte de `fetch`;** un fallo escribe una fila nula con el motivo y no salta al precio anterior. El «tipo actual» de la cotización es el del BCE de la fecha del precio (hasta 7 días antes), y una media solo existe si las filas cubren el periodo (Tasks 4 y 5).
4. **`derive.py`: cuatro identidades contables derivadas, después de comprobar la integridad: tres en la Task 1 (deuda corriente, pasivo total y beneficio neto) y la cuarta (beneficio bruto) en la Task 16, cuando Walmart la pide** (deuda corriente = papel comercial + vencimientos corrientes; pasivo total = total pasivo y patrimonio − patrimonio total − patrimonio temporal; beneficio neto = atribuible + minoritarios; beneficio bruto = ingresos − coste de ventas). Nunca sustituyen una cifra etiquetada, se niegan si un componente está en conflicto y quedan en `detail.derived`. Esto acota la decisión 3 del Plan 1 («sin derivaciones») a lo que no es una identidad (Tasks 1 y 16).
5. **El plan de cuentas pasa de 84 a 89 líneas y a la versión `2026.3`:** cuatro líneas de deuda a corto plazo (Task 1) y `cash_disposal_group` (Task 16). Todas las líneas se quedan: las de papel `display` son el material de la asignación de capital que lee la skill (Task 20).
6. **Estado presente de la empresa en `company.detail`** (`cover_count`, `last_annual`, `basis_events`), no en tablas nuevas; un emisor de varias clases tiene `cover_count` no resuelto y la capitalización sale nula; el único cambio de base que se detecta por etiquetas es ASC 842; ASC 606 queda al Plan 4, pero las tablas cuyos años cruzan 2018 llevan desde ya un aviso visible (Tasks 3 y 14).
7. **El valor de empresa usa el último balance anual,** no el intermedio (que se muestra en `latest`); el capital temporal (*mezzanine*) suma al EV y al capital invertido como los minoritarios; el EV conservador **no** cuenta las obligaciones por fondos de clientes; el PER se niega si el recuento o un split lo hacen incomparable (Task 10).
8. **Una media de un ratio deja fuera los años `not_meaningful`** (un ROIC sin sentido por pérdidas), los lista, lleva J y exige al menos tres años; la estabilidad (desviación típica muestral, mínimo, máximo) hace lo mismo. Un hueco real sí anula la serie (Tasks 10 y 17).
9. **Graham:** los criterios de varios años dan `covered` (nunca un sí a secas) con menos años de los pedidos, para los beneficios igual que para los dividendos; un beneficio ≤ 0 hace fallar el PER; un BPA inicial ≤ 0 deja el crecimiento en `unknown`; el tercio se compara sin redondear (Task 11).
10. **`latest`:** el último periodo es el de fin más reciente; un trimestre se declara o se deriva como 9M − 6M con la misma base; el LTM exige los tres sumandos de la misma base, que el acumulado siga al último ejercicio y que ningún cambio de base toque la línea; FCF antes de la separación = caja operativa − capex, sin estimar capex de mantenimiento (Task 12).
11. **`compare`:** cada empresa en **su** último ejercicio (la cabecera dice el cierre y los años de datos); los importes de mercado al tipo de la fecha del precio; una pareja no cubierta se dice con su motivo (Task 13).
12. **`report-tables`:** formato español (coma decimal, redondeo de empate hacia arriba), una marca junto a cada cifra, `— [n]` con nota al pie del motivo exacto, las líneas sin dato en ningún año se nombran en una nota y no ocupan fila, y las anclas son un contrato con `check-note` (Plan 3); además, la tabla `restatements` (reexpresiones con su valor original), la `metrics_stability` (con la desviación típica muestral dicha) y el aviso de ASC 606 en las tablas que cruzan 2018 (Tasks 14A y 14B).
13. **Cuatro conceptos que miden algo más ancho o más estrecho pasan a J** (`FiniteLivedIntangibleAssetsNet`, `InterestAndOtherIncome`, `PaymentsToAcquireProductiveAssets` y el segundo candidato del beneficio antes de impuestos), y el capex ancho no se suma al de intangibles: es un hueco dicho (`capex_ppe_includes_intangibles`), no un FCF inflado. Además `InterestExpenseNonoperating` e `InterestAndDebtExpense` entran como candidatos J de los intereses, para que la cobertura de un emisor que solo informa un total salga marcada y no en blanco (Task 15).
14. **Lo que Walmart y Micron demuestran** (Tasks 16 y 17): la derivación «atribuible + minoritarios» queda como respaldo (Walmart etiqueta `ProfitLoss`); el efectivo de un grupo en venta es una línea (`cash_disposal_group`), opcional en la identidad del flujo de caja; la amortización total y el gasto en acciones tienen candidato de respaldo con J; el inmovilizado que incluye activos de arrendamiento financiero es un candidato J; los arrendamientos que ya están dentro de la deuda no se suman otra vez (`leases_inside_debt`); el capital temporal en varias partes no se suma (la identidad queda `not_checked`, el segundo tramo en `detail.shadowed`).
15. **Arrendamientos operativos: no se añade ninguna línea.** Su coste ya está en los gastos de explotación de US GAAP y la spec no los ajusta; las variantes «con arrendamientos» (deuda neta, ROIC, rendimiento del FCF) usan los financieros y conviven con las de cabecera. La decisión 18 del Plan 1 dejaba esto a este plan: la prueba de las 89 líneas (Task 20) obliga a cambiar la tabla si alguien añade una.
15b. **ROE, ROCE y ROIC son `not_meaningful` con motivo `sign_change_in_average` cuando el saldo de apertura o el de cierre es ≤ 0 aunque el promedio sea positivo** (un patrimonio que cambia de signo da un cociente de denominador pequeño y engañoso); si el promedio es ≤ 0 el motivo sigue siendo `denominator<=0:average_…` (Task 7). Además: la variante de ROIC con arrendamientos lleva J cuando el emisor no etiqueta ninguna de las dos líneas de arrendamiento; el margen neto lleva la nota `numerator_attributable_profit_over_consolidated_revenue`; un `interest_expense_debt` presente pero inutilizable cuenta como interés declarado (la deuda sin componentes es un hueco). Queda abierto: una deuda a largo plazo que viene de `LongTermDebtAndCapitalLeaseObligations` más arrendamientos financieros etiquetados aparte podría contarlos dos veces en la variante; la `Val` no lleva el concepto de origen y `Grid` no tiene acceso público a él, así que no se detecta.
16. **Las cifras derivadas de un periodo intermedio conservan la ficha del periodo** (`months`, `cumulative`, `form`, `filing_fp`, `filed`) y **no cuentan como identidad superada** (el 10-Q de Walmart y el de Coca-Cola lo demostraron) (Task 18).
17. **Las tablas doradas se extienden a los 10-Q** (`INTERIM`) y el verificador de fuentes los relee; los ejercicios congelados se fijan con `--as-of 2026-10-21`, para que un 10-K posterior no cambie lo que significan las pruebas (Tasks 16 a 19).
18. **El FCF «de Greenwald» no se comprueba a mano sobre dato real** (necesita el inmovilizado y la regla de capex de crecimiento, ya probada con dato sintético y con Micron): sobre Apple, Coca-Cola y Walmart se comprueba el FCF simple (Task 19).
19. **Las marcas del Plan 1 y las dos de este plan (Task 6).** `marks.py` ya existe y la Task 6 lo **amplía** (da el fichero entero, superconjunto comprobado del real, con la precondición de que no haya cambiado desde `56af191`) sin tocar lo que `cli.py` importa (`NO_VALUE`, `legend`, `mark`): `LEGEND` gana `Q` y `M`, el orden es `E J R G S N M` y `README.md` y la spec llevan las mismas letras en el orden de `list(LEGEND)` (una prueba lo comprueba). La letra del cambio de base es **M**, no B. `G`, `S` y `N` del Plan 1 se propagan a las métricas por `caveats(fact)` (pseudo-banderas `"gate_unchecked"` y `"basis_unknown"` más `Flag.NOT_IN_LATEST_PRESENTATION`), así que una métrica no es más fiable que la peor cifra de la que sale; el beneficio neto derivado hereda `N` y su evidencia, pero no `G` ni `S` (no tiene `detail` de puerta ni de base propio). Una cifra de mercado con un estado que falla una identidad se imprime `Q!`.
20. **`NotesAndLoansPayableCurrent` es candidato de `st_borrowings_total` (Task 1).** Los 10-K de Coca-Cola de 2017 y 2018 etiquetan así su fila «Loans and notes payable»; sin ese candidato la deuda a corto plazo de esos dos años sale sin la línea (16.503 y 18.838 con ella, según la prueba de la Task 2, provisional hasta que el controlador relea esos dos 10-K). Añade cuatro celdas doradas (110 en la Task 2).
21. **Cifras provisionales y pasos del controlador.** Las celdas de Walmart y Micron, y las dos de Coca-Cola de 2017 y 2018 que dependen de un 10-K anterior al que el plan pudo releer, no se pueden confirmar sin red (tampoco las marcas que esas pruebas esperan, `✓` en las cifras de Walmart): el controlador las congela y relee (pasos `CONTROLLER-ONLY` de las Tasks 2, 4B, 5, 16, 17, 18 y 19) y ajusta la celda y el valor a mano de la prueba si una difiere; el implementador no toca la red.

## Review Focus

Seis entradas que la spec implica, que ninguna tarea de «camino feliz» ejercita y que es más probable que le estallen a Josemi; cada una tiene su prueba en la tarea que posee el código (entre paréntesis).

1. **Una cifra derivada no es una comprobación.** Un total que el motor calcula (`Liabilities`, el beneficio bruto de Walmart, el pasivo de Coca-Cola) no puede contar como «identidad superada»: si lo hiciera, el balance aprobaría a sí mismo. En la serie anual, `derive` va después de `check_integrity` (Task 1: `test_fetch_derives_what_the_filer_does_not_tag_after_the_integrity_checks`); en el periodo intermedio, `latest` deja fuera lo derivado antes de comprobar (Task 18: `test_a_derived_figure_does_not_count_as_passing_an_identity` y, sobre los 10-Q reales, `test_a_derived_figure_never_passes_an_identity_of_the_interim_statements`).
2. **El trimestre y el LTM nunca se inventan.** 9M − 6M solo con la misma base; el LTM solo con los tres sumandos de la misma base, sin cambio de base contable en medio y con el acumulado a continuación del último ejercicio; un primer trimestre no se escala; con un informe derivado la ficha del periodo se conserva (Task 12: `test_the_quarter_is_not_derived_when_the_two_figures_come_on_different_bases`, `test_the_last_twelve_months_are_refused_across_an_accounting_basis_break`, `test_a_first_quarter_is_never_scaled_up_and_is_its_own_year_to_date`; Task 18, a mano sobre Apple y Walmart: `test_apple_quarter_cash_flow_is_the_nine_months_less_the_six_months`, `test_walmart_quarter_cash_flow_is_six_months_less_the_first_quarter`, `test_apple_last_twelve_months_are_the_last_year_plus_the_year_to_date_less_the_prior_one`).
3. **Un precio de una sola fuente no es el precio hasta que se confirma contra otra independiente, y una cifra por acción no se mezcla con él si el recuento lo estropea.** Una fuente sola da cotización nula (Task 4: `test_one_source_alone_gives_no_price_and_none_is_unavailable`, `test_a_single_source_keeps_the_unchecked_close_but_gives_no_quote`); solo vale como cotización el cierre que la persona lee por su cuenta y que coincide con el de Alpha Vantage (misma fecha y moneda, 1 %), no una copia de la cifra (Task 4: `test_a_close_read_elsewhere_within_one_percent_confirms_and_what_was_typed_is_kept`, `test_a_figure_of_another_day_or_currency_is_not_compared_and_is_the_users_own`, `test_one_source_is_a_null_quote_and_the_hint_does_not_repeat_its_figure`); el precio es el cierre de una sesión completada, nunca el último cruce (Task 4: `test_the_bar_of_a_session_that_is_still_open_is_dropped_and_said`); el PER se niega con `share_count_check` distinto de `ok` (Task 10: `test_per_share_ratios_are_refused_when_the_split_check_is_not_ok`; un split que ese control no ve queda declarado como límite), y Graham lo hereda (Task 11: `test_the_per_is_refused_when_the_share_count_or_a_split_makes_it_incomparable`).
4. **Un año de pérdidas no hunde la serie.** El ROIC de un año con tasa efectiva fuera de [0, 1] es `not_meaningful`; las medias y la estabilidad lo dejan fuera, lo listan y llevan J, mientras que un hueco real sí las anula (Task 17, con la serie sintética y a mano sobre Micron: `test_a_year_that_means_nothing_is_left_out_of_the_stability_and_listed`, `test_the_loss_year_margins_and_returns_by_hand`, `test_the_stability_of_the_roic_leaves_the_loss_year_out_like_the_averages_do`).
5. **Lo que no es deuda no entra en la deuda, y lo que ya está dentro no se suma dos veces.** Ni los arrendamientos ni las obligaciones por fondos de clientes son deuda financiera (Task 7: `test_neither_leases_nor_client_fund_obligations_are_financial_debt`; Task 10: `test_the_conservative_ev_takes_all_liabilities_except_the_client_fund_obligations`), y un emisor cuya deuda a largo plazo ya incluye los arrendamientos financieros no los ve sumados otra vez (Task 17: `test_leases_already_inside_the_debt_are_not_added_a_second_time` y, a mano sobre Micron, `test_micron_leases_are_inside_its_debt_and_the_variants_do_not_count_them_twice`).

6. **Una métrica no es más fiable que la cifra más débil de la que sale.** Las marcas `G`, `S` y `N` del Plan 1 viajan de los hechos guardados a las métricas y se muestran junto a la cifra (Task 6: `test_a_stored_fact_keeps_the_g_s_and_n_marks_of_plan_1` y `test_a_metric_carries_the_g_s_and_n_of_every_input_it_was_computed_from`); el cambio de base de una media sale como `M` y se suma a las demás.

## Estado tras el Plan 1

El Plan 1 está fusionado (`56af191`) y este plan se escribió contra su código real. Lo único que su texto (`docs/superpowers/plans/2026-10-21-value-analyst-phase1.md`) deja desfasado es:

1. **La hoja de ruta y el plan de cuentas dicen «84 líneas»:** el Plan 2 las deja en 89 (cuatro en la Task 1 y una en la 16) y en la versión `2026.3`, y cambia a la vez las pruebas que fijan `== 84` (Tasks 1, 16 y 20). Su decisión 3 («sin sumas de componentes ni derivaciones») queda acotada por la decisión 4 de este plan. El texto del Plan 1 no se edita.
2. **El `README`** (sección «Not yet») se reescribe en la Task 20; la Task 6 le añade antes las marcas `Q` y `M`.
3. **La decisión `0001`** (`docs/decisions/0001-quote-sources.md`) ya está escrita con Alpha Vantage como única fuente; la Task 4B le añade una sección «Implementation in Plan 2». Queda una cuestión abierta para Josemi (prerrequisito 3).

## File Structure

Todo lo nuevo vive en `src/valor/` salvo las herramientas y las pruebas. Los ficheros del Plan 1 que se modifican van en la columna de la derecha.

| Fichero | Responsabilidad | Tarea |
|---|---|---|
| `derive.py` | cuatro identidades derivadas (deuda corriente, pasivo total, beneficio neto y bruto), anotadas, después de la integridad; heredan la evidencia de la marca `N`; conservan la ficha del periodo en los intermedios | 1, 16, 18 |
| `cover.py`, `basis.py` | recuento de acciones de la portada y último informe anual; registro de cambios de base de US GAAP (ASC 842) | 3 |
| `quote.py`, `tools/capture_quotes.py`, `docs/decisions/0001-quote-sources.md` | cierre de Alpha Vantage (una fuente), regla de dos fuentes, confirmación a mano contra una fuente independiente; captura de los datos congelados; la sección «Implementation in Plan 2» de la decisión | 4 |
| `fx.py` | series diarias del BCE, media del periodo, cierre, conversión | 5 |
| `calc.py` | `Val`, `calc`, `Grid` (cero asumido, media de saldos con aviso de cambio de base, concepto de cada cifra, marcas del Plan 1 por `caveats`) | 6, 10, 15 |
| `metrics/blocks.py`, `metrics/returns.py` | deuda financiera, liquidez, deuda neta, arrendamientos, capital empleado e invertido; ROE, ROCE, ROIC, márgenes | 7, 17 |
| `metrics/capex.py`, `metrics/windows.py` | capex de mantenimiento de Greenwald, FCF y compañeros, FCF normalizado; ventanas y medias | 8, 9, 10, 15, 17 |
| `metrics/ratios.py`, `metrics/growth.py` | solidez, calidad contable, crecimiento y estabilidad, por acción | 9, 17 |
| `metrics/market.py`, `analysis.py` | capitalización, valores de empresa, rendimientos; todas las métricas de una empresa | 10 |
| `metrics/eur.py`, `metrics/graham.py` | conversión a euros; los siete criterios de Graham | 11A, 11B, 13 |
| `latest.py` | último periodo: trimestre, acumulado, LTM, balance e identidades del intermedio | 12, 18 |
| `compare.py` | tabla de competencia en euros | 13 |
| `report.py` | tablas del informe en Markdown determinista | 14A, 14B |
| `marks.py`, `README.md`, la spec | las marcas `Q` y `M` (y la propagación de `G`, `S` y `N` por `caveats`) en `LEGEND`, en el `README` y en la spec, en el mismo orden | 6 |
| `integrity.py`, `store.py`, `config.py`, `pipeline.py`, `cli.py` | las órdenes nuevas, el esquema v2 (cotización y tipos), la identidad del flujo de caja con el grupo en venta | 1, 4, 5, 10 a 14, 16 |
| `data/chart.toml`, `data/mapping_us_gaap.toml` | 89 líneas, versión `2026.3`; candidatos nuevos y marcas J | 1, 15, 16, 17, 20 |
| `tools/mutate.py`, `tools/mutations.toml` | siembra de errores: 174 al final del plan | 6 a 20 |
| `tools/verify_golden_sources.py`, `tests/golden_tables.py` | releen cada cifra dorada en su informe (10-K y 10-Q) | 2, 16 a 19 |
| `tests/test_golden_*.py`, `tests/test_chart_closure.py` | pruebas sobre dato real congelado (Apple, Coca-Cola, Walmart, Micron) y la tabla de las 89 líneas | 2, 16 a 20 |

---

### Task 1: Plan de cuentas 2026.2 y las líneas que el emisor no etiqueta

Las métricas de la spec necesitan la deuda financiera (corto + largo plazo) y el pasivo exigible total. Con los datos reales de Plan 1, ninguno de los dos existe de forma fiable: Apple no etiqueta `DebtCurrent` (su corto plazo son dos filas del balance, papel comercial y la parte corriente de la deuda a plazo) y Coca-Cola ni etiqueta `Liabilities` ni, desde 2024, `LongTermDebtNoncurrent` (el concepto pasó a `LongTermDebtAndCapitalLeaseObligations`). Esta tarea cierra el plan de cuentas con las métricas a la vista (versión `2026.2`) y añade `derive.py`: tres derivaciones (la cuarta, el beneficio bruto, llega en la Task 16 con Walmart) que son identidades contables o suma de filas del propio estado, **hechas después de las comprobaciones de integridad** (un total derivado no puede contar como identidad superada) y anotadas en `detail.derived` de cada cifra. El plan de cuentas del Plan 1 trae ya la línea `temporary_equity` (capital temporal o *mezzanine*, por ejemplo participaciones redimibles de minoritarios), que la identidad del balance incluye: el pasivo derivado la resta igual que resta los minoritarios, y si el emisor no la etiqueta no cuenta (no es un hueco: casi nadie la tiene).

Dos precisiones que importan. (1) El papel comercial **es un componente** de «préstamos a corto plazo» (`ShortTermBorrowings`) para quien etiqueta el total (Coca-Cola hasta 2022): se suma solo cuando el total no está etiquetado, o se contaría dos veces. (2) El recambio de concepto de Coca-Cola (`LongTermDebtAndCapitalLeaseObligations`) incluye arrendamientos financieros que el emisor no separa: es un candidato de rango inferior y con la marca de juicio J, no un sinónimo: un informe que etiqueta los dos se queda con el habitual y lista el otro en `detail.shadowed`.

La tercera derivación sale de un caso real que Plan 1 deja como hueco: un emisor con minoritarios que etiqueta `NetIncomeLoss` (lo atribuible) y la parte de los minoritarios pero no `ProfitLoss` (Walmart). La puerta del mapeo impide que `NetIncomeLoss` haga de beneficio neto consolidado, así que `net_profit` queda `missing:not_tagged` y con él el margen neto, la conversión de caja y los devengos. La spec permite derivar una línea solo cuando es una identidad contable y la deja anotada: **beneficio neto = atribuible + minoritarios** lo es. Solo se deriva si el emisor etiqueta **las dos** partes (sin la de los minoritarios no se sabe si es cero o falta), nunca sustituye una cifra etiquetada, y queda en `detail.derived` y `detail.components` como las otras dos. No lleva marca propia: el valor es la suma exacta de dos cifras oficiales.

**Files:**
- Create: `src/valor/derive.py`
- Modify: `src/valor/data/chart.toml`, `src/valor/data/mapping_us_gaap.toml`, `src/valor/pipeline.py`
- Test: `tests/test_derive.py`, `tests/test_chart.py`, `tests/test_pipeline_cli.py`

**Interfaces:**
- Consumes: `Fact`, `Status`, `Flag`, `Source` (`model.py`), `NOT_TAGGED` (`model.py`), `check_integrity` (Plan 1, `integrity.py`).
- Produces: `derive(facts: list[Fact]) -> list[Fact]` (sustituye las `st_debt`, `total_liabilities` y `net_profit` sin etiquetar por la cifra derivada y añade las que faltan en los periodos intermedios; todo lo demás, intacto); cuatro líneas nuevas del plan de cuentas (`commercial_paper`, `st_borrowings_total`, `st_borrowings_other`, `lt_debt_current`) con su mapeo; `lt_debt` con respaldo (J) para `LongTermDebtAndCapitalLeaseObligations`; `dps` con respaldo para `CommonStockDividendsPerShareCashPaid`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_derive.py`:

```python
from dataclasses import replace
from decimal import Decimal

from valor.derive import derive
from valor.model import Fact, Flag, Source, Status

M = Decimal(10**6)


def bs(line, millions, *, end="2023-09-30", year=2023, status=Status.OFFICIAL, flags=(),
       document="A1", reason="not_tagged"):
    """A balance-sheet figure in millions, or a line the filer does not tag (``millions=None``)."""
    if millions is None:
        return Fact("c", line, year, end, Source.SEC_XBRL, Status.MISSING, reason=reason,
                    flags=tuple(f for f in flags if f == Flag.INTERIM))
    return Fact("c", line, year, end, Source.SEC_XBRL, status, value=Decimal(millions) * M,
                unit="USD", currency="USD", document=document, concept=f"us-gaap:{line}",
                flags=tuple(flags))


def get(facts, line, end="2023-09-30", interim=False):
    [found] = [f for f in facts if f.line_item == line and f.period_end == end
               and (Flag.INTERIM in f.flags) == interim]
    return found


def debt_lines(**given):
    names = ("st_debt", "st_borrowings_total", "st_borrowings_other", "commercial_paper",
             "lt_debt_current")
    return [bs(name, given.get(name)) for name in names]


def test_current_debt_is_commercial_paper_plus_the_current_maturities_when_nothing_totals_it():
    out = derive(debt_lines(commercial_paper=8_000, lt_debt_current=12_000))
    debt = get(out, "st_debt")
    assert (debt.status, debt.value, debt.concept) == (Status.OFFICIAL, 20_000 * M, None)
    assert debt.detail["components"] == {"commercial_paper": "8000000000",
                                          "lt_debt_current": "12000000000"}
    assert "sum" in debt.detail["derived"]
    assert (debt.fiscal_year, debt.period_end, debt.unit, debt.currency) == (
        2023, "2023-09-30", "USD", "USD")


def test_a_borrowings_total_already_contains_the_commercial_paper_so_it_is_added_only_once():
    out = derive(debt_lines(st_borrowings_total=2_373, commercial_paper=2_146,
                            st_borrowings_other=227, lt_debt_current=399))
    debt = get(out, "st_debt")
    assert debt.value == (2_373 + 399) * M  # not 2,373 + 2,146 + 227 + 399
    assert set(debt.detail["components"]) == {"st_borrowings_total", "lt_debt_current"}


def test_without_the_total_the_commercial_paper_and_the_other_borrowings_add_up():
    out = derive(debt_lines(commercial_paper=4_209, st_borrowings_other=348, lt_debt_current=1_960))
    assert get(out, "st_debt").value == (4_209 + 348 + 1_960) * M


def test_a_single_tagged_component_is_enough_and_the_record_says_which():
    debt = get(derive(debt_lines(lt_debt_current=1_960)), "st_debt")
    assert debt.value == 1_960 * M and list(debt.detail["components"]) == ["lt_debt_current"]


def test_a_derived_figure_that_inherits_the_n_flag_brings_the_evidence_valor_gaps_reads():
    """`valor gaps` lists every figure with the N flag and reads `detail.latest_presentation` and
    `detail.filed` without a default: a derived figure with the flag and no evidence broke it."""
    moved = replace(bs("commercial_paper", 8_000, flags=(Flag.NOT_IN_LATEST_PRESENTATION,)),
                    detail={"latest_presentation": "A2", "filed": "2024-11-01"})
    lines = [f for f in debt_lines(lt_debt_current=12_000) if f.line_item != "commercial_paper"]
    debt = get(derive([*lines, moved]), "st_debt")
    assert Flag.NOT_IN_LATEST_PRESENTATION in debt.flags
    assert (debt.detail["latest_presentation"], debt.detail["filed"]) == ("A2", "2024-11-01")
    plain = get(derive(debt_lines(lt_debt_current=1_960)), "st_debt")
    assert "latest_presentation" not in plain.detail and "filed" not in plain.detail


def test_a_total_the_filer_tags_is_never_replaced():
    lines = debt_lines(commercial_paper=8_000, lt_debt_current=12_000)
    lines[0] = bs("st_debt", 5_000)
    debt = get(derive(lines), "st_debt")
    assert debt.value == 5_000 * M and "derived" not in debt.detail


def test_with_nothing_to_derive_from_the_line_stays_missing_not_tagged():
    debt = get(derive(debt_lines()), "st_debt")
    assert (debt.status, debt.value, debt.reason) == (Status.MISSING, None, "not_tagged")


def test_a_line_left_unmapped_by_a_removed_override_is_not_a_gap_to_fill():
    lines = debt_lines(commercial_paper=8_000)
    lines[0] = bs("st_debt", None, reason="no_mapping")
    assert get(derive(lines), "st_debt").reason == "no_mapping"


def test_the_derived_figure_inherits_the_weakest_status_and_the_flags_of_its_components():
    lines = debt_lines(commercial_paper=8_000, lt_debt_current=12_000)
    lines[3] = bs("commercial_paper", 8_000, status=Status.OFFICIAL_INCONSISTENT)
    lines[4] = bs("lt_debt_current", 12_000, flags=(Flag.JUDGEMENT,))
    debt = get(derive(lines), "st_debt")
    assert debt.status == Status.OFFICIAL_INCONSISTENT and debt.flags == (Flag.JUDGEMENT,)


def test_a_component_in_conflict_is_never_counted_as_zero_the_sum_is_refused_instead():
    lines = debt_lines(lt_debt_current=12_000)
    lines[3] = Fact("c", "commercial_paper", 2023, "2023-09-30", Source.SEC_XBRL,
                    Status.CONFLICT, reason="conflict:concepts")
    debt = get(derive(lines), "st_debt")
    assert (debt.status, debt.value) == (Status.MISSING, None)
    assert debt.reason == "component_unusable:commercial_paper"


def liabilities_lines(**given):
    names = ("total_liabilities", "total_liabilities_and_equity", "total_equity", "equity_attrib",
             "minorities_bs", "temporary_equity")
    return [bs(name, given.get(name)) for name in names]


def test_total_liabilities_is_total_liabilities_and_equity_minus_total_equity():
    out = derive(liabilities_lines(total_liabilities_and_equity=104_816, total_equity=34_275))
    total = get(out, "total_liabilities")
    assert total.value == 70_541 * M and total.status == Status.OFFICIAL
    assert "identity" in total.detail["derived"]


def test_without_a_total_equity_line_the_attributable_equity_stands_in_when_there_are_no_minorities():
    out = derive(liabilities_lines(total_liabilities_and_equity=100, equity_attrib=90))
    assert get(out, "total_liabilities").value == 10 * M


def test_with_minorities_tagged_they_are_part_of_the_equity_that_is_subtracted():
    out = derive(liabilities_lines(total_liabilities_and_equity=100, equity_attrib=90,
                                   minorities_bs=4))
    assert get(out, "total_liabilities").value == 6 * M


def test_temporary_equity_is_not_a_liability_so_it_is_subtracted_with_the_equity():
    out = derive(liabilities_lines(total_liabilities_and_equity=100, total_equity=30,
                                   temporary_equity=5))
    total = get(out, "total_liabilities")
    assert total.value == 65 * M
    assert total.detail["components"]["temporary_equity"] == "5000000"


def test_temporary_equity_is_subtracted_beside_the_minorities_when_the_total_equity_is_missing():
    out = derive(liabilities_lines(total_liabilities_and_equity=100, equity_attrib=90,
                                   minorities_bs=4, temporary_equity=3))
    assert get(out, "total_liabilities").value == 3 * M


def test_an_untagged_temporary_equity_is_simply_not_part_of_the_sum():
    out = derive(liabilities_lines(total_liabilities_and_equity=100, total_equity=30))
    total = get(out, "total_liabilities")
    assert total.value == 70 * M and "temporary_equity" not in total.detail["components"]


def test_a_temporary_equity_in_conflict_refuses_the_derived_total():
    lines = liabilities_lines(total_liabilities_and_equity=100, total_equity=30)
    lines[5] = Fact("c", "temporary_equity", 2023, "2023-09-30", Source.SEC_XBRL,
                    Status.CONFLICT, reason="conflict:concepts")
    assert get(derive(lines), "total_liabilities").status == Status.MISSING


def test_total_liabilities_is_left_alone_when_tagged_or_when_an_input_is_missing():
    tagged = derive(liabilities_lines(total_liabilities=70, total_liabilities_and_equity=100,
                                      total_equity=30))
    assert get(tagged, "total_liabilities").value == 70 * M
    assert "derived" not in get(tagged, "total_liabilities").detail
    no_equity = derive(liabilities_lines(total_liabilities_and_equity=100))
    assert get(no_equity, "total_liabilities").status == Status.MISSING
    no_total = derive(liabilities_lines(total_equity=30))
    assert get(no_total, "total_liabilities").status == Status.MISSING


def test_interim_balances_are_derived_on_their_own_and_stay_flagged_interim():
    annual = [*debt_lines(commercial_paper=8_000), *liabilities_lines(
        total_liabilities_and_equity=100, total_equity=30)]
    interim_end = "2024-03-30"
    interim = [bs("commercial_paper", 9_000, end=interim_end, flags=(Flag.INTERIM,)),
               bs("lt_debt_current", 1_000, end=interim_end, flags=(Flag.INTERIM,)),
               bs("total_liabilities_and_equity", 120, end=interim_end, flags=(Flag.INTERIM,)),
               bs("total_equity", 35, end=interim_end, flags=(Flag.INTERIM,))]
    out = derive([*annual, *interim])
    assert get(out, "st_debt").value == 8_000 * M
    assert get(out, "total_liabilities").value == 70 * M
    quarter_debt = get(out, "st_debt", end=interim_end, interim=True)
    assert quarter_debt.value == 10_000 * M and Flag.INTERIM in quarter_debt.flags
    assert get(out, "total_liabilities", end=interim_end, interim=True).value == 85 * M
    assert len(out) == len(annual) + len(interim) + 2  # one added per derived interim line


def flow(line, millions, *, start="2022-10-01", end="2023-09-30", year=2023,
         status=Status.OFFICIAL, flags=(), reason="not_tagged"):
    """An income-statement figure in millions over a period, or a line the filer does not tag."""
    if millions is None:
        return Fact("c", line, year, end, Source.SEC_XBRL, Status.MISSING, period_start=start,
                    reason=reason, flags=tuple(f for f in flags if f == Flag.INTERIM))
    return Fact("c", line, year, end, Source.SEC_XBRL, status, period_start=start,
                value=Decimal(millions) * M, unit="USD", currency="USD", document="A1",
                concept=f"us-gaap:{line}", flags=tuple(flags))


def profit_lines(**given):
    return [flow(name, given.get(name)) for name in ("net_profit", "net_profit_attrib",
                                                      "minorities_pl")]


def test_net_profit_is_the_attributable_profit_plus_the_minorities_share_when_no_total_is_tagged():
    out = derive(profit_lines(net_profit_attrib=8_000, minorities_pl=500))
    profit = get(out, "net_profit")
    assert (profit.status, profit.value, profit.concept) == (Status.OFFICIAL, 8_500 * M, None)
    assert profit.period_start == "2022-10-01" and profit.period_end == "2023-09-30"
    assert profit.detail["components"] == {"net_profit_attrib": "8000000000",
                                           "minorities_pl": "500000000"}
    assert "identity" in profit.detail["derived"]


def test_a_loss_of_the_minorities_is_subtracted():
    out = derive(profit_lines(net_profit_attrib=8_000, minorities_pl=-300))
    assert get(out, "net_profit").value == 7_700 * M


def test_a_net_profit_the_filer_tags_is_never_replaced():
    out = derive(profit_lines(net_profit=9_000, net_profit_attrib=8_000, minorities_pl=500))
    profit = get(out, "net_profit")
    assert profit.value == 9_000 * M and "derived" not in profit.detail


def test_net_profit_is_not_derived_without_both_parts():
    for given in ({"net_profit_attrib": 8_000}, {"minorities_pl": 500}, {}):
        profit = get(derive(profit_lines(**given)), "net_profit")
        assert (profit.status, profit.value, profit.reason) == (Status.MISSING, None, "not_tagged")


def test_a_part_in_conflict_refuses_the_derived_net_profit_instead_of_ignoring_it():
    lines = profit_lines(net_profit_attrib=8_000)
    lines[2] = Fact("c", "minorities_pl", 2023, "2023-09-30", Source.SEC_XBRL, Status.CONFLICT,
                    period_start="2022-10-01", reason="conflict:concepts")
    profit = get(derive(lines), "net_profit")
    assert (profit.status, profit.value) == (Status.MISSING, None)
    assert profit.reason == "component_unusable:minorities_pl"


def test_a_quarter_and_the_year_that_ends_on_the_same_day_are_derived_apart():
    year = profit_lines(net_profit_attrib=8_000, minorities_pl=500)
    quarter = [flow("net_profit_attrib", 2_000, start="2023-07-02", flags=(Flag.INTERIM,)),
               flow("minorities_pl", 100, start="2023-07-02", flags=(Flag.INTERIM,))]
    out = derive([*year, *quarter])
    assert get(out, "net_profit").value == 8_500 * M
    [q3] = [f for f in out if f.line_item == "net_profit" and Flag.INTERIM in f.flags]
    assert q3.value == 2_100 * M and q3.period_start == "2023-07-02"
```

En `tests/test_chart.py`, añade al final:

```python


def test_the_chart_is_closed_for_the_metrics_at_version_2026_2():
    chart, mapping = load_us_gaap()
    assert chart.version == mapping.version == "2026.2"
    for line in ("commercial_paper", "st_borrowings_total", "st_borrowings_other",
                 "lt_debt_current", "temporary_equity"):
        assert chart.line(line).kind == "instant" and mapping.for_line(line), line


def test_the_replacement_long_term_debt_concept_is_a_judgement_that_ranks_below_the_usual_one():
    _, mapping = load_us_gaap()
    usual, replacement = mapping.for_line("lt_debt")
    assert usual.concept == "us-gaap:LongTermDebtNoncurrent" and not usual.judgement
    assert replacement.concept == "us-gaap:LongTermDebtAndCapitalLeaseObligations"
    assert replacement.judgement and (usual.rank, replacement.rank) == (0, 1)
    assert replacement.unless_tagged == ()


def test_older_coca_cola_loans_and_notes_payable_are_a_short_term_borrowings_candidate():
    _, mapping = load_us_gaap()
    concepts = [c.concept for c in mapping.for_line("st_borrowings_total")]
    assert concepts == ["us-gaap:ShortTermBorrowings", "us-gaap:NotesAndLoansPayableCurrent"]


def test_the_commercial_paper_is_a_candidate_of_no_total():
    _, mapping = load_us_gaap()
    totals = [c.concept for line in ("st_debt", "st_borrowings_total")
              for c in mapping.for_line(line)]
    assert "us-gaap:CommercialPaper" not in totals
```

En `tests/test_pipeline_cli.py`, sustituye:

```python
from factories import (
    ACCN,
    ACME_CIK,
    ACME_FILINGS,
    FILED,
    acme_document_url,
    acme_html,
    facts_payload,
    seed_acme,
    seed_sec,
    seed_tickers,
)
```

por (los diez nombres que ya importa el fichero del Plan 1, más `FY_END`, `FY_START` y `acme_rows`, que existen en `tests/factories.py`; en el orden de isort que acepta `ruff`):

```python
from factories import (
    ACCN,
    ACME_CIK,
    ACME_FILINGS,
    FILED,
    FY_END,
    FY_START,
    acme_document_url,
    acme_html,
    acme_rows,
    facts_payload,
    seed_acme,
    seed_sec,
    seed_tickers,
)
```

En `tests/test_pipeline_cli.py`, añade al final:

```python


def test_fetch_derives_what_the_filer_does_not_tag_after_the_integrity_checks(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    common = dict(accn=ACCN[2021], fy=2021, filed=FILED[2021], unit="USD", end="2021-09-30")
    rows = [r for r in acme_rows() if r["concept"] != "Liabilities"] + [
        dict(concept="CommercialPaper", val=5_000_000, **common),
        dict(concept="LongTermDebtCurrent", val=7_000_000, **common)]
    seed_tickers(cache, [(ACME_CIK, "ACME", "Acme Corp")])
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=ACME_FILINGS)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    lines = {line["line_item"]: line["values"] for line in acc["lines"]}
    debt = lines["st_debt"]["2021"]
    assert (debt["value"], debt["mark"]) == ("12000000", "✓")
    assert debt["detail"]["components"] == {"commercial_paper": "5000000",
                                            "lt_debt_current": "7000000"}
    assert lines["total_liabilities"]["2021"]["value"] == "330000000"  # 560 - 230, an identity
    assert lines["st_debt"]["2020"]["reason"] == "not_tagged"  # nothing to derive from in 2020
    _, gaps = run(capsys, env, "gaps", "ACME")
    # the derived total is not a reported one: it never counts as passing the identity it closes
    assert "bs_liabilities_equity_no_minorities" not in gaps["identities_passed"]


def test_fetch_derives_the_net_profit_of_a_filer_with_minorities_that_tags_no_total(
        capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    common = dict(accn=ACCN[2021], fy=2021, filed=FILED[2021], unit="USD", start=FY_START[2021],
                  end=FY_END[2021])
    rows = acme_rows() + [
        dict(concept="NetIncomeLoss", val=12_000_000, **common),
        dict(concept="NetIncomeLossAttributableToNoncontrollingInterest", val=1_000_000,
             **common)]
    seed_tickers(cache, [(ACME_CIK, "ACME", "Acme Corp")])
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=ACME_FILINGS)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    lines = {line["line_item"]: line["values"] for line in acc["lines"]}
    profit = lines["net_profit"]["2021"]
    assert (profit["value"], profit["mark"]) == ("13000000", "✓")
    assert profit["detail"]["components"] == {"net_profit_attrib": "12000000",
                                              "minorities_pl": "1000000"}
    assert lines["net_profit_attrib"]["2021"]["value"] == "12000000"  # the reported part is intact
    assert lines["net_profit"]["2020"]["reason"] == "not_tagged"
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_derive.py tests/test_chart.py tests/test_pipeline_cli.py -q -x
```

Esperado: error de recolección con `ModuleNotFoundError: No module named 'valor.derive'`.

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_chart.py tests/test_pipeline_cli.py -q
```

Esperado: `6 failed, 222 passed`: cuatro en `tests/test_chart.py` (`AssertionError` por la versión `2026.1`, `ValueError: not enough values to unpack` en el candidato de `lt_debt`, y `KeyError: 'st_borrowings_total'` en las otras dos, la de los candidatos de esa línea y la del papel comercial) y las dos de `fetch` (`assert (None, '—') == ('12000000', '✓')`: la deuda corriente sigue sin derivar, y el beneficio neto, lo mismo).

- [ ] **Step 3: Implementar**

En `src/valor/data/chart.toml`, sustituye:

```toml
  { id = "st_debt", statement = "bs", kind = "instant", unit = "currency", label = "Short-term financial debt" },
```

por:

```toml
  { id = "st_debt", statement = "bs", kind = "instant", unit = "currency", label = "Short-term financial debt" },
  { id = "commercial_paper", statement = "bs", kind = "instant", unit = "currency", label = "Commercial paper" },
  { id = "st_borrowings_total", statement = "bs", kind = "instant", unit = "currency", label = "Short-term borrowings, total (commercial paper included)" },
  { id = "st_borrowings_other", statement = "bs", kind = "instant", unit = "currency", label = "Short-term borrowings other than commercial paper" },
  { id = "lt_debt_current", statement = "bs", kind = "instant", unit = "currency", label = "Current maturities of long-term debt" },
```

En `src/valor/data/chart.toml`, sustituye:

```toml
version = "2026.1"
```

por:

```toml
version = "2026.2"
```

La prueba del Plan 1 que cuenta las líneas del plan de cuentas pasa de 84 a 88:

En `tests/test_chart.py`, sustituye:

```python
    assert len(chart.lines) == 84
```

por:

```python
    assert len(chart.lines) == 88  # 84 + commercial paper, two short-term borrowings, current LTD
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
# A line that is the sum of several concepts is NOT expressed here (sum rules arrive with the
# metrics plan).
```

por:

```toml
# A line that is the sum of several concepts is NOT expressed here: derive.py builds it from
# component lines after the integrity checks (short-term debt, total liabilities) and records how
# in detail.derived.
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
version = "2026.1"
```

por:

```toml
version = "2026.2"
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
candidates = [{ concept = "CommonStockDividendsPerShareDeclared" }]
```

por:

```toml
# Declared per share; a filer that tags only what it paid (Coca-Cola) gets the paid figure.
candidates = [{ concept = "CommonStockDividendsPerShareDeclared" },
              { concept = "CommonStockDividendsPerShareCashPaid" }]
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
[line.st_debt]
candidates = [{ concept = "DebtCurrent" }]
```

por:

```toml
[line.st_debt]
# Only a filer that prints a single short-term debt line tags this; for the rest derive.py builds
# it from the four lines below.
candidates = [{ concept = "DebtCurrent" }]
[line.commercial_paper]
candidates = [{ concept = "CommercialPaper" }]
# The total INCLUDES the commercial paper (Coca-Cola until 2022): derive.py never adds both.
# Coca-Cola's 10-Ks of 2017 and 2018 print the same row, «Loans and notes payable», under
# NotesAndLoansPayableCurrent: without this candidate the stored short-term debt of those years
# is 16,229 and 18,066 million instead of 16,503 and 18,838, and still marked as official.
[line.st_borrowings_total]
candidates = [{ concept = "ShortTermBorrowings" },
              { concept = "NotesAndLoansPayableCurrent" }]
[line.st_borrowings_other]
candidates = [{ concept = "OtherShortTermBorrowings" }]
[line.lt_debt_current]
# The replacement concept includes finance leases the filer does not separate: a judgement.
candidates = [{ concept = "LongTermDebtCurrent" },
              { concept = "LongTermDebtAndCapitalLeaseObligationsCurrent", judgement = true }]
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
[line.lt_debt]
candidates = [{ concept = "LongTermDebtNoncurrent" }]
```

por:

```toml
[line.lt_debt]
# Coca-Cola moved from LongTermDebtNoncurrent to this one in 2024. It includes finance leases the
# filer does not separate, so it is a judgement (J) and ranks below the usual concept: a filing
# that tags both keeps the usual one and lists the other in detail.shadowed.
candidates = [{ concept = "LongTermDebtNoncurrent" },
              { concept = "LongTermDebtAndCapitalLeaseObligations", judgement = true }]
```

Fichero `src/valor/derive.py`:

```python
"""Lines the filer does not tag but that its own reported lines imply.

Three derivations, all recorded on the figure (``detail.derived`` and ``detail.components``) and
all run AFTER the integrity checks, so a derived total can never count as passing an identity:

* ``st_debt``: the short-term borrowings plus the current maturities of long-term debt, the rows
  that make up the current debt on a balance sheet with no single "short-term debt" line (Apple:
  commercial paper and the current term debt). Commercial paper is a component of "short-term
  borrowings" for a filer that tags the total (Coca-Cola until 2022), so it is added only when
  the total is not tagged: otherwise it would be counted twice.
* ``total_liabilities``: total liabilities and equity minus total equity and temporary (mezzanine)
  equity, an accounting identity (Coca-Cola prints no total-liabilities row).
* ``net_profit``: the profit attributable to the parent plus the profit attributable to the
  minorities, an accounting identity, only when the filer tags both parts but no consolidated
  total (``ProfitLoss``), which is what a filer with minorities that reports only the two shares
  looks like (Walmart).

A component that is absent because the filer does not tag it is simply not part of the sum; a
component that exists but is unusable (in conflict, unmapped by a removed override) makes the
sum refused, never zero: a debt total that silently leaves out a conflicting part is worse than
no total.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from decimal import Decimal
from typing import Any

from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Fact, Flag, Status

USABLE = (Status.OFFICIAL, Status.OFFICIAL_INCONSISTENT)
_ABSENT = (NOT_TAGGED, NO_FILING_FOR_YEAR)

_DEBT_HOW = "sum of the reported short-term debt rows of the balance sheet"
_LIABILITIES_HOW = ("accounting identity: total liabilities and equity - total equity"
                    " - temporary equity")
_NET_PROFIT_HOW = ("accounting identity: net profit attributable + profit attributable to"
                   " minorities")


def _state(fact: Fact | None) -> str:
    """ok (usable value), absent (the filer does not tag it) or unusable (exists, no value)."""
    if fact is None:
        return "absent"
    if fact.status in USABLE and fact.value is not None:
        return "ok"
    if fact.status == Status.MISSING and fact.reason in _ABSENT:
        return "absent"
    return "unusable"


def _needs(fact: Fact | None) -> bool:
    """The line is a gap that may be filled: absent, never an explicit 'no mapping' or conflict."""
    return fact is None or (fact.status == Status.MISSING and fact.reason == NOT_TAGGED)


def _build(line: str, parts: list[tuple[str, Fact]], how: str, value: Decimal) -> Fact:
    first = parts[0][1]
    weakest = (Status.OFFICIAL_INCONSISTENT
               if any(f.status == Status.OFFICIAL_INCONSISTENT for _, f in parts)
               else Status.OFFICIAL)
    flags = tuple(dict.fromkeys(flag for _, f in parts for flag in f.flags))
    documents = sorted({f.document for _, f in parts if f.document})
    detail: dict[str, Any] = {
        "derived": how,
        "components": {name: format(f.value, "f") for name, f in parts},
        "documents": documents,
    }
    for _, f in parts:  # a flag N must bring its evidence: `valor gaps` reads it without a default
        if Flag.NOT_IN_LATEST_PRESENTATION in f.flags and "latest_presentation" not in detail:
            evidence = f.detail or {}
            detail["latest_presentation"] = evidence.get("latest_presentation")
            detail["filed"] = evidence.get("filed")
    return Fact(
        company_id=first.company_id, line_item=line, fiscal_year=first.fiscal_year,
        period_end=first.period_end, source=first.source, status=weakest,
        period_start=first.period_start, value=value, unit=first.unit, currency=first.currency,
        document=", ".join(documents) or None, flags=flags, detail=detail)


def _refused(line: str, template: Fact, why: str) -> Fact:
    return Fact(company_id=template.company_id, line_item=line, fiscal_year=template.fiscal_year,
                period_end=template.period_end, source=template.source, status=Status.MISSING,
                period_start=template.period_start, reason=why,
                flags=tuple(f for f in template.flags if f == Flag.INTERIM))


def _short_term_debt(by_line: dict[str, Fact], template: Fact) -> Fact | None:
    total = by_line.get("st_borrowings_total")
    names = (["st_borrowings_total"] if _state(total) == "ok"
             else ["commercial_paper", "st_borrowings_other"]) + ["lt_debt_current"]
    parts: list[tuple[str, Fact]] = []
    for name in names:
        state = _state(by_line.get(name))
        if state == "unusable":
            return _refused("st_debt", template, f"component_unusable:{name}")
        if state == "ok":
            parts.append((name, by_line[name]))
    if _state(total) == "unusable":
        return _refused("st_debt", template, "component_unusable:st_borrowings_total")
    if not parts:
        return None
    return _build("st_debt", parts, _DEBT_HOW, sum((f.value for _, f in parts), Decimal(0)))  # type: ignore[misc]


def _total_liabilities(by_line: dict[str, Fact]) -> Fact | None:
    liabilities_and_equity = by_line.get("total_liabilities_and_equity")
    if _state(liabilities_and_equity) != "ok":
        return None
    equity = by_line.get("total_equity")
    if _state(equity) == "ok":
        parts = [("total_liabilities_and_equity", liabilities_and_equity), ("total_equity", equity)]
        subtract = equity.value  # type: ignore[union-attr]
    else:
        attributable, minorities = by_line.get("equity_attrib"), by_line.get("minorities_bs")
        if _state(attributable) != "ok" or _state(minorities) == "unusable":
            return None
        parts = [("total_liabilities_and_equity", liabilities_and_equity),
                 ("equity_attrib", attributable)]
        subtract = attributable.value  # type: ignore[union-attr]
        if _state(minorities) == "ok":
            parts.append(("minorities_bs", minorities))
            subtract += minorities.value  # type: ignore[union-attr, operator]
    temporary = by_line.get("temporary_equity")  # outside the equity, yet not a liability
    if _state(temporary) == "unusable":
        return None
    if _state(temporary) == "ok":
        parts.append(("temporary_equity", temporary))  # type: ignore[arg-type]
        subtract += temporary.value  # type: ignore[union-attr, operator]
    return _build("total_liabilities", parts, _LIABILITIES_HOW,
                  liabilities_and_equity.value - subtract)  # type: ignore[union-attr, operator]


def _net_profit(by_line: dict[str, Fact], template: Fact) -> Fact | None:
    attributable, minorities = by_line.get("net_profit_attrib"), by_line.get("minorities_pl")
    if _state(attributable) == "absent" or _state(minorities) == "absent":
        return None  # without the minorities' share it is not known whether it is zero or missing
    for name, part in (("net_profit_attrib", attributable), ("minorities_pl", minorities)):
        if _state(part) == "unusable":
            return _refused("net_profit", template, f"component_unusable:{name}")
    parts = [("net_profit_attrib", attributable), ("minorities_pl", minorities)]
    return _build("net_profit", parts, _NET_PROFIT_HOW,
                  attributable.value + minorities.value)  # type: ignore[union-attr, operator]


def derive(facts: Iterable[Fact]) -> list[Fact]:
    """The same facts with the derivable gaps filled in. A period is one group (its start and
    end), so annual and interim figures, balances and flows are derived apart."""
    facts = list(facts)
    groups: dict[tuple[bool, str | None, str], dict[str, Fact]] = {}
    for f in facts:
        groups.setdefault((Flag.INTERIM in f.flags, f.period_start, f.period_end), {})[
            f.line_item] = f

    made: dict[tuple[bool, str | None, str, str], Fact] = {}
    for (interim, start, end), by_line in groups.items():
        template = next(iter(by_line.values()))
        for line, build in (("st_debt", lambda b, t=template: _short_term_debt(b, t)),
                            ("total_liabilities", _total_liabilities),
                            ("net_profit", lambda b, t=template: _net_profit(b, t))):
            if not _needs(by_line.get(line)):
                continue
            derived = build(by_line)
            if derived is None:
                continue
            if interim and Flag.INTERIM not in derived.flags:
                derived = replace(derived, flags=(*derived.flags, Flag.INTERIM))
            made[(interim, start, end, line)] = derived

    out: list[Fact] = []
    placed: set[tuple[bool, str | None, str, str]] = set()
    for f in facts:
        key = (Flag.INTERIM in f.flags, f.period_start, f.period_end, f.line_item)
        if key in made:
            out.append(made[key])
            placed.add(key)
        else:
            out.append(f)
    out.extend(fact for key, fact in made.items() if key not in placed)
    return out
```

En `src/valor/pipeline.py`, sustituye:

```python
from valor.documents import DocumentTooDeep, DocumentTooLarge, store_document
```

por:

```python
from valor.derive import derive
from valor.documents import DocumentTooDeep, DocumentTooLarge, store_document
```

En `src/valor/pipeline.py`, sustituye:

```python
    facts, identity_results = check_integrity(result.facts, chart, mapping)
```

por:

```python
    facts, identity_results = check_integrity(result.facts, chart, mapping)
    facts = derive(facts)  # after the checks: a derived total never counts as passing one
    interim_facts = derive(result.interim)
```

En `src/valor/pipeline.py`, sustituye:

```python
    store.replace_facts(company_id, Source.SEC_XBRL, [*facts, *result.interim])
```

por:

```python
    store.replace_facts(company_id, Source.SEC_XBRL, [*facts, *interim_facts])
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1180 passed` (con los datos reales de Apple y Coca-Cola ya capturados, como deja el Plan 1) y `All checks passed!`.

- [ ] **Step 5: Commit**

Ejecuta:

```bash
git add src/valor/derive.py src/valor/data src/valor/pipeline.py tests/test_derive.py tests/test_chart.py tests/test_pipeline_cli.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: chart 2026.2 and derived short-term debt and total liabilities"
```

---

### Task 2: Cifras doradas de deuda y pasivo exigible (Apple y Coca-Cola)

Las derivaciones de la Tarea 1 se probaron con datos sintéticos. Esta tarea las ata a los balances reales: se añaden a las tablas doradas las filas de deuda tal como las imprime cada balance (Apple: papel comercial y deuda a plazo, corriente y no corriente; Coca-Cola: préstamos y pagarés, vencimientos corrientes de la deuda a largo plazo, deuda a largo plazo y patrimonio total), `tools/verify_golden_sources.py` las relee en el 10-K de origen y `tests/golden/SOURCES.md` las deja trazadas. Después, los tests comprueban que `st_debt`, `lt_debt` y `total_liabilities` que guarda el motor coinciden con la suma que haría una persona con el balance delante. Las cifras salen de los balances, no de la salida del motor; si el verificador no las encuentra, se corrige la tabla releyendo la presentación, no la comprobación.

Coca-Cola entra además con 2017 y 2018 en «préstamos y pagarés» y «vencimientos corrientes»: sus 10-K de esos años etiquetan la primera fila `NotesAndLoansPayableCurrent`, un concepto que el mapeo no conocía y que la Tarea 1 añade como candidato de `st_borrowings_total`; sin esas dos celdas, la deuda a corto plazo de Coca-Cola de 2017 (16.503 M) y 2018 (18.838 M) saldría subestimada (16.229 M y 18.066 M) con marca de oficial y ninguna prueba la vería, porque las pruebas de 2019 a 2023 no llegan a esos años. **Las cifras de 2017 y 2018 son provisionales hasta que el controlador las relea en el 10-K** (Step 4); el valor de 2018 es el reexpresado que imprime el 10-K de 2019 (el original de 2018 era 13.194 M), por eso su celda no va marcada como reexpresada: el verificador la busca en el informe del año y en los dos siguientes.

**Files:**
- Modify: `tests/golden_tables.py`, `tests/golden/SOURCES.md` (lo regenera la herramienta), `tests/test_golden_real.py`

**Interfaces:**
- Consumes: `derive` y las líneas de la Tarea 1; `fetch_and_read`, `assert_table` (`golden_support.py`, Plan 1); `tools/verify_golden_sources.py` (Plan 1).
- Produces: `APPLE_DEBT`, `COCA_COLA_DEBT` (`golden_tables.py`), que `cells()` ya recorre, y 110 filas en `SOURCES.md`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_golden_real.py`, sustituye:

```python
from golden_tables import (
    APPLE,
    APPLE_EPS,
    APPLE_RESTATED,
    COCA_COLA,
    COCA_COLA_CHAINS,
    COCA_COLA_RESTATED,
)
```

por:

```python
from golden_tables import (
    APPLE,
    APPLE_DEBT,
    APPLE_EPS,
    APPLE_RESTATED,
    COCA_COLA,
    COCA_COLA_CHAINS,
    COCA_COLA_DEBT,
    COCA_COLA_RESTATED,
)
```

En `tests/test_golden_real.py`, añade al final:

```python


def printed_sum(*rows, year):
    """What a reader adds up from the balance sheet: the printed rows, in dollars."""
    return sum(Decimal(row[year]) for row in rows) * 10**6


def test_apple_short_term_debt_is_commercial_paper_plus_current_term_debt(capsys, tmp_path):
    """Apple tags no current-debt total: its balance sheet prints two rows, and the stored
    short-term debt must be exactly their sum, with the long-term row untouched."""
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    assert_table(lines, {"commercial_paper": APPLE_DEBT["commercial_paper"],
                         "lt_debt": APPLE_DEBT["term_debt_noncurrent"]})
    for year in YEARS:
        cell = lines["st_debt"][str(year)]
        assert cell["status"] == "official", (year, cell)
        assert Decimal(cell["value"]) == printed_sum(
            APPLE_DEBT["commercial_paper"], APPLE_DEBT["term_debt_current"], year=year), year


def test_coca_cola_short_term_debt_counts_commercial_paper_once(capsys, tmp_path):
    """Coca-Cola tags the total of its short-term borrowings (commercial paper is inside it
    up to 2022): the stored figure is that total plus the current maturities, never the
    commercial paper again."""
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    for year in YEARS:
        cell = lines["st_debt"][str(year)]
        assert cell["status"] == "official", (year, cell)
        assert Decimal(cell["value"]) == printed_sum(
            COCA_COLA_DEBT["loans_and_notes_payable"], COCA_COLA_DEBT["current_maturities"],
            year=year), year
    for year in range(2020, 2024):
        assert Decimal(lines["lt_debt"][str(year)]["value"]) == printed_sum(
            COCA_COLA_DEBT["long_term_debt"], year=year), year


def test_coca_cola_short_term_debt_of_2017_and_2018_includes_the_loans_and_notes_payable(
        capsys, tmp_path):
    """Their 10-Ks tag the row «Loans and notes payable» NotesAndLoansPayableCurrent: without that
    candidate the stored figure was the commercial paper alone plus the maturities, 16,229 and
    18,066 million, with the mark of an official figure."""
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    for year, total in ((2017, 16_503), (2018, 18_838)):
        cell = lines["st_debt"][str(year)]
        assert cell["status"] == "official", (year, cell)
        assert Decimal(cell["value"]) == total * 10**6, (year, cell)
        assert Decimal(cell["value"]) == printed_sum(
            COCA_COLA_DEBT["loans_and_notes_payable"], COCA_COLA_DEBT["current_maturities"],
            year=year), year


def test_coca_cola_long_term_debt_survives_the_change_of_concept_with_a_judgement_mark(
        capsys, tmp_path):
    """From 2024 Coca-Cola stopped tagging LongTermDebtNoncurrent; the replacement concept may
    include finance leases the company does not split out, so the figure is kept but marked."""
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    cell = lines["lt_debt"]["2024"]
    assert Decimal(cell["value"]) == printed_sum(COCA_COLA_DEBT["long_term_debt"], year=2024)
    assert cell["status"] == "official" and "judgement" in cell["flags"], cell


def test_coca_cola_total_liabilities_are_assets_minus_total_equity(capsys, tmp_path):
    """Coca-Cola's balance prints no total liabilities; the derived one is assets minus total
    equity (with minorities), and it is not counted as an identity that held."""
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    for year in (2021, 2022, 2023):
        want = (Decimal(COCA_COLA["total_assets"][year]) -
                Decimal(COCA_COLA_DEBT["total_equity"][year])) * 10**6
        cell = lines["total_liabilities"][str(year)]
        assert cell["status"] == "official" and Decimal(cell["value"]) == want, (year, cell)
    gaps = gaps_of(capsys, tmp_path, "KO")
    assert "bs_liabilities_equity_no_minorities" not in gaps["identities_passed"]
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_golden_real.py -q
```

Esperado: error de recolección con `ImportError: cannot import name 'APPLE_DEBT' from 'golden_tables'`.

- [ ] **Step 3: Implementar**

En `tests/golden_tables.py`, sustituye:

```python
AAPL_CIK, KO_CIK = "320193", "21344"
```

por:

```python
# Debt rows as the balance sheets print them (USD millions). Apple prints commercial paper and
# term debt twice (current, then non-current); Coca-Cola prints loans and notes payable, the
# current maturities of long-term debt and long-term debt. Short-term debt is not one printed
# row for either: the golden tests add the printed rows by hand.
APPLE_DEBT = {
    "commercial_paper": {2023: "5985", 2022: "9982", 2021: "6000", 2020: "4996", 2019: "5980"},
    "term_debt_current": {2023: "9822", 2022: "11128", 2021: "9613", 2020: "8773", 2019: "10260"},
    "term_debt_noncurrent": {2023: "95281", 2022: "98959", 2021: "109106", 2020: "98667",
                             2019: "91807"},
}
COCA_COLA_DEBT = {
    "loans_and_notes_payable": {2023: "4557", 2022: "2373", 2021: "3307", 2020: "2183",
                                2019: "10994", 2018: "13835", 2017: "13205"},
    "current_maturities": {2023: "1960", 2022: "399", 2021: "1338", 2020: "485", 2019: "4253",
                           2018: "5003", 2017: "3298"},
    "long_term_debt": {2024: "42375", 2023: "35547", 2022: "36377", 2021: "38116", 2020: "40125"},
    # Coca-Cola prints no total-liabilities row: its equity row is what the derived total uses
    "total_equity": {2023: "27480", 2022: "25826", 2021: "24860"},
}

AAPL_CIK, KO_CIK = "320193", "21344"
```

En `tests/golden_tables.py`, sustituye:

```python
    ("KO", "net_profit"): r"^consolidated net income$",
```

por:

```python
    ("KO", "net_profit"): r"^consolidated net income$",
    "commercial_paper": r"^commercial paper$",
    "term_debt_current": r"^term debt$",
    "term_debt_noncurrent": r"^term debt$",
    "loans_and_notes_payable": r"^loans and notes payable$",
    "current_maturities": r"^current maturities of long-term debt$",
    "long_term_debt": r"^long-term debt$",
    "total_equity": r"^total equity$",
```

En `tests/golden_tables.py`, sustituye:

```python
STATEMENT_HEADINGS = {
```

por (cada fila nueva necesita su estado: `Cell.statement_heading` hace `STATEMENT_KIND[línea]`, y sin esto las pruebas de procedencia dan `KeyError`):

```python
STATEMENT_KIND.update({
    "commercial_paper": "balance", "term_debt_current": "balance",
    "term_debt_noncurrent": "balance", "loans_and_notes_payable": "balance",
    "current_maturities": "balance", "long_term_debt": "balance", "total_equity": "balance",
})
STATEMENT_HEADINGS = {
```

En `tests/golden_tables.py`, sustituye:

```python
    for line, by_year in APPLE.items():
        for year, value in by_year.items():
            yield Cell("AAPL", AAPL_CIK, line, year, value, False)
```

por:

```python
    for table in (APPLE, APPLE_DEBT):
        for line, by_year in table.items():
            for year, value in by_year.items():
                yield Cell("AAPL", AAPL_CIK, line, year, value, False)
```

En `tests/golden_tables.py`, sustituye:

```python
    for line, by_year in COCA_COLA.items():
        for year, value in by_year.items():
            yield Cell("KO", KO_CIK, line, year, value, False)
```

por:

```python
    for table in (COCA_COLA, COCA_COLA_DEBT):
        for line, by_year in table.items():
            for year, value in by_year.items():
                yield Cell("KO", KO_CIK, line, year, value, False)
```

Los tests de procedencia (`tests/test_golden_sources.py`) exigen que `SOURCES.md` traiga cada celda: el paso siguiente la regenera, y hasta entonces esos tests fallan por esa causa y no por una cifra.

- [ ] **Step 4 (CONTROLLER-ONLY, red en vivo): releer cada cifra en su 10-K**

El implementador **no ejecuta este paso**: no usa la red ni abre `~/.config/valor/config.toml`; se detiene aquí y devuelve `NEEDS_CONTROLLER`. El controlador, con el User-Agent de la SEC de Josemi, ejecuta la herramienta del Plan 1, que descarga los 10-K y reescribe `tests/golden/SOURCES.md`:

```bash
.venv/bin/python tools/verify_golden_sources.py
grep -c 'NOT FOUND' tests/golden/SOURCES.md || true
```

Esperado: `110 cells, 0 not found` y `0`. Si una cifra aparece como no encontrada (las de 2017 y 2018 de Coca-Cola son las más probables), la tabla tiene un error de transcripción: el controlador la corrige releyendo el balance en la presentación, nunca ajustando la comprobación, y repite; después hace `git add tests/golden/SOURCES.md` y reanuda al implementador.

- [ ] **Step 5: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1185 passed` y `All checks passed!`.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add tests/golden_tables.py tests/golden/SOURCES.md tests/test_golden_real.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test: golden debt and liabilities cells for Apple and Coca-Cola"
```

---

### Task 3: El estado presente de la empresa: recuento de acciones, último informe anual y cambios de base

Las métricas con cotización necesitan tres datos que `fetch` ya tiene a mano y hoy tira: (1) el **recuento de acciones de la portada** más reciente (10-K o 10-Q), con su fecha, para la capitalización; (2) la **fecha de presentación del último informe anual**, para que el LTM compruebe que el acumulado sigue al último ejercicio (Tarea 12); (3) el **registro de cambios de base contable**, que Plan 1 (decisión 14) dejó vacío: aquí se registra el de US GAAP que se puede detectar de forma fiable, la adopción de ASC 842 (arrendamientos), porque rompe la comparabilidad de las medias de activos y pasivos que la cruzan.

Tres decisiones, que van en «Decisiones fuera de la spec» del plan: (a) los datos se guardan en `company.detail` (`cover_count`, `last_annual`, `basis_events`) y no en tablas nuevas: son hechos de la última lectura, se reescriben en cada `fetch`; (b) un emisor con **varias clases de acciones** no tiene recuento utilizable: `companyfacts` no lleva los hechos con dimensión (comprobado con Alphabet: el concepto de la portada no está), y si lo llevara con varios valores en el mismo informe, `cover_count` dice `unresolved_classes` y la capitalización saldrá nula; (c) el evento ASC 842 se registra **solo si hay un año anterior con balance** en los datos (sin año anterior no hay nada que romper) y no se marca en las cifras: la marca vive en las medias que cruzan el cambio (Tarea 6), no en el balance del primer año ni del siguiente, que son comparables entre sí. ASC 606 (ingresos) y otros cambios no se detectan por etiquetas y quedan aplazados al Plan 4 (lectura de las políticas contables por la skill).

**Files:**
- Create: `src/valor/cover.py`, `src/valor/basis.py`
- Modify: `src/valor/pipeline.py`, `tests/golden_support.py`
- Test: `tests/test_cover.py`, `tests/test_basis.py`, `tests/test_pipeline_cli.py`, `tests/test_golden_real.py`

**Interfaces:**
- Consumes: `RawFact`, `COVER_CONCEPT`, `is_annual_form`, `is_annual_duration`, `ANNUAL_FORMS`, `YearLabels.label`, `Fact`; `tests/rawfacts.py` (`flow`, `inst`, `cover`, `run`).
- Produces: `cover_count(raw) -> dict` (`{"status": "ok", "shares", "as_of", "filed", "accession", "form"}`, o `status` `unresolved_classes` con `values`, o `not_available`); `last_annual_report(raw) -> dict | None` (`accession`, `filed`, `period_end`, `form`); `detect_basis_events(raw, labels, facts) -> list[dict]` (`id`, `first_fiscal_year`, `period_end`, `lines`, `evidence`); `BASIS_LINES`; en `company.detail`: `cover_count`, `last_annual`, `basis_events`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_cover.py`:

```python
from rawfacts import FILED, cover, flow

from valor.cover import cover_count, last_annual_report

M = 1_000_000


def test_the_latest_cover_count_wins_and_carries_its_filing_and_date():
    raw = [cover(100 * M, accn="A2020", filed=FILED[2020], fy=2020),
           cover(97 * M, accn="Q2-21", form="10-Q", filed="2022-05-01", fy=2022)]
    assert cover_count(raw) == {
        "status": "ok", "shares": str(97 * M), "as_of": "2022-05-01", "filed": "2022-05-01",
        "accession": "Q2-21", "form": "10-Q"}


def test_a_later_filing_beats_a_larger_accession_number():
    raw = [cover(100 * M, accn="Z-OLD", filed="2021-01-01"),
           cover(90 * M, accn="A-NEW", filed="2022-01-01")]
    assert cover_count(raw)["shares"] == str(90 * M)


def test_two_different_counts_in_the_latest_filing_are_unresolved_classes_not_a_total():
    raw = [cover(60 * M, accn="A1", filed="2022-01-01"), cover(40 * M, accn="A1",
                                                               filed="2022-01-01")]
    found = cover_count(raw)
    assert found["status"] == "unresolved_classes" and "shares" not in found
    assert found["values"] == [str(40 * M), str(60 * M)]


def test_the_same_count_repeated_in_one_filing_is_one_count():
    raw = [cover(5 * M, accn="A1", filed="2022-01-01"), cover(5 * M, accn="A1",
                                                              filed="2022-01-01")]
    assert cover_count(raw)["status"] == "ok"


def test_no_cover_count_is_said_not_guessed():
    assert cover_count([flow("Revenues", 2021, 1)]) == {"status": "not_available"}
    assert cover_count([cover(0, accn="A1", filed="2022-01-01")]) == {"status": "not_available"}


def test_the_last_annual_report_is_the_latest_original_not_an_amendment_or_a_10q():
    raw = [flow("Revenues", 2020, 1), flow("Revenues", 2021, 1),
           flow("Revenues", 2021, 1, accn="A2021/A", form="10-K/A", filed="2022-03-01"),
           flow("Revenues", 2022, 1, accn="Q-22", form="10-Q", filed="2022-05-01",
                start="2021-10-01", end="2022-03-31")]
    assert last_annual_report(raw) == {
        "accession": "A2021", "filed": FILED[2021], "period_end": "2021-09-30", "form": "10-K"}
    assert last_annual_report([raw[2]]) is None
```

Fichero `tests/test_basis.py`:

```python
from rawfacts import flow, inst, run

from valor.basis import BASIS_LINES, detect_basis_events

LEASE = "OperatingLeaseRightOfUseAsset"


def base(years=(2018, 2019, 2020, 2021)):
    raw = []
    for y in years:
        raw += [flow("Revenues", y, 100), inst("Assets", y, 500)]
    return raw


def events(raw):
    result = run(raw)
    return detect_basis_events(raw, result.labels, result.facts)


def test_the_first_year_with_operating_leases_on_the_balance_sheet_is_the_asc_842_year():
    raw = base() + [inst(LEASE, 2020, 10), inst(LEASE, 2021, 11),
                    inst("OperatingLeaseLiabilityNoncurrent", 2019, 9)]
    [event] = events(raw)
    assert (event["id"], event["first_fiscal_year"], event["period_end"]) == (
        "asc842", 2019, "2019-09-30")
    assert event["lines"] == list(BASIS_LINES["asc842"])
    assert "us-gaap:OperatingLeaseLiabilityNoncurrent" in event["evidence"]
    assert "A2019" in event["evidence"]


def test_the_year_is_the_filers_label_not_the_calendar_year_of_the_date():
    raw = base()
    raw += [inst(LEASE, 2020, 10, end="2020-09-26", fy=2020)]
    [event] = events(raw)
    assert event["first_fiscal_year"] == 2020 and event["period_end"] == "2020-09-26"


def test_no_operating_lease_tags_means_no_event():
    assert events(base()) == []


def test_a_company_whose_first_year_is_already_on_the_new_basis_has_nothing_to_break():
    raw = base((2020, 2021)) + [inst(LEASE, 2020, 10), inst(LEASE, 2021, 11)]
    assert events(raw) == []


def test_only_annual_reports_count_not_an_8k_or_a_10q():
    raw = base() + [inst(LEASE, 2019, 10, form="8-K"), inst(LEASE, 2019, 10, form="10-Q"),
                    inst(LEASE, 2021, 11)]
    [event] = events(raw)
    assert event["first_fiscal_year"] == 2021


def test_the_lines_the_event_names_are_chart_lines_that_hold_leases_inside():
    from valor.chart import load_chart

    ids = set(load_chart().ids())
    assert set(BASIS_LINES["asc842"]) <= ids
    assert {"total_assets", "total_liabilities", "total_current_liabilities"} <= set(
        BASIS_LINES["asc842"])
    assert "equity_attrib" not in BASIS_LINES["asc842"]
```

En `tests/test_pipeline_cli.py`, añade al final:

```python


def test_fetch_records_the_present_of_the_company_for_the_market_metrics(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    from pathlib import Path

    from valor.store import Store

    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    try:
        detail = store.company("ACME").detail
    finally:
        store.close()
    assert detail["last_annual"] == {"accession": ACCN[2021], "filed": FILED[2021],
                                     "period_end": "2021-09-30", "form": "10-K"}
    assert detail["cover_count"] == {"status": "not_available"}
    assert detail["basis_events"] == []
```

En `tests/golden_support.py`, añade al final:

```python


def stored_company(data_dir: Path, ref: str):
    from valor.cli import build_context
    from valor.config import load_config

    ctx = build_context(load_config({"VALOR_DATA_DIR": str(data_dir), "VALOR_OFFLINE": "1"}))
    try:
        return ctx.store.company(ref)
    finally:
        ctx.store.close()
```

En `tests/test_golden_real.py`, sustituye:

```python
    gaps_of,
    golden_cache,
    stored_facts,
)
```

por:

```python
    gaps_of,
    golden_cache,
    stored_company,
    stored_facts,
)
```

En `tests/test_golden_real.py`, añade al final:

```python


def test_the_real_companies_record_their_cover_count_their_last_10k_and_their_asc_842_year(
        capsys, tmp_path):
    """Apple adopted ASC 842 on the first day of fiscal 2020 (its first balance sheet with
    operating-lease right-of-use assets is September 2020); Coca-Cola adopted it on 1 January
    2019. Both are in the filings, not in a list."""
    for ticker, first_year, period_end in (("AAPL", 2020, "2020-09-26"),
                                           ("KO", 2019, "2019-12-31")):
        data = tmp_path / ticker
        data.mkdir()
        fetch_and_read(capsys, data, golden_cache(ticker), ticker)
        detail = stored_company(data, ticker).detail
        [event] = detail["basis_events"]
        assert (event["id"], event["first_fiscal_year"], event["period_end"]) == (
            "asc842", first_year, period_end)
        assert detail["cover_count"]["status"] == "ok"
        assert Decimal(detail["cover_count"]["shares"]) > 10**9
        assert detail["last_annual"]["form"] == "10-K"
        assert detail["last_annual"]["filed"] <= "2026-10-21"
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_cover.py tests/test_basis.py -q
.venv/bin/python -m pytest tests/test_pipeline_cli.py tests/test_golden_real.py -q
```

Esperado: error de recolección con `ModuleNotFoundError: No module named 'valor.cover'` (la primera orden) y `2 failed` (la segunda), ambas con `KeyError`: `'last_annual'` en la prueba de Acme y `'basis_events'` en la de las empresas reales, porque `fetch` aún no guarda los tres campos.

- [ ] **Step 3: Implementar**

Fichero `src/valor/cover.py`:

```python
"""What the most recent filings say about the present: the cover share count and the last
annual report. Both are facts of the last read, rewritten by every ``fetch``."""

from __future__ import annotations

from typing import Any

from valor.periods import is_annual_duration
from valor.sec.client import ANNUAL_FORMS
from valor.sec.facts import RawFact
from valor.splits import COVER_CONCEPT


def cover_count(raw: list[RawFact]) -> dict[str, Any]:
    """The share count on the cover of the latest filing that has one (10-K or 10-Q).

    Two different counts in that filing are share classes the data do not label: the total is
    not guessed (``unresolved_classes``), so the market capitalisation comes out null. An issuer
    whose cover count is dimensional (Alphabet) has none at all in ``companyfacts``.
    """
    covers = [f for f in raw if f.concept == COVER_CONCEPT and f.unit == "shares" and f.value > 0]
    if not covers:
        return {"status": "not_available"}
    latest = max(covers, key=lambda f: (f.filed, f.accession))
    same = [f for f in covers if f.accession == latest.accession]
    values = sorted({f.value for f in same})
    found: dict[str, Any] = {
        "as_of": max(f.end for f in same).isoformat(), "filed": latest.filed.isoformat(),
        "accession": latest.accession, "form": latest.form}
    if len(values) > 1:
        return {"status": "unresolved_classes", "values": [str(v) for v in values], **found}
    return {"status": "ok", "shares": str(values[0]), **found}


def last_annual_report(raw: list[RawFact]) -> dict[str, Any] | None:
    """The latest original annual report (amendments and 10-Qs do not count), or None."""
    annual = [f for f in raw if f.form in ANNUAL_FORMS]
    flows = [f for f in annual if is_annual_duration(f.start, f.end)]
    if not flows:
        return None
    latest = max(flows, key=lambda f: (f.filed, f.accession))
    of_filing = [f for f in flows if f.accession == latest.accession]
    return {"accession": latest.accession, "filed": latest.filed.isoformat(),
            "period_end": max(f.end for f in of_filing).isoformat(), "form": latest.form}
```

Fichero `src/valor/basis.py`:

```python
"""The register of accounting-basis changes that break the comparability of an average.

Only what the tags show reliably is detected here: the adoption of ASC 842 (operating leases on
the balance sheet), whose first balance sheet is the first one with an operating-lease asset or
liability. The comparatives are not restated (modified retrospective), so the year before has
the old basis and the average of the two straddles the change. Other changes (ASC 606, IFRS 16,
IFRS 15) are not tagged as such and are registered by later plans.
"""

from __future__ import annotations

from typing import Any

from valor.model import Fact
from valor.periods import YearLabels, is_annual_form
from valor.sec.facts import RawFact

ASC842_CONCEPTS = (
    "us-gaap:OperatingLeaseRightOfUseAsset",
    "us-gaap:OperatingLeaseLiability",
    "us-gaap:OperatingLeaseLiabilityNoncurrent",
    "us-gaap:OperatingLeaseLiabilityCurrent",
)

# The balance lines that start to include operating leases (an asset and a liability each).
BASIS_LINES: dict[str, tuple[str, ...]] = {
    "asc842": ("total_assets", "other_noncurrent_assets", "total_current_liabilities",
               "other_current_liabilities", "other_noncurrent_liabilities", "total_liabilities",
               "total_liabilities_and_equity"),
}


def detect_basis_events(raw: list[RawFact], labels: YearLabels,
                        facts: list[Fact]) -> list[dict[str, Any]]:
    """The events found in the annual reports, only when an earlier year with a balance sheet
    exists to be compared with."""
    tagged = [f for f in raw if f.concept in ASC842_CONCEPTS and f.start is None
              and is_annual_form(f.form)]
    if not tagged:
        return []
    first = min(tagged, key=lambda f: (f.end, f.filed, f.concept))
    year = labels.label(first.end)[0]
    earlier = [f for f in facts if f.line_item == "total_assets" and f.fiscal_year < year
               and f.value is not None]
    if not earlier:
        return []
    return [{"id": "asc842", "first_fiscal_year": year, "period_end": first.end.isoformat(),
             "lines": list(BASIS_LINES["asc842"]),
             "evidence": f"{first.concept} first tagged at {first.end.isoformat()} in "
                         f"{first.accession}"}]
```

En `src/valor/pipeline.py`, sustituye:

```python
from valor.chart import Chart, Mapping
from valor.derive import derive
```

por:

```python
from valor.basis import detect_basis_events
from valor.chart import Chart, Mapping
from valor.cover import cover_count, last_annual_report
from valor.derive import derive
```

En `src/valor/pipeline.py`, sustituye:

```python
            "currency_tie": list(result.currency_tie),
        }))
```

por:

```python
            "currency_tie": list(result.currency_tie),
            "cover_count": cover_count(raw_all), "last_annual": last_annual_report(raw_all),
            "basis_events": detect_basis_events(raw_all, result.labels, facts),
        }))
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1199 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

Ejecuta:

```bash
git add src/valor/cover.py src/valor/basis.py src/valor/pipeline.py tests/test_cover.py tests/test_basis.py tests/test_pipeline_cli.py tests/golden_support.py tests/test_golden_real.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: record cover share count, last annual report and ASC 842 basis event"
```

---

### Task 4A: Esquema v2 (cotizaciones y tipos de cambio) y la clave de Alpha Vantage

Primera de las tres partes del trabajo de cotización (4A el almacenamiento y la clave, 4B el módulo `quote`, 4C la orden `valor quote`). Esta parte no toca la red: añade el **esquema v2** del almacén (tablas `quote` y `fx_rate`; la segunda la usa la Tarea 5), la fila `QuoteRow` con sus dos métodos, y la **clave** de Alpha Vantage como configuración. La clave vive en `~/.config/valor/config.toml` como `alpha_vantage_key` (nivel superior) o en la variable `VALOR_ALPHAVANTAGE_KEY` (la variable gana); es un secreto: queda fuera de `repr`, **nadie la imprime ni la lee en voz alta**, y las pruebas usan la cadena `SECRETKEY`. Una fila de `quote` no se actualiza nunca: la cotización vigente es la última fila, también cuando falló (precio nulo), para que no haya salto silencioso al precio anterior.

**Files:**
- Create: `tests/test_quote_key.py`
- Modify: `src/valor/config.py`, `src/valor/store.py`, `tests/test_store.py`
- Test: `tests/test_store.py`, `tests/test_quote_key.py`

**Interfaces:**
- Consumes: `Config`, `load_config` (`config.py`); `Store`, `Company`.
- Produces: `Config.alpha_vantage_key`; en `store.py`, `SCHEMA_V2` (`MIGRATIONS` pasa a dos entradas), `QuoteRow(company_id, fetched_at, status, price, currency, price_date, adr_ratio, detail)`, `Store.add_quote(row)`, `Store.latest_quote(company_id) -> QuoteRow | None`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_quote_key.py`:

```python
from valor.config import load_config

KEY = "SECRETKEY"


def test_the_key_comes_from_the_environment_or_the_config_file_and_is_never_shown(tmp_path):
    cfg = load_config({"VALOR_DATA_DIR": str(tmp_path), "VALOR_ALPHAVANTAGE_KEY": KEY},
                      tmp_path / "none.toml")
    assert cfg.alpha_vantage_key == KEY and KEY not in repr(cfg)
    path = tmp_path / "config.toml"
    path.write_text('alpha_vantage_key = "FROMFILE"\n')
    assert load_config({"VALOR_DATA_DIR": str(tmp_path)}, path).alpha_vantage_key == "FROMFILE"
    assert load_config({"VALOR_DATA_DIR": str(tmp_path), "VALOR_ALPHAVANTAGE_KEY": KEY},
                       path).alpha_vantage_key == KEY
    assert load_config({"VALOR_DATA_DIR": str(tmp_path)}, tmp_path / "none.toml"
                       ).alpha_vantage_key is None
```

En `tests/test_store.py`, sustituye:

```python
    assert s.schema_version == len(store_module.MIGRATIONS) == 1
```

por:

```python
    assert s.schema_version == len(store_module.MIGRATIONS) == 2
```

En `tests/test_store.py`, sustituye:

```python
    first = Store(path)  # version 1, as an earlier plan would have left it
```

por:

```python
    first = Store(path)  # the current version; a later plan will add the next migration
```

En `tests/test_store.py`, sustituye:

```python
    assert upgraded.schema_version == 2
```

por:

```python
    assert upgraded.schema_version == 3
```

En `tests/test_store.py`, sustituye:

```python
    assert Store(path).schema_version == 2  # and a second open does not migrate again
```

por:

```python
    assert Store(path).schema_version == 3  # and a second open does not migrate again
```

En `tests/test_store.py`, sustituye (con dos migraciones, la base que crea la línea 175 ya está en la versión 2: `[:1]` más `good` no migraría nada al reabrir y la prueba dejaría de ejercer el `rollback` de `Store.__init__`; con `[:-1]` la migración buena es la tercera):

```python
    monkeypatch.setattr(store_module, "MIGRATIONS", [*store_module.MIGRATIONS[:1], good])
```

por:

```python
    monkeypatch.setattr(store_module, "MIGRATIONS", [*store_module.MIGRATIONS[:-1], good])
```

En `tests/test_store.py`, sustituye:

```python
    assert reopened.schema_version == 2
```

por:

```python
    assert reopened.schema_version == 3
```

En `tests/test_store.py`, añade al final:

```python


def test_a_database_left_at_version_1_by_plan_1_is_upgraded_with_the_quote_and_fx_tables(
        tmp_path):
    path = tmp_path / "plan1.sqlite"
    raw = sqlite3.connect(path)
    raw.executescript(store_module.SCHEMA_V1 + "PRAGMA user_version = 1;")
    raw.execute("INSERT INTO company (company_id, name, ticker) VALUES ('sec:1', 'Old', 'OLD')")
    raw.commit()
    raw.close()
    upgraded = Store(path)
    assert upgraded.schema_version == 2 and upgraded.company("OLD").name == "Old"
    upgraded.conn.execute("SELECT price FROM quote")
    upgraded.conn.execute("SELECT rate FROM fx_rate")
    upgraded.close()


def test_a_quote_round_trips_with_its_decimals_and_the_latest_one_wins(store):
    cid = "sec:0000320193"
    older = QuoteRow(cid, "2026-10-20T10:00:00+00:00", "agreed", Decimal("150.25"), "USD",
                     "2026-10-19", detail={"sources": {"alphavantage": {"price": "150.25"}}})
    newer = QuoteRow(cid, "2026-10-21T10:00:00+00:00", "single_source",
                     detail={"errors": {"alphavantage": "HTTP 429"}})
    store.add_quote(older)
    assert store.latest_quote(cid) == older
    assert isinstance(store.latest_quote(cid).price, Decimal)
    store.add_quote(newer)
    assert store.latest_quote(cid) == newer  # a failure is the latest quote: no silent fallback
    assert store.latest_quote(cid).price is None
    assert store.latest_quote("sec:nobody") is None


def test_an_adr_ratio_round_trips_as_a_decimal(store):
    cid = "sec:0000320193"
    row = QuoteRow(cid, "2026-10-21T10:00:00+00:00", "manual", Decimal("30"), "USD",
                   "2026-10-20", Decimal("3"))
    store.add_quote(row)
    assert store.latest_quote(cid).adr_ratio == Decimal("3")
```

En `tests/test_store.py`, sustituye:

```python
from valor.store import Company, Store, StoreError
```

por:

```python
from valor.store import Company, QuoteRow, Store, StoreError
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_store.py tests/test_quote_key.py -q
```

Esperado: error de recolección en `tests/test_store.py` (`ImportError: cannot import name 'QuoteRow' from 'valor.store'`) y `AttributeError: 'Config' object has no attribute 'alpha_vantage_key'` en la prueba de la clave.

- [ ] **Step 3: Implementar**

En `src/valor/config.py`, sustituye:

```python
from dataclasses import dataclass
from pathlib import Path
```

por:

```python
from dataclasses import dataclass, field
from pathlib import Path
```

En `src/valor/config.py`, sustituye:

```python
    sec_user_agent: str | None = None
    offline: bool = False
```

por:

```python
    sec_user_agent: str | None = None
    offline: bool = False
    # The Alpha Vantage key (decision 0001). A secret: out of ``repr`` so no log or traceback shows it.
    alpha_vantage_key: str | None = field(default=None, repr=False)
```

En `src/valor/config.py`, sustituye:

```python
    """Environment wins over the config file. Keys: sec_user_agent, data_dir, offline."""
```

por:

```python
    """Environment wins over the config file. Keys: sec_user_agent, data_dir, offline,
    alpha_vantage_key (environment: ``VALOR_ALPHAVANTAGE_KEY``)."""
```

En `src/valor/config.py`, sustituye:

```python
    offline = _parse_offline(env.get("VALOR_OFFLINE"), file_values.get("offline"))
    return Config(
```

por:

```python
    offline = _parse_offline(env.get("VALOR_OFFLINE"), file_values.get("offline"))
    key = env.get("VALOR_ALPHAVANTAGE_KEY") or file_values.get("alpha_vantage_key")
    return Config(
        alpha_vantage_key=str(key) if key else None,
```

En `src/valor/store.py`, sustituye:

```python
from dataclasses import dataclass
```

por:

```python
from dataclasses import dataclass, field
```

En `src/valor/store.py`, sustituye:

```python
MIGRATIONS: list[str] = [SCHEMA_V1]
```

por:

```python
# Plan 2: market data, written by `valor quote` and `valor fx` and read by the metrics. A quote row
# is never updated: the latest fetch is the current quote, even when it failed (price NULL).
SCHEMA_V2 = """
CREATE TABLE IF NOT EXISTS quote (
    company_id TEXT NOT NULL REFERENCES company(company_id),
    fetched_at TEXT NOT NULL,
    status TEXT NOT NULL,
    price TEXT,
    currency TEXT,
    price_date TEXT,
    adr_ratio TEXT,
    detail TEXT NOT NULL DEFAULT '{}',
    PRIMARY KEY (company_id, fetched_at)
);
-- ECB reference rates: units of ``currency`` per 1 EUR, one row per business day.
CREATE TABLE IF NOT EXISTS fx_rate (
    currency TEXT NOT NULL,
    rate_date TEXT NOT NULL,
    rate TEXT NOT NULL,
    fetched_on TEXT NOT NULL,
    PRIMARY KEY (currency, rate_date)
);
"""

MIGRATIONS: list[str] = [SCHEMA_V1, SCHEMA_V2]
```

En `src/valor/store.py`, sustituye:

```python
class Store:
    def __init__(self, path: Path | str):
```

por:

```python
@dataclass(frozen=True)
class QuoteRow:
    """One fetch of a share price. ``price`` is per ordinary share, in major currency units
    (pounds, not pence), after the ADR ratio; it is None when the fetch gave no checked price."""

    company_id: str
    fetched_at: str  # ISO timestamp, UTC
    status: str  # agreed | manual | disagree | single_source | unavailable
    price: Decimal | None = None
    currency: str | None = None
    price_date: str | None = None
    adr_ratio: Decimal | None = None
    detail: dict[str, Any] = field(default_factory=dict)


class Store:
    def __init__(self, path: Path | str):
```

En `src/valor/store.py`, sustituye:

```python
        rows = self.conn.execute(
            "SELECT * FROM gap WHERE company_id = ? ORDER BY concept, period_end", (company_id,)
        ).fetchall()
        return [dict(r) for r in rows]
```

por:

```python
        rows = self.conn.execute(
            "SELECT * FROM gap WHERE company_id = ? ORDER BY concept, period_end", (company_id,)
        ).fetchall()
        return [dict(r) for r in rows]

    # ---- quotes ----------------------------------------------------------------------------

    def add_quote(self, q: QuoteRow) -> None:
        with self.transaction() as db:
            db.execute(
                """INSERT OR REPLACE INTO quote (company_id, fetched_at, status, price, currency,
                       price_date, adr_ratio, detail) VALUES (?,?,?,?,?,?,?,?)""",
                (q.company_id, q.fetched_at, q.status,
                 None if q.price is None else format(q.price, "f"), q.currency, q.price_date,
                 None if q.adr_ratio is None else format(q.adr_ratio, "f"),
                 json.dumps(q.detail, default=str, sort_keys=True)))

    def latest_quote(self, company_id: str) -> QuoteRow | None:
        """The most recent fetch, whatever its outcome: a failed one is not skipped."""
        row = self.conn.execute(
            "SELECT * FROM quote WHERE company_id = ? ORDER BY fetched_at DESC LIMIT 1",
            (company_id,)).fetchone()
        if row is None:
            return None
        return QuoteRow(
            row["company_id"], row["fetched_at"], row["status"],
            None if row["price"] is None else Decimal(row["price"]), row["currency"],
            row["price_date"], None if row["adr_ratio"] is None else Decimal(row["adr_ratio"]),
            json.loads(row["detail"]))
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1203 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

Ejecuta:

```bash
git add src/valor/config.py src/valor/store.py tests/test_store.py tests/test_quote_key.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: schema v2 (quote and FX tables) and the Alpha Vantage key"
```

---

### Task 4B: El módulo `quote` (Alpha Vantage, cierre de la última sesión completa)

La regla de la spec (fuente 4) es que **dos fuentes gratuitas independientes tienen que coincidir** dentro del 1 %; si no, la cotización es nula y Josemi puede dar precio y fecha a mano, que queda marcado como dato suyo. La decisión 0001 de Plan 1 (el *spike* de cotizaciones, ya ejecutado) **excluyó Yahoo y Nasdaq** (sus condiciones prohíben el acceso automatizado) y Twelve Data gratuito (solo para pruebas): la única fuente cuyas condiciones permiten un uso personal automatizado es **Alpha Vantage** con clave gratuita (`VALOR_ALPHAVANTAGE_KEY` o `alpha_vantage_key` en el fichero de configuración; 25 peticiones al día, solo uso personal y sin publicar), y solo para EE. UU., Reino Unido (`.LON`) y Alemania (`.DEX`). Hoy hay, pues, **una sola fuente permitida**. **Josemi decidió el 2026-10-21 aceptar una sola fuente (Alpha Vantage) con confirmación a mano, con tres condiciones** que este plan convierte en código y en documentación: (1) la cotización tiene que ser **correcta**: por eso el precio de Alpha Vantage no vale hasta que Josemi lo confirma contra una fuente **independiente** (Google Finance o su bróker) y la confirmación no puede ser un eco del mismo número; (2) ninguna fuente de datos ni de precios tiene vínculo con un asesor, un banco ni un bróker de Josemi: el uso es personal; (3) el uso es solo personal y no se publica nada de lo que devuelve. Esta tarea implementa el módulo `quote` y la herramienta de captura (sobre el esquema y la clave de la 4A); la 4C añade la orden `valor quote`. La regla de dos fuentes (1 % de tolerancia, GBX frente a GBP, ADR, discrepancia) sigue implementada y probada para cuando exista la segunda.

Decisiones, que van en «Decisiones fuera de la spec»:

(a) **`valor quote` es una orden de escritura aparte de `fetch`**: las lecturas (`metrics`, `latest`, `graham`, `compare`, `report-tables`) no tocan nunca la red; leen la última fila de `quote`. (b) **Un fallo escribe una fila nula** (`unavailable`, `single_source` o `disagree`, con el motivo y el error de cada fuente): no hay salto silencioso al precio anterior, porque `latest_quote` devuelve siempre la fila más reciente. (c) **Sin caché de disco**: una cotización es de ahora, y la clave viaja en la URL, así que no se escribe en la caché de `CachedFetcher` (que guarda la URL en su `.meta.json`); la petición se hace con `httpx` directamente y **ningún error contiene la URL ni la clave** (solo el tipo de fallo y el código HTTP; además, cada error guardado pasa por una redacción que tacha la clave). La clave vive en `~/.config/valor/config.toml` como `alpha_vantage_key` (nivel superior) o en `VALOR_ALPHAVANTAGE_KEY`, y la persona que ejecuta el plan la pone; **nadie la imprime ni la lee en voz alta**: las pruebas usan la cadena `SECRETKEY`.

(d) **El precio es el cierre de la última sesión completada, con su fecha, de `TIME_SERIES_DAILY`** (clave gratuita, `outputsize=compact`: 100 barras sin ajustar, que es lo que se negoció). **Nunca** el `price` de `GLOBAL_QUOTE`, que durante la sesión es el último cruce, es decir un precio intradía mezclado con las cuentas de un ejercicio cerrado. Alpha Vantage actualiza la barra del día en curso mientras el mercado está abierto, así que la barra de una sesión que aún no ha terminado (hora de Nueva York, antes de las 16:30; los 30 minutos son margen sobre el cierre de las 16:00) **se descarta y se dice** (`dropped_incomplete`), y el cierre que sale es el de la sesión anterior. (e) **Si la clave gratuita no puede pedir esa serie** (Alpha Vantage responde 200 con un `Information` que habla de un *premium endpoint*), la cotización cae a `GLOBAL_QUOTE` pero usando solo su `previous close`, con la fecha de la sesión laborable anterior al «último día de negociación» (el JSON no data el cierre previo: un festivo de por medio lo retrasaría, y la confirmación a mano compara fechas y no da por buena una distinta), y la nota `notes` del detalle lo dice. Un límite de peticiones **no** activa la caída (gastaría otra de las 25 peticiones del día): es `unavailable`. **Incertidumbre declarada:** cuando se escribió este plan no se ha podido probar con una clave gratuita real que `TIME_SERIES_DAILY` con `outputsize=compact` esté en el plan gratuito (la documentación lo da por gratuito y la clave `demo` lo sirve para IBM); que `outputsize=full` y `TIME_SERIES_DAILY_ADJUSTED` sean de pago se cree, no se ha comprobado; y el texto exacto de las negativas está recordado, no capturado. El primer `valor quote` con la clave real lo zanja, y por eso la caída existe.

(f) **Sin la llamada `SPLITS`.** La versión anterior de este plan pedía el historial de splits como segunda petición, para negarse a mezclar cifras por acción con un precio de otra base. `TIME_SERIES_DAILY` no ajustado no trae coeficientes de split (el ajustado se cree de pago), y la segunda petición se gastaba con cada cotización (la cuota es de 25 al día); el plan se queda con la detección que ya tiene el Plan 1 (`share_count_check`, que compara el recuento de la portada con las acciones del informe y salta con cocientes de 1,4 o más) y declara su límite en la Tarea 10: **un split posterior al último documento presentado, o uno de cociente menor que 1,4 (un 5 por 4), no se ve.** (g) **Confirmación a mano contra una fuente independiente** (`confirm_by_hand`): quien confirma teclea el cierre que **lee él** en otra fuente, con su fecha y su moneda y el nombre de esa fuente (`--source`, obligatorio); el motor lo compara con el cierre de Alpha Vantage guardado (misma fecha y misma moneda, tolerancia del 1 %); si coincide, la cotización es la cifra **tecleada** (no la de Alpha Vantage) y la comparación queda en `detail.confirmation`; si difiere, es `disagree` y no hay precio; si Alpha Vantage no tiene cifra comparable (otra fecha, otra moneda, sin clave, sin conexión), es un precio de Josemi sin comprobar, y lo dice. El texto de ayuda de la orden **no repite la cifra de Alpha Vantage** (4C), para que confirmar no sea copiarla.

(h) **Alpha Vantage no dice la moneda**: para un símbolo de EE. UU. se toma `USD` (anotado en `detail.sources.alphavantage.currency_assumed`); Reino Unido (¿peniques o libras?) y Alemania no se consultan en el Plan 2, que es solo EE. UU.: la unidad de Londres y el símbolo de las clases (`BRK-B`) necesitan una comprobación en vivo con clave y quedan para el Plan 5, así que un ticker que no sea de 1 a 5 letras da `symbol_not_mapped` y se usa `--price`. (i) El *modo sin conexión* (`VALOR_OFFLINE=1`) **no pide cotizaciones**: guarda una fila `unavailable` con el motivo `offline`, para que ninguna prueba toque la red por descuido. (j) Una fuente que no dice la moneda no contradice a la que sí la dice; `GBp`/`GBX`/`GBx` pasan a libras antes de comparar y cualquier otro código que no sean tres mayúsculas se rechaza. (k) La hora de Nueva York sale de `zoneinfo` (biblioteca estándar); en un sistema sin base de datos de zonas horarias (Windows) haría falta el paquete `tzdata`, que aquí no se añade porque el plan corre en Linux.

**Files:**
- Create: `src/valor/quote.py`, `tools/capture_quotes.py`, `tests/test_quote.py`, `tests/test_quote_real.py`, `tests/golden/quotes/` (lo escribe la herramienta)
- Modify: `docs/decisions/0001-quote-sources.md` (lo que implementa el Plan 2)
- Test: `tests/test_quote.py`, `tests/test_quote_real.py`

**Interfaces:**
- Consumes: `Config.alpha_vantage_key` (4A, solo lo usa la 4C).
- Produces: en `quote.py`, `SourceQuote`, `Decision`, `QuoteError`, `PremiumEndpoint`, `session_is_complete(day, at)`, `parse_alphavantage_daily(body, currency, at)`, `parse_alphavantage_previous_close(body, currency)`, `av_symbol`, `to_major`, `decide(quotes, adr_ratio=None)`, `manual_quote(price, price_date, currency, adr_ratio=None)`, `confirm_by_hand(price, price_date, currency, source, seen, adr_ratio=None) -> (Decision, dict)`, `fetch_quote(ticker, key, *, adr_ratio=None, offline=False, get=None, at=None) -> (Decision, dict)`, `http_get(url)`, `now()`, `URL_AV`. Estados de una cotización: `agreed`, `manual`, `disagree`, `single_source`, `unavailable`. `detail` de una fila: `sources` (lo que dijo cada fuente: `price`, `currency`, `price_date`, `price_kind`, `endpoint`), `errors`, `notes`, `reason`, y en las manuales `given_by` y `confirmation`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Ejecuta:

```bash
mkdir -p tools
```

Fichero `tools/capture_quotes.py`:

```python
"""Capture real quote responses, once, for the shape tests of tests/test_quote_real.py.

    python tools/capture_quotes.py

Needs the network. It uses Alpha Vantage's public ``demo`` key, which answers for IBM only, so no
personal key is ever involved and nothing secret is written. Writes tests/golden/quotes/* and
CAPTURED.txt (one line per file: name and capture date). A file already there is kept;
``--refresh`` captures everything again. An answer that is a refusal (``Information``, ``Note``)
is not written. The responses change every day (and the demo key may serve a frozen sample); the
tests assert only what cannot change (shape), never a price. Recapture only when a source changes
its format. A real free key is NOT used here: whether the free tier serves ``TIME_SERIES_DAILY``
with ``outputsize=compact`` is settled by the first ``valor quote`` with Josemi's key.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import httpx

from valor.quote import URL_AV

OUT = Path(__file__).resolve().parent.parent / "tests" / "golden" / "quotes"
CAPTURED = OUT / "CAPTURED.txt"
CASES = {
    "IBM-alphavantage-daily.json":
        f"{URL_AV}?function=TIME_SERIES_DAILY&symbol=IBM&outputsize=compact&apikey=demo",
    "IBM-alphavantage-quote.json": f"{URL_AV}?function=GLOBAL_QUOTE&symbol=IBM&apikey=demo",
}


def main(argv: list[str]) -> int:
    """Capture what is missing; ``--refresh`` captures everything again."""
    refresh = "--refresh" in argv
    OUT.mkdir(parents=True, exist_ok=True)
    stamps = CAPTURED.read_text().splitlines() if CAPTURED.is_file() else []
    dates = dict(line.split() for line in stamps if line.strip())
    for name, url in CASES.items():
        if (OUT / name).is_file() and not refresh:
            print(f"{name}: kept")
            continue
        r = httpx.get(url, timeout=30, follow_redirects=True)
        if r.status_code != 200:
            print(f"{name}: HTTP {r.status_code}", file=sys.stderr)
            return 1
        if b'"Information"' in r.content or b'"Note"' in r.content:
            print(f"{name}: the source refused the request (not written)", file=sys.stderr)
            return 1
        (OUT / name).write_bytes(r.content)
        dates[name] = date.today().isoformat()
        print(f"{name}: {len(r.content)} bytes")
    CAPTURED.write_text("".join(f"{name} {day}\n" for name, day in sorted(dates.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```


Fichero `tests/test_quote.py`:

```python
import json
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from valor.quote import (
    PremiumEndpoint,
    QuoteError,
    SourceQuote,
    av_symbol,
    confirm_by_hand,
    decide,
    fetch_quote,
    http_get,
    manual_quote,
    parse_alphavantage_daily,
    parse_alphavantage_previous_close,
    session_is_complete,
    to_major,
)

D = date.fromisoformat
KEY = "SECRETKEY"
# 2026-10-21 is a Wednesday, and New York is on summer time (UTC-4) until 1 November.
AFTER_CLOSE = datetime(2026, 10, 21, 22, 0, tzinfo=UTC)  # 18:00 in New York
MIDSESSION = datetime(2026, 10, 21, 16, 0, tzinfo=UTC)  # 12:00 in New York
TWO_DAYS = (("2026-10-19", "148.00"), ("2026-10-20", "150.25"))
# The wording of the two refusals is recalled from Alpha Vantage's documentation, not captured.
PREMIUM = json.dumps({"Information": "Thank you for using Alpha Vantage! This is a premium "
                      "endpoint. You may subscribe to any of the premium plans at "
                      "https://www.alphavantage.co/premium/ to instantly unlock all premium "
                      "endpoints"}).encode()
RATE_LIMIT = json.dumps({"Information": "Thank you for using Alpha Vantage! Our standard API "
                         "rate limit is 25 requests per day. Please subscribe to any of the "
                         "premium plans at https://www.alphavantage.co/premium/ to instantly "
                         "remove all daily rate limits."}).encode()


def av_daily(*bars, symbol="X"):
    """A TIME_SERIES_DAILY answer (compact, raw as-traded): ``bars`` are (day, close) pairs."""
    series = {day: {"1. open": close, "2. high": close, "3. low": close, "4. close": close,
                    "5. volume": "1"} for day, close in sorted(bars, reverse=True)}
    meta = {"1. Information": "Daily Prices (open, high, low, close) and Volumes",
            "2. Symbol": symbol, "3. Last Refreshed": max(day for day, _ in bars),
            "4. Output Size": "Compact", "5. Time Zone": "US/Eastern"}
    return json.dumps({"Meta Data": meta, "Time Series (Daily)": series}).encode()


def av_quote(latest="2026-10-20", previous="148.00", price="150.25", symbol="X"):
    """A GLOBAL_QUOTE answer: its ``price`` can be intraday and is never the quote."""
    block = {"01. symbol": symbol, "02. open": "1", "05. price": price, "06. volume": "1",
             "07. latest trading day": latest, "08. previous close": previous}
    return json.dumps({"Global Quote": block}).encode()


def q(source, price, currency="USD", day="2026-10-20"):
    return SourceQuote(source, Decimal(price), currency, D(day))


# ---- the daily series: the close of the last completed session ---------------------------------


def test_the_close_of_the_last_completed_session_is_read_with_its_date():
    got = parse_alphavantage_daily(av_daily(*TWO_DAYS), "USD", AFTER_CLOSE)
    assert (got.source, got.price, got.currency, got.price_date) == (
        "alphavantage", Decimal("150.25"), "USD", D("2026-10-20"))
    assert got.detail["endpoint"] == "TIME_SERIES_DAILY" and got.detail["symbol"] == "X"
    assert got.detail["price_kind"] == "close of the last completed session"
    assert got.detail["currency_assumed"] == "US listing" and got.detail["dropped_incomplete"] is None


def test_the_bar_of_a_session_that_is_still_open_is_dropped_and_said():
    bars = (*TWO_DAYS, ("2026-10-21", "151.10"))
    during = parse_alphavantage_daily(av_daily(*bars), "USD", MIDSESSION)
    assert (during.price, during.price_date) == (Decimal("150.25"), D("2026-10-20"))
    assert during.detail["dropped_incomplete"] == "2026-10-21"
    after = parse_alphavantage_daily(av_daily(*bars), "USD", AFTER_CLOSE)
    assert (after.price, after.price_date) == (Decimal("151.10"), D("2026-10-21"))
    assert after.detail["dropped_incomplete"] is None


@pytest.mark.parametrize("minute, complete", [(29, False), (30, True)])
def test_a_session_is_complete_from_half_past_four_in_new_york(minute, complete):
    at = datetime(2026, 10, 21, 20, minute, tzinfo=UTC)  # 16:29 / 16:30 in New York
    assert session_is_complete(D("2026-10-21"), at) is complete


def test_a_past_day_is_complete_and_a_future_day_is_not():
    assert session_is_complete(D("2026-10-20"), MIDSESSION) is True
    assert session_is_complete(D("2026-10-22"), AFTER_CLOSE) is False


def test_on_a_weekend_the_friday_bar_is_the_last_completed_one():
    bars = (("2026-10-22", "1.0"), ("2026-10-23", "2.5"))  # Thursday and Friday
    saturday = datetime(2026, 10, 24, 12, 0, tzinfo=UTC)
    got = parse_alphavantage_daily(av_daily(*bars), "USD", saturday)
    assert (got.price, got.price_date) == (Decimal("2.5"), D("2026-10-23"))


@pytest.mark.parametrize("body, why", [
    (b"not json", "not JSON"),
    (b'{"Time Series (Daily)": {}}', "no daily series"),
    (b"{}", "no daily series"),
    (RATE_LIMIT, "information: .*rate limit"),
    (json.dumps({"Error Message": "Invalid API call."}).encode(), "error message: Invalid API"),
    (av_daily(("2026-10-20", "0.0000")), "not positive"),
    (av_daily(("2026-10-20", "NaN")), "not positive"),
    (av_daily(("2026-10-20", "Infinity")), "not positive"),
    (av_daily(("2026-10-20", "abc")), "unreadable"),
    (av_daily(("20-10-2026", "10")), "unreadable"),
    (av_daily(("2026-10-21", "10")), "no completed session")])
def test_an_unreadable_or_refused_answer_is_an_error_not_a_price(body, why):
    with pytest.raises(QuoteError, match=why):
        parse_alphavantage_daily(body, "USD", MIDSESSION)


def test_a_premium_refusal_is_told_apart_from_a_rate_limit():
    with pytest.raises(PremiumEndpoint, match="premium endpoint"):
        parse_alphavantage_daily(PREMIUM, "USD", AFTER_CLOSE)
    with pytest.raises(QuoteError, match="rate limit") as err:
        parse_alphavantage_daily(RATE_LIMIT, "USD", AFTER_CLOSE)
    assert not isinstance(err.value, PremiumEndpoint)


# ---- the fallback: only the previous close of GLOBAL_QUOTE, never its price ---------------------


def test_the_fallback_dates_the_previous_close_as_the_weekday_before_the_latest_trading_day():
    got = parse_alphavantage_previous_close(av_quote(latest="2026-10-20"), "USD")
    assert (got.price, got.price_date, got.currency) == (Decimal("148.00"), D("2026-10-19"), "USD")
    assert got.detail["endpoint"] == "GLOBAL_QUOTE" and got.detail["price_kind"] == "previous close"
    assert "2026-10-20" in got.detail["date_inferred"]
    monday = parse_alphavantage_previous_close(av_quote(latest="2026-10-19"), "USD")
    assert monday.price_date == D("2026-10-16")  # the Friday before


def test_the_fallback_never_uses_the_price_that_may_be_intraday():
    got = parse_alphavantage_previous_close(av_quote(price="999"), "USD")
    assert got.price == Decimal("148.00")


@pytest.mark.parametrize("body, why", [
    (b'{"Global Quote": {}}', "no quote"),
    (RATE_LIMIT, "information: .*rate limit"),
    (av_quote(previous="0.0000"), "not positive"),
    (av_quote(previous="NaN"), "not positive"),
    (av_quote(previous="Infinity"), "not positive"),
    (json.dumps({"Global Quote": {"07. latest trading day": "2026-10-20"}}).encode(), "unreadable")])
def test_a_fallback_answer_that_cannot_be_read_is_an_error(body, why):
    with pytest.raises(QuoteError, match=why):
        parse_alphavantage_previous_close(body, "USD")


@pytest.mark.parametrize("ticker, symbol", [("AAPL", "AAPL"), ("KO", "KO"), ("BRK-B", None),
                                            ("BRK.B", None), ("TOOLONG", None), ("aapl", None)])
def test_only_plain_us_tickers_have_a_symbol(ticker, symbol):
    assert av_symbol(ticker) == symbol


# ---- pence, currencies and ADRs --------------------------------------------------------------


@pytest.mark.parametrize("code", ["GBp", "GBX", "GBx"])
def test_pence_become_pounds_before_anything_is_compared(code):
    got = to_major(q("a", "4853", currency=code))
    assert (got.price, got.currency) == (Decimal("48.53"), "GBP")


def test_pounds_and_a_source_without_currency_are_left_alone():
    assert to_major(q("a", "48.5", currency="GBP")).price == Decimal("48.5")
    assert to_major(q("b", "48.5", currency=None)).currency is None


def test_a_currency_that_is_not_three_capitals_is_refused():
    with pytest.raises(QuoteError, match="unrecognised currency"):
        to_major(q("a", "10", currency="ZAc"))


# ---- the decision ----------------------------------------------------------------------------


def test_two_sources_within_one_percent_agree_and_the_first_price_is_used():
    got = decide([q("alphavantage", "100"), q("second", "100.9", currency=None)])
    assert (got.status, got.price, got.currency, got.price_date) == (
        "agreed", Decimal("100"), "USD", D("2026-10-20"))
    assert got.sources == ("alphavantage", "second") and got.reason is None


def test_two_sources_that_disagree_give_no_price():
    got = decide([q("alphavantage", "100"), q("second", "102", currency=None)])
    assert got.status == "disagree" and got.price is None and got.currency is None
    assert got.reason == "price_mismatch:alphavantage=100,second=102"


def test_the_one_percent_edge_is_inside_and_just_above_it_is_outside():
    # |a - b| / mean: 100 vs 101 is 0.995 %, 100 vs 101.1 is 1.09 %
    assert decide([q("a", "100"), q("b", "101")]).status == "agreed"
    assert decide([q("a", "100"), q("b", "101.1")]).status == "disagree"
    # the gap is taken over the MEAN: 1.004 / 100.502 = 0.999 %, in either order (over either
    # price alone it would be 1.004 % or 0.994 %)
    assert decide([q("a", "100"), q("b", "101.004")]).status == "agreed"
    assert decide([q("a", "101.004"), q("b", "100")]).status == "agreed"


def test_pence_against_pounds_agree_after_the_conversion():
    got = decide([q("a", "4853", currency="GBp"), q("b", "48.6", currency="GBP")])
    assert (got.status, got.price, got.currency) == ("agreed", Decimal("48.53"), "GBP")


def test_pence_read_as_pounds_would_have_been_a_disagreement():
    # the mistake the conversion exists for: 4853 GBP against 48.6 GBP
    got = decide([q("a", "4853", currency="GBP"), q("b", "48.6", currency="GBP")])
    assert got.status == "disagree"


def test_different_currencies_never_agree_even_with_equal_numbers():
    got = decide([q("a", "100", currency="USD"), q("b", "100", currency="EUR")])
    assert got.status == "disagree" and got.reason.startswith("currency_mismatch")


def test_prices_of_days_too_far_apart_do_not_agree():
    near = decide([q("a", "100", day="2026-10-16"), q("b", "100", day="2026-10-19")])
    far = decide([q("a", "100", day="2026-10-15"), q("b", "100", day="2026-10-19")])
    assert near.status == "agreed"  # a weekend apart: three days
    assert far.status == "disagree" and far.reason.startswith("date_mismatch")


def test_an_adr_price_is_divided_by_the_number_of_shares_per_ads():
    got = decide([q("a", "90"), q("b", "90.5", currency=None)], adr_ratio=Decimal(3))
    assert (got.status, got.price, got.adr_ratio) == ("agreed", Decimal(30), Decimal(3))
    # and a fractional ratio: one ADS is a third of a share
    third = decide([q("a", "9"), q("b", "9", currency=None)], adr_ratio=Decimal("0.5"))
    assert third.price == Decimal(18)


@pytest.mark.parametrize("ratio", [Decimal(0), Decimal(-2)])
def test_an_adr_ratio_that_is_not_positive_is_refused(ratio):
    with pytest.raises(QuoteError, match="positive"):
        decide([q("a", "90"), q("b", "90", currency=None)], adr_ratio=ratio)


def test_one_source_alone_gives_no_price_and_none_is_unavailable():
    one = decide([q("alphavantage", "100")])
    assert (one.status, one.price, one.reason) == (
        "single_source", None, "single_source:alphavantage")
    none = decide([])
    assert (none.status, none.price) == ("unavailable", None)


def test_a_manual_price_is_marked_as_josemis_input_and_converts_pence_and_adrs():
    got = manual_quote(Decimal("4853"), D("2026-10-20"), "GBX", Decimal(1))
    assert (got.status, got.price, got.currency, got.sources) == (
        "manual", Decimal("48.53"), "GBP", ("manual",))
    assert manual_quote(Decimal(90), D("2026-10-20"), "USD", Decimal(3)).price == Decimal(30)
    with pytest.raises(QuoteError, match="positive"):
        manual_quote(Decimal(0), D("2026-10-20"), "USD")


# ---- the confirmation by hand: an independent reading, compared with Alpha Vantage -------------

SEEN = {"price": "150.25", "currency": "USD", "price_date": "2026-10-20"}


def confirm(price, *, day="2026-10-20", currency="USD", source="Google Finance", seen=SEEN, adr=None):
    return confirm_by_hand(Decimal(price), D(day), currency, source, seen, adr)


def test_a_close_read_elsewhere_within_one_percent_confirms_and_what_was_typed_is_kept():
    got, check = confirm("150.80")
    assert (got.status, got.price, got.currency, got.price_date) == (
        "manual", Decimal("150.80"), "USD", D("2026-10-20"))
    assert check["checked_against"] == "alphavantage" and check["read_from"] == "Google Finance"
    assert (check["typed_price"], check["alphavantage_price"]) == ("150.8", "150.25")


def test_the_edge_of_the_tolerance_is_inside_and_just_above_it_is_outside():
    seen = {**SEEN, "price": "100"}
    assert confirm("101", seen=seen)[0].status == "manual"  # 0.995 %
    got, check = confirm("101.1", seen=seen)  # 1.09 %
    assert (got.status, got.price) == ("disagree", None)
    assert got.reason == "price_mismatch:alphavantage=100,manual=101.1"
    assert check["checked_against"] == "alphavantage"
    # also taken over the mean: 0.999 % whichever of the two is the larger
    assert confirm("100", seen={**SEEN, "price": "101.004"})[0].status == "manual"
    assert confirm("101.004", seen={**SEEN, "price": "100"})[0].status == "manual"


@pytest.mark.parametrize("day, currency", [("2026-10-19", "USD"), ("2026-10-21", "USD"),
                                           ("2026-10-20", "EUR")])
def test_a_figure_of_another_day_or_currency_is_not_compared_and_is_the_users_own(day, currency):
    got, check = confirm("12", day=day, currency=currency)  # far from 150.25 on purpose
    assert (got.status, got.price) == ("manual", Decimal(12))
    assert check["checked_against"] is None and check["why"].startswith("not_comparable")


def test_without_a_stored_alphavantage_figure_the_price_is_the_users_own():
    got, check = confirm("12", seen=None)
    assert got.status == "manual"
    assert check == {"checked_against": None, "read_from": "Google Finance",
                     "why": "no_alphavantage_figure_stored"}


def test_the_source_where_the_price_was_read_must_be_named():
    for blank in ("", "  ", None):
        with pytest.raises(QuoteError, match="source"):
            confirm("150", source=blank)


def test_the_comparison_is_made_before_the_adr_ratio_is_applied():
    got, _ = confirm("90", seen={**SEEN, "price": "90.5"}, adr=Decimal(3))
    assert (got.status, got.price, got.adr_ratio) == ("manual", Decimal(30), Decimal(3))


# ---- the fetch -------------------------------------------------------------------------------


class Net:
    """A fake network: function -> body (or an exception to raise); records the URLs asked."""

    def __init__(self, **answers):
        self.answers = answers
        self.urls = []

    def __call__(self, url):
        self.urls.append(url)
        answer = self.answers[parse_qs(urlparse(url).query)["function"][0]]
        if isinstance(answer, Exception):
            raise answer
        return answer

    def functions(self):
        return [parse_qs(urlparse(u).query)["function"][0] for u in self.urls]


def fetch(net, ticker="X", **kw):
    return fetch_quote(ticker, KEY, get=net, at=AFTER_CLOSE, **kw)


def test_a_single_source_keeps_the_unchecked_close_but_gives_no_quote():
    net = Net(TIME_SERIES_DAILY=av_daily(*TWO_DAYS))
    decision, detail = fetch(net)
    assert (decision.status, decision.price, decision.reason) == (
        "single_source", None, "single_source:alphavantage")
    seen = detail["sources"]["alphavantage"]
    assert (seen["price"], seen["price_date"], seen["currency"]) == ("150.25", "2026-10-20", "USD")
    assert seen["price_kind"] == "close of the last completed session"
    assert detail["errors"] == {} and detail["notes"] == [] and "splits" not in detail
    assert net.functions() == ["TIME_SERIES_DAILY"] and "symbol=X" in net.urls[0]
    assert "outputsize=compact" in net.urls[0]
    assert KEY in net.urls[0] and KEY not in json.dumps(detail)


def test_the_key_never_reaches_an_error_even_when_the_source_echoes_it():
    echo = json.dumps({"Information": f"the key {KEY} is invalid"}).encode()
    _, detail = fetch(Net(TIME_SERIES_DAILY=echo))
    assert "REDACTED" in detail["errors"]["alphavantage"] and KEY not in json.dumps(detail)
    _, detail = fetch(Net(TIME_SERIES_DAILY=QuoteError(f"network error at ?apikey={KEY}")))
    assert KEY not in json.dumps(detail)


def test_the_key_is_redacted_from_the_note_of_a_premium_refusal_too():
    echo = json.dumps({"Information": f"the key {KEY} is on a plan without this premium endpoint"})
    net = Net(TIME_SERIES_DAILY=echo.encode(), GLOBAL_QUOTE=av_quote())
    _, detail = fetch(net)
    assert "REDACTED" in detail["notes"][0] and KEY not in json.dumps(detail)


def test_a_rate_limit_is_unavailable_and_does_not_try_the_fallback():
    net = Net(TIME_SERIES_DAILY=RATE_LIMIT, GLOBAL_QUOTE=av_quote())
    decision, detail = fetch(net)
    assert (decision.status, decision.price) == ("unavailable", None)
    assert "rate limit" in detail["errors"]["alphavantage"] and net.functions() == ["TIME_SERIES_DAILY"]


def test_a_premium_refusal_falls_back_to_the_previous_close_and_says_so():
    net = Net(TIME_SERIES_DAILY=PREMIUM, GLOBAL_QUOTE=av_quote(latest="2026-10-20", price="999"))
    decision, detail = fetch(net)
    assert (decision.status, decision.price) == ("single_source", None)
    seen = detail["sources"]["alphavantage"]
    assert (seen["price"], seen["price_date"], seen["price_kind"]) == ("148", "2026-10-19", "previous close")
    assert net.functions() == ["TIME_SERIES_DAILY", "GLOBAL_QUOTE"]
    assert len(detail["notes"]) == 1 and "premium" in detail["notes"][0] and detail["errors"] == {}
    assert "999" not in json.dumps(detail)


def test_when_the_fallback_fails_too_the_quote_is_unavailable_with_both_reasons():
    net = Net(TIME_SERIES_DAILY=PREMIUM, GLOBAL_QUOTE=QuoteError("HTTP 500"))
    decision, detail = fetch(net)
    assert decision.status == "unavailable" and detail["errors"] == {"alphavantage": "HTTP 500"}
    assert "premium" in detail["notes"][0]


def test_without_a_key_or_offline_or_for_an_unmapped_ticker_nothing_is_asked():
    net = Net()
    for kwargs, ticker, why in (({"offline": True}, "X", "offline"), ({}, "BRK-B", "symbol_not_mapped"),
                                ({}, "BRK.B", "symbol_not_mapped")):
        decision, detail = fetch_quote(ticker, KEY, get=net, **kwargs)
        assert (decision.status, decision.price) == ("unavailable", None)
        assert detail["errors"]["alphavantage"].startswith(why)
    decision, detail = fetch_quote("X", None, get=net)
    assert decision.status == "unavailable"
    assert detail["errors"]["alphavantage"].startswith("no_api_key")
    assert net.urls == []


def test_http_get_reports_the_kind_of_failure_and_never_the_url(monkeypatch):
    def refuse(url, **kwargs):
        raise httpx.ConnectError(f"cannot reach {url}")

    monkeypatch.setattr(httpx, "get", refuse)
    with pytest.raises(QuoteError) as err:
        http_get(f"https://example.test/query?apikey={KEY}")
    assert str(err.value) == "network error (ConnectError)"
    monkeypatch.setattr(httpx, "get", lambda url, **kw: SimpleNamespace(status_code=429, content=b""))
    with pytest.raises(QuoteError) as err:
        http_get(f"https://example.test/query?apikey={KEY}")
    assert str(err.value) == "HTTP 429"
```

Fichero `tests/test_quote_real.py`:

```python
"""Shape tests on real quote responses, captured once by tools/capture_quotes.py.

They assert what cannot change from one day to the next; the prices themselves are checked on
hand-built bodies in test_quote.py. The ``demo`` key may serve a frozen sample, so the recency of
the data is not asserted either."""

import os
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from valor.quote import parse_alphavantage_daily, parse_alphavantage_previous_close

QUOTES = Path(__file__).parent / "golden" / "quotes"


def captured(name):
    path = QUOTES / name
    if not path.is_file():
        message = f"no {name}: run `python tools/capture_quotes.py`"
        if os.environ.get("VALOR_REQUIRE_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    stamps = dict(line.split() for line in (QUOTES / "CAPTURED.txt").read_text().splitlines())
    return path.read_bytes(), date.fromisoformat(stamps[name])


def test_a_real_daily_series_gives_a_positive_close_of_a_past_session():
    body, taken = captured("IBM-alphavantage-daily.json")
    # read as of the day after the capture, so that every bar of the answer is a completed one
    got = parse_alphavantage_daily(body, "USD", datetime.combine(
        taken + timedelta(days=1), datetime.min.time(), tzinfo=UTC))
    assert got.detail["symbol"] == "IBM" and got.price > 0 and got.currency == "USD"
    assert got.price_date <= taken and got.detail["endpoint"] == "TIME_SERIES_DAILY"


def test_a_real_global_quote_has_a_positive_previous_close_and_a_trading_day():
    body, taken = captured("IBM-alphavantage-quote.json")
    got = parse_alphavantage_previous_close(body, "USD")
    assert got.detail["symbol"] == "IBM" and got.price > Decimal(0)
    assert got.price_date < taken
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_quote.py tests/test_quote_real.py -q
```

Esperado: error de recolección con `ModuleNotFoundError: No module named 'valor.quote'` (dos módulos de prueba).

- [ ] **Step 3: Implementar**

Fichero `src/valor/quote.py`:

```python
"""Market quote (docs/decisions/0001-quote-sources.md).

The price is the CLOSE of the last COMPLETED session, with its date, from Alpha Vantage's
``TIME_SERIES_DAILY`` (free key, ``outputsize=compact``: 100 raw bars). ``GLOBAL_QUOTE``'s
``price`` can be intraday, so it is never used as the price; only its ``previous close`` is, as a
fallback when the free key is refused the daily series (a "premium endpoint" answer), and the
detail says so. NOT yet verified against a real free key (docs/decisions/0001-quote-sources.md
says Alpha Vantage was never probed live): that the free plan serves ``TIME_SERIES_DAILY`` with
``outputsize=compact`` is settled by the first real ``valor quote``; if it does not, the answer is
a "premium endpoint" one and the fallback runs by itself.

The spec's rule is two independent sources that agree within 1 %. Plan 1's decision found that
the only free source whose terms allow automated personal use is Alpha Vantage (a free key, 25
requests a day), so today there is one source: its price is kept, unchecked, and no quote is
"agreed" until a second permitted source exists. Josemi accepted that on 2026-10-21 on condition
that the quote is correct: it only counts once he has read the close of the same day on an
INDEPENDENT source and typed it (``confirm_by_hand``), never by echoing Alpha Vantage's figure.
The two-source rule is implemented here for two sources (the first two that answered; a third
is ignored until Plan 5 brings a second adapter), and tested.

A price is per ordinary share in major currency units: pence become pounds, an ADS price is
divided by the number of shares per ADS. The key travels in the URL, so nothing here ever puts a
URL in an error, and every stored error is redacted once more.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import httpx

TOLERANCE = Decimal("0.01")
MAX_DATE_GAP_DAYS = 3
URL_AV = "https://www.alphavantage.co/query"
PENCE = {"GBp": "GBP", "GBX": "GBP", "GBx": "GBP"}
EXCHANGE_TZ = ZoneInfo("America/New_York")
SESSION_COMPLETE_FROM = time(16, 30)  # the regular session ends at 16:00 New York time
_CURRENCY = re.compile(r"^[A-Z]{3}$")
_US_SYMBOL = re.compile(r"^[A-Z]{1,5}$")  # BRK-B / BRK.B: no documented symbol, not guessed
_REFUSALS = ("Information", "Note", "Error Message")  # quota and key problems come as HTTP 200
_PARSE_ERRORS = (KeyError, IndexError, TypeError, ValueError, AttributeError, ArithmeticError)


class QuoteError(Exception):
    """A source answer that cannot be read, or an input that is not a valid quote."""


class PremiumEndpoint(QuoteError):
    """The free key is refused this endpoint (not a rate limit): the caller may use the fallback."""


def now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class SourceQuote:
    source: str
    price: Decimal  # as the source prints it (it may be pence)
    currency: str | None  # None when the source does not say
    price_date: date
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Decision:
    status: str  # agreed | manual | disagree | single_source | unavailable
    price: Decimal | None
    currency: str | None
    price_date: date | None
    sources: tuple[str, ...]
    reason: str | None = None
    adr_ratio: Decimal | None = None


def _document(body: bytes, who: str) -> dict[str, Any]:
    try:
        doc = json.loads(body)
    except ValueError as exc:
        raise QuoteError(f"{who}: the answer is not JSON") from exc
    if not isinstance(doc, dict):
        raise QuoteError(f"{who}: the answer is not a JSON object")
    for name in _REFUSALS:
        if name in doc:
            text = str(doc[name])
            message = f"{who}: {name.lower()}: {text[:160]}"
            # the rate-limit text also speaks of "premium plans": only an endpoint refusal counts
            if name == "Information" and "premium endpoint" in text.lower():
                raise PremiumEndpoint(message)
            raise QuoteError(message)
    return doc


def session_is_complete(day: date, at: datetime) -> bool:
    """Whether the regular session of ``day`` (a US exchange) has ended at ``at``."""
    local = at.astimezone(EXCHANGE_TZ)
    if day < local.date():
        return True
    return day == local.date() and local.time() >= SESSION_COMPLETE_FROM


def parse_alphavantage_daily(body: bytes, currency: str, at: datetime) -> SourceQuote:
    """``TIME_SERIES_DAILY``: the close of the last COMPLETED session. Alpha Vantage updates the bar
    of the current day while the market is open, so a bar whose session has not ended at ``at`` is
    dropped (and said). The source gives no currency: the caller passes the one it assumes."""
    doc = _document(body, "alphavantage")
    series = doc.get("Time Series (Daily)")
    if not series:
        raise QuoteError("alphavantage: no daily series for the symbol (empty answer)")
    try:
        bars = sorted((date.fromisoformat(day), Decimal(bar["4. close"]))
                      for day, bar in series.items())
    except _PARSE_ERRORS as exc:
        raise QuoteError(f"alphavantage: unreadable answer ({type(exc).__name__})") from exc
    done = [bar for bar in bars if session_is_complete(bar[0], at)]
    if not done:
        raise QuoteError("alphavantage: no completed session in the series")
    when, close = done[-1]
    if not close.is_finite() or close <= 0:  # "NaN" and "Infinity" parse as Decimals
        raise QuoteError("alphavantage: the close is not positive")
    meta = doc.get("Meta Data")
    meta = meta if isinstance(meta, dict) else {}
    return SourceQuote("alphavantage", close, currency, when, {
        "symbol": meta.get("2. Symbol"), "currency_assumed": "US listing",
        "endpoint": "TIME_SERIES_DAILY", "price_kind": "close of the last completed session",
        "time_zone": meta.get("5. Time Zone"),
        "dropped_incomplete": bars[-1][0].isoformat() if len(done) < len(bars) else None})


def parse_alphavantage_previous_close(body: bytes, currency: str) -> SourceQuote:
    """``GLOBAL_QUOTE`` fallback: its ``previous close``, never its ``price`` (which can be
    intraday). The answer does not date the previous close: it is the weekday before the latest
    trading day (a holiday in between would make it earlier), and the detail says it was inferred."""
    doc = _document(body, "alphavantage")
    block = doc.get("Global Quote")
    if not block:
        raise QuoteError("alphavantage: no quote for the symbol (empty answer)")
    try:
        close = Decimal(block["08. previous close"])
        latest = date.fromisoformat(block["07. latest trading day"])
    except _PARSE_ERRORS as exc:
        raise QuoteError(f"alphavantage: unreadable answer ({type(exc).__name__})") from exc
    if not close.is_finite() or close <= 0:
        raise QuoteError("alphavantage: the previous close is not positive")
    when = latest - timedelta(days=1)
    while when.weekday() >= 5:
        when -= timedelta(days=1)
    return SourceQuote("alphavantage", close, currency, when, {
        "symbol": block.get("01. symbol"), "currency_assumed": "US listing",
        "endpoint": "GLOBAL_QUOTE", "price_kind": "previous close",
        "date_inferred": (f"the weekday before the latest trading day {latest.isoformat()}; "
                          "a holiday in between would make it earlier")})


def av_symbol(ticker: str) -> str | None:
    """The symbol for a plain US ticker; None where the documentation gives no mapping."""
    return ticker if _US_SYMBOL.match(ticker) else None


def to_major(q: SourceQuote) -> SourceQuote:
    """Pence to pounds; any currency code that is not three capitals is refused."""
    if q.currency is None:
        return q
    if q.currency in PENCE:
        return replace(q, price=q.price / 100, currency=PENCE[q.currency],
                       detail={**q.detail, "minor_unit": q.currency})
    if not _CURRENCY.match(q.currency):
        raise QuoteError(f"{q.source}: unrecognised currency {q.currency!r}")
    return q


def _check_ratio(adr_ratio: Decimal | None) -> None:
    if adr_ratio is not None and adr_ratio <= 0:
        raise QuoteError("the number of shares per ADS must be positive")


def _compare(a: SourceQuote, b: SourceQuote) -> str:
    if a.currency and b.currency and a.currency != b.currency:
        return "currency_mismatch"
    if abs(a.price - b.price) / ((a.price + b.price) / 2) > TOLERANCE:
        return "price_mismatch"
    if abs((a.price_date - b.price_date).days) > MAX_DATE_GAP_DAYS:
        return "date_mismatch"
    return "agree"


def decide(quotes: list[SourceQuote], *, adr_ratio: Decimal | None = None) -> Decision:
    """Two sources agree: the first one's price is used. One source alone, or disagreement: no
    price (decision 0001)."""
    _check_ratio(adr_ratio)
    majors = [to_major(q) for q in quotes]
    if not majors:
        return Decision("unavailable", None, None, None, (), "no_source_answered")
    if len(majors) == 1:
        return Decision("single_source", None, None, None, (majors[0].source,),
                        f"single_source:{majors[0].source}")
    a, b = majors[0], majors[1]
    verdict = _compare(a, b)
    if verdict != "agree":
        shown = f"{verdict}:{a.source}={a.price.normalize():f},{b.source}={b.price.normalize():f}"
        return Decision("disagree", None, None, None, (a.source, b.source), shown)
    price = a.price / adr_ratio if adr_ratio else a.price
    return Decision("agreed", price, a.currency or b.currency, a.price_date,
                    (a.source, b.source), None, adr_ratio)


def manual_quote(price: Decimal, price_date: date, currency: str,
                 adr_ratio: Decimal | None = None) -> Decision:
    """A price Josemi gave: stored as his input, never mixed up with a checked one."""
    _check_ratio(adr_ratio)
    if price <= 0:
        raise QuoteError("the price must be positive")
    major = to_major(SourceQuote("manual", price, currency, price_date))
    return Decision("manual", major.price / adr_ratio if adr_ratio else major.price,
                    major.currency, price_date, ("manual",), None, adr_ratio)


def confirm_by_hand(price: Decimal, price_date: date, currency: str, source: str | None,
                    seen: dict[str, Any] | None, adr_ratio: Decimal | None = None
                    ) -> tuple[Decision, dict[str, Any]]:
    """Josemi's own reading of the close, from a source other than Alpha Vantage (``source`` names
    it), compared with what Alpha Vantage said (``seen``: its stored ``price``, ``currency`` and
    ``price_date``). The quote is always the figure he TYPED, never Alpha Vantage's. Same day and
    same currency and within 1 %: ``manual``. Same day and currency but further apart:
    ``disagree``, no price. Anything not comparable (another day or currency, nothing stored):
    ``manual`` too, but the check says it was not compared, so the price stays his own unchecked
    reading. The comparison is made before the ADR ratio is applied (both are per ADS)."""
    if not source or not source.strip():
        raise QuoteError("name the independent source where you read the price (--source)")
    manual = manual_quote(price, price_date, currency, adr_ratio)
    check: dict[str, Any] = {"checked_against": None, "read_from": source.strip()}
    if seen is None:
        return manual, {**check, "why": "no_alphavantage_figure_stored"}
    typed = to_major(SourceQuote("manual", price, currency, price_date))
    av = to_major(SourceQuote("alphavantage", Decimal(seen["price"]), seen["currency"],
                              date.fromisoformat(seen["price_date"])))
    if av.price_date != typed.price_date or av.currency != typed.currency:
        return manual, {**check, "why": (f"not_comparable:alphavantage={av.price_date} {av.currency},"
                                         f"typed={typed.price_date} {typed.currency}")}
    gap = abs(av.price - typed.price) / ((av.price + typed.price) / 2)
    shown = f"alphavantage={av.price.normalize():f},manual={typed.price.normalize():f}"
    check = {**check, "checked_against": "alphavantage", "gap": f"{gap:.4f}",
             "alphavantage_price": f"{av.price.normalize():f}",
             "typed_price": f"{typed.price.normalize():f}"}
    if gap > TOLERANCE:
        return Decision("disagree", None, None, None, ("alphavantage", "manual"),
                        f"price_mismatch:{shown}"), check
    return manual, check


def http_get(url: str) -> bytes:
    """GET with no cache: a quote must be of now, and the URL holds the key, which a cache file
    would keep. Only the kind of failure and the HTTP status are reported, never the URL."""
    try:
        r = httpx.get(url, timeout=30.0)
    except httpx.HTTPError as exc:
        raise QuoteError(f"network error ({type(exc).__name__})") from None
    if r.status_code != 200:
        raise QuoteError(f"HTTP {r.status_code}")
    return r.content


def _redact(text: str, key: str | None) -> str:
    return text.replace(key, "REDACTED") if key else text


def _url(function: str, symbol: str, key: str, **extra: str) -> str:
    return f"{URL_AV}?{urlencode({'function': function, 'symbol': symbol, **extra, 'apikey': key})}"


def fetch_quote(ticker: str, key: str | None, *, adr_ratio: Decimal | None = None,
                offline: bool = False, get=None, at: datetime | None = None
                ) -> tuple[Decision, dict[str, Any]]:
    """Ask Alpha Vantage for the daily series (one of the 25 requests of the day) and, only if the
    free key is refused it as a premium endpoint, for ``GLOBAL_QUOTE`` (a second one). The detail
    keeps what the source said, each error (redacted) and the notes (the fallback is one). It
    never raises for a source failure: a failed fetch is a stored null quote."""
    get = get or http_get  # resolved here, so a test can replace ``http_get``
    at = at or now()
    errors: dict[str, str] = {}
    notes: list[str] = []
    quotes: list[SourceQuote] = []
    symbol = av_symbol(ticker)
    if offline:
        errors["alphavantage"] = "offline: no quote is fetched without the network"
    elif not key:
        errors["alphavantage"] = "no_api_key: set VALOR_ALPHAVANTAGE_KEY (a free Alpha Vantage key)"
    elif symbol is None:
        errors["alphavantage"] = (f"symbol_not_mapped:{ticker} (only plain US tickers are mapped; "
                                  "give the price with --price)")
    else:
        try:
            try:
                quote = parse_alphavantage_daily(
                    get(_url("TIME_SERIES_DAILY", symbol, key, outputsize="compact")), "USD", at)
            except PremiumEndpoint as refused:
                notes.append(_redact(str(refused), key)
                             + " -> the previous close of GLOBAL_QUOTE is used instead")
                quote = parse_alphavantage_previous_close(
                    get(_url("GLOBAL_QUOTE", symbol, key)), "USD")
            to_major(quote)  # a currency we cannot read fails here, as an error of the source
            quotes.append(quote)
        except QuoteError as exc:
            errors["alphavantage"] = _redact(str(exc), key)
    decision = decide(quotes, adr_ratio=adr_ratio)
    detail = {
        "sources": {q.source: {"price": f"{q.price.normalize():f}", "currency": q.currency,
                               "price_date": q.price_date.isoformat(), **q.detail}
                    for q in quotes},
        "errors": errors, "notes": notes, "reason": decision.reason,
    }
    return decision, detail
```

- [ ] **Step 3b (CONTROLLER-ONLY, red en vivo): capturar las respuestas reales de Alpha Vantage**

El implementador **no ejecuta este paso**: no usa la red ni abre `~/.config/valor/config.toml`; se detiene aquí y devuelve `NEEDS_CONTROLLER`. El controlador captura las respuestas una sola vez (la clave `demo` es pública y solo vale para IBM; la herramienta no lee ninguna clave personal) y reanuda:

Ejecuta:

```bash
PYTHONPATH=src .venv/bin/python tools/capture_quotes.py
```

Esperado: `IBM-alphavantage-daily.json` e `IBM-alphavantage-quote.json`, cada uno con su tamaño en bytes. Si la clave `demo` responde con un `Information` (límite o endpoint no disponible para ella), la herramienta lo dice y no escribe el fichero: `tests/test_quote_real.py` se salta esa prueba (o falla con `VALOR_REQUIRE_GOLDEN=1`); no es un fallo del plan, pero hay que anotarlo.

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1270 passed` y `All checks passed!` (con los dos ficheros de `tests/golden/quotes` capturados: sin ellos, las dos pruebas de `tests/test_quote_real.py` fallan con `VALOR_REQUIRE_GOLDEN=1` y se saltan sin ella).

En `docs/decisions/0001-quote-sources.md`, sustituye:

```
- The Ficha shows for each quote: price, currency, exchange, sources, date.
```

por:

```
- The Ficha shows for each quote: price, currency, exchange, sources, date.

## Implementation in Plan 2 (2026-10-21)

- One source only (Alpha Vantage), by Josemi's decision: its close is stored unchecked
  (`single_source`, no price) and becomes the quote only when he types the close he read, for the
  same day and currency, on an independent source (Google Finance, his broker) and it agrees within
  1 % (`confirm_by_hand`). The figure is never echoed back to be copied.
- The price is the close of the last completed session from `TIME_SERIES_DAILY` (`outputsize=compact`),
  not `GLOBAL_QUOTE.price` (which can be intraday); `GLOBAL_QUOTE.previous close` is only the fallback
  if the free key is refused the daily series. Whether the free plan serves the daily series is still
  open: the first real `valor quote` settles it.
- `decide` compares the first two sources that answered; a third is ignored (no `dissent` list yet): it
  arrives with a second adapter in Plan 5.
```

- [ ] **Step 5: Commit**

Ejecuta:

```bash
git add docs/decisions/0001-quote-sources.md src/valor/quote.py tools/capture_quotes.py tests/test_quote.py tests/test_quote_real.py tests/golden/quotes
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: market quote from Alpha Vantage (last completed close)"
```

---

### Task 4C: `valor quote` y la confirmación contra una fuente independiente

La orden que usa el módulo de la 4B. Dos formas: sin `--price`, pide a Alpha Vantage el cierre de la última sesión completada y lo guarda **sin comprobar** (una fuente sola no es una cotización: `single_source`, precio nulo); con `--price`, Josemi da **la cifra que ha leído él** en otra fuente (Google Finance o su bróker), con su fecha, su moneda y el nombre de la fuente (`--source`, obligatorio), y la orden la compara con el cierre de Alpha Vantage guardado (`confirm_by_hand`): si coincide a menos del 1 %, esa cifra **tecleada** es la cotización (`manual`); si no, `disagree` y no hay precio. La ayuda que imprime la orden **no repite el número de Alpha Vantage** (lo guarda en `detail.sources`, a la vista de quien lo busque, pero no en el texto que se copia), y dice qué fecha y qué moneda tiene que leer. Los demás casos (otro día, otra moneda, un valor que Alpha Vantage no cubre) guardan el precio como lectura propia de Josemi **sin comprobar** y la salida lo dice. `given_by` sigue siendo `"Josemi"`: quien teclea la cifra es él, aunque la orden la ejecute un agente.

**Files:**
- Create: `tests/test_quote_cli.py`
- Modify: `src/valor/cli.py`
- Test: `tests/test_quote_cli.py`

**Interfaces:**
- Consumes: `Context`, `CliError`, `_resolve_stored`, `_emit` (`cli.py`); `QuoteRow`, `Store.add_quote`, `Store.latest_quote` (4A y 4B); `fetch_quote`, `confirm_by_hand`, `manual_quote`, `now` (4A y 4B).
- Produces: la orden `valor quote <empresa> [--price P --date D --currency C --source S] [--adr-ratio R]`; `cmd_quote`, `_decimal_arg` (`cli.py`). Salida: `{"company", "reporting_currency", "quote": <fila>, "hint"?}`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_quote_cli.py`:

```python
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest
from test_quote import KEY, PREMIUM, Net, av_daily, av_quote

import valor.quote as market
from valor.cli import main
from valor.store import Store

from factories import seed_acme

BARS = (("2026-10-19", "12.10"), ("2026-10-20", "12.50"))
HAND = ("--date", "2026-10-20", "--currency", "USD", "--source", "Google Finance")


@pytest.fixture
def env(tmp_path):
    seed_acme(tmp_path / "data" / "cache")
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


@pytest.fixture
def online(env):
    """The same data directory, with the network allowed (the fake below), a key and the contact
    address that every online command demands (``build_context``); ``fetch`` is served by the
    seeded cache, so nothing leaves the machine."""
    return {**env, "VALOR_OFFLINE": "0", "VALOR_ALPHAVANTAGE_KEY": KEY,
            "VALOR_SEC_USER_AGENT": "Test Suite test@example.com"}  # online needs a contact


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    # 06:00 in New York on a Wednesday: both bars of BARS are completed sessions
    ticks = iter(range(1, 100))
    monkeypatch.setattr(market, "now",
                        lambda: datetime(2026, 10, 21, 10, 0, next(ticks), tzinfo=UTC))


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(url):
        raise AssertionError("a test reached the network")

    monkeypatch.setattr(market, "http_get", refuse)


def answer(monkeypatch, **answers):
    net = Net(**answers)
    monkeypatch.setattr(market, "http_get", net)
    return net


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, capsys.readouterr().out


def run_json(capsys, env, *argv):
    code, out = run(capsys, env, *argv)
    return code, json.loads(out)


def stored(env):
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    try:
        return store.latest_quote("sec:0000999999")
    finally:
        store.close()


def fetched_and_asked(capsys, online, monkeypatch, **answers):
    run(capsys, online, "fetch", "ACME", "--years", "3")
    answer(monkeypatch, **(answers or {"TIME_SERIES_DAILY": av_daily(*BARS)}))
    return run(capsys, online, "quote", "ACME")


def test_quote_needs_a_fetched_company(capsys, env):
    code, out = run_json(capsys, env, "quote", "ACME")
    assert code == 1 and out["error"] == "not_fetched"


def test_one_source_is_a_null_quote_and_the_hint_does_not_repeat_its_figure(
        capsys, online, monkeypatch):
    code, text = fetched_and_asked(capsys, online, monkeypatch)
    out = json.loads(text)
    assert code == 0 and out["quote"]["status"] == "single_source" and out["quote"]["price"] is None
    assert out["quote"]["detail"]["sources"]["alphavantage"]["price"] == "12.5"
    hint = out["hint"]
    assert "12.5" not in hint and "12.1" not in hint  # confirming must not be copying
    assert "<close read there>" in hint and "--date 2026-10-20 --currency USD" in hint
    assert '--source "Google Finance"' in hint
    row = stored(online)
    assert row.price is None and row.fetched_at.startswith("2026-10-21T10:00:01")
    assert KEY not in text and KEY not in json.dumps(row.detail)


def test_the_close_read_on_an_independent_source_is_the_quote_and_what_was_typed_is_stored(
        capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)
    code, out = run_json(capsys, online, "quote", "ACME", "--price", "12.52", *HAND)
    assert code == 0 and out["quote"]["status"] == "manual" and out["quote"]["price"] == "12.52"
    assert "hint" not in out
    row = stored(online)
    assert str(row.price) == "12.52" and row.detail["given_by"] == "Josemi"
    check = row.detail["confirmation"]
    assert (check["checked_against"], check["read_from"]) == ("alphavantage", "Google Finance")
    assert (check["typed_price"], check["alphavantage_price"]) == ("12.52", "12.5")
    assert row.detail["sources"]["alphavantage"]["price"] == "12.5"  # what Alpha Vantage said stays


def test_a_close_that_differs_from_alphavantage_is_not_a_quote_and_can_be_retried(
        capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)
    code, out = run_json(capsys, online, "quote", "ACME", "--price", "13.50", *HAND)
    assert code == 0 and out["quote"]["status"] == "disagree" and out["quote"]["price"] is None
    assert stored(online).price is None and "intraday" in out["hint"]
    code, out = run_json(capsys, online, "quote", "ACME", "--price", "12.50", *HAND)
    assert out["quote"]["status"] == "manual"  # Alpha Vantage's figure was kept for the retry


def test_a_figure_of_another_day_is_stored_as_the_users_own_and_not_called_checked(
        capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)
    code, out = run_json(capsys, online, "quote", "ACME", "--price", "12.50", "--date", "2026-10-19",
                         "--currency", "USD", "--source", "Broker")
    assert code == 0 and out["quote"]["status"] == "manual"
    assert out["quote"]["detail"]["confirmation"]["checked_against"] is None
    assert "not checked" in out["hint"] and "not_comparable" in out["hint"]


def test_a_premium_refusal_still_gives_a_single_source_and_the_hint_says_which_close(
        capsys, online, monkeypatch):
    code, text = fetched_and_asked(capsys, online, monkeypatch, TIME_SERIES_DAILY=PREMIUM,
                                   GLOBAL_QUOTE=av_quote(latest="2026-10-20", price="999"))
    out = json.loads(text)
    seen = out["quote"]["detail"]["sources"]["alphavantage"]
    assert (seen["price"], seen["price_date"], seen["price_kind"]) == (
        "148", "2026-10-19", "previous close")
    assert "previous close" in out["hint"] and "--date 2026-10-19" in out["hint"]
    assert "148" not in out["hint"] and "999" not in json.dumps(out["quote"]["detail"])


def test_a_failed_refresh_does_not_fall_back_to_the_previous_price(capsys, online, monkeypatch):
    run(capsys, online, "fetch", "ACME", "--years", "3")
    run(capsys, online, "quote", "ACME", "--price", "12.5", *HAND)
    assert stored(online).price is not None
    limit = json.dumps({"Information": "Our standard API rate limit is 25 requests per day."})
    answer(monkeypatch, TIME_SERIES_DAILY=limit.encode())
    code, out = run_json(capsys, online, "quote", "ACME")
    assert code == 0 and out["quote"]["status"] == "unavailable"
    assert stored(online).price is None and "alphavantage" in stored(online).detail["errors"]


def test_offline_and_without_a_key_the_command_asks_nothing_and_says_why(capsys, env, online):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run_json(capsys, env, "quote", "ACME")  # offline: the autouse guard would fail
    assert code == 0 and out["quote"]["status"] == "unavailable"
    assert out["quote"]["detail"]["errors"]["alphavantage"].startswith("offline")
    keyless = {k: v for k, v in online.items() if k != "VALOR_ALPHAVANTAGE_KEY"}
    code, out = run_json(capsys, keyless, "quote", "ACME")
    assert out["quote"]["detail"]["errors"]["alphavantage"].startswith("no_api_key")


def test_a_price_given_by_hand_with_nothing_to_compare_is_stored_as_unchecked(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run_json(capsys, env, "quote", "ACME", "--price", "4853", "--date", "2026-10-20",
                         "--currency", "GBp", "--source", "Broker")
    assert code == 0 and out["quote"]["status"] == "manual"
    assert (out["quote"]["price"], out["quote"]["currency"]) == ("48.53", "GBP")
    assert out["quote"]["detail"]["confirmation"]["why"] == "no_alphavantage_figure_stored"
    assert "not checked" in out["hint"]


def test_a_price_given_by_hand_needs_its_date_currency_and_source(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    for args, missing in ((("--price", "10", "--date", "2026-10-20", "--currency", "USD"), "--source"),
                          (("--price", "10", "--currency", "USD", "--source", "B"), "--date"),
                          (("--price", "10", "--date", "2026-10-20", "--source", "B"), "--currency")):
        code, err = run_json(capsys, env, "quote", "ACME", *args)
        assert code == 1 and err["error"] == "usage"
        assert err["message"].startswith(f"a price given by hand also needs {missing} (")
    code, err = run_json(capsys, env, "quote", "ACME", "--price", "ten", *HAND)
    assert code == 1 and err["error"] == "usage"
    code, err = run_json(capsys, env, "quote", "ACME", "--price", "10", "--date", "20-10-2026",
                         "--currency", "USD", "--source", "B")
    assert code == 1 and err["error"] == "usage" and "YYYY-MM-DD" in err["message"]


def test_an_adr_ratio_divides_the_price_given_by_hand(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run_json(capsys, env, "quote", "ACME", "--price", "12.5", "--adr-ratio", "2", *HAND)
    assert code == 0 and out["quote"]["price"] == "6.25" and out["quote"]["adr_ratio"] == "2"
    code, err = run_json(capsys, env, "quote", "ACME", "--adr-ratio", "0")
    assert code == 1 and err["error"] == "usage" and "positive" in err["message"]


@pytest.mark.parametrize(("option", "text"), [("--price", "Infinity"), ("--price", "NaN"),
                                              ("--adr-ratio", "Infinity"), ("--adr-ratio", "NaN")])
def test_a_figure_that_is_not_a_finite_number_is_a_usage_error_not_a_stored_price(
        capsys, env, option, text):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, err = run_json(capsys, env, "quote", "ACME", option, text, *HAND)
    assert code == 1 and err["error"] == "usage" and "finite number" in err["message"]
    assert stored(env) is None  # nothing was written


def test_a_company_without_a_ticker_is_told_so_instead_of_failing_inside(capsys, online):
    run(capsys, online, "fetch", "ACME", "--years", "3")
    db = sqlite3.connect(Path(online["VALOR_DATA_DIR"]) / "valor.sqlite")
    db.execute("UPDATE company SET ticker = NULL")
    db.commit()
    db.close()
    code, err = run_json(capsys, online, "quote", "sec:0000999999")
    assert code == 1 and err["error"] == "no_ticker"


def test_the_key_is_redacted_from_an_unexpected_error_that_echoes_the_url(
        capsys, online, monkeypatch):
    run(capsys, online, "fetch", "ACME", "--years", "3")

    def boom(url):
        raise RuntimeError(f"unexpected failure while asking {url}")

    monkeypatch.setattr(market, "http_get", boom)
    code, text = run(capsys, online, "quote", "ACME")
    assert code == 1 and json.loads(text)["error"] == "internal"
    assert KEY not in text and "<redacted>" in text
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_quote_cli.py -q
```

Esperado: `17 failed`, todas con `AssertionError`: la orden aún no existe, así que cada llamada a `quote` devuelve el JSON `{"error": "usage", ...}` del analizador (que lanza `CliError`, no `SystemExit`) en lugar de lo que la prueba espera.

- [ ] **Step 3: Implementar**

En `src/valor/cli.py`, sustituye:

```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from valor.chart import Chart, ChartError, load_us_gaap
```

por:

```python
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

import valor.quote as market
from valor.chart import Chart, ChartError, load_us_gaap
```

En `src/valor/cli.py`, sustituye:

```python
from valor.store import AmbiguousCompany, Company, Store, StoreError
```

por:

```python
from valor.store import AmbiguousCompany, Company, QuoteRow, Store, StoreError
```

En `src/valor/cli.py`, sustituye:

```python
        secrets.append(config.sec_user_agent)
```

por:

```python
        secrets.extend([config.sec_user_agent, config.alpha_vantage_key])  # the key is not an "@"
```

En `src/valor/cli.py`, sustituye:

```python
# ---- entry point -----------------------------------------------------------------------------
```

por:

```python
def _decimal_arg(text: str, option: str) -> Decimal:
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise CliError("usage", f"{option} must be a number, not {text!r}") from None
    if not value.is_finite():  # Infinity would poison every ratio that divides by the price
        raise CliError("usage", f"{option} must be a finite number, not {text!r}")
    return value


def _quote_hint(company: Company, decision: market.Decision, detail: dict[str, Any],
                check: dict[str, Any]) -> str | None:
    """What to do next. It never repeats Alpha Vantage's figure: to confirm a price is to read it
    somewhere else, not to copy it."""
    seen = detail["sources"].get("alphavantage")
    if decision.status == "single_source" and seen:
        hint = (f"one source only, so no quote yet: Alpha Vantage gave the {seen['price_kind']} of "
                f"{seen['price_date']} ({seen['currency']}); the figure is not repeated here on "
                "purpose. Read that day's close on an independent source (Google Finance, or your "
                "broker's screen, with the date and the currency shown) and type what it shows: "
                f"valor quote {company.ticker} --price <close read there> --date {seen['price_date']} "
                f"--currency {seen['currency']} --source \"Google Finance\"")
        return hint + "".join(f" ({note})" for note in detail["notes"])
    if decision.status == "disagree" and check:
        gap = Decimal(check["gap"]) * 100
        return (f"what you typed differs from Alpha Vantage's close of that day by {gap:.1f} %: check "
                "that you read the close of that day (not today's intraday price) in the same "
                "currency, then repeat the command; Alpha Vantage's figure stays stored")
    if decision.status == "manual" and check.get("checked_against") is None:
        return (f"stored as your own reading, not checked against Alpha Vantage ({check['why']}): "
                "it is a price of yours, not a confirmed quote")
    return None


def cmd_quote(ctx: Context, args: argparse.Namespace) -> None:
    """Write command. Without --price: ask Alpha Vantage for the close of the last completed session
    and store it UNCHECKED (one source is not a quote). With --price: Josemi's own reading of that
    close on an independent source, compared with the stored Alpha Vantage figure; if they agree it
    is the quote. The read commands only read the latest stored quote."""
    company = _resolve_stored(ctx, args.company)
    adr = _decimal_arg(args.adr_ratio, "--adr-ratio") if args.adr_ratio is not None else None
    stamp = market.now()
    check: dict[str, Any] = {}
    try:
        if args.price is not None:
            absent = [o for o, v in (("--date", args.date), ("--currency", args.currency),
                                     ("--source", args.source)) if not v]
            if absent:
                raise CliError("usage", "a price given by hand also needs " + ", ".join(absent)
                               + " (--source is where you read it)")
            try:
                when = date.fromisoformat(args.date)
            except ValueError:
                raise CliError("usage", f"--date must be YYYY-MM-DD, not {args.date!r}") from None
            previous = ctx.store.latest_quote(company.company_id)
            sources = dict(previous.detail.get("sources") or {}) if previous else {}
            decision, check = market.confirm_by_hand(
                _decimal_arg(args.price, "--price"), when, args.currency, args.source,
                sources.get("alphavantage"), adr)
            detail: dict[str, Any] = {"reason": decision.reason, "errors": {}, "notes": [],
                                      "sources": sources, "given_by": "Josemi",
                                      "confirmation": check}
        else:
            if not company.ticker:
                raise CliError("no_ticker", f"{company.name} has no ticker to ask the source")
            decision, detail = market.fetch_quote(
                company.ticker, ctx.config.alpha_vantage_key, adr_ratio=adr,
                offline=ctx.config.offline, at=stamp)
    except market.QuoteError as exc:
        raise CliError("usage", str(exc)) from exc
    row = QuoteRow(
        company.company_id, stamp.isoformat(timespec="seconds"), decision.status,
        decision.price, decision.currency,
        decision.price_date.isoformat() if decision.price_date else None, decision.adr_ratio,
        detail)
    ctx.store.add_quote(row)
    out: dict[str, Any] = {"company": company.name, "reporting_currency": company.currency,
                           "quote": asdict(row)}
    hint = _quote_hint(company, decision, detail, check)
    if hint:
        out["hint"] = hint
    _emit(out)


# ---- entry point -----------------------------------------------------------------------------
```

En `src/valor/cli.py`, sustituye:

```python
    s = sub.add_parser("status", help="which companies and years are already fetched")
```

por:

```python
    s = sub.add_parser("quote", help="fetch and store the share price (one permitted source "
                                     "today: confirm it with --price)")
    s.add_argument("company")
    s.add_argument("--price", help="the close you read on an independent source "
                                   "(needs --date, --currency and --source)")
    s.add_argument("--date", help="the date of that close, YYYY-MM-DD")
    s.add_argument("--currency", help="its currency; GBp/GBX are read as pence")
    s.add_argument("--source", help="where you read it, e.g. 'Google Finance' or your broker")
    s.add_argument("--adr-ratio", help="ordinary shares per ADS: the price is divided by it")
    s.set_defaults(func=cmd_quote)
    s = sub.add_parser("status", help="which companies and years are already fetched")
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1287 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

Ejecuta:

```bash
git add src/valor/cli.py tests/test_quote_cli.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: valor quote, confirmed against an independent source"
```

---

### Task 5: Tipos de cambio del BCE y `valor fx`

La spec (fuente 5) fija los tipos de referencia del BCE: **media anual para los flujos, tipo de cierre para los saldos, tipo actual para la cotización**, y una moneda que el BCE no publica es «no convertible». Esta tarea trae y guarda las series diarias (tabla `fx_rate` del esquema v2) y ofrece los tres cálculos sin tocar la red; la conversión de importes a EUR de la tabla comparativa (Tareas 11 y 13) y la del precio a la moneda de la empresa (Tarea 10) los usan.

Decisiones, que van en «Decisiones fuera de la spec»: (a) `valor fx <moneda>…` es, como `valor quote`, una **orden de escritura**; las lecturas solo leen las filas guardadas. (b) **El «tipo actual» de la cotización es el tipo BCE de la fecha del precio** (el último publicado en esa fecha o antes, hasta 7 días): así el precio y su conversión van con la misma fecha y la cifra no depende del día en que se ejecute la lectura. (c) Una media de periodo solo se calcula si las filas **cubren el periodo**: la primera a menos de 7 días del inicio, la última a menos de 7 días del final y ningún hueco de más de 10 días entre dos; si no, es `fx_coverage` y el número no existe (una media sobre medio año no es la media del año). La media es la de las filas publicadas (días hábiles), igual que la serie anual del propio BCE. (d) `detail=dataonly` en la petición: la serie de 10 años del dólar pesa 157 kB en vez de ~1,2 MB. (e) **Una negativa de la fuente corta el bucle** (403 o 429, el `SourceRefused` de `http.py` del Plan 1): `fetch_fx` la convierte en `FxRefused` (una `FxError` con motivo `source_refused`), y `valor fx` no sigue pidiendo el resto de divisas a una fuente que acaba de decir que no: las deja como `source_unavailable:skipped…` sin tocar la red, igual que el Plan 1 manda no reintentar en bucle. (f) Como todas las órdenes, `valor fx` pasa por `build_context`, que exige el contacto del User-Agent de la SEC aunque el BCE no lo use (se comprueba una vez, en `main`; hacerlo perezoso es otro cambio). (g) El código de moneda se valida (`[A-Z]{3}`) antes de entrar en la URL, y una respuesta ilegible del BCE se borra de la caché en el acto: si no, `valor fx USD` volvería a fallar igual el resto del día (la caché sirve como fresca toda entrada del mismo día). Los años bisiestos no rompen el inicio por defecto (once años de 365 días y tres de margen, no `replace(year=…)`).

**Files:**
- Create: `src/valor/fx.py`, `tests/test_fx.py`
- Modify: `src/valor/store.py`, `src/valor/cli.py`, `tools/capture_quotes.py`, `tests/test_store.py`, `tests/test_quote_real.py`
- Test: `tests/test_fx.py`, `tests/test_store.py`, `tests/test_quote_real.py`

**Interfaces:**
- Consumes: `CachedFetcher`, `FetchError` (`http.py`); `Store`, `SCHEMA_V2` (Tarea 4A); `date` importado en `cli.py` (Tarea 4C).
- Produces: `Store.replace_fx(currency, rows, fetched_on) -> list[tuple[date, Decimal, Decimal]]` (las filas revisadas: fecha, antes, después), `Store.fx_rates(currency) -> list[tuple[date, Decimal]]`; en `fx.py`, `URL_ECB`, `FxError`, `Rate(value, reason, basis)`, `parse_ecb(body)`, `FxRefused`, `default_start(today)`, `fetch_fx(fetcher, store, currency, start, fetched_on) -> FxStored` (`rows`, `revised`), `FxBook(rates)` con `FxBook.load(store, currencies)`, `closing(currency, on)`, `average(currency, start, end)`, `convert(amount, source, target)`; la orden `valor fx <moneda>… [--from AAAA-MM-DD]`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_fx.py`:

```python
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

import valor.fx as fx_module
from valor.cli import main
from valor.fx import (
    URL_ECB,
    FxBook,
    FxError,
    FxRefused,
    Rate,
    convert,
    default_start,
    fetch_fx,
    parse_ecb,
)
from valor.http import CachedFetcher, seed_cache
from valor.store import Store

from factories import seed_acme

D = date.fromisoformat
HEADER = "KEY,FREQ,CURRENCY,CURRENCY_DENOM,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE\n"


def ecb_csv(currency, rows):
    return (HEADER + "".join(
        f"EXR.D.{currency}.EUR.SP00.A,D,{currency},EUR,SP00,A,{day},{rate}\n"
        for day, rate in rows)).encode()


def daily(currency, start, end, rate_of):
    """A row for every calendar day, which keeps the hand calculation simple."""
    day, rows = D(start), []
    while day <= D(end):
        rows.append((day, Decimal(rate_of(day))))
        day += timedelta(days=1)
    return rows


# ---- the parser ------------------------------------------------------------------------------


def test_parse_ecb_reads_dates_and_rates_in_order_and_skips_empty_observations():
    body = ecb_csv("USD", [("2026-10-19", "1.1225"), ("2026-10-16", "1.1100"),
                           ("2026-10-17", "")])
    assert parse_ecb(body) == [(D("2026-10-16"), Decimal("1.1100")),
                               (D("2026-10-19"), Decimal("1.1225"))]


@pytest.mark.parametrize("body", [b"", b"<html>no</html>", HEADER.encode(),
                                  b"KEY,TIME_PERIOD\nx,2026-10-19\n"])
def test_a_series_without_rates_is_an_error_not_an_empty_list(body):
    with pytest.raises(FxError):
        parse_ecb(body)


# ---- the three rates -------------------------------------------------------------------------


def book(**series):
    return FxBook({ccy: rows for ccy, rows in series.items()})


def test_the_closing_rate_is_the_last_one_published_on_or_before_the_date():
    fx = book(USD=[(D("2026-10-16"), Decimal("1.10")), (D("2026-10-19"), Decimal("1.20"))])
    assert fx.closing("USD", D("2026-10-19")).value == Decimal("1.20")
    saturday = fx.closing("USD", D("2026-10-17"))
    assert (saturday.value, saturday.basis) == (Decimal("1.10"), "closing 2026-10-16")
    assert fx.closing("USD", D("2026-10-21")).value == Decimal("1.20")


def test_a_closing_rate_older_than_a_week_is_stale_and_one_before_the_series_is_missing():
    fx = book(USD=[(D("2026-10-01"), Decimal("1.10"))])
    stale = fx.closing("USD", D("2026-10-09"))
    assert stale.value is None and stale.reason == "fx_stale:USD@2026-10-09"
    assert fx.closing("USD", D("2026-10-08")).value == Decimal("1.10")  # seven days: still fine
    assert fx.closing("USD", D("2026-09-30")).reason == "fx_unavailable:USD@2026-09-30"


def test_a_currency_never_fetched_or_not_published_is_not_convertible():
    got = book().closing("CLP", D("2026-10-19"))
    assert got.value is None and got.reason == "fx_unavailable:CLP@2026-10-19"
    assert book().average("CLP", D("2025-01-01"), D("2025-12-31")).reason == (
        "fx_unavailable:CLP@2025-01-01..2025-12-31")


def test_the_euro_needs_no_series():
    fx = book()
    assert fx.closing("EUR", D("2026-10-19")) == Rate(Decimal(1), None, "EUR")
    assert fx.average("EUR", D("2025-01-01"), D("2025-12-31")).value == Decimal(1)


def test_the_annual_average_is_the_mean_of_the_published_rates():
    # 181 days at 1.00 (1 Jan - 30 Jun) and 184 days at 2.00 (1 Jul - 31 Dec): (181 + 368) / 365
    rows = daily("USD", "2025-01-01", "2025-12-31",
                 lambda d: "1.00" if d < D("2025-07-01") else "2.00")
    got = book(USD=rows).average("USD", D("2025-01-01"), D("2025-12-31"))
    assert got.value == Decimal(549) / Decimal(365)
    assert got.basis == "average 2025-01-01..2025-12-31"


def test_the_average_ignores_rates_outside_the_period():
    rows = daily("USD", "2024-12-01", "2026-01-31", lambda d: "9.00")
    rows = [(d, Decimal(1) if D("2025-01-01") <= d <= D("2025-12-31") else r) for d, r in rows]
    assert book(USD=rows).average("USD", D("2025-01-01"), D("2025-12-31")).value == Decimal(1)


def test_a_period_the_series_does_not_cover_has_no_average():
    late = daily("USD", "2025-03-01", "2025-12-31", lambda d: "1.00")
    assert book(USD=late).average("USD", D("2025-01-01"), D("2025-12-31")).reason == (
        "fx_coverage:USD@2025-01-01..2025-12-31")
    early = daily("USD", "2025-01-01", "2025-09-30", lambda d: "1.00")
    assert book(USD=early).average("USD", D("2025-01-01"), D("2025-12-31")).value is None
    gap = (daily("USD", "2025-01-01", "2025-05-31", lambda d: "1.00")
           + daily("USD", "2025-06-15", "2025-12-31", lambda d: "1.00"))
    assert book(USD=gap).average("USD", D("2025-01-01"), D("2025-12-31")).value is None
    edge = (daily("USD", "2025-01-01", "2025-05-31", lambda d: "1.00")
            + daily("USD", "2025-06-10", "2025-12-31", lambda d: "1.00"))  # a ten-day jump
    assert book(USD=edge).average("USD", D("2025-01-01"), D("2025-12-31")).value == 1


def test_converting_divides_by_the_rate_and_crosses_through_the_euro():
    usd, gbp = Rate(Decimal("1.10"), None, "x"), Rate(Decimal("0.85"), None, "x")
    assert convert(Decimal(110), usd, Rate(Decimal(1), None, "EUR")) == Decimal(100)
    # 100 GBP is 100 / 0.85 EUR, which is 100 / 0.85 * 1.10 USD
    assert convert(Decimal(100), gbp, usd) == Decimal(100) / Decimal("0.85") * Decimal("1.10")
    assert convert(Decimal(5), Rate(None, "fx_stale:USD@d", ""), usd) is None


# ---- the fetch -------------------------------------------------------------------------------


class Net:
    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def __call__(self, url, headers):
        self.calls.append(url)
        return self.answers.get(url, (404, b""))


def fetcher(tmp_path, net):
    return CachedFetcher(tmp_path / "cache", transport=net, min_interval=0,
                         today=lambda: D("2026-10-21"))


def test_fetch_fx_stores_every_row_and_a_second_fetch_does_not_duplicate(tmp_path):
    url = URL_ECB.format(currency="USD", start="2026-10-01")
    net = Net({url: (200, ecb_csv("USD", [("2026-10-01", "1.1298"), ("2026-10-02", "1.1225")]))})
    store = Store(":memory:")
    assert fetch_fx(fetcher(tmp_path, net), store, "USD", D("2026-10-01"), "2026-10-21") == 2
    fetch_fx(fetcher(tmp_path, net), store, "USD", D("2026-10-01"), "2026-10-21")
    assert store.fx_rates("USD") == [(D("2026-10-01"), Decimal("1.1298")),
                                     (D("2026-10-02"), Decimal("1.1225"))]
    assert FxBook.load(store, ["USD", "EUR"]).closing("USD", D("2026-10-02")).value == Decimal(
        "1.1225")
    store.close()


def test_a_currency_the_ecb_does_not_publish_is_not_convertible(tmp_path):
    with pytest.raises(FxError, match="not_convertible:CLP"):
        fetch_fx(fetcher(tmp_path, Net({})), Store(":memory:"), "CLP", D("2026-10-01"), "x")


def test_a_failing_source_is_said_not_hidden_and_stores_nothing(tmp_path):
    url = URL_ECB.format(currency="USD", start="2026-10-01")
    store = Store(":memory:")
    with pytest.raises(FxError, match="source_unavailable"):
        fetch_fx(fetcher(tmp_path, Net({url: (500, b"")})), store, "USD", D("2026-10-01"), "x")
    assert store.fx_rates("USD") == []


@pytest.mark.parametrize("status", [403, 429])
def test_a_source_that_refuses_is_a_refusal_not_just_an_unavailable_source(tmp_path, status):
    url = URL_ECB.format(currency="USD", start="2026-10-01")
    store = Store(":memory:")
    with pytest.raises(FxRefused, match="source_refused"):
        fetch_fx(fetcher(tmp_path, Net({url: (status, b"")})), store, "USD", D("2026-10-01"), "x")
    assert issubclass(FxRefused, FxError) and store.fx_rates("USD") == []


def test_the_euro_is_not_fetched(tmp_path):
    net = Net({})
    assert fetch_fx(fetcher(tmp_path, net), Store(":memory:"), "EUR", D("2026-10-01"), "x") == 0
    assert net.calls == []


@pytest.mark.parametrize("code", ["USD+GBP", "USD/..", "us", "DOLLAR", ""])
def test_a_currency_code_that_is_not_three_capital_letters_never_reaches_the_url(tmp_path, code):
    net = Net({})
    with pytest.raises(FxError, match="not_convertible"):
        fetch_fx(fetcher(tmp_path, net), Store(":memory:"), code, D("2026-10-01"), "x")
    assert net.calls == []


def test_an_unreadable_answer_is_not_kept_in_the_cache_for_the_rest_of_the_day(tmp_path):
    url = URL_ECB.format(currency="USD", start="2026-10-01")
    net = Net({url: (200, b"<html>maintenance</html>")})
    store = Store(":memory:")
    with pytest.raises(FxError):
        fetch_fx(fetcher(tmp_path, net), store, "USD", D("2026-10-01"), "x")
    net.answers[url] = (200, ecb_csv("USD", [("2026-10-01", "1.1298")]))
    assert fetch_fx(fetcher(tmp_path, net), store, "USD", D("2026-10-01"), "x") == 1
    assert len(net.calls) == 2  # the bad body was evicted, so the second run asked again
    store.close()


def test_the_default_start_is_about_eleven_years_back_and_a_leap_day_does_not_break_it():
    assert default_start(D("2026-10-21")) == D("2015-10-21")
    assert default_start(D("2028-02-29")) == D("2017-02-28")


# ---- the command -----------------------------------------------------------------------------


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def test_valor_fx_stores_the_series_and_reports_each_currency(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_acme(cache)
    seed_cache(cache, URL_ECB.format(currency="USD", start="2026-10-01"),
               ecb_csv("USD", [("2026-10-01", "1.1298"), ("2026-10-02", "1.1225")]), "2026-10-21")
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, out = run(capsys, env, "fx", "USD", "--from", "2026-10-01")
    assert code == 0 and out["currencies"] == [
        {"currency": "USD", "rows": 2, "first": "2026-10-01", "last": "2026-10-02"}]
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    assert len(store.fx_rates("USD")) == 2
    store.close()


def test_valor_fx_stops_asking_after_a_refusal_and_says_which_currencies_were_skipped(
        capsys, tmp_path, monkeypatch):
    asked = []

    def refuse(fetcher, store, currency, start, fetched_on):
        asked.append(currency)
        raise FxRefused(f"source_refused:{currency}")

    monkeypatch.setattr(fx_module, "fetch_fx", refuse)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, out = run(capsys, env, "fx", "USD", "GBP", "JPY", "--from", "2026-10-01")
    assert code == 1 and out["error"] == "fx_failed" and asked == ["USD"]
    assert [c["currency"] for c in out["currencies"]] == ["USD", "GBP", "JPY"]
    assert out["currencies"][0]["error"] == "source_refused:USD"
    assert all(c["error"].startswith("source_unavailable:skipped") for c in out["currencies"][1:])


def test_valor_fx_reports_the_currency_that_failed_and_exits_with_an_error(capsys, tmp_path):
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, out = run(capsys, env, "fx", "CLP", "--from", "2026-10-01")
    assert code == 1 and out["error"] == "fx_failed" and "CLP" in out["message"]
    assert out["currencies"][0]["error"].startswith("source_unavailable")
```

En `tests/test_store.py`, añade al final:

```python


def test_fx_rates_are_kept_per_currency_in_date_order_and_refetching_replaces_them(store):
    from datetime import date

    rows = [(date(2026, 10, 2), Decimal("1.1225")), (date(2026, 10, 1), Decimal("1.1298"))]
    assert store.replace_fx("USD", rows, "2026-10-21") == 2
    store.replace_fx("GBP", [(date(2026, 10, 1), Decimal("0.85373"))], "2026-10-21")
    assert store.fx_rates("USD") == [(date(2026, 10, 1), Decimal("1.1298")),
                                     (date(2026, 10, 2), Decimal("1.1225"))]
    store.replace_fx("USD", [(date(2026, 10, 2), Decimal("1.2000"))], "2026-10-22")
    assert dict(store.fx_rates("USD"))[date(2026, 10, 2)] == Decimal("1.2000")
    assert len(store.fx_rates("USD")) == 2 and len(store.fx_rates("GBP")) == 1
    assert store.fx_rates("JPY") == []
```

En `tests/test_quote_real.py`, añade al final:

```python


def test_a_real_ecb_series_is_ascending_positive_and_reads_back_a_closing_rate():
    from valor.fx import FxBook, parse_ecb

    body, _ = captured("USD-ecb.csv")
    rows = parse_ecb(body)
    assert len(rows) > 400 and rows == sorted(rows)
    assert all(rate > 0 for _, rate in rows) and 0.5 < float(rows[-1][1]) < 2
    last_day, last_rate = rows[-1]
    assert FxBook({"USD": rows}).closing("USD", last_day).value == last_rate
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_store.py -q
.venv/bin/python -m pytest tests/test_fx.py -q
```

Esperado: `1 failed` en la primera (`AttributeError: 'Store' object has no attribute 'replace_fx'`) y un error de recolección con `ModuleNotFoundError: No module named 'valor.fx'` en la segunda.

- [ ] **Step 3: Implementar**

En `src/valor/store.py`, sustituye:

```python
    # ---- quotes ----------------------------------------------------------------------------
```

por:

```python
    # ---- fx rates --------------------------------------------------------------------------

    def replace_fx(self, currency: str, rows: Iterable[tuple[date, Decimal]],
                   fetched_on: str) -> int:
        """Insert or overwrite the daily rows of one currency (units per 1 EUR)."""
        data = [(currency, d.isoformat(), format(r, "f"), fetched_on) for d, r in rows]
        with self.transaction() as db:
            db.executemany(
                "INSERT OR REPLACE INTO fx_rate (currency, rate_date, rate, fetched_on) "
                "VALUES (?,?,?,?)", data)
        return len(data)

    def fx_rates(self, currency: str) -> list[tuple[date, Decimal]]:
        rows = self.conn.execute(
            "SELECT rate_date, rate FROM fx_rate WHERE currency = ? ORDER BY rate_date",
            (currency,)).fetchall()
        return [(date.fromisoformat(r["rate_date"]), Decimal(r["rate"])) for r in rows]

    # ---- quotes ----------------------------------------------------------------------------
```

En `src/valor/store.py`, sustituye:

```python
from dataclasses import dataclass, field
from decimal import Decimal
```

por:

```python
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
```

Fichero `src/valor/fx.py`:

```python
"""ECB reference rates: the annual average for flows, the closing rate for balances, and the
rate of the quote's date for the share price. A rate is units of the currency per 1 EUR, so
converting to euros divides.

The series are fetched by ``valor fx`` and stored; everything here reads stored rows, so a
read command never touches the network.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from valor.http import CachedFetcher, FetchError, SourceRefused
from valor.store import Store

URL_ECB = ("https://data-api.ecb.europa.eu/service/data/EXR/D.{currency}.EUR.SP00.A"
           "?startPeriod={start}&format=csvdata&detail=dataonly")
USER_AGENT = "valor/0.1 (personal research tool)"
STALE_DAYS = 7  # a closing rate older than this is not the rate of that date
HISTORY_DAYS = 11 * 365 + 3  # eleven years of history by default (the three days cover leap years)
EDGE_DAYS = 7  # an average needs rows within a week of both ends of the period...
MAX_GAP_DAYS = 10  # ...and no hole longer than this between two of them (a holiday week fits)


class FxError(Exception):
    """A series that cannot be fetched or read: the currency is not convertible, or the source failed."""


class FxRefused(FxError):
    """The source refused the request (HTTP 403 or 429): the caller must stop asking, not retry."""


@dataclass(frozen=True)
class Rate:
    value: Decimal | None  # units of currency per 1 EUR
    reason: str | None = None  # why there is no value
    basis: str = ""  # what the value is, for the footnote: "closing 2026-10-16"


def parse_ecb(body: bytes) -> list[tuple[date, Decimal]]:
    """(date, rate) ascending, from the SDMX CSV; observations without a value are skipped."""
    try:
        reader = csv.DictReader(io.StringIO(body.decode("utf-8")))
        rows = [(date.fromisoformat(r["TIME_PERIOD"]), Decimal(r["OBS_VALUE"]))
                for r in reader if r.get("OBS_VALUE")]
    except (KeyError, ValueError, ArithmeticError, UnicodeDecodeError) as exc:
        raise FxError(f"unreadable ECB answer ({type(exc).__name__}: {exc})") from exc
    if not rows:
        raise FxError("the ECB answer holds no rates")
    return sorted(rows)


def default_start(today: date) -> date:
    """The first day fetched when ``--from`` is not given (no ``replace(year=...)``: it fails on 29 Feb)."""
    return today - timedelta(days=HISTORY_DAYS)


def fetch_fx(fetcher: CachedFetcher, store: Store, currency: str, start: date,
             fetched_on: str) -> int:
    """Fetch and store the daily series of one currency since ``start``; the euro has none."""
    if not re.fullmatch(r"[A-Z]{3}", currency):  # it goes into the URL: never anything else
        raise FxError(f"not_convertible:{currency!r} (not a three-letter currency code)")
    if currency == "EUR":
        return 0
    url = URL_ECB.format(currency=currency, start=start.isoformat())
    try:
        body = fetcher.get(url, max_age_days=0).body
    except SourceRefused as exc:
        raise FxRefused(f"source_refused:{exc}") from exc
    except FetchError as exc:
        if "HTTP 404" in str(exc):
            raise FxError(f"not_convertible:{currency} (the ECB does not publish it)") from exc
        raise FxError(f"source_unavailable:{exc}") from exc
    try:
        rows = parse_ecb(body)
    except FxError:
        if not fetcher.offline:  # a bad body must not be served as fresh for the rest of the day
            for path in fetcher._paths(url):
                path.unlink(missing_ok=True)
        raise
    return store.replace_fx(currency, rows, fetched_on)


class FxBook:
    """The stored series of the currencies a report needs."""

    def __init__(self, rates: dict[str, list[tuple[date, Decimal]]]):
        self._rates = rates

    @classmethod
    def load(cls, store: Store, currencies: list[str]) -> FxBook:
        return cls({c: store.fx_rates(c) for c in set(currencies) if c != "EUR"})

    def closing(self, currency: str, on: date) -> Rate:
        """The last rate published on or before ``on``, if it is at most a week old."""
        if currency == "EUR":
            return Rate(Decimal(1), None, "EUR")
        rows = self._rates.get(currency, [])
        before = [(d, r) for d, r in rows if d <= on]
        if not before:
            return Rate(None, f"fx_unavailable:{currency}@{on.isoformat()}")
        day, rate = before[-1]
        if (on - day).days > STALE_DAYS:
            return Rate(None, f"fx_stale:{currency}@{on.isoformat()}")
        return Rate(rate, None, f"closing {day.isoformat()}")

    def average(self, currency: str, start: date, end: date) -> Rate:
        """The mean of the rates published in the period, only if the series covers it."""
        if currency == "EUR":
            return Rate(Decimal(1), None, "EUR")
        span = f"{currency}@{start.isoformat()}..{end.isoformat()}"
        rows = [(d, r) for d, r in self._rates.get(currency, []) if start <= d <= end]
        if not rows:
            return Rate(None, f"fx_unavailable:{span}")
        days = [d for d, _ in rows]
        if (days[0] - start > timedelta(days=EDGE_DAYS)
                or end - days[-1] > timedelta(days=EDGE_DAYS)
                or any((b - a).days > MAX_GAP_DAYS for a, b in zip(days, days[1:], strict=False))):
            return Rate(None, f"fx_coverage:{span}")
        mean = sum((r for _, r in rows), Decimal(0)) / len(rows)
        return Rate(mean, None, f"average {start.isoformat()}..{end.isoformat()}")


def convert(amount: Decimal, source: Rate, target: Rate) -> Decimal | None:
    """``amount`` of the source currency in the target currency, through the euro."""
    if source.value is None or target.value is None:
        return None
    return amount / source.value * target.value
```

En `src/valor/cli.py`, sustituye:

```python
def cmd_quote(ctx: Context, args: argparse.Namespace) -> None:
```

por:

```python
def _ecb_fetcher(ctx: Context) -> CachedFetcher:
    """The ECB data API needs no key: it is asked with its own User-Agent, not the SEC's (the global
    check of the contact address still runs once in ``main``)."""
    return CachedFetcher(ctx.config.cache_dir, user_agent=fx.USER_AGENT, offline=ctx.config.offline)


def cmd_fx(ctx: Context, args: argparse.Namespace) -> None:
    """Write command: fetch the ECB daily series of the currencies and store them."""
    try:
        start = date.fromisoformat(args.start) if args.start else fx.default_start(date.today())
    except ValueError:
        raise CliError("usage", f"--from must be YYYY-MM-DD, not {args.start!r}") from None
    fetcher, results, failed, refused = _ecb_fetcher(ctx), [], False, False
    for currency in dict.fromkeys(c.upper() for c in args.currencies):
        if refused:  # the source said no: the rest are not asked, and the output says so
            results.append({"currency": currency, "error": "source_unavailable:skipped after the "
                                                           "source refused an earlier request"})
            continue
        try:
            fx.fetch_fx(fetcher, ctx.store, currency, start, date.today().isoformat())
        except fx.FxError as exc:
            results.append({"currency": currency, "error": str(exc)})
            failed = True
            refused = isinstance(exc, fx.FxRefused)
            continue
        rows = ctx.store.fx_rates(currency)
        results.append({"currency": currency, "rows": len(rows),
                        "first": rows[0][0].isoformat() if rows else None,
                        "last": rows[-1][0].isoformat() if rows else None})
    if failed:
        raise CliError("fx_failed", "some currencies could not be fetched: "
                       + ", ".join(r["currency"] for r in results if "error" in r),
                       currencies=results)
    _emit({"currencies": results})


def cmd_quote(ctx: Context, args: argparse.Namespace) -> None:
```

En `src/valor/cli.py`, sustituye:

```python
import valor.quote as market
from valor.chart import Chart, ChartError, load_us_gaap
```

por:

```python
import valor.fx as fx
import valor.quote as market
from valor.chart import Chart, ChartError, load_us_gaap
```

En `src/valor/cli.py`, sustituye:

```python
    s = sub.add_parser("quote", help="fetch and store the share price (one permitted source "
                                     "today: confirm it with --price)")
```

por:

```python
    s = sub.add_parser("fx", help="fetch and store the ECB daily rates of some currencies")
    s.add_argument("currencies", nargs="+")
    s.add_argument("--from", dest="start", help="first day to fetch (default: eleven years back)")
    s.set_defaults(func=cmd_fx)
    s = sub.add_parser("quote", help="fetch and store the share price (one permitted source "
                                     "today: confirm it with --price)")
```

En `tools/capture_quotes.py`, sustituye:

```python
from valor.quote import URL_AV
```

por:

```python
from valor.fx import URL_ECB
from valor.quote import URL_AV
```

En `tools/capture_quotes.py`, sustituye:

```python
    "IBM-alphavantage-quote.json": f"{URL_AV}?function=GLOBAL_QUOTE&symbol=IBM&apikey=demo",
}
```

por:

```python
    "IBM-alphavantage-quote.json": f"{URL_AV}?function=GLOBAL_QUOTE&symbol=IBM&apikey=demo",
    "USD-ecb.csv": URL_ECB.format(currency="USD", start="2024-01-01"),
}
```

- [ ] **Step 3b (CONTROLLER-ONLY, red en vivo): capturar la serie del BCE**

El implementador **no ejecuta este paso**: no usa la red ni abre `~/.config/valor/config.toml`; se detiene aquí y devuelve `NEEDS_CONTROLLER`. El controlador captura la serie una sola vez y reanuda:

Ejecuta:

```bash
PYTHONPATH=src .venv/bin/python tools/capture_quotes.py
```

Esperado: `USD-ecb.csv` con su tamaño en bytes, y los otros dos ficheros ya capturados, sin tocar (`kept`).

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1318 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

Ejecuta:

```bash
git add src/valor/fx.py src/valor/store.py src/valor/cli.py tools/capture_quotes.py tests/test_fx.py tests/test_store.py tests/test_quote_real.py tests/golden/quotes
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: ECB reference rates, stored and read without the network"
```

---

### Task 6: El núcleo de las métricas (`Val`, `Grid`) y las marcas Q y M

Todas las métricas siguientes se apoyan en tres piezas pequeñas que se escriben una vez y se prueban a fondo aquí: `Val` (un número o un nulo, con su estado, sus banderas, su motivo y las cifras de las que sale), `calc` (la única forma de combinar `Val`: propaga el primer nulo nombrándolo, el estado más débil y la unión de banderas) y `Grid` (las cifras anuales de una empresa, con la regla de cero asumido y la media de saldos que avisa si cruza un cambio de base contable). La spec lo pide así: «una métrica con cualquier entrada `null` es `null` con la entrada que falta nombrada; un denominador ≤ 0 da `not_meaningful` con el motivo; la marca de cada métrica es la más débil de sus entradas».

Seis decisiones, anotadas en «Decisiones fuera de la spec»: (1) la bandera de dato de mercado es la cadena `"market"` dentro de `Val.flags`, **no** un valor nuevo de `Flag` (el conjunto de banderas de `Fact` es el de la spec y una prueba del Plan 1 lo fija); (2) una entrada cuya razón es `no_filing_for_year` convierte la métrica en `missing` con motivo `insufficient_history:<entrada>`, que es como la spec llama a «faltan años» (el motivo de la cifra sigue siendo `no_filing_for_year`); (3) un cero asumido (línea no etiquetada que la spec manda tratar como 0) lleva una nota `assumed_zero:<línea>@<año>` y nunca se confunde con un hueco por conflicto o por falta de informe; (4) **un año desplazado por una colisión de etiquetas no es una historia corta**: cuando dos ejercicios de una empresa caen en la misma etiqueta de año, el Plan 1 deja el año desplazado como `missing` con la razón `no_filing_for_year` **y** `detail.label_collision` (`normalise.py`), para que no se pierda sin rastro. Aquí ese año **sigue contando como año con informe** en `Grid.years` y su hueco tiene su propio motivo, `label_collision` (que `calc` propaga como `label_collision:<entrada>`), en vez de `insufficient_history`, que en una ventana de diez años haría pasar un agujero en medio por una historia corta al principio; (5) **las marcas del Plan 1 viajan hasta las métricas, todas**: `E`, `J`, `R` y `N` son `Flag` y `from_fact` ya las copiaba, pero el Plan 1 saca `G` y `S` de `fact.detail` (`gate_unchecked`, `original_basis_unknown`, `history[].basis_unknown`) y `mark_of` no sabía pintar `N`, de modo que una métrica calculada con una cifra `✓N`, `✓G` o `✓S` imprimía `✓`. Se añade `caveats(fact)` a `marks.py`, que convierte esos dos avisos de `detail` en banderas (`"gate_unchecked"`, `"basis_unknown"`, cadenas como `"market"`), `from_fact` copia `caveats(fact)` en vez de `fact.flags`, y `mark_of` pinta las siete letras en un orden fijo: **E J R G S N M**. La lista de las reexpresiones con su valor original sale en la tabla `restatements` de `report-tables` (Task 14). (6) **la letra de la media que cruza un cambio de base es `M`** (de «mezcla»), no `B`: la `B` es el nivel B de fuentes de la spec y el Plan 1 la descartó como marca. Se añade `M` al final (`✓JRM`), porque las seis anteriores son del Plan 1 y conservan su orden. Solo `Q` y `M` son marcas nuevas de este plan; `R`, `G`, `S` y `N` son del Plan 1.

**Files:**
- Create: `src/valor/calc.py`, `tools/mutate.py`, `tools/mutations.toml`, `tests/metric_support.py`, `tests/test_calc.py`, `tests/test_marks.py`, `tests/test_mutate.py`
- Modify: `src/valor/marks.py` (se **amplía**: conserva `NO_VALUE`, `LEGEND`, `legend`, `_basis_unknown` y `mark`, que importa `cli.py`), `README.md` (el bloque de marcas), `docs/superpowers/specs/2026-10-21-value-analyst-design.md` (la lista de marcas)

**Interfaces:**
- Consumes: `Fact`, `Flag`, `Status`, `Source`, `NOT_TAGGED`, `NO_FILING_FOR_YEAR`, `INSUFFICIENT_HISTORY` (`model.py`); `company.detail["basis_events"]` (Task 3: `[{"id", "first_fiscal_year", "lines", ...}]`).
- Produces: `Val` (`name`, `value`, `status`, `reason`, `flags`, `notes`, `inputs`, `detail`; `.mark`, `.as_dict()`), `calc(name, fn, *inputs, flags=(), notes=(), detail=None) -> Val`, `div(numerator, denominator, what)`, `NotMeaningful`, `from_fact`, `missing`, `assumed_zero`, `weakest`, `MARKET`, `LABEL_COLLISION`; `Grid(facts, basis_events=())` con `years`, `first_year`, `v(line, year)`, `opt(line, year)`, `tagged(line, year)`, `average(name, year, series, lines)`; en `marks.py`: `mark_of(value, status, flags)`, `caveats(fact)`, `MARKET`, y las marcas nuevas `Q` (dato de mercado) y `M` (media que cruza un cambio de base contable), además de las del Plan 1 (`E J R G S N`); `tools/mutate.py` (siembra cada fallo de `tools/mutations.toml`, ejecuta las pruebas que deben verlo y exige que mueran; sale con 1 si alguno sobrevive o no se puede aplicar). Cada tarea siguiente añade sus mutaciones a ese fichero.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/metric_support.py`:

```python
"""Hand-built annual figures for the metric tests: chart lines by fiscal year, in plain units."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from valor.calc import Grid
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Fact, Flag, Source, Status


@dataclass(frozen=True)
class C:
    """A figure that is not a plain official one: another status, flags, or a reason for a null."""

    value: Any
    status: Status = Status.OFFICIAL
    flags: tuple[Flag, ...] = ()
    reason: str | None = None


def one_fact(line: str, year: int, cell: Any, first: int) -> Fact:
    end = f"{year}-12-31"
    if year < first:
        return Fact("t", line, year, end, Source.SEC_XBRL, Status.MISSING, reason=NO_FILING_FOR_YEAR)
    c = cell if isinstance(cell, C) else C(cell)
    if c.value is None:
        status = Status.MISSING if c.status == Status.OFFICIAL else c.status
        return Fact("t", line, year, end, Source.SEC_XBRL, status, reason=c.reason or NOT_TAGGED,
                    flags=c.flags)
    return Fact("t", line, year, end, Source.SEC_XBRL, c.status, value=Decimal(str(c.value)),
                unit="USD", currency="USD", document="DOC", concept=f"us-gaap:{line}", flags=c.flags)


def facts_of(lines: Mapping[str, Mapping[int, Any] | Sequence[Any]], *,
             years: Sequence[int] | None = None, first: int | None = None) -> list[Fact]:
    """``lines``: line -> {year: figure} or a list aligned with ``years``. A year of ``years``
    that a line does not give is a line the filer does not tag; a year before ``first`` is a year
    with no filing (a short history)."""
    if years is None:
        keys = sorted({y for v in lines.values() if isinstance(v, Mapping) for y in v})
        years = range(keys[0], keys[-1] + 1)
    first = years[0] if first is None else first
    out = []
    for line, series in lines.items():
        by_year = series if isinstance(series, Mapping) else dict(zip(years, series, strict=True))
        out.extend(one_fact(line, y, by_year.get(y), first) for y in years)
    return out


def grid(lines: Mapping[str, Mapping[int, Any] | Sequence[Any]], *, years: Sequence[int] | None = None,
         first: int | None = None, events: Sequence[Mapping[str, Any]] = ()) -> Grid:
    return Grid(facts_of(lines, years=years, first=first), events)
```

Fichero `tests/test_calc.py`:

```python
from decimal import Decimal

import pytest
from metric_support import C, facts_of, grid

from valor.calc import (
    LABEL_COLLISION,
    MARKET,
    Grid,
    NotMeaningful,
    Val,
    assumed_zero,
    calc,
    div,
    from_fact,
    missing,
    weakest,
)
from valor.model import NO_FILING_FOR_YEAR, Fact, Flag, Source, Status

D = Decimal


def make(name, value, **kw):
    return Val(name, D(value), Status.OFFICIAL, **kw)


def test_a_value_taken_from_a_fact_keeps_its_status_flags_and_names_itself_as_its_input():
    [fact] = facts_of({"ebit": {2023: C(50, Status.OFFICIAL_INCONSISTENT, (Flag.JUDGEMENT,))}})
    v = from_fact(fact)
    assert (v.name, v.value, v.status) == ("ebit@2023", D(50), Status.OFFICIAL_INCONSISTENT)
    assert v.flags == {Flag.JUDGEMENT} and v.inputs == ("ebit@2023",)


def test_a_result_is_as_weak_as_its_weakest_input_and_carries_all_the_flags():
    a = make("a", 10, flags=frozenset({Flag.ESTIMATE}), inputs=("a",))
    b = Val("b", D(4), Status.OFFICIAL_INCONSISTENT, flags=frozenset({MARKET}), inputs=("b",))
    out = calc("a_over_b", lambda x, y: x / y, a, b)
    assert out.value == D("2.5") and out.status == Status.OFFICIAL_INCONSISTENT
    assert out.flags == {Flag.ESTIMATE, MARKET} and out.inputs == ("a", "b")


def test_the_first_null_input_is_named_in_the_reason_and_nothing_is_computed():
    called = []
    out = calc("ratio", lambda x, y: called.append(1) or x / y, make("a", 1),
               missing("b@2023", "not_tagged"), missing("c@2023", "conflict:concepts"))
    assert (out.value, out.status) == (None, Status.MISSING)
    assert out.reason == "missing_input:b@2023(not_tagged)" and not called


def test_a_year_before_the_first_report_is_a_short_history_not_a_plain_gap():
    out = calc("roce@2020", lambda x: x, missing("total_assets@2019", "no_filing_for_year"))
    assert out.reason == "insufficient_history:total_assets@2019"
    again = calc("outer", lambda x: x, out)  # the root cause travels up untouched
    assert again.reason == "insufficient_history:total_assets@2019"


def test_a_year_displaced_by_a_label_collision_is_a_gap_of_its_own_not_a_short_history():
    facts = facts_of({"total_assets": [100, 110, 120]}, years=[2021, 2022, 2023])
    note = {"ends": ["2022-12-30", "2022-12-31"], "displaced_by": 2023}
    facts[1] = Fact("t", "total_assets", 2022, "2022-12-31", Source.SEC_XBRL, Status.MISSING,
                    reason=NO_FILING_FOR_YEAR, detail={"label_collision": note})
    g = Grid(facts)
    assert g.years == [2021, 2022, 2023]  # the displaced year still is a year with a report
    gap = g.v("total_assets", 2022)
    assert gap.reason == LABEL_COLLISION and gap.detail["label_collision"] == note
    out = calc("roce@2023", lambda a, b: a + b, g.v("total_assets", 2023), gap)
    assert out.reason == "label_collision:total_assets@2022"
    assert calc("outer", lambda x: x, out).reason == out.reason  # the root cause travels up
    before_first = grid({"total_assets": [1, 2, 3]}, years=[2020, 2021, 2022], first=2021)
    assert before_first.v("total_assets", 2020).reason == "no_filing_for_year"  # a true short history


def test_a_missing_input_reason_is_not_wrapped_again_by_the_next_metric():
    inner = calc("inner", lambda x: x, missing("ebit@2023", "not_tagged"))
    outer = calc("outer", lambda x: x, inner)
    assert outer.reason == "missing_input:ebit@2023(not_tagged)"


def test_a_denominator_at_or_below_zero_is_not_meaningful_never_a_number():
    for bad in (0, -5):
        out = calc("m@2023", lambda a, b: div(a, b, "base"), make("a", 1), make("b", bad))
        assert (out.value, out.status, out.reason) == (None, Status.NOT_MEANINGFUL,
                                                         "denominator<=0:base")


def test_a_not_meaningful_input_makes_the_next_metric_not_meaningful_naming_why():
    tax = calc("tax_rate@2023", lambda: (_ for _ in ()).throw(NotMeaningful("tax_rate_outside_0_1")))
    roic = calc("roic@2023", lambda t: t, tax)
    assert roic.status == Status.NOT_MEANINGFUL
    assert roic.reason == "input_not_meaningful:tax_rate@2023(tax_rate_outside_0_1)"
    deeper = calc("deeper", lambda t: t, roic)
    assert deeper.reason == roic.reason  # the root cause, not a chain


def test_a_zero_that_was_assumed_says_so_and_a_real_gap_is_never_turned_into_one():
    g = Grid(facts_of({"lease_current": {2022: None, 2023: 7},
                       "minorities_bs": {2022: C(None, Status.CONFLICT, reason="conflict:concepts"),
                                         2023: 1}}, years=[2021, 2022, 2023], first=2022))
    zero = g.opt("lease_current", 2022)
    assert zero.value == 0 and zero.notes == ("assumed_zero:lease_current@2022",)
    assert g.opt("lease_current", 2023).value == 7 and not g.opt("lease_current", 2023).notes
    assert g.opt("minorities_bs", 2022).value is None  # in conflict: not zero
    assert g.opt("lease_current", 2021).reason == "no_filing_for_year"  # before the first report
    assert g.opt("nonexistent_line", 2023).value == 0  # an absent line is a line not tagged


def test_a_strict_lookup_of_a_line_the_filer_does_not_tag_is_a_named_gap():
    g = grid({"revenue": {2022: 10, 2023: None}})
    assert g.v("revenue", 2023).reason == "not_tagged"
    assert g.v("revenue", 2022).value == 10 and g.v("revenue", 2022).inputs == ("revenue@2022",)
    assert g.v("revenue", 2030).reason == "no_filing_for_year"
    assert not g.tagged("revenue", 2023) and g.tagged("revenue", 2022)


def test_the_years_with_a_report_start_at_the_first_year_the_filer_has_data():
    g = grid({"revenue": [1, 2, 3, 4]}, years=[2020, 2021, 2022, 2023], first=2021)
    assert g.years == [2021, 2022, 2023] and g.first_year == 2021


def test_interim_figures_never_enter_the_annual_grid():
    facts = facts_of({"revenue": {2023: 10}})
    from dataclasses import replace
    interim = replace(facts[0], value=D(99), flags=(Flag.INTERIM,))
    assert Grid([*facts, interim]).v("revenue", 2023).value == 10


def test_the_average_of_two_balances_and_the_year_it_cannot_be_taken():
    g = grid({"total_assets": [100, 120, 140]}, years=[2021, 2022, 2023], first=2021)
    avg = g.average("avg_assets@2023", 2023, lambda y: g.v("total_assets", y), ["total_assets"])
    assert avg.value == 130 and avg.inputs == ("total_assets@2022", "total_assets@2023")
    first = g.average("avg_assets@2021", 2021, lambda y: g.v("total_assets", y), ["total_assets"])
    assert first.reason == "insufficient_history:total_assets@2020"


def test_an_average_across_an_accounting_basis_break_is_flagged_and_still_computed():
    event = {"id": "asc842", "first_fiscal_year": 2020, "lines": ["total_assets"]}
    g = grid({"total_assets": [100, 150, 160, 170], "equity_attrib": [10, 11, 12, 13]},
             years=[2019, 2020, 2021, 2022], events=[event])
    over = g.average("a", 2020, lambda y: g.v("total_assets", y), ["total_assets"])
    assert over.value == 125 and Flag.BASIS_BREAK in over.flags
    assert over.notes == ("basis_break:asc842@2020",)
    after = g.average("a", 2021, lambda y: g.v("total_assets", y), ["total_assets"])
    assert Flag.BASIS_BREAK not in after.flags  # both balances are on the new basis
    other = g.average("e", 2020, lambda y: g.v("equity_attrib", y), ["equity_attrib"])
    assert Flag.BASIS_BREAK not in other.flags  # a line the event does not touch


def test_weakest_orders_the_statuses_by_how_much_trust_they_deserve():
    assert weakest([Status.OFFICIAL, Status.OFFICIAL_INCONSISTENT]) == Status.OFFICIAL_INCONSISTENT
    assert weakest([Status.OFFICIAL, Status.PDF_SINGLE]) == Status.PDF_SINGLE
    assert weakest([Status.OFFICIAL]) == Status.OFFICIAL


def test_as_dict_leaves_out_what_is_empty_and_shows_the_mark():
    v = Val("x@2023", D("1.5"), Status.OFFICIAL, flags=frozenset({Flag.ESTIMATE}),
            notes=("n",), inputs=("a@2023",))
    assert v.as_dict() == {"value": D("1.5"), "status": "official", "mark": "✓E",
                           "flags": ["estimate"], "notes": ["n"], "inputs": ["a@2023"]}
    gap = missing("y@2023", "not_tagged")
    assert gap.as_dict() == {"value": None, "status": "missing", "mark": "—",
                             "reason": "not_tagged"}


def test_assumed_zero_is_a_plain_value_with_a_note_and_no_inputs():
    z = assumed_zero("lease_current@2023", "lease_current")
    assert (z.value, z.inputs, z.notes) == (0, (), ("assumed_zero:lease_current",))
    with pytest.raises(NotMeaningful):
        div(D(1), D(0), "x")
```

Fichero `tests/test_marks.py`:

```python
from decimal import Decimal

import pytest

from valor.calc import MARKET, calc, from_fact
from valor.marks import LEGEND, legend, mark, mark_of
from valor.model import Fact, Flag, Source, Status


@pytest.mark.parametrize(("status", "flags", "expected"), [
    (Status.OFFICIAL, (), "✓"),
    (Status.OFFICIAL_INCONSISTENT, (), "✓!"),
    (Status.OFFICIAL, (Flag.ESTIMATE,), "✓E"),
    (Status.OFFICIAL, (Flag.ESTIMATE, Flag.JUDGEMENT), "✓EJ"),
    (Status.OFFICIAL, (Flag.BASIS_BREAK,), "✓M"),
    (Status.OFFICIAL, (Flag.JUDGEMENT, Flag.BASIS_BREAK), "✓JM"),
    (Status.OFFICIAL, (Flag.RESTATED,), "✓R"),
    (Status.OFFICIAL, (Flag.RESTATED, Flag.JUDGEMENT, Flag.BASIS_BREAK), "✓JRM"),
    (Status.OFFICIAL, (MARKET, Flag.RESTATED), "QR"),
    (Status.OFFICIAL, (MARKET,), "Q"),
    (Status.OFFICIAL, (MARKET, Flag.JUDGEMENT), "QJ"),
    (Status.OFFICIAL_INCONSISTENT, (MARKET,), "Q!"),
])
def test_the_mark_is_the_status_then_the_letters_in_a_fixed_order(status, flags, expected):
    assert mark_of(Decimal(1), status, frozenset(flags)) == expected


def test_a_figure_without_a_value_is_a_dash_whatever_its_flags():
    assert mark_of(None, Status.MISSING, frozenset({Flag.ESTIMATE})) == "—"


def test_the_mark_of_a_stored_fact_is_the_same_function():
    fact = Fact("c", "ebit", 2023, "2023-12-31", Source.SEC_XBRL, Status.OFFICIAL,
                value=Decimal(1), flags=(Flag.JUDGEMENT,))
    assert mark(fact) == "✓J"


def _fact(flags=(), detail=None):
    return Fact("c", "ebit", 2023, "2023-12-31", Source.SEC_XBRL, Status.OFFICIAL,
                value=Decimal(1), flags=tuple(flags), detail=detail or {})


@pytest.mark.parametrize(("flags", "detail", "expected"), [
    ((), {"gate_unchecked": True}, "✓G"),
    ((), {"original_basis_unknown": True}, "✓S"),
    ((), {"history": [{"basis_unknown": True}]}, "✓S"),
    ((Flag.NOT_IN_LATEST_PRESENTATION,), {}, "✓N"),
    ((Flag.RESTATED, Flag.NOT_IN_LATEST_PRESENTATION),
     {"gate_unchecked": True, "original_basis_unknown": True}, "✓RGSN"),
])
def test_a_stored_fact_keeps_the_g_s_and_n_marks_of_plan_1(flags, detail, expected):
    assert mark(_fact(flags, detail)) == expected
    assert from_fact(_fact(flags, detail)).mark == expected  # ...and so does the Val read from it


def test_a_metric_carries_the_g_s_and_n_of_every_input_it_was_computed_from():
    gate = from_fact(_fact(detail={"gate_unchecked": True}), "a")
    basis = from_fact(_fact(detail={"original_basis_unknown": True}), "b")
    moved = from_fact(_fact(flags=(Flag.NOT_IN_LATEST_PRESENTATION,)), "c")
    assert calc("x", lambda p, q, r: p + q + r, gate, basis, moved).mark == "✓GSN"
    assert calc("y", lambda p: p, gate).mark == "✓G"


def test_the_legend_explains_q_and_m_and_a_q_mark_is_not_read_as_official():
    line = legend(["Q", "✓JM", "—"])
    assert "Q market data" in line and "M average across a change of accounting basis" in line
    assert "official XBRL" in line  # from ✓JM
    assert legend(["Q"]) == "Marks: Q " + LEGEND["Q"]
    assert "✓! official, its statement fails an identity" in legend(["Q!"])
```

Fichero `tests/test_mutate.py`:

```python
import subprocess
import sys
from pathlib import Path

MUTATE = Path(__file__).parent.parent / "tools" / "mutate.py"


def project(tmp_path: Path, mutations: str) -> Path:
    (tmp_path / "m.py").write_text("def f(x):\n    return x + 1\n\n\ndef g(x):\n    return x * 2\n")
    (tmp_path / "test_m.py").write_text(
        "from m import f, g\n\n\ndef test_f():\n    assert f(1) == 2\n\n\n"
        "def test_g_is_not_really_tested():\n    assert g(0) == 0\n")
    (tmp_path / "mutations.toml").write_text(mutations)
    return tmp_path


def run(root: Path, *extra: str):
    return subprocess.run([sys.executable, str(MUTATE), "--root", str(root), "--file",
                           str(root / "mutations.toml"), *extra], capture_output=True, text=True)


ENTRY = """
[[mutation]]
task = {task}
file = "m.py"
old = '{old}'
new = '{new}'
tests = ["test_m.py"]
note = "{note}"
"""


def test_a_mutation_the_tests_see_is_killed_and_the_file_is_restored(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    before = (root / "m.py").read_text()
    done = run(root)
    assert done.returncode == 0 and "KILLED" in done.stdout and "plus" in done.stdout
    assert (root / "m.py").read_text() == before


def test_a_mutation_that_survives_fails_the_run_and_is_named(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x * 2", new="x * 3", note="times"))
    done = run(root)
    assert done.returncode == 1 and "SURVIVED" in done.stdout and "times" in done.stdout


def test_a_mutation_whose_old_text_is_not_found_once_is_broken_not_killed(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x - 1", new="x", note="absent"))
    done = run(root)
    assert done.returncode == 1 and "BROKEN" in done.stdout and "KILLED" not in done.stdout


def test_a_mutation_that_breaks_the_import_is_broken_not_killed(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="return x + 1", new="return x +", note="syntax"))
    done = run(root)
    assert done.returncode == 1 and "BROKEN" in done.stdout


def test_tests_that_fail_without_any_mutation_stop_the_run_before_a_single_kill(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus").replace(
        "test_m.py", "test_red.py"))
    (root / "test_red.py").write_text("def test_red():\n    assert False\n")
    before = (root / "m.py").read_text()
    done = run(root)
    assert done.returncode == 1 and "BASELINE_FAILED" in done.stdout and "test_red.py" in done.stdout
    assert "KILLED" not in done.stdout and (root / "m.py").read_text() == before


def test_a_task_filter_runs_only_that_tasks_mutations(tmp_path):
    both = (ENTRY.format(task=1, old="x + 1", new="x + 2", note="one")
            + ENTRY.format(task=2, old="x * 2", new="x * 3", note="two"))
    root = project(tmp_path, both)
    done = run(root, "--task", "1")
    assert done.returncode == 0 and "one" in done.stdout and "two" not in done.stdout
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_calc.py tests/test_marks.py -q -x
```

Esperado: error de recolección con `ModuleNotFoundError: No module named 'valor.calc'`.

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_mutate.py -q -x
```

Esperado: `assert (2 == 0)` y `No such file or directory` (la herramienta `tools/mutate.py` aún no existe, así que el proceso que lanza la prueba sale con 2).

- [ ] **Step 3: Implementar**

Fichero `src/valor/marks.py`. **Extiende el del Plan 1; no lo sustituye por otro distinto.** El bloque se da entero para que se pueda comparar con el real, pero es un superconjunto comprobado: **conserva** `NO_VALUE`, todas las entradas de `LEGEND` (`✓`, `✓!`, `E`, `J`, `R`, `G`, `S`, `N`, `—`, con su texto), `_basis_unknown`, `mark` y `legend` (lo que importan `cli.py` y las pruebas del Plan 1: `NO_VALUE, legend, mark` y `LEGEND`), y para un hecho del Plan 1 `mark` da la misma cadena de antes. **Añade** `Q` y `M` a `LEGEND`, `MARKET`, `GATE_UNCHECKED`, `BASIS_UNKNOWN`, `caveats`, `_SUFFIX` y `mark_of`. Precondición: `git diff 56af191 -- src/valor/marks.py` vacío; si alguien lo ha tocado desde entonces, no se sobrescribe a ciegas: se fusionan sus cambios con este bloque a mano.

```python
"""The marks printed beside every figure (XBRL-era subset plus the market mark; PDF marks come later)."""

from __future__ import annotations

from collections.abc import Collection, Iterable
from decimal import Decimal

from valor.model import Fact, Flag, Status

NO_VALUE = "—"
MARKET = "market"  # the flag of a figure that depends on a quote or a rate (not a ``Flag``)
GATE_UNCHECKED = "gate_unchecked"  # the flag G travels in, from ``detail.gate_unchecked``
BASIS_UNKNOWN = "basis_unknown"  # the flag S travels in, from ``_basis_unknown``
# What each mark says, in the order the legend prints them (``valor accounts --table``).
LEGEND = {
    "✓": "official XBRL", "✓!": "official, its statement fails an identity",
    "Q": "market data (a quote, a rate, or a figure computed with one)", "E": "estimate",
    "J": "judgement (override or judged mapping)", "R": "restated by a later filing",
    "G": "minorities gate not checked", "S": "per-share basis of a restatement unknown",
    "N": "not re-reported, under this line's concepts, by the latest filing that presents this year: "
         "it may now sit inside another line, or be tagged under another concept",
    "M": "average across a change of accounting basis (the opening balance is on the old basis)",
    NO_VALUE: "no value (the reason is in `valor gaps`)",
}


def _basis_unknown(fact: Fact) -> bool:
    """A restatement whose original (or an intermediate value) sits in a split's bracket: its
    per-share basis could not be told, so it is shown as printed and never guessed."""
    detail = fact.detail or {}
    return bool(detail.get("original_basis_unknown")
                or any(h.get("basis_unknown") for h in detail.get("history", ())))


def caveats(fact: Fact) -> frozenset[str]:
    """What a figure carries toward whatever is computed from it: its flags, and the two caveats
    that Plan 1 keeps in ``detail`` (G, S) as flags of their own."""
    out: set[str] = set(fact.flags)
    if (fact.detail or {}).get("gate_unchecked"):
        out.add(GATE_UNCHECKED)
    if _basis_unknown(fact):
        out.add(BASIS_UNKNOWN)
    return frozenset(out)


# The letters after the base, in this order (the order the legend prints them): E estimate · J
# judgement · R restated · G minorities gate not checked · S per-share basis unknown · N not in the
# latest presentation · M average across a basis break.
_SUFFIX = ((Flag.ESTIMATE, "E"), (Flag.JUDGEMENT, "J"), (Flag.RESTATED, "R"),
           (GATE_UNCHECKED, "G"), (BASIS_UNKNOWN, "S"), (Flag.NOT_IN_LATEST_PRESENTATION, "N"),
           (Flag.BASIS_BREAK, "M"))


def mark_of(value: Decimal | None, status: Status, flags: Collection[str]) -> str:
    """The mark of a figure or of a metric: the base (✓ · ✓! · Q · Q! for a figure that depends on a
    quote) then the letters its flags ask for. A metric's flags are the union of its inputs'."""
    if value is None:
        return NO_VALUE
    inconsistent = status == Status.OFFICIAL_INCONSISTENT
    if MARKET in flags:
        base = "Q!" if inconsistent else "Q"
    else:
        base = {Status.OFFICIAL: "✓", Status.OFFICIAL_INCONSISTENT: "✓!"}.get(status, NO_VALUE)
    return base + "".join(letter for flag, letter in _SUFFIX if flag in flags)


def mark(fact: Fact) -> str:
    """The mark of a stored figure (see ``mark_of``)."""
    return mark_of(fact.value, fact.status, caveats(fact))


def legend(marks: Iterable[str]) -> str:
    """One line explaining only the marks that appear in ``marks`` (nothing if there are none)."""
    used: set[str] = set()
    for m in marks:
        if m == NO_VALUE:
            used.add(NO_VALUE)
            continue
        inconsistent = m[1:2] == "!"
        used.add("Q" if m[0] == "Q" else ("✓!" if inconsistent else "✓"))
        if m[0] == "Q" and inconsistent:
            used.add("✓!")  # a quote on a statement that fails an identity: explain both
        used.update(m[2:] if inconsistent else m[1:])
    if not used:
        return ""
    return "Marks: " + " · ".join(f"{k} {v}" for k, v in LEGEND.items() if k in used)
```

Fichero `src/valor/calc.py`:

```python
"""Metric values and the one way to combine them.

A ``Val`` is a number or a null with its status, flags, the reason for a null, notes and the
stored figures it came from (``inputs``). ``calc`` is the only place where figures are combined:
a null input gives a null result that names the input, a denominator at or below zero gives
``not_meaningful``, the status is the weakest of the inputs' and the flags are their union. There
is no path that fills a gap with an estimate; the only zero that is assumed is the one the spec
asks for (``Grid.opt``), and it carries a note.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from valor.marks import MARKET, caveats, mark_of
from valor.model import INSUFFICIENT_HISTORY, NO_FILING_FOR_YEAR, NOT_TAGGED, Fact, Flag, Status

__all__ = ["LABEL_COLLISION", "MARKET", "Grid", "NotMeaningful", "Val", "assumed_zero", "calc",
           "div", "from_fact", "missing", "weakest"]

# The year a label collision displaced (Plan 1 leaves it ``missing``/``no_filing_for_year`` with
# ``detail.label_collision``): a hole in the middle of the series, not a short history.
LABEL_COLLISION = "label_collision"

# From the most to the least trusted among the statuses a figure with a value can have.
STRENGTH = (Status.OFFICIAL, Status.PDF_CHECKED, Status.PDF_CHECKED_PARTIAL, Status.PDF_SINGLE,
            Status.OFFICIAL_INCONSISTENT)


def weakest(statuses: Iterable[Status]) -> Status:
    return max(statuses, key=STRENGTH.index)


class NotMeaningful(Exception):
    """Raised inside a formula: the figure exists but means nothing (denominator ≤ 0...)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def div(numerator: Decimal, denominator: Decimal, what: str) -> Decimal:
    if denominator <= 0:
        raise NotMeaningful(f"denominator<=0:{what}")
    return numerator / denominator


def _union(*groups: Iterable[Any]) -> tuple[Any, ...]:
    return tuple(dict.fromkeys(x for group in groups for x in group))


@dataclass(frozen=True)
class Val:
    name: str  # e.g. "roce@2023"
    value: Decimal | None
    status: Status
    reason: str | None = None
    flags: frozenset[str] = frozenset()
    notes: tuple[str, ...] = ()
    inputs: tuple[str, ...] = ()
    detail: Mapping[str, Any] = field(default_factory=dict)

    @property
    def mark(self) -> str:
        return mark_of(self.value, self.status, self.flags)

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"value": self.value, "status": str(self.status), "mark": self.mark}
        if self.reason:
            out["reason"] = self.reason
        if self.flags:
            out["flags"] = sorted(str(f) for f in self.flags)
        if self.notes:
            out["notes"] = list(self.notes)
        if self.inputs:
            out["inputs"] = list(self.inputs)
        if self.detail:
            out["detail"] = dict(self.detail)
        return out


def _displaced(fact: Fact) -> bool:
    return fact.reason == NO_FILING_FOR_YEAR and LABEL_COLLISION in (fact.detail or {})


def from_fact(fact: Fact, name: str | None = None) -> Val:
    name = name or f"{fact.line_item}@{fact.fiscal_year}"
    if _displaced(fact):
        return Val(name, None, fact.status, LABEL_COLLISION, caveats(fact),
                   detail={LABEL_COLLISION: fact.detail[LABEL_COLLISION]})
    return Val(name, fact.value, fact.status, fact.reason, caveats(fact),
               inputs=(f"{fact.line_item}@{fact.fiscal_year}",) if fact.value is not None else ())


def missing(name: str, reason: str, status: Status = Status.MISSING) -> Val:
    return Val(name, None, status, reason)


def assumed_zero(name: str, what: str) -> Val:
    return Val(name, Decimal(0), Status.OFFICIAL, notes=(f"assumed_zero:{what}",))


def _null_from(name: str, culprit: Val) -> Val:
    """The null result of a formula one of whose inputs is null: the root cause, named once."""
    reason = culprit.reason or ""
    if culprit.status == Status.NOT_MEANINGFUL:
        if reason.startswith("input_not_meaningful:"):
            return Val(name, None, Status.NOT_MEANINGFUL, reason)
        return Val(name, None, Status.NOT_MEANINGFUL,
                   f"input_not_meaningful:{culprit.name}({reason})")
    if reason.startswith((INSUFFICIENT_HISTORY, "missing_input:", f"{LABEL_COLLISION}:")):
        return Val(name, None, Status.MISSING, reason)
    if reason == LABEL_COLLISION:
        return Val(name, None, Status.MISSING, f"{LABEL_COLLISION}:{culprit.name}")
    if reason == NO_FILING_FOR_YEAR:
        return Val(name, None, Status.MISSING, f"{INSUFFICIENT_HISTORY}:{culprit.name}")
    return Val(name, None, Status.MISSING, f"missing_input:{culprit.name}({reason})")


def calc(name: str, fn: Callable[..., Decimal], *inputs: Val, flags: Iterable[str] = (),
         notes: Iterable[str] = (), detail: Mapping[str, Any] | None = None) -> Val:
    for v in inputs:
        if v.value is None:
            return _null_from(name, v)
    shared: dict[str, Any] = {
        "flags": frozenset(flags).union(*(v.flags for v in inputs)),
        "notes": _union(*(v.notes for v in inputs), notes),
        "inputs": _union(*(v.inputs for v in inputs)),
    }
    try:
        value = fn(*(v.value for v in inputs))
    except NotMeaningful as exc:
        return Val(name, None, Status.NOT_MEANINGFUL, exc.reason, **shared)
    status = weakest(v.status for v in inputs) if inputs else Status.OFFICIAL
    return Val(name, value, status, detail=dict(detail or {}), **shared)


class Grid:
    """The annual figures of one company: lookups by chart line and fiscal year."""

    def __init__(self, facts: Iterable[Fact], basis_events: Sequence[Mapping[str, Any]] = ()):
        annual = [f for f in facts if Flag.INTERIM not in f.flags]
        self._facts = {(f.line_item, f.fiscal_year): f for f in annual}
        covered = {f.fiscal_year for f in annual
                   if f.reason != NO_FILING_FOR_YEAR or _displaced(f)}
        self.years: list[int] = sorted(covered)  # the years with a report
        self.first_year: int | None = self.years[0] if self.years else None
        self.events = [dict(e) for e in basis_events]

    def _absent(self, line: str, year: int) -> Val:
        outside = self.first_year is None or not self.years[0] <= year <= self.years[-1]
        return missing(f"{line}@{year}", NO_FILING_FOR_YEAR if outside else NOT_TAGGED)

    def v(self, line: str, year: int) -> Val:
        fact = self._facts.get((line, year))
        return self._absent(line, year) if fact is None else from_fact(fact)

    def tagged(self, line: str, year: int) -> bool:
        return self.v(line, year).value is not None

    def opt(self, line: str, year: int) -> Val:
        """The figure, or 0 for a line the filer does not tag (the spec: "tratada como 0").
        A year with no filing, a conflict or an unmapped concept is still a gap, never a zero."""
        found = self.v(line, year)
        if found.value is None and found.reason == NOT_TAGGED:
            return assumed_zero(found.name, f"{line}@{year}")
        return found

    def average(self, name: str, year: int, series: Callable[[int], Val],
                lines: Sequence[str]) -> Val:
        """Mean of the closing balances of ``year - 1`` and ``year``. Flagged ``basis_break``
        when an accounting-basis event that touches ``lines`` starts in ``year``: the opening
        balance is then on the old basis."""
        crossed = [e for e in self.events
                   if e["first_fiscal_year"] == year and set(lines) & set(e["lines"])]
        return calc(name, lambda a, b: (a + b) / 2, series(year - 1), series(year),
                    flags=[Flag.BASIS_BREAK] if crossed else (),
                    notes=[f"basis_break:{e['id']}@{year}" for e in crossed])
```

Fichero `tools/mutate.py`:

```python
"""Seed a bug, run the tests that must see it, and say whether they did.

A test suite that passes proves little until it has been seen to fail. Each entry of
``tools/mutations.toml`` replaces one exact text of one file with a wrong one, runs the listed
tests and restores the file. KILLED: the tests failed (pytest exit code 1). SURVIVED: they
passed, so they do not guard that line. BROKEN: the old text is not there exactly once, or the
tests could not run (import error, no tests): neither counts as a kill. The tests run without
``-x`` and without writing bytecode, so a same-size change within one second is never served from
a stale ``.pyc``. ``tests`` lists whole files: a kill is "some test of the file failed". Before
seeding anything the tool runs every distinct selection of tests once on the unmutated tree: a
failure there proves nothing about a mutant, so it is reported as BASELINE_FAILED and the run
stops with exit code 1 before any KILLED is counted. Plan 1's
56-row mutation table was run by hand and stays as it is; this file is new infrastructure.

usage: python tools/mutate.py [--task N] [--root DIR] [--file mutations.toml]
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_tests(root: Path, tests: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests],
        cwd=root, capture_output=True, text=True,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})


def baseline(root: Path, entries: list[dict]) -> list[str]:
    """The selections of tests that fail on the unmutated tree (each distinct selection runs once)."""
    failing = []
    for tests in dict.fromkeys(tuple(entry["tests"]) for entry in entries):
        if run_tests(root, list(tests)).returncode != 0:
            failing.append(" ".join(tests))
    return failing


def seed(root: Path, entry: dict) -> str:
    path = root / entry["file"]
    original = path.read_text()
    found = original.count(entry["old"])
    if found != 1:
        return f"BROKEN   old text found {found} times in {entry['file']}"
    try:
        path.write_text(original.replace(entry["old"], entry["new"]))
        done = run_tests(root, entry["tests"])
    finally:
        path.write_text(original)
    if done.returncode == 1:
        return "KILLED  "
    if done.returncode == 0:
        return "SURVIVED"
    return f"BROKEN   pytest exited with {done.returncode}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", type=int)
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--file", type=Path)
    args = ap.parse_args(argv)
    spec = args.file or args.root / "tools" / "mutations.toml"
    entries = tomllib.loads(spec.read_text()).get("mutation", [])
    chosen = [entry for entry in entries if args.task is None or entry["task"] == args.task]
    failing = baseline(args.root, chosen)
    for tests in failing:
        print(f"BASELINE_FAILED the tests fail without any mutation: {tests}")
    if failing:
        return 1
    bad = 0
    for entry in chosen:
        verdict = seed(args.root, entry)
        bad += not verdict.startswith("KILLED")
        print(f"{verdict} task {entry['task']}: {entry['note']}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
```

En `README.md`, sustituye:

```
fails an accounting identity, `E` estimate
```

por:

```
fails an accounting identity, `Q` market data (a quote, a rate, or a figure computed with one; it reads Q! when its statement also fails an identity), `E` estimate
```

En `README.md`, sustituye:

```
and `valor gaps` names the filing), `—` no value
```

por:

```
and `valor gaps` names the filing), `M` average across a change of accounting basis (the opening balance is on the old basis), `—` no value
```

(El bloque de marcas del README debe listarlas en el orden de `list(LEGEND)`: `✓ ✓! Q E J R G S N M —`; lo fija `test_the_legend_explains_the_n_mark_and_the_readme_lists_exactly_the_marks` del Plan 1.)

En `docs/superpowers/specs/2026-10-21-value-analyst-design.md`, sustituye (la lista de la spec sigue el orden de `LEGEND` y del README: `Q` va justo detrás de `✓!`, y `M` detrás de `N`):

```
statement fails an identity · **P** PDF checked
```

por:

```
statement fails an identity · **Q** market data (**Q!** when the statement it rests on fails an identity) · **P** PDF checked
```

En `docs/superpowers/specs/2026-10-21-value-analyst-design.md`, sustituye:

```
printed it) · **Q** market data · **—** not
```

por:

```
printed it) · **M** average across a change of accounting basis (the opening balance of the average is on the old basis; the mark follows whatever is computed from it) · **—** not
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1362 passed` y `All checks passed!`.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

Fichero `tools/mutations.toml`:

```toml
# Seeded bugs: tools/mutate.py applies each one, runs `tests`, and requires them to fail.
# `old` must appear exactly once in `file`. Literal strings ('...') so that quotes need no escape.
# The tooling arrives in Task 6, so the seeded bugs of Tasks 1, 4 and 5 (derive, quote, FX) are here too.

[[mutation]]
task = 1
file = "src/valor/derive.py"
old = '            detail["latest_presentation"] = evidence.get("latest_presentation")'
new = '            pass'
tests = ["tests/test_derive.py"]
note = "a derived figure carries the N flag without the evidence that valor gaps reads"

[[mutation]]
task = 1
file = "src/valor/data/mapping_us_gaap.toml"
old = '              { concept = "NotesAndLoansPayableCurrent" }]'
new = '              ]'
tests = ["tests/test_chart.py"]
note = "the loans and notes payable of Coca-Cola 2017-2018 fall out of the short-term debt"


[[mutation]]
task = 4
file = "src/valor/quote.py"
old = '    if len(majors) == 1:'
new = '    if len(majors) < 1:'
tests = ["tests/test_quote.py"]
note = "a single source gives a price"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = 'TOLERANCE = Decimal("0.01")'
new = 'TOLERANCE = Decimal("0.5")'
tests = ["tests/test_quote.py"]
note = "two prices 2 % apart agree"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = '    price = a.price / adr_ratio if adr_ratio else a.price'
new = '    price = a.price'
tests = ["tests/test_quote.py"]
note = "an ADS price is not divided by the shares per ADS"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = 'return replace(q, price=q.price / 100, currency=PENCE[q.currency],'
new = 'return replace(q, price=q.price, currency=PENCE[q.currency],'
tests = ["tests/test_quote.py"]
note = "pence are read as pounds"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = 'errors["alphavantage"] = _redact(str(exc), key)'
new = 'errors["alphavantage"] = str(exc)'
tests = ["tests/test_quote.py"]
note = "a key echoed by the source reaches the stored error"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = '        raise QuoteError(f"network error ({type(exc).__name__})") from None'
new = '        raise QuoteError(f"network error ({exc})") from None'
tests = ["tests/test_quote.py"]
note = "a network error carries the URL and the key"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = '    elif symbol is None:'
new = '    elif False:'
tests = ["tests/test_quote.py"]
note = "a class-share ticker is sent to the source with a guessed symbol"

[[mutation]]
task = 4
file = "src/valor/cli.py"
old = '                offline=ctx.config.offline, at=stamp)'
new = '                offline=False, at=stamp)'
tests = ["tests/test_quote_cli.py"]
note = "the offline mode reaches the network for a quote"

[[mutation]]
task = 5
file = "src/valor/fx.py"
old = '        if (on - day).days > STALE_DAYS:'
new = '        if False:'
tests = ["tests/test_fx.py"]
note = "a closing rate from months ago is used as the rate of the day"

[[mutation]]
task = 5
file = "src/valor/fx.py"
old = 'MAX_GAP_DAYS = 10'
new = 'MAX_GAP_DAYS = 400'
tests = ["tests/test_fx.py"]
note = "an average over a series with a hole of months is given"

[[mutation]]
task = 5
file = "src/valor/fx.py"
old = '    return amount / source.value * target.value'
new = '    return amount * source.value / target.value'
tests = ["tests/test_fx.py"]
note = "an amount is converted through the euro the wrong way round"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = '    done = [bar for bar in bars if session_is_complete(bar[0], at)]'
new = '    done = list(bars)'
tests = ["tests/test_quote.py"]
note = "the bar of a session still open is taken as the close"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = 'SESSION_COMPLETE_FROM = time(16, 30)'
new = 'SESSION_COMPLETE_FROM = time(16, 0)'
tests = ["tests/test_quote.py"]
note = "a session counts as complete at 16:00, before the 30 minutes of margin"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = '            except PremiumEndpoint as refused:'
new = '            except ZeroDivisionError as refused:'
tests = ["tests/test_quote.py"]
note = "a premium refusal of the daily series does not fall back to the previous close"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = 'if name == "Information" and "premium endpoint" in text.lower():'
new = 'if name == "Information" and "premium" in text.lower():'
tests = ["tests/test_quote.py"]
note = "a rate limit is taken for a premium refusal and spends a second request"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = '    if gap > TOLERANCE:'
new = '    if gap > 10 * TOLERANCE:'
tests = ["tests/test_quote.py"]
note = "a close read elsewhere 7 % away from Alpha Vantage's still confirms the quote"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = '    if av.price_date != typed.price_date or av.currency != typed.currency:'
new = '    if False or av.currency != typed.currency:'
tests = ["tests/test_quote.py"]
note = "a close of another day is compared as if it were the same figure"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = '    when = latest - timedelta(days=1)'
new = '    when = latest'
tests = ["tests/test_quote.py"]
note = "the previous close is dated as the latest trading day"

[[mutation]]
task = 4
file = "src/valor/cli.py"
old = '--price <close read there> --date'
new = '--price 12.5 --date'
tests = ["tests/test_quote_cli.py"]
note = "the hint of valor quote repeats the Alpha Vantage figure to be copied"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = 'notes.append(_redact(str(refused), key)'
new = 'notes.append(str(refused)'
tests = ["tests/test_quote.py"]
note = "the note of a premium refusal repeats the key the source echoed"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = '''    if not close.is_finite() or close <= 0:  # "NaN" and "Infinity" parse as Decimals
        raise QuoteError("alphavantage: the close is not positive")'''
new = '''    if close <= 0:
        raise QuoteError("alphavantage: the close is not positive")'''
tests = ["tests/test_quote.py"]
note = "a close of NaN or Infinity is stored as a price"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = '''    if not close.is_finite() or close <= 0:
        raise QuoteError("alphavantage: the previous close is not positive")'''
new = '''    if close <= 0:
        raise QuoteError("alphavantage: the previous close is not positive")'''
tests = ["tests/test_quote.py"]
note = "a previous close of NaN or Infinity is stored as a price"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = '    if abs(a.price - b.price) / ((a.price + b.price) / 2) > TOLERANCE:'
new = '    if abs(a.price - b.price) / a.price > TOLERANCE:'
tests = ["tests/test_quote.py"]
note = "two sources are compared over the first price instead of over their mean"

[[mutation]]
task = 4
file = "src/valor/quote.py"
old = '    gap = abs(av.price - typed.price) / ((av.price + typed.price) / 2)'
new = '    gap = abs(av.price - typed.price) / typed.price'
tests = ["tests/test_quote.py"]
note = "the typed close is compared over itself instead of over the mean"

[[mutation]]
task = 4
file = "src/valor/cli.py"
old = 'secrets.extend([config.sec_user_agent, config.alpha_vantage_key])'
new = 'secrets.extend([config.sec_user_agent])'
tests = ["tests/test_quote_cli.py"]
note = "an unexpected error that echoes the quote URL prints the Alpha Vantage key"

[[mutation]]
task = 4
file = "src/valor/cli.py"
old = '    if not value.is_finite():'
new = '    if False:'
tests = ["tests/test_quote_cli.py"]
note = "an infinite price is stored and would poison every ratio that divides by it"

[[mutation]]
task = 4
file = "src/valor/cli.py"
old = '            if not company.ticker:'
new = '            if False:'
tests = ["tests/test_quote_cli.py"]
note = "a company without a ticker fails inside the adapter instead of saying so"

[[mutation]]
task = 5
file = "src/valor/cli.py"
old = '            refused = isinstance(exc, fx.FxRefused)'
new = '            refused = False'
tests = ["tests/test_fx.py"]
note = "valor fx keeps asking the source after it refused a request"

[[mutation]]
task = 6
file = "src/valor/calc.py"
old = '                   if f.reason != NO_FILING_FOR_YEAR or _displaced(f)}'
new = '                   if f.reason != NO_FILING_FOR_YEAR}'
tests = ["tests/test_calc.py"]
note = "a year displaced by a label collision drops out of the years with a report"

[[mutation]]
task = 6
file = "src/valor/marks.py"
old = '(Flag.RESTATED, "R"),'
new = ''
tests = ["tests/test_marks.py"]
note = "a restated figure carries no mark"

[[mutation]]
task = 6
file = "src/valor/marks.py"
old = '(Flag.BASIS_BREAK, "M"))'
new = ')'
tests = ["tests/test_marks.py"]
note = "an average across a basis change carries no mark"

[[mutation]]
task = 6
file = "src/valor/marks.py"
old = '(Flag.NOT_IN_LATEST_PRESENTATION, "N"),'
new = ''
tests = ["tests/test_marks.py"]
note = "a figure the latest filing no longer reports carries no N"

[[mutation]]
task = 6
file = "src/valor/marks.py"
old = '        out.add(GATE_UNCHECKED)'
new = '        pass'
tests = ["tests/test_marks.py"]
note = "an unchecked minorities gate does not travel to the metrics"

[[mutation]]
task = 6
file = "src/valor/marks.py"
old = '        out.add(BASIS_UNKNOWN)'
new = '        pass'
tests = ["tests/test_marks.py"]
note = "an unknown per-share basis does not travel to the metrics"

[[mutation]]
task = 6
file = "src/valor/calc.py"
old = '    return Val(name, fact.value, fact.status, fact.reason, caveats(fact),'
new = '    return Val(name, fact.value, fact.status, fact.reason, frozenset(fact.flags),'
tests = ["tests/test_marks.py"]
note = "a Val read from a fact forgets the caveats kept in its detail"

[[mutation]]
task = 6
file = "src/valor/marks.py"
old = '        used.add("Q" if m[0] == "Q" else ("✓!" if inconsistent else "✓"))'
new = '        used.add("✓!" if inconsistent else "✓")'
tests = ["tests/test_marks.py"]
note = "the legend reads a market mark as an official one"

[[mutation]]
task = 6
file = "src/valor/calc.py"
old = 'return max(statuses, key=STRENGTH.index)'
new = 'return min(statuses, key=STRENGTH.index)'
tests = ["tests/test_calc.py"]
note = "the weakest status becomes the strongest"

[[mutation]]
task = 6
file = "src/valor/calc.py"
old = '    if denominator <= 0:'
new = '    if denominator < 0:'
tests = ["tests/test_calc.py"]
note = "a zero denominator is divided by"

[[mutation]]
task = 6
file = "src/valor/calc.py"
old = '"flags": frozenset(flags).union(*(v.flags for v in inputs)),'
new = '"flags": frozenset(flags),'
tests = ["tests/test_calc.py"]
note = "the flags of the inputs are lost"

[[mutation]]
task = 6
file = "src/valor/calc.py"
old = '    if reason == NO_FILING_FOR_YEAR:'
new = '    if False:'
tests = ["tests/test_calc.py"]
note = "a short history is reported as a plain missing input"

[[mutation]]
task = 6
file = "src/valor/calc.py"
old = '        if reason.startswith("input_not_meaningful:"):'
new = '        if False:'
tests = ["tests/test_calc.py"]
note = "a not-meaningful root cause is wrapped again by every metric above it"

[[mutation]]
task = 6
file = "src/valor/calc.py"
old = 'if found.value is None and found.reason == NOT_TAGGED:'
new = 'if found.value is None:'
tests = ["tests/test_calc.py"]
note = "a conflict or a year without a filing is turned into an assumed zero"

[[mutation]]
task = 6
file = "src/valor/calc.py"
old = 'NO_FILING_FOR_YEAR if outside else NOT_TAGGED'
new = 'NOT_TAGGED'
tests = ["tests/test_calc.py"]
note = "a year outside the filings is reported as a line the filer does not tag"

[[mutation]]
task = 6
file = "src/valor/calc.py"
old = 'e["first_fiscal_year"] == year'
new = 'e["first_fiscal_year"] <= year'
tests = ["tests/test_calc.py"]
note = "every average after a basis break is flagged, not only the one that straddles it"

[[mutation]]
task = 6
file = "src/valor/calc.py"
old = ' and set(lines) & set(e["lines"])]'
new = ']'
tests = ["tests/test_calc.py"]
note = "a basis break flags the averages of lines it does not touch"

[[mutation]]
task = 6
file = "src/valor/marks.py"
old = 'base = "Q!" if inconsistent else "Q"'
new = 'base = "Q"'
tests = ["tests/test_marks.py"]
note = "a market figure on an inconsistent statement loses its warning"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py > /tmp/mutaciones.txt; echo "salida=$?"
grep -c '^KILLED' /tmp/mutaciones.txt
grep -cE '^(SURVIVED|BROKEN)' /tmp/mutaciones.txt
```

Esperado: `salida=0`, luego `48` (las 2 de la Tarea 1, las 24 de la 4, las 4 de la 5 y las 18 de la 6, todas `KILLED`) y luego `0`. La herramienta no imprime un resumen: antes de sembrar nada ejecuta una vez, sin mutar, cada selección distinta de pruebas (y sale con 1 y `BASELINE_FAILED` si alguna falla); después imprime una línea por mutación y sale con 1 si alguna no muere, de modo que el código de salida y los dos recuentos son la comprobación. Las líneas empiezan por `KILLED   task N:` (tres espacios).

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add README.md docs/superpowers/specs/2026-10-21-value-analyst-design.md src/valor/calc.py src/valor/marks.py tools/mutate.py tools/mutations.toml tests/metric_support.py tests/test_calc.py tests/test_marks.py tests/test_mutate.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: metric values, null propagation and the M and Q marks"
```

---

### Task 7: Bloques del balance y rentabilidades (ROE, ROCE, ROIC, márgenes)

Cada métrica de la spec parte de unos pocos bloques del balance que conviene fijar una vez: la deuda financiera, la liquidez, la deuda neta, los arrendamientos, el capital empleado y el capital invertido. Esta tarea los escribe en `metrics/blocks.py` y construye encima las rentabilidades de `metrics/returns.py`: ROE, ROCE, tasa efectiva, ROIC (con la variante con arrendamientos) y los tres márgenes. Todo son funciones puras `(Grid, año) -> Val`.

Reglas que la spec fija y que se prueban aquí: la deuda financiera es corto plazo + largo plazo y **no** incluye arrendamientos ni obligaciones por fondos de clientes; la liquidez es caja + las líneas clasificadas como muy líquidas (los valores no corrientes son una variante aparte, nunca el titular) y una línea que el emisor no da cuenta como 0 «tratada como 0»; ROE, ROCE y ROIC dividen por el **promedio** de apertura y cierre; un denominador ≤ 0 es `not_meaningful`; la tasa efectiva fuera de [0, 1] es `not_meaningful` y arrastra al ROIC de ese año. El ROIC incluye el capital temporal (*mezzanine*) en el capital invertido: es capital aportado que no es patrimonio ni pasivo corriente, y dejarlo fuera inflaría el ROIC.

Dos decisiones fuera de la spec, anotadas en el plan: (1) un componente de deuda sin etiquetar cuenta como 0 **con la marca J y una nota**; si no hay ningún componente de deuda etiquetado y el emisor declara gasto por intereses de deuda mayor que 0, la deuda es un hueco (`missing`), no un 0; (2) si el emisor no etiqueta el patrimonio total, vale la identidad patrimonio atribuible + minoritarios (nota `total_equity=equity_attrib+minorities_bs`), como hace la derivación del pasivo de la Tarea 1.

**Files:**
- Create: `src/valor/metrics/__init__.py`, `src/valor/metrics/blocks.py`, `src/valor/metrics/returns.py`, `tests/test_blocks.py`, `tests/test_returns.py`
- Modify: `tests/metric_support.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Grid`, `Val`, `calc`, `div`, `missing`, `NotMeaningful` (`calc.py`, Tarea 6); `tests/metric_support.py` (`grid`, `C`).
- Produces: `financial_debt`, `liquid`, `net_debt`, `net_debt_with_noncurrent_securities`, `leases`, `total_equity`, `capital_employed`, `invested_capital(g, y, *, with_leases=False)` en `metrics/blocks.py`; `roe`, `roce`, `tax_rate`, `roic(g, y, *, with_leases=False)`, `gross_margin`, `ebit_margin`, `net_margin` en `metrics/returns.py`, todas `(Grid, int) -> Val`; `q(val, places=6)` en `tests/metric_support.py` (cifra redondeada para comparar divisiones no exactas).

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/metric_support.py`, añade al final:

```python


def q(val, places: int = 6) -> Decimal:
    """A metric's value rounded for a hand-computed comparison (divisions that do not end)."""
    assert val.value is not None, val
    return val.value.quantize(Decimal(1).scaleb(-places))
```

Fichero `tests/test_blocks.py`:

```python
from metric_support import C, grid

from valor.metrics.blocks import (
    capital_employed,
    financial_debt,
    invested_capital,
    leases,
    liquid,
    net_debt,
    net_debt_with_noncurrent_securities,
    total_equity,
)
from valor.model import Flag, Status

Y = [2022, 2023]


def test_financial_debt_is_short_plus_long_term_loans_and_bonds():
    g = grid({"st_debt": [20, 30], "lt_debt": [80, 70]}, years=Y)
    debt = financial_debt(g, 2023)
    assert debt.value == 100 and debt.inputs == ("st_debt@2023", "lt_debt@2023")
    assert not debt.flags and not debt.notes


def test_neither_leases_nor_client_fund_obligations_are_financial_debt():
    g = grid({"st_debt": [20, 30], "lt_debt": [80, 70], "lease_current": [5, 5],
              "lease_noncurrent": [15, 15], "client_funds_obligations": [900, 900]}, years=Y)
    assert financial_debt(g, 2023).value == 100


def test_a_debt_component_the_filer_does_not_tag_is_zero_with_a_judgement_and_a_note():
    g = grid({"st_debt": [None, None], "lt_debt": [80, 70]}, years=Y)
    debt = financial_debt(g, 2023)
    assert debt.value == 70 and Flag.JUDGEMENT in debt.flags
    assert debt.notes == ("assumed_zero:st_debt@2023",)


def test_no_debt_tagged_and_no_interest_expense_is_zero_debt_with_a_judgement():
    for interest in ({}, {"interest_expense_debt": [0, 0]}):
        g = grid({"revenue": [1, 1], **interest}, years=Y)
        debt = financial_debt(g, 2023)
        assert debt.value == 0 and Flag.JUDGEMENT in debt.flags, interest


def test_no_debt_tagged_but_interest_expense_reported_is_a_gap_not_a_zero():
    g = grid({"interest_expense_debt": [4, 5]}, years=Y)
    debt = financial_debt(g, 2023)
    assert debt.value is None and debt.status == Status.MISSING
    assert debt.reason == ("missing_input:st_debt+lt_debt@2023"
                           "(not_tagged_but_interest_expense_reported)")


def test_a_debt_component_in_conflict_or_before_the_first_report_is_never_a_zero():
    g = grid({"st_debt": [20, C(None, Status.CONFLICT, reason="conflict:concepts")],
              "lt_debt": [80, 70]}, years=Y)
    assert financial_debt(g, 2023).reason == "missing_input:st_debt@2023(conflict:concepts)"
    short = grid({"st_debt": [None, 30], "lt_debt": [None, 70]}, years=Y, first=2023)
    assert financial_debt(short, 2022).reason == "insufficient_history:st_debt@2022"


def test_liquid_assets_are_cash_plus_the_classified_lines_never_the_noncurrent_securities():
    g = grid({"cash": [100, 100], "liquid_investments": [20, 20], "marketable_current": [30, 30],
              "marketable_noncurrent": [500, 500], "restricted_cash": [70, 70],
              "client_funds_assets": [800, 800]}, years=Y)
    assert liquid(g, 2023).value == 150


def test_a_liquid_line_the_filer_does_not_give_is_zero_with_a_note_and_no_flag():
    g = grid({"cash": [100, 100]}, years=Y)
    total = liquid(g, 2023)
    assert total.value == 100 and not total.flags
    assert total.notes == ("assumed_zero:liquid_investments@2023", "assumed_zero:marketable_current@2023")


def test_cash_itself_is_never_assumed():
    g = grid({"liquid_investments": [20, 20]}, years=Y)
    assert liquid(g, 2023).reason == "missing_input:cash@2023(not_tagged)"


def test_the_judgement_on_a_broad_label_reaches_the_liquid_total():
    g = grid({"cash": [100, 100], "marketable_current": [C(30, flags=(Flag.JUDGEMENT,))] * 2},
             years=Y)
    assert Flag.JUDGEMENT in liquid(g, 2023).flags


def test_net_debt_subtracts_the_same_liquid_total_and_a_negative_figure_is_net_cash():
    g = grid({"st_debt": [20, 30], "lt_debt": [80, 70], "cash": [40, 60],
              "liquid_investments": [10, 30]}, years=Y)
    assert net_debt(g, 2023).value == 10  # 100 - (60 + 30)
    rich = grid({"st_debt": [20, 30], "lt_debt": [80, 70], "cash": [40, 200]}, years=Y)
    assert net_debt(rich, 2023).value == -100


def test_the_noncurrent_securities_variant_is_apart_from_the_headline_net_debt():
    g = grid({"st_debt": [0, 0], "lt_debt": [80, 70], "cash": [40, 60],
              "marketable_noncurrent": [5, 25]}, years=Y)
    assert net_debt(g, 2023).value == 10
    assert net_debt_with_noncurrent_securities(g, 2023).value == -15


def test_leases_are_the_current_plus_the_noncurrent_liability_and_zero_when_not_given():
    g = grid({"lease_current": [5, 6], "lease_noncurrent": [15, 14]}, years=Y)
    assert leases(g, 2023).value == 20
    assert leases(grid({"revenue": [1, 1]}, years=Y), 2023).value == 0


def test_the_capital_employed_is_total_assets_less_current_liabilities():
    g = grid({"total_assets": [200, 220], "total_current_liabilities": [50, 60]}, years=Y)
    assert capital_employed(g, 2023).value == 160


def test_total_equity_is_the_tagged_one_or_the_attributable_plus_the_minorities():
    tagged = grid({"total_equity": [100, 110], "equity_attrib": [90, 99]}, years=Y)
    assert total_equity(tagged, 2023).value == 110
    derived = grid({"equity_attrib": [90, 99], "minorities_bs": [4, 5]}, years=Y)
    eq = total_equity(derived, 2023)
    assert eq.value == 104 and eq.notes == ("total_equity=equity_attrib+minorities_bs",)
    no_minorities = grid({"equity_attrib": [90, 99]}, years=Y)
    assert total_equity(no_minorities, 2023).value == 99
    assert total_equity(grid({"revenue": [1, 1]}, years=Y), 2023).value is None


def test_invested_capital_is_equity_plus_debt_plus_temporary_equity_less_liquid_assets():
    g = grid({"total_equity": [400, 500], "st_debt": [20, 20], "lt_debt": [80, 80],
              "cash": [50, 50], "liquid_investments": [30, 30], "temporary_equity": [20, 20],
              "lease_current": [5, 5], "lease_noncurrent": [15, 15]}, years=Y)
    assert invested_capital(g, 2023).value == 540  # 500 + 100 + 20 - 80
    assert invested_capital(g, 2023, with_leases=True).value == 560
    no_temporary = grid({"total_equity": [400, 500], "st_debt": [20, 20], "lt_debt": [80, 80],
                         "cash": [50, 50]}, years=Y)
    assert invested_capital(no_temporary, 2023).value == 550  # an absent line counts as 0
```

Fichero `tests/test_returns.py`:

```python
from decimal import Decimal

from metric_support import C, grid, q

from valor.metrics.returns import (
    ebit_margin,
    gross_margin,
    net_margin,
    roce,
    roe,
    roic,
    tax_rate,
)
from valor.model import Flag, Status

D = Decimal
Y = [2022, 2023]


def test_roe_is_net_profit_attributable_over_the_average_equity_attributable():
    g = grid({"net_profit_attrib": [15, 18], "equity_attrib": [80, 100]}, years=Y)
    assert roe(g, 2023).value == D("0.2")  # 18 / ((80 + 100) / 2)
    assert roe(g, 2023).inputs == ("net_profit_attrib@2023", "equity_attrib@2022",
                                   "equity_attrib@2023")


def test_roe_is_not_meaningful_when_the_average_equity_is_zero_or_negative():
    for opening in (-10, -50):
        g = grid({"net_profit_attrib": [15, 18], "equity_attrib": [opening, 10]}, years=Y)
        out = roe(g, 2023)
        assert (out.value, out.status) == (None, Status.NOT_MEANINGFUL), opening
        assert out.reason == "denominator<=0:average_equity_attrib"


def test_roe_of_the_first_year_needs_the_year_before_and_says_so():
    g = grid({"net_profit_attrib": [15, 18], "equity_attrib": [80, 100]}, years=Y, first=2023)
    assert roe(g, 2023).reason == "insufficient_history:equity_attrib@2022"


def test_roce_is_ebit_over_the_average_of_total_assets_less_current_liabilities():
    g = grid({"ebit": [28, 31], "total_assets": [200, 220], "total_current_liabilities": [50, 60]},
             years=Y)
    assert roce(g, 2023).value == D("0.2")  # 31 / ((150 + 160) / 2)


def test_roce_across_a_basis_break_on_any_of_its_two_balances_is_computed_and_flagged_with_an_m():
    event = {"id": "asc842", "first_fiscal_year": 2023, "lines": ["total_current_liabilities"]}
    g = grid({"ebit": [28, 31], "total_assets": [200, 220], "total_current_liabilities": [50, 60]},
             years=Y, events=[event])
    out = roce(g, 2023)
    assert out.value == D("0.2") and Flag.BASIS_BREAK in out.flags and out.mark == "✓M"


def test_the_tax_rate_is_income_tax_over_pretax_profit_and_the_edges_are_valid():
    for tax, expected in ((20, "0.2"), (0, "0"), (100, "1")):
        g = grid({"income_tax": [tax, tax], "pretax_profit": [100, 100]}, years=Y)
        assert tax_rate(g, 2023).value == D(expected), tax


def test_a_tax_rate_outside_zero_to_one_or_on_a_loss_is_not_meaningful():
    for tax, pretax, why in ((120, 100, "tax_rate_outside_0_1"), (-5, 100, "tax_rate_outside_0_1"),
                             (5, 0, "denominator<=0:pretax_profit"),
                             (-5, -100, "denominator<=0:pretax_profit")):
        g = grid({"income_tax": [tax, tax], "pretax_profit": [pretax, pretax]}, years=Y)
        out = tax_rate(g, 2023)
        assert (out.value, out.status, out.reason) == (None, Status.NOT_MEANINGFUL, why), tax


def roic_lines(**extra):
    return grid({"ebit": [90, 100], "income_tax": [25, 25], "pretax_profit": [100, 100],
                 "total_equity": [460, 500], "st_debt": [20, 20], "lt_debt": [80, 80],
                 "cash": [50, 50], "liquid_investments": [30, 30], **extra}, years=Y)


def test_roic_is_the_after_tax_ebit_over_the_average_invested_capital():
    out = roic(roic_lines(), 2023)
    assert out.value == D("0.15")  # 100 x (1 - 0.25) / ((480 + 520) / 2)


def test_roic_counts_the_temporary_equity_as_invested_capital():
    out = roic(roic_lines(temporary_equity=[20, 20]), 2023)
    assert q(out) == D("0.144231")  # 75 / ((500 + 540) / 2)


def test_the_leases_variant_adds_the_lease_liabilities_to_the_invested_capital():
    g = roic_lines(lease_current=[5, 5], lease_noncurrent=[15, 15])
    assert q(roic(g, 2023, with_leases=True)) == D("0.144231")  # 75 / ((500 + 540) / 2)
    assert roic(g, 2023).value == D("0.15")


def test_roic_is_not_meaningful_in_a_year_whose_tax_rate_is_not():
    g = grid({"ebit": [90, 100], "income_tax": [25, 150], "pretax_profit": [100, 100],
              "total_equity": [460, 500], "st_debt": [20, 20], "lt_debt": [80, 80],
              "cash": [50, 50], "liquid_investments": [30, 30]}, years=Y)
    out = roic(g, 2023)
    assert out.status == Status.NOT_MEANINGFUL
    assert out.reason == "input_not_meaningful:tax_rate@2023(tax_rate_outside_0_1)"


def test_roic_is_not_meaningful_when_the_average_invested_capital_is_not_positive():
    g = grid({"ebit": [90, 100], "income_tax": [25, 25], "pretax_profit": [100, 100],
              "total_equity": [-50, 10], "st_debt": [0, 0], "lt_debt": [0, 0],
              "cash": [30, 30]}, years=Y)
    out = roic(g, 2023)
    assert out.reason == "denominator<=0:average_invested_capital"


def test_the_three_margins_divide_by_revenue():
    g = grid({"revenue": [200, 400], "gross_profit": [80, 160], "ebit": [20, 60],
              "net_profit_attrib": [10, 40]}, years=Y)
    assert gross_margin(g, 2023).value == D("0.4")
    assert ebit_margin(g, 2023).value == D("0.15")
    assert net_margin(g, 2023).value == D("0.1")


def test_a_margin_over_a_revenue_of_zero_or_less_is_not_meaningful():
    g = grid({"revenue": [0, -1], "gross_profit": [0, 5], "ebit": [0, 1],
              "net_profit_attrib": [0, 1]}, years=Y)
    assert ebit_margin(g, 2022).reason == "denominator<=0:revenue"
    assert net_margin(g, 2023).status == Status.NOT_MEANINGFUL


def test_a_margin_whose_numerator_is_not_tagged_names_it():
    g = grid({"revenue": [200, 400], "gross_profit": [None, None]}, years=Y)
    assert gross_margin(g, 2023).reason == "missing_input:gross_profit@2023(not_tagged)"
    other = grid({"revenue": [200, C(None, Status.CONFLICT, reason="conflict:concepts")],
                  "ebit": [1, 1]}, years=Y)
    assert ebit_margin(other, 2023).reason == "missing_input:revenue@2023(conflict:concepts)"
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_blocks.py tests/test_returns.py -q -x
```

Esperado: error de recolección con `ModuleNotFoundError: No module named 'valor.metrics'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/metrics/__init__.py`:

```python
"""The metrics of the spec, as pure functions of a ``Grid`` and a fiscal year."""
```

Fichero `src/valor/metrics/blocks.py`:

```python
"""Balance-sheet building blocks shared by the metrics: debt, liquidity, capital.

Financial debt is short-term plus long-term loans and bonds. Lease liabilities and the
obligations for client funds are NOT in it (they have their own lines). The liquid assets are
cash plus the lines the chart marks as highly liquid; the non-current marketable securities are
a variant, never the headline; restricted cash and client funds are never subtracted.
"""

from __future__ import annotations

from dataclasses import replace

from valor.calc import Grid, Val, calc, missing
from valor.model import NOT_TAGGED, Flag

INVESTED_CAPITAL_LINES = ("total_equity", "equity_attrib", "minorities_bs", "temporary_equity",
                          "st_debt", "lt_debt", "cash", "liquid_investments", "marketable_current",
                          "lease_current", "lease_noncurrent")


def _judged(part: Val) -> Val:
    return replace(part, flags=part.flags | {Flag.JUDGEMENT}) if part.notes else part


def financial_debt(g: Grid, y: int) -> Val:
    """A component the filer does not tag is taken as 0 with a judgement flag and a note; with
    no component tagged at all and interest expense on debt reported, it is a gap, not a zero."""
    name = f"financial_debt@{y}"
    short, long_ = g.v("st_debt", y), g.v("lt_debt", y)
    if short.reason == NOT_TAGGED and long_.reason == NOT_TAGGED:
        interest = g.v("interest_expense_debt", y)
        if interest.value is not None and interest.value > 0:
            return missing(name, f"missing_input:st_debt+lt_debt@{y}"
                                 "(not_tagged_but_interest_expense_reported)")
    return calc(name, lambda a, b: a + b, _judged(g.opt("st_debt", y)),
                _judged(g.opt("lt_debt", y)))


def liquid(g: Grid, y: int) -> Val:
    return calc(f"liquid@{y}", lambda cash, inv, mkt: cash + inv + mkt, g.v("cash", y),
                g.opt("liquid_investments", y), g.opt("marketable_current", y))


def net_debt(g: Grid, y: int) -> Val:
    return calc(f"net_debt@{y}", lambda debt, cash: debt - cash, financial_debt(g, y), liquid(g, y))


def net_debt_with_noncurrent_securities(g: Grid, y: int) -> Val:
    return calc(f"net_debt_with_noncurrent_securities@{y}", lambda nd, sec: nd - sec,
                net_debt(g, y), g.opt("marketable_noncurrent", y))


def leases(g: Grid, y: int) -> Val:
    return calc(f"leases@{y}", lambda cur, non: cur + non, g.opt("lease_current", y),
                g.opt("lease_noncurrent", y))


def total_equity(g: Grid, y: int) -> Val:
    """The tagged total equity, or (an accounting identity) the attributable plus the minorities."""
    tagged = g.v("total_equity", y)
    if tagged.value is not None or tagged.reason != NOT_TAGGED:
        return tagged
    return calc(f"total_equity@{y}", lambda attributable, minorities: attributable + minorities,
                g.v("equity_attrib", y), g.opt("minorities_bs", y),
                notes=["total_equity=equity_attrib+minorities_bs"])


def capital_employed(g: Grid, y: int) -> Val:
    return calc(f"capital_employed@{y}", lambda assets, current: assets - current,
                g.v("total_assets", y), g.v("total_current_liabilities", y))


def invested_capital(g: Grid, y: int, *, with_leases: bool = False) -> Val:
    """Equity + financial debt + temporary equity - liquid assets (+ leases in the variant)."""
    name = f"invested_capital_with_leases@{y}" if with_leases else f"invested_capital@{y}"
    base = calc(name, lambda eq, debt, temp, cash: eq + debt + temp - cash, total_equity(g, y),
                financial_debt(g, y), g.opt("temporary_equity", y), liquid(g, y))
    if not with_leases:
        return base
    return calc(name, lambda cap, lease: cap + lease, base, leases(g, y))
```

Fichero `src/valor/metrics/returns.py`:

```python
"""Returns and margins. ROE, ROCE and ROIC divide by the average of the opening and closing
balance; a denominator at or below zero is not meaningful, never a number."""

from __future__ import annotations

from decimal import Decimal

from valor.calc import Grid, NotMeaningful, Val, calc, div
from valor.metrics.blocks import (
    INVESTED_CAPITAL_LINES,
    capital_employed,
    invested_capital,
)


def roe(g: Grid, y: int) -> Val:
    average = g.average(f"average_equity_attrib@{y}", y, lambda t: g.v("equity_attrib", t),
                        ["equity_attrib"])
    return calc(f"roe@{y}", lambda profit, equity: div(profit, equity, "average_equity_attrib"),
                g.v("net_profit_attrib", y), average)


def roce(g: Grid, y: int) -> Val:
    average = g.average(f"average_capital_employed@{y}", y, lambda t: capital_employed(g, t),
                        ["total_assets", "total_current_liabilities"])
    return calc(f"roce@{y}", lambda ebit, capital: div(ebit, capital, "average_capital_employed"),
                g.v("ebit", y), average)


def tax_rate(g: Grid, y: int) -> Val:
    """Income tax over pre-tax profit; outside [0, 1] it means nothing (a credit, a loss)."""
    def rate(tax: Decimal, pretax: Decimal) -> Decimal:
        value = div(tax, pretax, "pretax_profit")
        if not 0 <= value <= 1:
            raise NotMeaningful("tax_rate_outside_0_1")
        return value

    return calc(f"tax_rate@{y}", rate, g.v("income_tax", y), g.v("pretax_profit", y))


def roic(g: Grid, y: int, *, with_leases: bool = False) -> Val:
    name = f"roic_with_leases@{y}" if with_leases else f"roic@{y}"
    average = g.average(f"average_invested_capital@{y}", y,
                        lambda t: invested_capital(g, t, with_leases=with_leases),
                        INVESTED_CAPITAL_LINES)
    return calc(name, lambda ebit, tax, capital: div(ebit * (1 - tax), capital,
                                                      "average_invested_capital"),
                g.v("ebit", y), tax_rate(g, y), average)


def _margin(g: Grid, y: int, numerator: str, name: str) -> Val:
    return calc(f"{name}@{y}", lambda top, revenue: div(top, revenue, "revenue"),
                g.v(numerator, y), g.v("revenue", y))


def gross_margin(g: Grid, y: int) -> Val:
    return _margin(g, y, "gross_profit", "gross_margin")


def ebit_margin(g: Grid, y: int) -> Val:
    return _margin(g, y, "ebit", "ebit_margin")


def net_margin(g: Grid, y: int) -> Val:
    return _margin(g, y, "net_profit_attrib", "net_margin")
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1393 passed` y `All checks passed!`.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 7
file = "src/valor/metrics/blocks.py"
old = 'if interest.value is not None and interest.value > 0:'
new = 'if interest.value is not None and interest.value >= 0:'
tests = ["tests/test_blocks.py"]
note = "a company with no debt and zero interest is treated as a gap"

[[mutation]]
task = 7
file = "src/valor/metrics/blocks.py"
old = 'return replace(part, flags=part.flags | {Flag.JUDGEMENT}) if part.notes else part'
new = 'return part'
tests = ["tests/test_blocks.py"]
note = "an assumed-zero debt component loses its judgement flag"

[[mutation]]
task = 7
file = "src/valor/metrics/blocks.py"
old = 'g.opt("liquid_investments", y), g.opt("marketable_current", y))'
new = 'g.opt("liquid_investments", y), g.opt("marketable_noncurrent", y))'
tests = ["tests/test_blocks.py"]
note = "the non-current securities enter the headline liquid assets"

[[mutation]]
task = 7
file = "src/valor/metrics/blocks.py"
old = 'financial_debt(g, y), g.opt("temporary_equity", y), liquid(g, y))'
new = 'financial_debt(g, y), g.opt("no_such_line", y), liquid(g, y))'
tests = ["tests/test_blocks.py", "tests/test_returns.py"]
note = "the temporary equity is left out of the invested capital"

[[mutation]]
task = 7
file = "src/valor/metrics/blocks.py"
old = 'g.v("equity_attrib", y), g.opt("minorities_bs", y),'
new = 'g.v("equity_attrib", y), g.opt("no_such_line", y),'
tests = ["tests/test_blocks.py"]
note = "the minorities are left out of the derived total equity"

[[mutation]]
task = 7
file = "src/valor/metrics/returns.py"
old = '        if not 0 <= value <= 1:'
new = '        if not 0 < value <= 1:'
tests = ["tests/test_returns.py"]
note = "a tax rate of exactly 0 is rejected"

[[mutation]]
task = 7
file = "src/valor/metrics/returns.py"
old = '        if not 0 <= value <= 1:'
new = '        if not 0 <= value < 1:'
tests = ["tests/test_returns.py"]
note = "a tax rate of exactly 1 is rejected"

[[mutation]]
task = 7
file = "src/valor/metrics/returns.py"
old = '        if not 0 <= value <= 1:'
new = '        if not 0 <= value <= 2:'
tests = ["tests/test_returns.py"]
note = "a tax rate above 1 is accepted"

[[mutation]]
task = 7
file = "src/valor/metrics/returns.py"
old = 'div(ebit * (1 - tax), capital,'
new = 'div(ebit * tax, capital,'
tests = ["tests/test_returns.py"]
note = "ROIC uses the tax instead of the after-tax factor"

[[mutation]]
task = 7
file = "src/valor/metrics/returns.py"
old = '["total_assets", "total_current_liabilities"])'
new = '["total_assets"])'
tests = ["tests/test_returns.py"]
note = "ROCE misses the basis break on the current liabilities"

[[mutation]]
task = 7
file = "src/valor/metrics/blocks.py"
old = 'return calc(f"leases@{y}", lambda cur, non: cur + non, g.opt("lease_current", y),'
new = 'return calc(f"leases@{y}", lambda cur, non: cur, g.opt("lease_current", y),'
tests = ["tests/test_blocks.py"]
note = "the non-current lease liability is dropped"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 7
```

Esperado: `KILLED   task 7: the temporary equity is left out of the invested capital` y ninguna línea que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add src/valor/metrics tests/test_blocks.py tests/test_returns.py tests/metric_support.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: balance-sheet blocks, returns and margins"
```

---

### Task 8: Capex de mantenimiento (Greenwald), flujo de caja libre y FCF normalizado

La pieza más delicada de la spec es el capex de mantenimiento, porque todo el FCF depende de una estimación (`estimate`, marca E siempre). La regla: capex de crecimiento = media de (PP&E neto / ingresos) de los dos años × aumento de ingresos (0 si los ingresos caen); se calcula por separado para el capex de PP&E y el de intangibles capitalizados (con la razón intangibles netos / ingresos) cuando el emisor los separa, y si no, sobre el capex total con la razón del PP&E y con aviso; mantenimiento = capex − crecimiento, con un suelo de 0,5 × la depreciación del PP&E (sin la de activos por derecho de uso ni la amortización de intangibles adquiridos); si el suelo supera el capex, mantenimiento = capex, con aviso. Encima van el FCF y sus tres compañeros (antes de arrendamientos, simple y menos SBC) y la media de varios años (últimos 5, periodo completo y la ventana de juicio).

Decisiones fuera de la spec (anotadas en el plan): (1) la «media de la razón» es la media aritmética de las razones de los dos años (apertura y cierre), no la razón de las medias; (2) los avisos son la marca J más una nota con un código (`growth_capex_on_total_capex_with_ppe_ratio`, `floor_exceeds_capex`, `floor_from_da_total`) y el desglose queda en `detail` (capex, crecimiento, suelo y cuál manda); (3) si el emisor no etiqueta la depreciación del PP&E, el suelo sale de la depreciación y amortización total del flujo de caja menos las líneas que sí etiqueta de amortización de adquiridos, otra amortización y derecho de uso, con J y nota; (4) una ventana de varios años exige todos sus años: un año nulo en medio la anula nombrándolo, salvo los años iniciales sin informe (`insufficient_history`), que acortan la ventana («o todos los disponibles si hay menos de 5») y se imprimen en `years_used`.

**Files:**
- Create: `src/valor/metrics/capex.py`, `src/valor/metrics/windows.py`, `tests/test_capex.py`, `tests/test_windows.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `Grid`, `Val`, `calc`, `div` (`calc.py`); `liquid` no; `tests/metric_support.py` (`grid`, `C`, `q`).
- Produces: en `metrics/capex.py`: `total_capex`, `growth_capex`, `capex_floor`, `maintenance_capex` (siempre E; `detail` con `capex`, `growth`, `floor`, `binding`), `lease_principal`, `fcf`, `fcf_before_leases`, `fcf_simple`, `fcf_minus_sbc`, todas `(Grid, int) -> Val`; en `metrics/windows.py`: `mean_over(name, series) -> Val` (con `detail.years_used`), `normalised(name, per_year, *, judgement=None) -> dict[str, Val]` con las claves `last5`, `full` y, si se pide, `judgement` (J), y `WINDOW_MIN = 7`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_capex.py`:

```python
from decimal import Decimal

from metric_support import C, grid

from valor.metrics.capex import (
    capex_floor,
    fcf,
    fcf_before_leases,
    fcf_minus_sbc,
    fcf_simple,
    growth_capex,
    lease_principal,
    maintenance_capex,
    total_capex,
)
from valor.model import Flag, Status

D = Decimal
Y = [2022, 2023]


def base(**extra):
    """Revenue 800 -> 1000 and PP&E 280 -> 360 (ratios 0.35 and 0.36), capex 100, depreciation 50."""
    return grid({"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
                 "dep_ppe": [45, 50], **extra}, years=Y)


def test_the_growth_capex_is_the_average_ratio_of_ppe_to_revenue_times_the_revenue_increase():
    out = growth_capex(base(), 2023)
    assert out.value == D("71")  # (0.35 + 0.36) / 2 x 200: not the closing ratio (72)
    assert out.inputs == ("ppe_net@2022", "ppe_net@2023", "revenue@2022", "revenue@2023")


def test_the_maintenance_capex_is_capex_less_growth_and_is_always_an_estimate():
    out = maintenance_capex(base(), 2023)
    assert out.value == D("29")  # 100 - 71, above the floor of 25
    assert Flag.ESTIMATE in out.flags and out.mark == "✓E"
    assert out.detail == {"capex": "100", "growth": "71", "floor": "25", "binding": "growth"}


def test_the_floor_of_half_the_ppe_depreciation_applies_when_growth_eats_the_capex():
    g = base(dep_ppe=[45, 100])
    out = maintenance_capex(g, 2023)
    assert out.value == D("50") and out.detail["binding"] == "floor"


def test_when_the_floor_exceeds_the_capex_the_maintenance_is_the_capex_and_it_is_flagged():
    g = grid({"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -30],
              "dep_ppe": [45, 100]}, years=Y)
    out = maintenance_capex(g, 2023)
    assert out.value == D("30") and out.detail["binding"] == "capex"
    assert "floor_exceeds_capex" in out.notes and Flag.JUDGEMENT in out.flags


def test_with_falling_revenue_there_is_no_growth_capex_and_all_the_capex_is_maintenance():
    g = grid({"revenue": [1000, 800], "ppe_net": [360, 300], "capex_ppe": [-90, -100],
              "dep_ppe": [45, 50]}, years=Y)
    assert growth_capex(g, 2023).value == 0
    assert maintenance_capex(g, 2023).value == 100


def test_intangibles_capex_is_split_with_its_own_ratio_when_the_filer_gives_the_balance():
    g = base(capex_intangibles=[-15, -20], other_intangibles=[80, 120])
    assert total_capex(g, 2023).value == 120
    out = growth_capex(g, 2023)
    assert out.value == D("71") + D("22")  # intangibles ratio (0.1 + 0.12) / 2 x 200
    assert maintenance_capex(g, 2023).value == D("27")  # 120 - 93


def test_without_the_intangibles_balance_the_total_capex_uses_the_ppe_ratio_and_is_flagged():
    g = base(capex_intangibles=[-15, -20])
    out = maintenance_capex(g, 2023)
    assert out.value == D("49")  # 120 - 71
    assert "growth_capex_on_total_capex_with_ppe_ratio" in out.notes
    assert Flag.JUDGEMENT in out.flags


def test_untagged_intangibles_capex_is_zero_and_needs_no_flag():
    g = base()
    assert total_capex(g, 2023).value == 100
    assert Flag.JUDGEMENT not in maintenance_capex(g, 2023).flags


def test_the_floor_falls_back_on_total_depreciation_less_the_other_amortisations():
    g = grid({"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
              "da_total": [90, 80], "amort_acquired_intangibles": [8, 10],
              "amort_other": [4, 5], "dep_rou": [14, 15]}, years=Y)
    floor = capex_floor(g, 2023)
    assert floor.value == D("25") and Flag.JUDGEMENT in floor.flags  # 0.5 x (80 - 30)
    assert floor.notes == ("floor_from_da_total",)
    neither = capex_floor(grid({"revenue": [1, 2]}, years=Y), 2023)
    assert neither.value is None and neither.reason.startswith("missing_input:da_total@2023")


def test_a_non_positive_revenue_makes_the_ratio_meaningless():
    g = grid({"revenue": [0, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
              "dep_ppe": [45, 50]}, years=Y)
    out = maintenance_capex(g, 2023)
    assert out.status == Status.NOT_MEANINGFUL
    assert out.reason == "input_not_meaningful:growth_capex@2023(denominator<=0:revenue)"


def test_the_first_year_has_no_opening_balance_so_no_maintenance_capex():
    out = maintenance_capex(base(), 2022)
    assert out.reason == "insufficient_history:ppe_net@2021"


def fcf_lines(**extra):
    return base(cfo=[140, 150], sbc=[10, 12], lease_principal_paid=[-8, -10], **extra)


def test_the_fcf_is_cfo_less_lease_principal_less_maintenance_capex():
    g = fcf_lines()
    assert lease_principal(g, 2023).value == 10  # stored as an outflow, used as a positive
    out = fcf(g, 2023)
    assert out.value == D("111") and out.mark == "✓E"  # 150 - 10 - 29
    assert fcf_before_leases(g, 2023).value == D("121")  # 150 - 29


def test_the_simple_fcf_uses_total_capex_and_is_not_an_estimate():
    out = fcf_simple(fcf_lines(), 2023)
    assert out.value == D("40") and out.mark == "✓"  # 150 - 100 - 10


def test_the_fcf_less_sbc_subtracts_the_stock_compensation():
    assert fcf_minus_sbc(fcf_lines(), 2023).value == D("99")  # 111 - 12


def test_a_company_without_lease_principal_has_a_zero_term_and_the_note_says_so():
    g = base(cfo=[140, 150])
    out = fcf(g, 2023)
    assert out.value == D("121") and "assumed_zero:lease_principal_paid@2023" in out.notes


def test_the_fcf_is_missing_when_cash_from_operations_is_not_tagged():
    g = base(cfo=[140, None])
    assert fcf(g, 2023).reason == "missing_input:cfo@2023(not_tagged)"


def test_a_conflicting_capex_is_never_replaced_by_zero():
    g = grid({"revenue": [800, 1000], "ppe_net": [280, 360], "dep_ppe": [45, 50],
              "capex_ppe": [-90, C(None, Status.CONFLICT, reason="conflict:concepts")]},
             years=Y)
    assert total_capex(g, 2023).reason == "missing_input:capex_ppe@2023(conflict:concepts)"
```

Fichero `tests/test_windows.py`:

```python
from decimal import Decimal

import pytest

from valor.calc import Val, missing
from valor.metrics.windows import WINDOW_MIN, mean_over, normalised
from valor.model import Flag, Status

D = Decimal


def series(values: dict[int, object]) -> dict[int, Val]:
    out = {}
    for year, value in values.items():
        name = f"fcf@{year}"
        out[year] = (value if isinstance(value, Val) else
                     Val(name, D(value), Status.OFFICIAL, inputs=(name,)))
    return out


def test_the_mean_over_a_window_prints_the_years_it_used():
    out = mean_over("m", list(series({2021: 10, 2022: 20, 2023: 30}).items()))
    assert out.value == 20 and out.detail["years_used"] == [2021, 2022, 2023]


def test_the_last_five_years_and_the_full_period_are_both_given():
    per_year = series({y: (y - 2013) * 10 for y in range(2014, 2024)})  # 10, 20 ... 100
    out = normalised("fcf", per_year)
    assert out["last5"].value == 80  # 60, 70, 80, 90, 100
    assert out["last5"].detail["years_used"] == [2019, 2020, 2021, 2022, 2023]
    assert out["full"].value == 55 and len(out["full"].detail["years_used"]) == 10
    assert "judgement" not in out


def test_with_fewer_than_five_years_the_last_five_are_all_there_are():
    out = normalised("fcf", series({2021: 10, 2022: 20, 2023: 60}))
    assert out["last5"].value == 30 and out["last5"].detail["years_used"] == [2021, 2022, 2023]


def test_years_before_the_first_report_shorten_the_window_but_a_gap_in_the_middle_voids_it():
    short = {2019: missing("fcf@2019", "insufficient_history:ppe_net@2018"), 2020: 10, 2021: 20,
             2022: 30, 2023: 40}
    out = normalised("fcf", series(short))
    assert out["full"].value == 25 and out["full"].detail["years_used"] == [2020, 2021, 2022, 2023]
    hole = {2019: 10, 2020: missing("fcf@2020", "missing_input:cfo@2020(not_tagged)"),
            2021: 20, 2022: 30, 2023: 40}
    voided = normalised("fcf", series(hole))
    assert voided["last5"].value is None
    assert voided["last5"].reason == "missing_input:cfo@2020(not_tagged)"


def test_a_series_with_no_year_at_all_is_a_short_history():
    out = mean_over("m", [(2023, missing("fcf@2023", "insufficient_history:ppe_net@2022"))])
    assert out.value is None and out.reason.startswith("insufficient_history")


def test_the_judgement_window_is_flagged_and_has_a_minimum_of_seven_years():
    per_year = series({y: (y - 2013) * 10 for y in range(2014, 2024)})
    out = normalised("fcf", per_year, judgement=8)
    assert out["judgement"].value == 65 and Flag.JUDGEMENT in out["judgement"].flags
    assert out["judgement"].detail["years_used"] == list(range(2016, 2024))
    assert WINDOW_MIN == 7
    for bad in (6, 11):
        with pytest.raises(ValueError, match="between 7 and 10"):
            normalised("fcf", per_year, judgement=bad)
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_capex.py tests/test_windows.py -q -x
```

Esperado: error de recolección con `ModuleNotFoundError: No module named 'valor.metrics.capex'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/metrics/capex.py`:

```python
"""Maintenance capex (Greenwald) and the free cash flow built on it.

Growth capex = average of (net stock / revenue) over the opening and closing year x the increase
in revenue (0 when revenue falls). Maintenance capex = capex - growth capex, with a floor of
half the depreciation of PP&E, and never more than the capex itself. Always an estimate.
"""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from valor.calc import Grid, Val, calc, div
from valor.model import NOT_TAGGED, Flag

FLOOR_SHARE = Decimal("0.5")  # of the depreciation of PP&E


def _plain(amount: Decimal) -> str:
    return format(amount.normalize(), "f")


def _flagged(val: Val, note: str) -> Val:
    return replace(val, flags=val.flags | {Flag.JUDGEMENT}, notes=(*val.notes, note))


def total_capex(g: Grid, y: int) -> Val:
    """PP&E plus capitalised intangibles, as a positive amount (the chart stores outflows < 0)."""
    return calc(f"capex@{y}", lambda ppe, intangibles: -ppe - intangibles,
                g.v("capex_ppe", y), g.opt("capex_intangibles", y))


def _growth_on(g: Grid, y: int, stock: str, name: str) -> Val:
    def growth(stock0: Decimal, stock1: Decimal, revenue0: Decimal, revenue1: Decimal) -> Decimal:
        ratio = (div(stock0, revenue0, "revenue") + div(stock1, revenue1, "revenue")) / 2
        return ratio * max(revenue1 - revenue0, Decimal(0))

    return calc(f"{name}@{y}", growth, g.v(stock, y - 1), g.v(stock, y),
                g.v("revenue", y - 1), g.v("revenue", y))


def growth_capex(g: Grid, y: int) -> Val:
    ppe = _growth_on(g, y, "ppe_net", "growth_capex")
    if not g.tagged("capex_intangibles", y):
        return ppe
    if g.tagged("other_intangibles", y - 1) and g.tagged("other_intangibles", y):
        return calc(f"growth_capex@{y}", lambda a, b: a + b, ppe,
                    _growth_on(g, y, "other_intangibles", "growth_capex_intangibles"))
    return _flagged(ppe, "growth_capex_on_total_capex_with_ppe_ratio")


def capex_floor(g: Grid, y: int) -> Val:
    name = f"capex_floor@{y}"
    if g.v("dep_ppe", y).reason == NOT_TAGGED:
        return calc(name, lambda total, acquired, other, rou: FLOOR_SHARE * (total - acquired - other - rou),
                    g.v("da_total", y), g.opt("amort_acquired_intangibles", y),
                    g.opt("amort_other", y), g.opt("dep_rou", y),
                    flags=[Flag.JUDGEMENT], notes=["floor_from_da_total"])
    return calc(name, lambda depreciation: FLOOR_SHARE * depreciation, g.v("dep_ppe", y))


def maintenance_capex(g: Grid, y: int) -> Val:
    capex, growth, floor = total_capex(g, y), growth_capex(g, y), capex_floor(g, y)
    result = calc(f"maintenance_capex@{y}", lambda c, gr, fl: min(c, max(c - gr, fl)),
                  capex, growth, floor, flags=[Flag.ESTIMATE])
    if result.value is None:
        return result
    assert capex.value is not None and growth.value is not None and floor.value is not None
    if floor.value > capex.value:
        binding, flags, notes = "capex", result.flags | {Flag.JUDGEMENT}, (
            *result.notes, "floor_exceeds_capex")
    else:
        binding = "growth" if capex.value - growth.value >= floor.value else "floor"
        flags, notes = result.flags, result.notes
    detail = {"capex": _plain(capex.value), "growth": _plain(growth.value),
              "floor": _plain(floor.value), "binding": binding}
    return replace(result, flags=flags, notes=notes, detail=detail)


def lease_principal(g: Grid, y: int) -> Val:
    """Principal paid on leases, a positive amount. 0 for a filer that does not tag it: under US
    GAAP the operating leases are not in financing activities."""
    return calc(f"lease_principal@{y}", lambda paid: -paid, g.opt("lease_principal_paid", y))


def fcf(g: Grid, y: int) -> Val:
    """Cash from operations - lease principal paid - maintenance capex (an estimate)."""
    return calc(f"fcf@{y}", lambda cfo, lease, maintenance: cfo - lease - maintenance,
                g.v("cfo", y), lease_principal(g, y), maintenance_capex(g, y))


def fcf_before_leases(g: Grid, y: int) -> Val:
    return calc(f"fcf_before_leases@{y}", lambda cfo, maintenance: cfo - maintenance,
                g.v("cfo", y), maintenance_capex(g, y))


def fcf_simple(g: Grid, y: int) -> Val:
    """Cash from operations - total capex - lease principal: nothing estimated."""
    return calc(f"fcf_simple@{y}", lambda cfo, capex, lease: cfo - capex - lease,
                g.v("cfo", y), total_capex(g, y), lease_principal(g, y))


def fcf_minus_sbc(g: Grid, y: int) -> Val:
    return calc(f"fcf_minus_sbc@{y}", lambda free, sbc: free - sbc, fcf(g, y), g.v("sbc", y))
```

Fichero `src/valor/metrics/windows.py`:

```python
"""Means over several years: the normalised FCF of the spec.

A window needs all its years. The years before the company's first report (a short history)
shorten it; any other null inside it voids it, naming the input. The years used are always
printed (``detail.years_used``).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from decimal import Decimal

from valor.calc import Val, calc, missing
from valor.model import INSUFFICIENT_HISTORY, Flag

WINDOW_MIN = 7  # years, for a window chosen by judgement (a cyclical)


def mean_over(name: str, series: Sequence[tuple[int, Val]]) -> Val:
    used = list(series)
    while used and used[0][1].value is None and (used[0][1].reason or "").startswith(
            INSUFFICIENT_HISTORY):
        used.pop(0)
    if not used:
        return missing(name, f"{INSUFFICIENT_HISTORY}:{name}")
    result = calc(name, lambda *values: sum(values, Decimal(0)) / len(values),
                  *(v for _, v in used))
    return replace(result, detail={"years_used": [y for y, _ in used]})


def normalised(name: str, per_year: Mapping[int, Val], *, judgement: int | None = None
               ) -> dict[str, Val]:
    years = sorted(per_year)
    out = {
        "last5": mean_over(f"{name}_last5", [(y, per_year[y]) for y in years[-5:]]),
        "full": mean_over(f"{name}_full", [(y, per_year[y]) for y in years]),
    }
    if judgement is not None:
        if not WINDOW_MIN <= judgement <= len(years):
            raise ValueError(f"a window by judgement must be between {WINDOW_MIN} and "
                             f"{len(years)} years, not {judgement}")
        chosen = mean_over(f"{name}_window{judgement}",
                           [(y, per_year[y]) for y in years[-judgement:]])
        out["judgement"] = replace(chosen, flags=chosen.flags | {Flag.JUDGEMENT})
    return out
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1416 passed` y `All checks passed!`.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 8
file = "src/valor/metrics/capex.py"
old = 'return ratio * max(revenue1 - revenue0, Decimal(0))'
new = 'return ratio * (revenue1 - revenue0)'
tests = ["tests/test_capex.py"]
note = "falling revenue produces a negative growth capex"

[[mutation]]
task = 8
file = "src/valor/metrics/capex.py"
old = 'ratio = (div(stock0, revenue0, "revenue") + div(stock1, revenue1, "revenue")) / 2'
new = 'ratio = div(stock1, revenue1, "revenue")'
tests = ["tests/test_capex.py"]
note = "the growth ratio uses only the closing year"

[[mutation]]
task = 8
file = "src/valor/metrics/capex.py"
old = 'lambda c, gr, fl: min(c, max(c - gr, fl))'
new = 'lambda c, gr, fl: max(c - gr, fl)'
tests = ["tests/test_capex.py"]
note = "the maintenance capex may exceed the capex when the floor does"

[[mutation]]
task = 8
file = "src/valor/metrics/capex.py"
old = 'lambda c, gr, fl: min(c, max(c - gr, fl))'
new = 'lambda c, gr, fl: min(c, c - gr)'
tests = ["tests/test_capex.py"]
note = "the floor is ignored"

[[mutation]]
task = 8
file = "src/valor/metrics/capex.py"
old = 'FLOOR_SHARE = Decimal("0.5")'
new = 'FLOOR_SHARE = Decimal("1")'
tests = ["tests/test_capex.py"]
note = "the floor is the whole depreciation, not half"

[[mutation]]
task = 8
file = "src/valor/metrics/capex.py"
old = '    return _flagged(ppe, "growth_capex_on_total_capex_with_ppe_ratio")'
new = '    return ppe'
tests = ["tests/test_capex.py"]
note = "the total-capex fallback is not flagged"

[[mutation]]
task = 8
file = "src/valor/metrics/capex.py"
old = 'lambda cfo, lease, maintenance: cfo - lease - maintenance'
new = 'lambda cfo, lease, maintenance: cfo + lease - maintenance'
tests = ["tests/test_capex.py"]
note = "lease principal is added to the free cash flow"

[[mutation]]
task = 8
file = "src/valor/metrics/capex.py"
old = 'lambda cfo, capex, lease: cfo - capex - lease'
new = 'lambda cfo, capex, lease: cfo - capex'
tests = ["tests/test_capex.py"]
note = "the simple FCF forgets the leases"

[[mutation]]
task = 8
file = "src/valor/metrics/windows.py"
old = 'for y in years[-5:]]),'
new = 'for y in years[-4:]]),'
tests = ["tests/test_windows.py"]
note = "the short window covers four years"

[[mutation]]
task = 8
file = "src/valor/metrics/windows.py"
old = '    while used and used[0][1].value is None and (used[0][1].reason or "").startswith('
new = '    while used and used[0][1].value is None and (used[0][1].reason or "").startswith("never") and ('
tests = ["tests/test_windows.py"]
note = "leading years without a report no longer shorten the window"

[[mutation]]
task = 8
file = "src/valor/metrics/windows.py"
old = 'if not WINDOW_MIN <= judgement <= len(years):'
new = 'if not 1 <= judgement <= len(years):'
tests = ["tests/test_windows.py"]
note = "a judgement window shorter than seven years is accepted"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 8
```

Esperado: `KILLED   task 8: the floor is ignored` y ninguna línea que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add src/valor/metrics tests/test_capex.py tests/test_windows.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: Greenwald maintenance capex, free cash flow and normalised windows"
```

---

### Task 9: Solidez, calidad contable, crecimiento y estabilidad, por acción

El resto de las métricas anuales de la spec que no dependen del precio: solidez (deuda neta / EBIT con y sin arrendamientos, cobertura de intereses, ratio corriente), conversión de caja y devengos, peso del fondo de comercio, capex y SBC sobre ingresos, el flujo de los fondos de clientes, crecimiento interanual y TCAC a 3, 5 y 10 años, años de caída, desviación típica, mínimo y máximo de la estabilidad, y por acción (variación de acciones, pago a accionistas y DPS/BPA). Las del precio (PER, EV, rendimientos) están en la Tarea 10.

Decisiones fuera de la spec: (1) «EBIT sin arrendamientos» = EBIT − intereses de arrendamiento solo si el emisor etiqueta `lease_interest` (arrendamientos financieros en US GAAP, todos los de IFRS 16); si no lo etiqueta, la cifra es `not_meaningful` con motivo `not_applicable:no_lease_interest` (no es un hueco: el arrendamiento operativo de US GAAP ya está en los gastos de explotación), y lleva E y una nota de aproximación; (2) la desviación típica es la **muestral** (n − 1), no la poblacional (n): la spec no lo fija, y se elige la muestral porque de 3 a 10 ejercicios son una muestra de la historia de la empresa, no toda ella, y porque con pocos valores divide por menos y da la cifra mayor, que es el lado prudente para una medida de inestabilidad; se escribe en el `README`, en la nota al pie de la tabla `metrics_stability` (Tarea 14) y en el docstring, y una prueba la distingue de la poblacional; exige al menos 3 valores; un año nulo dentro de la serie la anula, y los años iniciales sin informe la acortan, igual que en las ventanas de la Tarea 8; (3) el pago a accionistas usa los dividendos pagados con la regla del cero asumido (nota), porque un emisor que no paga no suele etiquetar el concepto; (4) del flujo de fondos de clientes solo se calcula la cifra (fondos − obligaciones), no la variante del EV, que depende de las líneas de fondos corrientes y no corrientes de ESEF (Plan 5).

Para no repetir la lógica de «quitar los años iniciales sin informe», esta tarea la saca de `mean_over` a una función `trim_history` que usan también el recuento y la estabilidad.

**Files:**
- Create: `src/valor/metrics/ratios.py`, `src/valor/metrics/growth.py`, `tests/test_ratios.py`, `tests/test_growth.py`
- Modify: `src/valor/metrics/windows.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `metrics/blocks.py` (`net_debt`, `leases`, `total_equity`), `metrics/capex.py` (`fcf`, `total_capex`), `metrics/windows.py`, `calc.py`.
- Produces: en `metrics/ratios.py`: `net_debt_ebit`, `net_debt_leases_ebit`, `ebit_without_leases`, `net_debt_ebit_ex_leases`, `interest_cover`, `current_ratio`, `cash_conversion`, `accruals`, `goodwill_equity`, `goodwill_assets`, `capex_revenue`, `sbc_revenue`, `client_float`, `payout`, `dps_over_eps`; en `metrics/growth.py`: `revenue`, `ebit`, `eps_diluted`, `shares_diluted` (las series), `yoy(g, y, series, name)`, `cagr(g, y, n, series, name)`, `falling_years(g, years, series, name)`, `stability(name, pairs) -> dict` con `stdev`, `min`, `max`; en `metrics/windows.py`: `trim_history(series)`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_ratios.py`:

```python
from decimal import Decimal

from metric_support import grid, q

from valor.metrics.ratios import (
    accruals,
    capex_revenue,
    cash_conversion,
    client_float,
    current_ratio,
    dps_over_eps,
    ebit_without_leases,
    goodwill_assets,
    goodwill_equity,
    interest_cover,
    net_debt_ebit,
    net_debt_ebit_ex_leases,
    net_debt_leases_ebit,
    payout,
    sbc_revenue,
)
from valor.model import Flag, Status

D = Decimal
Y = [2022, 2023]


def lines(**extra):
    """Net debt 10 (debt 100 - liquid 90), leases 20, EBIT 100, FCF 111 (see the capex tests)."""
    base = {"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
            "dep_ppe": [45, 50], "cfo": [140, 150], "lease_principal_paid": [-8, -10],
            "sbc": [10, 12], "net_profit": [110, 120], "net_profit_attrib": [70, 74],
            "st_debt": [20, 20], "lt_debt": [80, 80], "cash": [50, 60],
            "liquid_investments": [20, 30], "ebit": [90, 100], "interest_expense_debt": [3, 4],
            "lease_interest": [3, 4], "lease_current": [5, 5], "lease_noncurrent": [15, 15],
            "total_current_assets": [280, 300], "total_current_liabilities": [140, 150],
            "goodwill": [40, 50], "total_assets": [900, 1000], "total_equity": [180, 200],
            "dividends_paid": [-30, -37], "dps": ["1.0", "1.2"], "eps_diluted": ["3.5", "4.0"]}
    return grid({**base, **extra}, years=Y)


def test_net_debt_over_ebit_with_and_without_the_lease_liabilities():
    g = lines()
    assert net_debt_ebit(g, 2023).value == D("0.1")  # 10 / 100
    assert net_debt_leases_ebit(g, 2023).value == D("0.3")  # (10 + 20) / 100


def test_a_net_cash_company_has_a_negative_ratio_and_a_loss_making_one_has_none():
    rich = lines(cash=[50, 160], liquid_investments=[20, 40])
    assert net_debt_ebit(rich, 2023).value == D("-1")  # (100 - 200) / 100
    for bad in (0, -5):
        out = net_debt_ebit(lines(ebit=[90, bad]), 2023)
        assert (out.value, out.status, out.reason) == (None, Status.NOT_MEANINGFUL,
                                                       "denominator<=0:ebit")


def test_ebit_without_leases_is_ebit_less_the_lease_interest_and_is_an_approximation():
    g = lines()
    out = ebit_without_leases(g, 2023)
    assert out.value == 96 and Flag.ESTIMATE in out.flags and out.mark == "✓E"
    assert "approximation:ebit_less_lease_interest" in out.notes
    ratio = net_debt_ebit_ex_leases(g, 2023)
    assert q(ratio) == D("0.104167") and ratio.mark == "✓E"  # 10 / 96


def test_without_lease_interest_the_ebit_without_leases_does_not_apply():
    g = lines(lease_interest=[None, None])
    out = ebit_without_leases(g, 2023)
    assert (out.value, out.status) == (None, Status.NOT_MEANINGFUL)
    assert out.reason == "not_applicable:no_lease_interest"
    assert net_debt_ebit_ex_leases(g, 2023).status == Status.NOT_MEANINGFUL


def test_the_interest_cover_is_ebit_over_the_interest_on_financial_debt():
    assert interest_cover(lines(), 2023).value == 25
    none = interest_cover(lines(interest_expense_debt=[3, 0]), 2023)
    assert none.reason == "denominator<=0:interest_expense_debt"


def test_the_current_ratio_is_current_assets_over_current_liabilities():
    assert current_ratio(lines(), 2023).value == 2
    assert current_ratio(lines(total_current_liabilities=[140, 0]), 2023).status == (
        Status.NOT_MEANINGFUL)


def test_cash_conversion_is_fcf_over_net_profit_attributable_and_accruals_are_the_difference():
    g = lines()
    assert cash_conversion(g, 2023).value == D("1.5")  # 111 / 74
    assert cash_conversion(g, 2023).mark == "✓E"  # FCF is an estimate
    assert accruals(g, 2023).value == 30  # cash from operations 150 - net profit 120
    assert accruals(lines(cfo=[140, 100]), 2023).value == -20  # a negative figure is kept
    loss = cash_conversion(lines(net_profit_attrib=[70, -5]), 2023)
    assert loss.reason == "denominator<=0:net_profit_attrib"


def test_the_goodwill_weight_against_equity_and_against_assets():
    g = lines()
    assert goodwill_equity(g, 2023).value == D("0.25")
    assert goodwill_assets(g, 2023).value == D("0.05")
    assert goodwill_equity(lines(total_equity=[180, -10]), 2023).status == Status.NOT_MEANINGFUL
    none = goodwill_assets(lines(goodwill=[None, None]), 2023)
    assert none.value == 0 and none.notes == ("assumed_zero:goodwill@2023",)


def test_capex_and_sbc_over_revenue():
    g = lines()
    assert capex_revenue(g, 2023).value == D("0.1")
    assert sbc_revenue(g, 2023).value == D("0.012")


def test_the_client_float_is_the_funds_less_the_obligations_and_never_enters_the_debt():
    g = lines(client_funds_assets=[780, 800], client_funds_obligations=[730, 750])
    assert client_float(g, 2023).value == 50
    assert net_debt_ebit(g, 2023).value == D("0.1")
    assert client_float(lines(), 2023).value is None


def test_payout_is_dividends_paid_over_net_profit_and_dps_over_eps_is_its_complement():
    g = lines()
    assert payout(g, 2023).value == D("0.5")  # 37 / 74
    assert dps_over_eps(g, 2023).value == D("0.3")  # 1.2 / 4.0
    assert payout(lines(net_profit_attrib=[70, 0]), 2023).status == Status.NOT_MEANINGFUL
    assert dps_over_eps(lines(eps_diluted=["3.5", "-1"]), 2023).status == Status.NOT_MEANINGFUL
    nopay = payout(lines(dividends_paid=[None, None]), 2023)
    assert nopay.value == 0 and nopay.notes == ("assumed_zero:dividends_paid@2023",)
```

Fichero `tests/test_growth.py`:

```python
from decimal import Decimal

from metric_support import grid, q

from valor.calc import Val, missing
from valor.metrics.growth import (
    cagr,
    eps_diluted,
    falling_years,
    revenue,
    shares_diluted,
    stability,
    yoy,
)
from valor.metrics.windows import trim_history
from valor.model import Status

D = Decimal


def vals(numbers, start=2020):
    return [(start + i, Val(f"x@{start + i}", D(str(n)), Status.OFFICIAL)) for i, n in enumerate(numbers)]


def test_year_on_year_growth_is_the_change_over_the_prior_year():
    g = grid({"revenue": [100, 120]}, years=[2022, 2023])
    assert yoy(g, 2023, revenue, "revenue").value == D("0.2")
    assert yoy(g, 2023, revenue, "revenue").inputs == ("revenue@2022", "revenue@2023")


def test_growth_over_a_prior_year_of_zero_or_less_is_not_meaningful():
    for prior in (0, -50):
        g = grid({"revenue": [prior, 120]}, years=[2022, 2023])
        out = yoy(g, 2023, revenue, "revenue")
        assert (out.value, out.status) == (None, Status.NOT_MEANINGFUL), prior
        assert out.reason == "denominator<=0:revenue_prior"


def test_the_cagr_over_three_years_is_the_cube_root_of_the_ratio_less_one():
    g = grid({"revenue": [100, 110, 150, 200]}, years=[2020, 2021, 2022, 2023])
    out = cagr(g, 2023, 3, revenue, "revenue")
    assert q(out) == D("0.259921")  # 2 ** (1/3) - 1
    assert out.inputs == ("revenue@2020", "revenue@2023")


def test_the_cagr_over_five_years_of_a_ten_percent_grower_is_ten_percent():
    g = grid({"revenue": ["100", "110", "121", "133.1", "146.41", "161.051"]},
             years=list(range(2018, 2024)))
    assert q(cagr(g, 2023, 5, revenue, "revenue")) == D("0.100000")


def test_the_cagr_is_not_meaningful_when_either_end_is_not_positive():
    for values, why in (([100, 50, 20, -10], "cagr_end_not_positive"),
                        ([-100, 50, 20, 10], "cagr_start_not_positive"),
                        ([0, 50, 20, 10], "cagr_start_not_positive"),
                        ([100, 50, 20, 0], "cagr_end_not_positive")):
        g = grid({"revenue": values}, years=[2020, 2021, 2022, 2023])
        out = cagr(g, 2023, 3, revenue, "revenue")
        assert (out.value, out.status, out.reason) == (None, Status.NOT_MEANINGFUL, why), values


def test_a_cagr_that_needs_years_before_the_first_report_is_a_short_history():
    g = grid({"revenue": [100, 110, 150]}, years=[2020, 2021, 2022])
    out = cagr(g, 2022, 3, revenue, "revenue")
    assert (out.value, out.status) == (None, Status.MISSING)
    assert out.reason == "insufficient_history:revenue@2019"


def test_the_years_with_falling_revenue_are_counted_against_the_year_before():
    g = grid({"revenue": [100, 90, 95, 80, 120], "eps_diluted": ["1", "1", "0.5", "-1", "2"]},
             years=list(range(2019, 2024)))
    out = falling_years(g, [2020, 2021, 2022, 2023], revenue, "falling_revenue_years")
    assert out.value == 2 and out.detail["years_used"] == [2020, 2021, 2022, 2023]
    eps = falling_years(g, [2020, 2021, 2022, 2023], eps_diluted, "falling_eps_years")
    assert eps.value == 2  # 1 -> 0.5 and 0.5 -> -1; 1 -> 1 is not a fall


def test_the_count_starts_where_the_reports_start():
    g = grid({"revenue": [0, 100, 90, 95]}, years=[2019, 2020, 2021, 2022], first=2020)
    out = falling_years(g, [2020, 2021, 2022], revenue, "falling_revenue_years")
    assert out.value == 1 and out.detail["years_used"] == [2021, 2022]


def test_stability_is_the_sample_standard_deviation_with_the_minimum_and_the_maximum():
    out = stability("revenue_growth", vals([10, 20, 30, 40]))
    assert q(out["stdev"], 4) == D("12.9099")  # sqrt(500 / 3): n - 1 in the denominator
    assert q(out["stdev"], 4) != D("11.1803")  # sqrt(500 / 4): the population one is not used
    assert (out["min"].value, out["max"].value) == (10, 40)
    assert out["stdev"].detail["years_used"] == [2020, 2021, 2022, 2023]


def test_stability_needs_three_values_and_all_of_them():
    few = stability("roic", vals([10, 20]))
    assert few["stdev"].reason == "insufficient_history:needs_3_values"
    hole = vals([10, 20, 30, 40])
    hole[1] = (2021, missing("roic@2021", "denominator<=0:average_invested_capital"))
    voided = stability("roic", hole)
    assert voided["min"].value is None and "roic@2021" in voided["min"].reason


def test_the_shares_trend_is_the_growth_of_the_diluted_weighted_shares():
    g = grid({"shares_diluted": [1000, 950]}, years=[2022, 2023])
    assert yoy(g, 2023, shares_diluted, "shares").value == D("-0.05")


def test_trim_history_drops_only_the_leading_years_without_a_report():
    short = missing("a", "insufficient_history:x@2018")
    keep = missing("b", "not_tagged")
    series = [(2019, short), (2020, Val("c", D(1), Status.OFFICIAL)), (2021, keep)]
    assert [y for y, _ in trim_history(series)] == [2020, 2021]
    assert [y for y, _ in trim_history([(2019, keep), (2020, short)])] == [2019, 2020]
    leaf = missing("c", "no_filing_for_year")  # a figure of a year before the first report
    assert [y for y, _ in trim_history([(2018, leaf), (2019, short), (2020, keep)])] == [2020]
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_ratios.py tests/test_growth.py -q -x
```

Esperado: error de recolección con `ModuleNotFoundError: No module named 'valor.metrics.ratios'`.

- [ ] **Step 3: Implementar**

En `src/valor/metrics/windows.py`, sustituye:

```python
from valor.model import INSUFFICIENT_HISTORY, Flag
```

por:

```python
from valor.model import INSUFFICIENT_HISTORY, NO_FILING_FOR_YEAR, Flag
```

En `src/valor/metrics/windows.py`, sustituye:

```python
def mean_over(name: str, series: Sequence[tuple[int, Val]]) -> Val:
    used = list(series)
    while used and used[0][1].value is None and (used[0][1].reason or "").startswith(
            INSUFFICIENT_HISTORY):
        used.pop(0)
    if not used:
```

por:

```python
def _is_history(val: Val) -> bool:
    reason = val.reason or ""
    return reason.startswith(INSUFFICIENT_HISTORY) or reason == NO_FILING_FOR_YEAR


def trim_history(series: Sequence[tuple[int, Val]]) -> list[tuple[int, Val]]:
    """Drop the leading years that are null only because the company has no report that early."""
    used = list(series)
    while used and used[0][1].value is None and _is_history(used[0][1]):
        used.pop(0)
    return used


def mean_over(name: str, series: Sequence[tuple[int, Val]]) -> Val:
    used = trim_history(series)
    if not used:
```

Este cambio mueve el bucle que la mutación de la tarea 8 sobre `windows.py` tenía anclado. En `tools/mutations.toml`, sustituye las dos líneas de esa entrada:

```toml
old = '    while used and used[0][1].value is None and (used[0][1].reason or "").startswith('
new = '    while used and used[0][1].value is None and (used[0][1].reason or "").startswith("never") and ('
```

por:

```toml
old = '    while used and used[0][1].value is None and _is_history(used[0][1]):'
new = '    while used and used[0][1].value is None and _is_history(used[0][1]) and False:'
```

(Sin este paso, `tools/mutate.py` daría `BROKEN` en la ejecución final, porque el texto antiguo ya no existe en `windows.py`.)

Fichero `src/valor/metrics/ratios.py`:

```python
"""Solidity, cash quality, goodwill weight, per-share payout and the client float."""

from __future__ import annotations

from valor.calc import Grid, Val, calc, div, missing
from valor.metrics.blocks import leases, net_debt, total_equity
from valor.metrics.capex import fcf, total_capex
from valor.model import NOT_TAGGED, Flag, Status


def _ratio(name: str, y: int, top: Val, bottom: Val, what: str) -> Val:
    """top / bottom, not meaningful when the denominator is not positive (named ``what``)."""
    return calc(f"{name}@{y}", lambda a, b: div(a, b, what), top, bottom)


def net_debt_ebit(g: Grid, y: int) -> Val:
    return _ratio("net_debt_ebit", y, net_debt(g, y), g.v("ebit", y), "ebit")


def net_debt_leases_ebit(g: Grid, y: int) -> Val:
    with_leases = calc(f"net_debt_leases@{y}", lambda debt, lease: debt + lease,
                       net_debt(g, y), leases(g, y))
    return _ratio("net_debt_leases_ebit", y, with_leases, g.v("ebit", y), "ebit")


def ebit_without_leases(g: Grid, y: int) -> Val:
    """Pre-IFRS 16 approximation: EBIT already bears the right-of-use depreciation, so the rent
    is about that plus the lease interest. Only for filers that tag the lease interest (IFRS 16,
    US GAAP finance leases): a US GAAP operating lease is already in operating expenses."""
    name = f"ebit_without_leases@{y}"
    if g.v("lease_interest", y).reason == NOT_TAGGED:
        return missing(name, "not_applicable:no_lease_interest", Status.NOT_MEANINGFUL)
    return calc(name, lambda ebit, interest: ebit - interest, g.v("ebit", y),
                g.v("lease_interest", y), flags=[Flag.ESTIMATE],
                notes=["approximation:ebit_less_lease_interest"])


def net_debt_ebit_ex_leases(g: Grid, y: int) -> Val:
    return _ratio("net_debt_ebit_ex_leases", y, net_debt(g, y), ebit_without_leases(g, y),
                  "ebit_without_leases")


def interest_cover(g: Grid, y: int) -> Val:
    return _ratio("interest_cover", y, g.v("ebit", y), g.v("interest_expense_debt", y),
                  "interest_expense_debt")


def current_ratio(g: Grid, y: int) -> Val:
    return _ratio("current_ratio", y, g.v("total_current_assets", y),
                  g.v("total_current_liabilities", y), "total_current_liabilities")


def cash_conversion(g: Grid, y: int) -> Val:
    return _ratio("cash_conversion", y, fcf(g, y), g.v("net_profit_attrib", y),
                  "net_profit_attrib")


def accruals(g: Grid, y: int) -> Val:
    """Cash from operations less net profit: the accruals red flag when persistently negative."""
    return calc(f"accruals@{y}", lambda cfo, profit: cfo - profit, g.v("cfo", y),
                g.v("net_profit", y))


def goodwill_equity(g: Grid, y: int) -> Val:
    return _ratio("goodwill_equity", y, g.opt("goodwill", y), total_equity(g, y), "total_equity")


def goodwill_assets(g: Grid, y: int) -> Val:
    return _ratio("goodwill_assets", y, g.opt("goodwill", y), g.v("total_assets", y),
                  "total_assets")


def capex_revenue(g: Grid, y: int) -> Val:
    return _ratio("capex_revenue", y, total_capex(g, y), g.v("revenue", y), "revenue")


def sbc_revenue(g: Grid, y: int) -> Val:
    return _ratio("sbc_revenue", y, g.v("sbc", y), g.v("revenue", y), "revenue")


def client_float(g: Grid, y: int) -> Val:
    """Funds held for clients less the obligations to them. Shown labelled, never netted into
    the debt or the EV headline."""
    return calc(f"client_float@{y}", lambda funds, obligations: funds - obligations,
                g.v("client_funds_assets", y), g.v("client_funds_obligations", y))


def payout(g: Grid, y: int) -> Val:
    dividends = calc(f"dividends_paid_amount@{y}", lambda paid: -paid, g.opt("dividends_paid", y))
    return _ratio("payout", y, dividends, g.v("net_profit_attrib", y), "net_profit_attrib")


def dps_over_eps(g: Grid, y: int) -> Val:
    return _ratio("dps_over_eps", y, g.v("dps", y), g.v("eps_diluted", y), "eps_diluted")
```

Fichero `src/valor/metrics/growth.py`:

```python
"""Growth, falling years and stability: the figures behind the Lynch category and the moat."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from decimal import Decimal

from valor.calc import Grid, NotMeaningful, Val, calc, div, missing
from valor.metrics.windows import trim_history
from valor.model import INSUFFICIENT_HISTORY

Series = Callable[[Grid, int], Val]
MIN_VALUES = 3  # for a standard deviation


def revenue(g: Grid, y: int) -> Val:
    return g.v("revenue", y)


def ebit(g: Grid, y: int) -> Val:
    return g.v("ebit", y)


def eps_diluted(g: Grid, y: int) -> Val:
    return g.v("eps_diluted", y)


def shares_diluted(g: Grid, y: int) -> Val:
    return g.v("shares_diluted", y)


def yoy(g: Grid, y: int, series: Series, name: str) -> Val:
    return calc(f"{name}_yoy@{y}", lambda prior, current: div(current - prior, prior, f"{name}_prior"),
                series(g, y - 1), series(g, y))


def cagr(g: Grid, y: int, years: int, series: Series, name: str) -> Val:
    """Compound annual growth between ``y - years`` and ``y``; meaningless if either end is <= 0."""
    def rate(start: Decimal, end: Decimal) -> Decimal:
        if start <= 0:
            raise NotMeaningful("cagr_start_not_positive")
        if end <= 0:
            raise NotMeaningful("cagr_end_not_positive")
        return ((end / start).ln() / years).exp() - 1

    return calc(f"{name}_cagr{years}@{y}", rate, series(g, y - years), series(g, y))


def falling_years(g: Grid, years: Sequence[int], series: Series, name: str) -> Val:
    """How many of ``years`` ended below the year before. Needs every comparison."""
    pairs = trim_history([(y, series(g, y)) for y in [years[0] - 1, *years]])
    used = [y for y, _ in pairs[1:]]
    if len(pairs) < 2:
        return missing(name, f"{INSUFFICIENT_HISTORY}:{name}")

    def count(*values: Decimal) -> Decimal:
        return Decimal(sum(later < earlier for earlier, later in zip(values, values[1:], strict=False)))

    out = calc(name, count, *(v for _, v in pairs))
    return replace(out, detail={"years_used": used})


def stability(name: str, pairs: Sequence[tuple[int, Val]]) -> dict[str, Val]:
    """Sample standard deviation, minimum and maximum of a yearly series (at least 3 values)."""
    used = trim_history(pairs)
    if len(used) < MIN_VALUES:
        gap = missing(name, f"{INSUFFICIENT_HISTORY}:needs_{MIN_VALUES}_values")
        return {"stdev": gap, "min": gap, "max": gap}
    detail = {"years_used": [y for y, _ in used]}

    def stdev(*values: Decimal) -> Decimal:
        mean = sum(values, Decimal(0)) / len(values)
        return (sum(((v - mean) ** 2 for v in values), Decimal(0)) / (len(values) - 1)).sqrt()

    vals = [v for _, v in used]
    return {
        "stdev": replace(calc(f"{name}_stdev", stdev, *vals), detail=detail),
        "min": replace(calc(f"{name}_min", lambda *values: min(values), *vals), detail=detail),
        "max": replace(calc(f"{name}_max", lambda *values: max(values), *vals), detail=detail),
    }
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1439 passed` y `All checks passed!`.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 9
file = "src/valor/metrics/ratios.py"
old = 'lambda debt, lease: debt + lease'
new = 'lambda debt, lease: debt'
tests = ["tests/test_ratios.py"]
note = "the leases variant of the net debt ratio forgets the leases"

[[mutation]]
task = 9
file = "src/valor/metrics/ratios.py"
old = 'lambda ebit, interest: ebit - interest, g.v("ebit", y),'
new = 'lambda ebit, interest: ebit + interest, g.v("ebit", y),'
tests = ["tests/test_ratios.py"]
note = "EBIT without leases adds the lease interest instead of removing it"

[[mutation]]
task = 9
file = "src/valor/metrics/ratios.py"
old = '    if g.v("lease_interest", y).reason == NOT_TAGGED:'
new = '    if False:'
tests = ["tests/test_ratios.py"]
note = "EBIT without leases is applied to a filer with no lease interest"

[[mutation]]
task = 9
file = "src/valor/metrics/ratios.py"
old = 'lambda paid: -paid, g.opt("dividends_paid", y))'
new = 'lambda paid: paid, g.opt("dividends_paid", y))'
tests = ["tests/test_ratios.py"]
note = "the payout keeps the sign of an outflow"

[[mutation]]
task = 9
file = "src/valor/metrics/ratios.py"
old = 'lambda cfo, profit: cfo - profit,'
new = 'lambda cfo, profit: profit - cfo,'
tests = ["tests/test_ratios.py"]
note = "the accruals have the wrong sign"

[[mutation]]
task = 9
file = "src/valor/metrics/growth.py"
old = 'return ((end / start).ln() / years).exp() - 1'
new = 'return (end / start) ** (Decimal(1) / (years + 1)) - 1'
tests = ["tests/test_growth.py"]
note = "the CAGR uses one year too many"

[[mutation]]
task = 9
file = "src/valor/metrics/growth.py"
old = '        if end <= 0:'
new = '        if end < 0:'
tests = ["tests/test_growth.py"]
note = "a CAGR with an end of exactly zero is a number"

[[mutation]]
task = 9
file = "src/valor/metrics/growth.py"
old = '        if start <= 0:'
new = '        if start < 0:'
tests = ["tests/test_growth.py"]
note = "a CAGR from a start of exactly zero is attempted"

[[mutation]]
task = 9
file = "src/valor/metrics/growth.py"
old = 'sum(later < earlier for earlier, later in zip(values, values[1:], strict=False))'
new = 'sum(later <= earlier for earlier, later in zip(values, values[1:], strict=False))'
tests = ["tests/test_growth.py"]
note = "a flat year counts as a fall"

[[mutation]]
task = 9
file = "src/valor/metrics/growth.py"
old = '/ (len(values) - 1)).sqrt()'
new = '/ len(values)).sqrt()'
tests = ["tests/test_growth.py"]
note = "the standard deviation is the population one"

[[mutation]]
task = 9
file = "src/valor/metrics/growth.py"
old = 'MIN_VALUES = 3'
new = 'MIN_VALUES = 2'
tests = ["tests/test_growth.py"]
note = "a standard deviation is given from two values"

[[mutation]]
task = 9
file = "src/valor/metrics/windows.py"
old = '    return reason.startswith(INSUFFICIENT_HISTORY) or reason == NO_FILING_FOR_YEAR'
new = '    return reason.startswith(INSUFFICIENT_HISTORY)'
tests = ["tests/test_growth.py", "tests/test_windows.py"]
note = "years before the first report no longer shorten a window"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 9
```

Esperado: `KILLED   task 9: the CAGR uses one year too many` y ninguna línea que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add src/valor/metrics tests/test_ratios.py tests/test_growth.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: solidity, cash quality, growth, stability and per-share metrics"
```

---

### Task 10A: Capitalización y valores de empresa (`metrics/market.py`)

Primera de las dos partes de la tarea que junta todo (la 10A es el módulo de mercado, la 10B `analysis.py` y la orden `valor metrics`): el precio guardado (Tarea 4), el recuento de acciones de la portada (Tarea 3), las cifras anuales (Tareas 6 a 9) y el cambio del BCE (Tarea 5) dan la capitalización bursátil, los cuatro valores de empresa (EV) y los rendimientos del FCF normalizado, y el comando `valor metrics` las sirve junto con todas las series anuales. Los datos de mercado llevan la marca Q, y todo lo que depende de ellos la hereda.

Reglas de la spec que se prueban aquí: **EV ajustado** = capitalización + deuda financiera + minoritarios − caja − inversiones muy líquidas; variantes con arrendamientos y con déficit de pensiones menos asociadas; **EV conservador** = capitalización + pasivo exigible total + minoritarios − caja − muy líquidas; la fecha del balance y su desfase en meses desde la fecha de la cotización van junto a cada EV; **rendimiento del FCF** = FCF normalizado / EV ajustado (titular) y, en pareja consistente, FCF normalizado antes de arrendamientos / (EV + arrendamientos), más el del EV conservador sobre el FCF antes de arrendamientos; PER «sobre BPA del ejercicio», EV/EBIT y precio/valor contable; recuento de acciones de más de 6 meses, con aviso; recuento desconocido o con clases sin resolver, capitalización `null`.

Decisiones fuera de la spec (anotadas en el plan):

1. **Capital temporal (*mezzanine*).** Se trata como los minoritarios: suma al EV ajustado y al conservador, y al capital invertido del ROIC (Tarea 7). Es capital aportado que se liquida en efectivo o acciones y no es patrimonio, así que dejarlo fuera abarataría la empresa. No afecta a P/B ni a ROE (usan el patrimonio atribuible).
2. **EV conservador y fondos de clientes.** Al pasivo exigible total se le **quitan** las obligaciones por fondos de clientes (línea `client_funds_obligations`, si está etiquetada), porque el activo que las respalda tampoco se resta del EV; la spec dice que esas obligaciones no son deuda financiera y que no se restan en ningún EV. La nota `client_funds_obligations_excluded` no hace falta: la línea aparece entre las entradas.
3. **El EV usa el último balance anual**, no el intermedio. El balance del 10-Q se muestra en `valor latest` (Tarea 12).
4. **El PER se niega** (`missing`, `per_share_refused:<motivo>`) si `share_count_check` no es `ok`: es la comprobación del Plan 1, que compara el recuento de acciones de la portada más reciente con las del último informe anual y salta con un cociente de 1,4 o más, y el BPA del informe no recoge un split posterior al ejercicio. **Límite declarado:** es la única defensa; un split posterior al último documento presentado, o uno de cociente menor que 1,4 (un 5 por 4), no se ve, y el PER saldría mal sin avisar. La versión anterior de este plan añadía el historial de splits de Alpha Vantage (`SPLITS`); se quitó en la Task 4B (decisión f): su serie diaria sin ajustar no trae coeficientes, el endpoint ajustado se cree de pago y la segunda petición gastaba cuota. El valor contable por acción no se calcula; precio/valor contable es capitalización / patrimonio atribuible, que no mezcla cifras por acción.
5. **Cotización en otra divisa** que la de las cuentas: se convierte con el cambio de cierre del BCE de la fecha del precio (a través del euro); sin cambio válido, el precio es `missing` con el motivo del cambio.
6. **Medias de ratios.** ROCE y ROIC «promedio» (resumen) son la media de los años con significado: se dejan fuera los años `not_meaningful` (un ROIC sin sentido por pérdidas), se anotan en `years_left_out` y la cifra lleva J; un hueco real (`missing`) sí la anula, y hacen falta al menos 3 años.
7. **Tasa de coste de capital** 8 %: constante `COST_OF_CAPITAL`, cambiable con `--cost-of-capital`; no se toca `config.py`.

**Files:**
- Create: `src/valor/metrics/market.py`, `tests/test_market.py`
- Modify: `src/valor/calc.py` (`Grid.period_end`), `src/valor/metrics/windows.py` (`mean_meaningful`), `tests/test_windows.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Company`, `QuoteRow` (`store.py`, Task 4A); `FxBook`, `convert` (`fx.py`); `company.detail` con `cover_count`, `share_count_check`, `basis_events` (Tarea 3); `metrics/blocks.py`, `metrics/windows.py`.
- Produces: `Grid.period_end(year)`; `mean_meaningful(name, series)`; en `metrics/market.py`: `Market(price, shares, cap, guard, price_date)`, `build_market(company, quote, fx, today)`, `per_share_guard(company)`, `adjusted_ev`, `ev_with_leases`, `ev_pension_associates`, `conservative_ev` (`(g, y, market) -> Val` con `detail.balance_sheet_date` y `detail.lag_months`), `fcf_yield(name, normalised, ev)`, `per`, `ev_ebit`, `price_book`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_market.py`:

```python
from datetime import date
from decimal import Decimal

from metric_support import grid, q

from valor.calc import Val
from valor.fx import FxBook
from valor.metrics.market import (
    adjusted_ev,
    build_market,
    conservative_ev,
    ev_ebit,
    ev_pension_associates,
    ev_with_leases,
    fcf_yield,
    per,
    price_book,
)
from valor.model import Flag, Status
from valor.store import Company, QuoteRow

D = Decimal
Y = [2022, 2023]
TODAY = date(2024, 4, 5)


def company(*, currency="USD", **detail):
    base = {"cover_count": {"status": "ok", "shares": "100", "as_of": "2023-12-15",
                            "filed": "2024-01-20", "accession": "A-24", "form": "10-K"},
            "share_count_check": "ok"}
    return Company("c", "Acme", currency=currency, detail={**base, **detail})


def quote(price="10", *, currency="USD", status="agreed", day="2024-03-31", **detail):
    return QuoteRow("c", "2024-04-01T10:00:00", status, None if price is None else D(price),
                    currency if price is not None else None, day if price is not None else None,
                    None, {"reason": None, **detail})


def lines(**extra):
    base = {"st_debt": [20, 20], "lt_debt": [80, 80], "cash": [50, 60],
            "liquid_investments": [20, 30], "minorities_bs": [5, 5], "temporary_equity": [20, 20],
            "lease_current": [5, 5], "lease_noncurrent": [15, 15], "pension_deficit": [7, 7],
            "associates_investments": [3, 3], "total_liabilities": [400, 400],
            "client_funds_obligations": [50, 50], "ebit": [90, 100], "equity_attrib": [180, 200],
            "eps_diluted": ["3.5", "4.0"]}
    return grid({**base, **extra}, years=Y)


def market(**kw):
    return build_market(kw.pop("company", company()), kw.pop("quote", quote()),
                        kw.pop("fx", FxBook({})), kw.pop("today", TODAY))


def test_the_price_is_the_stored_one_and_carries_the_market_mark():
    m = market()
    assert m.price.value == 10 and m.price.mark == "Q" and m.price_date == date(2024, 3, 31)
    assert m.price.detail["quote_status"] == "agreed"


def test_a_missing_or_unchecked_quote_gives_no_price_and_says_why():
    assert market(quote=None).price.reason == "quote_not_stored"
    disagree = quote(None, status="disagree", reason="price_mismatch:alphavantage=10,second=11")
    assert market(quote=disagree).price.reason == "quote_disagree:price_mismatch:alphavantage=10,second=11"
    assert market(quote=quote(None, status="single_source")).price.value is None
    why = "quote_disagree:price_mismatch:alphavantage=10,second=11"
    assert market(quote=disagree).cap.reason == f"missing_input:price({why})"


def test_a_price_given_by_hand_is_used_and_says_so():
    m = market(quote=quote(status="manual"))
    assert m.price.value == 10 and "price_given_by_hand" in m.price.notes
    assert "price_checked_against_alphavantage" not in m.price.notes
    check = {"checked_against": "alphavantage", "read_from": "Google Finance"}
    confirmed = market(quote=quote(status="manual", confirmation=check))
    assert "price_checked_against_alphavantage" in confirmed.price.notes
    assert confirmed.price.detail["read_from"] == "Google Finance"


def test_a_price_in_another_currency_is_converted_at_the_closing_rate_through_the_euro():
    book = FxBook({"USD": [(date(2024, 3, 29), D("1.25"))], "GBP": [(date(2024, 3, 29), D("0.80"))]})
    m = market(quote=quote("10", currency="GBP"), fx=book)
    assert m.price.value == D("15.625")  # 10 GBP / 0.80 x 1.25 USD per EUR
    assert any(n.startswith("converted_GBP_to_USD") for n in m.price.notes)
    nofx = market(quote=quote("10", currency="GBP"))
    assert nofx.price.value is None
    assert nofx.price.reason == "fx_unavailable:GBP@2024-03-31"


def test_the_market_cap_is_price_times_the_cover_share_count():
    m = market()
    assert m.cap.value == 1000 and m.cap.mark == "Q"
    assert m.shares.detail["as_of"] == "2023-12-15" and not m.shares.flags


def test_a_share_count_without_an_answer_or_with_unresolved_classes_gives_no_market_cap():
    nocover = market(company=company(cover_count={"status": "not_available"}))
    assert nocover.cap.reason == "missing_input:shares(cover_share_count_not_available)"
    classes = market(company=company(cover_count={"status": "unresolved_classes",
                                                   "values": ["1", "2"]}))
    assert classes.cap.reason == "missing_input:shares(unresolved_share_classes)"
    none = market(company=Company("c", "Acme", currency="USD", detail={}))
    assert none.cap.value is None


def test_a_share_count_older_than_six_months_is_flagged_as_an_estimate():
    old = {"status": "ok", "shares": "100", "as_of": "2023-01-15", "filed": "2023-02-01",
           "accession": "A-23", "form": "10-K"}
    m = market(company=company(cover_count=old))
    assert Flag.ESTIMATE in m.cap.flags and "stale_share_count" in m.cap.notes
    assert m.cap.value == 1000


def test_the_six_month_limit_is_183_days_before_the_price_date_and_not_one_day_less():
    # the price is of 2024-03-31: 183 days earlier is 2023-09-30 (still fresh), 184 is stale
    for as_of, stale in (("2023-09-30", False), ("2023-09-29", True)):
        m = market(company=company(cover_count={"status": "ok", "shares": "100", "as_of": as_of}))
        assert (Flag.ESTIMATE in m.cap.flags) is stale, as_of
        assert ("stale_share_count" in m.cap.notes) is stale, as_of


def test_per_share_ratios_are_refused_when_the_split_check_is_not_ok():
    assert market().guard is None
    for check in ("jump", "not_available", None):
        m = market(company=company(share_count_check=check))
        assert m.guard == f"share_count_check:{check or 'not_recorded'}"
    out = per(lines(), 2023, market(company=company(share_count_check="jump")))
    assert out.value is None and out.reason == "per_share_refused:share_count_check:jump"


def test_the_guard_is_the_share_count_check_alone_and_the_quote_has_no_say_in_it():
    for status in ("agreed", "manual", "single_source"):
        assert market(quote=quote(status=status)).guard is None
    assert market(quote=None).guard is None
    jump = market(company=company(share_count_check="jump"), quote=quote(status="manual"))
    assert jump.guard == "share_count_check:jump"  # a hand-given price does not lift it


def test_the_adjusted_ev_adds_debt_minorities_and_temporary_equity_and_takes_off_liquid_assets():
    g, m = lines(), market()
    ev = adjusted_ev(g, 2023, m)
    assert ev.value == 1035 and ev.mark == "Q"  # 1000 + 100 + 5 + 20 - 90
    assert ev.detail == {"balance_sheet_date": "2023-12-31", "lag_months": "3.0"}


def test_the_ev_variants_add_leases_or_pensions_less_associates():
    g, m = lines(), market()
    assert ev_with_leases(g, 2023, m).value == 1055
    assert ev_pension_associates(g, 2023, m).value == 1039  # + 7 - 3


def test_the_conservative_ev_takes_all_liabilities_except_the_client_fund_obligations():
    ev = conservative_ev(lines(), 2023, market())
    assert ev.value == 1285  # 1000 + (400 - 50) + 5 + 20 - 90
    assert conservative_ev(lines(client_funds_obligations=[None, None]), 2023,
                           market()).value == 1335


def test_the_ev_is_null_without_a_market_cap_and_names_what_is_missing():
    m = market(quote=None)
    assert adjusted_ev(lines(), 2023, m).reason == "missing_input:price(quote_not_stored)"


def test_the_fcf_yield_pairs_each_flow_with_its_ev():
    g, m = lines(), market()
    fcf = Val("fcf_last5", D(80), Status.OFFICIAL, flags=frozenset({Flag.ESTIMATE}),
              detail={"years_used": [2019, 2020, 2021, 2022, 2023]})
    before_leases = Val("fcf_before_leases_last5", D(90), Status.OFFICIAL)
    headline = fcf_yield("fcf_yield_adjusted_last5", fcf, adjusted_ev(g, 2023, m))
    assert q(headline) == D("0.077295") and headline.mark == "QE"  # 80 / 1035
    assert headline.detail["years_used"] == [2019, 2020, 2021, 2022, 2023]
    assert headline.detail["balance_sheet_date"] == "2023-12-31"
    pair = fcf_yield("y", before_leases, ev_with_leases(g, 2023, m))
    assert q(pair) == D("0.085308")  # 90 / 1055
    assert q(fcf_yield("y", before_leases, conservative_ev(g, 2023, m))) == D("0.070039")


def test_a_non_positive_ev_makes_the_yield_not_meaningful():
    rich = lines(cash=[50, 5000])
    out = fcf_yield("y", Val("f", D(80), Status.OFFICIAL), adjusted_ev(rich, 2023, market()))
    assert out.status == Status.NOT_MEANINGFUL and out.reason == "denominator<=0:adjusted_ev"


def test_the_current_price_ratios():
    g, m = lines(), market()
    p = per(g, 2023, m)
    assert p.value == D("2.5") and p.mark == "Q" and "eps_diluted@2023" in p.inputs  # 10 / 4.0
    assert ev_ebit(g, 2023, adjusted_ev(g, 2023, m)).value == D("10.35")
    assert price_book(g, 2023, m).value == D("5")  # 1000 / 200
    loss = per(lines(eps_diluted=["3.5", "-1"]), 2023, m)
    assert (loss.value, loss.status) == (None, Status.NOT_MEANINGFUL)
    assert loss.reason == "denominator<=0:eps_diluted"


def test_the_grid_knows_the_period_end_of_each_fiscal_year():
    g = lines()
    assert g.period_end(2023) == "2023-12-31" and g.period_end(2030) is None
```

En `tests/test_windows.py`, sustituye:

```python
from valor.metrics.windows import WINDOW_MIN, mean_over, normalised
```

por:

```python
from valor.metrics.windows import WINDOW_MIN, mean_meaningful, mean_over, normalised
```

En `tests/test_windows.py`, añade al final:

```python


def test_a_mean_of_a_ratio_leaves_out_the_years_in_which_it_means_nothing_and_says_so():
    nm = Val("roic@2021", None, Status.NOT_MEANINGFUL, "input_not_meaningful:tax_rate@2021(x)")
    pairs = [(2019, Val("roic@2019", D("0.10"), Status.OFFICIAL)),
             (2020, Val("roic@2020", D("0.20"), Status.OFFICIAL)), (2021, nm),
             (2022, Val("roic@2022", D("0.30"), Status.OFFICIAL))]
    out = mean_meaningful("roic_avg", pairs)
    assert out.value == D("0.2") and Flag.JUDGEMENT in out.flags
    assert out.detail == {"years_used": [2019, 2020, 2022], "years_left_out": [2021]}
    assert out.notes == ("left_out:2021",)


def test_a_mean_of_a_ratio_is_still_voided_by_a_real_gap_and_needs_three_years():
    ok = [(y, Val(f"r@{y}", D(y - 2018), Status.OFFICIAL)) for y in (2019, 2020, 2021)]
    clean = mean_meaningful("r", ok)
    assert clean.value == 2 and not clean.flags and clean.detail["years_left_out"] == []
    gap = [*ok[:2], (2021, missing("r@2021", "missing_input:ebit@2021(not_tagged)"))]
    assert mean_meaningful("r", gap).reason == "missing_input:ebit@2021(not_tagged)"
    assert mean_meaningful("r", ok[:2]).reason == "insufficient_history:needs_3_meaningful_years"
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_market.py tests/test_windows.py -q -x
```

Esperado: error de recolección con `ModuleNotFoundError: No module named 'valor.metrics.market'`.

- [ ] **Step 3: Implementar**

En `src/valor/calc.py`, sustituye:

```python
        self.first_year: int | None = self.years[0] if self.years else None
        self.events = [dict(e) for e in basis_events]
```

por:

```python
        self.first_year: int | None = self.years[0] if self.years else None
        self.events = [dict(e) for e in basis_events]
        self._ends: dict[int, str] = {}
        for f in annual:  # a year displaced by a label collision has no figure, hence no date
            if f.reason != NO_FILING_FOR_YEAR:
                self._ends[f.fiscal_year] = max(self._ends.get(f.fiscal_year, f.period_end),
                                                f.period_end)
```

En `src/valor/calc.py`, sustituye:

```python
    def tagged(self, line: str, year: int) -> bool:
```

por:

```python
    def period_end(self, year: int) -> str | None:
        """The balance sheet date of a fiscal year, as the filer's own label gives it."""
        return self._ends.get(year)

    def tagged(self, line: str, year: int) -> bool:
```

En `src/valor/metrics/windows.py`, sustituye:

```python
from valor.model import INSUFFICIENT_HISTORY, NO_FILING_FOR_YEAR, Flag
```

por:

```python
from valor.model import INSUFFICIENT_HISTORY, NO_FILING_FOR_YEAR, Flag, Status
```

En `src/valor/metrics/windows.py`, sustituye:

```python
def normalised(name: str, per_year: Mapping[int, Val], *, judgement: int | None = None
```

por:

```python
def mean_meaningful(name: str, series: Sequence[tuple[int, Val]]) -> Val:
    """Mean of a ratio over the years in which it means something. A year that is
    ``not_meaningful`` (a ROIC in a loss year) is left out, listed, and the figure gets J; a real
    gap still voids it, and at least three years are needed."""
    used = trim_history(series)
    kept = [(y, v) for y, v in used if v.status != Status.NOT_MEANINGFUL]
    left_out = [y for y, v in used if v.status == Status.NOT_MEANINGFUL]
    gap = next((v for _, v in kept if v.value is None), None)
    if gap is None and len(kept) < 3:
        return missing(name, f"{INSUFFICIENT_HISTORY}:needs_3_meaningful_years")
    result = calc(name, lambda *values: sum(values, Decimal(0)) / len(values),
                  *(v for _, v in kept), flags=[Flag.JUDGEMENT] if left_out else (),
                  notes=[f"left_out:{y}" for y in left_out])
    return replace(result, detail={"years_used": [y for y, _ in kept], "years_left_out": left_out})


def normalised(name: str, per_year: Mapping[int, Val], *, judgement: int | None = None
```

Fichero `src/valor/metrics/market.py`:

```python
"""The price, the share count and what depends on them: market cap, EV, yields, current ratios.

Everything built from the stored quote carries the market flag (mark Q). A figure that cannot be
computed says why: no stored quote, two sources that disagreed, a share count that is not known,
or a share count that jumped (a split) and so makes the filing's per-share figures incomparable with
today's price.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from valor.calc import MARKET, Grid, Val, calc, div, missing
from valor.fx import FxBook, convert
from valor.metrics.blocks import financial_debt, leases, liquid
from valor.model import Flag, Status
from valor.store import Company, QuoteRow

STALE_SHARE_DAYS = 183  # six months
MONTH_DAYS = Decimal("30.4375")


@dataclass(frozen=True)
class Market:
    price: Val  # per ordinary share, in the reporting currency
    shares: Val
    cap: Val
    guard: str | None  # why a per-share figure must not be set against the price
    price_date: date | None


def _price(company: Company, quote: QuoteRow | None, fx: FxBook) -> Val:
    if quote is None:
        return missing("price", "quote_not_stored")
    if quote.price is None:
        why = quote.detail.get("reason")
        return missing("price", f"quote_{quote.status}" + (f":{why}" if why else ""))
    if company.currency is None or quote.currency is None or quote.price_date is None:
        return missing("price", "reporting_currency_unknown")
    when, price, notes = date.fromisoformat(quote.price_date), quote.price, []
    if quote.currency != company.currency:
        source, target = fx.closing(quote.currency, when), fx.closing(company.currency, when)
        converted = convert(price, source, target)
        if converted is None:
            return missing("price", source.reason or target.reason or "fx_unavailable")
        price = converted
        notes.append(f"converted_{quote.currency}_to_{company.currency}:"
                     f"{source.basis}|{target.basis}")
    detail = {"price_date": quote.price_date, "currency": company.currency,
              "quote_status": quote.status}
    if quote.status == "manual":
        notes.append("price_given_by_hand")
        check = quote.detail.get("confirmation") or {}
        if check.get("checked_against") == "alphavantage":  # read elsewhere and compared
            notes.append("price_checked_against_alphavantage")
            detail["read_from"] = check.get("read_from")
    return Val("price", price, Status.OFFICIAL, flags=frozenset({MARKET}), notes=tuple(notes),
               inputs=("quote_price",), detail=detail)


def _shares(company: Company, reference: date) -> Val:
    cover = (company.detail or {}).get("cover_count") or {"status": "not_available"}
    if cover.get("status") == "unresolved_classes":
        return missing("shares", "unresolved_share_classes")
    if cover.get("status") != "ok":
        return missing("shares", "cover_share_count_not_available")
    detail = {k: cover[k] for k in ("as_of", "filed", "accession", "form") if k in cover}
    stale = (reference - date.fromisoformat(cover["as_of"])).days > STALE_SHARE_DAYS
    return Val("shares", Decimal(cover["shares"]), Status.OFFICIAL,
               flags=frozenset({Flag.ESTIMATE}) if stale else frozenset(),
               notes=("stale_share_count",) if stale else (), inputs=("cover_shares",),
               detail=detail)


def per_share_guard(company: Company) -> str | None:
    """Why the per-share figures of the filings must not be mixed with the price, or None. The only
    defence is Plan 1's share-count check (a jump of 1.4 or more between the latest cover and the
    last annual report): a split after the latest filed document, or a ratio under 1.4, is not seen."""
    check = (company.detail or {}).get("share_count_check")
    if check != "ok":
        return f"share_count_check:{check or 'not_recorded'}"
    return None


def build_market(company: Company, quote: QuoteRow | None, fx: FxBook, today: date) -> Market:
    price = _price(company, quote, fx)
    when = date.fromisoformat(quote.price_date) if quote and quote.price_date else None
    shares = _shares(company, when or today)
    cap = calc("market_cap", lambda p, s: p * s, price, shares)
    return Market(price, shares, cap, per_share_guard(company), when)


def _dated(ev: Val, g: Grid, y: int, when: date | None) -> Val:
    end = g.period_end(y)
    detail: dict[str, str | None] = {"balance_sheet_date": end}
    if end and when:
        months = (when - date.fromisoformat(end)).days / MONTH_DAYS
        detail["lag_months"] = format(months.quantize(Decimal("0.1")), "f")
    return replace(ev, detail=detail)


def adjusted_ev(g: Grid, y: int, m: Market) -> Val:
    """Market cap + financial debt + minorities + temporary equity - cash - liquid investments."""
    ev = calc(f"adjusted_ev@{y}", lambda cap, debt, mi, temp, cash: cap + debt + mi + temp - cash,
              m.cap, financial_debt(g, y), g.opt("minorities_bs", y), g.opt("temporary_equity", y),
              liquid(g, y))
    return _dated(ev, g, y, m.price_date)


def ev_with_leases(g: Grid, y: int, m: Market) -> Val:
    ev = calc(f"ev_with_leases@{y}", lambda base, lease: base + lease, adjusted_ev(g, y, m),
              leases(g, y))
    return _dated(ev, g, y, m.price_date)


def ev_pension_associates(g: Grid, y: int, m: Market) -> Val:
    ev = calc(f"ev_pension_associates@{y}", lambda base, pension, assoc: base + pension - assoc,
              adjusted_ev(g, y, m), g.opt("pension_deficit", y), g.opt("associates_investments", y))
    return _dated(ev, g, y, m.price_date)


def conservative_ev(g: Grid, y: int, m: Market) -> Val:
    """Every liability counts as debt, except the obligations for client funds (the funds that
    back them are not credited either); minorities and temporary equity are added."""
    ev = calc(f"conservative_ev@{y}",
              lambda cap, liabilities, clients, mi, temp, cash: (
                  cap + liabilities - clients + mi + temp - cash),
              m.cap, g.v("total_liabilities", y), g.opt("client_funds_obligations", y),
              g.opt("minorities_bs", y), g.opt("temporary_equity", y), liquid(g, y))
    return _dated(ev, g, y, m.price_date)


def fcf_yield(name: str, normalised: Val, ev: Val) -> Val:
    out = calc(name, lambda flow, value: div(flow, value, ev.name.split("@")[0]), normalised, ev)
    return replace(out, detail={**normalised.detail, **ev.detail})


def per(g: Grid, y: int, m: Market) -> Val:
    """Price over the diluted EPS of fiscal year ``y``; refused when a split may separate them."""
    if m.guard:
        return missing(f"per@{y}", f"per_share_refused:{m.guard}")
    return calc(f"per@{y}", lambda price, eps: div(price, eps, "eps_diluted"), m.price,
                g.v("eps_diluted", y))


def ev_ebit(g: Grid, y: int, ev: Val) -> Val:
    return calc(f"ev_ebit@{y}", lambda value, ebit: div(value, ebit, "ebit"), ev, g.v("ebit", y))


def price_book(g: Grid, y: int, m: Market) -> Val:
    return calc(f"price_book@{y}", lambda cap, equity: div(cap, equity, "equity_attrib"), m.cap,
                g.v("equity_attrib", y))
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1459 passed` y `All checks passed!`.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 10
file = "src/valor/metrics/market.py"
old = 'lambda cap, debt, mi, temp, cash: cap + debt + mi + temp - cash,'
new = 'lambda cap, debt, mi, temp, cash: cap + debt + mi - cash,'
tests = ["tests/test_market.py"]
note = "the temporary equity is left out of the adjusted EV"

[[mutation]]
task = 10
file = "src/valor/metrics/market.py"
old = 'cap + liabilities - clients + mi + temp - cash),'
new = 'cap + liabilities + mi + temp - cash),'
tests = ["tests/test_market.py"]
note = "the conservative EV counts the client fund obligations as debt"

[[mutation]]
task = 10
file = "src/valor/metrics/market.py"
old = 'lambda base, pension, assoc: base + pension - assoc,'
new = 'lambda base, pension, assoc: base + pension + assoc,'
tests = ["tests/test_market.py"]
note = "the associates are added to the EV instead of subtracted"

[[mutation]]
task = 10
file = "src/valor/metrics/market.py"
old = '    if check != "ok":'
new = '    if check not in ("ok", "not_available"):'
tests = ["tests/test_market.py"]
note = "an unknown share-count check lets the per-share ratios through"

[[mutation]]
task = 10
file = "src/valor/metrics/market.py"
old = 'STALE_SHARE_DAYS = 183'
new = 'STALE_SHARE_DAYS = 3000'
tests = ["tests/test_market.py"]
note = "an old share count is not flagged"

[[mutation]]
task = 10
file = "src/valor/metrics/market.py"
old = '.days > STALE_SHARE_DAYS'
new = '.days >= STALE_SHARE_DAYS'
tests = ["tests/test_market.py"]
note = "a share count of exactly 183 days is already stale"

[[mutation]]
task = 10
file = "src/valor/metrics/market.py"
old = 'converted = convert(price, source, target)'
new = 'converted = convert(price, target, source)'
tests = ["tests/test_market.py"]
note = "the price is converted with the two rates the wrong way round"

[[mutation]]
task = 10
file = "src/valor/metrics/market.py"
old = 'if quote.status == "manual":'
new = 'if False:'
tests = ["tests/test_market.py"]
note = "a hand-given price is not labelled"

[[mutation]]
task = 10
file = "src/valor/metrics/windows.py"
old = '    kept = [(y, v) for y, v in used if v.status != Status.NOT_MEANINGFUL]'
new = '    kept = list(used)'
tests = ["tests/test_windows.py"]
note = "a year that means nothing voids the average of a ratio"

[[mutation]]
task = 10
file = "src/valor/metrics/windows.py"
old = 'if gap is None and len(kept) < 3:'
new = 'if gap is None and len(kept) < 1:'
tests = ["tests/test_windows.py"]
note = "an average of a ratio is given from fewer than three years"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 10
```

Esperado: diez líneas `KILLED   task 10: …` (la primera, `KILLED   task 10: the temporary equity is left out of the adjusted EV`) y ninguna que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add src/valor/metrics src/valor/calc.py tests/test_market.py tests/test_windows.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: market cap, enterprise values and the guard on per-share ratios"
```

---

### Task 10B: Todas las métricas de una empresa (`analysis.py`) y `valor metrics`

Segunda mitad de la tarea 10. Con el módulo de mercado de la 10A, `analyse` junta todas las series anuales de las Tareas 6 a 9 con la capitalización, los cuatro valores de empresa y los rendimientos del FCF normalizado, y `valor metrics` las sirve **solo leyendo el almacén**: las cifras guardadas y la última fila de `quote` (la que dejó `valor quote`, también si falló). Los datos de mercado llevan la marca Q, y todo lo que depende de ellos la hereda. Las decisiones de la tarea (capital temporal, EV conservador, medias de ratios, coste de capital) están en la 10A.

**Files:**
- Create: `src/valor/analysis.py`, `tests/test_analysis.py`, `tests/test_metrics_cli.py`
- Modify: `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: todo `metrics/*` y `metrics/market.py` (10A); `Company`, `QuoteRow` (`store.py`); `FxBook` (`fx.py`); `market.now` (Task 4B).
- Produces: en `analysis.py`: `analyse(company, facts, quote, fx, *, years=10, today, fcf_window=None, lynch=None, cost_of_capital=COST_OF_CAPITAL) -> dict`, `AnalysisError(code, message)`; `valor metrics <company> [--years N] [--fcf-window N --lynch <categoría>] [--cost-of-capital X]`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_analysis.py`:

```python
from datetime import date
from decimal import Decimal

import pytest
from metric_support import facts_of

from valor.analysis import COST_OF_CAPITAL, AnalysisError, analyse
from valor.fx import FxBook
from valor.store import Company, QuoteRow

D = Decimal
YEARS = list(range(2012, 2024))


def growing(base, ratio="1.1"):
    return [str(Decimal(base) * Decimal(ratio) ** k) for k in range(len(YEARS))]


def company():
    return Company("c", "Synth", ticker="SYN", currency="USD", fetched_on="2026-10-21",
                   detail={"cover_count": {"status": "ok", "shares": "100", "as_of": "2023-12-15"},
                           "share_count_check": "ok", "last_annual": {"filed": "2024-02-15"}})


def facts():
    revenue = growing(100)
    return facts_of({
        "revenue": revenue, "ebit": [str(Decimal(r) * D("0.2")) for r in revenue],
        "eps_diluted": growing(1), "cfo": [str(Decimal(r) * D("0.3")) for r in revenue],
        "capex_ppe": [-10] * 12, "ppe_net": [str(Decimal(r) * D("0.5")) for r in revenue],
        "dep_ppe": [8] * 12, "total_assets": growing(500), "total_current_liabilities": [100] * 12,
        "equity_attrib": growing(300), "net_profit_attrib": growing(15),
        "income_tax": growing(5), "pretax_profit": growing(20), "total_equity": growing(300),
        "st_debt": [10] * 12, "lt_debt": [90] * 12, "cash": [50] * 12,
    }, years=YEARS)


def quote(price="10"):
    return QuoteRow("c", "2024-04-01T10:00:00", "agreed", D(price), "USD", "2024-03-31", None,
                    {"reason": None})


def run(**kw):
    kw.setdefault("today", date(2024, 4, 5))
    return analyse(company(), facts(), kw.pop("quote", quote()), FxBook({}), **kw)


def test_the_answer_covers_the_requested_years_and_every_group_of_metrics():
    out = run(years=5)
    assert out["fiscal_years"] == [2019, 2020, 2021, 2022, 2023]
    assert set(out["series"]) == {"returns", "cash", "solidity", "growth", "per_share"}
    assert set(out["series"]["growth"]["revenue_yoy"]) == {"2019", "2020", "2021", "2022", "2023"}
    assert out["latest_balance"] == {"fiscal_year": 2023, "period_end": "2023-12-31"}
    assert out["cost_of_capital"] == "0.08" and COST_OF_CAPITAL == D("0.08")


def test_growth_series_are_computed_year_by_year_from_the_stored_figures():
    growth = run(years=12)["series"]["growth"]
    assert q_of(growth["revenue_yoy"]["2023"]) == D("0.100000")
    assert q_of(growth["revenue_cagr3"]["2023"]) == D("0.100000")
    assert q_of(growth["revenue_cagr10"]["2023"]) == D("0.100000")
    assert growth["revenue_cagr10"]["2012"]["value"] is None
    assert growth["revenue_cagr10"]["2012"]["reason"] == "insufficient_history:revenue@2002"


def q_of(cell):
    return Decimal(cell["value"]).quantize(Decimal("0.000001"))


def test_the_normalised_fcf_gives_the_last_five_and_the_full_period_with_their_years():
    norm = run()["normalised_fcf"]
    assert norm["fcf"]["last5"]["detail"]["years_used"] == [2019, 2020, 2021, 2022, 2023]
    assert len(norm["fcf"]["full"]["detail"]["years_used"]) == 10
    assert norm["fcf"]["last5"]["mark"] == "✓E"
    assert norm["judgement"] is None
    assert "last5" in norm["fcf_before_leases"]


def test_a_judgement_window_needs_a_lynch_category_and_between_seven_years_and_all_of_them():
    out = run(fcf_window=8, lynch="cyclical")
    judged = out["normalised_fcf"]["fcf"]["judgement"]
    assert len(judged["detail"]["years_used"]) == 8 and judged["mark"] == "✓EJ"
    assert out["normalised_fcf"]["judgement"] == {"window": 8, "lynch": "cyclical"}
    for kw, message in (({"fcf_window": 8}, "needs --lynch"),
                        ({"lynch": "cyclical"}, "needs --fcf-window"),
                        ({"fcf_window": 5, "lynch": "cyclical"}, "between 7 and 10"),
                        ({"fcf_window": 11, "lynch": "cyclical"}, "between 7 and 10")):
        with pytest.raises(AnalysisError, match=message) as err:
            run(**kw)
        assert err.value.code == "usage"


def test_the_market_block_has_the_price_the_cap_the_evs_the_yields_and_the_ratios():
    market = run()["market"]
    assert market["quote"]["status"] == "agreed" and market["price"]["mark"] == "Q"
    assert market["market_cap"]["value"] == D("1000")
    assert set(market["ev"]) == {"adjusted", "with_leases", "pension_associates", "conservative"}
    assert market["ev"]["adjusted"]["value"] == D("1050")  # 1000 + 100 - 50
    assert set(market["yields"]) >= {"fcf_yield_adjusted_last5", "fcf_yield_adjusted_full",
                                     "fcf_yield_adjusted_with_leases_last5",
                                     "fcf_yield_conservative_last5"}
    assert market["ratios"]["per"]["value"] is not None and market["ratios"]["per"]["mark"] == "Q"
    assert market["per_share_guard"] is None


def test_without_a_stored_quote_the_market_block_is_all_nulls_with_the_reason():
    market = run(quote=None)["market"]
    assert market["quote"] is None
    assert market["price"]["reason"] == "quote_not_stored" and market["market_cap"]["value"] is None
    assert market["yields"]["fcf_yield_adjusted_last5"]["value"] is None


def test_the_averages_of_roce_and_roic_leave_out_years_that_mean_nothing():
    avg = run()["averages"]
    assert set(avg["roce"]) == {"last5", "full"} and set(avg["roic"]) == {"last5", "full"}
    assert avg["roic"]["full"]["value"] is not None


def test_the_last_five_years_average_uses_exactly_the_last_five_years():
    avg = run()["averages"]
    for name in ("roce", "roic"):
        assert avg[name]["last5"]["detail"]["years_used"] == [2019, 2020, 2021, 2022, 2023]
        assert len(avg[name]["full"]["detail"]["years_used"]) > 5


def test_the_leases_and_conservative_yields_use_the_fcf_before_leases_and_the_plain_one_the_fcf():
    extra = facts_of({"lease_principal_paid": [-5] * 12, "total_liabilities": [300] * 12,
                      "lease_current": [2] * 12, "lease_noncurrent": [8] * 12}, years=YEARS)
    out = analyse(company(), facts() + extra, quote(), FxBook({}), today=date(2024, 4, 5))
    norm, market = out["normalised_fcf"], out["market"]
    plain = D(norm["fcf"]["last5"]["value"])
    before = D(norm["fcf_before_leases"]["last5"]["value"])
    assert abs(before - plain - 5) < D("1e-9")  # the lease principal is the only difference
    for key, flow, ev in (("fcf_yield_adjusted_last5", plain, "adjusted"),
                          ("fcf_yield_adjusted_with_leases_last5", before, "with_leases"),
                          ("fcf_yield_conservative_last5", before, "conservative")):
        got = market["yields"][key]
        assert got["value"] is not None, key
        assert abs(D(got["value"]) - flow / D(market["ev"][ev]["value"])) < D("1e-9"), key


def test_counts_and_stability_are_given_for_the_shown_years():
    out = run()
    assert out["counts"]["falling_revenue_years"]["value"] == D("0")
    assert set(out["stability"]) == {"revenue_growth", "ebit_margin", "roic"}
    assert out["stability"]["ebit_margin"]["stdev"]["value"] is not None
```

Fichero `tests/test_metrics_cli.py`:

```python
import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest

import valor.quote as market
from valor.cli import main

from factories import seed_acme


@pytest.fixture
def env(tmp_path):
    seed_acme(tmp_path / "data" / "cache")
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    ticks = iter(range(1, 100))
    monkeypatch.setattr(market, "now",
                        lambda: datetime(2026, 10, 21, 10, 0, next(ticks), tzinfo=UTC))


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def test_metrics_needs_a_fetched_company(capsys, env):
    code, out = run(capsys, env, "metrics", "ACME")
    assert code == 1 and out["error"] == "not_fetched"


def test_metrics_reads_the_stored_facts_and_the_stored_quote_without_the_network(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    run(capsys, env, "quote", "ACME", "--price", "10", "--date", "2026-10-20", "--currency", "USD",
        "--source", "Google Finance")
    code, out = run(capsys, env, "metrics", "ACME", "--years", "2")
    assert code == 0 and out["fiscal_years"] == [2020, 2021]
    yoy = out["series"]["growth"]["revenue_yoy"]["2021"]
    assert Decimal(yoy["value"]).quantize(Decimal("0.000001")) == Decimal("0.090909")  # 120 / 110
    assert yoy["mark"] == "✓" and yoy["inputs"] == ["revenue@2020", "revenue@2021"]
    assert out["market"]["price"]["mark"] == "Q"
    cap = out["market"]["market_cap"]  # the synthetic company has no cover share count
    assert cap["value"] is None and cap["reason"] == "missing_input:shares(cover_share_count_not_available)"
    assert out["series"]["returns"]["roe"]["2021"]["reason"].startswith("missing_input:")


def test_metrics_takes_the_bounds_of_years_that_the_plan_1_fixed(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    for years in ("0", "-1", "101"):  # `[-0:]` would be every year and `[1:]` would drop one
        code, out = run(capsys, env, "metrics", "ACME", "--years", years)
        assert code == 1 and out["error"] == "usage" and "from 1 to 100" in out["message"]


def test_the_judgement_window_options_are_checked(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "metrics", "ACME", "--fcf-window", "8")
    assert code == 1 and out["error"] == "usage" and "--lynch" in out["message"]
    code, out = run(capsys, env, "metrics", "ACME", "--fcf-window", "7", "--lynch", "cyclical")
    assert code == 1 and out["error"] == "usage" and "between 7 and 3" in out["message"]


def test_the_cost_of_capital_is_stated_and_can_be_changed(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, out = run(capsys, env, "metrics", "ACME")
    assert out["cost_of_capital"] == "0.08"
    _, out = run(capsys, env, "metrics", "ACME", "--cost-of-capital", "0.09")
    assert out["cost_of_capital"] == "0.09"
    code, out = run(capsys, env, "metrics", "ACME", "--cost-of-capital", "eight")
    assert code == 1 and out["error"] == "usage"
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_analysis.py tests/test_metrics_cli.py -q -x
```

Esperado: error de recolección con `ModuleNotFoundError: No module named 'valor.analysis'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/analysis.py`:

```python
"""The answer of ``valor metrics``: every yearly series, the windows and the market block.

Pure: it takes the stored company, its annual facts, the latest stored quote and the stored
exchange rates, and returns a JSON-ready dict of ``Val`` records. It never touches the network.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from functools import partial
from typing import Any

from valor.calc import Grid, Val
from valor.fx import FxBook
from valor.metrics import blocks, capex, growth, ratios, returns
from valor.metrics import market as mk
from valor.metrics.windows import WINDOW_MIN, mean_meaningful, normalised
from valor.model import Fact
from valor.store import Company, QuoteRow

COST_OF_CAPITAL = Decimal("0.08")  # the fixed rate of the moat evidence; --cost-of-capital changes it
Yearly = Callable[[Grid, int], Val]


class AnalysisError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _line(name: str) -> Yearly:
    return lambda g, y: g.v(name, y)


GROWTH_SERIES: dict[str, growth.Series] = {
    "revenue": growth.revenue, "ebit": growth.ebit, "eps_diluted": growth.eps_diluted,
    "fcf": capex.fcf}

YEARLY: dict[str, dict[str, Yearly]] = {
    "returns": {
        "roe": returns.roe, "roce": returns.roce, "roic": returns.roic,
        "roic_with_leases": partial(returns.roic, with_leases=True),
        "tax_rate": returns.tax_rate, "gross_margin": returns.gross_margin,
        "ebit_margin": returns.ebit_margin, "net_margin": returns.net_margin},
    "cash": {
        "capex": capex.total_capex, "growth_capex": capex.growth_capex,
        "maintenance_capex": capex.maintenance_capex, "fcf": capex.fcf,
        "fcf_before_leases": capex.fcf_before_leases, "fcf_simple": capex.fcf_simple,
        "fcf_minus_sbc": capex.fcf_minus_sbc, "cash_conversion": ratios.cash_conversion,
        "accruals": ratios.accruals, "capex_revenue": ratios.capex_revenue,
        "sbc_revenue": ratios.sbc_revenue},
    "solidity": {
        "financial_debt": blocks.financial_debt, "liquid": blocks.liquid,
        "net_debt": blocks.net_debt,
        "net_debt_with_noncurrent_securities": blocks.net_debt_with_noncurrent_securities,
        "leases": blocks.leases, "net_debt_ebit": ratios.net_debt_ebit,
        "net_debt_leases_ebit": ratios.net_debt_leases_ebit,
        "ebit_without_leases": ratios.ebit_without_leases,
        "net_debt_ebit_ex_leases": ratios.net_debt_ebit_ex_leases,
        "interest_cover": ratios.interest_cover, "current_ratio": ratios.current_ratio,
        "goodwill_equity": ratios.goodwill_equity, "goodwill_assets": ratios.goodwill_assets,
        "client_float": ratios.client_float},
    "growth": {
        **{f"{name}_yoy": partial(growth.yoy, series=series, name=name)
           for name, series in GROWTH_SERIES.items()},
        **{f"{name}_cagr{n}": partial(growth.cagr, years=n, series=series, name=name)
           for name, series in GROWTH_SERIES.items() for n in (3, 5, 10)}},
    "per_share": {
        "eps_diluted": growth.eps_diluted, "shares_diluted": growth.shares_diluted,
        "shares_change": partial(growth.yoy, series=growth.shares_diluted, name="shares"),
        "dps": _line("dps"), "payout": ratios.payout, "dps_over_eps": ratios.dps_over_eps},
}


def _d(val: Val) -> dict[str, Any]:
    return val.as_dict()


def _quote_block(quote: QuoteRow | None) -> dict[str, Any] | None:
    if quote is None:
        return None
    return {"status": quote.status, "price": quote.price, "currency": quote.currency,
            "price_date": quote.price_date, "fetched_at": quote.fetched_at,
            "adr_ratio": quote.adr_ratio, "reason": quote.detail.get("reason"),
            "errors": quote.detail.get("errors") or {}, "sources": quote.detail.get("sources") or {}}


def analyse(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxBook, *,
            years: int = 10, today: date, fcf_window: int | None = None,
            lynch: str | None = None, cost_of_capital: Decimal = COST_OF_CAPITAL) -> dict[str, Any]:
    g = Grid(facts, (company.detail or {}).get("basis_events", ()))
    shown = g.years[-years:]
    if not shown:
        raise AnalysisError("no_data", f"{company.name} has no annual figures stored")
    if (fcf_window is None) != (lynch is None):
        raise AnalysisError("usage", "--fcf-window needs --lynch, and --lynch needs --fcf-window: "
                            "a window chosen by judgement is justified by the Lynch category")
    last = shown[-1]

    series = {group: {name: {str(y): _d(fn(g, y)) for y in shown} for name, fn in metrics.items()}
              for group, metrics in YEARLY.items()}

    def per_year(fn: Yearly) -> dict[int, Val]:
        return {y: fn(g, y) for y in shown}

    try:
        norm = {"fcf": normalised("fcf", per_year(capex.fcf), judgement=fcf_window),
                "fcf_before_leases": normalised("fcf_before_leases",
                                                per_year(capex.fcf_before_leases),
                                                judgement=fcf_window)}
    except ValueError as exc:
        raise AnalysisError("usage", str(exc)) from exc
    averages = {}
    for name, fn in (("roce", returns.roce), ("roic", returns.roic)):
        pairs = sorted(per_year(fn).items())
        averages[name] = {
            "last5": _d(mean_meaningful(f"{name}_avg_last5", pairs[-5:])),
            "full": _d(mean_meaningful(f"{name}_avg_full", pairs))}

    m = mk.build_market(company, quote, fx, today)
    evs = {"adjusted": mk.adjusted_ev(g, last, m), "with_leases": mk.ev_with_leases(g, last, m),
           "pension_associates": mk.ev_pension_associates(g, last, m),
           "conservative": mk.conservative_ev(g, last, m)}
    yields: dict[str, Val] = {}
    for key in norm["fcf"]:
        yields[f"fcf_yield_adjusted_{key}"] = mk.fcf_yield(
            f"fcf_yield_adjusted_{key}", norm["fcf"][key], evs["adjusted"])
        yields[f"fcf_yield_adjusted_with_leases_{key}"] = mk.fcf_yield(
            f"fcf_yield_adjusted_with_leases_{key}", norm["fcf_before_leases"][key],
            evs["with_leases"])
        yields[f"fcf_yield_conservative_{key}"] = mk.fcf_yield(
            f"fcf_yield_conservative_{key}", norm["fcf_before_leases"][key], evs["conservative"])

    return {
        "company": company.name, "ticker": company.ticker, "currency": company.currency,
        "fetched_on": company.fetched_on, "fiscal_years": shown,
        "history": {"first_year": g.first_year, "years_with_data": len(g.years)},
        "latest_balance": {"fiscal_year": last, "period_end": g.period_end(last)},
        "series": series,
        "counts": {
            "falling_revenue_years": _d(growth.falling_years(
                g, shown, growth.revenue, "falling_revenue_years")),
            "falling_eps_years": _d(growth.falling_years(
                g, shown, growth.eps_diluted, "falling_eps_years"))},
        "stability": {
            "revenue_growth": {k: _d(v) for k, v in growth.stability("revenue_growth", [
                (y, growth.yoy(g, y, growth.revenue, "revenue")) for y in shown]).items()},
            "ebit_margin": {k: _d(v) for k, v in growth.stability("ebit_margin", [
                (y, returns.ebit_margin(g, y)) for y in shown]).items()},
            "roic": {k: _d(v) for k, v in growth.stability("roic", [
                (y, returns.roic(g, y)) for y in shown]).items()}},
        "averages": averages,
        "normalised_fcf": {
            **{name: {k: _d(v) for k, v in windows.items()} for name, windows in norm.items()},
            "judgement": ({"window": fcf_window, "lynch": lynch} if fcf_window else None)},
        "market": {
            "quote": _quote_block(quote), "price": _d(m.price), "shares": _d(m.shares),
            "market_cap": _d(m.cap), "per_share_guard": m.guard,
            "ev": {k: _d(v) for k, v in evs.items()},
            "yields": {k: _d(v) for k, v in yields.items()},
            "ratios": {"per": _d(mk.per(g, last, m)),
                       "ev_ebit": _d(mk.ev_ebit(g, last, evs["adjusted"])),
                       "price_book": _d(mk.price_book(g, last, m))}},
        "cost_of_capital": format(cost_of_capital, "f"),
        "window_minimum_years": WINDOW_MIN,
    }
```

En `src/valor/cli.py`, sustituye:

```python
from valor.chart import Chart, ChartError, load_us_gaap
```

por:

```python
from valor.analysis import AnalysisError, analyse
from valor.chart import Chart, ChartError, load_us_gaap
```

En `src/valor/cli.py`, sustituye:

```python
    _emit(out)


# ---- entry point -----------------------------------------------------------------------------
```

por:

```python
    _emit(out)


def _fx_book(ctx: Context, company: Company, quote: QuoteRow | None) -> fx.FxBook:
    wanted = {company.currency, quote.currency if quote else None} - {None}
    return fx.FxBook.load(ctx.store, sorted(c for c in wanted if c))


def cmd_metrics(ctx: Context, args: argparse.Namespace) -> None:
    """Read command: every metric of the spec from the stored facts and the latest stored quote."""
    company = _resolve_stored(ctx, args.company)
    facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
    quote = ctx.store.latest_quote(company.company_id)
    try:
        _emit(analyse(company, facts, quote, _fx_book(ctx, company, quote), years=args.years,
                      today=market.now().date(), fcf_window=args.fcf_window, lynch=args.lynch,
                      cost_of_capital=_decimal_arg(args.cost_of_capital, "--cost-of-capital")))
    except AnalysisError as exc:
        raise CliError(exc.code, str(exc)) from exc


# ---- entry point -----------------------------------------------------------------------------
```

En `src/valor/cli.py`, sustituye:

```python
    s = sub.add_parser("status", help="which companies and years are already fetched")
```

por:

```python
    s = sub.add_parser("metrics", help="the metrics of the spec, year by year, from stored data")
    s.add_argument("company")
    s.add_argument("--years", type=_years, default=10)
    s.add_argument("--fcf-window", type=int,
                   help="years of the normalised FCF chosen by judgement (7 or more); needs --lynch")
    s.add_argument("--lynch", help="the Lynch category that justifies the window")
    s.add_argument("--cost-of-capital", default="0.08",
                   help="the rate the moat evidence is compared with (default 0.08)")
    s.set_defaults(func=cmd_metrics)
    s = sub.add_parser("status", help="which companies and years are already fetched")
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1474 passed` y `All checks passed!`.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 10
file = "src/valor/analysis.py"
old = 'if (fcf_window is None) != (lynch is None):'
new = 'if False:'
tests = ["tests/test_analysis.py"]
note = "a judgement window is accepted without its Lynch category"

[[mutation]]
task = 10
file = "src/valor/analysis.py"
old = '"last5": _d(mean_meaningful(f"{name}_avg_last5", pairs[-5:])),'
new = '"last5": _d(mean_meaningful(f"{name}_avg_last5", pairs[-4:])),'
tests = ["tests/test_analysis.py"]
note = "the five-year average uses four years"

[[mutation]]
task = 10
file = "src/valor/analysis.py"
old = 'f"fcf_yield_conservative_{key}", norm["fcf_before_leases"][key], evs["conservative"])'
new = 'f"fcf_yield_conservative_{key}", norm["fcf"][key], evs["conservative"])'
tests = ["tests/test_analysis.py"]
note = "the conservative yield is fed with the FCF that already pays the leases"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 10
```

Esperado: trece líneas `KILLED   task 10: …` (diez de la 10A, con la de la frontera de `STALE_SHARE_DAYS`, y las tres de esta) y ninguna que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add src/valor/analysis.py src/valor/cli.py tests/test_analysis.py tests/test_metrics_cli.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: valor metrics, every annual metric of a company from stored data"
```

---

### Task 11A: Importes en euros (`metrics/eur.py`)

La conversión de importes a EUR: flujos al tipo medio del ejercicio, saldos al tipo de cierre del balance, los ratios nunca. La usan Graham (Task 11B) y `compare` (Task 13). El ejercicio de una empresa empieza el día siguiente al balance anterior y el tipo medio solo existe si las filas del BCE cubren todo el periodo.

Decisión fuera de la spec (anotada en el plan):

1. **Un importe convertido lleva la marca Q** (depende de un tipo del BCE, dato de mercado) y la nota `fx:<moneda>:<base>` con el tipo usado; en una empresa que ya informa en euros no hay conversión ni marca.

**Files:**
- Create: `src/valor/metrics/eur.py`, `tests/test_eur.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `Grid`, `Val`, `missing`, `MARKET` (`calc.py`); `FxBook`, `Rate` (`fx.py`).
- Produces: en `metrics/eur.py`, `EURO`, `fiscal_span(g, year) -> (date, date) | None`, `flow_eur(g, year, val, currency, fx) -> Val`, `balance_eur(g, year, val, currency, fx) -> Val`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_eur.py`:

```python
from datetime import date, timedelta
from decimal import Decimal

from metric_support import grid

from valor.fx import FxBook
from valor.metrics.eur import balance_eur, fiscal_span, flow_eur

D = Decimal


def alternating():
    """52 weekly rows from 4 January 2023, rate 1 and 2 in turn: the mean is exactly 1.5 and the
    last one (27 December, row 51) is a 2."""
    rows = [(date(2023, 1, 4) + timedelta(days=7 * k), D(1 + k % 2)) for k in range(52)]
    return FxBook({"USD": rows})


def g():
    return grid({"revenue": [100, 150], "cash": [10, 200]}, years=[2022, 2023])


def test_the_fiscal_span_starts_the_day_after_the_previous_balance_sheet():
    assert fiscal_span(g(), 2023) == (date(2023, 1, 1), date(2023, 12, 31))
    # no previous year: 364 days back from the balance sheet date
    assert fiscal_span(g(), 2022) == (date(2022, 1, 1), date(2022, 12, 31))


def test_a_flow_is_converted_at_the_average_rate_of_the_fiscal_year():
    got = flow_eur(g(), 2023, g().v("revenue", 2023), "USD", alternating())
    assert got.value == D(100)  # 150 USD / 1.5
    assert got.mark == "Q" and got.name == "revenue@2023_eur"
    assert got.notes == ("fx:USD:average 2023-01-01..2023-12-31",)


def test_a_balance_is_converted_at_the_closing_rate_of_the_balance_sheet_date():
    got = balance_eur(g(), 2023, g().v("cash", 2023), "USD", alternating())
    assert got.value == D(100)  # 200 USD / 2 (the last row, 27 December)
    assert got.notes == ("fx:USD:closing 2023-12-27",)


def test_the_reporting_currency_euro_is_not_converted_or_marked():
    got = flow_eur(g(), 2023, g().v("revenue", 2023), "EUR", FxBook({}))
    assert got.value == D(150) and got.mark == "✓" and got.notes == ()


def test_without_a_rate_or_a_currency_the_figure_is_missing_and_says_why():
    nofx = flow_eur(g(), 2023, g().v("revenue", 2023), "USD", FxBook({}))
    assert nofx.value is None and nofx.reason.startswith("fx_unavailable:USD@2023-01-01")
    short = FxBook({"USD": [(date(2023, 1, 4), D(1)), (date(2023, 2, 4), D(1))]})
    assert flow_eur(g(), 2023, g().v("revenue", 2023), "USD", short).reason.startswith("fx_coverage")
    unknown = flow_eur(g(), 2023, g().v("revenue", 2023), None, FxBook({}))
    assert unknown.reason == "reporting_currency_unknown"


def test_a_figure_that_is_already_null_stays_as_it_was():
    absent = grid({"revenue": [100, None]}, years=[2022, 2023]).v("revenue", 2023)
    assert flow_eur(g(), 2023, absent, "USD", alternating()) is absent
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_eur.py -q -x
```

Esperado: error de recolección con `ModuleNotFoundError: No module named 'valor.metrics.eur'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/metrics/eur.py`:

```python
"""Amounts in euros: flows at the average rate of the fiscal year, balances at the closing rate.

Ratios are never converted (they are the same in any currency). A converted figure depends on an
ECB rate, which is market data, so it carries the market flag (mark Q) and a note with the rate
used. A company that already reports in euros is left exactly as it is.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

from valor.calc import MARKET, Grid, Val, missing
from valor.fx import FxBook, Rate

EURO = Rate(Decimal(1), None, "EUR")


def fiscal_span(g: Grid, year: int) -> tuple[date, date] | None:
    """First and last day of a fiscal year: the day after the previous balance sheet date (or 364
    days back when there is no previous report) up to the balance sheet date."""
    end = g.period_end(year)
    if end is None:
        return None
    stop = date.fromisoformat(end)
    before = g.period_end(year - 1)
    start = date.fromisoformat(before) + timedelta(days=1) if before else stop - timedelta(days=364)
    return start, stop


def _in_euros(val: Val, currency: str | None, rate_of: Callable[[], Rate | str]) -> Val:
    if val.value is None:
        return val
    if currency is None:
        return missing(f"{val.name}_eur", "reporting_currency_unknown")
    if currency == "EUR":
        return val
    rate = rate_of()
    if isinstance(rate, str):  # no dates to ask the rate for
        return missing(f"{val.name}_eur", rate)
    if rate.value is None:
        return missing(f"{val.name}_eur", rate.reason or "fx_unavailable")
    return replace(val, name=f"{val.name}_eur", value=val.value / rate.value,
                   flags=val.flags | {MARKET}, notes=(*val.notes, f"fx:{currency}:{rate.basis}"))


def flow_eur(g: Grid, year: int, val: Val, currency: str | None, fx: FxBook) -> Val:
    def rate() -> Rate | str:
        span = fiscal_span(g, year)
        return "no_balance_sheet_date" if span is None else fx.average(currency or "", *span)

    return _in_euros(val, currency, rate)


def balance_eur(g: Grid, year: int, val: Val, currency: str | None, fx: FxBook) -> Val:
    def rate() -> Rate | str:
        end = g.period_end(year)
        return "no_balance_sheet_date" if end is None else fx.closing(
            currency or "", date.fromisoformat(end))

    return _in_euros(val, currency, rate)
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1480 passed` y `All checks passed!`.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 11
file = "src/valor/metrics/eur.py"
old = 'value=val.value / rate.value'
new = 'value=val.value * rate.value'
tests = ["tests/test_eur.py"]
note = "an amount is multiplied by the rate instead of divided"

[[mutation]]
task = 11
file = "src/valor/metrics/eur.py"
old = '+ timedelta(days=1)'
new = '+ timedelta(days=0)'
tests = ["tests/test_eur.py"]
note = "the fiscal year starts on the previous balance sheet date"

[[mutation]]
task = 11
file = "src/valor/metrics/eur.py"
old = '    if currency == "EUR":'
new = '    if False:'
tests = ["tests/test_eur.py"]
note = "a euro company is marked as converted"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 11
```

Esperado: 3 líneas `KILLED   task 11: …` y ninguna que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add src/valor/metrics/eur.py tests/test_eur.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: amounts in euros, flows at the average rate and balances at the closing rate"
```

---

### Task 11B: Los siete criterios defensivos de Graham y `valor graham`

El primer consumidor de la conversión de la 11A: el criterio de tamaño de Graham, y los otros seis. Los siete criterios de la spec salen de las cifras guardadas, con los años que cubren y el precio guardado (Task 4), sin tocar la red.

Reglas de la spec que se prueban aquí: tamaño ≥ 2.000 M EUR (configurable con `--min-revenue-eur`); ratio corriente ≥ 2 y deuda a largo plazo ≤ activo corriente neto; beneficios positivos en cada uno de los últimos 10 años; dividendos ininterrumpidos 20 años (solo «pasa» con 20 años de datos; con menos, «cumple en los N años cubiertos», nunca un sí a secas); crecimiento del BPA de al menos un tercio en 10 años con medias de 3 años en los dos extremos (necesita 12 años; si no, desconocido); PER ≤ 15 sobre la media de 3 años del BPA; precio/valor contable ≤ 1,5 o PER × P/VC ≤ 22,5. Cada criterio es `pass`, `fail` o `unknown` (y `covered` en los de varios años).

Decisiones fuera de la spec (anotadas en el plan):

1. **`covered` para los criterios de varios años** (beneficios y dividendos): si todos los años que hay cumplen pero son menos de los pedidos (10 y 20), el veredicto es `covered` con los años a la vista; si alguno falla, `fail`; si falta una cifra en medio, `unknown`. La spec lo exige solo para los dividendos; aplicarlo igual a los beneficios evita un «sí» sobre una historia corta. El resumen cuenta como «pasados» solo los `pass`.
2. **Deuda a largo plazo = `lt_debt`** (préstamos y bonos no corrientes; los arrendamientos aparte, como en toda la tarea de deuda). Si el emisor no la etiqueta se toma 0 con la marca J y la nota `assumed_zero`, igual que en la deuda financiera.
3. **Dividendos sin etiquetar = 0 pagados** (nota `assumed_zero`, marca J): un emisor que no paga no etiqueta la línea, y el criterio falla; un pagador cuyo concepto no esté en el mapeo saldría igual como `fail`, por eso la nota va a la vista.
4. **Beneficio ≤ 0 en el PER o BPA medio ≤ 0 → el criterio falla** (no se cumple «PER ≤ 15» con beneficios nulos), mientras que el ratio sigue siendo `not_meaningful`. En cambio, un BPA inicial ≤ 0 en el crecimiento deja el criterio en `unknown`: un crecimiento desde pérdidas no es medible, y no se sabe si Graham lo aprobaría.
5. **Comparaciones sin redondeo**: el tercio se comprueba como `suma_final × 3 ≥ suma_inicial × 4` (las medias de 3 años comparten divisor), para que un crecimiento exactamente de un tercio pase.
6. **P/VC = capitalización / patrimonio atribuible** (la de la Tarea 10, sin cifras por acción); el PER y el PER × P/VC de Graham usan el BPA medio de 3 años y se niegan, como el PER de la Tarea 10, si el recuento de acciones o un split lo hacen incomparable.

**Files:**
- Create: `src/valor/metrics/graham.py`, `tests/test_graham.py`, `tests/test_graham_cli.py`
- Modify: `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `flow_eur`, `balance_eur` (11A); `Grid`, `Val`, `calc`, `missing`, `MARKET` (`calc.py`); `FxBook`, `Rate`, `convert` (`fx.py`); `build_market`, `price_book` (`metrics/market.py`); `current_ratio` (`metrics/ratios.py`); `_judged` (`metrics/blocks.py`); `AnalysisError` (`analysis.py`); `_fx_book`, `_resolve_stored`, `_decimal_arg` (`cli.py`).
- Produces: en `metrics/graham.py`, `graham(company, facts, quote, fx, *, today, min_revenue_eur=MIN_REVENUE_EUR) -> dict` con `criteria` (siete dicts `{id, label, verdict, why, years, figures, series?, checks?}`), `passed`, `covered`, `failed`, `unknown`, `of`; `valor graham <empresa> [--min-revenue-eur M]`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_graham.py`:

```python
from datetime import date, timedelta
from decimal import Decimal

import pytest
from metric_support import facts_of

from valor.analysis import AnalysisError
from valor.fx import FxBook
from valor.metrics.graham import graham
from valor.store import Company, QuoteRow

D = Decimal
YEARS = list(range(2012, 2024))
TODAY = date(2024, 4, 5)
COVER = {"status": "ok", "shares": "100", "as_of": "2023-12-15"}


def usd_book(rate="1.25"):
    """A USD rate every five days around 2023: the average of that year is the rate itself."""
    day, rows = date(2022, 12, 20), []
    while day <= date(2024, 4, 5):
        rows.append((day, D(rate)))
        day += timedelta(days=5)
    return FxBook({"USD": rows})


def world(years=YEARS, **lines):
    """A synthetic company that sits exactly on the edge of every criterion: revenue 2,400 M EUR
    at 1.25, a current ratio of 2, long-term debt equal to the net current assets, EPS 3 then 4
    (a third of growth is 4 over 3), a PER of 10 and a P/B of 4/3."""
    n = len(years)
    base = {
        "revenue": [3_000_000_000] * n, "total_current_assets": [400] * n,
        "total_current_liabilities": [200] * n, "lt_debt": [200] * n,
        "net_profit_attrib": [50] * n, "dividends_paid": [-10] * n,
        "eps_diluted": [3] * (n - 3) + [4] * 3, "equity_attrib": [3000] * n}
    for line, given in lines.items():
        if isinstance(given, dict) and given:  # {year: figure}: change those years only
            by_year = dict(zip(years, base[line], strict=True))
            base[line] = [given.get(y, by_year[y]) for y in years]
        else:  # a whole series, or {}: the filer does not tag the line at all
            base[line] = given
    return facts_of(base, years=years)


def run(facts=None, *, price="40", currency="USD", check="ok", cover=COVER, fx=None, **kw):
    """``graham`` on a synthetic company with a hand-given price; returns the criteria by id."""
    company = Company("c", "Synth", ticker="SYN", currency=currency, fetched_on="2026-10-21",
                      detail={"cover_count": cover, "share_count_check": check,
                              "last_annual": {"filed": "2024-02-15"}})
    quote = None if price is None else QuoteRow(
        "c", "2024-04-01T10:00:00", "manual", D(price), currency, "2024-03-31", None,
        {"reason": None})
    out = graham(company, facts or world(), quote, fx or usd_book(), today=TODAY, **kw)
    return {c["id"]: c for c in out["criteria"]}, out


def verdicts(crit):
    return {k: v["verdict"] for k, v in crit.items()}


def test_a_company_on_the_edge_of_every_criterion_passes_six_and_covers_the_dividends():
    crit, out = run()
    assert list(crit) == ["size", "liquidity", "earnings", "dividends", "eps_growth", "per", "price_book"]
    assert verdicts(crit) == {
        "size": "pass", "liquidity": "pass", "earnings": "pass", "dividends": "covered",
        "eps_growth": "pass", "per": "pass", "price_book": "pass"}
    assert (out["passed"], out["covered"], out["failed"], out["unknown"], out["of"]) == (6, 1, 0, 0, 7)
    assert out["last_fiscal_year"] == 2023 and out["minimum_revenue_eur_millions"] == "2000"
    assert crit["size"]["figures"]["revenue_eur"]["value"] == D(2_400_000_000)
    assert crit["per"]["figures"]["per3"]["value"] == D(10)  # 40 over the mean of 4, 4, 4
    assert crit["price_book"]["figures"]["price_book"]["value"].quantize(D("0.0001")) == D("1.3333")


# ---- size ------------------------------------------------------------------------------------


@pytest.mark.parametrize("revenue, verdict", [(2_500_000_000, "pass"), (2_499_999_999, "fail")])
def test_the_size_edge_is_two_thousand_million_euros_at_the_average_rate(revenue, verdict):
    crit, _ = run(world(revenue={2023: revenue}))
    assert crit["size"]["verdict"] == verdict
    assert crit["size"]["figures"]["revenue_eur"]["mark"] == "Q"


def test_the_minimum_is_configurable_and_stated():
    crit, out = run(min_revenue_eur=D(2500))
    assert crit["size"]["verdict"] == "fail" and out["minimum_revenue_eur_millions"] == "2500"
    crit, _ = run(world(revenue={2023: 2_000_000_000}), currency="EUR")
    assert crit["size"]["verdict"] == "pass"
    assert crit["size"]["figures"]["revenue_eur"]["mark"] == "✓"


def test_without_an_exchange_rate_the_size_is_unknown_not_a_guess():
    crit, _ = run(fx=FxBook({}))
    assert crit["size"]["verdict"] == "unknown"
    assert crit["size"]["why"].startswith("fx_unavailable:USD@2023-01-01")


# ---- current ratio and long-term debt --------------------------------------------------------


@pytest.mark.parametrize("assets, debt, verdict", [
    (400, 200, "pass"),   # ratio 2 and debt equal to the net current assets: both at the edge
    (399, 190, "fail"),   # ratio 1.995
    (400, 201, "fail"),   # debt 1 above the net current assets
])
def test_the_liquidity_edges(assets, debt, verdict):
    crit, _ = run(world(total_current_assets={2023: assets}, lt_debt={2023: debt}))
    assert crit["liquidity"]["verdict"] == verdict


def test_the_liquidity_checks_name_which_half_failed():
    crit, _ = run(world(total_current_assets={2023: 399}, lt_debt={2023: 190}))
    assert crit["liquidity"]["checks"] == {
        "current_ratio>=2": False, "long_term_debt<=net_current_assets": True}


def test_an_untagged_long_term_debt_is_zero_with_a_judgement_flag():
    crit, _ = run(world(lt_debt={}))
    debt = crit["liquidity"]["figures"]["long_term_debt"]
    assert crit["liquidity"]["verdict"] == "pass" and debt["value"] == 0
    assert "judgement" in debt["flags"] and "assumed_zero:lt_debt@2023" in debt["notes"]


def test_a_missing_current_asset_figure_leaves_the_liquidity_unknown():
    crit, _ = run(world(total_current_assets={}))
    assert crit["liquidity"]["verdict"] == "unknown"


# ---- earnings and dividends ------------------------------------------------------------------


def test_the_earnings_criterion_looks_at_the_last_ten_years_only():
    profits = [-5] + [50] * 11  # a loss in 2012, before the window of the last ten
    crit, _ = run(world(net_profit_attrib=profits))
    assert crit["earnings"]["verdict"] == "pass" and crit["earnings"]["years"] == list(range(2014, 2024))


def test_a_zero_or_negative_year_fails_the_earnings_and_is_named():
    profits = [50] * 12
    profits[YEARS.index(2016)] = 0
    crit, _ = run(world(net_profit_attrib=profits))
    assert crit["earnings"]["verdict"] == "fail" and crit["earnings"]["why"] == "fails_in:[2016]"


def test_a_year_without_a_figure_leaves_the_earnings_unknown_unless_another_year_fails():
    crit, _ = run(world(net_profit_attrib={2019: None}))
    assert crit["earnings"]["verdict"] == "unknown" and crit["earnings"]["why"] == "no_figure_in:[2019]"


def test_a_short_history_that_always_earned_is_covered_not_passed():
    years = list(range(2016, 2024))
    crit, _ = run(world(years=years))
    assert crit["earnings"]["verdict"] == "covered" and crit["earnings"]["years"] == years
    assert crit["earnings"]["why"] == "covered_8_of_10_years"
    loss, _ = run(world(years=years, net_profit_attrib=[50] * 7 + [-1]))
    assert loss["earnings"]["verdict"] == "fail"


def test_dividends_pass_only_with_twenty_years_of_data():
    twenty = list(range(2004, 2024))
    crit, out = run(world(years=twenty))
    assert crit["dividends"]["verdict"] == "pass" and len(crit["dividends"]["years"]) == 20
    assert out["passed"] == 7 and out["covered"] == 0
    short, _ = run()
    assert short["dividends"]["verdict"] == "covered"
    assert short["dividends"]["why"] == "covered_12_of_20_years"


def test_a_year_without_dividends_fails_and_an_untagged_line_counts_as_none_paid():
    paid = [-10] * 12
    paid[5] = 0
    crit, _ = run(world(dividends_paid=paid))
    assert crit["dividends"]["verdict"] == "fail" and crit["dividends"]["why"] == "fails_in:[2017]"
    none, _ = run(world(dividends_paid={}))
    assert none["dividends"]["verdict"] == "fail"
    cell = none["dividends"]["series"]["2023"]
    assert cell["value"] == 0 and "judgement" in cell["flags"]


# ---- EPS growth ------------------------------------------------------------------------------


def test_exactly_a_third_of_growth_in_the_three_year_averages_passes():
    crit, _ = run()
    fig = crit["eps_growth"]["figures"]
    assert (fig["eps_avg_start"]["value"], fig["eps_avg_end"]["value"]) == (D(3), D(4))
    assert crit["eps_growth"]["years"] == list(range(2012, 2024))
    just_below = [3] * 9 + [4, 4, 3]  # the end sum is 11: 33 < 36
    assert run(world(eps_diluted=just_below))[0]["eps_growth"]["verdict"] == "fail"


def test_the_eps_growth_needs_twelve_years():
    crit, _ = run(world(years=YEARS[1:]))
    assert crit["eps_growth"]["verdict"] == "unknown"
    assert crit["eps_growth"]["why"].startswith("insufficient_history")


def test_an_eps_that_starts_at_or_below_zero_cannot_be_measured():
    crit, _ = run(world(eps_diluted=[0, 0, 0] + [3] * 6 + [4] * 3))
    assert crit["eps_growth"]["verdict"] == "unknown"
    assert crit["eps_growth"]["why"] == "start_eps_not_positive"


# ---- PER and price / book --------------------------------------------------------------------


@pytest.mark.parametrize("price, verdict", [("60", "pass"), ("60.04", "fail")])
def test_the_per_edge_is_fifteen_times_the_three_year_average_earnings(price, verdict):
    # mean EPS 4: PER = price / 4, so 60 is exactly 15 and 60.04 is 15.01
    crit, _ = run(price=price)
    assert crit["per"]["verdict"] == verdict


def test_the_per_is_refused_when_the_share_count_or_a_split_makes_it_incomparable():
    crit, _ = run(check="jump")
    assert crit["per"]["verdict"] == "unknown"
    assert crit["per"]["why"] == "per_share_refused:share_count_check:jump"


def test_without_a_stored_quote_the_per_and_the_price_book_are_unknown():
    crit, out = run(price=None)
    assert crit["per"]["verdict"] == crit["price_book"]["verdict"] == "unknown"
    assert crit["per"]["why"] == "missing_input:price(quote_not_stored)"
    assert out["passed"] == 4  # size, liquidity, earnings, EPS growth


def test_losses_make_the_per_fail_not_unknown():
    crit, _ = run(world(eps_diluted=[3] * 9 + [-1, -1, -1]))
    assert crit["per"]["verdict"] == "fail"
    assert crit["per"]["figures"]["per3"]["status"] == "not_meaningful"


@pytest.mark.parametrize("price, equity, verdict", [
    ("15", 1000, "pass"),      # P/B exactly 1.5
    ("15.1", 1000, "pass"),    # P/B 1.51, but PER 3.775 x 1.51 is far below 22.5
    ("45", 2250, "pass"),      # P/B 2, PER 11.25: the product is exactly 22.5
    ("45.01", 2250, "fail"),   # just above
    ("40", 1000, "fail"),      # P/B 4, PER 10: 40
    ("60", 3900, "fail"),      # P/B 1.54 and PER 15: the product, 23.08, does not rescue it
    ("60.03", 4002, "pass"),   # P/B exactly 1.5 (the PER, 15.0075, fails on its own)
])
def test_the_price_book_edge_and_the_alternative_product(price, equity, verdict):
    crit, _ = run(world(equity_attrib={2023: equity}), price=price)
    assert crit["price_book"]["verdict"] == verdict


def test_a_negative_equity_fails_the_price_book_and_a_missing_share_count_leaves_it_unknown():
    assert run(world(equity_attrib={2023: -5}))[0]["price_book"]["verdict"] == "fail"
    unknown, _ = run(cover={"status": "not_available"})
    assert unknown["price_book"]["verdict"] == "unknown"


def test_a_graham_without_annual_figures_is_an_error():
    company = Company("c", "Synth", currency="USD", detail={})
    with pytest.raises(AnalysisError, match="no annual figures"):
        graham(company, [], None, FxBook({}), today=TODAY)
```

Fichero `tests/test_graham_cli.py`:

```python
import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

import valor.quote as market
from valor.cli import main
from valor.store import Store

from factories import seed_acme


@pytest.fixture
def env(tmp_path):
    seed_acme(tmp_path / "data" / "cache")
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    ticks = iter(range(1, 100))
    monkeypatch.setattr(market, "now",
                        lambda: datetime(2026, 10, 21, 10, 0, next(ticks), tzinfo=UTC))


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def store_rates(env, rate="1.2"):
    """A weekly USD series over ACME's fiscal 2021 (1 October 2020 to 30 September 2021)."""
    rows = [(date(2020, 10, 4) + timedelta(days=7 * k), Decimal(rate)) for k in range(52)]
    Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite").replace_fx("USD", rows, "2026-10-21")


def test_graham_needs_a_fetched_company(capsys, env):
    code, out = run(capsys, env, "graham", "ACME")
    assert code == 1 and out["error"] == "not_fetched"


def test_graham_reads_the_stored_figures_and_rates_without_the_network(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    store_rates(env)  # 120 M USD of revenue in 2021 are 100 M EUR at 1.2
    code, out = run(capsys, env, "graham", "ACME", "--min-revenue-eur", "100")
    crit = {c["id"]: c for c in out["criteria"]}
    assert code == 0 and out["last_fiscal_year"] == 2021 and out["of"] == 7
    assert crit["size"]["verdict"] == "pass" and crit["size"]["figures"]["revenue_eur"]["mark"] == "Q"
    assert Decimal(crit["size"]["figures"]["revenue_eur"]["value"]) == Decimal(100_000_000)
    # the synthetic company has no cover share count, so its per-share figures are refused
    assert crit["per"]["verdict"] == "unknown"
    assert crit["per"]["why"] == "per_share_refused:share_count_check:not_available"
    assert out["minimum_revenue_eur_millions"] == "100"


def test_the_default_minimum_is_two_thousand_million_and_the_edge_is_exact(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    store_rates(env)
    _, out = run(capsys, env, "graham", "ACME")
    assert out["minimum_revenue_eur_millions"] == "2000"
    assert out["criteria"][0]["verdict"] == "fail"
    _, out = run(capsys, env, "graham", "ACME", "--min-revenue-eur", "100.0001")
    assert out["criteria"][0]["verdict"] == "fail"


def test_without_stored_rates_the_size_is_unknown_and_says_so(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, out = run(capsys, env, "graham", "ACME")
    assert out["criteria"][0]["verdict"] == "unknown"
    assert out["criteria"][0]["why"].startswith("fx_unavailable:USD@2020-10-01")


def test_the_minimum_must_be_a_number(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "graham", "ACME", "--min-revenue-eur", "lots")
    assert code == 1 and out["error"] == "usage"
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_graham.py tests/test_graham_cli.py -q -x
```

Esperado: error de recolección con `ModuleNotFoundError: No module named 'valor.metrics.graham'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/metrics/graham.py`:

```python
"""The seven defensive criteria of Graham, from the stored figures and the stored quote.

Each criterion answers ``pass``, ``fail`` or ``unknown``; the criteria that ask for many years
also answer ``covered`` ("it holds in the N years we have", fewer than asked): never a plain yes
on a history shorter than the rule. Nothing is estimated: a gap in the years of a criterion makes
it ``unknown`` unless another year already fails it. The size criterion converts the revenue to
euros at the average rate of the fiscal year, so it needs the stored exchange rates.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date
from decimal import Decimal
from typing import Any

from valor.analysis import AnalysisError
from valor.calc import Grid, Val, calc, div, missing
from valor.fx import FxBook
from valor.metrics import eur
from valor.metrics import market as mk
from valor.metrics.blocks import _judged
from valor.metrics.ratios import current_ratio
from valor.model import INSUFFICIENT_HISTORY, Fact, Status
from valor.store import Company, QuoteRow

PASS, FAIL, UNKNOWN, COVERED = "pass", "fail", "unknown", "covered"
MIN_REVENUE_EUR = Decimal(2000)  # millions of euros
EARNINGS_YEARS = 10
DIVIDEND_YEARS = 20
GROWTH_YEARS = 12  # ten years of growth between two three-year averages
PER_MAX = Decimal(15)
PB_MAX = Decimal("1.5")
PER_PB_MAX = Decimal("22.5")
CURRENT_RATIO_MIN = Decimal(2)
MILLION = Decimal(1_000_000)


def _criterion(id_: str, label: str, verdict: str, why: str | None = None, *,
               years: list[int], figures: Mapping[str, Val] | None = None,
               **extra: Any) -> dict[str, Any]:
    return {"id": id_, "label": label, "verdict": verdict, "why": why, "years": years,
            "figures": {k: v.as_dict() for k, v in (figures or {}).items()}, **extra}


def _all_hold(checks: Mapping[str, bool | None]) -> tuple[str, str | None]:
    """False anywhere fails; otherwise a check that could not be made leaves it unknown."""
    failed = [k for k, ok in checks.items() if ok is False]
    unknown = [k for k, ok in checks.items() if ok is None]
    if failed:
        return FAIL, "fails:" + ",".join(failed)
    if unknown:
        return UNKNOWN, "cannot_check:" + ",".join(unknown)
    return PASS, None


def _holds(val: Val, test: Callable[[Decimal], bool]) -> bool | None:
    return None if val.value is None else test(val.value)


def size(g: Grid, last: int, company: Company, fx: FxBook, minimum: Decimal) -> dict[str, Any]:
    label = f"Tamaño: ventas de al menos {format(minimum, 'f')} millones de euros"
    revenue = eur.flow_eur(g, last, g.v("revenue", last), company.currency, fx)
    if revenue.value is None:
        return _criterion("size", label, UNKNOWN, revenue.reason, years=[last],
                          figures={"revenue_eur": revenue})
    verdict = PASS if revenue.value >= minimum * MILLION else FAIL
    return _criterion("size", label, verdict, years=[last], figures={"revenue_eur": revenue})


def liquidity(g: Grid, last: int) -> dict[str, Any]:
    ratio = current_ratio(g, last)
    debt = _judged(g.opt("lt_debt", last))
    net_current = calc(f"net_current_assets@{last}", lambda assets, debts: assets - debts,
                       g.v("total_current_assets", last), g.v("total_current_liabilities", last))
    checks = {
        "current_ratio>=2": _holds(ratio, lambda r: r >= CURRENT_RATIO_MIN),
        "long_term_debt<=net_current_assets": (
            None if debt.value is None or net_current.value is None
            else debt.value <= net_current.value)}
    verdict, why = _all_hold(checks)
    return _criterion("liquidity", "Liquidez: ratio corriente de al menos 2 y deuda a largo plazo "
                      "no superior al activo corriente neto", verdict, why, years=[last],
                      figures={"current_ratio": ratio, "long_term_debt": debt,
                               "net_current_assets": net_current}, checks=checks)


def _window(g: Grid, last: int, need: int) -> list[int]:
    return [y for y in range(last - need + 1, last + 1) if g.first_year and y >= g.first_year]


def every_year(id_: str, label: str, g: Grid, last: int, need: int,
               series: Callable[[Grid, int], Val]) -> dict[str, Any]:
    """The figure must be positive in each of the last ``need`` years. With fewer years of data
    the answer is ``covered``, not ``pass``."""
    years = _window(g, last, need)
    cells = {y: series(g, y) for y in years}
    failed = [y for y, v in cells.items() if v.value is not None and v.value <= 0]
    gaps = [y for y, v in cells.items() if v.value is None]
    if failed:
        verdict, why = FAIL, f"fails_in:{failed}"
    elif gaps:
        verdict, why = UNKNOWN, f"no_figure_in:{gaps}"
    elif len(years) >= need:
        verdict, why = PASS, None
    else:
        verdict, why = COVERED, f"covered_{len(years)}_of_{need}_years"
    return _criterion(id_, label, verdict, why, years=years,
                      series={str(y): v.as_dict() for y, v in cells.items()})


def _dividends(g: Grid, y: int) -> Val:
    return calc(f"dividends_paid_amount@{y}", lambda paid: -paid,
                _judged(g.opt("dividends_paid", y)))


def _sum3(name: str, g: Grid, last: int) -> Val:
    """The EPS of three consecutive fiscal years added up (the average is this over 3)."""
    return calc(name, lambda a, b, c: a + b + c,
                *(g.v("eps_diluted", y) for y in (last - 2, last - 1, last)))


def _average(total: Val, name: str) -> Val:
    return calc(name, lambda s: s / 3, total)


def eps_growth(g: Grid, last: int) -> dict[str, Any]:
    label = "Crecimiento del BPA de al menos un tercio en 10 años (medias de 3 años)"
    years = _window(g, last, GROWTH_YEARS)
    if len(years) < GROWTH_YEARS:
        return _criterion("eps_growth", label, UNKNOWN,
                          f"{INSUFFICIENT_HISTORY}:needs_{GROWTH_YEARS}_years_has_{len(years)}",
                          years=years)
    first, ending = _sum3("eps_sum_start", g, years[2]), _sum3("eps_sum_end", g, last)
    figures = {"eps_avg_start": _average(first, "eps_avg_start"),
               "eps_avg_end": _average(ending, "eps_avg_end")}
    if first.value is None or ending.value is None:
        culprit = first if first.value is None else ending
        return _criterion("eps_growth", label, UNKNOWN, f"no_figure:{culprit.reason}", years=years,
                          figures=figures)
    if first.value <= 0:
        return _criterion("eps_growth", label, UNKNOWN, "start_eps_not_positive", years=years,
                          figures=figures)
    # A third of growth, without dividing the sums: 4/3 of the start sum, exactly.
    verdict = PASS if ending.value * 3 >= first.value * 4 else FAIL
    return _criterion("eps_growth", label, verdict, years=years, figures=figures)


def _per3(g: Grid, last: int, m: mk.Market) -> Val:
    if m.guard:
        return missing(f"per3@{last}", f"per_share_refused:{m.guard}")
    return calc(f"per3@{last}", lambda price, avg: div(price, avg, "eps_diluted_avg3"), m.price,
                _average(_sum3("eps_sum_3", g, last), "eps_avg_3"))


def per(per3: Val, last: int) -> dict[str, Any]:
    label = "PER no superior a 15 sobre la media de 3 años del BPA"
    figures = {"per3": per3}
    if per3.value is not None:
        return _criterion("per", label, PASS if per3.value <= PER_MAX else FAIL, years=[last],
                          figures=figures)
    if per3.status == Status.NOT_MEANINGFUL:  # losses: "PER <= 15" is not met
        return _criterion("per", label, FAIL, per3.reason, years=[last], figures=figures)
    return _criterion("per", label, UNKNOWN, per3.reason, years=[last], figures=figures)


def price_book(g: Grid, last: int, m: mk.Market, per3: Val) -> dict[str, Any]:
    label = "Precio / valor contable no superior a 1,5, o PER x P/VC no superior a 22,5"
    pb = mk.price_book(g, last, m)
    figures = {"price_book": pb, "per3": per3}
    if pb.value is not None and pb.value <= PB_MAX:
        return _criterion("price_book", label, PASS, years=[last], figures=figures)
    if pb.value is None:
        verdict = FAIL if pb.status == Status.NOT_MEANINGFUL else UNKNOWN
        return _criterion("price_book", label, verdict, pb.reason, years=[last], figures=figures)
    if per3.value is None:  # the book value is too high on its own: the product is needed
        verdict = FAIL if per3.status == Status.NOT_MEANINGFUL else UNKNOWN
        return _criterion("price_book", label, verdict, per3.reason, years=[last], figures=figures)
    product = per3.value * pb.value
    return _criterion("price_book", label, PASS if product <= PER_PB_MAX else FAIL,
                      f"per_x_pb={format(product, 'f')}", years=[last], figures=figures)


def graham(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxBook, *,
           today: date, min_revenue_eur: Decimal = MIN_REVENUE_EUR) -> dict[str, Any]:
    g = Grid(facts, (company.detail or {}).get("basis_events", ()))
    if not g.years:
        raise AnalysisError("no_data", f"{company.name} has no annual figures stored")
    last = g.years[-1]
    m = mk.build_market(company, quote, fx, today)
    per3 = _per3(g, last, m)
    criteria = [
        size(g, last, company, fx, min_revenue_eur),
        liquidity(g, last),
        every_year("earnings", "Beneficios positivos en cada uno de los últimos 10 años", g, last,
                   EARNINGS_YEARS, lambda grid, y: grid.v("net_profit_attrib", y)),
        every_year("dividends", "Dividendos pagados sin interrupción durante 20 años", g, last,
                   DIVIDEND_YEARS, _dividends),
        eps_growth(g, last),
        per(per3, last),
        price_book(g, last, m, per3),
    ]
    count = {v: sum(c["verdict"] == v for c in criteria) for v in (PASS, COVERED, FAIL, UNKNOWN)}
    return {"company": company.name, "ticker": company.ticker, "currency": company.currency,
            "last_fiscal_year": last, "period_end": g.period_end(last),
            "minimum_revenue_eur_millions": format(min_revenue_eur, "f"),
            "price": m.price.as_dict(), "criteria": criteria,
            "passed": count[PASS], "covered": count[COVERED], "failed": count[FAIL],
            "unknown": count[UNKNOWN], "of": len(criteria)}
```

En `src/valor/cli.py`, sustituye:

```python
from valor.marks import NO_VALUE, legend, mark
```

por:

```python
from valor.marks import NO_VALUE, legend, mark
from valor.metrics.graham import MIN_REVENUE_EUR, graham
```

En `src/valor/cli.py`, sustituye:

```python
# ---- entry point -----------------------------------------------------------------------------
```

por:

```python
def cmd_graham(ctx: Context, args: argparse.Namespace) -> None:
    """Read command: the seven defensive criteria of Graham from the stored figures, quote and
    exchange rates. It never touches the network."""
    company = _resolve_stored(ctx, args.company)
    minimum = _decimal_arg(args.min_revenue_eur, "--min-revenue-eur")
    facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
    quote = ctx.store.latest_quote(company.company_id)
    try:
        _emit(graham(company, facts, quote, _fx_book(ctx, company, quote),
                     today=market.now().date(), min_revenue_eur=minimum))
    except AnalysisError as exc:
        raise CliError(exc.code, str(exc)) from exc


# ---- entry point -----------------------------------------------------------------------------
```

En `src/valor/cli.py`, sustituye:

```python
    s = sub.add_parser("status", help="which companies and years are already fetched")
```

por:

```python
    s = sub.add_parser("graham", help="the seven defensive criteria of Graham, from stored data")
    s.add_argument("company")
    s.add_argument("--min-revenue-eur", default=format(MIN_REVENUE_EUR, "f"),
                   help="the size criterion, in millions of euros (default 2000)")
    s.set_defaults(func=cmd_graham)
    s = sub.add_parser("status", help="which companies and years are already fetched")
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1519 passed` y `All checks passed!`.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = 'revenue.value >= minimum * MILLION'
new = 'revenue.value > minimum * MILLION'
tests = ["tests/test_graham.py"]
note = "the size edge is exclusive"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = 'r >= CURRENT_RATIO_MIN'
new = 'r > CURRENT_RATIO_MIN'
tests = ["tests/test_graham.py"]
note = "a current ratio of exactly 2 does not pass"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = 'else debt.value <= net_current.value)}'
new = 'else debt.value < net_current.value)}'
tests = ["tests/test_graham.py"]
note = "long-term debt equal to the net current assets does not pass"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = 'v.value <= 0]'
new = 'v.value < 0]'
tests = ["tests/test_graham.py"]
note = "a year with zero profit does not fail the earnings"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = 'EARNINGS_YEARS = 10'
new = 'EARNINGS_YEARS = 5'
tests = ["tests/test_graham.py"]
note = "the earnings look at five years instead of ten"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = 'DIVIDEND_YEARS = 20'
new = 'DIVIDEND_YEARS = 10'
tests = ["tests/test_graham.py"]
note = "twelve years of dividends are enough"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = '        verdict, why = COVERED, f"covered_{len(years)}_of_{need}_years"'
new = '        verdict, why = PASS, None'
tests = ["tests/test_graham.py"]
note = "a short history that always paid counts as a plain pass"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = '_judged(g.opt("dividends_paid", y)))'
new = 'g.v("dividends_paid", y))'
tests = ["tests/test_graham.py"]
note = "an untagged dividend line is a gap instead of none paid"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = 'ending.value * 3 >= first.value * 4'
new = 'ending.value * 3 > first.value * 4'
tests = ["tests/test_graham.py"]
note = "exactly a third of growth does not pass"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = '    if first.value <= 0:'
new = '    if first.value < 0:'
tests = ["tests/test_graham.py"]
note = "growth from a zero EPS is measured"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = 'per3.value <= PER_MAX'
new = 'per3.value < PER_MAX'
tests = ["tests/test_graham.py"]
note = "a PER of exactly 15 does not pass"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = '    if per3.status == Status.NOT_MEANINGFUL:  # losses: "PER <= 15" is not met'
new = '    if False:  # losses'
tests = ["tests/test_graham.py"]
note = "a loss-making company has an unknown PER instead of a failed one"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = 'pb.value <= PB_MAX'
new = 'pb.value < PB_MAX'
tests = ["tests/test_graham.py"]
note = "a P/B of exactly 1.5 goes to the product"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = 'PB_MAX = Decimal("1.5")'
new = 'PB_MAX = Decimal("1.6")'
tests = ["tests/test_graham.py"]
note = "the P/B limit is 1.6"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = 'product <= PER_PB_MAX'
new = 'product < PER_PB_MAX'
tests = ["tests/test_graham.py"]
note = "a product of exactly 22.5 does not pass"

[[mutation]]
task = 11
file = "src/valor/metrics/graham.py"
old = '    if m.guard:'
new = '    if False:'
tests = ["tests/test_graham.py"]
note = "the PER is computed over an unchecked share count"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 11
```

Esperado: 19 líneas `KILLED   task 11: …` (las 3 de la 11A y estas 16; entre ellas `KILLED   task 11: the size edge is exclusive`) y ninguna que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add src/valor/metrics/graham.py src/valor/cli.py tests/test_graham.py tests/test_graham_cli.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: the seven defensive criteria of Graham and valor graham"
```

---

### Task 12: `valor latest`, el último periodo con el trimestre, el acumulado y los doce últimos meses

Todo lo que pide la sección «Latest period» de la spec, a partir de las cifras intermedias que la Tarea 3 del Plan 1 guarda aparte (`Store.facts(..., interim=True)`), sin tocar la red: el informe intermedio más reciente tras el último anual, el trimestre frente al mismo trimestre del año anterior, el acumulado del año frente al acumulado del año anterior, los doce últimos meses (LTM), el balance a la fecha del intermedio y los ratios a precio de hoy sobre LTM como variante. Nada se anualiza nunca.

Decisiones fuera de la spec (anotadas en el plan):

1. **Qué es «el último periodo».** La fecha de fin más reciente entre las cifras de flujo intermedias con valor; los meses acumulados son el plazo más largo que acaba ese día (3, 6 o 9). En un primer trimestre el trimestre y el acumulado son la misma cosa y solo se muestra el trimestre (`year_to_date` es `null`).
2. **Trimestre suelto.** Es el declarado (la cuenta de resultados de un 10-Q trae el trimestre) o, si no existe (el flujo de caja de un 10-Q solo trae acumulados), la diferencia entre el acumulado y el acumulado anterior (9M − 6M), con la nota `derived:9m-6m`. «Misma base» significa mismo concepto XBRL, misma unidad y mismo inicio de periodo; si no, `derived_basis_differs:<motivo>`, y si falta el acumulado anterior, `derived_needs:<N>_months_to_date`. Nunca se estima ni se anualiza.
3. **Comparable del año anterior.** El periodo de la misma longitud cuyo final cae a ±7 días del final actual menos 365 días (un año de 52/53 semanas mueve sus fechas); el acumulado anterior de una derivación, a ±10 días de 91 días antes.
4. **LTM** = último ejercicio + acumulado actual − acumulado del año anterior, solo si los tres tienen el mismo concepto y la misma unidad, si el acumulado empieza a menos de 8 días del cierre del último ejercicio (`interim_does_not_follow_the_last_annual`) y si ningún cambio de base contable del registro (`basis_events`) empieza en el ejercicio del intermedio y toca esa línea (`ltm_basis_differs:basis_break:<id>`). Lleva la marca de intermedio (no auditado). Una línea que el emisor no informa en ninguno de los tres (los intangibles activados) cuenta 0, como en la serie anual.
5. **Capex y FCF.** Capex = PP&E + intangibles activados (positivo); «FCF antes de la separación» = caja operativa − capex. No resta el principal de arrendamientos (un 10-Q casi nunca lo etiqueta por separado) y no estima capex de mantenimiento, como pide la spec.
6. **Identidades en el intermedio.** Las mismas de la serie anual, ejecutadas sobre el acumulado con el balance y sobre el trimestre; un estado que falla marca sus cifras `✓!`. `cf_cash_roll` queda siempre `not_checked` (no hay caja de cierre del año anterior en ese conjunto) y se dice.
7. **Ratios sobre LTM.** Capitalización / beneficio atribuible LTM (no precio / BPA LTM, que mezclaría cifras por acción con posibles splits), VE ajustado con el balance del intermedio / EBIT LTM y rentabilidad por FCF LTM sobre ese VE. Sin cotización, cada uno dice por qué falta.

**Files:**
- Create: `src/valor/latest.py`, `tests/test_latest.py`, `tests/test_latest_cli.py`
- Modify: `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Grid`, `Val`, `calc`, `div`, `from_fact`, `missing`, `assumed_zero` (`calc.py`); `check_integrity` (`integrity.py`); `financial_debt`, `liquid`, `net_debt` (`metrics/blocks.py`); `current_ratio` (`metrics/ratios.py`); `build_market`, `adjusted_ev` (`metrics/market.py`); `AnalysisError` (`analysis.py`); `months_of` (`interim.py`); `Store.facts(..., interim=True)` y `Context.chart`/`mapping` (Plan 1); `_fx_book`, `_resolve_stored` (`cli.py`).
- Produces: `latest(company, annual, interim, quote, fx, chart, mapping, *, today) -> dict` con `available`, y si es `true`: `report`, `quarter`, `year_to_date`, `ltm`, `balance_sheet`, `market`, `identities`, `note`; `NO_INTERIM`; `valor latest <empresa>`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_latest.py`:

```python
from datetime import date
from decimal import Decimal

import pytest
from metric_support import facts_of

from valor.analysis import AnalysisError
from valor.chart import load_us_gaap
from valor.fx import FxBook
from valor.interim import months_of
from valor.latest import NO_INTERIM, latest
from valor.model import Fact, Flag, Source, Status
from valor.store import Company, QuoteRow

D = Decimal
CHART, MAPPING = load_us_gaap()
TODAY = date(2022, 10, 21)
PERIODS = {  # a calendar-year company in its third quarter of 2022
    "Q": ("2022-07-01", "2022-09-30"), "PQ": ("2021-07-01", "2021-09-30"),
    "H": ("2022-01-01", "2022-06-30"), "PH": ("2021-01-01", "2021-06-30"),
    "N": ("2022-01-01", "2022-09-30"), "PN": ("2021-01-01", "2021-09-30"),
    "Q1": ("2022-01-01", "2022-03-31"), "PQ1": ("2021-01-01", "2021-03-31")}
REPORTED = {  # line -> period -> value. Cash flows are year to date only, as in a 10-Q.
    "revenue": {"Q": 120, "PQ": 100, "N": 330, "PN": 290},
    "gross_profit": {"Q": 48, "PQ": 40, "N": 130, "PN": 110},
    "cost_of_sales": {"Q": 72, "PQ": 60, "N": 200, "PN": 180},
    "ebit": {"Q": 18, "PQ": 15, "N": 50, "PN": 45},
    "net_profit_attrib": {"Q": 12, "PQ": 9, "N": 30, "PN": 28},
    "cfo": {"N": 80, "H": 50, "PN": 55, "PH": 35},
    "capex_ppe": {"N": -27, "H": -15, "PN": -21, "PH": -12}}
BALANCE = {"cash": 100, "st_debt": 20, "lt_debt": 50, "total_current_assets": 300,
           "total_current_liabilities": 150, "total_assets": 701, "total_liabilities": 399,
           "total_equity": 302, "total_liabilities_and_equity": 701}
COVER = {"status": "ok", "shares": "100", "as_of": "2022-10-15"}


def flow(line, period, value, *, fiscal_year=2022, concept=None, **detail):
    start, end = PERIODS[period]
    months = months_of(date.fromisoformat(start), date.fromisoformat(end))
    return Fact("c", line, fiscal_year, end, Source.SEC_XBRL, Status.OFFICIAL, period_start=start,
                value=D(value), unit="USD", currency="USD", document="0000000000-22-000003",
                concept=concept or f"us-gaap:{line}", flags=(Flag.INTERIM,),
                detail={"months": months, "cumulative": months > 3, "form": "10-Q",
                        "filing_fp": "Q3", "filed": "2022-08-01", **detail})


def instant(line, value, *, end="2022-09-30"):
    return Fact("c", line, 2022, end, Source.SEC_XBRL, Status.OFFICIAL, value=D(value),
                unit="USD", currency="USD", document="0000000000-22-000003",
                concept=f"us-gaap:{line}", flags=(Flag.INTERIM,),
                detail={"form": "10-Q", "filing_fp": "Q3", "filed": "2022-08-01"})


def interim(patch=None):
    """The reported world, with ``patch`` replacing a (line, period) value or dropping it (None)."""
    table = {line: dict(by) for line, by in REPORTED.items()}
    for (line, period), value in (patch or {}).items():
        if value is None:
            table[line].pop(period, None)
        else:
            table[line][period] = value
    return [flow(line, period, value) for line, by in table.items() for period, value in by.items()]


def annual(years=(2019, 2020, 2021)):
    return facts_of({
        "revenue": [350, 380, 400], "gross_profit": [140, 150, 160], "ebit": [50, 55, 60],
        "net_profit_attrib": [35, 38, 40], "cfo": [60, 65, 70], "capex_ppe": [-18, -19, -20]},
        years=list(years))


def company(**detail):
    return Company("c", "Synth", ticker="SYN", currency="USD", fetched_on="2026-10-21",
                   detail={"cover_count": COVER, "share_count_check": "ok",
                           "last_annual": {"filed": "2022-02-15"}, **detail})


def quote(price="10"):
    return QuoteRow("c", "2022-10-21T10:00:00", "manual", D(price), "USD", "2022-10-20", None,
                    {"reason": None})


def run(facts=None, *, yearly=None, comp=None, balance=True, price="10"):
    rows = interim() if facts is None else facts
    if balance:
        rows = [*rows, *(instant(line, v) for line, v in BALANCE.items())]
    return latest(comp or company(), yearly or annual(), rows, quote(price), FxBook({}), CHART,
                  MAPPING, today=TODAY)


def line(out, section, name, side="current"):
    return out[section]["lines"][name][side]


def test_without_interim_figures_the_section_is_one_line():
    out = latest(company(), annual(), [], None, FxBook({}), CHART, MAPPING, today=TODAY)
    assert out == {"company": "Synth", "currency": "USD", "available": False, "note": NO_INTERIM}
    only_a_balance = latest(company(), annual(), [instant("cash", 5)], None, FxBook({}), CHART,
                            MAPPING, today=TODAY)
    assert only_a_balance["available"] is False


def test_a_company_without_annual_figures_is_an_error():
    with pytest.raises(AnalysisError, match="no annual figures"):
        latest(company(), [], interim(), None, FxBook({}), CHART, MAPPING, today=TODAY)


def test_the_report_it_comes_from_is_named():
    out = run()
    assert out["available"] is True
    assert out["report"] == {"period_end": "2022-09-30", "fiscal_year": 2022, "months_to_date": 9,
                             "form": "10-Q", "filing_fp": "Q3", "filed": "2022-08-01",
                             "document": "0000000000-22-000003"}


def test_the_quarter_against_the_same_quarter_of_the_prior_year():
    out = run()
    assert out["quarter"]["period"] == {"months": 3, "end": "2022-09-30", "start": "2022-07-01"}
    assert out["quarter"]["prior_period"] == {"months": 3, "end": "2021-09-30",
                                              "start": "2021-07-01"}
    revenue = out["quarter"]["lines"]["revenue"]
    assert (revenue["current"]["value"], revenue["prior"]["value"]) == (D(120), D(100))
    assert revenue["change"]["value"] == D("0.2")
    assert revenue["current"]["mark"] == "✓" and revenue["current"]["flags"] == ["interim"]
    assert line(out, "quarter", "gross_profit_margin")["value"] == D("0.4")


def test_the_year_to_date_against_the_prior_year_to_date():
    out = run()
    assert out["year_to_date"]["period"]["months"] == 9
    revenue = out["year_to_date"]["lines"]["revenue"]
    assert (revenue["current"]["value"], revenue["prior"]["value"]) == (D(330), D(290))
    assert revenue["change"]["value"].quantize(D("0.000001")) == D("0.137931")  # 40 / 290
    assert out["year_to_date"]["lines"]["ebit"]["change"]["value"].quantize(D("0.0001")) == D("0.1111")


def test_a_cash_flow_quarter_is_the_difference_of_two_year_to_date_figures_and_says_so():
    out = run()
    cfo = out["quarter"]["lines"]["cfo"]
    assert (cfo["current"]["value"], cfo["prior"]["value"]) == (D(30), D(20))  # 80-50 and 55-35
    assert cfo["current"]["notes"] == ["derived:9m-6m"] and cfo["change"]["value"] == D("0.5")
    assert line(out, "quarter", "capex")["value"] == D(12)  # (-27) - (-15), spent
    assert line(out, "quarter", "capex", "prior")["value"] == D(9)
    assert line(out, "quarter", "fcf_before_split")["value"] == D(18)  # 30 - 12
    assert line(out, "quarter", "fcf_before_split", "prior")["value"] == D(11)  # 20 - 9
    assert "notes" not in line(out, "quarter", "revenue")  # a reported quarter is not derived


def test_the_quarter_is_not_derived_when_the_two_figures_come_on_different_bases():
    other = flow("cfo", "H", 50, concept="us-gaap:NetCashProvidedByUsedInContinuingOperations")
    rows = [*interim({("cfo", "H"): None}), other]
    got = line(run(rows), "quarter", "cfo")
    assert got["value"] is None and got["reason"].startswith("derived_basis_differs:concept:")


def test_the_quarter_is_not_derived_without_the_previous_year_to_date():
    out = run(interim({("cfo", "H"): None}))
    assert line(out, "quarter", "cfo")["reason"] == "derived_needs:6_months_to_date"
    assert line(out, "quarter", "cfo", "prior")["value"] == D(20)  # the prior year has both
    assert out["year_to_date"]["lines"]["cfo"]["current"]["value"] == D(80)  # as reported


def test_the_last_twelve_months_are_the_last_year_plus_the_year_to_date_minus_the_prior_one():
    ltm = run()["ltm"]
    assert ltm["period"] == {"start": "2021-10-01", "end": "2022-09-30"}
    got = {name: v["value"] for name, v in ltm["lines"].items()}
    assert got == {"revenue": D(440), "gross_profit": D(180), "ebit": D(65),
                   "net_profit_attrib": D(42), "cfo": D(95), "capex": D(26),
                   "fcf_before_split": D(69)}
    assert ltm["lines"]["revenue"]["notes"] == ["ltm:fy+ytd-prior_ytd"]
    assert ltm["lines"]["revenue"]["flags"] == ["interim"]  # unaudited figures are in it


def test_the_last_twelve_months_need_all_three_pieces():
    out = run(interim({("revenue", "PN"): None}))
    assert out["ltm"]["lines"]["revenue"]["reason"] == (
        "ltm_needs:last_fiscal_year,year_to_date,prior_year_to_date")
    assert out["ltm"]["lines"]["ebit"]["value"] == D(65)  # the other lines are not affected


def test_the_last_twelve_months_are_refused_across_a_concept_change():
    other = flow("revenue", "N", 330, concept="us-gaap:SalesRevenueNet")
    out = run([*interim({("revenue", "N"): None}), other])
    assert out["ltm"]["lines"]["revenue"]["reason"].startswith("ltm_basis_differs:concept:")
    assert out["year_to_date"]["lines"]["revenue"]["current"]["value"] == D(330)  # as reported


def test_the_last_twelve_months_are_refused_across_an_accounting_basis_break():
    event = {"id": "asc842", "first_fiscal_year": 2022, "lines": ["ebit"]}
    out = run(comp=company(basis_events=[event]))
    assert out["ltm"]["lines"]["ebit"]["reason"] == "ltm_basis_differs:basis_break:asc842"
    assert out["ltm"]["lines"]["revenue"]["value"] == D(440)


def test_the_last_twelve_months_are_refused_when_the_interim_does_not_follow_the_last_annual():
    out = run(yearly=annual(years=(2018, 2019, 2020)))  # the last annual ends in 2020
    lines = out["ltm"]["lines"]
    assert lines["revenue"]["reason"] == "interim_does_not_follow_the_last_annual"
    assert all(v["value"] is None and "interim_does_not_follow_the_last_annual" in v["reason"]
               for v in lines.values())


def test_a_first_quarter_is_never_scaled_up_and_is_its_own_year_to_date():
    rows = [flow("revenue", "Q1", 105), flow("revenue", "PQ1", 95)]
    out = run(rows, balance=False)
    assert out["year_to_date"] is None and out["report"]["months_to_date"] == 3
    assert line(out, "quarter", "revenue")["value"] == D(105)
    assert out["ltm"]["lines"]["revenue"]["value"] == D(410)  # 400 + 105 - 95, not 4 x 105
    assert out["ltm"]["lines"]["cfo"]["reason"].startswith("ltm_needs:")


def test_the_balance_sheet_is_the_interim_one_and_flagged():
    sheet = run()["balance_sheet"]
    assert sheet["date"] == "2022-09-30"
    assert sheet["financial_debt"]["value"] == D(70) and sheet["liquid"]["value"] == D(100)
    assert sheet["net_debt"]["value"] == D(-30) and sheet["current_ratio"]["value"] == D(2)
    assert sheet["net_debt"]["flags"] == ["interim"]
    none = run(balance=False)["balance_sheet"]
    assert none == {"date": "2022-09-30", "reason": "no_interim_balance_sheet"}


def test_the_accounting_identities_run_on_the_interim_statements():
    results = {(i["period"], i["identity"]): i["outcome"] for i in run()["identities"]}
    assert results[("year_to_date", "bs_balance")] == "pass"
    assert results[("year_to_date", "is_gross_profit")] == "pass"  # 130 = 330 - 200
    assert results[("quarter", "is_gross_profit")] == "pass"  # 48 = 120 - 72
    assert results[("year_to_date", "cf_net_change")] == "not_checked"


def test_a_statement_that_fails_an_identity_marks_its_figures():
    rows = interim()
    broken = {**BALANCE, "total_liabilities_and_equity": 717}
    rows += [instant(name, v) for name, v in broken.items()]
    out = latest(company(), annual(), rows, None, FxBook({}), CHART, MAPPING, today=TODAY)
    results = {(i["period"], i["identity"]): i["outcome"] for i in out["identities"]}
    assert results[("year_to_date", "bs_balance")] == "fail"
    assert out["balance_sheet"]["total_assets"]["mark"] == "✓!"
    assert out["balance_sheet"]["net_debt"]["mark"] == "✓!"
    assert line(out, "quarter", "revenue")["mark"] == "✓"  # the income statement is fine


def test_the_current_price_ratios_on_the_last_twelve_months_use_the_interim_balance_sheet():
    market = run()["market"]
    assert market["market_cap"]["value"] == D(1000) and market["market_cap"]["mark"] == "Q"
    assert market["adjusted_ev"]["value"] == D(970)  # 1000 + 70 of debt - 100 of cash
    assert market["adjusted_ev"]["detail"]["lag_months"] == "0.7"
    assert market["per_cap_ltm"]["value"].quantize(D("0.0001")) == D("23.8095")  # 1000 / 42
    assert market["ev_ebit_ltm"]["value"].quantize(D("0.0001")) == D("14.9231")  # 970 / 65
    assert market["fcf_yield_ltm"]["value"].quantize(D("0.0001")) == D("0.0711")  # 69 / 970


def test_without_a_quote_the_market_ratios_say_why():
    out = latest(company(), annual(), interim(), None, FxBook({}), CHART, MAPPING, today=TODAY)
    assert out["market"]["per_cap_ltm"]["reason"] == "missing_input:price(quote_not_stored)"
    assert out["ltm"]["lines"]["revenue"]["value"] == D(440)  # the rest does not depend on a price
```

Fichero `tests/test_latest_cli.py`:

```python
import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest

import valor.quote as market
from valor.cli import main

from factories import seed_acme


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    ticks = iter(range(1, 100))
    monkeypatch.setattr(market, "now",
                        lambda: datetime(2026, 10, 21, 10, 0, next(ticks), tzinfo=UTC))


def env_for(tmp_path, *, interim):
    seed_acme(tmp_path / "data" / "cache", interim=interim)
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def test_latest_needs_a_fetched_company(capsys, tmp_path):
    code, out = run(capsys, env_for(tmp_path, interim=True), "latest", "ACME")
    assert code == 1 and out["error"] == "not_fetched"


def test_latest_says_in_one_line_when_there_is_no_interim_report(capsys, tmp_path):
    env = env_for(tmp_path, interim=False)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "latest", "ACME")
    assert code == 0 and out["available"] is False
    assert out["note"] == "no interim report after the last annual report"


def test_latest_reads_the_stored_quarters_of_the_synthetic_company(capsys, tmp_path):
    env = env_for(tmp_path, interim=True)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "latest", "ACME")
    assert code == 0 and out["available"] is True
    assert out["report"]["period_end"] == "2022-06-30" and out["report"]["filing_fp"] == "Q3"
    revenue = out["quarter"]["lines"]["revenue"]
    assert (Decimal(revenue["current"]["value"]), Decimal(revenue["prior"]["value"])) == (
        Decimal(33_000_000), Decimal(30_000_000))
    ytd = out["year_to_date"]["lines"]["revenue"]
    assert (Decimal(ytd["current"]["value"]), Decimal(ytd["prior"]["value"])) == (
        Decimal(94_000_000), Decimal(85_000_000))
    # 120 M of the last fiscal year + 94 M - 85 M; nothing is annualised
    assert Decimal(out["ltm"]["lines"]["revenue"]["value"]) == Decimal(129_000_000)
    assert out["ltm"]["lines"]["ebit"]["reason"].startswith("ltm_needs:")
    assert Decimal(out["balance_sheet"]["total_assets"]["value"]) == Decimal(600_000_000)
    assert out["balance_sheet"]["total_assets"]["flags"] == ["interim"]
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_latest.py tests/test_latest_cli.py -q -x
```

Esperado: error de recolección con `ModuleNotFoundError: No module named 'valor.latest'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/latest.py`:

```python
"""The latest period: the most recent interim report after the last annual one.

Pure: it takes the stored annual and interim facts, the latest stored quote and the stored
exchange rates, and returns a JSON-ready dict. Interim figures are never mixed into the 10-year
series (they come from ``Store.facts(..., interim=True)``) and nothing here is annualised: a
quarter is the reported one or the difference of two year-to-date figures of the same basis, and
the last twelve months are the last fiscal year plus the current year-to-date minus the prior
one, only when all three come on the same basis. Everything that cannot be had says why.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta
from typing import Any

from valor.analysis import AnalysisError
from valor.calc import Grid, Val, assumed_zero, calc, div, from_fact, missing
from valor.chart import Chart, Mapping
from valor.fx import FxBook
from valor.integrity import check_integrity
from valor.metrics import blocks, ratios
from valor.metrics import market as mk
from valor.model import Fact, Flag
from valor.store import Company, QuoteRow

NO_INTERIM = "no interim report after the last annual report"
NOT_REPORTED = "not_reported_in_period"
QUARTER = 3  # months
YEAR = timedelta(days=365)
QUARTER_DAYS = timedelta(days=91)
SAME_PERIOD_DAYS = 7  # a 52/53-week year moves its period ends by up to a week
PREVIOUS_QUARTER_DAYS = 10
FOLLOWS_DAYS = 7  # the year-to-date starts the day after the last balance sheet date, give or take
FLOWS = ("revenue", "gross_profit", "ebit", "net_profit_attrib", "cfo")
SYNTHETIC_YEAR = 1  # the key under which one interim period is run through the annual functions


def _interim(val: Val) -> Val:
    return replace(val, flags=val.flags | {Flag.INTERIM})


def _day(text: str) -> date:
    return date.fromisoformat(text)


class Index:
    """The interim flows by line and length in months."""

    def __init__(self, facts: list[Fact]):
        self.flows: dict[tuple[str, int], list[Fact]] = defaultdict(list)
        for f in facts:
            if f.period_start is not None:
                self.flows[(f.line_item, f.detail["months"])].append(f)

    def near(self, line: str, months: int, target: date, tolerance: int) -> Fact | None:
        found = [f for f in self.flows.get((line, months), [])
                 if abs((_day(f.period_end) - target).days) <= tolerance]
        return min(found, key=lambda f: abs((_day(f.period_end) - target).days)) if found else None


def _basis_difference(a: Fact, b: Fact) -> str | None:
    if a.concept != b.concept:
        return f"concept:{a.concept}!={b.concept}"
    if a.unit != b.unit:
        return f"unit:{a.unit}!={b.unit}"
    return None


class Slice:
    """One column: the standalone quarter or the year-to-date, of this year or of the last."""

    def __init__(self, ix: Index, kind: str, side: str, end: date, ytd: int):
        self.ix, self.kind, self.side, self.ytd = ix, kind, side, ytd
        self.months = QUARTER if kind == "quarter" else ytd
        self.end = end - YEAR if side == "prior" else end
        self.tolerance = SAME_PERIOD_DAYS if side == "prior" else 0

    def fact(self, line: str) -> Fact | None:
        return self.ix.near(line, self.months, self.end, self.tolerance)

    def get(self, line: str) -> Val:
        name = f"{line}[{self.kind}:{self.side}]"
        found = self.fact(line)
        if found is not None:
            return from_fact(found, name)
        if self.kind == "quarter" and self.ytd > QUARTER:
            return self._derived(line, name)
        return missing(name, NOT_REPORTED)

    def _derived(self, line: str, name: str) -> Val:
        """The quarter as year-to-date minus the previous year-to-date, on one basis only."""
        whole = self.ix.near(line, self.ytd, self.end, self.tolerance)
        if whole is None:
            return missing(name, NOT_REPORTED)
        part = self.ix.near(line, self.ytd - QUARTER, self.end - QUARTER_DAYS,
                            PREVIOUS_QUARTER_DAYS)
        if part is None:
            return missing(name, f"derived_needs:{self.ytd - QUARTER}_months_to_date")
        why = _basis_difference(whole, part)
        if why is None and whole.period_start != part.period_start:
            why = "period_start"
        if why:
            return missing(name, f"derived_basis_differs:{why}")
        return calc(name, lambda a, b: a - b, from_fact(whole), from_fact(part),
                    notes=[f"derived:{self.ytd}m-{self.ytd - QUARTER}m"])

    def described(self) -> dict[str, Any]:
        found = next((f for line in FLOWS if (f := self.fact(line)) is not None), None)
        return {"months": self.months, "end": self.end.isoformat(),
                "start": found.period_start if found else None}


def _optional(val: Val) -> Val:
    """A line the period does not report is none, as in the annual series (``Grid.opt``)."""
    return assumed_zero(val.name, val.name) if val.reason == NOT_REPORTED else val


def capex(s: Slice) -> Val:
    return calc(f"capex[{s.kind}:{s.side}]", lambda ppe, intangibles: -ppe - intangibles,
                s.get("capex_ppe"), _optional(s.get("capex_intangibles")))


def fcf_before_split(s: Slice) -> Val:
    return calc(f"fcf_before_split[{s.kind}:{s.side}]", lambda cfo, spent: cfo - spent,
                s.get("cfo"), capex(s))


def _margin(name: str, part: Val, revenue: Val) -> Val:
    return calc(name, lambda a, b: div(a, b, "revenue"), part, revenue)


def figures(s: Slice) -> dict[str, Val]:
    out = {line: s.get(line) for line in FLOWS}
    out["capex"], out["fcf_before_split"] = capex(s), fcf_before_split(s)
    return out


def margins(s: Slice, shown: dict[str, Val]) -> dict[str, Val]:
    return {f"{line}_margin": _margin(f"{line}_margin[{s.kind}:{s.side}]", shown[line],
                                      shown["revenue"])
            for line in ("gross_profit", "ebit", "net_profit_attrib")}


def _change(name: str, current: Val, prior: Val) -> Val:
    return calc(f"{name}_change", lambda c, p: div(c - p, p, f"{name}_prior"), current, prior)


def comparison(current: Slice, prior: Slice) -> dict[str, Any]:
    now, before = figures(current), figures(prior)
    lines = {k: {"current": now[k].as_dict(), "prior": before[k].as_dict(),
                 "change": _change(k, now[k], before[k]).as_dict()} for k in now}
    ratio_now, ratio_before = margins(current, now), margins(prior, before)
    lines.update({k: {"current": ratio_now[k].as_dict(), "prior": ratio_before[k].as_dict()}
                  for k in ratio_now})
    return {"period": current.described(), "prior_period": prior.described(), "lines": lines}


def _ltm_period(current: Slice, prior: Slice) -> dict[str, Any]:
    return {"start": (prior.end + timedelta(days=1)).isoformat(), "end": current.end.isoformat()}


def ltm_line(line: str, annual: Fact | None, annual_val: Val, current: Slice, prior: Slice,
             events: list[dict[str, Any]], fiscal_year: int, follows: str | None,
             optional: bool = False) -> Val:
    """Last fiscal year + current year-to-date - prior year-to-date, or the reason it cannot be
    had. A line the filer does not report anywhere (``optional``) is none, as in the annual series."""
    name = f"{line}[ltm]"
    now, before = current.fact(line), prior.fact(line)
    reported = [f for f in (annual, now, before) if f is not None]
    if optional and not reported:
        return assumed_zero(name, name)
    if follows:
        return missing(name, follows)
    if len(reported) < 3 and not optional:
        return missing(name, "ltm_needs:last_fiscal_year,year_to_date,prior_year_to_date")
    for other in reported[1:]:
        if why := _basis_difference(reported[0], other):
            return missing(name, f"ltm_basis_differs:{why}")
    for event in events:
        if event["first_fiscal_year"] == fiscal_year and line in event["lines"]:
            return missing(name, f"ltm_basis_differs:basis_break:{event['id']}")
    return calc(name, lambda fy, ytd, before_ytd: fy + ytd - before_ytd, annual_val,
                from_fact(now) if now else assumed_zero(name, name),
                from_fact(before) if before else assumed_zero(name, name),
                notes=["ltm:fy+ytd-prior_ytd"])


def _rekeyed(facts: list[Fact]) -> list[Fact]:
    return [replace(f, fiscal_year=SYNTHETIC_YEAR,
                    flags=tuple(x for x in f.flags if x != Flag.INTERIM)) for f in facts]


def check_period(name: str, facts: list[Fact], chart: Chart, mapping: Mapping
                 ) -> tuple[dict[int, Fact], list[dict[str, Any]]]:
    """The accounting identities of one interim period; a statement that fails marks its
    figures ``official_inconsistent`` exactly as in the annual series."""
    marked, results = check_integrity(_rekeyed(facts), chart, mapping)
    swap = {id(f): replace(f, status=m.status, detail={**f.detail, **m.detail})
            for f, m in zip(facts, marked, strict=True) if m.status != f.status}
    return swap, [{"period": name, "identity": r.identity, "outcome": r.outcome,
                   "detail": r.detail} for r in results]


def _balance(facts: list[Fact], end: date) -> tuple[Grid, list[Fact]] | None:
    at = [f for f in facts if f.period_start is None and f.period_end == end.isoformat()]
    return (Grid(_rekeyed(at)), at) if at else None


def balance_sheet(grid: Grid | None, end: date) -> dict[str, Any]:
    if grid is None:
        return {"date": end.isoformat(), "reason": "no_interim_balance_sheet"}
    y = SYNTHETIC_YEAR
    shown: dict[str, Callable[[Grid, int], Val]] = {
        "financial_debt": blocks.financial_debt, "liquid": blocks.liquid,
        "net_debt": blocks.net_debt, "current_ratio": ratios.current_ratio,
        "total_assets": lambda g, year: g.v("total_assets", year)}
    return {"date": end.isoformat(),
            **{k: _interim(fn(grid, y)).as_dict() for k, fn in shown.items()}}


def market_ltm(company: Company, quote: QuoteRow | None, fx: FxBook, today: date,
               grid: Grid | None, ltm: dict[str, Val]) -> dict[str, Any]:
    """The current-price ratios on the last twelve months, with the interim balance sheet."""
    m = mk.build_market(company, quote, fx, today)
    ev = (mk.adjusted_ev(grid, SYNTHETIC_YEAR, m) if grid is not None
          else missing("adjusted_ev", "no_interim_balance_sheet"))
    out = {
        "market_cap": m.cap,
        "per_cap_ltm": calc("per_cap_ltm", lambda cap, profit: div(cap, profit, "net_profit_ltm"),
                            m.cap, ltm["net_profit_attrib"]),
        "adjusted_ev": ev,
        "ev_ebit_ltm": calc("ev_ebit_ltm", lambda value, ebit: div(value, ebit, "ebit_ltm"),
                            ev, ltm["ebit"]),
        "fcf_yield_ltm": calc("fcf_yield_ltm", lambda flow, value: div(flow, value, "adjusted_ev"),
                              ltm["fcf_before_split"], ev)}
    return {"per_share_guard": m.guard, "shares": m.shares.as_dict(),
            **{k: v.as_dict() for k, v in out.items()}}


def latest(company: Company, annual: list[Fact], interim: list[Fact], quote: QuoteRow | None,
           fx: FxBook, chart: Chart, mapping: Mapping, *, today: date) -> dict[str, Any]:
    g = Grid(annual, (company.detail or {}).get("basis_events", ()))
    if not g.years:
        raise AnalysisError("no_data", f"{company.name} has no annual figures stored")
    head: dict[str, Any] = {"company": company.name, "currency": company.currency}
    interim = [f for f in interim if Flag.INTERIM in f.flags]
    valued = [f for f in interim if f.period_start is not None and f.value is not None]
    if not valued:
        return {**head, "available": False, "note": NO_INTERIM}
    end = max(_day(f.period_end) for f in valued)
    months = {f.detail["months"] for f in valued if _day(f.period_end) == end}
    ytd = max(months)

    # identities first: a failing statement marks its figures before anything is read from them
    at_end = [f for f in interim if _day(f.period_end) == end]
    period_checks = [("year_to_date", [f for f in at_end if f.period_start is None
                                       or f.detail.get("months") == ytd])]
    if ytd > QUARTER:
        period_checks.append(("quarter", [f for f in at_end if f.detail.get("months") == QUARTER]))
    swap: dict[int, Fact] = {}
    identities: list[dict[str, Any]] = []
    for name, facts in period_checks:
        changed, results = check_period(name, facts, chart, mapping)
        swap.update(changed)
        identities += results
    interim = [swap.get(id(f), f) for f in interim]

    ix = Index(interim)
    slices = {(kind, side): Slice(ix, kind, side, end, ytd)
              for kind in ("quarter", "ytd") for side in ("current", "prior")}
    now_q, before_q = slices["quarter", "current"], slices["quarter", "prior"]
    now_y, before_y = slices["ytd", "current"], slices["ytd", "prior"]
    report = next(f for f in valued if _day(f.period_end) == end)

    last = g.years[-1]
    annual_by = {(f.line_item, f.fiscal_year): f for f in annual}
    first_start = next((f.period_start for f in valued if _day(f.period_end) == end
                        and f.detail["months"] == ytd), None)
    last_end_text = g.period_end(last)
    assert last_end_text is not None
    last_end = _day(last_end_text)
    follows = None
    if first_start is None or not 0 < (_day(first_start) - last_end).days <= FOLLOWS_DAYS:
        follows = "interim_does_not_follow_the_last_annual"
    events = list((company.detail or {}).get("basis_events", ()))

    def ltm_of(line: str, optional: bool = False) -> Val:
        found = annual_by.get((line, last))
        found = found if found is not None and found.value is not None else None
        value = g.opt(line, last) if optional else g.v(line, last)
        return ltm_line(line, found, value, now_y, before_y, events, report.fiscal_year, follows,
                        optional)

    ltm = {line: ltm_of(line) for line in FLOWS}
    ltm["capex"] = calc("capex[ltm]", lambda ppe, intangibles: -ppe - intangibles,
                        ltm_of("capex_ppe"), ltm_of("capex_intangibles", optional=True))
    ltm["fcf_before_split"] = calc("fcf_before_split[ltm]", lambda cfo, spent: cfo - spent,
                                   ltm["cfo"], ltm["capex"])
    balance = _balance(interim, end)
    grid = balance[0] if balance else None
    ltm_views = {k: v.as_dict() for k, v in ltm.items()}
    return {
        **head, "available": True,
        "report": {"period_end": end.isoformat(), "fiscal_year": report.fiscal_year,
                   "months_to_date": ytd, **{k: report.detail.get(k) for k in
                                              ("form", "filing_fp", "filed")},
                   "document": report.document},
        "quarter": comparison(now_q, before_q),
        "year_to_date": comparison(now_y, before_y) if ytd > QUARTER else None,
        "ltm": {"period": _ltm_period(now_y, before_y), "lines": ltm_views},
        "balance_sheet": balance_sheet(grid, end),
        "market": market_ltm(company, quote, fx, today, grid, ltm),
        "identities": identities,
        "note": "Interim figures are unaudited. Nothing is annualised: a quarter is the reported "
                "one or year-to-date minus the previous year-to-date, and the last twelve months "
                "are the last fiscal year plus the year-to-date minus the prior year-to-date.",
    }
```

En `src/valor/cli.py`, sustituye:

```python
from valor.marks import NO_VALUE, legend, mark
```

por:

```python
from valor.latest import latest
from valor.marks import NO_VALUE, legend, mark
```

En `src/valor/cli.py`, sustituye:

```python
# ---- entry point -----------------------------------------------------------------------------
```

por:

```python
def cmd_latest(ctx: Context, args: argparse.Namespace) -> None:
    """Read command: the latest interim period of a fetched company, from stored data only."""
    company = _resolve_stored(ctx, args.company)
    annual = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
    interim = ctx.store.facts(company.company_id, source=Source.SEC_XBRL, interim=True)
    quote = ctx.store.latest_quote(company.company_id)
    try:
        _emit(latest(company, annual, interim, quote, _fx_book(ctx, company, quote), ctx.chart,
                     ctx.mapping, today=market.now().date()))
    except AnalysisError as exc:
        raise CliError(exc.code, str(exc)) from exc


# ---- entry point -----------------------------------------------------------------------------
```

En `src/valor/cli.py`, sustituye:

```python
    s = sub.add_parser("status", help="which companies and years are already fetched")
```

por:

```python
    s = sub.add_parser("latest", help="the latest quarter, year to date and last twelve months")
    s.add_argument("company")
    s.set_defaults(func=cmd_latest)
    s = sub.add_parser("status", help="which companies and years are already fetched")
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1541 passed` y `All checks passed!`.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = 12
file = "src/valor/latest.py"
old = 'lambda a, b: a - b, from_fact(whole)'
new = 'lambda a, b: a + b, from_fact(whole)'
tests = ["tests/test_latest.py"]
note = "the derived quarter adds instead of subtracting"

[[mutation]]
task = 12
file = "src/valor/latest.py"
old = 'why = _basis_difference(whole, part)'
new = 'why = None'
tests = ["tests/test_latest.py"]
note = "a quarter is derived across two bases"

[[mutation]]
task = 12
file = "src/valor/latest.py"
old = 'lambda fy, ytd, before_ytd: fy + ytd - before_ytd'
new = 'lambda fy, ytd, before_ytd: fy + ytd + before_ytd'
tests = ["tests/test_latest.py"]
note = "the last twelve months add the prior year to date"

[[mutation]]
task = 12
file = "src/valor/latest.py"
old = 'if why := _basis_difference(reported[0], other):'
new = 'if False:'
tests = ["tests/test_latest.py"]
note = "the last twelve months mix concepts"

[[mutation]]
task = 12
file = "src/valor/latest.py"
old = 'if event["first_fiscal_year"] == fiscal_year and line in event["lines"]:'
new = 'if False:'
tests = ["tests/test_latest.py"]
note = "the last twelve months cross an accounting basis break"

[[mutation]]
task = 12
file = "src/valor/latest.py"
old = '    if follows:'
new = '    if False:'
tests = ["tests/test_latest.py"]
note = "the last twelve months start from an unrelated annual report"

[[mutation]]
task = 12
file = "src/valor/latest.py"
old = 'self.end = end - YEAR if side == "prior" else end'
new = 'self.end = end'
tests = ["tests/test_latest.py"]
note = "the prior year is the same period"

[[mutation]]
task = 12
file = "src/valor/latest.py"
old = 'if m.status != f.status}'
new = 'if False}'
tests = ["tests/test_latest.py"]
note = "a statement that fails an identity keeps its mark"

[[mutation]]
task = 12
file = "src/valor/latest.py"
old = 'return assumed_zero(val.name, val.name) if val.reason == NOT_REPORTED else val'
new = 'return val'
tests = ["tests/test_latest.py"]
note = "an unreported capex line voids the capex"

[[mutation]]
task = 12
file = "src/valor/latest.py"
old = 'ytd = max(months)'
new = 'ytd = min(months)'
tests = ["tests/test_latest.py"]
note = "the year to date is taken as the shortest period"

[[mutation]]
task = 12
file = "src/valor/latest.py"
old = '<= tolerance]'
new = '<= tolerance + 400]'
tests = ["tests/test_latest.py"]
note = "any period is taken as the comparable one"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 12
```

Esperado: `KILLED   task 12: the derived quarter adds instead of subtracting` y ninguna línea que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add src/valor/latest.py src/valor/cli.py tests/test_latest.py tests/test_latest_cli.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: valor latest with the quarter, year to date and last twelve months"
```

---

### Task 13: `valor compare`, la tabla de competencia en euros

La spec pide, en el apartado Competencia, una tabla cifra contra cifra con el mismo motor para cada empresa: importes absolutos convertidos a EUR (flujos al tipo medio del ejercicio de cada empresa, saldos al tipo de cierre de su balance), ratios sin convertir, el periodo y la cobertura de cada una en la cabecera, y las empresas que el motor no cubre como «no cubierta» con el motivo. Esta tarea construye ese resultado en JSON; la tabla en Markdown es de la Tarea 14.

Decisiones fuera de la spec (anotadas en el plan):

1. **Cada empresa a su último ejercicio**, no a un año común: los periodos difieren (cierres en septiembre o diciembre) y la cabecera lo enseña (`period_end`). Comparar en un año común obligaría a descartar datos o a interpolar.
2. **Importes de mercado** (capitalización, VE ajustado) al tipo de cierre de la **fecha del precio**, no del balance: dependen de la cotización, no del ejercicio. El VE ajustado se calcula en la moneda de la empresa y se convierte entero.
3. **Rentabilidades por FCF** con el FCF normalizado de los 5 últimos años (el par de la spec: ajustado, con arrendamientos y conservador); los demás plazos están en `valor metrics`. El número de años usados va en el `detail` de cada celda.
4. **Una pareja no cubierta** es la que no está en el almacén (`not_fetched`) o cuyo almacén no tiene cifras anuales (`no_data`); el motivo exacto de por qué una pareja financiera o europea no se puede cargar lo ampliarán los planes 5 y 6 (ESEF y PDF) cuando existan esos caminos.
5. **Cobertura** por empresa: primer año, años con datos y líneas del gráfico con valor en el último ejercicio.

**Files:**
- Create: `src/valor/compare.py`, `tests/test_compare.py`, `tests/test_compare_cli.py`
- Modify: `src/valor/metrics/eur.py`, `tests/test_eur.py`, `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `analyse` (`analysis.py`); `flow_eur`, `balance_eur` (`metrics/eur.py`); `build_market`, `adjusted_ev` (`metrics/market.py`); `net_debt` (`metrics/blocks.py`); `fcf` (`metrics/capex.py`); `_fx_book`, `_resolve_stored` (`cli.py`).
- Produces: `at_date_eur(val, currency, on, fx)` en `metrics/eur.py`; en `compare.py`, `Entry(company, facts, quote, fx)`, `compare(entries, not_covered, *, today, years=10) -> dict` con `companies` (cabeceras), `rows` (`id`, `label`, `kind` `amount` o `ratio`, `values` alineados con `companies`), `not_covered` y `notes`; `AMOUNTS`, `RATIOS`; `valor compare <empresa> <par>...`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_compare.py`:

```python
from datetime import date, timedelta
from decimal import Decimal

from metric_support import facts_of

from valor.compare import AMOUNTS, RATIOS, Entry, compare
from valor.fx import FxBook
from valor.store import Company, QuoteRow

D = Decimal
YEARS = [2021, 2022, 2023]
TODAY = date(2024, 1, 15)
COVER = {"status": "ok", "shares": "100", "as_of": "2023-12-15"}


def alternating():
    """52 weekly rows from 4 January 2023, 1 and 2 USD per euro in turn: the average of 2023 is
    1.5, the rate on 20 December (row 50) is 1 and the closing rate of 31 December (row 51) is 2."""
    return FxBook({"USD": [(date(2023, 1, 4) + timedelta(days=7 * k), D(1 + k % 2))
                           for k in range(52)]})


def lines(scale):
    """Constant revenue, so no growth capex: maintenance capex is the capex itself (50)."""
    flat = lambda value: [value] * 3  # noqa: E731
    return facts_of({
        "revenue": flat(1500 * scale), "gross_profit": flat(600 * scale),
        "ebit": flat(300 * scale), "net_profit_attrib": flat(150 * scale),
        "cfo": flat(200 * scale), "capex_ppe": flat(-50 * scale), "ppe_net": flat(500 * scale),
        "dep_ppe": flat(60 * scale), "cash": flat(50 * scale), "st_debt": flat(0),
        "lt_debt": flat(100 * scale), "equity_attrib": flat(900 * scale)}, years=YEARS)


def entry(name, currency, scale=1, *, price="10", fx=None, facts=None):
    company = Company(name.lower(), name, ticker=name, currency=currency, fetched_on="2026-10-21",
                      detail={"cover_count": COVER, "share_count_check": "ok",
                              "last_annual": {"filed": "2024-02-15"}})
    quote = QuoteRow(name.lower(), "2024-01-15T10:00:00", "manual", D(price), currency,
                     "2023-12-20", None, {"reason": None})
    return Entry(company, lines(scale) if facts is None else facts, quote,
                 fx or alternating())


def table(**kw):
    out = compare([entry("AAA", "USD"), entry("BBB", "EUR", price="20")], [], today=TODAY, **kw)
    return out, {row["id"]: row["values"] for row in out["rows"]}


def test_every_row_has_one_cell_per_covered_company():
    out, rows = table()
    assert [c["name"] for c in out["companies"]] == ["AAA", "BBB"]
    assert [r["id"] for r in out["rows"]] == [k for k, _ in AMOUNTS] + [r[0] for r in RATIOS]
    assert all(len(cells) == 2 for cells in rows.values())


def test_flows_are_converted_at_the_average_rate_of_the_fiscal_year():
    _, rows = table()
    usd = {k: rows[k][0] for k in ("revenue", "ebit", "net_profit_attrib", "fcf")}
    assert [usd[k]["value"] for k in usd] == [D(1000), D(200), D(100), D(100)]  # USD / 1.5
    assert usd["revenue"]["mark"] == "Q"
    assert usd["revenue"]["notes"] == ["fx:USD:average 2023-01-01..2023-12-31"]
    assert usd["fcf"]["mark"] == "QE"  # an estimate, converted: the letters stay
    assert rows["revenue"][1]["value"] == D(1500) and rows["revenue"][1]["mark"] == "✓"


def test_balances_are_converted_at_the_closing_rate_of_the_balance_sheet_date():
    _, rows = table()
    assert rows["net_debt"][0]["value"] == D(25)  # (100 - 50) USD / 2, the rate of 27 December
    assert rows["net_debt"][0]["notes"][-1] == "fx:USD:closing 2023-12-27"
    assert rows["net_debt"][1]["value"] == D(50)


def test_market_amounts_are_converted_at_the_closing_rate_of_the_price_date():
    _, rows = table()
    assert rows["market_cap"][0]["value"] == D(1000)  # 10 USD x 100 shares, at 1 on 20 December
    assert rows["adjusted_ev"][0]["value"] == D(1050)  # + 100 of debt - 50 of cash
    assert rows["market_cap"][0]["mark"] == "Q"
    assert rows["market_cap"][1]["value"] == D(2000) and rows["market_cap"][1]["mark"] == "Q"


def test_ratios_are_never_converted():
    _, rows = table()
    assert rows["gross_margin"][0]["value"] == rows["gross_margin"][1]["value"] == D("0.4")
    assert rows["net_debt_ebit"][0]["value"] == D("50") / D(300)
    assert rows["price_book"][0]["value"] == D(1000) / D(900)  # in USD, as reported
    assert rows["price_book"][1]["value"] == D(2000) / D(900)


def test_each_company_is_shown_at_its_own_period_end_with_its_coverage():
    out, _ = table()
    first = out["companies"][0]
    assert first["last_fiscal_year"] == 2023 and first["period_end"] == "2023-12-31"
    assert (first["first_year"], first["years_with_data"]) == (2021, 3)
    assert first["lines_with_value"] == 12 and first["currency"] == "USD"
    assert first["quote"] == {"status": "manual", "price_date": "2023-12-20"}


def test_a_company_that_cannot_be_analysed_is_listed_as_not_covered():
    empty = Entry(Company("z", "ZZZ", currency="USD", detail={}), [], None, FxBook({}))
    peer = {"company": "MISSING", "reason": "not_fetched: run `valor fetch MISSING`"}
    out = compare([entry("AAA", "USD"), empty], [peer], today=TODAY)
    assert [c["name"] for c in out["companies"]] == ["AAA"]
    assert out["not_covered"][0] == peer
    assert out["not_covered"][1]["company"] == "ZZZ"
    assert out["not_covered"][1]["reason"].startswith("no_data:")
    assert all(len(row["values"]) == 1 for row in out["rows"])


def test_without_exchange_rates_the_amounts_say_so_and_the_ratios_stay():
    out = compare([entry("AAA", "USD", fx=FxBook({}))], [], today=TODAY)
    rows = {row["id"]: row["values"][0] for row in out["rows"]}
    assert rows["revenue"]["value"] is None
    assert rows["revenue"]["reason"].startswith("fx_unavailable:USD@2023-01-01")
    assert rows["net_debt"]["reason"].startswith("fx_unavailable:USD@2023-12-31")
    assert rows["gross_margin"]["value"] == D("0.4")
```

Fichero `tests/test_compare_cli.py`:

```python
import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

import valor.cli as cli
import valor.quote as market
from valor.cli import EXIT_AMBIGUOUS, CliError, main
from valor.store import Store

from factories import seed_acme


@pytest.fixture
def env(tmp_path):
    seed_acme(tmp_path / "data" / "cache")
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    ticks = iter(range(1, 100))
    monkeypatch.setattr(market, "now",
                        lambda: datetime(2026, 10, 21, 10, 0, next(ticks), tzinfo=UTC))


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def test_compare_needs_the_company_under_study_to_be_fetched(capsys, env):
    code, out = run(capsys, env, "compare", "ACME", "PEER")
    assert code == 1 and out["error"] == "not_fetched"


def test_a_peer_that_was_never_fetched_is_not_covered_and_the_table_goes_on(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    rows = [(date(2020, 10, 4) + timedelta(days=7 * k), Decimal("1.2")) for k in range(52)]
    Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite").replace_fx("USD", rows, "2026-10-21")
    code, out = run(capsys, env, "compare", "ACME", "NOPE")
    assert code == 0 and [c["name"] for c in out["companies"]] == ["Acme Corp"]
    assert out["not_covered"][0]["company"] == "NOPE"
    assert out["not_covered"][0]["reason"].startswith("not_fetched:")
    revenue = next(r for r in out["rows"] if r["id"] == "revenue")["values"][0]
    assert Decimal(revenue["value"]) == Decimal(100_000_000)  # 120 M USD at 1.2
    assert out["companies"][0]["period_end"] == "2021-09-30"


def test_an_ambiguous_peer_is_asked_about_and_not_reported_as_not_covered(capsys, env, monkeypatch):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    resolve = cli._resolve_stored

    def twin(ctx, ref):
        if ref == "TWIN":
            raise CliError("ambiguous", "two stored companies match TWIN", EXIT_AMBIGUOUS,
                           candidates=["Twin A", "Twin B"])
        return resolve(ctx, ref)

    monkeypatch.setattr(cli, "_resolve_stored", twin)
    code, out = run(capsys, env, "compare", "ACME", "TWIN")
    assert code == EXIT_AMBIGUOUS == 2  # the exit code the Plan 1 reserves for asking the user
    assert out["error"] == "ambiguous" and out["candidates"] == ["Twin A", "Twin B"]


def test_compare_takes_the_bounds_of_years_that_the_plan_1_fixed(capsys, env):
    for years in ("0", "101"):
        code, out = run(capsys, env, "compare", "ACME", "PEER", "--years", years)
        assert code == 1 and out["error"] == "usage" and "from 1 to 100" in out["message"]


def test_compare_needs_at_least_one_peer(capsys, env):
    code, out = run(capsys, env, "compare", "ACME")
    assert code == 1 and out["error"] == "usage" and "peers" in out["message"]
```

En `tests/test_eur.py`, sustituye:

```python
from valor.metrics.eur import balance_eur, fiscal_span, flow_eur
```

por:

```python
from valor.metrics.eur import at_date_eur, balance_eur, fiscal_span, flow_eur
```

En `tests/test_eur.py`, añade al final:

```python


def test_a_market_amount_uses_the_closing_rate_of_the_date_it_is_given():
    revenue = g().v("revenue", 2023)  # 150 USD
    got = at_date_eur(revenue, "USD", date(2023, 12, 20), alternating())
    assert got.value == D(150) and got.mark == "Q"  # the rate that day is 1
    assert got.notes == ("fx:USD:closing 2023-12-20",)
    assert at_date_eur(revenue, "USD", date(2023, 12, 27), alternating()).value == D(75)
    assert at_date_eur(revenue, "USD", None, alternating()).reason == "no_price_date"
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_eur.py tests/test_compare.py tests/test_compare_cli.py -q -x
```

Esperado: `ImportError` con `cannot import name 'at_date_eur' from 'valor.metrics.eur'`.

- [ ] **Step 3: Implementar**

En `src/valor/metrics/eur.py`, añade al final:

```python


def at_date_eur(val: Val, currency: str | None, on: date | None, fx: FxBook) -> Val:
    """A market amount (capitalisation, enterprise value) at the closing rate of the price date."""
    def rate() -> Rate | str:
        return "no_price_date" if on is None else fx.closing(currency or "", on)

    return _in_euros(val, currency, rate)
```

Fichero `src/valor/compare.py`:

```python
"""The competition table: the same engine for each company, side by side.

Absolute amounts are converted to euros (flows at the average rate of each company's own fiscal
year, balances at the closing rate of its balance sheet date, market data at the price date);
ratios are never converted. Each company is shown at its own last fiscal year with its period end
and its coverage. A company the engine cannot analyse appears as "not covered" with the reason,
and the table goes on without it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from valor.analysis import AnalysisError, analyse
from valor.calc import Grid, Val
from valor.fx import FxBook
from valor.metrics import blocks, capex, eur
from valor.metrics import market as mk
from valor.model import Fact
from valor.store import Company, QuoteRow

# (id, label, path in the answer of ``analyse``, is the last step a fiscal year?)
RATIOS = (
    ("roic", "ROIC", ("series", "returns", "roic"), True),
    ("roce", "ROCE", ("series", "returns", "roce"), True),
    ("roic_avg_last5", "ROIC medio 5 años", ("averages", "roic", "last5"), False),
    ("gross_margin", "Margen bruto", ("series", "returns", "gross_margin"), True),
    ("ebit_margin", "Margen EBIT", ("series", "returns", "ebit_margin"), True),
    ("net_margin", "Margen neto", ("series", "returns", "net_margin"), True),
    ("revenue_cagr5", "Ventas CAGR 5 años", ("series", "growth", "revenue_cagr5"), True),
    ("net_debt_ebit", "Deuda neta / EBIT", ("series", "solidity", "net_debt_ebit"), True),
    ("interest_cover", "Cobertura de intereses", ("series", "solidity", "interest_cover"), True),
    ("current_ratio", "Ratio corriente", ("series", "solidity", "current_ratio"), True),
    ("cash_conversion", "Conversión en caja", ("series", "cash", "cash_conversion"), True),
    ("per", "PER", ("market", "ratios", "per"), False),
    ("ev_ebit", "VE / EBIT", ("market", "ratios", "ev_ebit"), False),
    ("price_book", "Precio / valor contable", ("market", "ratios", "price_book"), False),
    ("fcf_yield_adjusted", "Rentabilidad FCF sobre VE ajustado (5 años)",
     ("market", "yields", "fcf_yield_adjusted_last5"), False),
    ("fcf_yield_with_leases", "Rentabilidad FCF antes de arrendamientos sobre VE + arrendamientos",
     ("market", "yields", "fcf_yield_adjusted_with_leases_last5"), False),
    ("fcf_yield_conservative", "Rentabilidad FCF sobre VE conservador",
     ("market", "yields", "fcf_yield_conservative_last5"), False),
)
AMOUNTS = (
    ("revenue", "Ventas"), ("ebit", "EBIT"), ("net_profit_attrib", "Beneficio atribuible"),
    ("fcf", "FCF del año"), ("net_debt", "Deuda financiera neta"),
    ("market_cap", "Capitalización"), ("adjusted_ev", "VE ajustado"))


@dataclass(frozen=True)
class Entry:
    company: Company
    facts: list[Fact]
    quote: QuoteRow | None
    fx: FxBook


def _walk(analysis: dict[str, Any], path: tuple[str, ...], last: int, yearly: bool) -> Any:
    node: Any = analysis
    for key in path:
        node = node[key]
    return node[str(last)] if yearly else node


def amounts(entry: Entry, g: Grid, last: int, today: date) -> dict[str, Val]:
    company, fx = entry.company, entry.fx
    m = mk.build_market(company, entry.quote, fx, today)
    currency = company.currency

    def flow(val: Val) -> Val:
        return eur.flow_eur(g, last, val, currency, fx)

    def market(val: Val) -> Val:
        return eur.at_date_eur(val, currency, m.price_date, fx)

    return {
        "revenue": flow(g.v("revenue", last)), "ebit": flow(g.v("ebit", last)),
        "net_profit_attrib": flow(g.v("net_profit_attrib", last)),
        "fcf": flow(capex.fcf(g, last)),
        "net_debt": eur.balance_eur(g, last, blocks.net_debt(g, last), currency, fx),
        "market_cap": market(m.cap), "adjusted_ev": market(mk.adjusted_ev(g, last, m))}


def header(entry: Entry, analysis: dict[str, Any]) -> dict[str, Any]:
    last = analysis["latest_balance"]["fiscal_year"]
    quote = entry.quote
    return {"name": entry.company.name, "ticker": entry.company.ticker,
            "currency": entry.company.currency, "last_fiscal_year": last,
            "period_end": analysis["latest_balance"]["period_end"],
            "first_year": analysis["history"]["first_year"],
            "years_with_data": analysis["history"]["years_with_data"],
            "lines_with_value": len({f.line_item for f in entry.facts
                                     if f.fiscal_year == last and f.value is not None}),
            "quote": ({"status": quote.status, "price_date": quote.price_date}
                      if quote else None)}


def compare(entries: list[Entry], not_covered: list[dict[str, str]], *, today: date,
            years: int = 10) -> dict[str, Any]:
    """``entries[0]`` is the company under study; ``not_covered`` are the peers that could not
    even be loaded, with their reason."""
    covered: list[tuple[Entry, dict[str, Any], dict[str, Val]]] = []
    skipped = list(not_covered)
    for entry in entries:
        try:
            analysis = analyse(entry.company, entry.facts, entry.quote, entry.fx, years=years,
                               today=today)
        except AnalysisError as exc:
            skipped.append({"company": entry.company.name, "reason": f"{exc.code}: {exc}"})
            continue
        g = Grid(entry.facts, (entry.company.detail or {}).get("basis_events", ()))
        covered.append((entry, analysis, amounts(entry, g, analysis["latest_balance"]["fiscal_year"],
                                                  today)))
    rows: list[dict[str, Any]] = [
        {"id": key, "label": label, "kind": "amount",
         "values": [shown[key].as_dict() for _, _, shown in covered]} for key, label in AMOUNTS]
    rows += [
        {"id": key, "label": label, "kind": "ratio",
         "values": [_walk(analysis, path, analysis["latest_balance"]["fiscal_year"], yearly)
                    for _, analysis, _ in covered]} for key, label, path, yearly in RATIOS]
    return {
        "currency": "EUR",
        "companies": [header(entry, analysis) for entry, analysis, _ in covered],
        "rows": rows, "not_covered": skipped,
        "notes": ["Amounts in euros: flows at the average rate of each fiscal year, balances at "
                  "the closing rate of the balance sheet date, market data at the price date. "
                  "Ratios are not converted. Each company is at its own last fiscal year; the "
                  "FCF yields use the last-5-years normalised FCF."]}
```

En `src/valor/cli.py`, sustituye:

```python
from valor.chart import Mapping as ChartMapping
```

por:

```python
from valor.chart import Mapping as ChartMapping
from valor.compare import Entry, compare
```

En `src/valor/cli.py`, sustituye:

```python
# ---- entry point -----------------------------------------------------------------------------
```

por:

```python
def _entry(ctx: Context, company: Company) -> Entry:
    quote = ctx.store.latest_quote(company.company_id)
    return Entry(company, ctx.store.facts(company.company_id, source=Source.SEC_XBRL), quote,
                 _fx_book(ctx, company, quote))


def cmd_compare(ctx: Context, args: argparse.Namespace) -> None:
    """Read command: the company and its peers side by side, from stored data only. A peer that
    was never fetched (or that no stored data covers) appears as not covered, with the reason."""
    entries = [_entry(ctx, _resolve_stored(ctx, args.company))]
    not_covered: list[dict[str, str]] = []
    for ref in args.peers:
        try:
            entries.append(_entry(ctx, _resolve_stored(ctx, ref)))
        except CliError as exc:
            if exc.code == "ambiguous":  # a question for the user (exit code 2), not a gap
                raise
            not_covered.append({"company": ref, "reason": f"{exc.code}: {exc}"})
    _emit(compare(entries, not_covered, today=market.now().date(), years=args.years))


# ---- entry point -----------------------------------------------------------------------------
```

En `src/valor/cli.py`, sustituye:

```python
    s = sub.add_parser("status", help="which companies and years are already fetched")
```

por:

```python
    s = sub.add_parser("compare", help="the company and its peers side by side, in euros")
    s.add_argument("company")
    s.add_argument("peers", nargs="+", help="companies already fetched")
    s.add_argument("--years", type=_years, default=10)
    s.set_defaults(func=cmd_compare)
    s = sub.add_parser("status", help="which companies and years are already fetched")
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1555 passed` y `All checks passed!`.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = 13
file = "src/valor/compare.py"
old = '"net_debt": eur.balance_eur(g, last, blocks.net_debt(g, last), currency, fx)'
new = '"net_debt": eur.flow_eur(g, last, blocks.net_debt(g, last), currency, fx)'
tests = ["tests/test_compare.py"]
note = "the net debt is converted at the average rate"

[[mutation]]
task = 13
file = "src/valor/compare.py"
old = '"market_cap": market(m.cap)'
new = '"market_cap": flow(m.cap)'
tests = ["tests/test_compare.py"]
note = "the market cap is converted at the average rate of the fiscal year"

[[mutation]]
task = 13
file = "src/valor/compare.py"
old = '"fcf": flow(capex.fcf(g, last))'
new = '"fcf": capex.fcf(g, last)'
tests = ["tests/test_compare.py"]
note = "the FCF is left in the reporting currency"

[[mutation]]
task = 13
file = "src/valor/metrics/eur.py"
old = 'else fx.closing(currency or "", on)'
new = 'else fx.closing(currency or "", date(2023, 12, 31))'
tests = ["tests/test_eur.py"]
note = "a market amount uses a fixed date"

[[mutation]]
task = 13
file = "src/valor/cli.py"
old = 's.add_argument("peers", nargs="+", help="companies already fetched")'
new = 's.add_argument("peers", nargs="*", help="companies already fetched")'
tests = ["tests/test_compare_cli.py"]
note = "a comparison with no peer is accepted"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 13
```

Esperado: `KILLED   task 13: the net debt is converted at the average rate` y ninguna línea que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add src/valor/compare.py src/valor/cli.py src/valor/metrics/eur.py tests/test_compare.py tests/test_compare_cli.py tests/test_eur.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: valor compare, the competition table in euros"
```

---

### Task 14A: `valor report-tables` (1 de 2): el formato y las tablas de cifras

Primera de las dos partes de `report-tables`. Esta parte escribe `report.py` y las tablas que salen del análisis de una empresa: las ocho cifras clave del resumen, la contabilidad a 10 años (resultados, balance, flujo de caja), las cifras reexpresadas con su valor original, las métricas a 10 años por grupos, la estabilidad y los ratios a precio de hoy. La 14B añade el último periodo, Graham, la competencia, el ensamblado en orden y la orden `valor report-tables`. `check-note` (Plan 3) exige que las tablas de la nota coincidan **byte a byte** con esta salida, de modo que aquí se fija el formato.

Decisiones fuera de la spec (anotadas en el plan):

1. **Formato español**: coma decimal, punto de millares, redondeo de empate hacia arriba (7,25 pasa a 7,3, no a 7,2), `%` precedido de un espacio, múltiplos con `x` pegada, importes en millones con un decimal (la cabecera dice la unidad), por acción con dos decimales. Sin cero negativo.
2. **Marca junto a cada cifra** (`15,3 % ✓`, `7,3 % Q`, `1.050,0 ✓!`); una cifra que no está es `— [n]` y el número remite a una nota al pie con el motivo exacto del motor, una por motivo distinto y en orden de aparición.
3. **Anclas**: cada tabla va entre `<!-- valor-table:<nombre> -->` y `<!-- /valor-table:<nombre> -->`. Son los marcadores que `check-note` y `check-pdf` (Plan 3) buscarán; se fijan aquí para que el Plan 3 los consuma sin reinterpretar.
4. **Líneas omitidas**: en las tablas de contabilidad una línea sin dato en ningún año no ocupa fila; se nombra en una nota final («Sin dato en ningún año: …»), para no ocultar el hueco. Las etiquetas de las líneas contables son las del gráfico (en inglés, versión 2026.2); traducirlas es un cambio de datos sin efecto en las cifras que se decide en el Plan 4 con la skill.
5. **Aviso de ASC 606 (la spec manda marcar en las tablas todo promedio o ratio que cruce un cambio de base).** Una tabla cuyos años cruzan la adopción de ASC 606 (2018) lleva una línea fija al pie: `ASC 606 (ingresos de contratos con clientes, 2018): …`. La regla es `min(años) < 2018 <= max(años)`: una ventana que empieza en 2018 ya está entera en la base nueva y no avisa. Los años de una tabla por años son sus columnas; los de una cifra suelta (resumen, ratios a precio de hoy, estabilidad) son los que salen de su rastro (`detail.years_used` y los `@año` de `inputs`); una cifra sin año en el rastro (el precio, la capitalización) no cuenta, porque no es de ningún ejercicio. No llevan el aviso el balance ni el flujo de caja, que no miden ingresos. Es solo el aviso visible: la lectura de las políticas de cada empresa para decir *si* hubo ajuste, y la bandera `basis_break` en las cifras, siguen siendo del Plan 4.
6. **Tabla `restatements`** (spec: «`restated` con el valor original y la nota citada»): una fila por cifra de la contabilidad con la bandera `restated`, con el año, el valor original, el vigente con su marca (`R`), el informe original y el informe que lo corrige (`detail.original_value`, `original_document`, `restated_in` del Plan 1). Solo existe si hay alguna: sin reexpresiones no se emite tabla, igual que el último periodo sin informe intermedio. Va tras la contabilidad. La *nota citada* del informe que reexpresa es lectura de la skill (Plan 4); aquí se da el informe, no la nota.
7. **Tabla `metrics_stability`**: desviación típica, mínimo y máximo del crecimiento de ventas, el margen EBIT y el ROIC (lo que `analyse` ya calcula) y, al pie, la línea fija «Desviación típica muestral (n − 1), no poblacional», para que quien lea la tabla sepa cuál es (Task 9, decisión 2).
8. **Alineación**: la primera columna y las de texto (informes de la tabla de reexpresiones; criterio, resultado, motivo y años de Graham) se alinean a la izquierda (`---`) y las de cifras a la derecha (`---:`). `table()` lo decide por el parámetro `text_columns`; como el Plan 3 compara byte a byte, se fija ahora.
9. **Los mismos años en la contabilidad y en las métricas**: `_accounts` toma los años con cualquier hecho guardado (Coca-Cola con `--years 10` trae 2016, que solo existe como cifra comparativa del informe siguiente) y `analyse` los de la rejilla con informe propio (2017 a 2025). La 14B corta la contabilidad a los años de las métricas (`restrict_years`), para que las dos familias de tablas tengan las mismas columnas.
10. **Sin leyenda de marcas en las tablas**: la spec la pone en el resumen del PDF y en `accounts --table`, no en las tablas de `report-tables`; el Plan 3 la construye con `valor.marks.legend` sobre las marcas que use. Las tablas solo imprimen la marca pegada a la cifra.

**Files:**
- Create: `src/valor/report.py`, `tests/test_report.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: la forma de las respuestas de `analyse` (`analysis.py`, Task 10B) y de `_accounts` (`cli.py`, Plan 1); esta parte no importa nada de ellos, trabaja sobre sus diccionarios.
- Produces: en `report.py`, `spanish(value, places)`, `figure(cell, kind, notes)`, `table(...)`, `Notes`, `crosses_asc606`, `cell_years`, `ASC606_NOTE`, `summary_figures`, `accounts_tables`, `restatements_table`, `metrics_tables`, `stability_table`, `market_table`, `TABLE_ORDER` (con los nombres de todas las tablas del informe: los de la 14B figuran en la lista pero se escriben allí), `METRIC_GROUPS`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_report.py`:

```python
from decimal import Decimal

import pytest

from valor.report import (
    ASC606_NOTE,
    METRIC_GROUPS,
    accounts_tables,
    cell_years,
    crosses_asc606,
    market_table,
    metrics_tables,
    restatements_table,
    spanish,
    stability_table,
    summary_figures,
)

D = Decimal


def cell(value, mark="✓", reason=None):
    out = {"value": None if value is None else D(str(value)), "mark": mark if value is not None else "—"}
    if reason:
        out["reason"] = reason
    return out


@pytest.mark.parametrize("value, places, text", [
    ("1234567.891", 1, "1.234.567,9"),   # decimal comma, dot for thousands
    ("0.25", 1, "0,3"),                  # a tie goes up
    ("7.25", 1, "7,3"),
    ("-0.04", 1, "0,0"),                 # no negative zero
    ("-1234.5", 0, "-1.235"),            # a tie goes away from zero
    ("0", 2, "0,00"),
    ("999.995", 2, "1.000,00"),
])
def test_spanish_number_format(value, places, text):
    assert spanish(D(value), places) == text


def analysis_stub(last=2023):
    y = str(last)
    return {
        "currency": "USD", "fiscal_years": [last], "latest_balance": {"fiscal_year": last},
        "averages": {"roce": {"last5": cell("0.1534")}, "roic": {"last5": cell("0.12")}},
        "series": {
            "solidity": {"net_debt_ebit": {y: cell("1.25")}, "interest_cover": {y: cell("12.04")}},
            "growth": {"revenue_cagr10": {y: cell("0.0834")},
                       "eps_diluted_cagr10": {y: cell(None, reason="insufficient_history:eps_cagr10")}}},
        "market": {"yields": {
            "fcf_yield_adjusted_last5": cell("0.0725", "Q"),
            "fcf_yield_conservative_last5": cell(None, reason="insufficient_history:eps_cagr10")}}}


def test_the_summary_table_is_exactly_this_markdown():
    assert summary_figures(analysis_stub()) == "\n".join([
        "<!-- valor-table:summary_figures -->",
        "**Cifras clave (ejercicio 2023)**",
        "",
        "| Cifra | Valor |",
        "|---|---:|",
        "| ROCE medio (5 años) | 15,3 % ✓ |",
        "| ROIC medio (5 años) | 12,0 % ✓ |",
        "| Rentabilidad FCF sobre VE ajustado (5 años) | 7,3 % Q |",
        "| Rentabilidad FCF sobre VE conservador (5 años) | — [1] |",
        "| Deuda financiera neta / EBIT | 1,3x ✓ |",
        "| Cobertura de intereses | 12,0x ✓ |",
        "| Ventas, CAGR 10 años | 8,3 % ✓ |",
        "| BPA diluido, CAGR 10 años | — [1] |",
        "",
        "- [1] insufficient_history:eps_cagr10",
        "<!-- /valor-table:summary_figures -->"])


def test_the_summary_notes_asc_606_when_one_figure_draws_on_years_across_the_adoption():
    analysis = analysis_stub()
    analysis["fiscal_years"] = [2013, 2023]  # a wide horizon alone does not trigger the note
    assert "ASC 606" not in summary_figures(analysis)
    cagr = analysis["series"]["growth"]["revenue_cagr10"]["2023"]
    cagr["inputs"] = ["revenue@2013", "revenue@2023"]
    assert summary_figures(analysis).endswith(
        f"- [1] insufficient_history:eps_cagr10\n{ASC606_LINE}\n<!-- /valor-table:summary_figures -->")
    cagr["inputs"] = ["revenue@2018", "revenue@2023"]
    assert "ASC 606" not in summary_figures(analysis)


ASC606_LINE = ("- ASC 606 (ingresos de contratos con clientes, 2018): los años cruzan esa adopción; "
               "las cifras de ingresos, y las que se calculan con ellas, pueden no ser comparables "
               "entre antes y después")


@pytest.mark.parametrize("years, crosses", [
    ([2017, 2018], True), ([2013, 2023], True), ([2010], False), ([2018, 2019], False),
    ([2019, 2023], False), ([], False)])
def test_a_window_crosses_asc_606_only_if_it_starts_before_2018_and_reaches_it(years, crosses):
    assert crosses_asc606(years) is crosses  # a window that starts in 2018 is all on the new basis


def test_the_note_is_the_fixed_line_the_tables_print():
    assert "- " + ASC606_NOTE == ASC606_LINE


def test_the_years_of_a_figure_come_from_its_window_and_its_inputs():
    assert cell_years(cell("1")) == set()  # the price, the market cap: no year in the trace
    assert cell_years(cell("1") | {"inputs": ["revenue@2013", "price", "revenue@2023"]}) == {2013, 2023}
    assert cell_years(cell("1") | {"detail": {"years_used": [2019, 2020]}}) == {2019, 2020}
    assert cell_years(cell(None) | {"inputs": ["revenue@2013"]}) == set()  # no figure, no years
    assert cell_years(None) == set()


def accounts_stub():
    def line(item, label, statement, unit, values):
        return {"line_item": item, "label": label, "statement": statement, "unit": unit,
                "values": {str(y): v for y, v in values.items()}}

    return {"company": "Synth", "currency": "USD", "fiscal_years": [2022, 2023], "lines": [
        line("revenue", "Revenue", "is", "currency",
             {2022: cell(1_000_000_000), 2023: cell(1_234_500_000)}),
        line("eps_diluted", "Diluted EPS", "is", "per_share",
             {2022: cell("2.5"), 2023: cell(None, reason="not_tagged")}),
        line("cash", "Cash", "bs", "currency", {2022: cell(50_000_000, "✓!"), 2023: cell(60_000_000)}),
        line("st_debt", "Short-term debt", "bs", "currency",
             {2022: cell(None, reason="not_tagged"), 2023: cell(None, reason="not_tagged")}),
        line("cfo", "Cash from operations", "cf", "currency",
             {2022: cell(-30_000_000), 2023: cell(40_000_000)})]}


def test_an_accounts_table_has_the_marks_and_a_footnote_for_each_gap():
    tables = accounts_tables(accounts_stub())
    assert list(tables) == ["accounts_is", "accounts_bs", "accounts_cf"]
    assert tables["accounts_is"] == "\n".join([
        "<!-- valor-table:accounts_is -->",
        "**Cuenta de resultados (millones de USD, salvo por acción)**",
        "",
        "| Línea | 2022 | 2023 |",
        "|---|---:|---:|",
        "| Revenue | 1.000,0 ✓ | 1.234,5 ✓ |",
        "| Diluted EPS | 2,50 ✓ | — [1] |",
        "",
        "- [1] not_tagged",
        "<!-- /valor-table:accounts_is -->"])
    assert "| Cash | 50,0 ✓! | 60,0 ✓ |" in tables["accounts_bs"]
    assert "Short-term debt" not in tables["accounts_bs"]  # no figure in any year: named below
    assert tables["accounts_bs"].endswith(
        "- Sin dato en ningún año: st_debt\n<!-- /valor-table:accounts_bs -->")
    assert "| Cash from operations | -30,0 ✓ | 40,0 ✓ |" in tables["accounts_cf"]
    assert "ASC 606" not in tables["accounts_is"]  # 2022-2023 starts after the adoption


def test_the_income_statement_of_a_window_that_crosses_2018_says_so_the_other_tables_do_not():
    stub = accounts_stub()
    stub["fiscal_years"] = [2017, 2018, 2019]
    tables = accounts_tables(stub)
    assert tables["accounts_is"].endswith(f"\n{ASC606_LINE}\n<!-- /valor-table:accounts_is -->")
    assert "ASC 606" not in tables["accounts_bs"] and "ASC 606" not in tables["accounts_cf"]
    stub["fiscal_years"] = [2018, 2019]
    assert "ASC 606" not in accounts_tables(stub)["accounts_is"]


def restated_accounts_stub():
    stub = accounts_stub()
    revenue, eps = stub["lines"][0]["values"]["2022"], stub["lines"][1]["values"]["2022"]
    revenue.update(mark="✓R", flags=["restated"], detail={
        "original_value": "980000000", "original_document": "A2022", "restated_in": "A2023"})
    eps.update(mark="✓R", flags=["restated"], detail={
        "original_value": "2.4", "original_document": "A2022", "restated_in": "A2023"})
    return stub


def test_the_restatements_table_gives_the_original_value_and_the_report_that_corrected_it():
    assert restatements_table(restated_accounts_stub()) == "\n".join([
        "<!-- valor-table:restatements -->",
        "**Cifras reexpresadas (millones de USD, salvo por acción)**",
        "",
        "| Línea | Año | Original | Vigente | Informe original | Reexpresado en |",
        "|---|---:|---:|---:|---|---|",
        "| Revenue | 2022 | 980,0 | 1.000,0 ✓R | A2022 | A2023 |",
        "| Diluted EPS | 2022 | 2,40 | 2,50 ✓R | A2022 | A2023 |",
        "",
        "- Original: el valor del primer informe en que aparece; vigente: el del informe más "
        "reciente, con su marca",
        "<!-- /valor-table:restatements -->"])
    assert restatements_table(accounts_stub()) is None  # no restated figure: no table


def test_a_restated_figure_with_no_original_on_record_still_has_its_row():
    stub = restated_accounts_stub()
    del stub["lines"][0]["values"]["2022"]["detail"]
    assert "| Revenue | 2022 | — | 1.000,0 ✓R | — | — |" in restatements_table(stub)


def test_the_accounts_tables_show_the_r_mark_beside_the_restated_figure():
    assert "| Revenue | 1.000,0 ✓R | 1.234,5 ✓ |" in accounts_tables(
        restated_accounts_stub())["accounts_is"]


def metrics_stub():
    sample = {"millions": 2_500_000, "pct": "0.5", "times": "2.5", "plain": "1.5"}
    series = {group: {key: {"2023": cell(sample[kind])} for key, _, kind in rows}
              for _, group, rows in METRIC_GROUPS.values()}
    return {"currency": "USD", "fiscal_years": [2023], "series": series}


def test_the_metric_tables_format_each_row_by_its_kind():
    tables = metrics_tables(metrics_stub())
    assert list(tables) == ["metrics_returns", "metrics_cash", "metrics_solidity",
                            "metrics_growth", "metrics_per_share"]
    assert "| ROE | 50,0 % ✓ |" in tables["metrics_returns"]
    assert "| Capex | 2,5 ✓ |" in tables["metrics_cash"]
    assert "| Ratio corriente | 2,5x ✓ |" in tables["metrics_solidity"]
    assert "| BPA diluido | 1,50 ✓ |" in tables["metrics_per_share"]
    assert tables["metrics_returns"].startswith(
        "<!-- valor-table:metrics_returns -->\n**Rentabilidad (millones de USD, salvo ratios y por "
        "acción)**\n\n| Métrica | 2023 |\n|---|---:|\n")


def test_the_metric_tables_of_a_window_that_crosses_2018_carry_the_note():
    stub = metrics_stub()
    assert all("ASC 606" not in text for text in metrics_tables(stub).values())
    stub["fiscal_years"] = [2017, 2018]
    assert all(text.endswith(f"\n{ASC606_LINE}\n<!-- /valor-table:{name} -->")
               for name, text in metrics_tables(stub).items())


def stability_stub():
    def row(stdev, low, high):
        return {"stdev": cell(stdev), "min": cell(low), "max": cell(high)}

    return {"revenue_growth": row("0.0517", "-0.02", "0.18"),
            "ebit_margin": row("0.0123", "0.2", "0.25"),
            "roic": {"stdev": cell(None, reason="insufficient_history:needs_3_values"),
                     "min": cell(None, reason="insufficient_history:needs_3_values"),
                     "max": cell(None, reason="insufficient_history:needs_3_values")}}


def test_the_stability_table_says_the_deviation_is_the_sample_one():
    analysis = {**analysis_stub(), "stability": stability_stub()}
    assert stability_table(analysis) == "\n".join([
        "<!-- valor-table:metrics_stability -->",
        "**Estabilidad (sobre los años que se muestran)**",
        "",
        "| Métrica | Desviación típica | Mínimo | Máximo |",
        "|---|---:|---:|---:|",
        "| Crecimiento de ventas | 5,2 % ✓ | -2,0 % ✓ | 18,0 % ✓ |",
        "| Margen EBIT | 1,2 % ✓ | 20,0 % ✓ | 25,0 % ✓ |",
        "| ROIC | — [1] | — [1] | — [1] |",
        "",
        "- [1] insufficient_history:needs_3_values",
        "- Desviación típica muestral (n − 1), no poblacional: de 3 a 10 ejercicios son una "
        "muestra de la historia de la empresa",
        "<!-- /valor-table:metrics_stability -->"])


def test_the_stability_table_carries_the_asc_606_note_when_its_window_crosses_2018():
    window = {"inputs": ["ebit_margin@2016", "ebit_margin@2023"]}
    analysis = {**analysis_stub(), "stability": stability_stub()}
    for row in analysis["stability"].values():
        for part in row.values():
            part.update(window)
    assert ASC606_LINE in stability_table(analysis)
    assert ASC606_LINE not in stability_table({**analysis_stub(), "stability": stability_stub()})


def test_the_market_table_names_the_year_of_each_ratio():
    analysis = analysis_stub()
    analysis["market"] = {
        "price": cell("10", "Q"), "market_cap": cell(1_000_000_000, "Q"),
        "ev": {"adjusted": cell(1_050_000_000, "Q")},
        "ratios": {"per": cell("12.5", "Q"), "ev_ebit": cell("9.5", "Q"),
                   "price_book": cell(None, reason="missing_input:equity_attrib")},
        "yields": {"fcf_yield_adjusted_last5": cell("0.0725", "Q")}}
    text = market_table(analysis)
    assert "| Precio | 10,00 Q |" in text and "| VE ajustado (M) | 1.050,0 Q |" in text
    assert "| PER (BPA 2023) | 12,5x Q |" in text
    assert "| Precio / valor contable (2023) | — [1] |" in text
    assert "| Rentabilidad FCF sobre VE ajustado (5 años) | 7,3 % Q |" in text
    assert "ASC 606" not in text  # the price and the market cap have no year in their trace


def test_the_market_table_notes_asc_606_when_a_yield_window_spans_the_adoption():
    analysis = analysis_stub()
    window = {"years_used": [2017, 2018, 2019, 2020, 2021]}
    analysis["market"] = {
        "price": cell("10", "Q"), "market_cap": cell(1_000_000_000, "Q"), "ev": {},
        "ratios": {"per": cell("12.5", "Q"), "ev_ebit": cell("9.5", "Q"), "price_book": cell("1.2", "Q")},
        "yields": {"fcf_yield_adjusted_last5": cell("0.0725", "Q") | {"detail": window}}}
    assert market_table(analysis).endswith(f"\n\n{ASC606_LINE}\n<!-- /valor-table:market -->")
    window["years_used"] = [2019, 2020, 2021, 2022, 2023]
    assert "ASC 606" not in market_table(analysis)
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_report.py -q -x
```

Esperado: error de recolección con `ModuleNotFoundError: No module named 'valor.report'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/report.py`:

```python
"""The tables of the report as Markdown, deterministic and in Spanish formatting.

Everything here is a pure function of the engine's own answers (``analyse``, ``graham``,
``latest``, ``compare`` and the accounts), so the same stored data always gives the same bytes:
``check-note`` (Plan 3) compares the tables of a note against this output byte for byte. A
table is wrapped in two HTML comments naming it (the anchors), carries its caption with the
units, shows a mark beside every figure and a numbered footnote for every figure that is not
there (``—``), with the reason.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Sequence
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

MILLION = Decimal(1_000_000)
PERCENT = Decimal("0.01")  # a fraction is shown as a percentage by dividing by it
NO_VALUE = "—"

# ``restatements``, ``latest_*`` and ``compare`` exist only when there is something to show.
TABLE_ORDER = (
    "summary_figures", "accounts_is", "accounts_bs", "accounts_cf", "restatements",
    "metrics_returns", "metrics_cash", "metrics_solidity", "metrics_growth", "metrics_per_share",
    "metrics_stability", "market", "latest_quarter", "latest_ytd", "latest_ltm", "graham",
    "compare")

ASC606_YEAR = 2018
ASC606_NOTE = ("ASC 606 (ingresos de contratos con clientes, 2018): los años cruzan esa adopción; "
               "las cifras de ingresos, y las que se calculan con ellas, pueden no ser comparables "
               "entre antes y después")
STDEV_NOTE = ("Desviación típica muestral (n − 1), no poblacional: de 3 a 10 ejercicios son una "
              "muestra de la historia de la empresa")
YEAR_IN_INPUT = re.compile(r"@(\d{4})")


def spanish(value: Decimal, places: int) -> str:
    """1234567.891 with one place is ``1.234.567,9``: decimal comma, dot for thousands, ties up."""
    rounded = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    sign = "-" if rounded < 0 else ""
    text = f"{abs(rounded):,.{places}f}"
    return sign + text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def crosses_asc606(years: Iterable[int]) -> bool:
    """True if the years start before ASC 606 (2018) and reach it; a window that starts in 2018
    is already all on the new basis. Only the visible warning: whether a company adjusted its
    figures is for the accounting-policy reading (Plan 4)."""
    found = list(years)
    return bool(found) and min(found) < ASC606_YEAR <= max(found)


def asc606_extra(years: Iterable[int]) -> list[str]:
    return [ASC606_NOTE] if crosses_asc606(years) else []


def cell_years(cell: dict[str, Any] | None) -> set[int]:
    """The fiscal years a figure draws on: its window (``detail.years_used``) and the ``@year`` of
    the inputs it was computed from. A figure with no year in its trace (the price, the market
    cap) or with no value has none."""
    if cell is None or cell.get("value") is None:
        return set()
    years = {int(y) for y in (cell.get("detail") or {}).get("years_used", ())}
    for text in cell.get("inputs", ()):
        years.update(int(y) for y in YEAR_IN_INPUT.findall(text))
    return years


# How a figure is shown: (scale applied to the value, decimals, suffix).
KINDS: dict[str, tuple[Decimal, int, str]] = {
    "millions": (MILLION, 1, ""), "pct": (PERCENT, 1, " %"), "times": (Decimal(1), 1, "x"),
    "plain": (Decimal(1), 2, ""), "int": (Decimal(1), 0, "")}
UNIT_KIND = {"currency": "millions", "per_share": "plain", "shares": "millions"}


class Notes:
    """The numbered footnotes of one table: one per distinct reason, in order of appearance."""

    def __init__(self) -> None:
        self.items: list[str] = []

    def ref(self, reason: str | None) -> int:
        text = reason or "no_reason"
        if text not in self.items:
            self.items.append(text)
        return self.items.index(text) + 1


def figure(cell: dict[str, Any] | None, kind: str, notes: Notes) -> str:
    """One cell: the number in Spanish format and its mark, or ``—`` and a footnote."""
    if cell is None or cell.get("value") is None:
        return f"{NO_VALUE} [{notes.ref(cell.get('reason') if cell else 'not_computed')}]"
    scale, places, suffix = KINDS[kind]
    return f"{spanish(Decimal(str(cell['value'])) / scale, places)}{suffix} {cell['mark']}"


def table(name: str, caption: str, header: Sequence[str], rows: Iterable[Sequence[str]],
          notes: Notes, extra: Sequence[str] = (), text_columns: Collection[int] = ()) -> str:
    """The first column and the ``text_columns`` (by index) are left-aligned (``---``); every
    other column holds figures and is right-aligned (``---:``)."""
    aligns = ["---" if i == 0 or i in text_columns else "---:" for i in range(len(header))]
    out = [f"<!-- valor-table:{name} -->", f"**{caption}**", "",
           "| " + " | ".join(header) + " |", "|" + "|".join(aligns) + "|"]
    out += ["| " + " | ".join(row) + " |" for row in rows]
    if notes.items or extra:
        out.append("")
        out += [f"- [{i}] {text}" for i, text in enumerate(notes.items, start=1)]
        out += [f"- {text}" for text in extra]
    out.append(f"<!-- /valor-table:{name} -->")
    return "\n".join(out)


# ---- the summary figures ---------------------------------------------------------------------


def summary_figures(analysis: dict[str, Any]) -> str:
    last = str(analysis["latest_balance"]["fiscal_year"])
    series, market, avg = analysis["series"], analysis["market"], analysis["averages"]
    picks: list[tuple[str, str, dict[str, Any] | None]] = [
        ("ROCE medio (5 años)", "pct", avg["roce"]["last5"]),
        ("ROIC medio (5 años)", "pct", avg["roic"]["last5"]),
        ("Rentabilidad FCF sobre VE ajustado (5 años)", "pct",
         market["yields"].get("fcf_yield_adjusted_last5")),
        ("Rentabilidad FCF sobre VE conservador (5 años)", "pct",
         market["yields"].get("fcf_yield_conservative_last5")),
        ("Deuda financiera neta / EBIT", "times", series["solidity"]["net_debt_ebit"][last]),
        ("Cobertura de intereses", "times", series["solidity"]["interest_cover"][last]),
        ("Ventas, CAGR 10 años", "pct", series["growth"]["revenue_cagr10"][last]),
        ("BPA diluido, CAGR 10 años", "pct", series["growth"]["eps_diluted_cagr10"][last])]
    notes = Notes()
    rows = [[label, figure(cell, kind, notes)] for label, kind, cell in picks]
    years = set().union(*(cell_years(cell) for _, _, cell in picks))
    return table("summary_figures", f"Cifras clave (ejercicio {last})", ["Cifra", "Valor"], rows,
                 notes, asc606_extra(years))


# ---- the accounts and the metrics, line by years ---------------------------------------------

STATEMENTS = (("accounts_is", "is", "Cuenta de resultados"), ("accounts_bs", "bs", "Balance"),
              ("accounts_cf", "cf", "Flujo de caja"))


def accounts_tables(accounts: dict[str, Any]) -> dict[str, str]:
    years = [str(y) for y in accounts["fiscal_years"]]
    unit = f"millones de {accounts['currency']}, salvo por acción"
    out = {}
    for name, statement, title in STATEMENTS:
        notes, rows, omitted = Notes(), [], []
        for line in accounts["lines"]:
            if line["statement"] != statement:
                continue
            cells = [line["values"].get(y) for y in years]
            if all(c is None or c["value"] is None for c in cells):
                omitted.append(line["line_item"])
                continue
            kind = UNIT_KIND[line["unit"]]
            rows.append([line["label"], *(figure(c, kind, notes) for c in cells)])
        extra = [f"Sin dato en ningún año: {', '.join(omitted)}"] if omitted else []
        if statement == "is":  # the balance and the cash flow do not measure revenue
            extra += asc606_extra(int(y) for y in years)
        out[name] = table(name, f"{title} ({unit})", ["Línea", *years], rows, notes, extra)
    return out


def restatements_table(accounts: dict[str, Any]) -> str | None:
    """One row per restated figure, with the original value and the two reports; ``None`` if no
    figure was restated."""
    rows = []
    for line in accounts["lines"]:
        kind = UNIT_KIND[line["unit"]]
        scale, places, _ = KINDS[kind]
        for year in sorted(line["values"], key=int):
            cell = line["values"][year]
            if "restated" not in (cell.get("flags") or ()) or cell.get("value") is None:
                continue
            detail = cell.get("detail") or {}
            original = detail.get("original_value")
            rows.append([
                line["label"], year,
                NO_VALUE if original is None else spanish(Decimal(str(original)) / scale, places),
                figure(cell, kind, Notes()), detail.get("original_document") or NO_VALUE,
                detail.get("restated_in") or NO_VALUE])
    if not rows:
        return None
    extra = ["Original: el valor del primer informe en que aparece; vigente: el del informe más "
             "reciente, con su marca"]
    return table("restatements",
                 f"Cifras reexpresadas (millones de {accounts['currency']}, salvo por acción)",
                 ["Línea", "Año", "Original", "Vigente", "Informe original", "Reexpresado en"],
                 rows, Notes(), extra, text_columns=(4, 5))


# (id in the answer of ``analyse``, label, how it is shown)
METRIC_GROUPS: dict[str, tuple[str, str, list[tuple[str, str, str]]]] = {
    "metrics_returns": ("Rentabilidad", "returns", [
        ("roe", "ROE", "pct"), ("roce", "ROCE", "pct"), ("roic", "ROIC", "pct"),
        ("roic_with_leases", "ROIC con arrendamientos", "pct"), ("tax_rate", "Tasa impositiva", "pct"),
        ("gross_margin", "Margen bruto", "pct"), ("ebit_margin", "Margen EBIT", "pct"),
        ("net_margin", "Margen neto", "pct")]),
    "metrics_cash": ("Caja", "cash", [
        ("capex", "Capex", "millions"), ("maintenance_capex", "Capex de mantenimiento", "millions"),
        ("fcf", "FCF", "millions"), ("fcf_before_leases", "FCF antes de arrendamientos", "millions"),
        ("fcf_simple", "FCF simple", "millions"), ("fcf_minus_sbc", "FCF menos SBC", "millions"),
        ("cash_conversion", "Conversión en caja", "pct"), ("accruals", "Devengos", "millions"),
        ("capex_revenue", "Capex / ventas", "pct"), ("sbc_revenue", "SBC / ventas", "pct")]),
    "metrics_solidity": ("Solidez", "solidity", [
        ("financial_debt", "Deuda financiera", "millions"), ("liquid", "Liquidez", "millions"),
        ("net_debt", "Deuda financiera neta", "millions"), ("leases", "Arrendamientos", "millions"),
        ("net_debt_ebit", "Deuda neta / EBIT", "times"),
        ("net_debt_leases_ebit", "(Deuda neta + arrendamientos) / EBIT", "times"),
        ("interest_cover", "Cobertura de intereses", "times"),
        ("current_ratio", "Ratio corriente", "times"),
        ("goodwill_equity", "Fondo de comercio / patrimonio", "pct"),
        ("goodwill_assets", "Fondo de comercio / activos", "pct")]),
    "metrics_growth": ("Crecimiento", "growth", [
        ("revenue_yoy", "Ventas, variación anual", "pct"), ("ebit_yoy", "EBIT, variación anual", "pct"),
        ("eps_diluted_yoy", "BPA, variación anual", "pct"), ("fcf_yoy", "FCF, variación anual", "pct"),
        ("revenue_cagr5", "Ventas, CAGR 5 años", "pct"), ("revenue_cagr10", "Ventas, CAGR 10 años", "pct"),
        ("eps_diluted_cagr5", "BPA, CAGR 5 años", "pct"),
        ("eps_diluted_cagr10", "BPA, CAGR 10 años", "pct")]),
    "metrics_per_share": ("Por acción", "per_share", [
        ("eps_diluted", "BPA diluido", "plain"), ("shares_diluted", "Acciones diluidas (M)", "millions"),
        ("shares_change", "Variación de acciones", "pct"), ("dps", "Dividendo por acción", "plain"),
        ("payout", "Payout", "pct"), ("dps_over_eps", "Dividendo / BPA", "pct")]),
}


def metrics_tables(analysis: dict[str, Any]) -> dict[str, str]:
    years = [str(y) for y in analysis["fiscal_years"]]
    unit = f"millones de {analysis['currency']}, salvo ratios y por acción"
    out = {}
    for name, (title, group, rows_def) in METRIC_GROUPS.items():
        notes = Notes()
        rows = [[label, *(figure(analysis["series"][group][key].get(y), kind, notes)
                          for y in years)] for key, label, kind in rows_def]
        out[name] = table(name, f"{title} ({unit})", ["Métrica", *years], rows, notes,
                          asc606_extra(int(y) for y in years))
    return out


STABILITY_ROWS = (("revenue_growth", "Crecimiento de ventas"), ("ebit_margin", "Margen EBIT"),
                  ("roic", "ROIC"))


def stability_table(analysis: dict[str, Any]) -> str:
    notes, rows, cells = Notes(), [], []
    for key, label in STABILITY_ROWS:
        parts = analysis["stability"][key]
        cells += parts.values()
        rows.append([label, *(figure(parts[part], "pct", notes) for part in ("stdev", "min", "max"))])
    years = set().union(*(cell_years(c) for c in cells))
    return table("metrics_stability", "Estabilidad (sobre los años que se muestran)",
                 ["Métrica", "Desviación típica", "Mínimo", "Máximo"], rows, notes,
                 [STDEV_NOTE, *asc606_extra(years)])


EV_ES = {"adjusted": "ajustado", "with_leases": "con arrendamientos",
         "pension_associates": "con pensiones y asociadas", "conservative": "conservador"}
YIELD_KIND_ES = {"adjusted": "ajustado", "adjusted_with_leases": "ajustado con arrendamientos",
                 "conservative": "conservador"}
YIELD_WINDOW_ES = {"last5": "5 años", "full": "periodo completo", "judgement": "ventana por criterio"}


def _yield_label(key: str) -> str:
    kind, window = key.removeprefix("fcf_yield_").rsplit("_", 1)
    return f"Rentabilidad FCF sobre VE {YIELD_KIND_ES[kind]} ({YIELD_WINDOW_ES[window]})"


def market_table(analysis: dict[str, Any]) -> str:
    market, notes = analysis["market"], Notes()
    last = analysis["latest_balance"]["fiscal_year"]
    rows = [["Precio", figure(market["price"], "plain", notes)],
            ["Capitalización (M)", figure(market["market_cap"], "millions", notes)],
            *[[f"VE {EV_ES[key]} (M)", figure(cell, "millions", notes)]
              for key, cell in market["ev"].items()],
            [f"PER (BPA {last})", figure(market["ratios"]["per"], "times", notes)],
            [f"VE / EBIT ({last})", figure(market["ratios"]["ev_ebit"], "times", notes)],
            [f"Precio / valor contable ({last})", figure(market["ratios"]["price_book"], "times",
                                                          notes)],
            *[[_yield_label(key), figure(cell, "pct", notes)]
              for key, cell in market["yields"].items()]]
    cells = [market["price"], market["market_cap"], *market["ev"].values(),
             *market["ratios"].values(), *market["yields"].values()]
    years = set().union(*(cell_years(c) for c in cells))
    return table("market", f"Ratios a precio de hoy ({analysis['currency']})", ["Ratio", "Valor"],
                 rows, notes, asc606_extra(years))
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1583 passed` y `All checks passed!`.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = 14
file = "src/valor/report.py"
old = 'value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)'
new = 'value.quantize(Decimal(1).scaleb(-places))'
tests = ["tests/test_report.py"]
note = "a tie is rounded to even"

[[mutation]]
task = 14
file = "src/valor/report.py"
old = '.replace("\0", ".")'
new = '.replace("\0", ",")'
tests = ["tests/test_report.py"]
note = "the thousands separator is a comma"

[[mutation]]
task = 14
file = "src/valor/report.py"
old = 'if text not in self.items:'
new = 'if True:'
tests = ["tests/test_report.py"]
note = "the same reason gets one footnote per cell"

[[mutation]]
task = 14
file = "src/valor/report.py"
old = '''return f"{spanish(Decimal(str(cell['value'])) / scale, places)}{suffix} {cell['mark']}"'''
new = '''return f"{spanish(Decimal(str(cell['value'])) / scale, places)}{suffix}"'''
tests = ["tests/test_report.py"]
note = "the mark is left off the figure"

[[mutation]]
task = 14
file = "src/valor/report.py"
old = 'else "---:" for i in range(len(header))]'
new = 'else "---" for i in range(len(header))]'
tests = ["tests/test_report.py"]
note = "the numeric columns are not right-aligned"

[[mutation]]
task = 14
file = "src/valor/report.py"
old = 'if all(c is None or c["value"] is None for c in cells):'
new = 'if False:'
tests = ["tests/test_report.py"]
note = "a line with no figure in any year takes a row"
```

En `tools/mutations.toml`, añade también:

```toml

[[mutation]]
task = 14
file = "src/valor/report.py"
old = 'return bool(found) and min(found) < ASC606_YEAR <= max(found)'
new = 'return bool(found) and min(found) <= ASC606_YEAR <= max(found)'
tests = ["tests/test_report.py"]
note = "a window that starts in 2018 is flagged as crossing it"

[[mutation]]
task = 14
file = "src/valor/report.py"
old = 'if statement == "is":  # the balance and the cash flow do not measure revenue'
new = 'if True:  # the balance and the cash flow do not measure revenue'
tests = ["tests/test_report.py"]
note = "the balance and the cash flow carry the ASC 606 note"

[[mutation]]
task = 14
file = "src/valor/report.py"
old = 'if "restated" not in (cell.get("flags") or ()) or cell.get("value") is None:'
new = 'if cell.get("value") is None:'
tests = ["tests/test_report.py"]
note = "every figure is listed as restated"

[[mutation]]
task = 14
file = "src/valor/report.py"
old = '[STDEV_NOTE, *asc606_extra(years)]'
new = 'asc606_extra(years)'
tests = ["tests/test_report.py"]
note = "the stability table does not say which deviation it shows"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 14
```

Esperado: diez líneas `KILLED   task 14: …` (la primera, `KILLED   task 14: a tie is rounded to even`) y ninguna que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add src/valor/report.py tests/test_report.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: report tables, Spanish formatting, restatements, stability and the ASC 606 note"
```

---

### Task 14B: `valor report-tables` (2 de 2): último periodo, Graham, competencia y la orden

Segunda parte. Se añaden a `report.py` las tablas del último periodo (trimestre, acumulado y LTM), los criterios de Graham y la competencia, `report_tables` (todas en el orden del informe, con la de reexpresiones tras la contabilidad si existe) y la orden `valor report-tables`, que llama a las mismas funciones que `metrics`, `graham`, `latest` y `compare`.

Decisiones fuera de la spec (anotadas en el plan):

1. **Sin último periodo** no se emite tabla: el resultado trae `latest_note` con la línea única que exige la spec. Sin pares no hay tabla de competencia.
2. **Mismos números que `metrics`**: el comando acepta `--years` (de 1 a 100, el `_years` del Plan 1), `--fcf-window` y `--lynch` como `valor metrics` y `--min-revenue-eur` como `valor graham`, para que el informe pueda reproducir exactamente lo que se consultó. **No acepta `--cost-of-capital`**: `analyse` solo lo devuelve en el JSON y ninguna tabla lo imprime, así que la opción no cambiaría nada de lo que el informe enseña (una opción que no se puede comprobar es una opción que miente); el informe usa el 8 % de `COST_OF_CAPITAL`.
3. **Los pares son una opción** (`--peers <par>...`, `nargs="*"`) y no argumentos posicionales como en `valor compare ACME PEER...`: la orden ya tiene la empresa como único posicional y los pares son opcionales (sin ellos no hay tabla de competencia). Es una diferencia de la línea de órdenes que se deja dicha aquí y en la ayuda de la opción.

**Files:**
- Create: `tests/test_report_cli.py`
- Modify: `src/valor/report.py`, `src/valor/cli.py`, `tests/test_report.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `analyse` (`analysis.py`), `graham`, `latest`, `compare`, `Entry`, `_accounts`, `_entry`, `_fx_book`, `_resolve_stored`, `_decimal_arg` (`cli.py`); `Notes`, `figure`, `table`, `cell_years`, `restatements_table`, `TABLE_ORDER` (14A).
- Produces: en `report.py`, `latest_tables`, `graham_table`, `compare_table`, `report_tables(analysis, accounts, graham, latest, comparison) -> dict[str, str]`; `valor report-tables <empresa> [--peers <par>...]` con `order`, `tables`, `markdown` y, si no hay informe intermedio, `latest_note`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_report.py`, sustituye:

```python
from valor.report import (
    ASC606_NOTE,
    METRIC_GROUPS,
    accounts_tables,
    cell_years,
    crosses_asc606,
    market_table,
    metrics_tables,
    restatements_table,
    spanish,
    stability_table,
    summary_figures,
)
```

por:

```python
from valor.report import (
    ASC606_NOTE,
    METRIC_GROUPS,
    TABLE_ORDER,
    accounts_tables,
    cell_years,
    compare_table,
    crosses_asc606,
    graham_table,
    latest_tables,
    market_table,
    metrics_tables,
    report_tables,
    restatements_table,
    restrict_years,
    spanish,
    stability_table,
    summary_figures,
)
```

En `tests/test_report.py`, añade al final:

```python


def latest_stub(ytd=True):
    keys = ("revenue", "gross_profit", "ebit", "net_profit_attrib", "cfo", "capex",
            "fcf_before_split")
    margins = ("gross_profit_margin", "ebit_margin", "net_profit_attrib_margin")
    lines = {k: {"current": cell(120_000_000), "prior": cell(100_000_000), "change": cell("0.2")}
             for k in keys}
    lines.update({k: {"current": cell("0.4"), "prior": cell("0.45")} for k in margins})
    block = {"period": {"months": 3, "start": "2022-07-01", "end": "2022-09-30"},
             "prior_period": {"months": 3, "start": "2021-07-01", "end": "2021-09-30"},
             "lines": lines}
    return {"available": True, "currency": "USD",
            "report": {"form": "10-Q", "filing_fp": "Q3", "filed": "2022-08-01"},
            "quarter": block, "year_to_date": block if ytd else None,
            "ltm": {"period": {"start": "2021-10-01", "end": "2022-09-30"},
                    "lines": {k: cell(440_000_000) for k in keys}}}


def test_the_latest_period_tables_say_which_report_and_that_it_is_unaudited():
    tables = latest_tables(latest_stub())
    assert list(tables) == ["latest_quarter", "latest_ytd", "latest_ltm"]
    assert tables["latest_quarter"].splitlines()[1] == (
        "**Trimestre 2022-07-01..2022-09-30 frente a 2021-07-01..2021-09-30 (informe 10-Q Q3, "
        "presentado 2022-08-01; cifras intermedias no auditadas)**")
    assert "| Ventas | 120,0 ✓ | 100,0 ✓ | 20,0 % ✓ |" in tables["latest_quarter"]
    assert "| Margen bruto | 40,0 % ✓ | 45,0 % ✓ |  |" in tables["latest_quarter"]
    assert "| Ventas | 440,0 ✓ |" in tables["latest_ltm"]
    assert "| FCF antes de la separación | 440,0 ✓ |" in tables["latest_ltm"]
    assert list(latest_tables(latest_stub(ytd=False))) == ["latest_quarter", "latest_ltm"]
    assert latest_tables({"available": False, "note": "no interim"}) == {}


def test_the_accounts_are_cut_to_the_years_the_metrics_show():
    full = accounts_stub()
    cut = restrict_years(full, [2023])
    assert cut["fiscal_years"] == [2023]
    assert all(set(line["values"]) == {"2023"} for line in cut["lines"])
    assert "2022" not in accounts_tables(cut)["accounts_is"]
    assert full["fiscal_years"] == [2022, 2023] and "2022" in full["lines"][0]["values"]  # intact
    assert restrict_years(full, ["2022", "2023"]) == full


def graham_stub():
    def crit(id_, label, verdict, why=None, years=()):
        return {"id": id_, "label": label, "verdict": verdict, "why": why, "years": list(years)}

    return {"criteria": [crit("size", "Tamaño", "pass", years=[2023]),
                         crit("dividends", "Dividendos", "covered", "covered_12_of_20_years",
                              range(2012, 2024)),
                         crit("per", "PER", "unknown", "per_share_refused:share_count_check:jump",
                              [2023])],
            "passed": 1, "covered": 1, "failed": 0, "unknown": 1, "of": 7}


def test_the_graham_table_lists_the_verdicts_and_the_years():
    text = graham_table(graham_stub())
    assert "|---|---|---|---|" in text  # every column of the table is text
    assert "| Tamaño | Cumple |  | 2023-2023 (1) |" in text
    assert "| Dividendos | Cumple (cubierto) | covered_12_of_20_years | 2012-2023 (12) |" in text
    assert "| PER | Desconocido | per_share_refused:share_count_check:jump | 2023-2023 (1) |" in text
    assert "- Superados 1 de 7; cubiertos 1; no superados 0; desconocidos 1" in text


def compare_stub():
    return {"companies": [{"name": "AAA", "period_end": "2023-12-31", "years_with_data": 3},
                          {"name": "BBB", "period_end": "2023-06-30", "years_with_data": 10}],
            "rows": [{"id": "revenue", "label": "Ventas", "kind": "amount",
                      "values": [cell(1_000_000_000, "Q"), cell(1_500_000_000)]},
                     {"id": "roic", "label": "ROIC", "kind": "ratio",
                      "values": [cell("0.12"), cell(None, reason="missing_input:ebit")]},
                     {"id": "per", "label": "PER", "kind": "ratio",
                      "values": [cell("12.5", "Q"), cell("9.5", "Q")]}],
            "not_covered": [{"company": "CCC", "reason": "not_fetched: run `valor fetch CCC`"}]}


def test_the_comparison_shows_each_period_end_coverage_and_who_is_not_covered():
    assert compare_table(compare_stub()) == "\n".join([
        "<!-- valor-table:compare -->",
        "**Competencia (importes en millones de euros)**",
        "",
        "| Cifra | AAA (2023-12-31; 3 años) | BBB (2023-06-30; 10 años) |",
        "|---|---:|---:|",
        "| Ventas | 1.000,0 Q | 1.500,0 ✓ |",
        "| ROIC | 12,0 % ✓ | — [1] |",
        "| PER | 12,5x Q | 9,5x Q |",
        "",
        "- [1] missing_input:ebit",
        "- No cubierta: CCC (not_fetched: run `valor fetch CCC`)",
        "<!-- /valor-table:compare -->"])


def full_analysis():
    market = {"price": cell("10", "Q"), "market_cap": cell(1_000_000_000, "Q"), "ev": {},
              "ratios": {"per": cell("12.5", "Q"), "ev_ebit": cell("9.5", "Q"),
                         "price_book": cell("1.2", "Q")},
              "yields": analysis_stub()["market"]["yields"]}
    return {**analysis_stub(), "series": metrics_stub()["series"], "market": market,
            "stability": stability_stub()}


def test_the_tables_come_in_report_order_and_are_the_same_every_time():
    args = (full_analysis(), accounts_stub(), graham_stub(), latest_stub(), compare_stub())
    first, second = report_tables(*args), report_tables(*args)
    assert first == second
    assert list(first) == [n for n in TABLE_ORDER if n != "restatements"]  # none is restated here
    assert list(report_tables(*args[:4], None)) == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements")]


def test_the_restatements_come_right_after_the_accounts_when_there_are_any():
    args = (full_analysis(), restated_accounts_stub(), graham_stub(), latest_stub(), compare_stub())
    order = list(report_tables(*args))
    assert order == list(TABLE_ORDER)
    assert order[order.index("accounts_cf") + 1] == "restatements"
```

Fichero `tests/test_report_cli.py`:

```python
import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

import valor.quote as market
from valor.cli import main
from valor.report import TABLE_ORDER
from valor.store import Store

from factories import seed_acme


@pytest.fixture
def env(tmp_path):
    seed_acme(tmp_path / "data" / "cache", interim=True)
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    ticks = iter(range(1, 100))
    monkeypatch.setattr(market, "now",
                        lambda: datetime(2026, 10, 21, 10, 0, next(ticks), tzinfo=UTC))


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def fetched(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    rows = [(date(2020, 10, 4) + timedelta(days=7 * k), Decimal("1.2")) for k in range(52)]
    Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite").replace_fx("USD", rows, "2026-10-21")


def test_report_tables_needs_a_fetched_company(capsys, env):
    code, out = run(capsys, env, "report-tables", "ACME")
    assert code == 1 and out["error"] == "not_fetched"


def test_report_tables_gives_every_table_in_order_and_the_same_bytes_twice(capsys, env):
    fetched(capsys, env)
    code, first = run(capsys, env, "report-tables", "ACME")
    _, second = run(capsys, env, "report-tables", "ACME")
    assert code == 0 and first == second
    # `restatements` exists only if some figure was restated: it may or may not be there
    assert [n for n in first["order"] if n != "restatements"] == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements")]
    assert first["markdown"] == "\n\n".join(first["tables"][n] for n in first["order"])
    text = first["tables"]["accounts_is"]
    assert text.startswith("<!-- valor-table:accounts_is -->\n**Cuenta de resultados (millones de USD")
    assert "| Revenue |" in text
    assert "latest_note" not in first and "latest_quarter" in first["tables"]


def test_the_peers_add_the_comparison_and_say_who_is_not_covered(capsys, env):
    fetched(capsys, env)
    _, out = run(capsys, env, "report-tables", "ACME", "--peers", "NOPE")
    assert out["order"][-1] == "compare"
    assert "- No cubierta: NOPE (not_fetched:" in out["tables"]["compare"]
    assert "| Ventas |" in out["tables"]["compare"]


def test_report_tables_takes_the_options_of_metrics_and_graham(capsys, env):
    fetched(capsys, env)
    _, out = run(capsys, env, "report-tables", "ACME", "--years", "2", "--min-revenue-eur", "100",
                 "--peers", "ACME")
    assert out["tables"]["accounts_is"].splitlines()[3] == "| Línea | 2020 | 2021 |"
    assert out["tables"]["metrics_returns"].splitlines()[3] == "| Métrica | 2020 | 2021 |"
    assert "ventas de al menos 100 millones de euros" in out["tables"]["graham"]
    code, out = run(capsys, env, "report-tables", "ACME", "--fcf-window", "7", "--lynch", "cyclical")
    assert code == 1 and out["error"] == "usage" and "between 7 and 3" in out["message"]
    for years in ("0", "101"):  # the Plan 1 bounds of --years
        code, out = run(capsys, env, "report-tables", "ACME", "--years", years)
        assert code == 1 and out["error"] == "usage"


def test_without_an_interim_report_the_note_says_so_instead_of_a_table(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", interim=False)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, out = run(capsys, env, "report-tables", "ACME")
    assert out["latest_note"] == "no interim report after the last annual report"
    assert not any(name.startswith("latest_") for name in out["order"])
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_report.py tests/test_report_cli.py -q -x
```

Esperado: error de recolección con `ImportError: cannot import name 'compare_table' from 'valor.report'`.

- [ ] **Step 3: Implementar**

En `src/valor/report.py`, sustituye:

```python
    return table("market", f"Ratios a precio de hoy ({analysis['currency']})", ["Ratio", "Valor"],
                 rows, notes, asc606_extra(years))
```

por:

```python
    return table("market", f"Ratios a precio de hoy ({analysis['currency']})", ["Ratio", "Valor"],
                 rows, notes, asc606_extra(years))


# ---- the latest period -----------------------------------------------------------------------

LATEST_ROWS = (
    ("revenue", "Ventas", "millions"), ("gross_profit", "Beneficio bruto", "millions"),
    ("ebit", "EBIT", "millions"), ("net_profit_attrib", "Beneficio atribuible", "millions"),
    ("cfo", "Caja operativa", "millions"), ("capex", "Capex", "millions"),
    ("fcf_before_split", "FCF antes de la separación", "millions"),
    ("gross_profit_margin", "Margen bruto", "pct"), ("ebit_margin", "Margen EBIT", "pct"),
    ("net_profit_attrib_margin", "Margen neto", "pct"))


def _span(period: dict[str, Any]) -> str:
    return f"{period.get('start') or '?'}..{period['end']}"


def _latest_comparison(name: str, title: str, block: dict[str, Any], report: dict[str, Any]) -> str:
    notes = Notes()
    rows = []
    for key, label, kind in LATEST_ROWS:
        cells = block["lines"][key]
        change = cells.get("change")
        rows.append([label, figure(cells["current"], kind, notes), figure(cells["prior"], kind, notes),
                     figure(change, "pct", notes) if change else ""])
    caption = (f"{title} {_span(block['period'])} frente a {_span(block['prior_period'])} "
               f"(informe {report['form']} {report['filing_fp']}, presentado {report['filed']}; "
               "cifras intermedias no auditadas)")
    return table(name, caption, ["Línea", "Actual", "Año anterior", "Variación"], rows, notes)


def latest_tables(latest: dict[str, Any]) -> dict[str, str]:
    if not latest.get("available"):
        return {}
    report, notes = latest["report"], Notes()
    out = {"latest_quarter": _latest_comparison("latest_quarter", "Trimestre",
                                                latest["quarter"], report)}
    if latest["year_to_date"]:
        out["latest_ytd"] = _latest_comparison("latest_ytd", "Acumulado", latest["year_to_date"],
                                               report)
    ltm = latest["ltm"]
    rows = [[label, figure(ltm["lines"][key], kind, notes)] for key, label, kind in LATEST_ROWS[:7]]
    out["latest_ltm"] = table(
        "latest_ltm", f"Últimos doce meses {_span(ltm['period'])} (millones de {latest['currency']})",
        ["Línea", "LTM"], rows, notes)
    return out


# ---- Graham and the competition --------------------------------------------------------------

VERDICTS = {"pass": "Cumple", "fail": "No cumple", "unknown": "Desconocido",
            "covered": "Cumple (cubierto)"}


def graham_table(result: dict[str, Any]) -> str:
    rows = []
    for criterion in result["criteria"]:
        years = criterion["years"]
        span = f"{years[0]}-{years[-1]} ({len(years)})" if years else NO_VALUE
        rows.append([criterion["label"], VERDICTS[criterion["verdict"]], criterion["why"] or "", span])
    extra = [f"Superados {result['passed']} de {result['of']}; cubiertos {result['covered']}; "
             f"no superados {result['failed']}; desconocidos {result['unknown']}"]
    return table("graham", "Criterios defensivos de Graham",
                 ["Criterio", "Resultado", "Motivo", "Años"], rows, Notes(), extra,
                 text_columns=(1, 2, 3))


COMPARE_KINDS = {"revenue_cagr5": "pct", "net_debt_ebit": "times", "interest_cover": "times",
                 "current_ratio": "times", "per": "times", "ev_ebit": "times",
                 "price_book": "times"}


def compare_table(result: dict[str, Any]) -> str:
    notes = Notes()
    heads = [f"{c['name']} ({c['period_end']}; {c['years_with_data']} años)"
             for c in result["companies"]]
    rows = []
    for row in result["rows"]:
        kind = ("millions" if row["kind"] == "amount" else COMPARE_KINDS.get(row["id"], "pct"))
        rows.append([row["label"], *(figure(cell, kind, notes) for cell in row["values"])])
    extra = [f"No cubierta: {skipped['company']} ({skipped['reason']})"
             for skipped in result["not_covered"]]
    return table("compare", "Competencia (importes en millones de euros)", ["Cifra", *heads], rows,
                 notes, extra)


def restrict_years(accounts: dict[str, Any], years: Iterable[int | str]) -> dict[str, Any]:
    """The accounts cut to the given fiscal years, so that the accounts tables and the metrics
    tables of one report have the same columns: a year that only appears as a comparative figure
    of the next report has accounts but no metrics (``Grid.years`` leaves it out)."""
    keep = {str(y) for y in years}
    return {**accounts,
            "fiscal_years": [y for y in accounts["fiscal_years"] if str(y) in keep],
            "lines": [{**line, "values": {y: v for y, v in line["values"].items() if y in keep}}
                      for line in accounts["lines"]]}


def report_tables(analysis: dict[str, Any], accounts: dict[str, Any], graham: dict[str, Any],
                  latest: dict[str, Any], comparison: dict[str, Any] | None) -> dict[str, str]:
    """Every table of the report by name, in report order."""
    built: dict[str, str] = {"summary_figures": summary_figures(analysis),
                             **accounts_tables(accounts), **metrics_tables(analysis),
                             "metrics_stability": stability_table(analysis),
                             "market": market_table(analysis), **latest_tables(latest),
                             "graham": graham_table(graham)}
    restated = restatements_table(accounts)
    if restated is not None:
        built["restatements"] = restated
    if comparison is not None:
        built["compare"] = compare_table(comparison)
    return {name: built[name] for name in TABLE_ORDER if name in built}
```

En `src/valor/cli.py`, sustituye:

```python
from valor.redact import redact
```

por:

```python
from valor.redact import redact
from valor.report import report_tables, restrict_years
```

En `src/valor/cli.py`, sustituye:

```python
    entries = [_entry(ctx, _resolve_stored(ctx, args.company))]
    not_covered: list[dict[str, str]] = []
    for ref in args.peers:
        try:
            entries.append(_entry(ctx, _resolve_stored(ctx, ref)))
        except CliError as exc:
            if exc.code == "ambiguous":  # a question for the user (exit code 2), not a gap
                raise
            not_covered.append({"company": ref, "reason": f"{exc.code}: {exc}"})
    _emit(compare(entries, not_covered, today=market.now().date(), years=args.years))
```

por:

```python
    entries = [_entry(ctx, _resolve_stored(ctx, args.company))]
    peers, not_covered = _peers(ctx, args.peers)
    _emit(compare([*entries, *peers], not_covered, today=market.now().date(), years=args.years))
```

En `src/valor/cli.py`, sustituye:

```python
def cmd_compare(ctx: Context, args: argparse.Namespace) -> None:
```

por:

```python
def _peers(ctx: Context, refs: list[str]) -> tuple[list[Entry], list[dict[str, str]]]:
    """The peers that are in the store, and for the others the reason they are not covered."""
    entries: list[Entry] = []
    not_covered: list[dict[str, str]] = []
    for ref in refs:
        try:
            entries.append(_entry(ctx, _resolve_stored(ctx, ref)))
        except CliError as exc:
            if exc.code == "ambiguous":  # a question for the user (exit code 2), not a gap
                raise
            not_covered.append({"company": ref, "reason": f"{exc.code}: {exc}"})
    return entries, not_covered


def cmd_compare(ctx: Context, args: argparse.Namespace) -> None:
```

En `src/valor/cli.py`, sustituye:

```python
# ---- entry point -----------------------------------------------------------------------------
```

por:

```python
def cmd_report_tables(ctx: Context, args: argparse.Namespace) -> None:
    """Read command: every table of the report as Markdown, from the same calls as ``metrics``,
    ``graham``, ``latest`` and ``compare``, so that the note can be checked against it."""
    company = _resolve_stored(ctx, args.company)
    main_entry = _entry(ctx, company)
    today = market.now().date()
    interim = ctx.store.facts(company.company_id, source=Source.SEC_XBRL, interim=True)
    peers, not_covered = _peers(ctx, args.peers)
    try:
        analysis = analyse(company, main_entry.facts, main_entry.quote, main_entry.fx,
                           years=args.years, today=today, fcf_window=args.fcf_window,
                           lynch=args.lynch)
        defensive = graham(company, main_entry.facts, main_entry.quote, main_entry.fx, today=today,
                           min_revenue_eur=_decimal_arg(args.min_revenue_eur, "--min-revenue-eur"))
        recent = latest(company, main_entry.facts, interim, main_entry.quote, main_entry.fx,
                        ctx.chart, ctx.mapping, today=today)
        comparison = (compare([main_entry, *peers], not_covered, today=today, years=args.years)
                      if args.peers else None)
    except AnalysisError as exc:
        raise CliError(exc.code, str(exc)) from exc
    accounts = restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"])
    tables = report_tables(analysis, accounts, defensive, recent, comparison)
    out: dict[str, Any] = {"company": company.name, "order": list(tables), "tables": tables,
                           "markdown": "\n\n".join(tables.values())}
    if not recent["available"]:
        out["latest_note"] = recent["note"]
    _emit(out)


# ---- entry point -----------------------------------------------------------------------------
```

En `src/valor/cli.py`, sustituye:

```python
    s = sub.add_parser("status", help="which companies and years are already fetched")
```

por:

```python
    s = sub.add_parser("report-tables", help="every table of the report as deterministic Markdown")
    s.add_argument("company")
    s.add_argument("--peers", nargs="*", default=[],
                   help="companies already fetched (an option here; `valor compare` takes them "
                        "as arguments)")
    s.add_argument("--years", type=_years, default=10)
    s.add_argument("--fcf-window", type=int, help="as in `valor metrics`")
    s.add_argument("--lynch", help="as in `valor metrics`")
    s.add_argument("--min-revenue-eur", default=format(MIN_REVENUE_EUR, "f"))
    s.set_defaults(func=cmd_report_tables)
    s = sub.add_parser("status", help="which companies and years are already fetched")
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1594 passed` y `All checks passed!`.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 14
file = "src/valor/report.py"
old = 'return {name: built[name] for name in TABLE_ORDER if name in built}'
new = 'return built'
tests = ["tests/test_report.py"]
note = "the restatements table is not placed after the accounts"

[[mutation]]
task = 14
file = "src/valor/report.py"
old = 'for skipped in result["not_covered"]]'
new = 'for skipped in result["not_covered"][:0]]'
tests = ["tests/test_report.py"]
note = "the comparison does not say which companies it could not cover"

[[mutation]]
task = 14
file = "src/valor/cli.py"
old = 'if not recent["available"]:'
new = 'if False:'
tests = ["tests/test_report_cli.py"]
note = "the note that says there is no interim report is never emitted"

[[mutation]]
task = 14
file = "src/valor/report.py"
old = 'if latest["year_to_date"]:'
new = 'if False:'
tests = ["tests/test_report.py"]
note = "the year-to-date table is never built"

[[mutation]]
task = 14
file = "src/valor/report.py"
old = 'detail.get("restated_in") or NO_VALUE])'
new = 'NO_VALUE])'
tests = ["tests/test_report.py"]
note = "the restatements table forgets the report that restated the figure"

[[mutation]]
task = 14
file = "src/valor/report.py"
old = 'detail.get("original_document") or NO_VALUE,'
new = 'NO_VALUE,'
tests = ["tests/test_report.py"]
note = "the restatements table forgets the report that printed the original figure"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 14
```

Esperado: dieciséis líneas `KILLED   task 14: …` (las diez de la 14A y estas seis) y ninguna que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add src/valor/report.py src/valor/cli.py tests/test_report.py tests/test_report_cli.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: valor report-tables, the latest period, Graham and the comparison in the report"
```

---

### Task 15: los conceptos del mapeo US GAAP que miden algo más ancho o más estrecho pasan a llevar la marca J (cuatro) y los totales de intereses entran como candidatos J

La revisión de la Task 9 del Plan 1 dejó aparcado esto para el Plan 2, que es quien consume las líneas: cuatro candidatos del mapeo `us-gaap` miden una cosa distinta de la línea a la que alimentan y no llevaban `judgement`, de modo que una cifra construida con ellos salía con `✓` limpio. Con las métricas ya a la vista se decide aquí. Se añade además, por la misma vía (candidatos con `judgement = true`), la salida que la spec pide para la cobertura de intereses cuando el emisor solo informa un total de gastos financieros (decisión 5).

| Línea | Candidato | Qué mide frente a la línea | Dónde acaba pesando |
|---|---|---|---|
| `other_intangibles` | `FiniteLivedIntangibleAssetsNet` | parte del total de intangibles (falta la vida indefinida) | `growth_capex_intangibles` (Tarea 8) |
| `finance_income` | `InterestAndOtherIncome` | los ingresos por intereses **y otros** | solo se muestra en `accounts` (ninguna métrica de la fase 1 la consume) |
| `capex_ppe` | `PaymentsToAcquireProductiveAssets` | PP&E **más** intangibles | el capex total y, por tanto, el FCF |
| `pretax_profit` | el segundo de la lista (`…MinorityInterestAndIncomeLossFromEquityMethodInvestments`) | excluye el resultado de las participadas, que el primero incluye | el tipo impositivo efectivo (Tarea 7) |

Decisiones fuera de la spec (anotadas en el plan):

1. **Los cuatro pasan a `judgement = true`.** Con el mismo criterio que ya se aplica a `LongTermDebtAndCapitalLeaseObligations` y a las inversiones a corto plazo: usar el concepto como si fuera la línea es un juicio, se ve con una `J` pegada a la marca (`✓J`) y la sigue cualquier cifra que lo use, porque `calc` une las banderas de sus entradas. No cambia ningún valor; cambia lo que el lector sabe. Las tablas del informe (Tarea 14) ya imprimen la marca tal cual, así que no hay que tocar `report.py`: se prueba abajo.
2. **El capex ancho no se suma al de intangibles.** `PaymentsToAcquireProductiveAssets` ya incluye los intangibles; si el emisor etiqueta además `PaymentsToAcquireIntangibleAssets`, el capex total contaría los intangibles dos veces. Un candidato con condición (`unless_tagged`) lo resolvería en el mapeo, pero el Plan 1 dejó una sola condición a propósito (la de `net_profit`) y una prueba lo fija; se hace en el cálculo: `total_capex` sale `missing` con `capex_ppe_includes_intangibles` en ese caso, y el FCF y el capex de mantenimiento heredan el hueco con su causa. Es mejor un hueco dicho que un FCF inflado en silencio. La lista de conceptos anchos (`BROAD_CAPEX`) es de US GAAP; el Plan 5 añade la suya para IFRS.
3. **Para eso la rejilla aprende a decir de qué concepto viene una cifra** (`Grid.concept(line, year)`), sin cambiar nada más de ella.
4. **Comprobado contra las empresas congeladas** (con el motor de la Tarea 14, antes de este cambio): ninguna de las cuatro empresas doradas usa `InterestAndOtherIncome` ni `PaymentsToAcquireProductiveAssets`; Coca-Cola usa `FiniteLivedIntangibleAssetsNet` en `other_intangibles` (2017–2023) y Micron y Walmart usan el segundo `pretax_profit` (Micron los diez años, Walmart 2017–2019). Las marcas de esas celdas pasan a `✓J`; las tablas doradas de la Tarea 16 y 17 ya nacen con ellas.
5. **Cobertura de intereses con un total de gastos financieros (spec, «si solo se informa el total de gastos financieros, se usa y se marca»).** La primera versión de este plan aplazaba la cobertura de todo emisor sin `InterestExpense` al Plan 5 con el argumento de que US GAAP no tiene un concepto único. Es cierto, pero la spec no pide un concepto único: pide usar el total y marcarlo. US GAAP tiene dos etiquetas de total que un emisor usa cuando no etiqueta `InterestExpense`: `InterestExpenseNonoperating` (gasto por intereses no operativo, que puede incluir algo más que la deuda) e `InterestAndDebtExpense` (intereses y otros costes de la deuda, como la amortización de los gastos de emisión: más ancho). Entran en `interest_expense_debt` como candidatos de menor rango, **en ese orden** (el primero es el más cercano a «intereses»), tras `InterestExpense` e `InterestExpenseDebt`, con `judgement = true`: la cobertura de un emisor que solo etiquete uno de ellos sale calculada y con `J` (`✓J`) en vez de hueco, porque `calc` ya une las banderas de sus entradas. No cambia ningún valor de quien etiqueta `InterestExpense`. **Sigue aplazado al Plan 5** solo el total de *costes financieros* de IFRS (`other_finance_costs`, que mezcla intereses, diferencias de cambio y otros). Las dos etiquetas las conozco por la taxonomía `us-gaap`, no por una consulta de red; si un emisor real las usa de otra forma, la marca `J` es justo el aviso. El paso 4b comprueba qué empresa dorada las usa.
6. **Efectos que el cambio tiene sobre el dato congelado y que las tablas doradas deben esperar** (comprobados aplicando el mapeo sobre una copia): `other_intangibles` de Coca-Cola pasa a `✓J` en 2017–2023 (2018 sale `✓JR` y 2023 `✓JN`, por las marcas de reexpresión y de «no está en la última presentación» que ya traía); las de Apple no cambian. `sbc` de Coca-Cola recibe tres entradas nuevas en `also_reported_not_used` (2020, 2022 y 2023) por el respaldo `AllocatedShareBasedCompensationExpense` de la Tarea 16. Ninguna prueba del Plan 1 depende de ello.

**Files:**
- Modify: `src/valor/data/mapping_us_gaap.toml`, `src/valor/calc.py`, `src/valor/metrics/capex.py`, `tests/metric_support.py`, `tests/test_chart.py`, `tests/test_calc.py`, `tests/test_capex.py`, `tests/test_ratios.py`, `tests/test_report.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Candidate.judgement` (`chart.py`), `Grid` (`calc.py`), `total_capex` (`metrics/capex.py`).
- Produces: `Grid.concept(line, year) -> str | None`; `BROAD_CAPEX` y `CAPEX_DOUBLE_COUNT` en `metrics/capex.py`; `C(..., concept=...)` en `metric_support.py`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_chart.py`, añade al final:

```python


def test_the_four_concepts_that_measure_something_else_than_their_line_are_judgements():
    _, mapping = load_us_gaap()

    def candidate(line, concept):
        return next(c for c in mapping.for_line(line) if c.concept == f"us-gaap:{concept}")

    wide = [("other_intangibles", "FiniteLivedIntangibleAssetsNet"),
            ("finance_income", "InterestAndOtherIncome"),
            ("capex_ppe", "PaymentsToAcquireProductiveAssets"),
            ("pretax_profit", "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterest"
                              "AndIncomeLossFromEquityMethodInvestments")]
    for line, concept in wide:
        assert candidate(line, concept).judgement, (line, concept)
    # the usual concept of each line stays plain, and ranks first
    for line, usual in [("other_intangibles", "IntangibleAssetsNetExcludingGoodwill"),
                        ("finance_income", "InvestmentIncomeInterest"),
                        ("capex_ppe", "PaymentsToAcquirePropertyPlantAndEquipment"),
                        ("pretax_profit", "IncomeLossFromContinuingOperationsBeforeIncomeTaxes"
                                          "ExtraordinaryItemsNoncontrollingInterest")]:
        first = mapping.for_line(line)[0]
        assert first.concept == f"us-gaap:{usual}" and not first.judgement and first.rank == 0
```

En `tests/test_chart.py`, añade al final:

```python


def test_the_two_totals_of_interest_are_judgement_fallbacks_after_the_plain_concepts():
    _, mapping = load_us_gaap()
    got = [(c.concept, c.judgement) for c in mapping.for_line("interest_expense_debt")]
    assert got == [("us-gaap:InterestExpense", False), ("us-gaap:InterestExpenseDebt", False),
                   ("us-gaap:InterestExpenseNonoperating", True),
                   ("us-gaap:InterestAndDebtExpense", True)]
```

En `tests/test_ratios.py`, sustituye:

```python
from metric_support import grid, q
```

por:

```python
from metric_support import C, grid, q
```

En `tests/test_ratios.py`, añade al final:

```python


def test_an_interest_cover_built_on_a_total_of_finance_costs_is_a_judgement():
    total = [C(3, flags=(Flag.JUDGEMENT,)), C(4, flags=(Flag.JUDGEMENT,))]
    out = interest_cover(lines(interest_expense_debt=total), 2023)
    assert out.value == 25 and out.mark == "✓J"  # 100 / 4, and the mark says it is a total
    assert interest_cover(lines(), 2023).mark == "✓"  # InterestExpense itself stays plain
```

En `tests/test_calc.py`, añade al final:

```python


def test_the_grid_says_which_concept_a_figure_was_read_from_and_none_when_there_is_no_figure():
    g = Grid(facts_of({"capex_ppe": {2022: None, 2023: -5}}))
    assert g.concept("capex_ppe", 2023) == "us-gaap:capex_ppe"
    assert g.concept("capex_ppe", 2022) is None  # a gap has no concept
    assert g.concept("cfo", 2023) is None  # a line the filer does not tag
    assert g.concept("capex_ppe", 1999) is None  # a year with no report
```

En `tests/metric_support.py`, sustituye:

```python
    value: Any
    status: Status = Status.OFFICIAL
    flags: tuple[Flag, ...] = ()
    reason: str | None = None
```

por:

```python
    value: Any
    status: Status = Status.OFFICIAL
    flags: tuple[Flag, ...] = ()
    reason: str | None = None
    concept: str | None = None  # the concept it was read from; by default ``us-gaap:<line>``
```

En `tests/metric_support.py`, sustituye:

```python
                unit="USD", currency="USD", document="DOC", concept=f"us-gaap:{line}", flags=c.flags)
```

por:

```python
                unit="USD", currency="USD", document="DOC", concept=c.concept or f"us-gaap:{line}",
                flags=c.flags)
```

En `tests/test_capex.py`, sustituye:

```python
from valor.metrics.capex import (
    capex_floor,
```

por:

```python
from valor.metrics.capex import (
    CAPEX_DOUBLE_COUNT,
    capex_floor,
```

En `tests/test_capex.py`, sustituye:

```python
from metric_support import C, grid
```

por:

```python
from metric_support import C, grid
```

En `tests/test_capex.py`, añade al final:

```python


BROAD = "us-gaap:PaymentsToAcquireProductiveAssets"


def broad(**extra):
    """Capex read from the concept that covers PP&E and intangibles together, a judgement."""
    ppe = [C(-90, flags=(Flag.JUDGEMENT,), concept=BROAD), C(-100, flags=(Flag.JUDGEMENT,), concept=BROAD)]
    return grid({"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": ppe,
                 "dep_ppe": [45, 50], "cfo": [300, 320], **extra}, years=Y)


def test_a_capex_read_from_the_wide_concept_is_a_judgement_and_so_is_every_figure_built_on_it():
    g = broad()
    assert total_capex(g, 2023).value == 100 and total_capex(g, 2023).mark == "✓J"
    assert fcf_simple(g, 2023).value == D("220") and fcf_simple(g, 2023).mark == "✓J"
    assert fcf(g, 2023).value == D("291")  # 320 - maintenance capex 29 (100 - growth 71)
    assert Flag.JUDGEMENT in fcf(g, 2023).flags


def test_the_wide_concept_is_not_added_to_the_intangibles_capex_it_already_contains():
    g = broad(capex_intangibles=[-15, -20])
    out = total_capex(g, 2023)
    assert out.value is None and out.reason == CAPEX_DOUBLE_COUNT == "capex_ppe_includes_intangibles"
    # the free cash flow and the maintenance capex say why, with the root cause named once
    for built in (fcf_simple(g, 2023), maintenance_capex(g, 2023), fcf(g, 2023)):
        assert built.value is None
        assert built.reason == f"missing_input:capex@2023({CAPEX_DOUBLE_COUNT})", built


def test_the_plain_concept_still_adds_the_intangibles_capex():
    g = base(capex_intangibles=[-15, -20], cfo=[300, 320])
    assert total_capex(g, 2023).value == 120  # PP&E 100 + intangibles 20: nothing wide, no hole
```

En `tests/test_report.py`, añade al final:

```python


def test_a_judgement_mark_is_printed_beside_the_figure_as_it_comes():
    from valor.report import Notes, figure

    assert figure(cell(3000000, "✓J"), "millions", Notes()) == "3,0 ✓J"
    assert figure(cell("0.0725", "QJ"), "pct", Notes()) == "7,3 % QJ"
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_chart.py tests/test_calc.py tests/test_capex.py tests/test_report.py -q
```

Esperado: `ImportError` con `CAPEX_DOUBLE_COUNT`.

- [ ] **Step 3: Implementar**

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
candidates = [{ concept = "InterestExpense" },
              { concept = "InterestExpenseDebt" }]
```

por:

```toml
# The last two are totals of finance costs, used when the filer tags neither of the first two:
# a judgement (J), the cover of interest is then computed on a wider figure and says so.
candidates = [{ concept = "InterestExpense" },
              { concept = "InterestExpenseDebt" },
              { concept = "InterestExpenseNonoperating", judgement = true },
              { concept = "InterestAndDebtExpense", judgement = true }]
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
candidates = [{ concept = "InvestmentIncomeInterest" }, { concept = "InterestAndOtherIncome" }]
```

por:

```toml
# The second one also holds other income: a judgement (J).
candidates = [{ concept = "InvestmentIncomeInterest" }, { concept = "InterestAndOtherIncome", judgement = true }]
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
  { concept = "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments" },
]
```

por:

```toml
  # Leaves the result of the equity-method investees out, which the first one includes: a judgement.
  { concept = "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments", judgement = true },
]
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
# Finite-lived intangibles are a part of the total: a fallback when the total is not tagged.
candidates = [{ concept = "IntangibleAssetsNetExcludingGoodwill" },
              { concept = "FiniteLivedIntangibleAssetsNet" }]
```

por:

```toml
# Finite-lived intangibles are a part of the total (no indefinite-lived ones): a fallback when the
# total is not tagged, and a judgement (J).
candidates = [{ concept = "IntangibleAssetsNetExcludingGoodwill" },
              { concept = "FiniteLivedIntangibleAssetsNet", judgement = true }]
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
candidates = [{ concept = "PaymentsToAcquirePropertyPlantAndEquipment", sign = -1 }, { concept = "PaymentsToAcquireProductiveAssets", sign = -1 }]
```

por:

```toml
# The second one covers PP&E and intangibles together: a judgement (J), and the capex of the
# intangibles is not added to it again (metrics/capex.py, BROAD_CAPEX).
candidates = [{ concept = "PaymentsToAcquirePropertyPlantAndEquipment", sign = -1 }, { concept = "PaymentsToAcquireProductiveAssets", sign = -1, judgement = true }]
```

En `src/valor/calc.py`, sustituye:

```python
    def tagged(self, line: str, year: int) -> bool:
        return self.v(line, year).value is not None
```

por:

```python
    def tagged(self, line: str, year: int) -> bool:
        return self.v(line, year).value is not None

    def concept(self, line: str, year: int) -> str | None:
        """The concept a figure was read from; None when there is no fact (a gap has no concept)."""
        fact = self._facts.get((line, year))
        return None if fact is None else fact.concept
```

En `src/valor/metrics/capex.py`, sustituye:

```python
from valor.calc import Grid, Val, calc, div
from valor.model import NOT_TAGGED, Flag

FLOOR_SHARE = Decimal("0.5")  # of the depreciation of PP&E
```

por:

```python
from valor.calc import Grid, Val, calc, div, missing
from valor.model import NOT_TAGGED, Flag

FLOOR_SHARE = Decimal("0.5")  # of the depreciation of PP&E
# Concepts that already hold the capex of the intangibles: adding the separate line would count it twice.
BROAD_CAPEX = frozenset({"us-gaap:PaymentsToAcquireProductiveAssets"})
CAPEX_DOUBLE_COUNT = "capex_ppe_includes_intangibles"
```

En `src/valor/metrics/capex.py`, sustituye:

```python
    """PP&E plus capitalised intangibles, as a positive amount (the chart stores outflows < 0)."""
    return calc(f"capex@{y}", lambda ppe, intangibles: -ppe - intangibles,
```

por:

```python
    """PP&E plus capitalised intangibles, as a positive amount (the chart stores outflows < 0)."""
    if g.concept("capex_ppe", y) in BROAD_CAPEX and g.tagged("capex_intangibles", y):
        return missing(f"capex@{y}", CAPEX_DOUBLE_COUNT)
    return calc(f"capex@{y}", lambda ppe, intangibles: -ppe - intangibles,
```

- [ ] **Step 4: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1602 passed` y `All checks passed!`.

- [ ] **Step 4b: Ver qué empresa dorada usa los dos totales de intereses**

Los datos congelados son los que ya hay; el cambio de la decisión 5 solo altera una cifra si algún emisor etiqueta uno de los dos totales y no `InterestExpense`. Ejecuta:

```bash
grep -rlE 'InterestExpenseNonoperating|InterestAndDebtExpense' tests/golden || echo "ninguna"
```

Esperado: **una sola ruta**, la del `companyfacts` de Coca-Cola (`tests/golden/KO/cache/f40d95a27b45227ea55e5728f2c46bb570e3a640.body`); Apple y las demás no salen. Coca-Cola etiqueta `InterestExpense` (2018 a 2025) e `InterestExpenseNonoperating` (2022 a 2025): `InterestExpense` es el candidato de rango 0 y gana, los valores coinciden, así que no cambia ninguna cifra ni el segundo aparece en `shadowed`. Las celdas doradas no cambian. **Si sale otra ruta, o ninguna**, el sospechoso es que ya no se capturó la misma Coca-Cola: comprueba con `.venv/bin/valor accounts KO --years 3` (tras un `fetch` con el dato congelado) que `interest_expense_debt` sale del concepto de rango 0 (`InterestExpense`) y sin `J`, y, si no, mira en el 10-K impreso qué cifra es y a qué concepto corresponde (`SOURCES.md` da la página) antes de seguir. Apple no debe aparecer: su `interest_expense_debt` de 2024 y 2025 sigue `not_tagged` (la Tarea 19 lo afirma).

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 15
file = "src/valor/data/mapping_us_gaap.toml"
old = '{ concept = "FiniteLivedIntangibleAssetsNet", judgement = true }'
new = '{ concept = "FiniteLivedIntangibleAssetsNet" }'
tests = ["tests/test_chart.py"]
note = "the finite-lived intangibles lose their judgement mark"

[[mutation]]
task = 15
file = "src/valor/data/mapping_us_gaap.toml"
old = '{ concept = "PaymentsToAcquireProductiveAssets", sign = -1, judgement = true }'
new = '{ concept = "PaymentsToAcquireProductiveAssets", sign = -1 }'
tests = ["tests/test_chart.py"]
note = "the wide capex concept loses its judgement mark"

[[mutation]]
task = 15
file = "src/valor/metrics/capex.py"
old = 'if g.concept("capex_ppe", y) in BROAD_CAPEX and g.tagged("capex_intangibles", y):'
new = 'if g.concept("capex_ppe", y) in BROAD_CAPEX and False:'
tests = ["tests/test_capex.py"]
note = "the intangibles capex is added to a capex that already contains it"

[[mutation]]
task = 15
file = "src/valor/metrics/capex.py"
old = 'if g.concept("capex_ppe", y) in BROAD_CAPEX and g.tagged("capex_intangibles", y):'
new = 'if g.tagged("capex_intangibles", y):'
tests = ["tests/test_capex.py"]
note = "any filer with intangibles capex loses its total capex, not only the wide-concept ones"
```

En `tools/mutations.toml`, añade también:

```toml

[[mutation]]
task = 15
file = "src/valor/data/mapping_us_gaap.toml"
old = '{ concept = "InterestAndDebtExpense", judgement = true }'
new = '{ concept = "InterestAndDebtExpense" }'
tests = ["tests/test_chart.py"]
note = "a total of interest and debt costs is used without the judgement mark"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 15
```

Esperado: cinco líneas `KILLED   task 15: …` (la primera, `KILLED   task 15: the finite-lived intangibles lose their judgement mark`) y ninguna línea que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add src/valor/data/mapping_us_gaap.toml src/valor/calc.py src/valor/metrics/capex.py tests/metric_support.py tests/test_chart.py tests/test_calc.py tests/test_capex.py tests/test_report.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: judgement mark on four wide or narrow US GAAP concepts, no double-counted capex"
```

---

### Task 16: Walmart, tercera empresa dorada, y lo que su dato real obliga a corregir

Walmart no es una empresa más del mismo molde: tiene minoritarios, un split 3 por 1 (febrero de 2024), cierre en enero (el ejercicio 2023 acaba el 31-01-2023), un año de efectivo en activos mantenidos para la venta y no etiqueta ni el total del pasivo ni el beneficio bruto. Se congela como tercera tabla dorada (cinco ejercicios, 2019 a 2023, más los datos de cada informe que explican algo) y se corrige lo que el dato real demuestra que el motor hacía mal. Cada corrección nace de una pregunta que el Plan 1 dejó abierta (decisión 24 del Plan 1: «Walmart, ejecutado en vivo el 2026-10-21 y sin congelar»):

| Residuo del Plan 1 | Lo que dice el dato congelado | Qué se hace |
|---|---|---|
| (a) `lease_current` y `lease_noncurrent` de 2019 en `conflict` | El 10-K del ejercicio 2020 imprime en la columna de 2019 «Capital lease and financing obligations due within one year: 729» y en la fila de arrendamientos financieros una raya (0). Dos conceptos del mismo rango, dos valores: el conflicto es real | Se deja como conflicto en `gaps` y se resuelve con una **override** (la herramienta que el Plan 1 construyó para esto); la prueba lo hace con el cliente |
| (b) `cf_cash_roll` falla en 2021 y 2022 por 1.848 M | **Causa probable, que esta tarea comprueba** (el Plan 1 no pudo): el estado de flujos imprime una fila «Change in cash and cash equivalents reclassified from (to) assets held for sale» de −1.848 (2021) y +1.848 (2022); el concepto `…IncludingDisposalGroupAndDiscontinuedOperations` del informe de 2021 vale 1.848. El efectivo que estaba en activos mantenidos para la venta queda fuera del total que el emisor etiqueta como cierre | Línea nueva del plan de cuentas `cash_disposal_group` y la identidad `cf_cash_roll` la suma del lado donde está |
| (c) sin `Liabilities` | Se deriva (Tarea 1), y la prueba lo ata a las filas impresas | Solo la prueba |
| (d) `net_profit` | Con el dato congelado Walmart **sí** etiqueta `ProfitLoss` («Consolidated net income») en todos los años: la derivación «atribuible + minoritarios» de la Tarea 1 no se usa aquí (el Plan 1 la veía `missing` con otro recorte de datos). `NetIncomeLoss` queda en `detail.shadowed` por la puerta de minoritarios, como debe | Solo la prueba, que exige `ProfitLoss` y que la identidad suma exactamente |

Hallazgos nuevos que salen de leer sus cifras (no estaban en la lista del Plan 1), con su arreglo:

* **Sin amortización total desde 2020.** A partir del ejercicio 2020 Walmart etiqueta la amortización con `DepreciationAmortizationAndAccretionNet` (valor igual a la fila impresa «Depreciation and amortization»), no con los dos conceptos del mapeo. Sin ella el suelo del capex de mantenimiento no se puede calcular y **el FCF de siete ejercicios sale `missing`**. El concepto es un poco más ancho (incluye acreción): se añade como último candidato con la marca J.
* **Sin `ShareBasedCompensation`.** El gasto en acciones solo está como `AllocatedShareBasedCompensationExpense` (la nota de remuneración, no el estado de flujos): candidato de rango inferior con la marca J.
* **Sin beneficio bruto etiquetado.** Walmart no imprime «gross profit»: el margen bruto salía `missing` en diez ejercicios. Cuarta derivación de `derive.py`, también una identidad del estado de resultados: beneficio bruto = ingresos − coste de ventas (la que la integridad ya comprueba cuando el emisor lo etiqueta). Nunca sustituye una cifra etiquetada y se niega si una de las dos partes está en conflicto.
* **Un fallo de `derive`, visto aquí.** Un flujo derivado dejaba **dos filas** en el almacén para el mismo año: la derivada (con sus fechas) y el hueco `not_tagged` (sin fecha de inicio), que no se cruzaban porque el agrupado distingue las dos. La rejilla se quedaba con la última, pero `gaps` seguía listando la línea como no etiquetada. Ahora el hueco desaparece cuando se deriva la línea.

Decisiones fuera de la spec (anotadas en el plan):

1. **El efectivo de un grupo en venta es una línea, no un ajuste de la fórmula**: `cash_disposal_group` (estado de flujos, saldo), opcional en la identidad (sin etiquetar cuenta 0) y con la marca J, porque el concepto significa «incluyendo el grupo en venta» y Walmart lo usa para la parte que no está en el total. Un emisor que lo usara como total haría fallar la identidad (se vería como `✓!`), nunca daría una cifra equivocada en silencio.
2. **Las tablas doradas de Walmart se siembran con las cifras de XBRL y las confirma el verificador contra el HTML del informe**: `tools/verify_golden_sources.py` busca cada número en la fila con el rótulo esperado y la columna del año; si un valor o un rótulo está mal, sale `NOT FOUND` y el comando falla. Es la misma barrera que usan Apple y Coca-Cola (el verificador, no el motor, es lo que da por buena la tabla).
3. **Los años 2019 a 2023, y no más**: los ejercicios cuyo informe propio no se deja leer como tabla (el 10-K de 2019 de Walmart no tiene encabezados reconocibles) se verifican en la columna comparativa del siguiente, como la spec permite para cifras que el original no imprime de forma legible.
4. **El BPA se ata a las dos mitades del split**: lo impreso en el último informe (1,91 / 1,42 / 1,62 para 2024, 2023 y 2022) y lo impreso antes del split (5,19 y 2,26 para 2020 y 2019), con la comprobación de que el motor divide entre 3 lo segundo y lo deja en `detail.split_adjustment`.

**Files:**
- Create: `tests/golden/WMT/` (lo escribe la herramienta de captura, paso del controlador), `tests/test_golden_walmart.py`
- Modify: `src/valor/data/chart.toml`, `src/valor/data/mapping_us_gaap.toml`, `src/valor/integrity.py`, `src/valor/derive.py`, `tests/golden_tables.py` (`WALMART*`, `ROW_LABELS`, las líneas nuevas de `STATEMENT_KIND` y los encabezados de `STATEMENT_HEADINGS`), `tests/golden/SOURCES.md` (lo regenera el controlador con el verificador), `tests/test_golden_sources.py`, `tests/test_chart.py`, `tests/test_integrity.py`, `tests/test_derive.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Identity`, `check_integrity` (`integrity.py`), `derive` (`derive.py`), `load_us_gaap` (`chart.py`), `Cell` y `cells` (`golden_tables.py`), `fetch_and_read`, `gaps_of`, `run_offline`, `stored_facts`, `assert_table`, `assert_identities_passed` (`golden_support.py`), `override` (`cli.py`).
- Produces: la línea `cash_disposal_group` (89 líneas en el plan de cuentas); `_gross_profit` en `derive.py`; `WALMART`, `WALMART_DEBT`, `WALMART_LEASES`, `WALMART_CASH`, `WALMART_RECLASS`, `WALMART_EPS`, `WALMART_EPS_PRINTED` en `golden_tables.py`.

- [ ] **Step 1 (CONTROLLER-ONLY, red en vivo): congelar el dato de Walmart**

El implementador **no ejecuta este paso**: no usa la red ni abre `~/.config/valor/config.toml`; si `tests/golden/WMT/` no existe, se detiene aquí y devuelve `NEEDS_CONTROLLER`. El controlador, con el agente de usuario de la SEC de Josemi (`VALOR_SEC_USER_AGENT` o `sec_user_agent` en su configuración, como en el Plan 1), ejecuta. `--as-of` fija la captura al día del plan: lo presentado después no entra, y un 10-K nuevo no puede cambiar lo que significan las pruebas.

```bash
.venv/bin/python tools/capture_golden.py WMT --as-of 2026-10-21 | tee /tmp/captura-wmt.txt
grep -ic "captured walmart" /tmp/captura-wmt.txt
```

Esperado: `1` (la herramienta imprime `captured <nombre que devuelva la SEC>`; no se fija el texto exacto porque depende del día de la captura). Después hace `git add tests/golden/WMT` y reanuda al implementador.

- [ ] **Step 2: Escribir las pruebas de las correcciones, que fallan**

En `tests/test_chart.py`, sustituye:

```python
    assert len(chart.lines) == 88  # 84 + commercial paper, two short-term borrowings, current LTD
```

por:

```python
    # 84 + commercial paper, two short-term borrowings, current LTD + the cash of a disposal group
    assert len(chart.lines) == 89
```

En `tests/test_chart.py`, sustituye:

```python
    "cash_cf"])
def test_every_candidate_of_a_cash_flow_line_has_the_sign_of_its_direction(line_id):
```

por:

```python
    "cash_cf", "cash_disposal_group"])
def test_every_candidate_of_a_cash_flow_line_has_the_sign_of_its_direction(line_id):
```

En `tests/test_chart.py`, sustituye:

```python
    assert negative == CASH_OUTFLOWS and CASH_OUTFLOWS <= cf and len(cf) == 20
```

por:

```python
    assert negative == CASH_OUTFLOWS and CASH_OUTFLOWS <= cf and len(cf) == 21
```

En `tests/test_chart.py`, añade al final:

```python


def test_the_disposal_group_cash_is_a_line_and_the_wider_concepts_walmart_needs_are_judgements():
    chart, mapping = load_us_gaap()
    line = chart.line("cash_disposal_group")
    assert (line.statement, line.kind, line.unit) == ("cf", "instant", "currency")
    [only] = mapping.for_line("cash_disposal_group")
    assert only.concept.endswith("IncludingDisposalGroupAndDiscontinuedOperations") and only.judgement
    amortisation = [(c.concept, c.judgement) for c in mapping.for_line("da_total")]
    assert amortisation[-1] == ("us-gaap:DepreciationAmortizationAndAccretionNet", True)
    assert not any(judgement for _, judgement in amortisation[:-1])
    assert [(c.concept, c.judgement) for c in mapping.for_line("sbc")] == [
        ("us-gaap:ShareBasedCompensation", False),
        ("us-gaap:AllocatedShareBasedCompensationExpense", True)]
```

En `tests/test_integrity.py`, añade al final:

```python


def walmart_cash(*, disposal=1_848):
    """Walmart in USD millions: 9,515 + 10,121 less 1,848 reclassified to held for sale = 17,788,
    then 17,788 - 4,802 + 1,848 back = 14,834. The 1,848 is outside the total it tags as closing."""
    facts = (statement(2020, cash_cf=9_515 * M)
             + statement(2021, cash_cf=17_788 * M, net_change_cash=10_121 * M)
             + statement(2022, cash_cf=14_834 * M, net_change_cash=-4_802 * M)
             + [untagged("cash_disposal_group", 2020), untagged("cash_disposal_group", 2022)])
    if disposal is not None:
        facts += statement(2021, cash_disposal_group=disposal * M)
    else:
        facts += [untagged("cash_disposal_group", 2021)]
    return facts


def test_cash_that_sat_in_a_disposal_group_closes_the_roll_on_the_side_where_it_is():
    marked, results = check_integrity(walmart_cash(), CHART, MAPPING)
    assert outcome(results, "cf_cash_roll", 2021) == PASS
    assert outcome(results, "cf_cash_roll", 2022) == PASS  # the group is in the opening balance
    assert {f.status for f in marked if f.value is not None} == {Status.OFFICIAL}


def test_without_that_cash_both_years_fail_and_a_wrong_amount_fails_too():
    for facts in (walmart_cash(disposal=None), walmart_cash(disposal=1_000)):
        marked, results = check_integrity(facts, CHART, MAPPING)
        assert outcome(results, "cf_cash_roll", 2021) == FAIL
        assert outcome(results, "cf_cash_roll", 2022) == FAIL
        assert {f.status for f in marked if f.fiscal_year == 2022 and f.value is not None} == {
            Status.OFFICIAL_INCONSISTENT}
```

En `tests/test_golden_sources.py`, añade al final:

```python


def test_a_statement_heading_matches_whatever_its_case_or_a_condensed_prefix():
    from golden_tables import STATEMENT_HEADINGS

    for kind, printed in (("income", "Consolidated Statements of Income"),
                          ("income", "CONDENSED CONSOLIDATED STATEMENTS OF OPERATIONS (Unaudited)"),
                          ("balance", "Condensed Consolidated Balance Sheets (Unaudited)"),
                          ("cash", "Consolidated Statements of Cash Flows")):
        assert re.search(STATEMENT_HEADINGS[kind], printed), (kind, printed)
    for printed in ("CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME",
                    "CONSOLIDATED STATEMENTS OF STOCKHOLDERS EQUITY"):
        assert not any(re.search(pattern, printed) for pattern in STATEMENT_HEADINGS.values())
    assert not re.search(STATEMENT_HEADINGS["cash"], "CONSOLIDATED BALANCE SHEETS")


def test_every_line_of_the_golden_tables_has_a_statement_to_be_read_from():
    from golden_tables import STATEMENT_KIND

    assert {c.line for c in cells()} <= set(STATEMENT_KIND)
```

En `tests/test_derive.py`, añade al final:

```python


def gross_lines(**given):
    return [flow(name, given.get(name)) for name in ("gross_profit", "revenue", "cost_of_sales")]


def test_gross_profit_is_revenue_less_cost_of_sales_when_the_filer_tags_no_gross_profit():
    gross = get(derive(gross_lines(revenue=567_762, cost_of_sales=429_000)), "gross_profit")
    assert (gross.status, gross.value, gross.concept) == (Status.OFFICIAL, 138_762 * M, None)
    assert gross.detail["components"] == {"revenue": "567762000000", "cost_of_sales": "429000000000"}
    assert "gross profit = revenue - cost of sales" in gross.detail["derived"]
    assert (gross.period_start, gross.period_end) == ("2022-10-01", "2023-09-30")


def test_a_gross_profit_the_filer_tags_is_never_replaced_or_derived_without_both_parts():
    tagged = get(derive(gross_lines(gross_profit=9_000, revenue=567_762, cost_of_sales=429_000)),
                 "gross_profit")
    assert tagged.value == 9_000 * M and "derived" not in tagged.detail
    for given in ({"revenue": 100}, {"cost_of_sales": 60}, {}):
        gross = get(derive(gross_lines(**given)), "gross_profit")
        assert (gross.status, gross.value, gross.reason) == (Status.MISSING, None, "not_tagged")


def test_a_part_in_conflict_refuses_the_derived_gross_profit():
    lines = gross_lines(revenue=100)
    lines[2] = Fact("c", "cost_of_sales", 2023, "2023-09-30", Source.SEC_XBRL, Status.CONFLICT,
                    period_start="2022-10-01", reason="conflict:concepts")
    gross = get(derive(lines), "gross_profit")
    assert (gross.status, gross.value) == (Status.MISSING, None)
    assert gross.reason == "component_unusable:cost_of_sales"


def test_a_derived_flow_replaces_the_untagged_gap_instead_of_sitting_beside_it():
    # the real gap carries no start date (nothing was read), the derived figure has its period
    gap = flow("gross_profit", None, start=None)
    out = derive([gap, flow("revenue", 100), flow("cost_of_sales", 60)])
    rows = [f for f in out if f.line_item == "gross_profit"]
    assert len(rows) == 1 and rows[0].value == 40 * M
    # an untouched gap stays: nothing to derive from, nothing replaced
    alone = [f for f in derive([gap, flow("revenue", 100)]) if f.line_item == "gross_profit"]
    assert len(alone) == 1 and alone[0].reason == "not_tagged"
```

- [ ] **Step 3: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_chart.py tests/test_integrity.py tests/test_derive.py tests/test_golden_sources.py -q
```

Esperado: `KeyError: 'cash_disposal_group'` y fallan diez pruebas (`10 failed`): cuatro de `test_chart.py` (la línea nueva, su fila parametrizada, `len(cf) == 21` y `len(chart.lines) == 89`), dos de `test_integrity.py`, tres de `test_derive.py` (la cuarta, la del beneficio bruto etiquetado, ya pasa) y la de los encabezados de `test_golden_sources.py`. La de las líneas sin estado pasa ahora y cuida el paso 6.

- [ ] **Step 4: Implementar las correcciones**

En `src/valor/data/chart.toml`, sustituye:

```toml
  { id = "cash_cf", statement = "cf", kind = "instant", unit = "currency", label = "Cash incl. restricted (cash-flow statement)" },
```

por:

```toml
  { id = "cash_cf", statement = "cf", kind = "instant", unit = "currency", label = "Cash incl. restricted (cash-flow statement)" },
  { id = "cash_disposal_group", statement = "cf", kind = "instant", unit = "currency", label = "Cash of a disposal group, outside the cash-flow total" },
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
[line.cash_cf]
candidates = [{ concept = "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents" }]
```

por:

```toml
[line.cash_cf]
candidates = [{ concept = "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents" }]
# Walmart tags with it the cash it moved to assets held for sale, which is outside the closing
# total above (the cash roll adds it on the side where it sits). The name says "including", so a
# filer using it as a total would fail the identity visibly: a judgement (J).
[line.cash_disposal_group]
candidates = [{ concept = "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsIncludingDisposalGroupAndDiscontinuedOperations", judgement = true }]
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
candidates = [{ concept = "DepreciationDepletionAndAmortization" }, { concept = "DepreciationAndAmortization" }]
```

por:

```toml
# The last one (Walmart from 2020) also holds accretion: slightly wider, so a judgement (J).
candidates = [{ concept = "DepreciationDepletionAndAmortization" }, { concept = "DepreciationAndAmortization" },
              { concept = "DepreciationAmortizationAndAccretionNet", judgement = true }]
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
[line.sbc]
candidates = [{ concept = "ShareBasedCompensation" }]
```

por:

```toml
[line.sbc]
# The expense of the remuneration note stands in for the cash-flow add-back when that is not
# tagged (Walmart): a judgement (J).
candidates = [{ concept = "ShareBasedCompensation" }, { concept = "AllocatedShareBasedCompensationExpense", judgement = true }]
```

En `src/valor/integrity.py`, sustituye:

```python
    roll = [(1, "cash_cf", 0), (-1, "cash_cf", -1), (-1, "net_change_cash", 0)]
```

por:

```python
    roll = [(1, "cash_cf", 0), (1, "cash_disposal_group", 0), (-1, "cash_cf", -1),
            (-1, "cash_disposal_group", -1), (-1, "net_change_cash", 0)]
```

En `src/valor/integrity.py`, sustituye:

```python
                 tuple(roll), anchor="net_change_cash"),
```

por:

```python
                 tuple(roll), anchor="net_change_cash", optional=("cash_disposal_group",)),
```

La identidad conserva el `anchor` (es lo que empareja el periodo anterior por fecha) y el `roll` conserva el ajuste del efecto del tipo de cambio que `identities` le añade después.

En `src/valor/derive.py`, sustituye:

```python
Three derivations, all recorded on the figure (``detail.derived`` and ``detail.components``) and
all run AFTER the integrity checks, so a derived total can never count as passing an identity:
```

por:

```python
Four derivations, all recorded on the figure (``detail.derived`` and ``detail.components``) and
all run AFTER the integrity checks, so a derived total can never count as passing an identity:
```

En `src/valor/derive.py`, sustituye:

```python
A component that is absent because the filer does not tag it is simply not part of the sum; a
```

por:

```python
* ``gross_profit``: revenue minus cost of sales, an accounting identity, when the filer tags both
  but no gross profit (Walmart prints no such row).

A component that is absent because the filer does not tag it is simply not part of the sum; a
```

En `src/valor/derive.py`, sustituye:

```python
_NET_PROFIT_HOW = ("accounting identity: net profit attributable + profit attributable to"
                   " minorities")
```

por:

```python
_NET_PROFIT_HOW = ("accounting identity: net profit attributable + profit attributable to"
                   " minorities")
_GROSS_PROFIT_HOW = "accounting identity: gross profit = revenue - cost of sales"
```

En `src/valor/derive.py`, sustituye:

```python
def derive(facts: Iterable[Fact]) -> list[Fact]:
```

por:

```python
def _gross_profit(by_line: dict[str, Fact], template: Fact) -> Fact | None:
    revenue, cost = by_line.get("revenue"), by_line.get("cost_of_sales")
    if _state(revenue) == "absent" or _state(cost) == "absent":
        return None
    for name, part in (("revenue", revenue), ("cost_of_sales", cost)):
        if _state(part) == "unusable":
            return _refused("gross_profit", template, f"component_unusable:{name}")
    return _build("gross_profit", [("revenue", revenue), ("cost_of_sales", cost)],  # type: ignore[list-item]
                  _GROSS_PROFIT_HOW, revenue.value - cost.value)  # type: ignore[union-attr, operator]


def derive(facts: Iterable[Fact]) -> list[Fact]:
```

En `src/valor/derive.py`, sustituye:

```python
                            ("net_profit", lambda b, t=template: _net_profit(b, t))):
```

por:

```python
                            ("net_profit", lambda b, t=template: _net_profit(b, t)),
                            ("gross_profit", lambda b, t=template: _gross_profit(b, t))):
```

En `src/valor/derive.py`, sustituye:

```python
    out: list[Fact] = []
    placed: set[tuple[bool, str | None, str, str]] = set()
    for f in facts:
        key = (Flag.INTERIM in f.flags, f.period_start, f.period_end, f.line_item)
        if key in made:
            out.append(made[key])
            placed.add(key)
        else:
            out.append(f)
```

por:

```python
    out: list[Fact] = []
    placed: set[tuple[bool, str | None, str, str]] = set()
    derived_lines = {(interim, end, line) for interim, _, end, line in made}
    for f in facts:
        key = (Flag.INTERIM in f.flags, f.period_start, f.period_end, f.line_item)
        if key in made:
            out.append(made[key])
            placed.add(key)
        elif _needs(f) and (key[0], f.period_end, f.line_item) in derived_lines:
            continue  # the gap of a flow has no start date: the derived figure replaces it
        else:
            out.append(f)
```

En `tests/golden_tables.py`, sustituye:

```python
    "income": r"^CONSOLIDATED STATEMENTS? OF (OPERATIONS|INCOME|EARNINGS)$",
    "balance": r"^CONSOLIDATED BALANCE SHEETS?$",
    "cash": r"^CONSOLIDATED STATEMENTS? OF CASH FLOWS$",
```

por:

```python
    # Case-insensitive and open at both ends: Walmart and Micron print "Consolidated Statements of
    # Income" in mixed case, and a 10-Q "CONDENSED CONSOLIDATED STATEMENTS OF OPERATIONS (Unaudited)".
    # "...OF COMPREHENSIVE INCOME" and "...OF STOCKHOLDERS EQUITY" still do not match.
    "income": r"(?i)CONSOLIDATED STATEMENTS? OF (OPERATIONS|INCOME|EARNINGS)",
    "balance": r"(?i)CONSOLIDATED BALANCE SHEETS?",
    "cash": r"(?i)CONSOLIDATED STATEMENTS? OF CASH FLOWS",
```

- [ ] **Step 5: Ver pasar las pruebas de las correcciones**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_chart.py tests/test_integrity.py tests/test_derive.py tests/test_golden_sources.py -q
```

Esperado: ningún fallo en los cuatro ficheros.

- [ ] **Step 6: Las tablas doradas**

Las cifras de `WALMART*` son **provisionales**: no se pueden saber antes de la captura. Las comprueba el controlador cifra a cifra contra el informe en el paso 7 y, si alguna cambia, ajusta la celda y los valores a mano de `tests/test_golden_walmart.py` que dependan de ella (la suma de las filas de reclasificación, `sbc` de 2022, el tramo de años de `assert_identities_passed`).

En `tests/golden_tables.py`, sustituye:

```python
AAPL_CIK, KO_CIK = "320193", "21344"
```

por:

```python
# USD millions, fiscal years ended 31 January (fiscal 2023 = the year to 31-01-2023). Walmart Inc.
# Form 10-K. "Net sales" is the revenue the engine uses (total revenues add membership income).
WALMART = {
    "revenue": {2023: "605881", 2022: "567762", 2021: "555233", 2020: "519926", 2019: "510329"},
    "cost_of_sales": {2023: "463721", 2022: "429000", 2021: "420315", 2020: "394605",
                      2019: "385301"},
    "net_profit": {2023: "11292", 2022: "13940", 2021: "13706", 2020: "15201", 2019: "7179"},
    "net_profit_attrib": {2023: "11680", 2022: "13673", 2021: "13510", 2020: "14881",
                          2019: "6670"},
    "total_assets": {2023: "243197", 2022: "244860", 2021: "252496", 2020: "236495",
                     2019: "219295"},
    "equity_attrib": {2023: "76693", 2022: "83253", 2021: "80925", 2020: "74669", 2019: "72496"},
    "total_equity": {2023: "83754", 2022: "91891", 2021: "87531", 2020: "81552", 2019: "79634"},
    "temporary_equity": {2023: "237"},
    "cfo": {2023: "28841", 2022: "24181", 2021: "36074", 2020: "25255", 2019: "27753"},
    "capex_ppe": {2023: "-16857", 2022: "-13106", 2021: "-10264", 2020: "-10705", 2019: "-10344"},
    "da_total": {2023: "10945", 2022: "10658", 2021: "11152", 2020: "10987", 2019: "10678"},
}
# Printed as three rows: Walmart has no single short-term debt line, nor total liabilities.
WALMART_DEBT = {
    "st_borrowings_total": {2023: "372", 2022: "410", 2021: "224", 2020: "575", 2019: "5225"},
    "lt_debt_current": {2023: "4191", 2022: "2803", 2021: "3115", 2020: "5362", 2019: "1876"},
    "lt_debt": {2023: "34649", 2022: "34864", 2021: "41194", 2020: "43714", 2019: "43520"},
}
# 2019 is printed as capital leases (729, 6,683) and, in the same report, a dash on the finance
# lease rows: two concepts of the same rank with two values, resolved by an override in the test.
WALMART_LEASES = {
    "lease_current": {2020: "511", 2019: "729"},
    "lease_noncurrent": {2020: "4307", 2019: "6683"},
}
WALMART_CASH = {
    "cash_cf": {2023: "8841", 2022: "14834", 2021: "17788", 2020: "9515", 2019: "7756"},
    "net_change_cash": {2023: "-5993", 2022: "-4802", 2021: "10121", 2020: "1759"},
}
# The row that closes the cash roll in 2021 and 2022: cash moved to (from) assets held for sale.
WALMART_RECLASS = {"cash_reclassified_held_for_sale": {2022: "1848", 2021: "-1848"}}
# Diluted EPS as the latest report prints it (after the 3-for-1 split of February 2024) and as
# the reports before the split printed it (the engine divides these by 3).
WALMART_EPS = {2024: "1.91", 2023: "1.42", 2022: "1.62"}
WALMART_EPS_PRINTED = {2020: "5.19", 2019: "2.26"}

AAPL_CIK, KO_CIK, WMT_CIK = "320193", "21344", "104169"
```

En `tests/golden_tables.py`, sustituye:

```python
STATEMENT_HEADINGS = {
```

por:

```python
STATEMENT_KIND.update({  # Walmart (task 16): the lines the Apple and Coca-Cola tables did not bring
    "total_equity": "balance", "temporary_equity": "balance", "st_borrowings_total": "balance",
    "lt_debt_current": "balance", "lt_debt": "balance", "lease_current": "balance",
    "lease_noncurrent": "balance",
    "da_total": "cash", "cash_cf": "cash", "net_change_cash": "cash",
    "cash_reclassified_held_for_sale": "cash",
    "eps_diluted_as_printed": "income",
})
STATEMENT_HEADINGS = {
```

En `tests/golden_tables.py`, sustituye:

```python
    ("AAPL", "other_investing"): r"^other$",
}
```

por:

```python
    ("AAPL", "other_investing"): r"^other$",
    ("WMT", "net_profit"): r"^consolidated net income$",
    ("WMT", "net_profit_attrib"): r"^consolidated net income attributable to walmart$",
    ("WMT", "cost_of_sales"): r"^cost of sales$",
    ("WMT", "equity_attrib"): r"^total walmart shareholders.? equity$",
    ("WMT", "temporary_equity"): r"^redeemable noncontrolling interest$",
    ("WMT", "cfo"): r"^net cash provided by operating activities$",
    ("WMT", "capex_ppe"): r"^payments for property and equipment$",
    ("WMT", "da_total"): r"^depreciation and amortization$",
    ("WMT", "st_borrowings_total"): r"^short-term borrowings$",
    ("WMT", "lt_debt_current"): r"^long-term debt due within one year$",
    ("WMT", "lt_debt"): r"^long-term debt$",
    ("WMT", "lease_current"):
        r"^(capital lease and financing|finance lease) obligations due within one year$",
    ("WMT", "lease_noncurrent"):
        r"^long-term (capital lease and financing|finance lease) obligations$",
    ("WMT", "cash_cf"): r"^cash, cash equivalents and restricted cash at end of year$",
    ("WMT", "net_change_cash"):
        r"^net increase \(decrease\) in cash, cash equivalents and restricted cash$",
    ("WMT", "cash_reclassified_held_for_sale"): r"^change in cash and cash equivalents reclassified",
    ("WMT", "eps_diluted"): r"^diluted net income per common share attributable to walmart$",
    ("WMT", "eps_diluted_as_printed"):
        r"^diluted net income per common share attributable to walmart$",
}
```

En `tests/golden_tables.py`, sustituye:

```python
    for line, by_year in APPLE_RESTATED.items():
        for year, value in by_year.items():
            yield Cell("AAPL", AAPL_CIK, line, year, value, False, restated=True)
```

por:

```python
    for line, by_year in APPLE_RESTATED.items():
        for year, value in by_year.items():
            yield Cell("AAPL", AAPL_CIK, line, year, value, False, restated=True)
    for table in (WALMART, WALMART_DEBT, WALMART_LEASES, WALMART_CASH, WALMART_RECLASS):
        for line, by_year in table.items():
            for year, value in by_year.items():
                yield Cell("WMT", WMT_CIK, line, year, value, False)
    for line, by_year in (("eps_diluted", WALMART_EPS), ("eps_diluted_as_printed", WALMART_EPS_PRINTED)):
        for year, value in by_year.items():
            yield Cell("WMT", WMT_CIK, line, year, value, True)
```

- [ ] **Step 7 (CONTROLLER-ONLY, red en vivo): releer cada cifra en el informe de origen**

El implementador **no ejecuta este paso**: no usa la red ni abre `~/.config/valor/config.toml`; se detiene aquí y devuelve `NEEDS_CONTROLLER`. El controlador, con el User-Agent de la SEC de Josemi, descarga los 10-K, busca cada número en la fila con su rótulo y la columna de su año y reescribe `tests/golden/SOURCES.md` (tarda unos minutos: los informes de Apple y Coca-Cola también se releen):

```bash
.venv/bin/python tools/verify_golden_sources.py
grep -c "NOT FOUND" tests/golden/SOURCES.md
```

Esperado: `0 not found` y `0`. Si una celda de Walmart sale `NOT FOUND`, el controlador relee el 10-K a mano, corrige la cifra (o la etiqueta de fila de `ROW_LABELS`) en `tests/golden_tables.py`, nunca el motor, y repite; después hace `git add tests/golden/SOURCES.md` y reanuda al implementador.

- [ ] **Step 8: La prueba dorada de Walmart**

Fichero `tests/test_golden_walmart.py`:

```python
"""Golden tests on Walmart (frozen SEC data, tools/capture_golden.py WMT).

A retailer with minorities, a 3-for-1 split, a year of cash held for sale, and no total-liabilities
nor gross-profit row. The expected figures (tests/golden_tables.py) are the ones the 10-K prints,
re-read in the filing by tools/verify_golden_sources.py. The three things this company's real data
forced the engine to learn have a test each: the cash roll, the amortisation and the gross profit.
"""

from decimal import Decimal

from golden_support import (
    assert_identities_passed,
    assert_table,
    fetch_and_read,
    gaps_of,
    golden_cache,
    run_offline,
    stored_facts,
)
from golden_tables import (
    WALMART,
    WALMART_CASH,
    WALMART_DEBT,
    WALMART_EPS,
    WALMART_EPS_PRINTED,
    WALMART_LEASES,
    WALMART_RECLASS,
)

from valor.model import Flag

CIK = "sec:0000104169"
M = 10**6
YEARS = range(2019, 2024)


def read(capsys, tmp_path):
    return fetch_and_read(capsys, tmp_path, golden_cache("WMT"), "WMT")


def table(name: str, year: int) -> Decimal:
    return Decimal({**WALMART, **WALMART_DEBT, **WALMART_CASH}[name][year])


def test_walmart_five_years_match_the_filings(capsys, tmp_path):
    report, _, lines = read(capsys, tmp_path)
    assert_table(lines, WALMART)
    assert_table(lines, WALMART_DEBT)
    assert_table(lines, WALMART_CASH)
    assert report["currency"] == "USD" and report["share_count_check"] == "ok"
    conflicts = [(line, y) for line, by_year in lines.items() for y, cell in by_year.items()
                 if cell["status"] == "conflict"]
    assert conflicts == [("lease_current", "2019"), ("lease_noncurrent", "2019")]  # the real one


def test_the_2019_lease_conflict_is_real_and_an_override_resolves_it(capsys, tmp_path):
    read(capsys, tmp_path)
    disputed = {(r["line_item"], r["fiscal_year"]): r for r in
                gaps_of(capsys, tmp_path, "WMT")["unavailable_or_disputed"]
                if r["status"] == "conflict"}
    assert set(disputed) == {("lease_current", 2019), ("lease_noncurrent", 2019)}
    found = {a["concept"]: a["value"] for a in disputed[("lease_current", 2019)]["detail"]["alternatives"]}
    assert found == {"us-gaap:FinanceLeaseLiabilityCurrent": "0",
                     "us-gaap:CapitalLeaseObligationsCurrent": "729000000"}
    why = ("the 2020 10-K prints the 2019 column as capital lease and financing obligations "
           "(729; 6,683) and a dash on the finance lease rows: the dash is the new tag's zero")
    for concept, line in (("us-gaap:CapitalLeaseObligationsCurrent", "lease_current"),
                          ("us-gaap:CapitalLeaseObligationsNoncurrent", "lease_noncurrent")):
        run_offline(capsys, tmp_path, "override", "WMT", concept, line, "--from", "2018-02-01",
                    "--to", "2019-01-31", "--reason", why)
    run_offline(capsys, tmp_path, "fetch", "WMT", "--years", "12")
    accounts = run_offline(capsys, tmp_path, "accounts", "WMT", "--years", "12")
    lines = {line["line_item"]: line["values"] for line in accounts["lines"]}
    assert_table(lines, WALMART_LEASES)
    cell = lines["lease_current"]["2019"]
    assert cell["mark"] == "✓J" and "judgement" in cell["flags"]
    effects = [(o["effect"], o["figures"]) for o in gaps_of(capsys, tmp_path, "WMT")["overrides"]]
    assert effects == [("applied", 1), ("applied", 1)]


def test_the_cash_roll_closes_in_2021_and_2022_because_the_cash_held_for_sale_is_counted(
        capsys, tmp_path):
    _, _, lines = read(capsys, tmp_path)
    gaps = gaps_of(capsys, tmp_path, "WMT")
    assert gaps["official_inconsistent"] == []
    assert_identities_passed(gaps, {"cf_cash_roll": range(2018, 2027),
                                    "cf_net_change": range(2017, 2027),
                                    "bs_balance": range(2017, 2027)})
    # by hand, from the rows the statement prints: this is the cause the engine now accounts for
    reclass = {y: Decimal(v) for y, v in WALMART_RECLASS["cash_reclassified_held_for_sale"].items()}
    assert (table("cash_cf", 2020) + table("net_change_cash", 2021) + reclass[2021]
            == table("cash_cf", 2021))  # 9,515 + 10,121 - 1,848
    assert (table("cash_cf", 2021) + table("net_change_cash", 2022) + reclass[2022]
            == table("cash_cf", 2022))  # 17,788 - 4,802 + 1,848
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    group = facts[("cash_disposal_group", 2021)]
    assert group.value == 1_848 * M and Flag.JUDGEMENT in group.flags
    assert group.concept.endswith("IncludingDisposalGroupAndDiscontinuedOperations")
    assert lines["cash_cf"]["2021"]["mark"] == "✓" and lines["cfo"]["2022"]["mark"] == "✓"


def test_the_parent_share_and_the_consolidated_profit_are_apart_and_add_up(capsys, tmp_path):
    read(capsys, tmp_path)
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    for year in YEARS:
        profit, parent = facts[("net_profit", year)], facts[("net_profit_attrib", year)]
        minorities = facts[("minorities_pl", year)]
        assert profit.concept == "us-gaap:ProfitLoss" and "derived" not in profit.detail
        assert profit.value - parent.value == minorities.value
        # NetIncomeLoss is the parent share: the gate keeps it from standing in for the total
        assert any(s["concept"] == "us-gaap:NetIncomeLoss" for s in profit.detail["shadowed"])


def test_what_walmart_does_not_print_is_derived_from_what_it_prints_and_says_so(capsys, tmp_path):
    read(capsys, tmp_path)
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    for year in YEARS:
        temporary = table("temporary_equity", year) if year == 2023 else Decimal(0)
        liabilities = facts[("total_liabilities", year)]
        assert liabilities.value == (table("total_assets", year) - table("total_equity", year)
                                     - temporary) * M
        assert "identity" in liabilities.detail["derived"]
        debt = facts[("st_debt", year)]
        assert debt.value == (table("st_borrowings_total", year) + table("lt_debt_current", year)) * M
        gross = facts[("gross_profit", year)]
        assert gross.value == (table("revenue", year) - table("cost_of_sales", year)) * M
        assert gross.detail["components"] == {"revenue": str(table("revenue", year) * M),
                                              "cost_of_sales": str(table("cost_of_sales", year) * M)}
    # one row per year: the derived figure replaced the untagged gap instead of sitting beside it
    rows = [f for f in stored_facts(tmp_path, CIK) if f.line_item == "gross_profit"]
    assert len(rows) == len({f.fiscal_year for f in rows})
    gaps = gaps_of(capsys, tmp_path, "WMT")
    assert 2022 not in gaps["not_tagged_by_line"].get("gross_profit", [])


def test_the_amortisation_and_the_share_based_expense_walmart_needs_are_judgements(
        capsys, tmp_path):
    _, _, lines = read(capsys, tmp_path)
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    assert facts[("da_total", 2022)].concept == "us-gaap:DepreciationAmortizationAndAccretionNet"
    assert lines["da_total"]["2022"]["mark"] == "✓J" and lines["sbc"]["2022"]["mark"] == "✓J"
    assert facts[("sbc", 2022)].value == 1_163 * M
    assert facts[("sbc", 2022)].concept == "us-gaap:AllocatedShareBasedCompensationExpense"
    # without them the maintenance capex, and the FCF built on it, would be missing from 2020 on
    assert lines["cfo"]["2022"]["value"] is not None


def test_walmart_per_share_figures_are_on_the_basis_of_the_latest_report_after_the_split(
        capsys, tmp_path):
    _, _, lines = read(capsys, tmp_path)
    assert_table(lines, {"eps_diluted": WALMART_EPS}, millions=False)
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    for year, printed in WALMART_EPS_PRINTED.items():
        eps = facts[("eps_diluted", year)]
        assert eps.value == Decimal(printed) / 3  # 5.19 -> 1.73; 2.26 -> 0.7533...
        assert eps.detail["split_adjustment"]["factor"] == "3"
        assert Decimal(eps.detail["split_adjustment"]["from_value"]) == Decimal(printed)
        assert Flag.RESTATED not in eps.flags  # a split is not a correction
```

- [ ] **Step 9: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1619 passed` y `All checks passed!`.

- [ ] **Step 10: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 16
file = "src/valor/integrity.py"
old = '(-1, "cash_disposal_group", -1), '
new = ''
tests = ["tests/test_integrity.py"]
note = "the disposal-group cash of the opening balance is forgotten"

[[mutation]]
task = 16
file = "src/valor/integrity.py"
old = 'optional=("cash_disposal_group",)),'
new = 'optional=()),'
tests = ["tests/test_integrity.py"]
note = "a filer without a disposal group can no longer have its cash roll checked"

[[mutation]]
task = 16
file = "src/valor/derive.py"
old = '_GROSS_PROFIT_HOW, revenue.value - cost.value)'
new = '_GROSS_PROFIT_HOW, revenue.value + cost.value)'
tests = ["tests/test_derive.py"]
note = "gross profit adds the cost of sales"

[[mutation]]
task = 16
file = "src/valor/derive.py"
old = 'elif _needs(f) and (key[0], f.period_end, f.line_item) in derived_lines:'
new = 'elif False:'
tests = ["tests/test_derive.py"]
note = "a derived flow leaves its untagged gap behind"

[[mutation]]
task = 16
file = "src/valor/data/mapping_us_gaap.toml"
old = '{ concept = "DepreciationAmortizationAndAccretionNet", judgement = true }'
new = '{ concept = "DepreciationAmortizationAndAccretionNet" }'
tests = ["tests/test_chart.py"]
note = "the wider amortisation concept loses its judgement mark"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 16
```

Esperado: `KILLED   task 16: the disposal-group cash of the opening balance is forgotten` y ninguna línea que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 11: Commit**

Ejecuta:

```bash
git add src/valor/data/chart.toml src/valor/data/mapping_us_gaap.toml src/valor/integrity.py src/valor/derive.py tests/golden tests/golden_tables.py tests/test_golden_sources.py tests/test_golden_walmart.py tests/test_chart.py tests/test_integrity.py tests/test_derive.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: Walmart as the third golden company, cash held for sale, gross profit and amortisation"
```

---

### Task 17: Micron, la empresa cíclica, y lo que un año de pérdidas obliga a corregir

Micron fabrica memoria: sus ingresos caen un 49 % en el ejercicio 2023 (de 30.758 a 15.540 M USD), el año cierra con pérdidas (−5.833 M) y el resto de la década sube y baja con el ciclo. Es la prueba de que las métricas aguantan una pérdida: márgenes negativos, ROIC que «no significa nada» ese año, FCF negativo, CAGR sin extremo positivo, una ventana de FCF elegida por juicio (la spec pide ≥ 7 años para un cíclico). Leer su dato real destapó **cuatro** fallos del motor, cada uno con su corrección y su prueba:

| Hallazgo (dato congelado de Micron) | Efecto | Qué se hace |
|---|---|---|
| El mezzanine de 2018 y 2019 viene en dos partes: 3 M de bonos convertibles (`TemporaryEquityCarryingAmountAttributableToParent`) y 97 / 98 M de interés minoritario rescatable (`RedeemableNoncontrollingInterestEquityPreferredCarryingAmount`); el mapeo solo conocía las tres primeras etiquetas | `bs_liabilities_equity` falla por 97 M y 98 M en 2018 y 2019: **todas** las cifras del balance de esos años salen `✓!` sin que el balance esté mal | Las tres variantes (preferente, ordinaria, otras) del interés minoritario rescatable entran como candidatas de menor rango. En 2019 la etiqueta única pasa la identidad; en 2018 queda el primer tramo y la identidad pasa a `not_checked` (ya es el comportamiento del Plan 1 para un renglón «en varias partes») |
| Desde 2020 el balance de Micron imprime «Property, plant, and equipment», etiquetado con `PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization` (el inmovilizado **con** los activos por arrendamiento financiero dentro) | `ppe_net` falta de 2020 a 2026: sin él no hay capex de crecimiento, y el **FCF de siete ejercicios sale `missing`** | Segundo candidato de `ppe_net`, con la marca J (un poco más ancho que la línea) |
| El «Long-term debt» de Micron es `LongTermDebtAndCapitalLeaseObligations`: **ya contiene** los arrendamientos financieros, que además etiqueta aparte (`FinanceLeaseLiabilityNoncurrent`, 1.109 M en 2023) como dato de una nota. Su «Current debt» (`DebtCurrent`, 278 M) igual: en 2021 y 2022 coincide al céntimo con el arrendamiento corriente (155 y 103) | Las variantes «con arrendamientos» (`net_debt_leases_ebit`, `invested_capital_with_leases`, `ev_with_leases`) **suman los arrendamientos dos veces** | `leases()` devuelve 0 con la marca J y la nota `leases_inside_debt` cuando la deuda a largo plazo del año usa el concepto que ya los incluye (`DEBT_WITH_LEASES`) y la empresa etiqueta alguna línea de arrendamientos. Las variantes valen entonces lo mismo que las cifras de cabecera |
| Con la pérdida de 2023, el ROIC de ese año es `not_meaningful` (la tasa efectiva es 177 / −5.658, fuera de [0, 1]: lo manda la spec). Las **medias** ya dejaban fuera ese año (`mean_meaningful`, con J y los años a la vista), pero **`stability` anulaba toda la serie**: desviación, mínimo y máximo del ROIC salían `input_not_meaningful` | Para un cíclico, justo el rango del ROIC a lo largo del ciclo es lo que se necesita para la categoría Lynch | `stability` deja fuera los años `not_meaningful`, los lista (`years_left_out`), marca J y exige 3 años con significado. Un hueco real (cifra que falta) sigue anulando la serie |

Decisiones fuera de la spec (anotadas en el plan):

1. **El mezzanine en varias partes no se suma**: se mantiene la decisión del Plan 1 (un renglón «en varias partes» deja la identidad en `not_checked`, nunca la hace fallar), y el segundo tramo queda a la vista en `detail.shadowed`. Sumar los tramos exigiría saber cuáles son disjuntos y cuáles se solapan, y el dato de un solo emisor no lo demuestra. Consecuencia: el mezzanine de Micron en 2018 vale 3 M en vez de 100 M; solo afecta a un año histórico (el EV usa el último balance).
2. **La regla de «arrendamientos dentro de la deuda» mira el concepto de la deuda a largo plazo, no el valor**: es la única señal que el emisor da sin ambigüedad. Se aplica también al tramo corriente porque Micron lo demuestra (155 = 155 en 2021, 103 = 103 en 2022), y se anota con J por si otro emisor usara el mismo concepto largo con una deuda corriente distinta. No cubre el caso de un emisor que meta los arrendamientos en un concepto de deuda genérico sin decirlo: eso lo vería el revisor de la nota.
3. **El juicio en los gastos por arrendamiento sigue donde estaba** (la línea de arrendamientos operativos de la decisión del Plan 1 no cambia): aquí solo se evita contar dos veces los **financieros**.
4. **La tabla dorada de Micron cubre 2019–2023**, sin 2024–2026: son cifras que el mercado aún no ha digerido (ingresos de 133.188 M en 2026) y que no aportan ningún caso de código nuevo. Los años recientes se ejercitan igualmente en las pruebas de ventana de FCF.
5. **El beneficio antes de impuestos de Micron no se verifica contra el HTML**: el informe lo imprime en una fila sin rótulo (el texto del renglón está en una celda aparte) y el verificador exige el rótulo. Se comprueba en la prueba como suma de las filas impresas encima (EBIT + ingresos por intereses − gastos por intereses + otros), que es lo que el propio estado de resultados usa.
6. **La cifra de 109 M de principal de arrendamientos financieros de 2023** (y las de 2020–2022) no está en el estado de flujos, sino en la nota de arrendamientos («Cash flows used for financing activities – Finance leases»: 109, 103, 85 para 2023, 2022, 2021; 248 para 2020 se lee en el informe de 2020). Se cita en la prueba con su origen; el verificador no las comprueba porque solo lee los tres estados.

**Files:**
- Create: `tests/golden/MU/` (lo escribe la herramienta de captura), `tests/test_golden_micron.py`
- Modify: `src/valor/data/mapping_us_gaap.toml`, `src/valor/metrics/blocks.py`, `src/valor/metrics/growth.py`, `tests/golden_tables.py` (`MICRON*`, `ROW_LABELS` y las líneas nuevas de `STATEMENT_KIND`), `tests/golden/SOURCES.md` (lo regenera el controlador con el verificador), `tests/test_chart.py`, `tests/test_blocks.py`, `tests/test_growth.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Grid.concept`, `Grid.tagged`, `Grid.opt` (`calc.py`), `calc`, `missing`, `Val`; `trim_history`, `mean_meaningful` (`windows.py`); `load_us_gaap` (`chart.py`); las utilidades de `golden_support.py`; `Cell`, `cells`, `ROW_LABELS` (`golden_tables.py`).
- Produces: `DEBT_WITH_LEASES` (`metrics/blocks.py`); `stability` deja fuera los años `not_meaningful` (misma firma); `MICRON`, `MICRON_EPS`, `MU_CIK` (`golden_tables.py`).

- [ ] **Step 1 (CONTROLLER-ONLY, red en vivo): congelar el dato de Micron**

El implementador **no ejecuta este paso**: no usa la red ni abre `~/.config/valor/config.toml`; si `tests/golden/MU/` no existe, se detiene aquí y devuelve `NEEDS_CONTROLLER`. El controlador, con el User-Agent de la SEC de Josemi, ejecuta:

```bash
.venv/bin/python tools/capture_golden.py MU --as-of 2026-10-21 | tee /tmp/captura-mu.txt
grep -ic "captured micron technology" /tmp/captura-mu.txt
```

Esperado: `1` (la herramienta imprime `captured <nombre que devuelva la SEC>`; el recuento no distingue mayúsculas porque el nombre depende del día de la captura). El controlador comprueba además que el último informe de `tests/golden/MU/submissions.json` es un 10-K (la Tarea 18 espera que Micron no tenga trimestre posterior) y, hecho lo anterior, hace `git add tests/golden/MU` y reanuda al implementador.

- [ ] **Step 2: Escribir las pruebas de las correcciones, que fallan**

En `tests/test_chart.py`, sustituye:

```python
        "us-gaap:TemporaryEquityCarryingAmountAttributableToParent",
        "us-gaap:RedeemableNoncontrollingInterestEquityCarryingAmount"]
```

por:

```python
        "us-gaap:TemporaryEquityCarryingAmountAttributableToParent",
        "us-gaap:RedeemableNoncontrollingInterestEquityCarryingAmount",
        "us-gaap:RedeemableNoncontrollingInterestEquityPreferredCarryingAmount",
        "us-gaap:RedeemableNoncontrollingInterestEquityCommonCarryingAmount",
        "us-gaap:RedeemableNoncontrollingInterestEquityOtherCarryingAmount"]
```

En `tests/test_chart.py`, añade al final:

```python


PPE_WITH_FINANCE_LEASES = ("us-gaap:PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAsset"
                           "AfterAccumulatedDepreciationAndAmortization")


def test_the_ppe_that_holds_the_finance_lease_assets_is_a_second_candidate_and_a_judgement():
    _, mapping = load_us_gaap()
    assert [(c.concept, c.judgement) for c in mapping.for_line("ppe_net")] == [
        ("us-gaap:PropertyPlantAndEquipmentNet", False), (PPE_WITH_FINANCE_LEASES, True)]
```

En `tests/test_blocks.py`, añade al final:

```python


def test_leases_already_inside_the_debt_are_not_added_a_second_time():
    inside = C(70, concept="us-gaap:LongTermDebtAndCapitalLeaseObligations")
    g = grid({"total_equity": [400, 500], "cash": [50, 50], "st_debt": [20, 30],
              "lt_debt": [80, inside], "lease_current": [5, 6], "lease_noncurrent": [15, 14]},
             years=Y)
    got = leases(g, 2023)
    assert got.value == 0 and Flag.JUDGEMENT in got.flags and got.notes == ("leases_inside_debt",)
    assert got.inputs == ("lease_current@2023", "lease_noncurrent@2023")
    # so the variant with leases is the headline one: 500 + (30 + 70) - 50
    assert invested_capital(g, 2023, with_leases=True).value == 550
    assert invested_capital(g, 2023).value == 550
    # the debt concept of THAT year decides: 2022 was tagged the usual way
    assert leases(g, 2022).value == 20 and not leases(g, 2022).flags
    # a filer that tags no lease line has nothing to leave out: no mark, no note
    bare = grid({"lt_debt": [80, inside]}, years=Y)
    nothing = leases(bare, 2023)
    assert nothing.value == 0 and not nothing.flags and "leases_inside_debt" not in nothing.notes
```

En `tests/test_growth.py`, sustituye:

```python
from valor.model import Status
```

por:

```python
from valor.model import Flag, Status
```

En `tests/test_growth.py`, sustituye:

```python
def test_the_shares_trend_is_the_growth_of_the_diluted_weighted_shares():
```

por:

```python
def test_a_year_that_means_nothing_is_left_out_of_the_stability_and_listed():
    series = vals([10, 20, 30, 40])
    series[1] = (2021, missing("roic@2021", "denominator<=0:pretax_profit", Status.NOT_MEANINGFUL))
    out = stability("roic", series)
    assert q(out["stdev"], 4) == D("15.2753")  # 10, 30, 40: mean 26.67, sqrt(466.67 / 2)
    assert (out["min"].value, out["max"].value) == (10, 40)
    for part in out.values():
        assert part.detail == {"years_used": [2020, 2022, 2023], "years_left_out": [2021]}
        assert Flag.JUDGEMENT in part.flags and part.notes == ("left_out:2021",)
    # nothing left out: no mark, an empty list
    clean = stability("roic", vals([10, 20, 30]))
    assert clean["min"].detail["years_left_out"] == [] and not clean["min"].flags
    # two meaningful years are too few, and the reason says which kind
    thin = vals([10, 20, 30, 40])
    thin[0] = (2020, missing("roic@2020", "denominator<=0:pretax_profit", Status.NOT_MEANINGFUL))
    thin[3] = (2023, missing("roic@2023", "denominator<=0:pretax_profit", Status.NOT_MEANINGFUL))
    assert stability("roic", thin)["stdev"].reason == "insufficient_history:needs_3_meaningful_values"


def test_the_shares_trend_is_the_growth_of_the_diluted_weighted_shares():
```

- [ ] **Step 3: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_chart.py tests/test_blocks.py tests/test_growth.py -q
```

Esperado: `4 failed`

- [ ] **Step 4: Implementar las correcciones**

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
candidates = [{ concept = "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests" }, { concept = "TemporaryEquityCarryingAmountAttributableToParent" }, { concept = "RedeemableNoncontrollingInterestEquityCarryingAmount" }]
```

por:

```toml
# The redeemable noncontrolling interest by class comes last (Micron 2018-2019 reports it beside the
# convertible notes): only the first part is modelled, the identity then says "not checked".
candidates = [{ concept = "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests" }, { concept = "TemporaryEquityCarryingAmountAttributableToParent" }, { concept = "RedeemableNoncontrollingInterestEquityCarryingAmount" },
              { concept = "RedeemableNoncontrollingInterestEquityPreferredCarryingAmount" }, { concept = "RedeemableNoncontrollingInterestEquityCommonCarryingAmount" },
              { concept = "RedeemableNoncontrollingInterestEquityOtherCarryingAmount" }]
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
[line.ppe_net]
candidates = [{ concept = "PropertyPlantAndEquipmentNet" }]
```

por:

```toml
[line.ppe_net]
# Micron's caption "Property, plant, and equipment" from 2020 is tagged with the finance lease
# right-of-use assets inside: slightly wider than the line, so a judgement (J).
candidates = [{ concept = "PropertyPlantAndEquipmentNet" },
              { concept = "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization", judgement = true }]
```

En `src/valor/metrics/blocks.py`, sustituye:

```python
from dataclasses import replace

from valor.calc import Grid, Val, calc, missing
```

por:

```python
from dataclasses import replace
from decimal import Decimal

from valor.calc import Grid, Val, calc, missing
```

En `src/valor/metrics/blocks.py`, sustituye:

```python
def _judged(part: Val) -> Val:
```

por:

```python
# Debt concepts that already contain the finance leases (see ``leases``).
DEBT_WITH_LEASES = frozenset({"us-gaap:LongTermDebtAndCapitalLeaseObligations"})


def _judged(part: Val) -> Val:
```

En `src/valor/metrics/blocks.py`, sustituye:

```python
def leases(g: Grid, y: int) -> Val:
    return calc(f"leases@{y}", lambda cur, non: cur + non, g.opt("lease_current", y),
                g.opt("lease_noncurrent", y))
```

por:

```python
def leases(g: Grid, y: int) -> Val:
    """The finance leases that are NOT already inside the financial debt. Micron's long-term debt
    is tagged "and capital lease obligations" (its current debt matches its current lease to the
    dollar): the lease lines are a disclosure of a part of the debt, and adding them on top would
    count them twice. Judgement (J): the filer says so only through the concept."""
    current, noncurrent = g.opt("lease_current", y), g.opt("lease_noncurrent", y)
    if g.concept("lt_debt", y) in DEBT_WITH_LEASES and (
            g.tagged("lease_current", y) or g.tagged("lease_noncurrent", y)):
        return calc(f"leases@{y}", lambda cur, non: Decimal(0), current, noncurrent,
                    flags=[Flag.JUDGEMENT], notes=["leases_inside_debt"])
    return calc(f"leases@{y}", lambda cur, non: cur + non, current, noncurrent)
```

En `src/valor/metrics/growth.py`, sustituye:

```python
from valor.model import INSUFFICIENT_HISTORY
```

por:

```python
from valor.model import INSUFFICIENT_HISTORY, Flag, Status
```

En `src/valor/metrics/growth.py`, sustituye:

```python
    """Sample standard deviation, minimum and maximum of a yearly series (at least 3 values)."""
    used = trim_history(pairs)
    if len(used) < MIN_VALUES:
        gap = missing(name, f"{INSUFFICIENT_HISTORY}:needs_{MIN_VALUES}_values")
        return {"stdev": gap, "min": gap, "max": gap}
    detail = {"years_used": [y for y, _ in used]}
```

por:

```python
    """Sample standard deviation, minimum and maximum of a yearly series (at least 3 values).

    A year that is ``not_meaningful`` (a ROIC in a loss year) is left out, listed in
    ``years_left_out`` and the figures get J, like the means of ``windows.mean_meaningful``; a
    real gap (a figure that is missing) still voids them."""
    used = trim_history(pairs)
    left_out = [y for y, v in used if v.status == Status.NOT_MEANINGFUL]
    used = [(y, v) for y, v in used if v.status != Status.NOT_MEANINGFUL]
    if len(used) < MIN_VALUES:
        kind = "meaningful_" if left_out else ""
        gap = missing(name, f"{INSUFFICIENT_HISTORY}:needs_{MIN_VALUES}_{kind}values")
        return {"stdev": gap, "min": gap, "max": gap}
    detail = {"years_used": [y for y, _ in used], "years_left_out": left_out}
    flags = [Flag.JUDGEMENT] if left_out else ()
    notes = [f"left_out:{y}" for y in left_out]
```

En `src/valor/metrics/growth.py`, sustituye:

```python
        "stdev": replace(calc(f"{name}_stdev", stdev, *vals), detail=detail),
        "min": replace(calc(f"{name}_min", lambda *values: min(values), *vals), detail=detail),
        "max": replace(calc(f"{name}_max", lambda *values: max(values), *vals), detail=detail),
```

por:

```python
        "stdev": replace(calc(f"{name}_stdev", stdev, *vals, flags=flags, notes=notes),
                         detail=detail),
        "min": replace(calc(f"{name}_min", lambda *values: min(values), *vals, flags=flags,
                            notes=notes), detail=detail),
        "max": replace(calc(f"{name}_max", lambda *values: max(values), *vals, flags=flags,
                            notes=notes), detail=detail),
```

- [ ] **Step 5: Ver pasar las pruebas de las correcciones**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_chart.py tests/test_blocks.py tests/test_growth.py -q
```

Esperado: ningún fallo en los tres ficheros (las cifras de «passed» de un subconjunto no se fijan: la cifra comprobable es la de la suite entera, en el paso 9).

- [ ] **Step 6: La tabla dorada de Micron**

Las cifras de `MICRON*` son **provisionales**: no se pueden saber antes de la captura. Las comprueba el controlador cifra a cifra contra el informe en el paso 7 y, si alguna cambia, ajusta la celda y los valores calculados a mano de `tests/test_golden_micron.py` que dependan de ella (`fcf_by_hand(2023) == -6226`, `fcf_by_hand(2021) == 9318`, `net_debt == -2425`, la suma `MICRON_BELOW_EBIT`).

En `tests/golden_tables.py`, sustituye:

```python
AAPL_CIK, KO_CIK, WMT_CIK = "320193", "21344", "104169"
```

por:

```python
# USD millions, fiscal years ended around 1 September (fiscal 2023 = the year to 31-08-2023).
# Micron Technology Form 10-K: a memory-chip cycle, with a loss in fiscal 2023. The income tax
# is printed in parentheses (a provision); "Current debt" and "Long-term debt" already hold the
# finance leases; the pre-tax profit has no printed label (its row is checked in the test).
MICRON = {
    "revenue": {2023: "15540", 2022: "30758", 2021: "27705", 2020: "21435", 2019: "23406"},
    "cost_of_sales": {2023: "16956", 2022: "16860", 2021: "17282", 2020: "14883", 2019: "12704"},
    "gross_profit": {2023: "-1416", 2022: "13898", 2021: "10423", 2020: "6552", 2019: "10702"},
    "ebit": {2023: "-5745", 2022: "9702", 2021: "6283", 2020: "3003", 2019: "7376"},
    "income_tax": {2023: "177", 2022: "888", 2021: "394"},
    "net_profit": {2023: "-5833", 2022: "8687", 2021: "5861", 2020: "2710", 2019: "6358"},
    "net_profit_attrib": {2021: "5861", 2020: "2687", 2019: "6313"},
    "total_assets": {2023: "64254", 2022: "66283", 2021: "58849", 2020: "53678", 2019: "48887"},
    "total_current_assets": {2023: "21244", 2022: "21781", 2021: "19907", 2020: "17965",
                             2019: "16503"},
    "total_current_liabilities": {2023: "4765", 2022: "7539", 2021: "6424", 2020: "6635",
                                  2019: "6390"},
    "cash": {2023: "8577", 2022: "8262", 2021: "7763", 2020: "7624", 2019: "7152"},
    "marketable_current": {2023: "1017", 2022: "1069", 2021: "870", 2020: "518", 2019: "803"},
    "ppe_net": {2023: "37928", 2022: "38549", 2021: "33213", 2020: "31031", 2019: "28240"},
    "st_debt": {2023: "278", 2022: "103", 2021: "155", 2020: "270", 2019: "1310"},
    "lt_debt": {2023: "13052", 2022: "6803", 2021: "6621", 2020: "6373", 2019: "4541"},
    "equity_attrib": {2023: "44120", 2022: "49907", 2021: "43933", 2020: "38996", 2019: "35881"},
    "cfo": {2023: "1559", 2022: "15181", 2021: "12468", 2020: "8306", 2019: "13189"},
    "capex_ppe": {2023: "-7676", 2022: "-12067", 2021: "-10030", 2020: "-8223", 2019: "-9780"},
    "da_total": {2023: "7756", 2022: "7116", 2021: "6214", 2020: "5650", 2019: "5424"},
    "sbc": {2023: "596", 2022: "514", 2021: "378", 2020: "328", 2019: "243"},
}
MICRON_EPS = {2023: "-5.34", 2022: "7.75", 2021: "5.14", 2020: "2.37", 2019: "5.51"}
# Printed in the notes, not in the three statements (the verifier does not read them): the
# "Cash flows used for financing activities - Finance leases" of the lease note (2020: its own 10-K).
MICRON_LEASE_PRINCIPAL = {2023: 109, 2022: 103, 2021: 85, 2020: 248}
# The rows printed under the operating income in the income statement (USD millions), for 2021-2023:
# interest income, interest expense, other non-operating income (expense); the pre-tax profit
# (-5,658; 9,571; 6,218) is the unlabelled row below them.
MICRON_BELOW_EBIT = {
    2023: (468, -388, 7, -5658), 2022: (96, -189, -38, 9571), 2021: (37, -183, 81, 6218)}
# "Depreciation expense was $7.67 billion, $7.03 billion, and $6.13 billion for 2023, 2022, and
# 2021" (5.57 for 2020), in the property, plant and equipment note: the floor of the maintenance capex.
MICRON_DEPRECIATION = {2023: 7670, 2022: 7030, 2021: 6130, 2020: 5570}

AAPL_CIK, KO_CIK, WMT_CIK, MU_CIK = "320193", "21344", "104169", "723125"
```

En `tests/golden_tables.py`, sustituye:

```python
    ("WMT", "eps_diluted_as_printed"):
        r"^diluted net income per common share attributable to walmart$",
}
```

por:

```python
    ("WMT", "eps_diluted_as_printed"):
        r"^diluted net income per common share attributable to walmart$",
    ("MU", "revenue"): r"^revenue$",
    ("MU", "cost_of_sales"): r"^cost of goods sold$",
    ("MU", "ebit"): r"^operating income( \(loss\))?$",
    ("MU", "income_tax"): r"^income tax \(provision\) benefit$",
    ("MU", "net_profit"): r"^net income( \(loss\))?$",
    ("MU", "net_profit_attrib"): r"^net income attributable to micron$",
    ("MU", "total_current_assets"): r"^total current assets$",
    ("MU", "total_current_liabilities"): r"^total current liabilities$",
    ("MU", "cash"): r"^cash and equivalents$",
    ("MU", "marketable_current"): r"^short-term investments$",
    ("MU", "ppe_net"): r"^property, plant, and equipment(, net)?$",
    ("MU", "st_debt"): r"^current debt$",
    ("MU", "lt_debt"): r"^long-term debt$",
    ("MU", "equity_attrib"): r"^total (micron shareholders.? )?equity$",
    ("MU", "cfo"): r"^net cash provided by operating activities$",
    ("MU", "capex_ppe"): r"^expenditures for property, plant, and equipment$",
    ("MU", "da_total"): r"^depreciation expense and amortization of intangible assets$",
    ("MU", "sbc"): r"^stock-based compensation$",
}
```

En `tests/golden_tables.py`, sustituye:

```python
    for line, by_year in (("eps_diluted", WALMART_EPS), ("eps_diluted_as_printed", WALMART_EPS_PRINTED)):
        for year, value in by_year.items():
            yield Cell("WMT", WMT_CIK, line, year, value, True)
```

por:

```python
    for line, by_year in (("eps_diluted", WALMART_EPS), ("eps_diluted_as_printed", WALMART_EPS_PRINTED)):
        for year, value in by_year.items():
            yield Cell("WMT", WMT_CIK, line, year, value, True)
    for line, by_year in MICRON.items():
        for year, value in by_year.items():
            yield Cell("MU", MU_CIK, line, year, value, False)
    for year, value in MICRON_EPS.items():
        yield Cell("MU", MU_CIK, "eps_diluted", year, value, True)
```

En `tests/golden_tables.py`, sustituye:

```python
STATEMENT_HEADINGS = {
```

por:

```python
STATEMENT_KIND.update({  # Micron (task 17): the lines the earlier tables did not bring
    "income_tax": "income", "sbc": "cash",
    "total_current_assets": "balance", "total_current_liabilities": "balance",
    "cash": "balance", "marketable_current": "balance", "ppe_net": "balance",
    "st_debt": "balance",
})
STATEMENT_HEADINGS = {
```

- [ ] **Step 7 (CONTROLLER-ONLY, red en vivo): releer cada cifra en el informe de origen**

El implementador **no ejecuta este paso**: se detiene aquí y devuelve `NEEDS_CONTROLLER`. El controlador, con el User-Agent de la SEC de Josemi:

```bash
.venv/bin/python tools/verify_golden_sources.py
grep -c "NOT FOUND" tests/golden/SOURCES.md
```

Esperado: `0 not found` y `0`. Si una celda de Micron sale `NOT FOUND`, el controlador relee el 10-K a mano, corrige la cifra (o la etiqueta de fila de `ROW_LABELS`) en `tests/golden_tables.py`, nunca el motor, y repite; después hace `git add tests/golden/SOURCES.md` y reanuda al implementador.

- [ ] **Step 8: La prueba dorada de Micron**

Fichero `tests/test_golden_micron.py`:

```python
"""Golden tests on Micron (frozen SEC data, tools/capture_golden.py MU): the cyclical.

Memory-chip revenue halves in fiscal 2023 and the year closes with a loss, so margins, returns,
free cash flow and growth all take their negative and not-meaningful branches. The expected
figures (tests/golden_tables.py) are the 10-K's, re-read in the filing by
tools/verify_golden_sources.py; every metric below is recomputed by hand from them.
"""

from decimal import Decimal

from golden_support import (
    assert_table,
    fetch_and_read,
    gaps_of,
    golden_cache,
    run_offline,
    stored_facts,
)
from golden_tables import (
    MICRON,
    MICRON_BELOW_EBIT,
    MICRON_DEPRECIATION,
    MICRON_EPS,
    MICRON_LEASE_PRINCIPAL,
)

CIK = "sec:0000723125"
M = 10**6
D = Decimal
EPSILON = D("1e-12")


def read(capsys, tmp_path):
    return fetch_and_read(capsys, tmp_path, golden_cache("MU"), "MU")


def t(line: str, year: int) -> Decimal:
    return D(MICRON[line][year])


def attributable(year: int) -> Decimal:
    """Net income attributable to Micron: printed for 2019-2021 (in 2019 and 2020 it is below the
    total, because of the minority interest in the IMFT joint venture); from 2022 there is none and
    the printed total is the figure."""
    return D(MICRON["net_profit_attrib"].get(year, MICRON["net_profit"][year]))


def metrics(capsys, tmp_path):
    return run_offline(capsys, tmp_path, "metrics", "MU", "--years", "8", "--fcf-window", "7",
                       "--lynch", "cyclical")


def cell(out, block, name, year):
    return out["series"][block][name][str(year)]


def num(out, block, name, year) -> Decimal:
    return D(cell(out, block, name, year)["value"])


def assert_near(got: Decimal, want: Decimal) -> None:
    assert abs(got - want) < EPSILON, (got, want)


def test_micron_five_years_match_the_filings(capsys, tmp_path):
    report, _, lines = read(capsys, tmp_path)
    assert_table(lines, MICRON)
    assert_table(lines, {"eps_diluted": MICRON_EPS}, millions=False)
    assert report["currency"] == "USD" and report["share_count_check"] == "ok"
    gaps = gaps_of(capsys, tmp_path, "MU")
    assert [r for r in gaps["unavailable_or_disputed"] if r["status"] == "conflict"] == []
    # the pre-tax profit row has no printed label: it is the sum of the rows above it
    for year, (interest_income, interest_expense, other, pretax) in MICRON_BELOW_EBIT.items():
        assert t("ebit", year) + interest_income + interest_expense + other == pretax
        facts = {f.line_item: f for f in stored_facts(tmp_path, CIK) if f.fiscal_year == year}
        assert facts["pretax_profit"].value == pretax * M


def test_the_redeemable_noncontrolling_interest_keeps_the_balance_from_failing(capsys, tmp_path):
    read(capsys, tmp_path)
    gaps = gaps_of(capsys, tmp_path, "MU")
    assert gaps["official_inconsistent"] == []
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    # 2019: one tagged part (98) and the identity holds; the zero of the parent is an older filing
    assert facts[("temporary_equity", 2019)].value == 98 * M
    assert 2019 in gaps["identities_passed"]["bs_liabilities_equity"]
    # 2018: 3 of convertible notes and 97 of redeemable interest, only the first is modelled, the
    # identity cannot be decided ("not checked") and the second part is on the figure
    te = facts[("temporary_equity", 2018)]
    assert te.value == 3 * M and te.detail["shadowed"][0]["value"] == str(97 * M)
    outcomes = {(r["identity"], r["fiscal_year"]): r["outcome"]
                for r in gaps["identities_not_checked_or_failed"]}
    assert outcomes[("bs_liabilities_equity", 2018)] == "not_checked"
    liabilities, equity = facts[("total_liabilities", 2018)], facts[("total_equity", 2018)]
    assert liabilities.value + equity.value + (3 + 97) * M == facts[
        ("total_liabilities_and_equity", 2018)].value  # by hand: the sheet does balance
    assert all(f.status.value == "official" for (line, y), f in facts.items()
               if y in (2018, 2019) and f.value is not None)


def test_the_loss_year_margins_and_returns_by_hand(capsys, tmp_path):
    read(capsys, tmp_path)
    out = metrics(capsys, tmp_path)
    revenue = t("revenue", 2023)
    assert_near(num(out, "returns", "gross_margin", 2023), t("gross_profit", 2023) / revenue)
    assert_near(num(out, "returns", "ebit_margin", 2023), t("ebit", 2023) / revenue)
    assert_near(num(out, "returns", "net_margin", 2023), t("net_profit", 2023) / revenue)
    assert_near(num(out, "growth", "revenue_yoy", 2023),
                (revenue - t("revenue", 2022)) / t("revenue", 2022))
    assert_near(num(out, "returns", "roe", 2023),
                attributable(2023) / ((t("equity_attrib", 2022) + t("equity_attrib", 2023)) / 2))
    # 2020 tells the line apart: attributable 2,687 against a total of 2,710 (the ROE is of the
    # shareholders of Micron, not of the minority interest as well)
    assert attributable(2020) != t("net_profit", 2020)
    assert_near(num(out, "returns", "roe", 2020),
                attributable(2020) / ((t("equity_attrib", 2019) + t("equity_attrib", 2020)) / 2))
    assert "net_profit_attrib@2020" in cell(out, "returns", "roe", 2020)["inputs"]
    capital = {y: t("total_assets", y) - t("total_current_liabilities", y) for y in (2022, 2023)}
    assert_near(num(out, "returns", "roce", 2023),
                t("ebit", 2023) / ((capital[2022] + capital[2023]) / 2))
    # a tax of 177 on a loss of 5,658 is a rate outside [0, 1]: the tax rate and the ROIC mean nothing
    for name in ("tax_rate", "roic", "roic_with_leases"):
        got = cell(out, "returns", name, 2023)
        assert got["value"] is None and got["status"] == "not_meaningful" and got["mark"] == "—"
    assert cell(out, "returns", "roic", 2023)["reason"].startswith(
        "input_not_meaningful:tax_rate@2023")
    assert cell(out, "cash", "cash_conversion", 2023)["status"] == "not_meaningful"
    assert cell(out, "solidity", "net_debt_ebit", 2023)["reason"] == "denominator<=0:ebit"
    assert cell(out, "growth", "eps_diluted_cagr3", 2023)["reason"] == "cagr_end_not_positive"
    assert cell(out, "growth", "fcf_cagr3", 2023)["reason"] == "cagr_start_not_positive"
    assert cell(out, "growth", "revenue_cagr10", 2023)["reason"].startswith("insufficient_history")


def invested(year: int) -> Decimal:
    """Equity + financial debt + temporary equity (none) - cash - short-term investments."""
    return (t("equity_attrib", year) + t("st_debt", year) + t("lt_debt", year)
            - t("cash", year) - t("marketable_current", year))


def test_the_roic_of_a_normal_year_and_the_net_debt_by_hand(capsys, tmp_path):
    read(capsys, tmp_path)
    out = metrics(capsys, tmp_path)
    tax = t("income_tax", 2022) / D(MICRON_BELOW_EBIT[2022][3])
    nopat = t("ebit", 2022) * (1 - tax)
    assert_near(num(out, "returns", "tax_rate", 2022), tax)
    assert_near(num(out, "returns", "roic", 2022), nopat / ((invested(2021) + invested(2022)) / 2))
    # the pre-tax profit is a judgement; an R, G, S or N of an input may follow (a metric carries them all)
    assert cell(out, "returns", "roic", 2022)["mark"].startswith("✓J")
    net_debt = (t("st_debt", 2022) + t("lt_debt", 2022) - t("cash", 2022)
                - t("marketable_current", 2022))
    assert net_debt == -2425
    assert_near(num(out, "solidity", "net_debt_ebit", 2022), net_debt / t("ebit", 2022))


def test_micron_leases_are_inside_its_debt_and_the_variants_do_not_count_them_twice(
        capsys, tmp_path):
    read(capsys, tmp_path)
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    assert facts[("lt_debt", 2023)].concept == "us-gaap:LongTermDebtAndCapitalLeaseObligations"
    assert facts[("lease_noncurrent", 2023)].value == 1109 * M  # tagged too, as a disclosure
    # the current debt IS the current lease in 2021 and 2022
    assert facts[("st_debt", 2021)].value == facts[("lease_current", 2021)].value == 155 * M
    out = metrics(capsys, tmp_path)
    for year in (2021, 2022, 2023):
        got = cell(out, "solidity", "leases", year)
        assert got["value"] == "0" and got["mark"].startswith("✓J") and "leases_inside_debt" in got["notes"]
    assert_near(num(out, "solidity", "net_debt_leases_ebit", 2022),
                num(out, "solidity", "net_debt_ebit", 2022))
    assert_near(num(out, "returns", "roic_with_leases", 2022), num(out, "returns", "roic", 2022))


def fcf_by_hand(year: int) -> Decimal:
    """Cash from operations - lease principal - maintenance capex. The growth capex is the average
    net-PP&E-to-revenue ratio times the increase in revenue (0 when it falls); the maintenance capex
    is the capex less the growth, but never below half the depreciation of the PP&E (the floor)."""
    capex = -t("capex_ppe", year)
    rise = max(t("revenue", year) - t("revenue", year - 1), D(0))
    ratio = (t("ppe_net", year - 1) / t("revenue", year - 1)
             + t("ppe_net", year) / t("revenue", year)) / 2
    maintenance = min(capex, max(capex - ratio * rise, D("0.5") * MICRON_DEPRECIATION[year]))
    return t("cfo", year) - MICRON_LEASE_PRINCIPAL[year] - maintenance


def test_the_free_cash_flow_of_the_cycle_by_hand_and_the_ppe_judgement(capsys, tmp_path):
    read(capsys, tmp_path)
    out = metrics(capsys, tmp_path)
    for year in (2021, 2022, 2023):
        assert_near(num(out, "cash", "fcf", year) / M, fcf_by_hand(year))
    assert fcf_by_hand(2023) == -6226  # 1,559 - 109 - 7,676: revenue fell, so no growth capex
    # 2021 is the year the floor binds: the growth capex (8,297) would leave 1,733 of maintenance,
    # below half of the 6,130 depreciation (3,065), so 12,468 - 85 - 3,065
    assert fcf_by_hand(2021) == 9318
    assert num(out, "cash", "maintenance_capex", 2021) == 3065 * M
    # 2020: revenue fell, no growth capex, all of the capex is maintenance
    assert num(out, "cash", "fcf", 2020) == (8306 - 248 - 8223) * M
    mark = cell(out, "cash", "fcf", 2023)["mark"]
    assert "E" in mark and "J" in mark  # an estimate, on a PP&E concept that holds finance leases
    simple = cell(out, "cash", "fcf_simple", 2023)["mark"]
    assert simple.startswith("✓") and "E" not in simple and "J" not in simple  # nothing estimated


def test_the_stability_of_the_roic_leaves_the_loss_year_out_like_the_averages_do(capsys, tmp_path):
    read(capsys, tmp_path)
    out = metrics(capsys, tmp_path)
    years = [2019, 2020, 2021, 2022, 2024, 2025, 2026]
    roic = [num(out, "returns", "roic", y) for y in years]
    spread = out["stability"]["roic"]
    assert D(spread["min"]["value"]) == min(roic) and D(spread["max"]["value"]) == max(roic)
    for part in spread.values():
        assert part["detail"]["years_used"] == years and part["detail"]["years_left_out"] == [2023]
        assert "J" in part["mark"] and "left_out:2023" in part["notes"]
    mean = out["averages"]["roic"]["full"]
    assert mean["detail"]["years_left_out"] == [2023]
    assert_near(D(mean["value"]), sum(roic, D(0)) / len(roic))
    # the EBIT margin has a value in the loss year (it is negative, and means something)
    margin = out["stability"]["ebit_margin"]["min"]
    assert margin["detail"]["years_left_out"] == []
    assert D(margin["value"]) == t("ebit", 2023) / t("revenue", 2023)
    assert out["counts"]["falling_revenue_years"]["value"] == "3"  # 2019, 2020 and 2023
    assert out["counts"]["falling_eps_years"]["value"] == "3"


def test_a_window_chosen_by_judgement_for_the_cyclical_is_the_mean_of_its_years(capsys, tmp_path):
    read(capsys, tmp_path)
    out = metrics(capsys, tmp_path)
    fcf = {y: num(out, "cash", "fcf", y) for y in range(2019, 2027)}
    window = out["normalised_fcf"]["fcf"]["judgement"]
    assert window["detail"]["years_used"] == list(range(2020, 2027))
    assert_near(D(window["value"]) / M, sum((fcf[y] for y in range(2020, 2027)), D(0)) / M / 7)
    assert "J" in window["mark"] and out["normalised_fcf"]["judgement"] == {
        "window": 7, "lynch": "cyclical"}
    # beside it, always: the last five years and the whole period, with the years they use
    assert out["normalised_fcf"]["fcf"]["last5"]["detail"]["years_used"] == list(range(2022, 2027))
    assert out["normalised_fcf"]["fcf"]["full"]["detail"]["years_used"] == list(range(2019, 2027))
```

- [ ] **Step 9: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1630 passed` y `All checks passed!`.

- [ ] **Step 10: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 17
file = "src/valor/metrics/blocks.py"
old = 'if g.concept("lt_debt", y) in DEBT_WITH_LEASES and ('
new = 'if False and ('
tests = ["tests/test_blocks.py", "tests/test_golden_micron.py"]
note = "leases inside the debt are added a second time"

[[mutation]]
task = 17
file = "src/valor/metrics/blocks.py"
old = 'g.tagged("lease_current", y) or g.tagged("lease_noncurrent", y)'
new = 'True'
tests = ["tests/test_blocks.py"]
note = "a filer without lease lines gets a judgement mark it did not earn"

[[mutation]]
task = 17
file = "src/valor/metrics/growth.py"
old = 'used = [(y, v) for y, v in used if v.status != Status.NOT_MEANINGFUL]'
new = 'pass'
tests = ["tests/test_growth.py", "tests/test_golden_micron.py"]
note = "a loss year voids the whole stability of the ROIC again"

[[mutation]]
task = 17
file = "src/valor/metrics/growth.py"
old = 'flags = [Flag.JUDGEMENT] if left_out else ()'
new = 'flags = ()'
tests = ["tests/test_growth.py", "tests/test_golden_micron.py"]
note = "the stability that leaves a year out carries no judgement mark"

[[mutation]]
task = 17
file = "src/valor/data/mapping_us_gaap.toml"
old = '{ concept = "RedeemableNoncontrollingInterestEquityPreferredCarryingAmount" }, '
new = ''
tests = ["tests/test_chart.py", "tests/test_golden_micron.py"]
note = "the redeemable interest by class is no longer a candidate: the balance of 2019 fails"

[[mutation]]
task = 17
file = "src/valor/data/mapping_us_gaap.toml"
old = 'AfterAccumulatedDepreciationAndAmortization", judgement = true }'
new = 'AfterAccumulatedDepreciationAndAmortization" }'
tests = ["tests/test_chart.py", "tests/test_golden_micron.py"]
note = "the PP&E that holds finance lease assets loses its judgement mark"
```

Esta tarea reescribe la función `leases` de `blocks.py`, que es donde anclaba la fila de la Tarea 7 («the non-current lease liability is dropped»). En `tools/mutations.toml`, sustituye:

```toml
old = 'return calc(f"leases@{y}", lambda cur, non: cur + non, g.opt("lease_current", y),'
new = 'return calc(f"leases@{y}", lambda cur, non: cur, g.opt("lease_current", y),'
```

por:

```toml
old = 'return calc(f"leases@{y}", lambda cur, non: cur + non, current, noncurrent)'
new = 'return calc(f"leases@{y}", lambda cur, non: cur, current, noncurrent)'
```

(Sin este paso `tools/mutate.py` daría `BROKEN` en la ejecución final de la Tarea 20, porque el texto antiguo ya no existe en `blocks.py`; el texto nuevo aparece una sola vez, porque la otra rama de la función lleva `Decimal(0)`.)

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 17
.venv/bin/python tools/mutate.py --task 7
```

Esperado: `KILLED   task 17: leases inside the debt are added a second time` y ninguna línea que empiece por SURVIVED, BROKEN ni BASELINE_FAILED; la segunda orden, las once filas de la Tarea 7 `KILLED`, salida 0.

- [ ] **Step 11: Commit**

Ejecuta:

```bash
git add src/valor/data/mapping_us_gaap.toml src/valor/metrics/blocks.py src/valor/metrics/growth.py tests/golden tests/golden_tables.py tests/test_golden_micron.py tests/test_chart.py tests/test_blocks.py tests/test_growth.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: Micron as the cyclical golden company, leases inside debt, stability with a loss year"
```

---

### Task 18: `valor latest` sobre informes trimestrales reales (Apple, Walmart, Coca-Cola, Micron)

La Tarea 12 probó `latest` con datos sintéticos. Aquí se prueba con los 10-Q congelados de tres empresas y con el caso de Micron (el último informe es anual: no hay trimestre). Dos fallos del Plan 1 que sólo salen con dato real:

| Hallazgo (dato congelado) | Efecto | Qué se hace |
|---|---|---|
| `derive` rehace las cifras derivadas sin la ficha del periodo (`detail.months`, `cumulative`, `form`, `filing_fp`, `filed`) | Walmart no etiqueta el beneficio bruto; el derivado del trimestre y del acumulado del 10-Q no lleva `months`. `valor latest WMT` revienta con `KeyError: 'months'`; la cifra rechazada (`_refused`) tendría el mismo defecto | Una cifra derivada de un periodo intermedio hereda la ficha de periodo de la cifra de la que sale (`_period_detail`). Las anuales no cambian |
| `latest` pasa las identidades del 10-Q sobre las cifras ya derivadas | Para Walmart `is_gross_profit` sale `pass` con un beneficio bruto que es `ingresos - coste` por construcción; para Coca-Cola, `bs_liabilities_equity` sale `pass` con un pasivo total que es `total pasivo y patrimonio - patrimonio`. Una tautología cuenta como comprobación: lo contrario de la regla «una cifra derivada nunca cuenta como identidad superada» que la tubería anual ya cumple (deriva **después** de comprobar) | `check_period` deja fuera las cifras derivadas antes de comprobar. La identidad queda `not_checked` y el motivo se ve |

Las cifras que se esperan salen de las columnas impresas de cada 10-Q (y del 10-K del que cuelga el último año), nunca del motor. El verificador de fuentes se extiende a los 10-Q: cada celda de `INTERIM` se busca en el informe trimestral de su periodo, en la columna que le toca, y `tests/golden/SOURCES.md` la recoge.

Decisiones fuera de la spec (anotadas en el plan):

1. **La tabla dorada del último periodo cubre Apple (3.er trimestre, nueve meses), Walmart (2.º trimestre, seis meses; su ejercicio acaba en enero, así que el motor lo llama 2027) y Coca-Cola (1.er trimestre: no hay acumulado)**. Micron no tiene 10-Q posterior a su último 10-K y se prueba como tal. Un trimestre derivado como acumulado menos acumulado anterior exige además el informe anterior de la misma empresa (Apple 2.º trimestre, Walmart 1.er trimestre): sólo se congelan las filas de flujo de caja que hacen falta.
2. **La clave de una celda trimestral es `línea@fin-de-periodo/columna`** (por ejemplo `revenue@2026-06-27/9M`) y su «año» es el del cierre del periodo: así la fila de `SOURCES.md` es única y legible, y el parser de la Tarea 2 (año numérico en la tercera columna) sigue sirviendo.
3. **Una cifra derivada queda fuera de las identidades del periodo intermedio**, sin sustituirla por la etiquetada ni intentar «reconstruir» el balance: la identidad pasa a `not_checked`, igual que el Plan 1 hace con un renglón «en varias partes».
4. **No se prueba aquí el precio**: la cotización no está congelada para estas empresas (`quote: null` en los ratios de mercado, con su motivo). La Tarea 12 ya prueba los ratios con precio sobre datos sintéticos.
5. **Los totales a mano van como literales**, además de la cuenta con la tabla: si el literal y la cuenta discrepan, falla la prueba de los propios datos antes que la del motor.
6. **La procedencia de un 10-Q se comprueba contra las filas del `companyfacts` congelado, no contra las `submissions` congeladas**: `trim_submissions` guarda solo informes anuales (`fixtures.py`, `ANNUAL_FORMS`), así que ninguna fila `10-Q ...` de `SOURCES.md` estaría nunca en ellas, mientras que el `companyfacts` conserva las filas de los 10-Q (`accn`, `end`, `form`). La columna de `SOURCES.md` lleva el prefijo `10-Q ` **solo** en las filas trimestrales; las anuales conservan el formato `accesión (fecha)` que leen `tests/test_golden_sources.py` y `tests/test_verify_golden_sources.py`. Los títulos de los 10-Q (`CONDENSED CONSOLIDATED STATEMENTS OF OPERATIONS (Unaudited)`) los acepta `STATEMENT_HEADINGS`, que la Tarea 16 hace insensible a mayúsculas y sin anclas.

**Files:**
- Create: `tests/test_golden_tables.py`, `tests/test_golden_latest.py`
- Modify: `src/valor/derive.py`, `src/valor/latest.py`, `tests/golden_tables.py`, `tools/verify_golden_sources.py`, `tests/golden/SOURCES.md` (lo regenera el controlador con el verificador), `tests/test_golden_sources.py`, `tests/test_verify_golden_sources.py`, `tests/test_derive.py`, `tests/test_latest.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Filing`, `Submissions` (`sec/client.py`); `derive`, `Fact`, `Flag`; `check_period`, `latest` (`latest.py`); `find_statement_row` (`fixtures.py`); las utilidades de `golden_support.py`; `valor latest` (Tarea 12).
- Produces: `_period_detail` (`derive.py`); `Cell(..., period_end=, column=, tag=)` y `Cell.candidates(sub)` (`golden_tables.py`); `INTERIM`, `APPLE_FY2025`, `KO_FY2025`, `WALMART_FY2026` (`golden_tables.py`).

- [ ] **Step 1: Escribir la prueba de las celdas trimestrales, que falla**

Fichero `tests/test_golden_tables.py`:

```python
"""The golden cells: where each one is looked up (annual 10-K or quarterly 10-Q) and its key."""

from datetime import date

from golden_tables import INTERIM, ROW_LABELS, Cell, cells

from valor.sec.client import Filing, Submissions


def filing(accession, form, report, filed):
    return Filing(accession, form, date.fromisoformat(filed), date.fromisoformat(report), "d.htm")


SUB = Submissions("320193", "Apple Inc.", ("AAPL",), None, None, (
    filing("K24", "10-K", "2024-09-28", "2024-11-01"),
    filing("K25", "10-K", "2025-09-27", "2025-10-31"),
    filing("K25A", "10-K/A", "2025-09-27", "2025-11-30"),
    filing("Q2", "10-Q", "2026-03-28", "2026-05-01"),
    filing("Q3", "10-Q", "2026-06-27", "2026-07-31")), date(2026, 10, 21))


def found(cell):
    return [(f.accession, column) for f, column in cell.candidates(SUB)]


def test_an_annual_cell_is_looked_up_in_its_own_10k_then_the_two_following_ones():
    cell = Cell("AAPL", "320193", "revenue", 2024, "391035", False)
    assert found(cell) == [("K24", 0), ("K25", 1)]  # the amendment is not an annual report
    restated = Cell("AAPL", "320193", "revenue", 2023, "383285", False, restated=True)
    assert found(restated) == [("K25", 2)]


def test_a_quarterly_cell_is_looked_up_only_in_the_10q_of_its_period_end_and_its_column():
    cell = Cell("AAPL", "320193", "revenue", 2026, "364357", False,
                period_end="2026-06-27", column=2, tag="9M")
    assert found(cell) == [("Q3", 2)]
    other = Cell("AAPL", "320193", "cfo", 2026, "82627", False,
                 period_end="2026-03-28", column=0, tag="6M")
    assert found(other) == [("Q2", 0)]
    nowhere = Cell("AAPL", "320193", "cfo", 2026, "1", False,
                   period_end="2026-01-01", column=0, tag="3M")
    assert found(nowhere) == []


def test_the_key_of_a_quarterly_cell_names_the_period_and_the_column():
    quarterly = Cell("AAPL", "320193", "revenue", 2026, "364357", False,
                     period_end="2026-06-27", column=2, tag="9M")
    assert quarterly.key == ("AAPL", "revenue@2026-06-27/9M", 2026)
    assert quarterly.row_label == ROW_LABELS["revenue"]  # the label is the line's, not the key's
    assert Cell("AAPL", "320193", "revenue", 2024, "1", False).key == ("AAPL", "revenue", 2024)


def test_every_golden_cell_has_its_own_key_and_the_columns_follow_the_printed_order():
    keys = [c.key for c in cells()]
    assert len(keys) == len(set(keys))  # two cells with one key would collapse in SOURCES.md
    nine = next(c for c in cells() if c.key == ("AAPL", "revenue@2026-06-27/9M", 2026))
    assert (nine.column, nine.value) == (2, INTERIM[("AAPL", "2026-06-27")]["revenue"]["9M"])
```

- [ ] **Step 2: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_golden_tables.py -q
```

Esperado: `ImportError` y `cannot import name 'INTERIM'`

- [ ] **Step 3: Las celdas trimestrales y las bases anuales**

En `tests/golden_tables.py`, sustituye:

```python
AAPL_CIK, KO_CIK, WMT_CIK, MU_CIK = "320193", "21344", "104169", "723125"
```

por:

```python
# The last annual report each company with a quarterly golden builds its last twelve months on
# (USD millions): Apple's FY2025 (to 27-09-2025), Coca-Cola's FY2025 (to 31-12-2025) and Walmart's
# fiscal 2026 (to 31-01-2026). Walmart prints no gross profit: it is revenue less cost of sales.
APPLE_FY2025 = {
    "revenue": {2025: "416161"}, "gross_profit": {2025: "195201"}, "ebit": {2025: "133050"},
    "net_profit_attrib": {2025: "112010"}, "cfo": {2025: "111482"}, "capex_ppe": {2025: "-12715"},
}
KO_FY2025 = {
    "revenue": {2025: "47941"}, "gross_profit": {2025: "29544"}, "ebit": {2025: "13762"},
    "net_profit_attrib": {2025: "13107"}, "cfo": {2025: "7408"}, "capex_ppe": {2025: "-2112"},
}
WALMART_FY2026 = {
    "revenue": {2026: "706413"}, "cost_of_sales": {2026: "535395"}, "ebit": {2026: "29825"},
    "net_profit_attrib": {2026: "21893"}, "cfo": {2026: "41565"}, "capex_ppe": {2026: "-26642"},
}

# The quarterly reports (10-Q) of the latest period, as printed (USD millions). Per report and
# line, the printed columns from left to right: the key says what the column is ("3M" the quarter,
# "9M" the year to date, "prior" the same period a year before, "end" the balance sheet date), so
# the position in the dict IS the column of the statement. Cash flows are year to date only: the
# quarter is the difference of two reports (Apple's second quarter, Walmart's first, below).
INTERIM = {
    ("AAPL", "2026-06-27"): {
        "revenue": {"3M": "109417", "3M prior": "94036", "9M": "364357", "9M prior": "313695"},
        "gross_profit": {"3M": "54770", "3M prior": "43718", "9M": "178782", "9M prior": "146860"},
        "ebit": {"3M": "35695", "3M prior": "28202", "9M": "122432", "9M prior": "100623"},
        "net_profit_attrib": {"3M": "29789", "3M prior": "23434", "9M": "101464",
                              "9M prior": "84544"},
        "cfo": {"9M": "116996", "9M prior": "81754"},
        "capex_ppe": {"9M": "-6799", "9M prior": "-9473"},
        "total_assets": {"end": "383266"},
    },
    ("AAPL", "2026-03-28"): {
        "cfo": {"6M": "82627", "6M prior": "53887"},
        "capex_ppe": {"6M": "-4344", "6M prior": "-6011"},
    },
    ("WMT", "2026-07-31"): {
        "revenue": {"3M": "186100", "3M prior": "175750", "6M": "361784", "6M prior": "339731"},
        "cost_of_sales": {"3M": "138804", "3M prior": "132771", "6M": "271862",
                          "6M prior": "257074"},
        "ebit": {"3M": "9383", "3M prior": "7286", "6M": "16876", "6M prior": "14421"},
        "net_profit_attrib": {"3M": "6366", "3M prior": "7026", "6M": "11696",
                              "6M prior": "11513"},
        "cfo": {"6M": "19710", "6M prior": "18352"},
        "capex_ppe": {"6M": "-14181", "6M prior": "-11409"},
        "total_assets": {"end": "293914"},
    },
    ("WMT", "2026-04-30"): {
        "cfo": {"3M": "4738", "3M prior": "5411"},
        "capex_ppe": {"3M": "-6684", "3M prior": "-4986"},
    },
    ("KO", "2026-04-03"): {
        "revenue": {"3M": "12472", "3M prior": "11129"},
        "gross_profit": {"3M": "7852", "3M prior": "6966"},
        "ebit": {"3M": "4359", "3M prior": "3659"},
        "net_profit_attrib": {"3M": "3924", "3M prior": "3330"},
        "cfo": {"3M": "2021", "3M prior": "-5202"},
        "capex_ppe": {"3M": "-266", "3M prior": "-309"},
        "total_assets": {"end": "104217"},
    },
}
CIKS = {"AAPL": "320193", "KO": "21344", "WMT": "104169", "MU": "723125"}

AAPL_CIK, KO_CIK, WMT_CIK, MU_CIK = "320193", "21344", "104169", "723125"
```

En `tests/golden_tables.py`, sustituye:

```python
    ("MU", "sbc"): r"^stock-based compensation$",
```

por:

```python
    ("MU", "sbc"): r"^stock-based compensation$",
    ("AAPL", "net_profit_attrib"): r"^net income$",
    ("KO", "capex_ppe"): r"^purchases of property, plant and equipment$",
```

En `tests/golden_tables.py`, sustituye:

```python
    ("KO", "cfo"): r"^net cash provided by operating activities$",
```

por:

```python
    ("KO", "cfo"): r"^net cash provided by (\(used in\) )?operating activities$",
```

En `tests/golden_tables.py`, sustituye:

```python
class Cell:
    def __init__(self, ticker: str, cik: str, line: str, year: int, value: str, per_share: bool,
                 restated: bool = False):
        self.ticker, self.cik, self.line, self.year = ticker, cik, line, year
        self.value, self.per_share, self.restated = value, per_share, restated
```

por:

```python
class Cell:
    """One printed figure. An annual cell lives in a 10-K; a quarterly one (``period_end``,
    ``column`` in its statement and ``tag`` naming the column) in the 10-Q of that period."""

    def __init__(self, ticker: str, cik: str, line: str, year: int, value: str, per_share: bool,
                 restated: bool = False, *, period_end: str | None = None,
                 column: int | None = None, tag: str | None = None):
        self.ticker, self.cik, self.line, self.year = ticker, cik, line, year
        self.value, self.per_share, self.restated = value, per_share, restated
        self.period_end, self.column, self.tag = period_end, column, tag

    def candidates(self, sub: Submissions) -> list[tuple[Filing, int]]:
        """The filings to look the figure in, each with the column to read there."""
        if self.period_end is not None:
            assert self.column is not None, self.key
            return [(f, self.column) for f in sub.filings
                    if f.form == "10-Q" and f.report_date
                    and f.report_date.isoformat() == self.period_end]
        return [(f, offset) for offset in self.offsets for f in sub.annual_filings()
                if f.report_date and f.report_date.year == self.year + offset]
```

En `tests/golden_tables.py`, sustituye:

```python
    @property
    def key(self) -> tuple[str, str, int]:
        return self.ticker, self.line, self.year
```

por:

```python
    @property
    def key(self) -> tuple[str, str, int]:
        line = f"{self.line}@{self.period_end}/{self.tag}" if self.period_end else self.line
        return self.ticker, line, self.year
```

En `tests/golden_tables.py`, sustituye:

```python
from collections.abc import Iterator
from decimal import Decimal
```

por:

```python
from collections.abc import Iterator
from decimal import Decimal

from valor.sec.client import Filing, Submissions
```

En `tests/golden_tables.py`, sustituye:

```python
    for year, value in MICRON_EPS.items():
        yield Cell("MU", MU_CIK, "eps_diluted", year, value, True)
```

por:

```python
    for year, value in MICRON_EPS.items():
        yield Cell("MU", MU_CIK, "eps_diluted", year, value, True)
    for ticker, base in (("AAPL", APPLE_FY2025), ("KO", KO_FY2025), ("WMT", WALMART_FY2026)):
        for line, by_year in base.items():
            for year, value in by_year.items():
                yield Cell(ticker, CIKS[ticker], line, year, value, False)
    for (ticker, end), by_line in INTERIM.items():
        for line, by_tag in by_line.items():
            for column, (tag, value) in enumerate(by_tag.items()):
                yield Cell(ticker, CIKS[ticker], line, int(end[:4]), value, False,
                           period_end=end, column=column, tag=tag)
```

- [ ] **Step 4: Ver pasar la prueba de las celdas**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_golden_tables.py -q
.venv/bin/ruff check tests/golden_tables.py tests/test_golden_tables.py
```

Esperado: `4 passed` y `All checks passed!`.

- [ ] **Step 5: Extender el verificador y la comprobación de procedencia a los 10-Q**

Esto es solo edición de código y de pruebas: **no** se ejecuta el verificador en vivo (eso es el paso 5b, del controlador).

En `tools/verify_golden_sources.py`, sustituye:

```python
            found = None
            for offset in cell.offsets:
                for filing in sub.annual_filings():  # type: ignore[attr-defined]
                    if not filing.report_date or filing.report_date.year != cell.year + offset:
                        continue
                    url = document_url(sub.cik, filing)  # type: ignore[attr-defined]
                    if url not in bodies:
                        bodies[url] = fetcher.get(url, max_age_days=None).body
                    hit = find_statement_row(bodies[url], cell.printed(), label=cell.row_label,
                                             column=offset)
                    if hit:
                        found = (filing, *hit)
                        break
                if found:
                    break
            if found:
                filing, heading, label = found
                where = f"{filing.accession} ({filing.report_date})"
```

por:

```python
            found = None
            for filing, column in cell.candidates(sub):  # type: ignore[arg-type]
                url = document_url(sub.cik, filing)  # type: ignore[attr-defined]
                if url not in bodies:
                    bodies[url] = fetcher.get(url, max_age_days=None).body
                hit = find_statement_row(bodies[url], cell.printed(), label=cell.row_label,
                                         column=column)
                if hit:
                    found = (filing, *hit)
                    break
            if found:
                filing, heading, label = found
                where = f"{filing.accession} ({filing.report_date})"
                if filing.form == "10-Q":  # an annual row keeps its plain form, as the tests read it
                    where = f"10-Q {where}"
```

En `tools/verify_golden_sources.py`, sustituye:

```python
            rows.append(f"| {cell.ticker} | {cell.line} | {cell.year} | {cell.value} | {where} | "
```

por:

```python
            rows.append(f"| {cell.ticker} | {cell.key[1]} | {cell.year} | {cell.value} | {where} | "
```

En `tools/verify_golden_sources.py`, sustituye:

```python
For each figure of tests/golden_tables.py it looks for the printed number in the statement tables
(balance sheet, income statement, cash flow) of the 10-K for that fiscal year, in the row with
the expected label and the column of that year, then of the two following 10-Ks (comparatives:
Apple's split-adjusted FY2019 EPS only exists from the FY2020 one).
```

por:

```python
For each figure of tests/golden_tables.py it looks for the printed number in the statement tables
(balance sheet, income statement, cash flow) of the 10-K for that fiscal year, in the row with
the expected label and the column of that year, then of the two following 10-Ks (comparatives:
Apple's split-adjusted FY2019 EPS only exists from the FY2020 one). A quarterly figure (INTERIM)
is looked for only in the 10-Q of its period end, in the column its tag names.
```

En `tools/verify_golden_sources.py`, sustituye:

```python
Every figure of `tests/golden_tables.py`, with the 10-K it was read from. Generated by
`tools/verify_golden_sources.py`, which finds the printed number in the statement table of the
filing itself; do not edit by hand. "Fiscal-year 10-K" is the report for that year; a comparative
column of a later 10-K is used only when the original is not found there (restated or re-based);
a cell marked restated is looked up only two years on, where the latest report prints it.

| Ticker | Line | FY | Value | 10-K (accession, period end) | Statement | Row |
```

por:

```python
Every figure of `tests/golden_tables.py`, with the filing it was read from. Generated by
`tools/verify_golden_sources.py`, which finds the printed number in the statement table of the
filing itself; do not edit by hand. "Fiscal-year 10-K" is the report for that year; a comparative
column of a later 10-K is used only when the original is not found there (restated or re-based);
a cell marked restated is looked up only two years on, where the latest report prints it. A line
`name@period-end/column` is a quarterly figure, read in the 10-Q of that period end.

| Ticker | Line | FY | Value | Filing (form, accession, period end) | Statement | Row |
```

En `tests/test_verify_golden_sources.py`, sustituye:

```python
from valor.sec.client import URL_SUBMISSIONS, pad_cik

from factories import ACME_CIK, ACME_FILINGS, acme_document_url, submissions_payload
```

por:

```python
from valor.sec.client import URL_SUBMISSIONS, pad_cik

from factories import ACME_CIK, ACME_FILINGS, acme_document_url, submissions_payload

Q_ACCN = "0000999999-22-000001"
Q_URL = f"https://www.sec.gov/Archives/edgar/data/{ACME_CIK}/{Q_ACCN.replace('-', '')}/acme-q1.htm"
Q1 = {"accessionNumber": Q_ACCN, "filingDate": "2022-02-01", "reportDate": "2021-12-31",
      "form": "10-Q", "primaryDocument": "acme-q1.htm"}
Q_HEADING = "CONDENSED CONSOLIDATED STATEMENTS OF OPERATIONS (Unaudited)"
QUARTER = (f"<html><head><meta charset=\"utf-8\"/></head><body><p>{Q_HEADING}</p>"
           "<table><tr><td>Total net sales</td><td>$</td><td>31</td><td>$</td><td>28</td></tr>"
           "</table></body></html>").encode()
```

En `tests/test_verify_golden_sources.py`, sustituye:

```python
def verify(tmp_path, monkeypatch, golden):
    tool = load_tool("verify_golden_sources")
    monkeypatch.setattr(tool, "cells", lambda: iter(golden))
    out = tmp_path / "SOURCES.md"
    code = tool.main([], env={"VALOR_SEC_USER_AGENT": UA}, transport=FakeSec(), out=out,
                     min_interval=0)
```

por:

```python
def verify(tmp_path, monkeypatch, golden, sec=None):
    tool = load_tool("verify_golden_sources")
    monkeypatch.setattr(tool, "cells", lambda: iter(golden))
    out = tmp_path / "SOURCES.md"
    code = tool.main([], env={"VALOR_SEC_USER_AGENT": UA}, transport=sec or FakeSec(), out=out,
                     min_interval=0)
```

En `tests/test_verify_golden_sources.py`, añade al final:

```python


def test_a_quarterly_figure_is_looked_up_only_in_the_10q_of_its_period_end_and_its_column(
        tmp_path, monkeypatch):
    sec = FakeSec()
    sec.bodies[URL_SUBMISSIONS.format(cik=pad_cik(ACME_CIK))] = submissions_payload(
        ACME_CIK, "Acme Corp", "ACME", "3571", [*ACME_FILINGS, Q1])
    sec.bodies[Q_URL] = QUARTER

    def quarterly(value, tag, *, end="2021-12-31", column=0):
        return Cell("ACME", CIK, "revenue", 2021, value, False, period_end=end, column=column,
                    tag=tag)

    golden = [quarterly("31", "3M"), quarterly("28", "3M prior", column=1),
              quarterly("999", "3M typo"), quarterly("31", "3M elsewhere", end="2021-03-31")]
    code, rows, _ = verify(tmp_path, monkeypatch, golden, sec)
    assert code == 1  # two of the four are found nowhere
    assert rows[("revenue@2021-12-31/3M", 2021)][4:] == [
        f"10-Q {Q_ACCN} (2021-12-31)", Q_HEADING, "Total net sales"]
    assert rows[("revenue@2021-12-31/3M prior", 2021)][4].startswith(f"10-Q {Q_ACCN}")
    assert rows[("revenue@2021-12-31/3M typo", 2021)][4] == "NOT FOUND"  # no such figure
    assert rows[("revenue@2021-03-31/3M elsewhere", 2021)][4] == "NOT FOUND"  # no 10-Q that day
    # an annual row of the same run keeps the plain form `accession (date)`
    _, annual, _ = verify(tmp_path, monkeypatch, [cell("revenue", 2021, "120")], sec)
    assert annual[("revenue", 2021)][4] == "0000999999-21-000001 (2021-09-30)"
```

En `tests/test_golden_sources.py`, sustituye:

```python
import os
import re

import pytest
from golden_support import GOLDEN, golden_cache
from golden_tables import cells
```

por:

```python
import json
import os
import re

import pytest
from golden_support import GOLDEN, cached_body, golden_cache
from golden_tables import cells
```

En `tests/test_golden_sources.py`, sustituye:

```python
from valor.sec.client import SecClient
```

por:

```python
from valor.sec.client import URL_FACTS, SecClient, pad_cik
```

En `tests/test_golden_sources.py`, sustituye `frozen_filings` y `provenance_problems` enteras (del `def frozen_filings(golden):` hasta el `return out` de `provenance_problems`) por:

```python
def frozen_filings(golden):
    """ticker -> {(accession, period end)} of the 10-Ks in the frozen submissions (offline), and
    "<ticker> 10-Q" -> the same for the 10-Qs. The frozen submissions list annual reports only
    (``trim_submissions``), so a quarterly report is vouched for by the rows of the frozen company
    facts, which keep the 10-Q ones."""
    out = {}
    for ticker, cik in sorted({(c.ticker, c.cik) for c in golden}):
        cache = golden_cache(ticker)
        client = SecClient(CachedFetcher(cache, offline=True))
        out[ticker] = {(f.accession, str(f.report_date)) for f in client.submissions(cik).annual_filings()}
        facts = json.loads(cached_body(cache, URL_FACTS.format(cik=pad_cik(cik))))
        report_date: dict[str, str] = {}  # a 10-Q also tags comparatives: its period is the latest end
        for concept in facts["facts"].get("us-gaap", {}).values():
            for rows in concept["units"].values():
                for row in rows:
                    if row.get("form") == "10-Q":
                        report_date[row["accn"]] = max(report_date.get(row["accn"], ""), row["end"])
        out[f"{ticker} 10-Q"] = set(report_date.items())
    return out


def provenance_problems(rows, golden, filings):
    """What SOURCES.md claims about each cell that can be checked without the network: the filing
    it names exists in the frozen data (a 10-K in the submissions, a ``10-Q`` one in the company
    facts) and is one the verifier may use for that cell (an annual cell: the fiscal year's own
    10-K, or a later one it allows, two years on for a restated figure; a quarterly cell: the 10-Q
    of its period end), the statement is one the line is read from, and the row is the one the
    table expects."""
    by_key = {c.key: c for c in golden}
    out = []
    for key, parts in rows.items():
        cell = by_key.get(key)
        match = re.fullmatch(r"(10-Q )?(\d{10}-\d{2}-\d{6}) \((\d{4}-\d{2}-\d{2})\)", parts[4])
        quarterly = bool(match and match[1])
        known = filings.get(f"{key[0]} 10-Q" if quarterly else key[0], set())
        if not match or (match[2], match[3]) not in known:
            what = ("10-Q {!r} is not in the frozen company facts" if quarterly
                    else "10-K {!r} is not in the frozen submissions")
            out.append(f"{key}: the " + what.format(parts[4]))
        elif cell and bool(cell.period_end) != quarterly:
            out.append(f"{key}: a {'quarterly' if cell.period_end else 'annual'} figure cannot "
                       f"come from a {'10-Q' if quarterly else '10-K'}")
        elif cell and quarterly and match[3] != cell.period_end:
            out.append(f"{key}: the 10-Q of {match[3]} is not the one of {cell.period_end}")
        elif cell and not quarterly and int(match[3][:4]) - cell.year not in cell.offsets:
            out.append(f"{key}: the 10-K of {match[3]} is not one allowed for fiscal year "
                       f"{cell.year} (years after: {cell.offsets})")
        if cell and not re.search(cell.statement_heading, parts[5]):
            out.append(f"{key}: the statement {parts[5]!r} is not one of {cell.statement_heading}")
        if cell and not re.search(cell.row_label, parts[6], re.I):
            out.append(f"{key}: the row {parts[6]!r} is not the expected {cell.row_label}")
    return out
```

En `tests/test_golden_sources.py`, añade al final:

```python


def test_an_invented_or_misplaced_10q_in_sources_md_is_caught():
    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    apple_q = {c.period_end: c for c in golden if c.period_end and c.ticker == "AAPL"
               and c.line == "cfo"}
    third, second = apple_q["2026-06-27"], apple_q["2026-03-28"]
    assert rows[third.key][4].startswith("10-Q ")
    assert provenance_problems({third.key: rows[third.key]}, golden, filings) == []
    # a 10-Q that does not exist, the 10-Q of another period, and an annual report as a quarterly
    # source are three different mistakes, each caught
    invented = {third.key: [*rows[third.key][:4], f"10-Q 0000000000-00-000000 ({third.period_end})",
                            *rows[third.key][5:]]}
    assert any("not in the frozen company facts" in p
               for p in provenance_problems(invented, golden, filings))
    other = {second.key: [*rows[second.key][:4], rows[third.key][4], *rows[second.key][5:]]}
    assert any("is not the one of" in p for p in provenance_problems(other, golden, filings))
    annual = {third.key: [*rows[third.key][:4], filing_of(filings, "AAPL", 2025),
                          *rows[third.key][5:]]}
    assert any("cannot come from a 10-K" in p for p in provenance_problems(annual, golden, filings))
    # ...and a 10-Q cannot vouch for an annual figure
    plain = next(c for c in golden if c.key == ("AAPL", "revenue", 2021))
    wrong = {plain.key: [*rows[plain.key][:4], rows[third.key][4], *rows[plain.key][5:]]}
    assert any("cannot come from a 10-Q" in p for p in provenance_problems(wrong, golden, filings))
```

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_verify_golden_sources.py -q
```

Esperado: ningún fallo (el verificador ya mira los 10-Q); las pruebas de `tests/test_golden_sources.py` que leen `SOURCES.md` siguen rojas hasta el paso 5b, porque las filas de los 10-Q aún no existen.

- [ ] **Step 5b (CONTROLLER-ONLY, red en vivo): releer cada cifra trimestral en su 10-Q**

El implementador **no ejecuta este paso**: no usa la red ni abre `~/.config/valor/config.toml`; se detiene aquí y devuelve `NEEDS_CONTROLLER`. El controlador, con el User-Agent de la SEC de Josemi:

```bash
.venv/bin/python tools/verify_golden_sources.py
grep -c "| 10-Q " tests/golden/SOURCES.md
grep -c "NOT FOUND" tests/golden/SOURCES.md
```

Esperado: `378 cells, 0 not found` y `63` (las 63 celdas trimestrales) y `0`. Si alguna celda sale `NOT FOUND`, el controlador relee el 10-Q a mano, corrige la cifra o la etiqueta de la fila en `tests/golden_tables.py` (nunca el motor) y repite; después reanuda al implementador con `SOURCES.md` regenerado.

Ejecuta (ya con `SOURCES.md` regenerado):

```bash
.venv/bin/python -m pytest tests/test_golden_sources.py tests/test_verify_golden_sources.py tests/test_golden_tables.py -q
```

Esperado: todas pasan.

- [ ] **Step 6: La prueba dorada del último periodo, que falla**

Fichero `tests/test_golden_latest.py`:

```python
"""Golden tests on `valor latest` (frozen SEC data): the latest period against the 10-Q.

Apple (third quarter, nine months), Walmart (second quarter, six months, fiscal year to January)
and Coca-Cola (first quarter: no year to date), plus Micron, whose latest report is a 10-K. The
expected figures are the ones the reports print (tests/golden_tables.py: INTERIM and the annual
bases, re-read in the filings by tools/verify_golden_sources.py); every sum and quotient below is
done by hand from them, never read from the engine.
"""

import shutil
from decimal import Decimal

from golden_support import M, golden_cache, run_offline
from golden_tables import APPLE_FY2025, INTERIM, KO_FY2025, WALMART_FY2026

D = Decimal
AAPL_Q3, AAPL_Q2 = ("AAPL", "2026-06-27"), ("AAPL", "2026-03-28")
WMT_Q2, WMT_Q1 = ("WMT", "2026-07-31"), ("WMT", "2026-04-30")
KO_Q1 = ("KO", "2026-04-03")
OUT: dict[str, dict] = {}  # one fetch per company for the whole module


def latest_of(capsys, tmp_path, ticker):
    if ticker not in OUT:
        shutil.rmtree(tmp_path / "cache", ignore_errors=True)  # each ticker's index names only itself
        shutil.copytree(golden_cache(ticker), tmp_path / "cache")
        run_offline(capsys, tmp_path, "fetch", ticker, "--years", "12")
        OUT[ticker] = run_offline(capsys, tmp_path, "latest", ticker)
    return OUT[ticker]


def printed(report, line, tag) -> Decimal:
    return D(INTERIM[report][line][tag]) * M


def annual(base, line, year) -> Decimal:
    return D(base[line][year]) * M


def cell(out, part, line, side="current"):
    return out[part]["lines"][line][side]


def value(figure) -> Decimal:
    return D(figure["value"])


def ltm(out, line) -> Decimal:
    return D(out["ltm"]["lines"][line]["value"])


def to4(figure) -> Decimal:
    return value(figure).quantize(D("0.0001"))


def outcomes(out):
    return {(i["period"], i["identity"]): i["outcome"] for i in out["identities"]}


# Last twelve months by hand: the last fiscal year + the year to date - the prior year to date.
# Apple, USD millions: revenue 416,161 + 364,357 - 313,695; gross profit 195,201 + 178,782 -
# 146,860; operating income 133,050 + 122,432 - 100,623; net income 112,010 + 101,464 - 84,544;
# operating cash flow 111,482 + 116,996 - 81,754; capex 12,715 + 6,799 - 9,473; free cash flow
# 146,724 - 10,041.
APPLE_LTM = {"revenue": 466_823, "gross_profit": 227_123, "ebit": 154_859,
             "net_profit_attrib": 128_930, "cfo": 146_724, "capex": 10_041,
             "fcf_before_split": 136_683}
# Walmart: revenue 706,413 + 361,784 - 339,731; gross profit (706,413 - 535,395) + (361,784 -
# 271,862) - (339,731 - 257,074); operating income 29,825 + 16,876 - 14,421; net income 21,893 +
# 11,696 - 11,513; operating cash flow 41,565 + 19,710 - 18,352; capex 26,642 + 14,181 - 11,409.
WALMART_LTM = {"revenue": 728_466, "gross_profit": 178_283, "ebit": 32_280,
               "net_profit_attrib": 22_076, "cfo": 42_923, "capex": 29_414,
               "fcf_before_split": 13_509}
# Coca-Cola: revenue 47,941 + 12,472 - 11,129; gross profit 29,544 + 7,852 - 6,966; operating
# income 13,762 + 4,359 - 3,659; net income 13,107 + 3,924 - 3,330; operating cash flow 7,408 +
# 2,021 - (-5,202); capex 2,112 + 266 - 309.
KO_LTM = {"revenue": 49_284, "gross_profit": 30_430, "ebit": 14_462, "net_profit_attrib": 13_701,
          "cfo": 14_631, "capex": 2_069, "fcf_before_split": 12_562}


def test_the_hand_sums_follow_from_the_printed_columns():
    for report, base, year, literals in ((AAPL_Q3, APPLE_FY2025, 2025, APPLE_LTM),
                                         (KO_Q1, KO_FY2025, 2025, KO_LTM)):
        tag, prior = ("9M", "9M prior") if report == AAPL_Q3 else ("3M", "3M prior")
        for line in ("revenue", "gross_profit", "ebit", "net_profit_attrib", "cfo"):
            assert literals[line] * M == (annual(base, line, year) + printed(report, line, tag)
                                          - printed(report, line, prior)), line
        spent = -(annual(base, "capex_ppe", year) + printed(report, "capex_ppe", tag)
                  - printed(report, "capex_ppe", prior))
        assert literals["capex"] * M == spent
        assert literals["fcf_before_split"] == literals["cfo"] - literals["capex"]
    wmt = {line: annual(WALMART_FY2026, line, 2026) + printed(WMT_Q2, line, "6M")
           - printed(WMT_Q2, line, "6M prior")
           for line in ("revenue", "cost_of_sales", "ebit", "net_profit_attrib", "cfo")}
    assert WALMART_LTM["revenue"] * M == wmt["revenue"]
    assert WALMART_LTM["gross_profit"] * M == wmt["revenue"] - wmt["cost_of_sales"]
    assert WALMART_LTM["cfo"] * M == wmt["cfo"]
    assert WALMART_LTM["fcf_before_split"] == WALMART_LTM["cfo"] - WALMART_LTM["capex"]


def test_apple_quarter_and_nine_months_are_the_printed_columns(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "AAPL")
    assert out["available"] is True and out["currency"] == "USD"
    assert out["report"] == {"period_end": "2026-06-27", "fiscal_year": 2026, "months_to_date": 9,
                             "form": "10-Q", "filing_fp": "Q3", "filed": "2026-07-31",
                             "document": "0000320193-26-000020"}
    assert out["quarter"]["period"] == {"months": 3, "end": "2026-06-27", "start": "2026-03-29"}
    assert out["year_to_date"]["period"] == {"months": 9, "end": "2026-06-27",
                                             "start": "2025-09-28"}
    assert out["year_to_date"]["prior_period"]["end"] == "2025-06-27"
    for line in ("revenue", "gross_profit", "ebit", "net_profit_attrib"):
        for part, now, before in (("quarter", "3M", "3M prior"), ("year_to_date", "9M", "9M prior")):
            current, prior = cell(out, part, line), cell(out, part, line, "prior")
            assert value(current) == printed(AAPL_Q3, line, now), (part, line)
            assert value(prior) == printed(AAPL_Q3, line, before), (part, line)
            assert current["mark"] == "✓" and "interim" in current["flags"], (part, line)
    # (109,417 - 94,036) / 94,036 = 0.16357; (364,357 - 313,695) / 313,695 = 0.16150
    assert to4(cell(out, "quarter", "revenue", "change")) == D("0.1636")
    assert to4(cell(out, "year_to_date", "revenue", "change")) == D("0.1615")
    # (29,789 - 23,434) / 23,434 = 0.27119; margin 54,770 / 109,417 = 0.50056
    assert to4(cell(out, "quarter", "net_profit_attrib", "change")) == D("0.2712")
    assert to4(cell(out, "quarter", "gross_profit_margin")) == D("0.5006")


def test_apple_quarter_cash_flow_is_the_nine_months_less_the_six_months(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "AAPL")
    # the 10-Q of the third quarter prints only the nine months: the quarter is the difference
    # with the six months of the second quarter's report (116,996 - 82,627; 81,754 - 53,887)
    cfo, prior = cell(out, "quarter", "cfo"), cell(out, "quarter", "cfo", "prior")
    assert value(cfo) == (printed(AAPL_Q3, "cfo", "9M") - printed(AAPL_Q2, "cfo", "6M")) == 34_369 * M
    assert value(prior) == printed(AAPL_Q3, "cfo", "9M prior") - printed(AAPL_Q2, "cfo", "6M prior")
    assert value(prior) == 27_867 * M and "derived:9m-6m" in cfo["notes"]
    # capex 6,799 - 4,344 = 2,455 and free cash flow 34,369 - 2,455
    assert value(cell(out, "quarter", "capex")) == 2_455 * M
    assert value(cell(out, "quarter", "fcf_before_split")) == 31_914 * M
    # the year to date is printed, not derived: nothing to say about its basis
    assert value(cell(out, "year_to_date", "cfo")) == 116_996 * M
    assert "derived:9m-6m" not in cell(out, "year_to_date", "cfo").get("notes", [])
    assert value(cell(out, "year_to_date", "fcf_before_split")) == (116_996 - 6_799) * M


def test_apple_last_twelve_months_are_the_last_year_plus_the_year_to_date_less_the_prior_one(
        capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "AAPL")
    assert out["ltm"]["period"] == {"start": "2025-06-28", "end": "2026-06-27"}
    for line, millions in APPLE_LTM.items():
        assert ltm(out, line) == millions * M, line
        assert out["ltm"]["lines"][line]["mark"] == "✓", line
    assert "ltm:fy+ytd-prior_ytd" in out["ltm"]["lines"]["revenue"]["notes"]
    # never annualised: the nine months alone would be 364,357 x 4 / 3 = 485,809
    assert ltm(out, "revenue") != D(485_809) * M


def test_apple_balance_sheet_is_the_interim_one_and_its_identities_hold(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "AAPL")
    assert out["balance_sheet"]["date"] == "2026-06-27"
    assert value(out["balance_sheet"]["total_assets"]) == printed(AAPL_Q3, "total_assets", "end")
    results = outcomes(out)
    assert results[("year_to_date", "bs_balance")] == "pass"
    assert results[("year_to_date", "is_gross_profit")] == "pass"
    assert "fail" not in results.values()


def test_walmart_gross_profit_is_derived_for_the_quarter_and_the_latest_period_is_found(
        capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "WMT")  # it used to stop here with KeyError: 'months'
    assert out["report"]["months_to_date"] == 6 and out["report"]["filing_fp"] == "Q2"
    assert out["report"]["fiscal_year"] == 2027  # the fiscal year that closes in January 2027
    assert out["quarter"]["period"]["start"] == "2026-05-01"
    for line in ("revenue", "ebit", "net_profit_attrib"):
        assert value(cell(out, "quarter", line)) == printed(WMT_Q2, line, "3M"), line
        assert value(cell(out, "year_to_date", line, "prior")) == printed(
            WMT_Q2, line, "6M prior"), line
    # Walmart prints no gross profit: revenue less cost of sales, 186,100 - 138,804 = 47,296
    # (prior 175,750 - 132,771 = 42,979) and for the six months 361,784 - 271,862 = 89,922
    assert value(cell(out, "quarter", "gross_profit")) == 47_296 * M
    assert value(cell(out, "quarter", "gross_profit", "prior")) == 42_979 * M
    assert value(cell(out, "year_to_date", "gross_profit")) == 89_922 * M
    assert value(cell(out, "year_to_date", "gross_profit", "prior")) == 82_657 * M
    # 47,296 / 186,100 = 0.25414; (6,366 - 7,026) / 7,026 = -0.09394: profit fell in the quarter
    assert to4(cell(out, "quarter", "gross_profit_margin")) == D("0.2541")
    assert to4(cell(out, "quarter", "net_profit_attrib", "change")) == D("-0.0939")


def test_walmart_quarter_cash_flow_is_six_months_less_the_first_quarter(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "WMT")
    cfo = cell(out, "quarter", "cfo")
    assert value(cfo) == printed(WMT_Q2, "cfo", "6M") - printed(WMT_Q1, "cfo", "3M") == 14_972 * M
    assert value(cell(out, "quarter", "cfo", "prior")) == (18_352 - 5_411) * M
    assert "derived:6m-3m" in cfo["notes"]
    # capex 14,181 - 6,684 = 7,497 and free cash flow 14,972 - 7,497
    assert value(cell(out, "quarter", "capex")) == 7_497 * M
    assert value(cell(out, "quarter", "fcf_before_split")) == 7_475 * M
    assert value(cell(out, "year_to_date", "cfo")) == 19_710 * M


def test_walmart_last_twelve_months(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "WMT")
    assert out["ltm"]["period"] == {"start": "2025-08-01", "end": "2026-07-31"}
    for line, millions in WALMART_LTM.items():
        assert ltm(out, line) == millions * M, line


def test_a_derived_figure_never_passes_an_identity_of_the_interim_statements(capsys, tmp_path):
    walmart = outcomes(latest_of(capsys, tmp_path, "WMT"))
    assert walmart[("year_to_date", "bs_balance")] == "pass"
    # the gross profit of the 10-Q is revenue less cost of sales by construction
    assert walmart[("year_to_date", "is_gross_profit")] == "not_checked"
    assert walmart[("quarter", "is_gross_profit")] == "not_checked"
    # Coca-Cola prints no total liabilities: the derived one would close the balance by itself
    ko = outcomes(latest_of(capsys, tmp_path, "KO"))
    assert ko[("year_to_date", "bs_balance")] == "pass"
    assert ko[("year_to_date", "bs_liabilities_equity")] == "not_checked"
    assert ko[("year_to_date", "is_gross_profit")] == "pass"  # gross profit is printed there
    assert "fail" not in walmart.values() and "fail" not in ko.values()
    assert value(latest_of(capsys, tmp_path, "WMT")["balance_sheet"]["total_assets"]) == printed(
        WMT_Q2, "total_assets", "end")


def test_coca_cola_has_a_first_quarter_and_no_year_to_date(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "KO")
    assert out["report"]["months_to_date"] == 3 and out["report"]["filing_fp"] == "Q1"
    assert out["year_to_date"] is None
    for line in ("revenue", "gross_profit", "ebit", "net_profit_attrib", "cfo"):
        assert value(cell(out, "quarter", line)) == printed(KO_Q1, line, "3M"), line
        assert value(cell(out, "quarter", line, "prior")) == printed(KO_Q1, line, "3M prior"), line
    assert "derived:" not in " ".join(cell(out, "quarter", "cfo").get("notes", []))
    for line, millions in KO_LTM.items():
        assert ltm(out, line) == millions * M, line


def test_a_negative_prior_quarter_makes_the_change_not_meaningful_and_the_ltm_still_adds(
        capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "KO")
    # operating cash flow was -5,202 in the first quarter of 2025 (a tax payment): no growth rate
    change = cell(out, "quarter", "cfo", "change")
    assert (change["value"], change["mark"]) == (None, "—")
    assert change["reason"] == "denominator<=0:cfo_prior"
    assert value(cell(out, "quarter", "fcf_before_split", "prior")) == -5_511 * M  # -5,202 - 309
    assert value(cell(out, "quarter", "fcf_before_split")) == 1_755 * M  # 2,021 - 266
    assert ltm(out, "cfo") == 14_631 * M  # 7,408 + 2,021 + 5,202: the minus sign is not lost


def test_micron_has_no_report_after_its_last_annual_one(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "MU")
    assert out["available"] is False
    assert out["note"] == "no interim report after the last annual report"
    assert "quarter" not in out and "ltm" not in out
```

- [ ] **Step 7: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_golden_latest.py -q
```

Esperado: `KeyError: 'months'` y `4 failed, 8 passed`.

- [ ] **Step 8: Escribir las pruebas de las correcciones, que fallan**

En `tests/test_derive.py`, añade al final:

```python


PERIOD = {"months": 6, "cumulative": True, "form": "10-Q", "filing_fp": "Q2",
          "filed": "2026-08-28"}


def six_months(line, millions, **kw):
    """A figure of a 10-Q for the six months to 31 July, with the period card the store gives it."""
    return replace(flow(line, millions, start="2026-02-01", end="2026-07-31", year=2027,
                        flags=(Flag.INTERIM,), **kw), detail=dict(PERIOD))


def test_a_figure_derived_for_an_interim_period_keeps_the_period_card_of_its_parts():
    rows = [six_months("gross_profit", None), six_months("revenue", 361_784),
            six_months("cost_of_sales", 271_862)]
    gross = get(derive(rows), "gross_profit", end="2026-07-31", interim=True)
    assert gross.value == 89_922 * M and gross.flags == (Flag.INTERIM,)
    assert {key: gross.detail[key] for key in PERIOD} == PERIOD  # `latest` picks the period by it
    assert gross.detail["derived"].startswith("accounting identity")
    # an annual derivation has no card to carry
    annual = get(derive(gross_lines(revenue=100, cost_of_sales=60)), "gross_profit")
    assert "months" not in annual.detail and "form" not in annual.detail


def test_a_refused_interim_figure_keeps_the_period_card_too():
    conflict = Fact("c", "cost_of_sales", 2027, "2026-07-31", Source.SEC_XBRL, Status.CONFLICT,
                    period_start="2026-02-01", reason="conflict:concepts", flags=(Flag.INTERIM,),
                    detail=dict(PERIOD))
    rows = [six_months("gross_profit", None), six_months("revenue", 361_784), conflict]
    gross = get(derive(rows), "gross_profit", end="2026-07-31", interim=True)
    assert (gross.status, gross.value) == (Status.MISSING, None)
    assert gross.reason == "component_unusable:cost_of_sales"
    assert {key: gross.detail[key] for key in PERIOD} == PERIOD
```

En `tests/test_latest.py`, añade al final:

```python


def test_a_derived_figure_does_not_count_as_passing_an_identity():
    derived = {"derived": "accounting identity: the line is the other two"}
    rows = [f for f in interim() if f.line_item != "gross_profit"]
    rows += [flow("gross_profit", "N", 130, **derived), flow("gross_profit", "Q", 48, **derived)]
    rows += [instant(name, v) for name, v in BALANCE.items() if name != "total_liabilities"]
    rows.append(replace(instant("total_liabilities", 399), detail={"form": "10-Q", **derived}))
    out = latest(company(), annual(), rows, None, FxBook({}), CHART, MAPPING, today=TODAY)
    results = {(i["period"], i["identity"]): i["outcome"] for i in out["identities"]}
    assert results[("year_to_date", "is_gross_profit")] == "not_checked"
    assert results[("quarter", "is_gross_profit")] == "not_checked"
    assert results[("year_to_date", "bs_liabilities_equity")] == "not_checked"
    assert results[("year_to_date", "bs_balance")] == "pass"  # the tagged lines still count
    # the same figures as the filer tags them are checked, as before
    plain = {(i["period"], i["identity"]): i["outcome"] for i in run()["identities"]}
    assert plain[("year_to_date", "is_gross_profit")] == "pass"
    assert plain[("year_to_date", "bs_liabilities_equity")] == "pass"
```

En `tests/test_latest.py`, sustituye:

```python
from datetime import date
from decimal import Decimal

import pytest
```

por:

```python
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
```

- [ ] **Step 9: Ver fallar**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_derive.py tests/test_latest.py -q
```

Esperado: `3 failed`

- [ ] **Step 10: Implementar las correcciones**

En `src/valor/derive.py`, sustituye:

```python
def _build(line: str, parts: list[tuple[str, Fact]], how: str, value: Decimal) -> Fact:
```

por:

```python
_PERIOD_KEYS = ("months", "cumulative", "form", "filing_fp", "filed")


def _period_detail(template: Fact) -> dict[str, Any]:
    """What an interim figure says about its period (length, form, filing date). A figure derived
    for the same period carries it too: ``latest`` picks the period of a report by it."""
    if Flag.INTERIM not in template.flags:
        return {}
    return {key: template.detail[key] for key in _PERIOD_KEYS if key in template.detail}


def _build(line: str, parts: list[tuple[str, Fact]], how: str, value: Decimal) -> Fact:
```

En `src/valor/derive.py`, sustituye:

```python
        "derived": how,
```

por:

```python
        **_period_detail(first),
        "derived": how,
```

En `src/valor/derive.py`, sustituye:

```python
                flags=tuple(f for f in template.flags if f == Flag.INTERIM))
```

por:

```python
                flags=tuple(f for f in template.flags if f == Flag.INTERIM),
                detail=_period_detail(template))
```

En `src/valor/latest.py`, sustituye:

```python
    marked, results = check_integrity(_rekeyed(facts), chart, mapping)
    swap = {id(f): replace(f, status=m.status, detail={**f.detail, **m.detail})
            for f, m in zip(facts, marked, strict=True) if m.status != f.status}
```

por:

```python
    # a derived figure is an identity written the other way round: it can never pass one
    own = [f for f in facts if "derived" not in f.detail]
    marked, results = check_integrity(_rekeyed(own), chart, mapping)
    swap = {id(f): replace(f, status=m.status, detail={**f.detail, **m.detail})
            for f, m in zip(own, marked, strict=True) if m.status != f.status}
```

- [ ] **Step 11: Ver pasar las pruebas**

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_derive.py tests/test_latest.py tests/test_golden_latest.py tests/test_golden_tables.py -q
```

Esperado: ningún fallo en los cuatro ficheros.

- [ ] **Step 12: Ver pasar la suite entera y el linter**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1651 passed` y `All checks passed!`.

- [ ] **Step 13: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 18
file = "src/valor/derive.py"
old = '        **_period_detail(first),'
new = ''
tests = ["tests/test_derive.py", "tests/test_golden_latest.py"]
note = "a derived interim figure loses its period card: latest cannot find the period"

[[mutation]]
task = 18
file = "src/valor/derive.py"
old = '                detail=_period_detail(template))'
new = '                detail={})'
tests = ["tests/test_derive.py"]
note = "a refused interim figure loses its period card"

[[mutation]]
task = 18
file = "src/valor/latest.py"
old = 'own = [f for f in facts if "derived" not in f.detail]'
new = 'own = list(facts)'
tests = ["tests/test_latest.py", "tests/test_golden_latest.py"]
note = "a derived figure passes an identity of the interim statements by construction"

[[mutation]]
task = 18
file = "src/valor/latest.py"
old = 'return calc(name, lambda a, b: a - b, from_fact(whole), from_fact(part),'
new = 'return calc(name, lambda a, b: a + b, from_fact(whole), from_fact(part),'
tests = ["tests/test_golden_latest.py"]
note = "the derived quarter adds the year to date to the previous one instead of subtracting"

[[mutation]]
task = 18
file = "src/valor/latest.py"
old = 'return calc(name, lambda fy, ytd, before_ytd: fy + ytd - before_ytd, annual_val,'
new = 'return calc(name, lambda fy, ytd, before_ytd: fy + ytd + before_ytd, annual_val,'
tests = ["tests/test_golden_latest.py"]
note = "the last twelve months add the prior year to date instead of taking it away"

[[mutation]]
task = 18
file = "tests/golden_tables.py"
old = 'if f.form == "10-Q"'
new = 'if f.form != "10-Q"'
tests = ["tests/test_golden_tables.py"]
note = "a quarterly golden cell is looked up in the annual reports"

[[mutation]]
task = 18
file = "tools/verify_golden_sources.py"
old = 'if filing.form == "10-Q":'
new = 'if True:'
tests = ["tests/test_verify_golden_sources.py"]
note = "an annual row of SOURCES.md gets the 10-Q prefix"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 18
```

Esperado: `KILLED   task 18: a derived interim figure loses its period card: latest cannot find the period` y ninguna línea que empiece por SURVIVED ni por BROKEN.

- [ ] **Step 14: Commit**

Ejecuta:

```bash
git add src/valor/derive.py src/valor/latest.py tests/golden_tables.py tests/golden/SOURCES.md tests/test_golden_tables.py tests/test_golden_latest.py tests/test_derive.py tests/test_latest.py tools/verify_golden_sources.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: latest on real 10-Q data, derived interim figures keep their period and pass no identity"
```

---

### Task 19: métricas, Graham, comparación y tablas del informe sobre dato real (Apple, Coca-Cola, Walmart)

Las Tareas 6 a 14 probaron cada pieza con empresas sintéticas y las 16 y 17 llevaron Walmart y Micron al dato real. Falta cerrar el círculo con lo que más se enseña al usuario: la serie de métricas de Apple y Coca-Cola, los criterios de Graham con un precio dado a mano, la tabla de competencia en euros de las tres juntas y el Markdown de `report-tables`. Cada número esperado sale de las cifras impresas en los 10-K (las mismas celdas que el verificador relee en `SOURCES.md`) o del CSV del BCE congelado en `tests/golden/quotes`, nunca del motor.

Qué hace falta que sea cierto para que esa tabla sirva, y qué prueba cada cosa:

| Regla de la spec | Dónde se prueba aquí |
|---|---|
| Los flujos de la tabla de competencia pasan a euros al **tipo medio del ejercicio** de cada empresa (no el de hoy ni el de cierre) | ventas, EBIT y beneficio de las tres, contra la media diaria del CSV del BCE entre las fechas del ejercicio |
| Los **ratios no se convierten** (un margen en euros es el margen en dólares) | márgenes bruto, EBIT y neto de las tres, contra el cociente de las cifras impresas; la marca es `✓`, no `Q` |
| Sin precio guardado, los múltiplos de mercado salen vacíos y **dicen por qué** | capitalización, VE y PER de la comparación antes de guardar ningún precio |
| Un criterio de varios años sobre una historia corta es «cubierto», **nunca** un sí a secas | beneficios y dividendos de Apple: 9 años de datos, 9 de 10 y 9 de 20 |
| El crecimiento del BPA a diez años necesita doce años de datos; con menos es «desconocido» | `insufficient_history:needs_12_years_has_9` |
| Una cifra que el emisor ya no etiqueta sale vacía con su motivo, no como cero | cobertura de intereses de Apple (su 10-K de 2025 ya no desglosa el gasto por intereses): `missing_input:interest_expense_debt@2025(not_tagged)` |
| El Markdown es determinista y cada tabla va entre su pareja de anclas | `report-tables` dos veces seguidas: idéntico, diecisiete tablas (las dieciséis de siempre y `restatements`, porque Apple tiene cifras reexpresadas), anclas en orden |

Decisiones fuera de la spec (anotadas en el plan):

1. **Tres empresas en un mismo directorio de datos sin fusionar cachés**: el índice de tickers congelado de cada una sólo contiene su propio ticker, y las tres comparten URL. La prueba reemplaza la carpeta `cache/` antes de cada `fetch` (la base de datos persiste entre ellas), igual que haría el usuario con peers ya descargados.
2. **El reloj de `valor` se fija en las pruebas** (`valor.quote.now`), como en `test_compare_cli.py`: el precio de 200 USD está fechado el 2026-10-20 y la antigüedad del recuento de acciones depende de «hoy». Sin fijarlo, la prueba caducaría sola.
3. **El precio de Apple (200 USD, fecha y moneda a mano) es una entrada de la prueba, no un dato de mercado**: sirve para el PER de Graham (200 / media de BPA 2023-2025) y el PER del informe (200 / 7,46); la capitalización no se comprueba a mano porque depende del recuento de acciones de la portada, que el verificador de fuentes no lee.
4. **Se añaden al dorado de Apple el BPA de 2024 y 2025 y, de 2025, el activo y pasivo corrientes y la deuda a largo plazo**: son lo que hace falta para comprobar a mano el PER y la liquidez de Graham.
5. **No se comprueba a mano el FCF «de Greenwald»** (necesita el inmovilizado y la regla de capex de crecimiento, ya probada con dato sintético en la Tarea 8 y con Micron en la 17): se comprueba el FCF simple (caja operativa menos capex), que sí sale de cifras impresas.

**Files:**
- Create: `tests/test_golden_peers.py`
- Modify: `tests/golden_tables.py`, `tests/golden/SOURCES.md` (lo regenera el verificador), `tools/mutations.toml`

**Interfaces:**
- Consumes: `valor compare`, `valor metrics`, `valor graham`, `valor quote`, `valor report-tables`, `valor.fx.parse_ecb`, `valor.store.Store.replace_fx`, `valor.quote.now`; `APPLE`, `APPLE_DEBT`, `APPLE_EPS`, `COCA_COLA`, `COCA_COLA_DEBT`, `APPLE_FY2025`, `KO_FY2025`, `WALMART_FY2026` (`golden_tables.py`); el CSV del BCE congelado de la Tarea 4 (`tests/golden/quotes/USD-ecb.csv`, de 2024-01-02 a 2026-10-20, que cubre los tres ejercicios).
- Produces: `APPLE_EPS_RECENT` y más líneas de `APPLE_FY2025` (`golden_tables.py`).

- [ ] **Step 1: Ampliar el dorado de Apple**

En `tests/golden_tables.py`, sustituye:

```python
    "net_profit_attrib": {2025: "112010"}, "cfo": {2025: "111482"}, "capex_ppe": {2025: "-12715"},
}
KO_FY2025 = {
```

por:

```python
    "net_profit_attrib": {2025: "112010"}, "cfo": {2025: "111482"}, "capex_ppe": {2025: "-12715"},
    "total_current_assets": {2025: "147957"}, "total_current_liabilities": {2025: "165631"},
    "lt_debt": {2025: "78328"},
}
# Diluted EPS of the last two years (the FY2025 10-K prints 7.46, 6.08 and 6.13): the Graham PER
# averages three years, and APPLE_EPS holds 2019-2023.
APPLE_EPS_RECENT = {2025: "7.46", 2024: "6.08"}
KO_FY2025 = {
```

En `tests/golden_tables.py`, sustituye:

```python
    ("AAPL", "net_profit_attrib"): r"^net income$",
```

por:

```python
    ("AAPL", "net_profit_attrib"): r"^net income$",
    ("AAPL", "lt_debt"): r"^term debt$",
    "total_current_assets": r"^total current assets$",
    "total_current_liabilities": r"^total current liabilities$",
```

En `tests/golden_tables.py`, sustituye:

```python
    for ticker, base in (("AAPL", APPLE_FY2025), ("KO", KO_FY2025), ("WMT", WALMART_FY2026)):
```

por:

```python
    for year, value in APPLE_EPS_RECENT.items():
        yield Cell("AAPL", AAPL_CIK, "eps_diluted", year, value, True)
    for ticker, base in (("AAPL", APPLE_FY2025), ("KO", KO_FY2025), ("WMT", WALMART_FY2026)):
```

- [ ] **Step 2 (CONTROLLER-ONLY, red en vivo): releer las cifras nuevas en el informe de origen**

El implementador **no ejecuta este paso**: no usa la red ni abre `~/.config/valor/config.toml`; se detiene aquí y devuelve `NEEDS_CONTROLLER`. El controlador, con el User-Agent de la SEC de Josemi, ejecuta el verificador; la prueba de después no necesita red y la ejecuta cualquiera. Las cadenas fijas de Walmart de la prueba del Step 3 (`HEADERS["WMT"]` y `SPANS["WMT"]`: nombre de la empresa, número de años y fecha de cierre) también son **provisionales**: si el dato congelado de Walmart da otro encabezado o otro tramo, el controlador los corrige a mano en el Step 3 y lo anota.

La fila `Term debt` del balance de Apple aparece dos veces (corriente y no corriente): el valor impreso, 78.328, la distingue.

```bash
.venv/bin/python tools/verify_golden_sources.py
.venv/bin/python -m pytest tests/test_golden_sources.py tests/test_golden_tables.py -q
```

Esperado: `383 cells, 0 not found` y todas las pruebas de esos dos ficheros pasan.

- [ ] **Step 3: Escribir la prueba dorada de las tres empresas**

Fichero `tests/test_golden_peers.py`:

```python
"""Golden tests on the numbers a reader sees: the metric series, Graham's criteria, the peer
table in euros and the report tables, for Apple, Coca-Cola and Walmart (frozen SEC data and the
frozen ECB series of tests/golden/quotes).

Every expected figure is a printed cell of tests/golden_tables.py (re-read in the 10-K by
tools/verify_golden_sources.py), a quotient of them done by hand, or the plain average of the
ECB's daily rates read straight from the CSV, never taken from the engine. The share price of
Apple (200 USD) is an input, given by hand.
"""

import csv
import io
import shutil
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from golden_support import GOLDEN, M, golden_cache, run_offline
from golden_tables import (
    APPLE,
    APPLE_DEBT,
    APPLE_EPS,
    APPLE_EPS_RECENT,
    APPLE_FY2025,
    COCA_COLA,
    COCA_COLA_DEBT,
    KO_FY2025,
    WALMART_FY2026,
)

import valor.quote as market
from valor.fx import parse_ecb
from valor.store import Store

D = Decimal
ECB = GOLDEN / "quotes" / "USD-ecb.csv"
PRICE = D(200)
# the fiscal years the 10-Ks print: Apple's 2025 runs 29-09-2024..27-09-2025, Coca-Cola's is the
# calendar year, Walmart's fiscal 2026 runs 01-02-2025..31-01-2026
SPANS = {"AAPL": (date(2024, 9, 29), date(2025, 9, 27)),
         "KO": (date(2025, 1, 1), date(2025, 12, 31)),
         "WMT": (date(2025, 2, 1), date(2026, 1, 31))}
HEADERS = {"AAPL": "Apple Inc. (2025-09-27; 9 años)", "KO": "COCA COLA CO (2025-12-31; 9 años)",
           "WMT": "Walmart Inc. (2026-01-31; 10 años)"}
PEERS = ("AAPL", "KO", "WMT")
WORLD: dict = {}


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 10, 21, 10, 0, 0, tzinfo=UTC))


def world(capsys, tmp_path):
    """Fetch the three companies into one data directory, once for the whole module."""
    if WORLD:
        return WORLD
    built: dict = {}  # filled completely or not at all: a failure half way must not leave a half world
    for ticker in PEERS:
        shutil.rmtree(tmp_path / "cache", ignore_errors=True)  # each index names only its ticker
        shutil.copytree(golden_cache(ticker), tmp_path / "cache")
        run_offline(capsys, tmp_path, "fetch", ticker, "--years", "12")
    store = Store(tmp_path / "valor.sqlite")
    try:
        store.replace_fx("USD", parse_ecb(ECB.read_bytes()), "2026-10-21")
    finally:
        store.close()  # an open handle would hold SQLite's lock until the end of the session
    built["compare"] = run_offline(capsys, tmp_path, "compare", "AAPL", "KO", "WMT")
    for ticker in ("AAPL", "KO"):
        built[f"metrics_{ticker}"] = run_offline(capsys, tmp_path, "metrics", ticker, "--years", "5")
    # a price given by hand needs its source (`valor quote` refuses it otherwise)
    run_offline(capsys, tmp_path, "quote", "AAPL", "--price", str(PRICE), "--date", "2026-10-20",
                "--currency", "USD", "--source", "Google Finance")
    built["graham"] = run_offline(capsys, tmp_path, "graham", "AAPL")
    built["tables"] = run_offline(capsys, tmp_path, "report-tables", "AAPL", "--peers", "KO", "WMT")
    built["tables_again"] = run_offline(capsys, tmp_path, "report-tables", "AAPL", "--peers", "KO",
                                        "WMT")
    WORLD.update(built)
    return WORLD


def mean_rate(ticker: str) -> Decimal:
    """The plain average of the ECB's daily USD per EUR rates over the fiscal year, read from the
    CSV by hand."""
    first, last = SPANS[ticker]
    rates = [D(r["OBS_VALUE"]) for r in csv.DictReader(io.StringIO(ECB.read_text()))
             if r["OBS_VALUE"] and first <= date.fromisoformat(r["TIME_PERIOD"]) <= last]
    return sum(rates, D(0)) / len(rates)


def row(out, line, index):
    return next(r for r in out["rows"] if r["id"] == line)["values"][index]


def series(out, section, name, year):
    return out["series"][section][name][str(year)]


def q4(figure) -> Decimal:
    return D(figure["value"]).quantize(D("0.0001"))


def es(number, places=1) -> str:
    """A figure the way the Spanish tables print it: dot for thousands, comma for decimals."""
    return f"{D(number):,.{places}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def cell(table: str, label: str, column: str) -> str:
    """The text of one cell of a Markdown table, by row label and column header."""
    lines = [line for line in table.splitlines() if line.startswith("|")]
    header = [c.strip() for c in lines[0].strip("|").split("|")]
    body = next(line for line in lines[2:] if line.startswith(f"| {label} |"))
    return [c.strip() for c in body.strip().strip("|").split("|")][header.index(column)]


# USD millions of the last fiscal year, from the 10-K tables
REVENUE = {"AAPL": D(APPLE_FY2025["revenue"][2025]), "KO": D(KO_FY2025["revenue"][2025]),
           "WMT": D(WALMART_FY2026["revenue"][2026])}
EBIT = {"AAPL": D(APPLE_FY2025["ebit"][2025]), "KO": D(KO_FY2025["ebit"][2025]),
        "WMT": D(WALMART_FY2026["ebit"][2026])}
PROFIT = {"AAPL": D(APPLE_FY2025["net_profit_attrib"][2025]),
          "KO": D(KO_FY2025["net_profit_attrib"][2025]),
          "WMT": D(WALMART_FY2026["net_profit_attrib"][2026])}
# Walmart prints no gross profit: it is revenue less cost of sales
GROSS = {"AAPL": D(APPLE_FY2025["gross_profit"][2025]), "KO": D(KO_FY2025["gross_profit"][2025]),
         "WMT": REVENUE["WMT"] - D(WALMART_FY2026["cost_of_sales"][2026])}


def test_the_peer_table_converts_each_flow_at_the_average_rate_of_that_companys_fiscal_year(
        capsys, tmp_path):
    out = world(capsys, tmp_path)["compare"]
    for index, ticker in enumerate(PEERS):
        first, last = SPANS[ticker]
        for line, table in (("revenue", REVENUE), ("ebit", EBIT), ("net_profit_attrib", PROFIT)):
            got = row(out, line, index)
            assert abs(D(got["value"]) - table[ticker] * M / mean_rate(ticker)) < 1, (ticker, line)
            assert got["mark"] == "Q" and got["notes"] == [f"fx:USD:average {first}..{last}"], (
                ticker, line)
    # the dates the reader sees are the ones of the 10-K covers
    assert [(c["ticker"], c["last_fiscal_year"], c["period_end"]) for c in out["companies"]] == [
        ("AAPL", 2025, "2025-09-27"), ("KO", 2025, "2025-12-31"), ("WMT", 2026, "2026-01-31")]
    assert out["not_covered"] == [] and out["currency"] == "EUR"


def test_the_ratios_of_the_peer_table_are_the_dollar_ones_not_converted(capsys, tmp_path):
    out = world(capsys, tmp_path)["compare"]
    for index, ticker in enumerate(PEERS):
        # 195,201 / 416,161 = 0.4691 for Apple, and so on with each printed pair
        for line, top in (("gross_margin", GROSS[ticker]), ("ebit_margin", EBIT[ticker]),
                          ("net_margin", PROFIT[ticker])):
            got = row(out, line, index)
            assert q4(got) == (top / REVENUE[ticker]).quantize(D("0.0001")), (ticker, line)
            assert got["mark"] == "✓", (ticker, line)  # no market data inside: no Q


def test_without_a_stored_price_the_market_rows_are_empty_and_say_why(capsys, tmp_path):
    out = world(capsys, tmp_path)["compare"]
    for line in ("market_cap", "adjusted_ev", "per", "price_book"):
        for index in range(3):
            got = row(out, line, index)
            assert got["value"] is None and got["mark"] == "—", (line, index)
            assert got["reason"] == "missing_input:price(quote_not_stored)", (line, index)


def test_a_figure_the_filer_stopped_tagging_is_empty_with_its_reason_not_zero(capsys, tmp_path):
    out = world(capsys, tmp_path)["compare"]
    apple = row(out, "interest_cover", 0)  # the FY2025 10-K no longer breaks interest out
    assert apple["value"] is None and apple["mark"] == "—"
    assert apple["reason"] == "missing_input:interest_expense_debt@2025(not_tagged)"
    assert row(out, "interest_cover", 1)["mark"] == "✓"  # Coca-Cola still does
    assert D(row(out, "interest_cover", 1)["value"]) > 8


def test_apple_metric_series_follow_from_the_printed_figures(capsys, tmp_path):
    out = world(capsys, tmp_path)["metrics_AAPL"]
    revenue, cost = D(APPLE["revenue"][2023]), D(APPLE["cost_of_sales"][2023])
    profit = D(APPLE["net_profit"][2023])
    # (383,285 - 214,137) / 383,285 = 0.4413; 96,995 / 383,285 = 0.2531
    assert q4(series(out, "returns", "gross_margin", 2023)) == ((revenue - cost) / revenue).quantize(
        D("0.0001")) == D("0.4413")
    assert q4(series(out, "returns", "net_margin", 2023)) == (profit / revenue).quantize(
        D("0.0001")) == D("0.2531")
    # the return on the average equity of 2022 and 2023: 96,995 / ((62,146 + 50,672) / 2) = 1.7195
    average_equity = (D(APPLE["equity_attrib"][2023]) + D(APPLE["equity_attrib"][2022])) / 2
    assert q4(series(out, "returns", "roe", 2023)) == (profit / average_equity).quantize(
        D("0.0001")) == D("1.7195")
    # 10,959 / 383,285 = 0.0286; sales fell 2.8 %; cash flow less net profit = 13,548
    cfo, capex = D(APPLE["cfo"][2023]), D(APPLE["capex_ppe"][2023])
    assert q4(series(out, "cash", "capex_revenue", 2023)) == (-capex / revenue).quantize(
        D("0.0001")) == D("0.0286")
    assert q4(series(out, "growth", "revenue_yoy", 2023)) == (
        revenue / D(APPLE["revenue"][2022]) - 1).quantize(D("0.0001")) == D("-0.0280")
    assert D(series(out, "cash", "accruals", 2023)["value"]) == (cfo - profit) * M == 13_548 * M
    # simple free cash flow 110,543 - 10,959 = 99,584 and no estimate in it
    simple = series(out, "cash", "fcf_simple", 2023)
    assert D(simple["value"]) == (cfo + capex) * M == 99_584 * M and simple["mark"] == "✓"
    # (383,285 / 274,515) ^ (1/3) - 1 = 0.1177
    assert q4(series(out, "growth", "revenue_cagr3", 2023)) == (
        (revenue / D(APPLE["revenue"][2020])) ** (D(1) / 3) - 1).quantize(D("0.0001")) == D("0.1177")
    # financial debt is the three printed debt rows: 5,985 + 9,822 + 95,281
    debt = sum(D(APPLE_DEBT[name][2023]) for name in
               ("commercial_paper", "term_debt_current", "term_debt_noncurrent"))
    assert debt == 111_088
    assert D(series(out, "solidity", "financial_debt", 2023)["value"]) == debt * M
    # EPS: 7.46 / 6.08 - 1 = 0.2270
    assert q4(series(out, "growth", "eps_diluted_yoy", 2025)) == (
        D(APPLE_EPS_RECENT[2025]) / D(APPLE_EPS_RECENT[2024]) - 1).quantize(D("0.0001")) == D("0.2270")


def test_coca_cola_metric_series_follow_from_the_printed_figures(capsys, tmp_path):
    out = world(capsys, tmp_path)["metrics_KO"]
    # 10,714 / 45,754 = 0.2342 and 45,754 / 43,004 - 1 = 0.0639
    assert q4(series(out, "returns", "net_margin", 2023)) == (
        D(COCA_COLA["net_profit_attrib"][2023]) / D(COCA_COLA["revenue"][2023])).quantize(
        D("0.0001")) == D("0.2342")
    assert q4(series(out, "growth", "revenue_yoy", 2023)) == (
        D(COCA_COLA["revenue"][2023]) / D(COCA_COLA["revenue"][2022]) - 1).quantize(
        D("0.0001")) == D("0.0639")
    # financial debt: loans and notes + current maturities + long-term debt
    for year, mark in ((2022, "✓N"), (2023, "✓J")):
        debt = sum(D(COCA_COLA_DEBT[name][year]) for name in
                   ("loans_and_notes_payable", "current_maturities", "long_term_debt"))
        got = series(out, "solidity", "financial_debt", year)
        assert D(got["value"]) == debt * M, year
        # 2022: one of its inputs is not re-reported by the latest presentation of the year (N);
        # 2023: its long-term debt is tagged with the concept that holds the finance leases inside (J)
        assert got["mark"] == mark, year


def test_graham_on_apple_is_honest_about_a_short_history(capsys, tmp_path):
    out = world(capsys, tmp_path)["graham"]
    by_id = {c["id"]: c for c in out["criteria"]}
    assert (out["passed"], out["covered"], out["failed"], out["unknown"], out["of"]) == (1, 2, 3, 1, 7)
    assert by_id["size"]["verdict"] == "pass"
    revenue_eur = D(by_id["size"]["figures"]["revenue_eur"]["value"])
    assert abs(revenue_eur - REVENUE["AAPL"] * M / mean_rate("AAPL")) < 1
    # 147,957 / 165,631 = 0.8933 < 2, and the long-term debt 78,328 exceeds the net current
    # assets 147,957 - 165,631 = -17,674
    liquidity = by_id["liquidity"]
    assert liquidity["verdict"] == "fail"
    assert liquidity["why"] == "fails:current_ratio>=2,long_term_debt<=net_current_assets"
    assert q4(liquidity["figures"]["current_ratio"]) == (D(147_957) / D(165_631)).quantize(
        D("0.0001")) == D("0.8933")
    assert D(liquidity["figures"]["net_current_assets"]["value"]) == (147_957 - 165_631) * M
    assert D(liquidity["figures"]["long_term_debt"]["value"]) == 78_328 * M
    # nine years of positive profits and dividends are not ten and twenty
    assert by_id["earnings"]["verdict"] == "covered"
    assert by_id["earnings"]["why"] == "covered_9_of_10_years"
    assert by_id["dividends"]["verdict"] == "covered"
    assert by_id["dividends"]["why"] == "covered_9_of_20_years"
    assert by_id["earnings"]["years"] == list(range(2017, 2026))
    assert by_id["eps_growth"]["verdict"] == "unknown"
    assert by_id["eps_growth"]["why"] == "insufficient_history:needs_12_years_has_9"
    # 200 / ((6.13 + 6.08 + 7.46) / 3) = 200 / 6.5567 = 30.50 > 15
    eps = [D(APPLE_EPS[2023]), D(APPLE_EPS_RECENT[2024]), D(APPLE_EPS_RECENT[2025])]
    assert by_id["per"]["verdict"] == "fail"
    assert q4(by_id["per"]["figures"]["per3"]) == (PRICE / (sum(eps) / 3)).quantize(
        D("0.0001")) == D("30.5033")
    assert by_id["price_book"]["verdict"] == "fail"


def test_the_report_tables_are_seventeen_anchored_blocks_and_the_same_every_time(capsys, tmp_path):
    got, again = world(capsys, tmp_path)["tables"], world(capsys, tmp_path)["tables_again"]
    assert got["markdown"] == again["markdown"]
    # the sixteen tables of every report, plus `restatements`: Apple has restated figures (R,
    # `APPLE_RESTATED`), so the table exists and the total is fixed
    assert "restatements" in got["order"] and len(got["order"]) == 17
    assert list(got["tables"]) == got["order"]
    at = -1
    for name in got["order"]:
        opening, closing = f"<!-- valor-table:{name} -->", f"<!-- /valor-table:{name} -->"
        assert got["markdown"].count(opening) == got["markdown"].count(closing) == 1, name
        assert at < got["markdown"].index(opening) < got["markdown"].index(closing), name
        at = got["markdown"].index(closing)
        assert got["tables"][name].startswith(opening) and got["tables"][name].rstrip().endswith(
            closing), name


def test_the_report_tables_print_the_hand_figures_the_way_a_spanish_reader_expects(
        capsys, tmp_path):
    tables = world(capsys, tmp_path)["tables"]["tables"]
    for year in range(2019, 2024):  # every printed cell of the income statement, with its mark
        assert cell(tables["accounts_is"], "Revenue", str(year)) == f"{es(APPLE['revenue'][year])} ✓"
    assert cell(tables["accounts_is"], "Revenue", "2025") == f"{es(APPLE_FY2025['revenue'][2025])} ✓"
    # 96,995 / 383,285 = 25,3 % in 2023 and 112,010 / 416,161 = 26,9 % in 2025
    margin = tables["metrics_returns"]
    assert cell(margin, "Margen neto", "2023") == (
        f"{es(D(APPLE['net_profit'][2023]) / D(APPLE['revenue'][2023]) * 100)} % ✓")
    assert cell(margin, "Margen neto", "2025") == (
        f"{es(PROFIT['AAPL'] / REVENUE['AAPL'] * 100)} % ✓")
    # the last twelve months, from the 9-month, annual and prior 9-month printed columns
    for label, millions in (("Ventas", 466_823), ("Beneficio bruto", 227_123),
                            ("EBIT", 154_859), ("Beneficio atribuible", 128_930),
                            ("Caja operativa", 146_724), ("Capex", 10_041),
                            ("FCF antes de la separación", 136_683)):
        assert cell(tables["latest_ltm"], label, "LTM") == f"{es(millions)} ✓", label
    assert cell(tables["market"], "PER (BPA 2025)", "Valor") == (
        f"{es(PRICE / D(APPLE_EPS_RECENT[2025]))}x Q")  # 200 / 7.46 = 26,8x
    summary = tables["summary_figures"]
    assert cell(summary, "Cobertura de intereses", "Valor") == "— [1]"
    assert "- [1] missing_input:interest_expense_debt@2025(not_tagged)" in summary
    assert tables["graham"].count("| Cumple (cubierto) |") == 2
    assert "| Desconocido |" in tables["graham"]


def test_the_report_comparison_shows_the_euro_figures_of_the_hand_calculation(capsys, tmp_path):
    compare = world(capsys, tmp_path)["tables"]["tables"]["compare"]
    for ticker in PEERS:
        assert cell(compare, "Ventas", HEADERS[ticker]) == (
            f"{es(REVENUE[ticker] / mean_rate(ticker))} Q"), ticker
        assert cell(compare, "Margen bruto", HEADERS[ticker]) == (
            f"{es(GROSS[ticker] / REVENUE[ticker] * 100)} % ✓"), ticker
    # nothing is stored for the peers' prices: their market rows say so instead of a number
    assert cell(compare, "PER", HEADERS["KO"]) == "— [1]"
    assert "- [1] missing_input:price(quote_not_stored)" in compare
```

- [ ] **Step 4: Ver pasar la prueba**

Las implementaciones ya están (Tareas 7 a 14): esta prueba no tiene rojo propio, la fuerza de cada comprobación se demuestra con las mutaciones del paso 6.

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_golden_peers.py -q
.venv/bin/ruff check tests
```

Esperado: `10 passed` y `All checks passed!`.

- [ ] **Step 5: Ver pasar la suite entera**

Ejecuta:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1661 passed` y `All checks passed!`.

- [ ] **Step 6: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 19
file = "src/valor/metrics/eur.py"
old = '    start = date.fromisoformat(before) + timedelta(days=1) if before else stop - timedelta(days=364)'
new = '    start = stop - timedelta(days=364)'
tests = ["tests/test_golden_peers.py"]
note = "the fiscal year of the average rate is always 364 days back, not the day after the previous balance sheet"

[[mutation]]
task = 19
file = "src/valor/compare.py"
old = '        "net_profit_attrib": flow(g.v("net_profit_attrib", last)),'
new = '        "net_profit_attrib": g.v("net_profit_attrib", last),'
tests = ["tests/test_golden_peers.py"]
note = "the profit of the peer table is left in dollars"

[[mutation]]
task = 19
file = "src/valor/metrics/graham.py"
old = '    elif len(years) >= need:'
new = '    elif len(years) >= 1:'
tests = ["tests/test_golden_peers.py"]
note = "nine years of dividends pass the twenty-year criterion"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 19
```

Esperado: `KILLED   task 19: the fiscal year of the average rate is always 364 days back, not the day after the previous balance sheet` y ninguna línea que empiece por SURVIVED ni por BROKEN; las tres mutaciones salen KILLED.

- [ ] **Step 7: Commit**

Ejecuta:

```bash
git add tests/golden_tables.py tests/golden/SOURCES.md tests/test_golden_peers.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test: metrics, Graham, peer table and report tables on real Apple, Coca-Cola and Walmart data"
```

---

### Task 20: la lista final de líneas del plan de cuentas y su tabla de comprobaciones

La hoja de ruta del Plan 1 promete para el Plan 2 «la lista final de líneas (hoy 84) y la tabla de comprobaciones por línea». El Plan 2 la deja en **89 líneas** (cuatro de la deuda a corto plazo en la Tarea 1 y `cash_disposal_group`, el efectivo de un grupo en venta, en la 16), y los datos del plan de cuentas y del mapeo cambiaron de contenido tras la versión `2026.2`: la versión pasa a `2026.3`, porque el informe de `fetch` la guarda (`chart_version`, `mapping_version`) y una base de datos cargada con otra versión debe poder reconocerse.

Lo que esta tarea fija, con una prueba que falla si alguien lo deja desactualizado:

| Qué | Cómo se prueba |
|---|---|
| El plan de cuentas son exactamente 89 líneas, y una tabla escrita a mano da a cada una su **papel** | la tabla y el plan de cuentas tienen las mismas claves |
| Qué identidades contables comprueban cada línea | la columna de identidades de la tabla coincide con los términos de `identities(mapping)` |
| Quién lee cada línea: `metric` (las métricas, `compare`, `latest` o el informe), `support` (solo `derive`, la base contable o la integridad) o `display` (se guarda y se enseña en `accounts`, y la lee el agente en el Plan 4, pero ninguna métrica la usa) | un recorrido del código fuente: la línea citada entre comillas en el grupo que la tabla dice, y en ningún otro |
| Las líneas sin candidato US GAAP son cuatro, cada una con el plan que las rellena | el conjunto exacto y su dueño |

Decisiones fuera de la spec (anotadas en el plan):

1. **Las 89 líneas se quedan**: ninguna se retira, porque las 27 de papel `display` son el material de la asignación de capital (adquisiciones, recompras, dividendos, dilución) que la spec manda mirar en el análisis cualitativo, y quitarlas obligaría a volver a descargar para el Plan 4.
2. **El papel se averigua leyendo el código, no se declara**: la prueba busca el identificador entre comillas (`"cfo"`, `"cfo@`) en los módulos. Si alguien empieza a usar una línea `display`, la prueba falla y obliga a cambiar la tabla, que es el sitio donde se anota quién depende de qué.
3. **Las cuatro líneas sin candidato US GAAP no son un fallo**: US GAAP no tiene un concepto único para ellas (`amort_other`, `other_finance_costs`, `provisions`, `client_funds_obligations`); las rellena el mapeo IFRS del Plan 5 (la última se prueba con Pluxee en el Plan 7). Una línea que ninguna métrica lee y sin candidato sería un hueco; aquí las métricas que las usan (`amort_other` en el capex de mantenimiento, `client_funds_obligations` en la deuda financiera) ya dicen `missing` con su motivo.

**Files:**
- Create: `tests/test_chart_closure.py`
- Modify: `src/valor/data/chart.toml`, `src/valor/data/mapping_us_gaap.toml`, `tests/test_chart.py`, `README.md`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `load_us_gaap`, `Chart`, `Mapping.candidates` (`chart.py`); `identities` (`integrity.py`); el código de `src/valor/`.
- Produces: `chart.version == mapping.version == "2026.3"`; `ROLES` en `tests/test_chart_closure.py`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_chart.py`, sustituye:

```python
def test_the_chart_is_closed_for_the_metrics_at_version_2026_2():
    chart, mapping = load_us_gaap()
    assert chart.version == mapping.version == "2026.2"
```

por:

```python
def test_the_chart_is_closed_for_the_metrics_at_version_2026_3():
    chart, mapping = load_us_gaap()
    assert chart.version == mapping.version == "2026.3"
```

Fichero `tests/test_chart_closure.py`:

```python
"""The final list of lines of the chart and the checks that apply to each.

``ROLES`` is written by hand: the role of a line (who reads it) and the accounting identities
that run on it. The tests read the engine and fail when the table is out of date, so a new
consumer of a line cannot appear without this table saying so.
"""

import re
from pathlib import Path

import valor
from valor.chart import load_us_gaap
from valor.integrity import identities

# role: "metric" = read by the metrics, compare, latest or the report; "support" = read only by
# derive, the accounting basis or the identities; "display" = stored and shown in `accounts`,
# read by nothing else (the agent reads it in plan 4). Then the identities that run on the line.
ROLES = {
    "revenue": ("metric", ("is_gross_profit",)),
    "cost_of_sales": ("support", ("is_gross_profit",)),
    "gross_profit": ("metric", ("is_gross_profit",)),
    "sga": ("display", ()),
    "rnd": ("display", ()),
    "dep_ppe": ("metric", ()),
    "dep_rou": ("metric", ()),
    "amort_acquired_intangibles": ("metric", ()),
    "amort_other": ("metric", ()),
    "da_total": ("metric", ()),
    "other_operating": ("display", ()),
    "ebit": ("metric", ()),
    "interest_expense_debt": ("metric", ()),
    "lease_interest": ("metric", ()),
    "other_finance_costs": ("display", ()),
    "finance_income": ("display", ()),
    "associates_share": ("display", ()),
    "pretax_profit": ("metric", ()),
    "income_tax": ("metric", ()),
    "discontinued_ops": ("display", ()),
    "net_profit": ("metric", ()),
    "minorities_pl": ("support", ()),
    "net_profit_attrib": ("metric", ()),
    "eps_basic": ("display", ()),
    "eps_diluted": ("metric", ()),
    "shares_basic": ("display", ()),
    "shares_diluted": ("metric", ()),
    "dps": ("metric", ()),
    "cash": ("metric", ()),
    "liquid_investments": ("metric", ()),
    "marketable_current": ("metric", ()),
    "marketable_noncurrent": ("metric", ()),
    "restricted_cash": ("display", ()),
    "client_funds_assets": ("metric", ()),
    "trade_receivables": ("display", ()),
    "inventories": ("display", ()),
    "other_current_assets": ("display", ()),
    "total_current_assets": ("metric", ()),
    "ppe_net": ("metric", ()),
    "ppe_gross": ("display", ()),
    "rou_assets": ("display", ()),
    "goodwill": ("metric", ()),
    "other_intangibles": ("metric", ()),
    "associates_investments": ("metric", ()),
    "other_noncurrent_assets": ("support", ()),
    "total_assets": ("metric", ("bs_balance",)),
    "trade_payables": ("display", ()),
    "st_debt": ("metric", ()),
    "commercial_paper": ("support", ()),
    "st_borrowings_total": ("support", ()),
    "st_borrowings_other": ("support", ()),
    "lt_debt_current": ("support", ()),
    "lease_current": ("metric", ()),
    "other_current_liabilities": ("support", ()),
    "total_current_liabilities": ("metric", ()),
    "lt_debt": ("metric", ()),
    "lease_noncurrent": ("metric", ()),
    "pension_deficit": ("metric", ()),
    "provisions": ("display", ()),
    "other_noncurrent_liabilities": ("support", ()),
    "client_funds_obligations": ("metric", ()),
    "total_liabilities": ("metric", ("bs_liabilities_equity", "bs_liabilities_equity_no_minorities")),
    "temporary_equity": ("metric", ("bs_liabilities_equity", "bs_liabilities_equity_no_minorities")),
    "equity_attrib": ("metric", ("bs_equity_split", "bs_liabilities_equity_no_minorities")),
    "minorities_bs": ("metric", ("bs_equity_split",)),
    "total_equity": ("metric", ("bs_equity_split", "bs_liabilities_equity")),
    "total_liabilities_and_equity": (
        "support", ("bs_balance", "bs_liabilities_equity", "bs_liabilities_equity_no_minorities")),
    "shares_issued": ("display", ()),
    "treasury_shares": ("display", ()),
    "cfo": ("metric", ("cf_net_change",)),
    "sbc": ("metric", ()),
    "capex_ppe": ("metric", ()),
    "capex_intangibles": ("metric", ()),
    "acquisitions": ("display", ()),
    "disposals": ("display", ()),
    "other_investing": ("display", ()),
    "cfi": ("support", ("cf_net_change",)),
    "dividends_paid": ("metric", ()),
    "buybacks": ("display", ()),
    "share_issuance": ("display", ()),
    "debt_issued": ("display", ()),
    "debt_repaid": ("display", ()),
    "lease_principal_paid": ("metric", ()),
    "interest_paid": ("display", ()),
    "cff": ("support", ("cf_net_change",)),
    "fx_effect": ("support", ("cf_net_change",)),
    "net_change_cash": ("support", ("cf_cash_roll", "cf_net_change")),
    "cash_cf": ("support", ("cf_cash_roll",)),
    "cash_disposal_group": ("support", ("cf_cash_roll",)),
}

# Lines without a US GAAP candidate, and the plan that fills each one. (The US GAAP totals of
# interest are candidates of ``interest_expense_debt``, not of ``other_finance_costs``.)
NO_US_CANDIDATE = {
    "amort_other": "plan 5: IFRS mapping",
    "other_finance_costs": "plan 5: IFRS mapping (total finance costs)",
    "provisions": "plan 5: IFRS mapping",
    "client_funds_obligations": "plan 5: IFRS mapping, proved with Pluxee in plan 7",
}

SRC = Path(valor.__file__).parent
READERS = ("analysis.py", "compare.py", "latest.py", "report.py")
SUPPORTERS = ("derive.py", "basis.py", "integrity.py")


def source_of(names):
    return {name: (SRC / name).read_text() for name in names}


def quoted(line_id: str, texts: dict[str, str]) -> bool:
    """The line is named between quotes (a key, or the start of ``"line@year"``) in some file."""
    pattern = re.compile(r"[\"']" + re.escape(line_id) + r"[\"'@]")
    return any(pattern.search(text) for text in texts.values())


def test_the_table_names_exactly_the_89_lines_of_the_chart():
    chart, _ = load_us_gaap()
    assert len(chart.lines) == 89
    assert set(ROLES) == {line.id for line in chart.lines}


def test_the_identities_of_each_line_are_the_ones_the_engine_runs():
    _, mapping = load_us_gaap()
    run: dict[str, set[str]] = {}
    for identity in identities(mapping):
        for _, line, _ in identity.terms:
            run.setdefault(line, set()).add(identity.id)
    assert {line: set(found) for line, (_, found) in ROLES.items() if found} == run


def test_the_role_of_each_line_matches_who_reads_it():
    readers = source_of([*READERS, *(f"metrics/{p.name}" for p in (SRC / "metrics").glob("*.py"))])
    supporters = source_of(SUPPORTERS)
    for line_id, (role, _) in ROLES.items():
        read = quoted(line_id, readers)
        supported = quoted(line_id, supporters)
        found = "metric" if read else "support" if supported else "display"
        assert found == role, (line_id, role, found)


def test_the_lines_without_a_us_gaap_candidate_are_four_and_each_has_an_owner():
    chart, mapping = load_us_gaap()
    empty = {line.id for line in chart.lines if not mapping.for_line(line.id)}
    assert empty == set(NO_US_CANDIDATE)
    assert all(owner.startswith("plan ") for owner in NO_US_CANDIDATE.values())
```

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_chart.py tests/test_chart_closure.py -q
```

Esperado: `1 failed` (la prueba de la versión: `AssertionError` y `'2026.2' == '2026.3'`); el resto de `tests/test_chart.py` y de `tests/test_chart_closure.py` pasa.

- [ ] **Step 2: Subir la versión**

En `src/valor/data/chart.toml`, sustituye:

```toml
version = "2026.2"
```

por:

```toml
version = "2026.3"
```

En `src/valor/data/mapping_us_gaap.toml`, sustituye:

```toml
version = "2026.2"
```

por:

```toml
version = "2026.3"
```

Ejecuta:

```bash
.venv/bin/python -m pytest tests/test_chart.py tests/test_chart_closure.py -q
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: ningún fallo en los dos ficheros, `1665 passed` en la suite entera y `All checks passed!`.

- [ ] **Step 3: Poner al día el README**

En `README.md`, sustituye:

```
    valor status

JSON on stdout. Exit codes: 0 ok, 1 error, 2 ambiguous company, 3 out of scope.
```

por:

```
    valor status

    valor fx USD GBP                                    # ECB daily rates, stored (no key needed)
    valor quote AAPL --price 200 --date 2026-10-20 --currency USD --source "Google Finance"   # a price you give, marked manual
    valor metrics AAPL --years 10                       # returns, cash, solidity, growth, per share
    valor graham AAPL                                   # the seven defensive criteria
    valor latest AAPL                                   # quarter, year to date, last twelve months
    valor compare AAPL KO WMT                           # side by side in euros
    valor report-tables AAPL --peers KO WMT             # every table of the report, in Markdown

`valor quote` without `--price` needs an Alpha Vantage key (`VALOR_ALPHAVANTAGE_KEY`, or a top-level
`alpha_vantage_key` in `~/.config/valor/config.toml`; never print it) and covers US tickers of one
to five letters. The price is the **close of the last completed session** with its date (from the
daily series, `outputsize=compact`; if the free plan refuses that endpoint, the previous close of
the quote endpoint, said in the notes), never the intraday price. A single source is `single_source`
at most and gives no quote: read the close of that date on an **independent** source (Google
Finance or your broker) and give it with `--price`, `--date`, `--currency` and `--source`; the
quote is what you typed, if it is within 1 % of Alpha Vantage's close for the same date and
currency. The help text never prints Alpha Vantage's figure, so that confirming is not copying.
Whether the free plan serves the daily series has not been confirmed with a real free key: the
first live `valor quote` settles it. The data is for personal use only and nothing it returns is
published; none of the sources is tied to an adviser, a bank or a broker. Spanish, French and
Dutch listings have no quote (`quote: null`): market ratios say `missing_input:price`, they are
never filled in.

JSON on stdout. Exit codes: 0 ok, 1 error, 2 ambiguous company, 3 out of scope.
```

En `README.md`, sustituye:

```
`interim`, apart from the ten years; nothing is derived or annualised from them yet.
```

por:

```
`interim`, apart from the ten years; `valor latest` derives the quarter as the nine months less the
six (on the same basis only), adds up the last twelve months, and nothing is ever annualised.
```

En `README.md`, sustituye:

```
Plan 2: metrics (`missing:insufficient_history`), `valor latest` with LTM and the derived quarter,
quotes and FX, Graham, `compare`, `report-tables` (still SEC only); the quote sources are chosen in
`docs/decisions/0001-quote-sources.md`. Plan 3: `render-note`, `check-note`, web snapshots, the PDF
```

por:

```
Plan 2 is done for SEC companies (metrics, `valor latest`, quotes and FX, Graham, `compare`,
`report-tables`); the quote sources are chosen in `docs/decisions/0001-quote-sources.md`.
Plan 3: `render-note`, `check-note`, web snapshots, the PDF
```

En `README.md`, sustituye (el texto real sigue después de `analysed` con `; spelled-out numbers in
inline XBRL`, así que el ancla no incluye el punto):

```
first part and the balance identity says `not_checked` instead of failing; operating leases are not
charted; interim figures are stored, not analysed
```

por:

```
first part and the balance identity says `not_checked` instead of failing; operating leases are not
charted (plan 2 adds the variants "with leases" beside the plain figures, never in place of them);
interim figures are stored, and plan 2 reads them in `valor latest`
```

En `README.md`, sustituye:

```
(Coca-Cola's `lt_debt` 2023)
```

por:

```
(Coca-Cola's `lt_debt` 2023, until plan 2 mapped `LongTermDebtAndCapitalLeaseObligations`)
```

En `README.md`, sustituye (el cierre del párrafo de límites del Plan 1; el párrafo nuevo va después de
él y antes de `## Decisions and plans`, no dentro de la frase):

```
Walmart's measured residuals (lease conflict FY2019, cash-roll gap FY2021–22, no `Liabilities`, no
consolidated net profit) are reported as such and left to Plan 2.
```

por:

```
Walmart's measured residuals (lease conflict FY2019, cash-roll gap FY2021–22, no `Liabilities`, no
consolidated net profit) are reported as such; plan 2 derives its total liabilities and its
consolidated net profit and closes the cash roll with the cash of a disposal group, and only the
lease conflict of FY2019 remains.

Known limits of plan 2: the chart has 89 lines (`tests/test_chart_closure.py` says who reads each
one) and four of them have no US GAAP candidate yet (IFRS, plan 5); the interest cover falls back to
the totals of interest that US GAAP tags (`InterestExpenseNonoperating`, `InterestAndDebtExpense`,
mark J) but not yet to the total finance costs of IFRS (plan 5); the per-share ratios are refused
when the cover share count does not agree with the last annual report (a ratio of 1.4 or more), but
a split after the last filed document, or a smaller one, is not seen; a table whose years cross 2018
carries a note about ASC 606 but the figures are not adjusted (plan 4); the standard deviation of the
stability table is the sample one (n - 1), because 3 to 10 years are a sample of the company's
history; the metrics carry the marks of the figures they are computed from (`R`, `G`, `S`, `N` and
`J` travel; `Q` marks a market figure; `M` an average across a change of accounting basis); the
report tables are in Spanish while the line labels of the chart are in English.
```

Ejecuta:

```bash
grep -c "Known limits of plan 2" README.md
```

Esperado: `1`.

- [ ] **Step 4: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml

[[mutation]]
task = 20
file = "src/valor/integrity.py"
old = '        cash_flow.append((1, "fx_effect", 0))'
new = '        pass'
tests = ["tests/test_chart_closure.py"]
note = "the net change in cash identity forgets the FX effect"

[[mutation]]
task = 20
file = "src/valor/data/chart.toml"
old = 'version = "2026.3"'
new = 'version = "2026.2"'
tests = ["tests/test_chart.py"]
note = "the chart goes back to the old version"
```

Ejecuta:

```bash
.venv/bin/python tools/mutate.py --task 20
```

Esperado: `KILLED   task 20: the net change in cash identity forgets the FX effect` y `KILLED   task 20: the chart goes back to the old version`.

- [ ] **Step 5: Aceptación del plan**

La suite entera no usa nunca la red; las pruebas doradas se exigen con `VALOR_REQUIRE_GOLDEN=1`.

Ejecuta:

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Esperado: `1665 passed` y `All checks passed!` (1149 de base más las pruebas que añaden las Tareas 1 a 20; véase «Cómo se cuentan las pruebas»).

Todas las mutaciones de este plan (`tools/mutations.toml` solo contiene las del Plan 2; las 56 filas de la Task 19 del Plan 1 son una tabla que se ejecutó a mano y no se migran).

Ejecuta:

```bash
.venv/bin/python tools/mutate.py > /tmp/mutaciones.txt; echo "salida=$?"
grep -c '^KILLED' /tmp/mutaciones.txt
grep -cE '^(SURVIVED|BROKEN)' /tmp/mutaciones.txt
```

Esperado: `salida=0`, luego `174` y luego `0`: las 174 mutaciones de `tools/mutations.toml` mueren (la herramienta sale con 1 en cuanto una sobrevive o no se puede aplicar, así que una superviviente en medio no pasa desapercibida). Esa cifra es la de la suma de las entradas por tarea de este plan; si una tarea añade o quita una, se cambia aquí.

- [ ] **Step 6: Commit**

Ejecuta:

```bash
git add tests/test_chart_closure.py tests/test_chart.py src/valor/data/chart.toml src/valor/data/mapping_us_gaap.toml README.md tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: final chart of 89 lines with a table of roles and checks, version 2026.3"
```

---

## Lo que este plan deja fuera, y quién lo recoge

| Pendiente | Motivo | Plan que lo posee |
|---|---|---|
| Símbolos de Alpha Vantage para Reino Unido y Alemania y comprobación de peniques (GBX) frente a libras | necesita clave y una comprobación en vivo | 5 |
| Símbolos de clases de acciones (`BRK-B`) y resolución del recuento con varias clases (`cover_count` no resuelto) | depende de la fuente de cada emisor | 5 |
| Segunda fuente de cotización (la regla de dos fuentes ya está implementada y probada) | no hay una segunda fuente permitida | 5 |
| Equivalente IFRS de `BROAD_CAPEX` y cobertura de intereses sobre el total de *costes financieros* de IFRS (en US GAAP los dos totales de intereses ya son candidatos J, Task 15) | en IFRS el total mezcla intereses, diferencias de cambio y otros, y el concepto es otro | 5 |
| Variante del EV con los fondos de clientes corrientes y no corrientes por separado, y su asignación en Pluxee | exige el mapeo ESEF | 5 y 7 |
| Cobertura de pares en ESEF | depende de la ingesta ESEF | 5 |
| Decisión `0002` operativa: no fiarse del `period_end` de la API; el cierre es el último fin entre los contextos de duración de 300 días o más | ingesta ESEF | 5 |
| Informes intermedios de la UE y pares en PDF | formatos fuera de la SEC | 6 |
| Cambios de base contable que no se ven por etiquetas (ASC 606 y otros): el registro por empresa, la bandera `basis_break` en las cifras y la lectura de si hubo ajuste | necesitan lectura de la nota; este plan solo pone el **aviso visible** en las tablas cuyos años cruzan 2018 (Task 14) | 4 |
| Ficha de la cotización del informe con las condiciones de uso (cierre de sesión completada, fuente independiente de la confirmación con su fecha, sin vínculo con asesor, banco ni bróker, uso personal) | es del informe; los datos ya están en `detail.confirmation` y `detail.sources` (Task 4) | 3 |
| La nota citada del informe que reexpresa una cifra | lectura de la nota por la skill; aquí se da el informe (`restated_in`) y el valor original (tabla `restatements`, Task 14) | 4 |
| Traducción al español de las etiquetas del plan de cuentas | presentación del informe | 4 |
| Anclas de las tablas consumidas por `check-note` | verificación de la nota escrita | 3 |
| Pluxee de punta a punta | es la empresa española del caso real | 7 |

Cobertura de las promesas de la hoja de ruta del Plan 1 a este plan: `missing:insufficient_history` (Task 6), trimestre derivado 9M − 6M, nunca anualizar e identidades del intermedio (Tasks 12 y 18), registro de cambios de base de US GAAP (Task 3), reglas de suma de la deuda (Task 1; los fondos de clientes corrientes y no corrientes, diferidos), los fondos de clientes no son deuda (Tasks 7 y 10), arrendamientos operativos (decisión 15; la prueba de las 89 líneas de la Task 20 la fija), la prueba cíclica (Task 17, Micron), el cruce con los splits y la negativa por acción (Tasks 4 y 10), las partes del capital temporal (Task 17) y la lista final con su tabla de comprobaciones (Task 20).

## Autorrevisión

**Cobertura de la spec.** Las métricas de la spec (rentabilidades, flujo de caja, solidez, crecimiento, por acción, mercado) están en las Tasks 7 a 10 y 15; las divisas del BCE en la 5 y en la 11 (conversión); los siete criterios de Graham en la 11; `latest` en la 12 y la 18; `compare` en la 13 y la 19; las tablas del informe (con el aviso de ASC 606, las reexpresiones y la estabilidad) en la 14; la cotización en la 4; los totales de intereses de US GAAP como candidatos J en la 15. Quedan diferidos y nombrados en la tabla anterior: la segunda fuente de cotización, los símbolos fuera de EE. UU., la cobertura de intereses sobre el total de costes financieros de IFRS y todo lo que es ESEF o PDF.

**Marcadores.** Revisado con `grep` el fichero entero: no hay `TBD`, `TODO`, `...` como código, «similar a la tarea N» ni «añade el tratamiento de errores adecuado». Cada paso de código lleva el código completo, y cada paso de ejecución lleva el comando exacto con la línea `Esperado:` (los recuentos de la suite salen de la cuenta de «Cómo se cuentan las pruebas»).

**Consistencia de tipos y nombres.** Las interfaces de cada tarea se rehicieron contra el código que dejan las anteriores al ejecutar el plan de principio a fin: `Val`, `Grid` y `calc` (Task 6), `FxBook`, `Rate` y `convert` (5), `QuoteRow` y el esquema v2 (4), `build_market` y `price_book` (10), `flow_eur` y `balance_eur` (11), `analysis` (10), `latest` (12). Los nombres del Plan 1 se usan tal cual; las desviaciones (84 → 89 líneas, las derivaciones de `derive` y la ampliación de `marks.py`) están en «Decisiones» y en «Estado tras el Plan 1».

**Review Focus.** Las seis entradas apuntan a pruebas que existen con ese nombre exacto, en la tarea que se indica (comprobado con `grep` sobre este fichero). Que fallan antes de su implementación y pasan después, y que las 174 mutaciones de `tools/mutations.toml` mueren (`KILLED`), se demostró en la primera redacción y, para las filas de las tareas 10 a 14, en la revalidación de 2026-10-22; el resto lo repite el implementador al ejecutar cada tarea y el controlador al final (Task 20).

**Decidido por Josemi el 2026-10-21 y recogido en el plan.** Acepta una sola fuente de cotización (Alpha Vantage) con confirmación a mano, siempre que la cotización sea correcta: cierre de la última sesión completada, con su fecha, confirmado contra una fuente independiente (Google Finance o su bróker) sin copiar la cifra de Alpha Vantage. Ninguna fuente tiene vínculo con un asesor, un banco ni un bróker suyo, y el uso es personal. (Decisión 1, Task 4 y `docs/decisions/0001-quote-sources.md`.)

**Cuestiones abiertas para Josemi.** (1) Si tiene o saca una clave gratuita de Alpha Vantage y la deja en `~/.config/valor/config.toml` como `alpha_vantage_key` (sin pegarla en ningún chat); (2) si `TIME_SERIES_DAILY` con `outputsize=compact` va de verdad en su plan gratuito: el primer `valor quote` real lo dice y, si no, la orden cae sola al cierre previo de `GLOBAL_QUOTE`; (3) lo que cuesta fiarse de la cotización: sin clave, `valor quote` lo dice y los ratios con precio salen como hueco con motivo.
