# Revisión A del Plan 5 (cabecera y Tasks 1 a 10)

Plan: `docs/superpowers/plans/2026-10-31-value-analyst-plan5-esef.md` (rama `feat/plan5-plan`, cabeza `6f576ec`, base `2713d3c`). Ámbito: líneas 1-118 y Tasks 1-10. Copia de trabajo en `/home/user/tmp-revA/work` (desprendida en `2713d3c`, una confirmación por tarea). No se tocó `/home/user/value-analyst`.

## Veredicto: APROBADO CON CAMBIOS

La mecánica es impecable. Las diez tareas se aplicaron literalmente, en orden, con un aplicador estricto (un ancla que no aparece exactamente una vez aborta). Los anclajes coinciden, las pruebas nuevas fallan antes con el error que el plan dice y pasan después con la cifra que el plan dice, `ruff` sale limpio, las 52 filas de mutación `p5-1`…`p5-10` tienen su `old` exactamente una vez y mueren todas, y la suite entera pasa con `VALOR_REQUIRE_GOLDEN=1`. No hay red oculta en las pruebas de estas tareas. No encuentro nada bloqueante.

El diseño sigue la spec y las decisiones 0002/0005/0006/0008 (sección «Lo que comprobé»). Los cambios que pido son pruebas que dejan pasar implementaciones equivocadas (mutantes que sobreviven), un riesgo real del fin de ejercicio con periodos plurianuales y algunas precisiones. Nada obliga a rehacer una tarea.

Recuento: 0 bloqueantes, 4 importantes, 7 menores.

## Hallazgos

### 1. [importante] Task 3 (líneas 1518-1519, 1543-1546; decisión 3 en la 1095): el fin de ejercicio acepta periodos plurianuales
`fiscal_end = max(durations)` con duraciones de «300 días o más», sin tope, y cuenta también los hechos dimensionales (a propósito, para los informes de la matriz). Un solo hecho dimensional con un periodo de varios años (el periodo de evaluación de un plan de incentivos a tres años, una opción con vencimiento posterior) desplaza el ejercicio y su etiqueta, y con él todo el informe.

Evidencia (ejecutado sobre la copia, informe de 2025 con un hecho `NumberOfInstrumentsGranted` dimensional de `2025-01-01` a `2027-12-31`):
```
read_report(...).fiscal_end, .fiscal_year  ->  2027-12-31 2027
```
La decisión 0002 midió 31/31 sobre ficheros reales, pero eso no cubre un informe con un plan a varios años. La Task 21 lo detectaría solo en esos tres emisores.

Enmienda: limitar la ventana a un ejercicio, por ejemplo `ANNUAL_FLOOR_DAYS <= días <= ANNUAL_CEIL_DAYS` con `ANNUAL_CEIL_DAYS = 400` (52/53 semanas y ejercicios largos tras un cambio de cierre caben). Añadir en `tests/test_esef_report.py` una prueba con el hecho plurianual del ejemplo (`fiscal_end` sigue siendo el de la ventana normal) y una fila de mutación que quite el techo. Si el plan quiere conservar los periodos más largos como error explícito, que `read_report` los cuente en `unreadable` en lugar de usarlos.

### 2. [importante] Task 2 (líneas 975-982 del plan; ancla `if own and line.id in note_only`): la guarda `own` no la prueba ninguna prueba
Sobreviven dos mutantes que ni `test_normalise_ifrs.py` ni las filas `p5-2` detectan (la fila 1 sustituye por `False`, no quita `own`):
```
-  if own and line.id in note_only:            ->  if line.id in note_only:                    7 passed
-  _other_units(...) if own else []            ->  _other_units(...)                           7 passed
```
Con cualquiera de ellos, un año anterior al primer informe (que debe ser `no_filing_for_year`) saldría `note_only` u `other_currency`: se inventaría un hueco de notas para un año que no existe, justo lo que la regla «Una línea sin informe no es una línea de notas» quiere evitar, y `insufficient_history`/`no_filing_for_year` dejarían de reconocerse.

Enmienda: en `tests/test_normalise_ifrs.py` una prueba con `years=3` sobre `two_reports()` (el año 2023 no tiene informe) que afirme `by_line(result, 2023)["lease_interest"].reason == NO_FILING_FOR_YEAR` y que un `revenue` de 2023 sin informe tampoco sea `other_currency`; dos filas de mutación (`if line.id in note_only:` y quitar `if own else []`).

### 3. [importante] Task 4 (líneas 2111-2113 y la prueba 1858-1874): el desempate por `date_added` no está probado
La decisión 0002 y la decisión 2 de la tarea dicen «mayor número de reenvío y después la subida más reciente». La prueba de gemelos de jurisdicción usa GB (añadido el 1 de marzo) y NL (2 de marzo), y NL también gana alfabéticamente por `filing_id`. Evidencia: quitar `pair[0].date_added` de la clave de orden deja pasar los 24 tests.
```
sort key (variant, date_added, filing_id) -> (variant, filing_id)    24 passed
```
Enmienda: invertir las fechas en esa prueba (GB subido después de NL, `date_added` de GB posterior) y afirmar que gana GB; y una fila `p5-4` que quite `date_added` de la clave.

### 4. [importante] Task 3 (líneas 1548-1550, 1524, 1329-1335): la detección del informe de la matriz es solo heurística y tiene un hueco
Dos problemas de la misma pieza.
- (a) El hueco real: un informe de solo la matriz que no tiene estados consolidados puede no usar el eje `ConsolidatedAndSeparateFinancialStatementsAxis` (no hace falta distinguirlo de nada) y etiquetar `ifrs-full:Assets` sin dimensión. `has_balance` lo daría por consolidado y se usaría como el del grupo. La spec dice «the filing's entity and report type say which»; el plan solo usa la entidad (LEI) y la presencia del eje. No hay ninguna otra defensa en las Tasks 3, 4 ni 11 (de mi ámbito).
- (b) Defecto menor de la heurística: el eje se busca con el literal `"ifrs-full:..."` (líneas 1401-1402, 1524), mientras que el propio lector declara que el prefijo se lee por espacio de nombres. Con un documento que llama `ifrs` a la taxonomía, un informe de la matriz sale `untagged` y no `parent_only`. Evidencia (ejecutado):
```
documento con prefijo "ifrs", hechos con ifrs:ConsolidatedAndSeparateFinancialStatementsAxis=ifrs:SeparateMember  ->  kind = untagged
```
Los dos se descartan, así que no cambia ninguna cifra, pero el motivo que se dice es incorrecto.
Enmienda: (b) resolver el eje y el miembro con el mapa `names` (`_concept`) antes de compararlos. (a) declarar el límite en la docstring de `read_report` y en «Lo que este plan deja fuera», y hacer que la Task 21 compruebe en los tres emisores que el informe elegido por año es el del grupo (la cifra de ingresos del informe elegido frente a la del comparativo del siguiente). Si la API de filings.xbrl.org expone algún tipo de informe en `attributes`, leerlo en `_row`.

### 5. [menor] Task 3 (líneas 1430-1432; test 1246-1250): la regla ene-mar menos uno etiqueta mal los cierres de marzo
Es la regla de la decisión 0002, pero solo se midió con Inditex (enero). El test fija `2025-03-31 -> 2024`; muchos emisores con cierre a 31 de marzo (Reino Unido, India) llaman a ese ejercicio «FY25». La etiqueta solo se usa de nombre dentro del motor, pero la Task 13 empareja años entre un informe ESEF y un 20-F por etiqueta: para un cierre de marzo la SEC dará 2025 (o 2024, según el emisor) y ESEF 2024.
Enmienda: dejar la regla (es de la decisión), pero hacer que la Task 13 empareje por fin de ejercicio (dentro de unos días de tolerancia) y no por etiqueta, o documentar el límite para la Task 21. Los tres emisores de prueba (enero, junio, diciembre) no lo ejercitan.

### 6. [menor] Task 9 (líneas 3703-3706, `IFRS_MODIFIED`): demasiado estrecha para el inglés real de una transición NIIF
Es seguro (rechaza, no inventa), pero rechazaría citas legítimas. Ejecutado con `names_method(q, "modified_retrospective", "ifrs15")`:
```
False  comparative information was not restated
False  The Group elected not to restate comparative information
False  Comparatives have not been restated
False  comparative amounts were not restated
False  Prior period figures have not been restated
True   The Group applied IFRS 15 using the cumulative effect method
True   As permitted by the transition provisions, comparative information has not been restated
False  comparative information has been restated      (correcto)
```
Enmienda: ampliar a `(?:was|were|has|have)\s+(?:not\s+been|not)\s+restated`, `not\s+to\s+restate` y `comparatives?` como sujeto, con una prueba parametrizada ampliada y manteniendo los casos negativos de la prueba actual.

### 7. [menor] Task 9 (líneas 3855-3868, `IFRS_READ`): solo se prueba `not_material`
Evidencia: cambiar «sin reexpresar» por «reexpresando» en `IFRS_READ["modified_retrospective"]` deja pasar los 15 tests de `test_basis_reading_ifrs.py` + `test_chart_closure.py`. Los textos de `modified_retrospective` y `full_retrospective` son los que Josemi leería en una tabla de Unilever o Diageo.
Enmienda: dos aserciones más en `test_a_reading_adds_what_was_read...` (una por método) y una fila de mutación sobre uno de ellos.

### 8. [menor] Task 1 (líneas 386-388, 603-604, 606-607, 611-615, 546-548): candidatos más estrechos que la línea, sin marca J
El principio declarado es «lo más ancho es un juicio (J)», pero hay fallbacks más estrechos que se usan como la cifra sin marca: `RevenueFromContractsWithCustomers` (una parte si hay otros ingresos), `DividendsPaidToEquityHoldersOfParent...` (sin dividendos a minoritarios), `PurchaseOfTreasuryShares`, `ProceedsFromNoncurrentBorrowings`/`RepaymentsOfNoncurrentBorrowings` (sin la deuda a corto). Un ingreso o un dividendo infravalorado sin J se presenta como cifra plena.
Enmienda: `judgement = true` en esos fallbacks (o una frase en las notas de la tabla que diga por qué no lo son) y una aserción en `test_the_wider_concepts_are_judgements...` para `revenue` y `dividends_paid`.

### 9. [menor] Task 4 (líneas 2064-2073): la búsqueda por nombre exige las palabras en orden y no escapa comodines
La docstring y el nombre de la prueba dicen «cada palabra del nombre», pero el filtro es `%a%b%` (en orden): «industrial ejemplo» no encuentra «EJEMPLO INDUSTRIAL». Un `%` o `_` escrito por la persona actúa de comodín del `ilike`.
Enmienda: o una petición por palabra con intersección en el cliente, o corregir la docstring y la prueba para decir «en orden», y escapar `%` y `_` en las palabras.

### 10. [menor] Task 4 (líneas 2024, 2112-2113): `error_count` se guarda y nunca se usa
`FilingRow.error_count` se lee pero `choose_reports` no lo mira. La decisión 0002 midió 0 en los 31 informes, pero si un reenvío con errores de validación gana por su número, nadie lo ve.
Enmienda: ordenar con `error_count` antes que el número de reenvío (o, al menos, ponerlo en `YearChoice` y en la salida de `fetch` para que se vea).

### 11. [menor] «File Structure» y «Orden y paralelismo» (línea 115): «5, 6, 7 y 10 son independientes … de 3» induce a error
La Task 5 necesita `valor/esef/__init__.py` (Task 3) y la 7 importa `periods.ESEF_FORM` (Task 2) en su prueba; la 6 depende de la 4 por `identifiers.py`. El mapa dice «después de la 4», así que es correcto, pero la frase «independientes de la 3» lo contradice si alguien parte de la 2. No lo comprobé fuera de orden; lo leo en los imports.
Enmienda: «necesitan 1-4 ya aplicadas; entre sí son independientes».

## Observaciones sin hallazgo (para la Task 21 o para vigilar)
- `cash` y `cash_cf` mapean al mismo concepto `ifrs-full:CashAndCashEquivalents` (líneas 465-466, 633-635). Un emisor cuyo efectivo del estado de flujos no coincide con el del balance (descubiertos bancarios) tendría dos valores para el mismo concepto y periodo y el lector los guardaría ambos como conflicto. No lo comprobé con datos reales; es lo que la Task 21 mide.
- `scope.financial_kind` (Task 7) puede dar falso positivo en un grupo industrial con financiera cautiva que etiquete `LoansAndAdvancesToCustomers` sin dimensión; el plan lo declara («un falso positivo para el análisis y dice el concepto»). Es aceptable, pero la skill debe saber que se resuelve con una decisión de Josemi y no con una override.
- `unreadable` en `EsefReport` no tiene tope; en un informe real con muchos conceptos de extensión con prefijo estándar crecería sin límite. No lo ejercité.

## Lo que comprobé

Entorno: copia en `/home/user/tmp-revA/work` desde `2713d3c`; venv `/home/user/value-analyst/.venv`; `PYTHONPATH=<copia>/src` (en esta configuración las pruebas pasan también sin él, porque `pyproject` ya añade `src` al ruta de Python; lo comprobé).

Cifras de la puerta (todas leídas en mi ejecución):

| Task | Paso 2 (falla antes) | Paso 4 (pasa) | `ruff` | Filas de mutación `old` 1 vez | Mutación |
|---|---|---|---|---|---|
| 1 | `2 errors`, `ImportError: cannot import name 'load_ifrs'` | `18 passed` | limpio | 5/5 | 5 KILLED; `KILLS by assertion 5, by error 0, unknown 0` |
| 2 | `1 error`, `cannot import name 'NOTE_ONLY'` | `7 passed` | limpio | 5/5 | 5 KILLED; `by assertion 4, by error 1, unknown 0` |
| 3 | `1 error`, `No module named 'valor.esef'` | `19 passed` | limpio | 8/8 | 8 KILLED; `by assertion 8, by error 0, unknown 0` |
| 4 | `1 error`, `No module named 'valor.esef.client'` | `24 passed` | limpio | 8/8 | 8 KILLED; `by assertion 8, by error 0, unknown 0` |
| 5 | `1 error`, `cannot import name 'package'` | `6 passed` | limpio | 5/5 | 5 KILLED; `by assertion 5, by error 0, unknown 0` |
| 6 | `1 error`, `No module named 'valor.gleif'` | `7 passed` | limpio | 5/5 | 5 KILLED; `by assertion 3, by error 2, unknown 0` |
| 7 | `1 error`, `No module named 'valor.esef.scope'` | `7 passed` | limpio | 3/3 | 3 KILLED; `by assertion 3, by error 0, unknown 0` |
| 8 | `1 error`, `cannot import name 'STANDARD_EVENTS'` | `14 passed` | limpio | 4/4 | 4 KILLED; `by assertion 4, by error 0, unknown 0` |
| 9 | `1 error`, `cannot import name 'EVENT_LINES'` | `21 passed` | limpio | 7/7 | 7 KILLED; `by assertion 7, by error 0, unknown 0` |
| 10 | `6 failed, 33 passed`, `assert 3 == 4` | `39 passed` | limpio | 4/4 | 4 KILLED; `by assertion 2, by error 2, unknown 0` |

- Todos los «Esperado» de los pasos 2, 4 y 5 coincidieron con lo que salió. `git status` quedó limpio tras cada mutación.
- Funciones de prueba nuevas por fichero (contadas con `grep '^def test_'`), iguales a lo que dice cada tarea: 10, 7, 12, 13, 6, 7, 4, 6, 9 y 3.
- `pytest --collect-only`: 5060 tests en `2713d3c` (coincide con el plan) y 5168 tras la Task 10.
- Suite completa tras la Task 10: `VALOR_REQUIRE_GOLDEN=1 pytest -q -p no:cacheprovider -x` → `5168 passed in 434.58s (0:07:14)`, sin `skipped` ni `failed`. Esto confirma, además, la afirmación de la Task 2 («las pruebas doradas de Apple, Coca-Cola, Walmart y Micron siguen iguales»): la ampliación de `other_currency` a la SEC no rompe ninguna.
- Sondeo de mutantes propios (fuera de las filas del plan), con `tests/test_*` de la tarea: sobreviven los de los hallazgos 2, 3 y 7; mueren los de `has_balance` (kind), `ANNUAL_FLOOR_DAYS=0`, la comparación `us-gaap` de `basis_extra` y la guarda de `earlier` en `detect_basis_events`.
- Red: ninguna prueba de las Tasks 1-10 abre sockets; las del cliente usan `CachedFetcher(..., transport=Site)` y la de la CLI (Task 9) corre con `VALOR_OFFLINE=1`.
- Diseño contra la spec: ESEF por filings.xbrl.org en xBRL-JSON, solo el consolidado, extensión anclada solo como prueba (`PackageInfo.evidence`, nunca aplicada), `note_only` y `other_currency` en vez de `not_tagged` y sin conversión de moneda, fuente `esef_xbrl`, un informe por ejercicio con gemelos comparados como `Decimal` y las extensiones nunca comparadas entre gemelos (decisión 0002), 404 de un LEI como lista vacía (`not_indexed` lo dice el llamador), NIIF 16 por etiquetas y NIIF 15/9 como lecturas citadas (decisión 0008), «Pluxee/Sodexo» ausentes de todo lo que revisé. No encontré contradicción con las decisiones 0001-0008.
- No comprobado: nada de lo [red] de la Task 21; que los nombres IFRS de la tabla sean los que usan Inditex, Diageo y Unilever; las Tasks 11-21 (revisor B).
