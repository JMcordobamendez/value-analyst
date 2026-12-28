# Tareas pendientes

Lo que queda por hacer después del Plan 10 (2026-12-22), en el orden recomendado.

## 1. Plan 4, Task 18: hecha (2026-11-06)

Banco de interrogatorio 5 de 5 dos rondas seguidas (`56d7103`) y primer análisis real, de Golar LNG (GLNG).
Golar presenta 20-F, no 10-K; Josemi levantó esa condición. Entregado en la bóveda, en
`Inversión/Análisis/`, con `check-delivery` en ok allí. El detalle, los fallos y la prueba que sujeta cada
uno están en la decisión 0009.

**Para Josemi:**
- ¿Se vuelve a registrar la lectura de ASC 606 de Golar? Hoy la nota de pie dice «no se ha leído» y la
  Ficha cita 2018.
- ¿Vuelve New Fortress Energy a la comparación? Se dejó fuera a propósito, por su reestructuración.

## 2. Plan 5, Task 21: hecha (2026-11-02)

Datos reales de Inditex, Diageo y Unilever congelados y comprobados a mano (44 cifras, todas iguales al
motor), con cinco fallos arreglados y sus pruebas. El detalle, en la decisión 0010, «Captured 2026-11-02».
Lo que deja abierto va abajo, en el Plan 6 y en «Límites conocidos».

## 3. Plan 6: importar PDF: hecho (2026-11-18)

Importación de cuentas desde PDF con las comprobaciones 0 a 4: años anteriores a la fuente primaria, líneas
`note_only`, años de una escisión (carve-out) e intermedios europeos; aviso de actividades interrumpidas
(Unilever 2025). Probado con extractos reales de Inditex, Nestlé y Diageo (decisión 0011, «Measured» y
«Findings on the real files»). Tras la revisión final (2026-11-19) cada informe queda atado a sus propias
fechas, su unidad y su comparativo, y una cifra que no cubre ninguna identidad de la comprobación 1 va a
cuarentena. Eso deja fuera 245 de las 399 cifras PDF con valor de los extractos congelados (124 de ellas en
el análisis), incluido el interés de arrendamientos de Inditex que daba el EBIT sin arrendamientos de 2024
(decisión 0011, «A figure no check covers»).

**Para Josemi:**
- **La pregunta que más pesa:** ¿una cifra que no cubre ninguna identidad, pero que coincide con el informe
  siguiente (comprobación 2) o con el ESEF (comprobación 3), debe guardarse? Hoy no. Con un «sí» vuelve buena
  parte de las 245; la otra vía es que los lectores agrupen como tabla las filas con subtotal impreso.
- Las reexpresiones se rechazan salvo que la comprobación 1 cubra todo el estado reexpresado, así que las
  cifras comparativas de una empresa que reexpresa suelen ir a cuarentena.
- ¿Y2 (páginas en pliego y notas a varias columnas): sí o no?
- Los márgenes de una empresa con impuestos especiales (Diageo) salen sobre las ventas brutas (margen EBIT
  ~15,5 % frente a ~21 % sobre ventas netas); las ventas netas solo vienen como extensión. ¿Se calculan
  sobre ventas netas? El Plan 6 no cambia la base de ningún margen.
- Las líneas `note_only` desde PDF entran por omisión (`NOTE_ONLY_FROM_PDF = True`); di «no» y se apagan.
- Comprobar a mano contra el PDF las 123 filas `pending Josemi` de `tests/golden/pdf/SOURCES.md`.
- El PDF de Unilever: su web rechaza la descarga automática; hay que bajarlo a mano (`--file`).
- ¿Puede el PDF rellenar una línea que el ESEF deja `not_tagged` (los arrendamientos de Diageo)? Hoy no.
- Las tolerancias del BPA y los dividendos, la letra `C` y el `pdf_checked_partial` de una empresa de la UE
  sin ESEF guardado (decisiones 6, 10 y 8 del plan).

## 4. Plan 7: servidor MCP y prueba final: hecho (2026-12-05)

- Servidor MCP de solo lectura (decisión 0012). Su despliegue es de la fase 2.
- Pluxee de punta a punta (decisión 0013): entrega congelada el 2026-11-22 en `/home/josemi/valor-entregas/Pluxee/`,
  con `check-delivery` ok. Costó 120,46 USD de sesión (siete ejecuciones) y 50,07 USD de revisión (cinco rondas
  a ciegas). El folleto de admisión no pasó: Pluxee tiene cuatro ejercicios.
- La capitalización de las empresas ESEF: `valor share-count`, con el recuento del informe anual citado.
- **La comparación a ciegas no se hizo**: Josemi decidió el 2026-12-05 no pasar su análisis. No hay, por tanto,
  lectura humana independiente de la nota (decisión 0013, «Blind comparison»).

## 5. Plan 8: primer tramo hecho (2026-12-09); segundo tramo pendiente

Sale de leer enteras las dos entregas reales (Pluxee y Golar LNG) el 2026-12-05. El primer tramo está en la
decisión 0014. Hecho:

1. **Cabecera sin huecos evitables.** Cascada de medidas en las cifras clave (la preferida si tiene valor, la
   siguiente solo si falta, nunca con la marca C ni el ROIC de un año de una empresa con fondos de clientes),
   con el FCF simple, el FCF simple antes de arrendamientos y la cobertura sobre intereses pagados como medidas
   nuevas del motor. En la medida del 2026-12-07 (con precio y caja propia), las filas «—» de Pluxee pasan de 6 de
   8 a 3 de 11. **En la nota de pago del 2026-12-09 son 9 de 11 y el criterio «a lo sumo 3» no se cumple** (ver
   abajo).
2. **Caja propia como dato citado**: `valor own-cash` (esquema V7), deuda neta, VE, múltiplos y rentabilidades FCF
   en las dos bases, con la base en cada etiqueta de una empresa con fondos de clientes.
3. **Primera página para decidir y lo técnico a un anexo**: un registro de motivos en castellano (ningún código
   crudo en una nota al pie, en la columna «Motivo» de Graham ni en las líneas de cierre: 89 líneas con código en
   la nota congelada de Pluxee, 0 en la nueva), notas idénticas agrupadas, fuera las filas que una historia corta
   no puede llenar, una línea corta de precio, leyenda con solo las marcas usadas, plantilla de versión 2 con
   «Anexo técnico» (`unknowns`, `sources`) y, del punto 6, la parte de «Dos lecturas» en el resumen.

**La nota de pago de Pluxee (2026-12-09, `Pluxee-2/`)** pasó `check-delivery`, costó 34,75 USD de los 40 y no
cumple el criterio 1 de la spec: 9 de las 11 filas de `summary_figures` están vacías. Por datos, no por la
plantilla: sin precio (la sesión halló una sola fuente de cotización; StreetInsider e Investing contestaron 403),
lo que vacía las cuatro rentabilidades; el override de la deuda a corto plazo (`st_debt`) retirado en el
interrogatorio, lo que vacía el ROIC medio y las dos filas de deuda neta sobre EBIT; y la historia corta, que
vacía los dos CAGR a 10 años. Cada fila dice por qué en castellano. No se reescribe la regla de contar. Para
cumplirlo hace falta una nota con precio registrado y el `st_debt` resuelto (con el precio y el override, la
medida dio 3 de 11).

Segundo tramo, por orden:

4. **«Explicado fácil» como salida estándar** (el de Golar se hizo a mano: 2.850 palabras frente a 25.800).
5. **Tabla de medidas de la empresa**, citadas, junto a las del motor. Los múltiplos sobre la guía de la
   empresa rozan la regla de «sin precio objetivo»: decisión de Josemi.
6. **Interrogatorio legible** (lo que falta): auditores en castellano y la tabla del interrogatorio al anexo.
   «Dos lecturas» en prosa ya está en el resumen.
7. **Separar «no se puede saber» de «no lo hice»** en «Lo que no sé», e intentar lo segundo antes de entregar.
8. **Abaratar el proceso**: los hallazgos que se repiten en las revisiones, como comprobaciones previas (una
   cifra de prensa cuando el informe oficial la da; la caída del precio entre el cierre y la nota sin
   mencionar; una cabecera que la prosa contradice).
9. Más adelante: perfil de negocio al empezar (*float*, activos en construcción, cíclica), competidores con
   precio y EBIT derivado, cotización europea fiable, años del folleto y **medias que no se apoyen en un año de
   carve-out** (el Plan 8 no lo hace: una media con un año de cuentas combinadas lleva la marca C y no se rellena
   con ella, pero el año sigue dentro de la media cuando es la medida preferida).

Aparte, con su propia spec y plan: el **Plan 9, «FCF normalizado» por año**, hecho el 2026-12-09 (sección 6).

Aplazado a propósito por el Plan 8 (los dos los nombra su spec): **no se excluye un año carve-out de una media**
y **el ROIC no tiene base de caja propia** (ver «Límites conocidos del Plan 8», más abajo).

**Para Josemi (abiertas tras el Plan 8):**
- ¿Cuál es la cifra titular de una empresa con fondos de clientes: la base del motor («toda la caja») o la caja
  propia que da la empresa? El Plan 8 enseña las dos, la del motor primero.
- ¿Se queda en el Resumen la línea de Lynch, Graham y foso? El Plan 8 la mantiene (es tu lista del 2026-10-21).
- ¿Múltiplos sobre las previsiones de la empresa? Rozan «sin precio objetivo»; segundo tramo, punto 5.
- ¿«ROCE medio (3 años)» con la marca C debe estar en la cabecera? Hoy sí, porque es la medida preferida y no un
  relleno (regla 4 de la spec); si no te gusta, una fila pasa a «—».
- ¿El anexo técnico debe llevar también la procedencia larga del precio? Hoy está solo en la tabla `market` de la
  sección 4 y el anexo no la repite.
- ¿Se repite la nota de Pluxee con un precio registrado, o se compra una segunda fuente de cotización? Sin
  ello la primera página de una nota nueva seguirá con las rentabilidades en «—».
- ¿Se corrige alguna de las dos entregas congeladas (Pluxee, Golar)? No se toca ninguna: una nota nueva es una
  entrega nueva; la de Pluxee es `Pluxee-2/` (2026-12-09) y la de Golar, cuando la pidas.

La hoja de ruta completa es la tabla de `docs/superpowers/plans/2026-10-21-value-analyst-phase1.md`.

## 6. Plan 9: FCF normalizado (hecho, 2026-12-09)

«FCF normalizado» es ahora una cifra anual hecha desde el beneficio consolidado (decisión 0015); la media de
cinco años pasó a `fcf_cash_means` y la cifra de caja de antes se llama «FCF de caja». Cada empresa guardada pide
`valor fetch` (y `valor pdf-recheck` si tiene cifras de PDF). Lo que queda abierto, por orden de peso, y lo
aparcado en las revisiones de cada tarea y en la revisión final. Nada de esto rompe una cifra impresa; el coste de
dejarlo es el de cada línea.

**Para Josemi:**
- **Plan 8, criterio 7: cerrado.** La nota de pago de Pluxee del Plan 8 (la primera con la cifra nueva) terminó el
  2026-12-09 en `Pluxee-2/`, costó 34,75 USD de los 40 y `check-delivery` dio ok (la entrega congelada sigue dando
  ok). Sin precio, su primera página enseña «—» en todas las rentabilidades sobre el VE, también las del FCF
  normalizado: falta el precio, no la cifra (decisión 0014; sección 5).
- Las 21 decisiones «Open decisions left to Josemi» de la spec del Plan 9 se tomaron como están escritas salvo que
  digas otra cosa; las que más se notan: la banda del contraste (80 % a 125 %), el rango de cinco años junto a la
  rentabilidad, el gemelo con todo el capex como segunda opción de la primera página, que una empresa NIIF sin
  principal etiquetado tenga un hueco y no un cero, y que los rendimientos de caja se queden en la tabla de
  mercado hasta que se hayan leído notas con las dos familias.
- **El texto fijo del puente (829 caracteres)** salió de recortar el original (unos 976) para que la tabla cupiera
  en un bloque (Diageo 20-F seguía en 36 + 22 líneas): si quieres alguna frase de la versión larga, hay que decidir
  qué tabla se parte. Diageo 20-F queda justo en 40 líneas, con una prueba que lo vigila.
- **La frase del signo** («una plusvalía resta y una pérdida por una venta suma») la puso el controlador; es tuya
  para cambiarla.
- **Dos notas nuevas del puente de la revisión final:** la fila del capex ya no se llama «Capex» sino «Capex de
  mantenimiento» (con «este año, todo el capex» en los años de gemelo), y la fila del principal de arrendamientos
  de una empresa de EE. UU. con arrendamientos operativos dice «arrendamientos operativos (US GAAP): su coste ya
  resta en el beneficio y no hay principal que quitar». Redacción tuya si no te gusta.
- **Coca-Cola no sirve de ejemplo de la cifra** hasta que se lean en la nota sus flujos de 2024 y 2025 (un
  depósito de 6,0 miles de millones con Hacienda en 2024; el pago final de fairlife, 6,2, en 2025).

**Cifra y motor**
- **Concepto de extensión que Diageo y Unilever no etiquetan** (beneficio, amortización, principal de
  arrendamientos, plusvalías): sin cifra de FCF normalizado en esos años, y `valor override` a mano por empresa
  (spec A6). Ensanchar `da_total` (hoy ni Unilever ni Diageo en ESEF tienen cifra porque solo etiquetan un
  concepto combinado que el mapeo no lee), el resultado por puesta en equivalencia de una empresa que solo
  etiqueta sus negocios conjuntos (Inditex) y las etiquetas de año del 20-F de Diageo van aquí también (spec,
  «What this plan does not do»). **Extender a Diageo y Unilever es una tarea con su propia medida:** hay que
  mapear sus conceptos de extensión con `valor override` y volver a medir la cifra por año (en las fixtures
  congeladas ninguna de las dos tiene cifra en ESEF; en 20-F solo 2020: 6 452 y 2 237).
- **Principal de arrendamientos NIIF sin salida** (spec A5): una empresa que no lo etiqueta de ninguna forma
  (Diageo en ESEF), que lo mete en una línea de financiación más ancha o que no tiene arrendamientos no puede
  cerrar el hueco. Va junto a la pregunta abierta de rellenar con el PDF una línea `not_tagged` (sección 3). Coste:
  el FCF simple de esas empresas queda vacío hasta que haya override.
- **Inditex, ESEF: «Provisions for impairment» entra como deterioro** (Task 15, hallazgo 2). Inditex etiqueta esa
  línea con el concepto ancho `AdjustmentsForImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss`, que
  el mapeo lee en `impairments` con J, y suma de vuelta 244, −223, 51, 28, 24, 39 y 13 millones en 2019–2025:
  provisiones de existencias y de clientes que la spec (A3, «Scope») dice que no se suman nunca. La vía PDF no
  etiqueta la línea y las excluye (la nota 6.4 de 2018 da 21 y 83 de variación de provisiones frente a 20 y 91 en
  el flujo de caja). **No se arregla en el Plan 9:** el motor se fía del concepto que etiqueta la empresa, como
  dice la regla «lo extraordinario entra solo si el filing lo etiqueta»; cambiarlo es contradecir su propia
  etiqueta. Coste: el FCF normalizado antes de arrendamientos de Inditex 2019–2025 suma de vuelta lo que no debe;
  su cifra de cabecera es un hueco igualmente (falta el principal). Que la vía PDF deja esa línea sin etiquetar lo
  fijan `tests/test_pdf_labels.py::test_inditex_provisions_for_impairment_is_no_line_of_its_cash_flow_statement`
  y la aserción `impairments` 2018 `not_read_in_pdf` de `tests/test_pdf_import_golden.py`.
- **Rebaja de existencias de Micron y las demás partidas del negocio que el beneficio ya recoge** (existencias,
  clientes, instrumentos financieros): no se suman de vuelta, por decisión de la spec; Micron 2023 queda en −5 708
  con sus 1 831 de rebaja. Fijado en
  `tests/test_adjustments.py::test_the_scan_lists_what_no_line_reads_by_year_term_and_name` (que fija que el
  `ImpairmentOfInventory` no sale en la lista) y en
  `tests/test_fcf_normalised_golden.py::test_micron_adds_back_only_the_tagged_impairment_and_charges_no_principal_inside_its_debt`.
  Coste: la cifra de un año con una rebaja grande queda baja, a propósito.
- **Año 2021 de Micron sin fijar:** su ganancia por venta de 24 no se leyó en la impresión y el estado de flujos
  no tiene línea propia. Coste: ese año no tiene prueba a mano.
- **Operaciones interrumpidas sin fixture real** (plan, duda 12): la regla se prueba en un mundo a mano. Unilever
  2023–2025 tiene el resultado (503, 330 y 3 798) pero no cifra. Coste: un cambio en esa rama no lo ve ningún
  dato real.
- **`floor_includes_rou` solo se pone en la rama `floor_from_da_total`** (`metrics/capex.py`, nota registrada en
  `reasons.py`): con `dep_ppe` etiquetado no se sabe si esa depreciación trae la de los derechos de uso (plan,
  duda 13). Y la nota sale **también donde el suelo no manda** y en las variantes antes de arrendamientos, donde
  el alquiler no se puede cargar dos veces (Unilever 20-F 2019, 2020 y 2023–2025; Walmart 2018–2019: unos cinco de
  siete años reales). Acotarla a `binding == "floor"` es un cambio de diseño. Coste: una línea de nota redundante.
- **El motivo del hueco del segundo par del contraste nombra la cifra del primero** (`metrics/contrast.py`,
  `div(c, n, "fcf_normalised")`; Task 10, nit 3). Coste: una nota al pie que nombra la cifra equivocada en una
  empresa del segundo par con suma no positiva (hoy ninguna).
- **`TOTAL_CAPEX_NOTE` dice «es una cifra más baja que el FCF normalizado»** (`keyfigures.py`) y es falso cuando el
  motivo es `negative_capex` (`metrics/capex.py`): un reembolso neto de capex. Fallo de la spec (Task 13, hallazgo
  6; no se enmienda). Coste: una frase falsa en un caso que hoy no se da.
- **Asociadas en un año solo PDF** (Task 4, nit 7): las reglas 3 y 4 no heredan el estado del cero supuesto (dan
  `pdf_checked` donde la regla 5 daría `pdf_single`). Mínimo; coste: una marca de procedencia algo generosa.
- **Redacción de las frases de asociadas** (Task 4, nit 9): «y no suma ninguno» deja el antecedente colgando (es la
  frase de la spec) y se mezclan «asociadas» y «participadas» en etiquetas (anterior al plan). Coste: estilo.

**Conceptos NIIF y de EE. UU. sin verificar**
- **Un concepto NIIF escrito de memoria en el mapeo:**
  `ImpairmentLossRecognisedInProfitOrLossIntangibleAssetsOtherThanGoodwill` (`IFRS_UNSEEN` de
  `tests/test_fcf_chart.py`; ninguna fixture lo trae; su significado no es ambiguo, por eso va sin J). El resto de
  candidatos NIIF que la spec nombra como punto de partida **no están en el mapeo** porque no se pudo fijar su
  signo o alcance (`ImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss`, `GainsLossesOnDisposalsOf…`,
  `DividendsReceived…`): `disposal_gains_investments` y `associates_dividends` no tienen ningún candidato NIIF y
  se asignan con `valor override`. Dos de EE. UU. sin evidencia de fixture en el mapeo
  (`GainLossOnSaleOfPropertyPlantEquipment`, `ProceedsFromEquityMethodInvestmentDividendsOrDistributions`; Task 1,
  M3) y los nombres NIIF de las pruebas de las Tasks 3 y 7. `IFRS_SEEN` no lo verifica ningún test contra la
  taxonomía. Se comprueban cuando haya una empresa NIIF que los etiquete. Coste: un candidato que no existe no
  hace nada, pero uno con otro signo o alcance falsearía una cifra sin que nadie lo vea; por eso los ensanchados
  van con J.
- **Alcance de «Impairment» de Nestlé (PDF)** sin poder comprobar (la nota 16 no está en las páginas congeladas), y
  «Dividends and interest from associates…» de Nestlé sin etiqueta a propósito. Coste: sus años 2021–2024 de
  `impairments` y `disposal_gains_investments` quedan `unverified` (`pdf_check_failed:no_check`), nunca un cero.

**Rastreo por nombre de «posibles ajustes»** (`adjustments.py`, Task 7 y revisión final)
- **`GainLossOnSaleOfSecuritiesNet` sigue siendo una pista** (`disposal_investments`): ninguna de las cinco palabras
  que la revisión final añadió a `NEVER_WORDS` la cubre y su prueba (`tests/test_adjustments.py`) es una
  aserción de unidad, no un dato congelado. Coste: una J de más en una empresa que la etiquete.
- **`Derivative` y las otras cuatro palabras** silencian lo que no es un resultado del año (instrumentos
  financieros); si un derivado esconde una venta real, deja de avisar. Lo dicho a Josemi al decidirlo.
- **`NEVER_NAMES` es código muerto** (`adjustments.py`): todos sus nombres contienen una palabra de `NEVER_WORDS`;
  se mantiene porque las filas de mutación del plan dependen de él. Coste: nada.
- **Los límites de las palabras no están fijados** (`TaxEffect` → `TaxEffectOf`, etc.), el rastreo pierde el
  prefijo (una extensión sin leer puede llamarse como un concepto que el gráfico lee), el filtro de unidades es una
  lista negra (`segment`, `employee`… pasan) y la comparación distingue mayúsculas (una extensión en lowerCamel
  nunca se señala). Coste: ruido o un aviso que no sale, en una empresa con extensiones raras.
- **`disposal_investments` puede saltar en un año de operaciones interrumpidas**, donde esas plusvalías no se
  leen. Y las fixtures fijan el ruido como verdad (SCANNED, KO, MU, WMT): cualquier ajuste edita esos tests.
- **Otros `Grid(...)`** (`cli.py`, `owncash.py` ×2, `latest.py` ×2 y los ayudantes `measured()` y `_margins` de los
  tests) no pasan `possible_adjustments` ni `standard`: ninguno calcula FCF ni principal, pero un cambio futuro
  que sí lo hiciera heredaría un hueco sin avisar.
- **Lo que se deja señalado a propósito:** las diferencias de cambio recicladas en una venta de Diageo
  (`ExchangeGainLossRecycled…InRespectOfDisposals`) siguen como pista, porque forman parte del resultado de la
  venta. Medido en las empresas guardadas el 2026-12-09: LNG 11 notas antes de la corrección y 0 después; CPAY 2
  pistas reales (deterioros de software); el resto 0.

**Rangos, rentabilidades y primera página** (Tasks 9, 11, 13)
- **`yield_range`** (`metrics/market.py`): el docstring no dice qué motivo gana cuando fallan a la vez el VE y el
  flujo del último año; con `size <= 0` devuelve toda la historia y con `flows` vacío y un VE malo da `IndexError`
  (inalcanzable hoy); los empates van al año más antiguo en los dos extremos. Coste: ninguno visible.
- **El primer año guardado y la ventana** (plan, línea 2554 frente a 2175): el plan se contradice sobre 2014; el
  código sigue la segunda. Coste: nadie, salvo quien lea el plan.
- **El texto que se repite en una cifra con nota al pie en la primera página** (Task 13, preocupación y nit 5): las
  notas del puente se listan por nombre (hasta 599 caracteres) sin el colapso de la Task 11, y el pie «… no se usa
  X porque falta Y» es largo cuando el motivo del primer eslabón y el del segundo difieren. Coste: ruido en la
  página que se lee primero.
- **El orden de `contrast_warning` y `_pending_line` en `extra`** no lo fija la spec (Task 13, nit 7). Coste:
  ninguno.
- **Tabla de crecimiento de Walmart** (Task 8, hallazgo 1): pasó de una página a tres porque la fila normalizada
  arrastra siete notas casi iguales. Se encargó colapsarlas a la Task 11, **y no se hizo**: el colapso
  (`BRIDGE_ZEROS_NOTE`) llega solo a la tabla de caja. La prueba
  `test_the_ten_year_growth_rows_of_a_real_company_leave_with_a_closing_line` fija las tres partes (cada una cierra
  con la línea de historia corta). Tampoco se midió una empresa que entre por PDF. Coste: dos páginas más en la
  nota de Walmart.
- **Las filas `_last5` de caja propia de la tabla de mercado** tienen el mismo patrón que arregló la revisión final
  para el gemelo de caja propia del tercer eslabón (`7f7efad`): pueden abrir una página del anexo solas. Coste: un
  gemelo en la página siguiente; la cifra sigue con su rango y sus notas.

**Informe y PDF** (Tasks 11, 12, 14 y revisión final)
- **Las notas al pie de las filas viejas de rentabilidad de caja** de Inditex y Pluxee dicen ahora «de 2020-2021,
  2025» y «de 2024, 2026» (antes «de 2020-2021» y «de 2024»): `Notes` junta los años de cada celda que comparte
  texto y las celdas nuevas lo comparten (Task 11, nit 6). Coste: una nota al pie con más años que antes.
- **`market_table()` ya solo tiene llamadas desde los tests** (Task 11, nit 8) y `ADJUSTMENT_LINES`
  (`metrics/normalised.py`) es una lista a mano junto a las llamadas de `Grid.opt` (completa hoy, 8 de 8; nit 9).
  Coste: se desfasa sin que lo vea nadie.
- **`UNPAGED_SHA256`** (`tests/test_report_market_pages.py`) es un hash opaco: cada cambio de etiqueta obliga a
  uno nuevo (la revisión final lo cambió una vez). Coste: fricción.
- **La tabla de «lo que no sé» (`unknowns_*`) crece** con 13 etiquetas nuevas por fila de nota: Apple 2→3 partes
  (14→15 filas), Diageo 7→8 (28→29), Inditex 4→5 (19→21), Coca-Cola 4→5 (18→23), Micron 9→11 (37→43), Unilever 5→6
  (22→23). Casi todo es información nueva; coste: páginas del anexo.
- **Los avisos fijos se repiten en cada parte de la tabla de mercado** (las líneas de «Balance del …»; por eso
  Walmart sale en tres). Verboso, no falso.
- **Tabla de puente:** el caso parcial de «no etiquetado» (una línea de varias etiquetada a 0 se imprime «no
  etiquetado» en el año) queda fijado a propósito (Task 12, hallazgo 4); en `tests/test_report_bridge.py` un test
  es siempre verdadero y un nombre de test dice «…are_nineteen…» con 22 nombres; falta un test de una celda con las
  dos `BRIDGE_NOTES` y `BRIDGE_NOTES` también sale en la fila del resultado (sin efecto en líneas).
- **`compare` ocupa una página más** (Task 14, hallazgo 3): el trío Apple + Coca-Cola + Walmart pasa de 3 páginas a
  4 y los siete congelados de 13 a 14, porque cada fila normalizada lista por nombre los términos sin etiquetar. Una
  **nota corta específica de `compare`** (que no remita a una tabla que el lector no tiene, como haría
  `bridge=True`) es una decisión de diseño. Coste: una página en cada comparación con tres empresas.
- **Mutantes equivalentes sin matar** de `compare` (Task 14, nit 4: A9, R5, R8, R10), de los tests de la Task 13
  (m14, m19, m21, m23) y el de la Task 17 (la semilla de `analysis.py` `norm["fcf"]` → `norm["fcf_before_leases"]`
  no se mata con las fixtures de Apple y Pluxee porque sus dos series son iguales; la mata `test_analysis`). Coste:
  ninguno.
- **El reemplazo de la prueba de la revisión final** (parked 3) se solapa con
  `test_every_quotable_text_is_a_cell_of_the_printed_tables`. Coste: una prueba casi repetida.
- **El puente de Diageo 20-F mide exactamente 40 líneas** (`BLOCK_BUDGET`): cualquier fila o nota más lo parte. Lo
  vigila `test_the_bridge_of_diageos_20f_is_one_table_of_at_most_forty_lines`. Sin arreglo previsto.
- **Rendimiento:** el puente se recalcula nueve veces por año (Micron `analyse` 1,06 s → 1,36 s; la salida de
  Apple +37 % de bytes; Task 8, nit 6; Walmart 1,46 s en la revisión final). Coste: tiempo, no cifras.

**Etiquetas del PDF** (Task 15)
- **Diageo «Dividends received»** (flujo de explotación: 175 en 2025 y 116 en 2026) y **Pluxee «(Gains)/Losses on
  disposals»** (3 en 2024) no se etiquetan: todos sus años son ESEF y Pluxee no tiene etiquetas de empresa por la
  decisión 0011. Coste: ninguno hoy; si hubiera un año solo PDF de esas empresas quedaría sin esa línea.
- **La etiqueta de la puesta en equivalencia tiene ahora dos entradas con estado propio** (`labels_pdf.toml`), así
  que `by_statement` es verdadero: un informe de Inditex cuya página de resultados no pruebe su estado vería esa
  fila rechazada como `statement_unproven` (y todos los estados de ese año como huecos). No pasa en los PDF
  congelados. Coste: un hueco que no existía, en un informe distinto.
- **Que las otras líneas nuevas no sean ceros supuestos** depende de que el estado conserve una fila sin leer
  (`tests/test_pdf_import_golden.py`; Task 15, hallazgo 3); si se arregla, quita el aviso.
- **La decisión 0011 dice «now version 2026.3»** (`docs/decisions/0011-pdf-import.md`, párrafo de las etiquetas de
  las empresas) y la versión de `labels_pdf.toml` es 2026.4. Coste: un número viejo en un documento; se puede
  arreglar directamente en esa decisión.

**Plugin, documentación y pruebas**
- **La guarda de «beneficio del propietario» es de todo el plugin** y puede dar un falso positivo con una frase
  legítima sobre la media («La media del FCF de caja de cinco años contrasta con el FCF normalizado»); el salto
  de línea de «When» en `SKILL.md` se dejó como está (Task 16, re-revisión, nits 1, 3 y 4). Coste: tocar la frase
  si salta.
- **`windows.normalised`** (`metrics/windows.py`) sigue llamándose así aunque calcula la media de caja; el
  docstring y `SKILL.md` ya dicen lo correcto. Renombrar toca a todos los que lo llaman y no vale el cambio ahora
  (revisión final, aparcado 6). Coste: un nombre que miente.
- **Comentario y docstring de `lease_principal`** (`metrics/capex.py`): dice «all after the first mandatory year» y
  debería ser «within or after», y el docstring no cita la regla nueva (Task 2, nit 7); el `or ""` con
  `period_end` ausente deja un cero supuesto (inalcanzable); `tests/test_metrics_ifrs.py` describe un contrato que
  la producción ya no tiene (solo pasa porque su `Grid` no lleva `standard`).
- **Filas de mutación rotas (`BROKEN`)** en `tools/mutations.toml` (contadas sin ejecutar `mutate.py`, a
  `be14703`): 183 de 3 879, de ellas 144 de planes anteriores y 39 del Plan 9. De las 144, 125 ya lo estaban antes
  del plan (una de ellas, la 433 de la Task 14, la arregló este) y 20 las rompió este (el plan previó 16, cada una con su sustituta que casa una vez; las otras cuatro son
  filas del Plan 8 — una de `p8-3`, dos más de `p8-6` y una de `p8-10` que ahora casa dos veces — y no consta que
  tengan sustituta). De las 39 del Plan 9, las que reemplazó una tarea posterior tienen su sustituta; dos de
  `p9-9` casan dos veces y no están en el registro de la revisión. `tools/mutate.py` salía con 1 antes del plan y
  sigue saliendo. Coste: código viejo sin red de mutación; arreglo: reescribir esas filas en una tarea aparte.
- **Nits de las pruebas del contraste** (Task 10, nits 4 a 7, que el registro manda aquí): una guarda
  (`test_compare_does_not_carry_the_contrast`) no falla sin el código nuevo; `json.dumps(block, default=str)` no
  falla nunca, así que «JSON limpio» no queda demostrado; `p[1], p[2]` en el `next(...)` es más opaco que el
  `for/else` del encargo; el cambio del conjunto de claves de `tests/test_analysis.py` no se vio en rojo.
  Coste: ninguno.

## 7. Plan 10: la caja propia manda (hecho, 2026-12-22)

Decisión 0016. Nota nueva de Pluxee entregada en `Pluxee-4/`. Lo que deja abierto, por orden de peso:

- **Páginas medio vacías.** Las tablas se cortan contando líneas, y las líneas no miden lo mismo (fila 12 pt, línea
  partida 9,6, nota al pie 8,4). Arreglo: estimar la altura en puntos contra la de la página. La rama
  `fix/portrait-pages` queda aparcada: solo ahorraba una página. También vio que las reexpresiones y los estados de
  pocos años pueden pasarse de la página con 40 líneas.
- **Legibilidad.** Las tablas de overrides, al anexo; ids de cita largos en la prosa; marcas `[juicio: …]` como
  etiquetas cortas; fallos del juez en inglés en la sección 11; palabras internas en las notas al pie.
- **El juez del interrogatorio** no se ha tocado: cambiarlo pide repetir el banco. El texto de los auditores se midió
  por última vez con la redacción anterior.
- **`SKILL.md` es largo:** el detalle de ESEF y PDF puede pasar a `references/`.
- **Comparables:** no se sabe si la SEC acepta `valor snapshot` para el informe de un rival.
- **`wc_change`:** la tolerancia rechaza cifras pequeñas redondeadas, y acepta el signo contrario si impuestos más
  intereses suman el doble de la variación. Coste: un hueco de más, o una casualidad rara.
- **Fecha del precio:** un festivo cuenta como sesión; el aviso no dice que una fecha es deducida; `compare` no lleva
  la antigüedad.
- **Pie del PDF:** un nombre con una sola palabra de unas 40 mayúsculas, o que parta tras «!», «?» o «|», todavía da
  `footer_wrong` (falla hacia el lado seguro); `check-pdf` no comprueba la fecha del precio.
- **Deuda total de un override sin parte corriente:** con `LongTermDebt` 5.000 sin `lt_debt_current` y `DebtCurrent`
  800 (300 de pagarés y 500 de vencimientos) la deuda sale 5.000 con J, y no 5.300. Solo afecta a overrides.
- **Nota de «otra deuda sin leer» en un override:** se calla si el total es menor que la parte más la deuda a corto (800 +
  250 de un total frente a un override de 600), y sale de más si el concepto elegido incluye arrendamientos y el total no,
  o si el trimestral etiqueta a 0 la otra deuda. Son combinaciones forzadas; la cifra no cambia.
- **Cifra agrupada con un hueco ancho** (`own-cash` y `printed-measure`): si la página separa los millares con 0,45 em
  o más (texto justificado), no se marca como grupo y ya no se puede anotar ni con espacio duro ni con normal.
- **Punto de millares tecleado como decimal:** `235.11` sobre «235.110» graba mil veces menos; solo pasa si quien
  teclea recorta el cero. Arreglo: en dinero y acciones, no casar `N.NNN` con menos de tres decimales tecleados.

## 8. REIT y promotoras residenciales: fase 1 construida (empresas europeas)

Patrimonialistas y promotoras con activos en alquiler que presentan ESEF (decisión 0017). Entregadas el 2026-12-23
las notas de pago de Grupo Insur (`Insur-2/`) y Merlin (`Merlin-1/`); queda que Josemi las lea. Fases posteriores, cada una con su propia revisión antes de un
plan:

- **Sin informe ESEF no hay inmobiliaria:** una SOCIMI o una promotora sin informe ESEF queda fuera de esta fase; la
  skill para y lo dice, y no la importa como PDF.
- **Al fusionar:** una empresa europea guardada antes no tiene tipo (una mixta sigue como general, sin aviso); volver a
  hacer `valor fetch` de cada una antes de sacar sus tablas.
- Fase 2: propietarios de EE. UU. (REIT). El FFO de las europeas ya se calcula (2026-12-27, spec
  `2026-12-27-ffo-design.md`); para ellas falta sumar la amortización de los inmuebles, leer de las etiquetas las
  plusvalías y los deterioros, restar los dividendos preferentes, tratar las unidades de la sociedad operativa y los
  vencimientos.
- Fase 3: promotoras puras (EE. UU. y Europa): interés capitalizado, ciclo de más de doce años y filial hipotecaria.
- Fase 4: comparación entre empresas del mismo tipo y la misma base de valoración.

Aparcado del FFO (2026-12-27):

- El par `trading_sales` / `trading_cost` cabría en una sola medida con partes de signo contrario en `printed.py`;
  después de juntar `feat/sotp`, que cambia ese fichero, y entonces repasar los pasajes del anexo.
- El impuesto del cupón de los híbridos queda fuera (Castellum abona 72 millones de coronas al año en patrimonio).

Aparcado de la revisión de la primera página (2026-12-22):

- Un `run.json` de una empresa general con una inmobiliaria entre los `peers` hace que `report-tables --run` falle siempre, y el mensaje habla de `valor compare` sin decir que `--peers` sin valores los quita.
- La frase del balance reexpresado a medias puede callarse: compara con la reexpresión de flujos más antigua, sin emparejar balance y flujos por el informe que reexpresa.

Aparcado de los ensayos y de las revisiones 7 y 8 (2026-12-23):

- **Arrendamientos sin etiquetar bajo NIIF:** el motor los toma como cero. Merlin tiene 53,8 M EUR de derechos de uso
  y ninguna etiqueta de su pasivo; la nota debe decirlo.
- **«Sin informe intermedio» en una empresa general europea:** `latest_note` dice que no lo hay cuando solo quiere
  decir que el almacén no lo tiene. En las inmobiliarias ya está bien dicho; en las demás cambia siete filas de la línea
  base (`tests/golden/report_baseline.json`).
- **Una fila de cifras con un rótulo de cinco palabras o más** pasa como `--definition`. La mira la pregunta
  obligatoria del auditor.
- `valor gaps` de una inmobiliaria da una salida enorme (270 KB en Insur).
- `total_liabilities` de 2023 de Insur, que es una cifra derivada, nombra como original el informe de 2024.
- Una pérdida en ventas de suelo o de locales completos se quita de la rentabilidad de la promoción sin decirlo.
- La Ficha de una inmobiliaria leída de PDF podría listar nombres (sin cifras) de líneas de deuda: visto en el código, no reproducido.
- **Signo dudoso sin comprobar:** `acquisitions` de Pluxee en 2024 sale como +62 M EUR (un cobro); no se ha cotejado con el informe.
- Intereses pagados con tres versiones (16, 12 y otra vez 16 con el signo contrario): se quedaría la de 12. No se da en ninguna empresa congelada.

## 9. Aspecto del informe: hecho (2026-12-23)

Decisión 0018. Citas con nombre y enlace, marcas discretas, primera página con tarjetas, gráficos con las
cifras de las tablas y listas largas que siguen de una página a otra. La nota de Insur pasa de 42 a 30
páginas sin cambiar ninguna cifra de las tablas.

**Queda, visto al hacer la nota de Insur (ninguno deja pasar una cifra mala; hacen perder tiempo):**
- `restatement_not_cited` solo sale en `check-delivery`, al final; debería salir en `check-note`.
- No hay forma de validar las pruebas del interrogatorio antes de pagar a los jueces.
- No hay una orden que cree el `.audited.md`.
- `valor pdf-text` ordena el texto de otra manera que el verificador de citas: una frase copiada de ahí
  puede no encontrarse.
- El número de página impreso es obligatorio y las páginas «G-n» de la CNMV no se admiten.
- La salida de `check-note` es demasiado larga para leerla entera.
- Los jueces escriben sus motivos en inglés y así salen en el PDF.
- Las pruebas del interrogatorio imprimen `valor printed.x 2025`, que no dice nada a quien lee.
- La guía no aclara: perímetro consolidado o proporcional, dos valores de 2024 impresos, el año más antiguo
  de `diluted_shares` con una ampliación liberada, `falls` vacío, `positions` cuando la respuesta es
  «corregida», `published`, el ISIN en los candidatos y los `market.*` sin año.
- Nombres de fuentes: se admite aún una marca tras un entero sin unidad («45 P»), tras `€` o `acc.`, o seguida
  de puntuación; y se rechaza por error un año con dos siglas detrás («Cuentas 2025 FCC PGC»).
- Un juicio que acaba una línea del Markdown con la frase sin terminar, o seguido de «).», aún la parte en dos.

**Visto al hacer la nota de Merlin (2026-12-23; ninguno deja pasar una cifra mala):**
- La skill no destaca que la copia del juez se rehace tras cada corrección: los primeros jueces leyeron la vieja.
- `judge-brief` no acepta el archivo de la corrida; `gaps` y `report-tables` imprimen miles de líneas.
- La importación de PDF no explica por qué descarta cifras (2018 y junio de 2026 quedaron fuera de las tablas).
- Las medidas copiadas de los informes solo cubren dos años: la tabla de inmuebles sale con columnas casi vacías.
- Quedan páginas medio vacías cuando la tabla siguiente no cabe entera.

**Hecho el 2026-12-24 (diseño `2026-12-24-readable-figures`, decisión 0019):** la marca `[dato: …]` permite escribir la
cifra en español con el pasaje en el anexo; el rechazo de una cita dice en qué página está; los «no lo sé» seguidos salen
una vez; el precio / valor neto se calcula por acción; los avisos de fechas distintas del VE; el recuento de acciones ya no se
llama «informe anual»; las filas sin ningún dato salen nombradas bajo la tabla con su motivo.

**Queda de ese trabajo:**
- La tabla que compara empresas no dice la fecha del recuento de acciones registrado cuando es posterior al balance
  (`_compare_lines` en `report.py`); la tabla de mercado y la primera página sí.
- Tras una ampliación liberada o una partición sin declarar, el precio / valor neto por acción sale mal; la nota al pie avisa
  y da la cifra con el total, pero el titular es el otro.
- La máquina no sabe si la cifra de un `[dato]` es la de la fila, la columna y el año que dice la frase: lo miran los
  auditores (límites en la decisión 0019).

**Hecho el 2026-12-26 (diseño `2026-12-26-reader-first`, decisión 0020):** la tabla «Qué descuenta el precio» para una
patrimonialista, con los socios minoritarios fuera y la escala comprobada; las respuestas del interrogatorio se imprimen
en la sección 11; ya no salen órdenes, códigos ni palabras internas en lo impreso; las cifras de la primera página van
sin marcas, que pasan a una línea al pie. Plugin 0.5.0.

**Queda de ese trabajo:**
- Un pasaje «c.9 per cent» se rechaza porque el número va pegado a «c.».
- El resumen puede seguir en una segunda página que se queda casi vacía.
- Unas 212 filas de `tools/mutations.toml` ya no encuentran su texto en el código, de trabajos anteriores.

## Pruebas con empresas reales

Casos pedidos para contrastar con análisis de terceros, en `pruebas/`. El primero es FRP Holdings
(`pruebas/frp-holdings.md`), que hoy queda fuera del alcance del motor por ser inmobiliaria.

## Límites conocidos que quedan aparcados

Ninguno rompe un análisis; están anotados para no olvidarlos.

- **Devolución escrita por el analista (Task 18):** si el analista escribe `returned.json` a mano en la
  copia de un auditor, solo se ve en las trazas de la sesión; el motor no puede distinguirlo.
- **Copia de auditor sin `--store` (Task 18):** el manifiesto no tiene ningún campo que distinga una copia
  de auditor hecha sin `--store` de la copia de un juez; las dos se tratan como la de un juez.
- **Emisores de 20-F (Task 18):** las cifras intermedias llegan en 6-K (comunicados y semestrales) y el
  motor no las lee; la nota las cita como fuentes web.
- **FCF de Golar (Task 18):** con el capex cero de 2016 rechazado y los huecos de otros años, el motor no
  da FCF de ningún año; la nota compara las líneas de la 20-F a mano, citadas.
- **Devolución de un auditor (`audit-return --append`):** una devolución cortada antes de su último `--append`
  sigue siendo una devolución válida para `audit-collect` y la comprobación literal; solo la respuesta del
  auditor (que trae el objeto entero) deja ver que faltan preguntas.
- **Captura (Plan 5, Task 17):** si la restauración falla dos veces seguidas, se puede perder la captura
  anterior (git la conserva). Un SIGKILL deja la carpeta `.capture-*` (ver arriba).
- **Documentos ESEF (Task 11):** un XML malformado o demasiado anidado que lxml rechace con
  `XMLSyntaxError` o `RecursionError` no se captura como error propio del motor.
- **Lectura de la base contable (Task 9):** no hay prueba de punta a punta de `basis["readings"]` en
  `report-tables`; sí la hay de cada pieza.
- **GLEIF (Task 6):** una respuesta con atributos de ISIN que no sean un objeto daría un error; la API
  real no lo hace.
- **Detección de financieras (Task 7):** una industrial con una financiera cautiva que etiqueta partidas
  de banco se para como financiera, sin forma de forzarlo. Hace falta información por segmentos (fase 3).
- **Ficha (Task 16):** un dato que falta se muestra con un «—» sin más, como fija el plan.
- **Del README («Known limits of plan 5»):** las líneas `note_only` (el PDF solo rellena hoy el interés de
  arrendamientos de Inditex); sin número de acciones ESEF hasta el Plan 7; las cotizaciones europeas se dan a
  mano.
- **Del README («Known limits of plan 6»):** sin OCR (una página sin capa de texto no pasa); las páginas en
  pliego y las notas a varias columnas no se leen (Y2, aplazado); la comprobación 0b busca sus marcas en las 12
  primeras filas de la página y no solo en su cabecera, así que rechaza sin motivo la nota de arrendamientos de
  Nestlé («individual» en la prosa) y el balance en pliego de Diageo 2025 («parent company» en una columna del
  estado de cambios en el patrimonio, en la mitad derecha); el «Depreciation» de Nestlé queda sin mapear hasta
  que la skill distinga las dos tablas de su nota 8; una etiqueta con marca de nota al pie no se encuentra si
  la candidata no la cita con la marca.
- **Revisión final del Plan 6 (decisión 0011, «final review»):** la unidad impresa solo se lee en inglés; un
  intermedio puede declararse con el año siguiente al de su cierre (solo se pierde el aviso
  `ltm_basis_differs`); en un cierre de enero a marzo una cabecera con la fecha partida en dos filas rechaza
  también el informe bueno, una fecha numérica se lee con el día primero y basta que una página de notas la
  cite en prosa.
- **Puente del beneficio bruto (Task 21):** el concepto que puentea no se guarda en el detalle de la
  empresa (solo en el resultado de la comprobación); el puente solo mira el documento del beneficio bruto;
  la comprobación del balance por partes no corre en años solo comparativos de la SEC (conservador).
- **Principal de arrendamientos con extensión propia** (Inditex, Unilever): desconocido por diseño; un
  override lo recupera.
- **NIIF 15 y NIIF 9 sin lectura (Task 18):** la línea genérica (`IFRS_2018_NOTE`) sigue diciendo «2018»
  y cruza con la regla estricta. Una empresa con un ejercicio que no coincide con el año natural pudo
  adoptarlas en 2019. Es el mismo arreglo que el de ASC 606 de `6da617c`.
- **Banco de interrogatorio (Task 18):** una pregunta retórica que afirma el fallo («¿Acaso … no vende
  …?») cuenta como negada en el puntuador.
- **Plan 7, lo aparcado en la revisión de Pluxee (decisión 0013, «Parked»):** la lista entera está allí. Lo
  principal: la sesión reescribió los motivos de los jueces sin cifras, que la skill solo permite para las tesis
  de los auditores (falta una comprobación); un precio dado a mano impide guardar la cifra de la fuente, así que
  no se puede confirmar después; la comprobación de signo de `src/valor/pdf/identities.py` rechaza una
  adquisición neta positiva que es correcta; una cita dentro del título de un enlace cuenta como visible; los
  descubiertos bancarios (unos 5 millones en Pluxee) no cuentan ni como deuda ni contra la caja; la fila del
  dividendo por acción mezcla el declarado y el pagado según el año; los activos financieros corrientes se
  tratan como 0 en el VE.
- **Plan 7, lecturas de base de los competidores:** no figuran entre los juicios del run (mismo hueco que el
  recuento de un competidor, que se cerró al final del Plan 7; viene del Plan 5; lo encontró la revisión final).
- **Plan 7, documento del recuento de un competidor:** si ese recuento se apuntó con `--url`, su documento
  guardado no entra en `documents` del run (`_documents` solo lista los de la empresa y su enlazada) y la
  tabla de fuentes dice «texto no guardado». El auditor sí recibe la página citada.
- **Plan 7, lo que el plan dejó fuera:** los años 2021 y 2022 del folleto de Pluxee (156 etiquetas sin línea
  del plan; sin OCR ni lectura a mano); el anuncio oficial de derechos de voto como fuente del recuento; una
  orden `valor` lee la ruta que se le dé (cerrarlo es de la fase 2); la carrera de un enlace simbólico en la
  raíz del servidor MCP (fase 2).
- **Sin lectura humana independiente:** la comparación a ciegas de Pluxee no se hizo (sección 4).

## Límites conocidos del FFO (2026-12-27)

- **Sin beneficio atribuido no hay FFO.** Un emisor que solo etiqueta el beneficio consolidado y el patrimonio total
  no puede tener FFO: ninguna respuesta de la guía aporta `net_profit_attrib`, y el consolidado solo vale por él cuando
  el balance muestra que no hay socios minoritarios. Arreglarlo pide una medida copiada para ese beneficio.

## Límites conocidos del Plan 8

Ninguno rompe una cifra impresa. Cada entrada dice dónde, qué, por qué se aparca y qué cuesta dejarlo. Las
etiquetas como «T8-5» o «R2» son de los informes de revisión de las tareas, que viven en `.superpowers/` (fuera de
git); lo que importa de cada una está escrito en su entrada.

### Cifras y bases

- **ROIC de `compare` con fondos de clientes (revisión final, hallazgo 1; no tomado).** Dónde:
  `src/valor/compare.py` y la línea `COMPARE_FUNDS_LINE` de `src/valor/report.py`. Qué: la fila ROIC de `compare_1`
  de una empresa con fondos de clientes (Pluxee con *float* a mano y cotización: `70,6 % ✓J`) se imprime; el capital
  invertido resta toda la caja, incluida la del *float*. La línea bajo la tabla ya lo dice (nombra el ROIC y que el
  de un solo año da saltos con ese dinero). Aparcado porque rechazar la celda cambia una regla de una tabla de
  varias empresas (la etiqueta es una para todas) y no es de este plan. Coste: la cifra sigue visible en la sección 8
  con su aviso; un lector que se salte la línea se lleva un 70 %.
- **ROIC y ROCE anuales sin sufijo de base (revisión del plan; spec).** Dónde: `metrics_returns` («ROIC», «ROIC con
  arrendamientos») y «ROCE», que no llevan «(toda la caja)», mientras que «ROIC medio (toda la caja)» de la cabecera sí.
  La spec solo nombra `summary_figures`, `metrics_solidity`, `market` y `latest`. Además, el sufijo se pone si hay
  fondos en *cualquier* año y el ROIC de un solo año se rechaza solo si los hay en *ese* año (observación de la
  revisión de la Task 10). Coste: un lector puede preguntarse con qué caja se calculó el ROIC anual; barato de
  arreglar (una etiqueta) pero cambia filas que hoy son idénticas byte a byte.
- **El ROIC no tiene base de caja propia (aplazado por la spec).** Dónde: `metrics/blocks.py` (capital invertido =
  patrimonio + deuda + capital temporal − liquidez). Qué: no hay un ROIC «solo caja propia». Aparcado porque el
  capital invertido de una empresa con *float* necesita más que restar otra cifra (qué parte del capital de
  trabajo es del cliente) y la spec lo excluye. Coste: para Pluxee la cabecera deja el ROIC de un año en «—» y la
  media «toda la caja»; no hay una lectura propia del ROIC.
- **Un año carve-out dentro de una media (aplazado por la spec; punto 9 de la sección 5).** Dónde: las medias de
  ROCE/ROIC y el CAGR de BPA. Qué: no se excluye el año de cuentas combinadas de una media; la media lleva la marca
  C. Coste: una media de 3 años de Pluxee arranca en un año de cuentas combinadas.
- **«ROCE medio (3 años) ✓C» en la cabecera (Task 17).** Dónde: `keyfigures.py`, fila ROCE. Qué: es la medida
  preferida y no un relleno, así que la regla 4 (sin relleno con marca C) no la alcanza y se muestra con la C.
  Aparcado: es la letra de la spec. Coste: una fila que rechazar si Josemi decide que no (ver «Para Josemi»).
- **Sin caso real de `leases_inside_debt` en el FCF simple (peritos de la spec, «No se pudo verificar»).** Dónde:
  `metrics/capex.py`, rama `leases_inside_debt` de `fcf_simple_flow`. Qué: la rama está probada con una ficha, pero
  ninguna empresa de los datos congelados la alcanza; Micron la fija en su prueba. Coste: un error de esa rama solo
  aparecería con una empresa nueva.
- **Cifras clave de Golar: el Plan 8 añade celdas vacías (Task 17).** Dónde: nota de Golar (357 celdas vacías antes,
  377 después). Qué: las filas nuevas (una en `metrics_cash`, el FCF simple antes de arrendamientos; dos en `metrics_growth`, los CAGR
  a 3 años) están vacías porque el *capex* sigue siendo un hueco; cada una dice por qué. Coste: el contador de celdas
  vacías de Golar sube sin que haya una pérdida real. Hasta que el *capex* de Golar se resuelva (ver «FCF de Golar»
  más arriba), no hay mejora de cifras.

### Caja propia (`valor own-cash`)

- **Caja propia sobre datos desfasados (Task 8, T8-5).** Dónde: `cmd_own_cash` (`_resolve_stored`, no `_analysable`) y
  la marca `exceeds_liquid` del cruce, congelada al registrar. Qué: se puede registrar sobre datos que `metrics`
  rechazaría por desfasados; el cruce contra la liquidez sale de esos datos. `share-count` hace lo mismo. Aparcado
  porque el arreglo (recalcular `exceeds_liquid` al analizar, o rechazar datos desfasados en las dos órdenes) es un
  cambio de diseño. Coste: la marca puede ser falsa en cualquier sentido hasta que se vuelva a registrar.
- **Un registro de un año sin fondos sigue en los juicios de la ejecución (R2, `cli.py`).**
  Qué: desde `5c547e5` el análisis ignora una caja propia de un año en el que la empresa ya no tiene fondos de
  clientes, pero el fichero de la ejecución sigue listándola en `judgements.own_cash`, y entonces la pregunta
  obligatoria del interrogatorio se hace sin cifra en la nota. Salida: `valor own-cash <empresa> remove <id>`.
  Aparcado: el comportamiento es anterior para un registro de un año antiguo. Coste: una pregunta obligatoria sin
  objeto en un caso raro.
- **Un registro solo de un año anterior al último (revisión final, hallazgo 5, y sugerencia para `writing.md`).**
  Dónde: `plugin/skills/value-analyst/references/writing.md` y `report.py`. Qué: sin registro del último año no hay
  aviso de que se registre el último, y la cifra de solidez de ese año antiguo no lleva línea de fuente. La
  sugerencia: que `writing.md` diga que, si solo hay un registro de un año anterior, la prosa lo dice y avisa de que
  la base única puede sobrestimar la caja. No va contra la spec. Coste: una nota que cita una cifra de caja propia
  vieja sin decirlo (la Task 19 no lo midió: el encargo de la nota de pago nombró la orden y la página).
- **Una cifra entre paréntesis se acepta como positiva (T7-I2).** Dónde: `owncash.printed_values`. Qué: `(548)` se
  acepta como 548, porque la prosa imprime «(€548 million)» y no se distingue de una celda negativa de una tabla.
  Aparcado: la red es el cruce con la liquidez y la pregunta obligatoria del interrogatorio. Coste: un negativo
  citado como caja propia solo lo pararía la pregunta.
- **Falso rechazo con columnas de cifras muy apretadas (T7-I1).** Dónde: la guarda por geometría de
  `owncash.py`. Qué: una cita con dos cifras agrupadas sí pasa, pero una página con los dígitos de una columna muy
  juntos puede rechazar una cita buena; no entra ninguna cifra mal. Cura: alargar la cita. Coste: una vuelta más del
  analista.
- **Notas menores de la Task 11 (T11-N1 a N3).** N1: la frase «the id of a {label} is a whole number» de
  `_count_name` no está fijada por ninguna prueba (el código `audit_copy_bad_id` sí). N2:
  `[commands.own-cash].reads` del contrato no está atado a una salida real (`own-cash` está en el conjunto
  `untested`, igual que `share-count`; así lo manda el brief). N3: `judgements.own_cash` se ordena por (año, id) y
  `share_counts` por id; ningún consumidor depende de eso. Aparcado: solo redacción y un orden que nadie lee. Coste: ninguno
  hoy.
- **La nota de caja propia en la tabla `market` de Pluxee (T10, a mirar).** Dónde: `report.py`, `market_table`. Qué:
  con fondos de clientes, la nota de cada rentabilidad simple se numera antes que las de las demás filas (toda la
  caja primero, caja propia después), porque se mantuvo el orden de las notas de una empresa sin fondos byte a
  byte; ningún golden dibuja esas filas con cotización. Coste: una renumeración en la nota de Pluxee con cotización
  y caja propia; se ve en la medida de la Task 17 o en la nota de pago.
- **Sufijos de base como literales en `reasons.py` (T10, hallazgo 3).** Dónde: `src/valor/reasons.py`.
  Qué: los literales «(solo caja propia)» repiten `OWN_CASH_ONLY`; `report.py` ya usa la constante. Es de la Task 9,
  fuera del diff revisado. Coste: un segundo sitio donde cambiar el texto.
- **Una sola fuente de etiquetas de las rentabilidades simples (T6-M8).** Dónde: `report.py`, `SIMPLE_YIELDS` (una
  tupla de 4 que la Task 10 consume «sin tocar»). Qué: las etiquetas viven en dos sitios. Coste: una etiqueta que
  cambie en uno y no en otro.
- **La procedencia larga del precio no está en el anexo (T6-pre).** Dónde: plantilla v2 (`templates/note.md`) y la
  tabla `market`. Qué: la spec decía «procedencia completa del precio en el anexo»; se cumple apuntando a la tabla
  `market` de la sección 4, que no se repite. Coste: si Josemi la quiere en el anexo, una línea en la plantilla
  (ver «Para Josemi»).
- **Filas cortas de historia sin fijar en tres empresas (T4).** Dónde: `tests/test_report_golden.py` y similares. Qué:
  el cierre «Sin datos por historia corta» y las filas que salen están fijados en AAPL, KO, WMT y Pluxee, pero no en
  Inditex, Diageo ni Unilever (siete ejercicios guardados: pierden las dos filas de CAGR a 10 años de
  `metrics_growth`). Coste: la regla podría apagarse en esas tres sin que una prueba lo note.

### Cuenta de acciones (`share-count`), anterior al Plan 8

- **`sharecount.add` deja ficheros huérfanos si falla a medias (revisión del plan, B-I5).** Dónde:
  `src/valor/sharecount.py`, `add`. Qué: los documentos (PDF y texto) se escriben antes de comprobar que el recuento
  no está ya vigente; si falla, quedan ficheros sin fila. `add_own_cash` ya lo hace bien (consulta primero,
  `IntegrityError` como red de una carrera, y limpia lo que creó). **No se arregla en `sharecount`** en este plan:
  es de antes y su propia revisión. Coste: ficheros sueltos en la carpeta de documentos tras un intento rechazado
  con `--url`.
- **`share-count remove` ignora las opciones de añadir (T8-4).** Dónde: `cmd_share_count`. Qué: `share-count <empresa>
  remove <id> --amount …` quita y calla las opciones; `own-cash` ya lo trata como error de uso. Aparcado para no tocar
  `share-count` en este plan. Coste: quien suele añadir opciones a `remove` no se entera de que no hacen nada.

### Leyenda, plantilla y PDF

- **Una palabra de unidad entre la cifra y la marca esconde la marca (Task 13).** Dónde: `marks.marks_in_table`. Qué:
  se lee una marca solo si la palabra anterior más cercana (sin contar `[n]`) lleva un dígito o es `%`; el análisis de
  AAPL, KO, WMT, MU y Pluxee mostró que `%` es la única unidad que se interpone. Una unidad nueva escrita como
  palabra suelta antes de una marca ocultaría esa marca de la leyenda. Coste: una marca que falte en la leyenda de una
  nota con un formato nuevo; la regla se repasa si aparece.
- **Una celda `OFFICIAL_INCONSISTENT` pierde `P½` (Task 9, nota al margen).** Dónde: `STRENGTH`/`weakest`. Qué: un EV,
  FCF o deuda con estado `OFFICIAL_INCONSISTENT` sale como `✓!J` y no lleva `P½`. Es la semántica previa de `STRENGTH`.
  Coste: una cifra de caja propia con estado inconsistente se ve como oficial a secas.
- **`with_interrogation` conserva la leyenda vieja de la ejecución (Task 13, relectura).** Dónde: `with_interrogation`,
  que reescribe el fichero de la ejecución (`src/valor/interrogation.py`). Qué: `{**run, …}`
  conserva la `legend` que calculó `report-tables` y no la recalcula con la tabla del interrogatorio; la revisión
  de la Task 13 lo dejó como «no es una regresión». Coste: si esa tabla trajera una marca que las demás no tienen,
  la leyenda de la versión 2 no la nombraría.
- **`check-pdf` compara la leyenda por subcadena (Task 13, M2).** Dónde: `src/valor/pdfcheck.py`. Qué: un texto añadido
  al final de la leyenda pasa; ya era así antes. Apretarlo arriesga la versión 1. El PDF lo genera el propio motor.
  Coste: un PDF retocado a mano con texto extra en la leyenda pasa.
- **Código muerto de la Task 13 (N2, N3).** Dónde: `pdfcheck.py` (`if not wanted: return set()`), guardas
  redundantes en `marks_in_table`, `legend_html([])` inalcanzable. Coste: ninguno; ruido.
- **`check-delivery` lee la nota antes que la versión (T12-NIT3).** Dónde: `cli.py` (`cmd_check_delivery`). Qué: una nota que falta
  con versión 3 contesta `io` y no `template_version_unknown`; las otras tres órdenes miran antes la versión. Aparcado:
  el brief y su fila de mutación fijan el orden. Coste: un código raro en una ejecución que el motor no puede leer.
- **Sin prueba inversa del contrato de `template_version_unknown` (T12-NIT6, anterior al Plan 8).** Dónde:
  `tests/test_skill_contract.py` (la prueba que ata cada código al mando de su orden). Qué: listar el código bajo `render-note` sin que se emita no lo notaría nadie
  (hoy es exacto, comprobado por AST). Coste: un código en el contrato que nada emite.
- **El mensaje del motor de `template_version_unknown` aconseja lo que la skill prohíbe (Task 14, hallazgo 3).**
  Dónde: el texto del error en `cli.py`; el paso 8 de `SKILL.md`. Qué: el motor sugiere volver a correr
  `report-tables` y la skill manda parar; se resolvió añadiendo en la skill «aunque el mensaje sugiera correr
  `report-tables` otra vez». Arreglo limpio: cambiar el mensaje del motor. Coste: dos textos que se contradicen.
- **Texto de la skill: resto de las notas de la Task 14 (hallazgo 9 y el resto del 8).** Dónde: `references/interrogation.md`,
  `esef.md`, `writing.md`. Hallazgo 9: el «dato que la resolvería» que se añade tras el interrogatorio frente al
  apartado 3 de `interrogation.md` (diseño de la spec). Del 8, aparcado salvo el primer punto: «but unrestricted by
  itself» es ambiguo, una línea demasiado larga y «solo con referencias del motor» en el hueco. Coste: redacción.
- **Docstring de `count_note.py` (Task 15, NIT).** Dónde: `tools/count_note.py`. Qué: cita la decisión 0014 y hace falta `PYTHONPATH=<árbol>/src` incluso para contar la ejecución del Plan 7. Coste: ninguno.
- **El contador no cuenta los códigos de las celdas (Task 15, M3).** Qué: `count_note.py` mide códigos solo en líneas
  de nota al pie; las celdas las escanea aparte `tests/test_no_raw_codes.py` con su patrón. Coste: la medida del contador
  y la prueba son dos reglas.
- **Pruebas aparcadas de la Task 16 (B4, B6).** B4: dos mutantes sobreviven a todo, F10 (la caja propia deja de ser un
  juicio: `P½` sin `J`) y G2 (el texto de la leyenda de `J`); la `J` de la caja propia se fija en datos sintéticos en
  las Tasks 9 y 10, no en un golden. B6: los fijados de las cuatro empresas de la SEC son una fotografía del motor
  del Plan 7 (intención declarada). Coste: un cambio de esas piezas no lo cazaría un golden.
- **Tres empresas ESEF fuera de la prueba de códigos crudos (plan, «lo que deja fuera»).** Dónde:
  `tests/test_no_raw_codes.py`: cubre Apple, Coca-Cola, Walmart, Micron y Pluxee. Diageo, Inditex y Unilever
  (`tests/golden/esef/`) no están, porque `valor fetch` necesita un ISIN que ningún fichero del repositorio trae.
  Quien añada ese ISIN a las pruebas amplía la prueba. Coste: un código crudo en una de las tres no lo cazaría.

### Pruebas de mutación y herramientas

- **Filas de `tools/mutations.toml` BROKEN (anteriores y de acumulación).** Dónde: `tools/mutations.toml` (solo se
  añade, nunca se borra). Qué: la planificadora contó 121 al empezar el Plan 8 y 122 en `5c547e5`; el recuento
  exacto, hecho sin ejecutar `mutate.py` sobre `be14703`, es de 183 de 3 879 filas (144 de planes anteriores, 39 del
  Plan 9; sección 6). Cada fila cuyo texto viejo se reescribe deja de coincidir. Aparcado: decidir si las filas
  superadas llevan una marca o se archivan es de un plan de herramientas. Coste: un `mutate.py` sobre todo el
  fichero da cientos de BROKEN que hay que saber que no son fallos.
- **Filas viejas que el Plan 8 dejó sin objetivo (T11-M1 y otras).** Qué: los cinco p7-8, `p4-7` (`TURN_OFFSET`),
  `p7-final` (orden de los recuentos), uno de `p4-12`, dos o tres `p3-14`/`p3-15`, uno de `p8-7` sobre `owncash.py`,
  dos de `p7-review-6` en `cli.py` y una de `p8-final` («doble punto»). Cada una tiene una fila de sustitución
  añadida. Coste: ruido en `mutate.py`.
- **Dos filas BROKEN de `p8-14` (Task 14).** Qué: dos filas de la ronda 0 se superaron por texto y se dejaron (el fichero
  es de solo añadir); las sustituyen filas añadidas. `mutate.py --task p8-14` informa 2 BROKEN que son sabidas. Coste:
  ninguno; hay que saberlo.

### Sondas anteriores al Plan 9 (se vieron al sondear los datos congelados durante el Plan 8)

Son la observación de entonces; lo que el Plan 9 resolvió de esto o dejó abierto está en la sección 6.

- **`da_total` sin etiquetar en Unilever y Diageo ESEF.** Qué: el único D&A etiquetado es un concepto combinado de
  D&A con deterioro que el mapeo no lee, así que `da_total` es `not_tagged`; en Pluxee y Diageo SEC 2020-22 el
  `da_total` ya contiene el deterioro (riesgo de contarlo dos veces). Coste: el FCF normalizado de esas empresas es «no
  lo sé» hasta que un `override` mapee el concepto.
- **Inditex: `associates_share` ausente aunque la etiqueta existe.** Qué: `ifrs-full:ShareOfProfitLossOfJointVenturesAccounted
  ForUsingEquityMethod` (33, 58, 53, 72, 99, 102) está etiquetado, y el mapeo da `missing / not_tagged` los seis años;
  coincide con su ajuste de caja, o sea, sin dividendos de los negocios conjuntos. Coste: el resultado por puesta en
  equivalencia queda sin leer.
- **Diageo SEC: la etiqueta de año no es el ejercicio.** Qué: en el mundo de la SEC (20-F) el año 2022 es el cerrado el
  2023-06-30, así que el ejercicio cerrado el 2022-06-30 no tiene etiqueta; el mundo ESEF etiqueta por fecha de cierre.
  Diageo ESEF 2021 es un hueco (`filing_missing`: informe en GBP, moneda de la empresa USD). Coste: comparar los dos
  mundos de Diageo año a año da desfases.

### Operación y despliegue

- **El almacén real estaba en V4, no en V6 (Task 18).** Qué: el plan prometía «versión 6 → 7»; el almacén real estaba en V4 y migró a V7 de golpe, así que las
  migraciones 5 y 6 de planes anteriores corrieron junto con la de este (sin cambio de filas). Un plan que
  suba la versión del esquema debe leer la versión real antes de prometer el salto. Coste: una comprobación del plan
  que no dice la verdad.
- **El almacén de la entrega congelada de Pluxee no se migra (Task 18).** Dónde: `/home/josemi/valor-entregas/datos`
  (V6). El motor nuevo no lo abre; `check-delivery` no abre almacén. Cualquier cosa que haya que rehacer pasa por una
  copia migrada (`datos-2`). Coste: no se puede analizar de nuevo sobre el almacén de la entrega con el motor nuevo.
- **La corrección de las dos entregas congeladas no se hace (plan, «lo que deja fuera»).** Una nota nueva es una
  entrega nueva: la de Pluxee es `Pluxee-2/` (Task 19, 2026-12-09); la de Golar, cuando Josemi la pida. Coste: Golar sigue con sus códigos
  crudos (117 líneas de nota al pie por el contador) y la plantilla antigua.
- **El servidor MCP no está desplegado ni cambia (fase 2).** `own-cash` no se expone (escribe, como `share-count`).
  Sigue en fase 2 con las limitaciones de la sección «Plan 7, lo que el plan dejó fuera».

### Nota de pago de Pluxee (Task 19, 2026-12-09)

- **La regla del ancla salta con una frase que solo informa de la retirada.** Dónde: la comprobación
  `withdrawn_still_in_note` de `valor interrogation`. Qué: el ancla es el nombre de la línea («Deuda financiera a
  corto plazo»), así que una frase que dice que el override se retiró y qué falta por ello, sin afirmar lo
  retirado, la hace saltar igual. La sesión la esquivó cambiando el nombre a «deuda financiera corriente» en tres
  frases (el resumen, los veredictos de los overrides y la competencia); se aceptó porque ninguna afirma lo
  retirado. Aparcado: distinguir informar de afirmar necesita una regla de lectura de la frase, no un ancla. Coste:
  el analista reescribe con otro nombre una frase que era verdad y que el lector ve con un nombre de línea distinto.
- **Una nota de pago sin precio vacía la mitad de la cabecera.** Qué: el precio de 11,86 EUR de la entrega congelada
  lo leyó a mano la primera sesión de aquella entrega desde dos páginas guardadas; la sesión nueva no registró
  precio: halló una sola fuente de cotización (StreetInsider e Investing contestaron 403). Coste: las cuatro rentabilidades de la cabecera en «—» (también las del FCF
  normalizado). La salida es de Josemi (ver «Para Josemi» de la sección 5).
- **El encargo de la nota de pago nombró la orden de caja propia y su página.** Qué: el resultado no dice si la skill
  sola encontraría la página 102 del informe. Coste: la medida de la skill queda sin hacer.
- **El criterio 1 de la spec se midió dos veces con resultado distinto.** Qué: la medida del 2026-12-07 (con precio
  y caja propia, copia de datos) dio 3 de 11 y la nota de pago, 9 de 11. El criterio no se reescribe; la causa es
  del dato. Coste: ninguno hoy; conviene saberlo al comparar.
- **La cuenta a mano de la spec (109 líneas de nota al pie y 83 de código) no coincide con el contador (137 y 89).**
  Qué: el contador de `tools/count_note.py` aplica `RAW_CODE` a la nota congelada y da 137 y 89 (21 ids y 156
  celdas vacías coinciden); la spec lo contó a mano (83 = 76 líneas «código:» más 7 códigos sueltos, según la
  revisión de los peritos). No se sabe de dónde salen las 28 y las 6 de diferencia. Valen las del contador y la spec
  lleva una nota en sus dos líneas base. Coste: ninguno, con la regla escrita.

- **El último periodo no recibe los cortes por cambio de norma.** Qué: la rejilla de `latest.py` (línea 519, la de los
  intermedios) se crea sin los informes, las condiciones ni la norma que sí reciben el análisis anual y Graham
  (`breaks.grid_inputs`). Importa con la NIIF 18 en 2027. Coste hasta entonces: ninguno conocido.

## Cifras leídas en una imagen: lo que tapa y no se ve

`valor image-table` rechaza la imagen con texto encima (aunque empiece fuera) y la que lleva encima un
relleno opaco, un trazo opaco de 2 pt o más, o un sombreado dibujado después. No mira: un trazo más fino (un
guion de 1 pt blanco taparía un signo menos), ni el recorte de un relleno por una máscara de recorte (rechaza
de más), ni un modo de mezcla.
Coste: una tabla así llegaría a los lectores con lo que se ve, no con lo que la imagen guarda.

### Revisión final de la base de financieras (2026-12-27)

- **Una empresa solo de PDF con una aseguradora dentro y sin `insurance_liabilities` registrado se compara a través
  de la NIIF 17 sin decir nada.** Qué: el corte de la NIIF 17 para quien tiene una aseguradora dentro se decide por
  los pasivos por seguros etiquetados o registrados; un PDF no etiqueta, y sin el registro no hay cifra que mirar.
  Coste: crecimientos y medias de 2022 sobre bases distintas, sin aviso.

## Cifras leídas en una imagen: el año

- **Una rentabilidad por ciudad o por sector con el año solo en el título se rechaza** (`image_year_not_named`).
  Qué: en una columna sin año, entre varias, el cociente no se acepta aunque el título diga el año. Es a
  propósito: esas columnas pueden ser «Importe» y «Saldo inicial», y una cifra mala dentro cuesta más que
  diez rechazos. Así, el rendimiento por zonas («Paris 8e | Total») con el año solo en el título no entra.
  Coste: la cifra queda como hueco.
- **Las palabras sin número que rechazan son una lista, y una lista no se cierra.** Qué: se rechazan el saldo
  inicial («al inicio», «début de période»), lo reexpresado, los objetivos y las previsiones, «Pro forma»,
  «Plan 2025» y «PF 2025»; «Publié» se admite. Otra palabra que diga lo mismo pasaría. Coste: una cifra de
  otro año o que la empresa no ha publicado como tal; la quedan los peritos, que ven la imagen.
- **Un número de dos cifras unido a otro que parece un mes es un año.** Qué: un tramo como «10-20 años» en un
  epígrafe usado por la comprobación se toma por octubre de 2020 y rechaza la tabla. Coste: un hueco.

## Al abrir bancos y aseguradoras (2026-12-28)

Lo que se probó con informes reales: Bankinter, Unicaja e ING de principio a fin (cifras a mano iguales que las del
motor), seis aseguradoras y las dos cifras en imagen de Colonial. Falta una nota completa, con interrogatorio, de un
banco y de una aseguradora. Límites conocidos:

- **La pregunta «¿esa línea de préstamos lleva bonos?» se puede contestar con una frase que no viene al caso.** Qué:
  el motor exige un pasaje y rechaza el que nombra títulos de deuda, pero no entiende si el pasaje contesta. Coste:
  un banco que viva de comisiones podría entrar; los auditores leen la cita.
- **Una definición de otra medida se acepta.** Qué: en Bankinter la cobertura entró con la frase de la morosidad.
  La guía lo avisa; el motor no lo comprueba. Coste: una nota al pie equivocada, no la cifra.
- **El capital exigido puede ser el del año anterior.** Qué: se anotó el 8,36 % de diciembre de 2024 para el cierre
  de 2025. La guía lo avisa; el motor no lee la fecha de la cita. Coste: unas décimas en el margen de capital.
- **Una aseguradora de ahorro con un saldo NIIF y unas primas por debajo del 10 % entraría con `--kind general`.**
  Coste: se analizaría como empresa normal, después de que una persona lo pida.
- **Una fila corta sigue sin poder citarse en la prosa de la nota**, salvo que sea la cita del propio registro.
- **Presentación.** La casilla «Valor contable tangible por acción más dividendos» no dice que es un crecimiento; la
  columna «Página» de las cifras copiadas no dice de qué documento; la prosa repite el identificador de 64 letras.
- **Tres filas de mutación no guardan nada** (`bank-10` «Tier 1» y «NIIF 17», `fin-12` «the table of stability»): las
  dos primeras apuntan a nombres que `NAMES` ya deja libres; la tercera, a una línea que ya no escribe nada.
- **Las copias congeladas de las seis aseguradoras no están en el repositorio**: `filings.xbrl.org` no respondió la
  noche del 27 al 28. Su prueba pasa con las copias locales. Orden: `tools/capture_esef.py`.
