# value-analyst — Plan 1: cimientos del motor, spikes y vía SEC

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dejar construido y probado el núcleo determinista de `valor` para empresas que presentan a la SEC bajo US GAAP (buscar, descargar, normalizar al plan de cuentas común, comprobar identidades contables, guardar con procedencia —también las cifras de los informes trimestrales, aparte de los diez años— y mostrar los datos con `valor accounts`/`gaps`/`override`), y cerrar por escrito, con una decisión registrada cada uno, los cuatro puntos abiertos de la spec que bloquean los planes siguientes.

**Architecture:** Un paquete Python `valor` (`src/valor/`) con módulos pequeños y una sola responsabilidad: tipos (`model`), almacén SQLite (`store`), descarga con caché en disco (`http`), plan de cuentas y mapeo en TOML versionado (`chart`, `data/`), acceso a la SEC (`sec/`), selección y normalización (`periods`, `select`, `splits`, `normalise`, `interim`), comprobaciones (`integrity`), documentos (`documents`, `sec/instance`) y la orden de línea de comandos (`cli`, `pipeline`). Todo es determinista: ningún LLM participa, ningún hueco se rellena con una estimación y las pruebas corren siempre contra datos congelados (caché pre-rellenada y modo `offline`), nunca contra la red.

**Tech Stack:** Python >= 3.11 (el entorno tiene 3.14.4), `httpx`, `lxml`, SQLite de la biblioteca estándar, `pytest`, `ruff`. Solo para los spikes: `pillow`, `reportlab`, `pypdf`, `weasyprint`, `pymupdf`. Sin `uv` ni `pdftotext` instalados en esta máquina (ver «Prerrequisitos»).

**Spec:** `docs/superpowers/specs/2026-10-21-value-analyst-design.md` (commit `83bd1b9`). Este plan se reescribió dos veces. La primera, tras la revisión independiente del plan anterior (`7376272`) y tres cambios de la spec (overrides sin aprobación, Pluxee y fondos de clientes, periodo más reciente). La segunda, tras la revisión del plan `3c46b3c` (0 críticos, 4 importantes, 6 menores) y el cambio de la spec que fija el **orden de candidatos** y la reexpresión (`83bd1b9`): los candidatos de una línea tienen rango, las reexpresiones sucesivas son `restated` con su historia, el patrimonio temporal (*mezzanine*) entra en la identidad del balance, las overrides ganan al mapeo y dicen su efecto, y los tickers se comparan igual en todas las órdenes. El código de las tareas se reconstruyó y se volvió a ejecutar entero, tarea a tarea, con solo los ficheros que existen hasta esa tarea.

## Prerrequisitos (los pone una persona, no el plan)

1. **User-Agent de la SEC.** La SEC rechaza las peticiones sin identificación (probado el 2026-10-21: devolvió «Undeclared Automated Tool»). Josemi lo tiene ya definido en `~/.config/valor/config.toml` (`sec_user_agent`; comprobado el 2026-10-21 solo por su presencia, sin imprimirlo); alternativa: `VALOR_SEC_USER_AGENT="Nombre Apellido correo@dominio"` en el entorno. Nunca va en el repositorio. Las Tasks 1–17 se ejecutan enteras con datos sintéticos y modo `offline`; la Task 18 (captura de los datos reales) lo necesita y ya se puede ejecutar.
2. **`poppler-utils`** (`sudo apt install poppler-utils`, solo Josemi: no hay `sudo` para el agente). No hace falta en este plan, pero el Plan 6 (importación de PDF) usa `pdftotext -layout`, y la herramienta de lectura de PDF por páginas necesita `pdftoppm`. Se pide ya para que no bloquee más adelante.
3. **Claves gratuitas de cotizaciones** solo si el spike de la Task 2 lo decide así (ver su registro de decisión). El plan se detiene en ese punto y se lo dice a Josemi.

## Global Constraints

Todas las tareas las cumplen implícitamente; los valores salen de la spec.

- Repositorio: Python, ficheros en inglés, comandos y mensajes de commit en inglés. Cada commit con `git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit` (dirección noreply de GitHub, nunca el Gmail) más los trailers que dé el encargo. Nunca `git push`, nunca abrir PR.
- Procedencia en cada valor: `source`, `document` (número de accesión), `concept`, periodo y `fiscal_year`. `fiscal_year` es la etiqueta del propio emisor, tomada del informe anual cuyo periodo es ese; **nunca** el `fy` del hecho (en los datos de la SEC `fy` describe el informe, no el hecho).
- Estados: `official`, `official_inconsistent`, `pdf_checked`, `pdf_checked_partial`, `pdf_single`, `conflict`, `unverified`, `missing`, `not_meaningful`. Marcas: `estimate`, `judgement`, `carve_out`, `interim`, `restated`, `basis_break`. Los estados `missing`, `unverified`, `conflict` y `not_meaningful` llevan `value = None` y un `reason`. **No existe ningún camino de código que rellene un hueco con una estimación.** Los motivos que escriben varios módulos son constantes de `model.py` (`NOT_TAGGED`, `NO_FILING_FOR_YEAR`, `NO_MAPPING`, `SPLIT_ADJUSTMENT_UNKNOWN`, `INSUFFICIENT_HISTORY`), para que no se desincronicen.
- Importes siempre `Decimal` (el JSON se lee con `parse_float=Decimal`), nunca `float`. Las cifras XBRL se guardan en valor absoluto (escala 1).
- Un fallo de red o de fuente se dice con claridad; **sin respaldo silencioso a otra fuente**. Un documento que no se puede bajar queda anotado como `source_unavailable:<detalle>` en la exploración de extensiones.
- **Una `override` no pasa por ninguna aprobación** (Josemi, 2026-10-21; la aplica la skill): queda activa desde que se crea y rige a partir del siguiente `fetch`. Lo que la mantiene honesta es que se ve y se puede deshacer: toda cifra que depende de una lleva la marca `judgement` (J) y `detail.override_id`; `valor gaps` las lista todas con su justificación y su marca `semantic`; el interrogatorio del Plan 4 pregunta por cada una; el `fetch` y `valor gaps` dicen cuántas cifras cambió cada una, o por qué ninguna; `valor override remove <id>` la da de baja (se conserva la fila con `removed_at`) y sus cifras vuelven a `missing:no_mapping`.
- Los hechos de los informes trimestrales posteriores al último informe anual **no se tiran**: se guardan marcados `interim`, con su duración, y quedan fuera de la serie de diez años (`Store.facts` los excluye si no se pide lo contrario). Nada se deriva ni se anualiza en este plan.
- Interfaz de línea de comandos: JSON por stdout, tabla legible con `--table`; los errores también salen en JSON con código de salida (0 correcto, 1 error, 2 empresa ambigua, 3 fuera de alcance); un error de uso de la línea de comandos también es JSON y sale con 1, nunca con el 2 de argparse. Nombres de las órdenes tal como en la spec: `find`, `fetch`, `accounts`, `gaps`, `override`, `override remove`; `status` es la orden de lectura que la spec pide para el servidor MCP. `latest`, `metrics`, etc. son de planes posteriores (hoja de ruta). Un ticker se compara siempre con `ticker_key` (`BRK.B`, `brk b` y `BRK-B` son uno), en todas las órdenes.
- SEC: User-Agent descriptivo con contacto, tomado de la configuración local; como máximo 10 peticiones por segundo (`min_interval = 0.11`). Los datos locales (caché, base de datos, documentos) viven fuera del repositorio.
- Las pruebas **nunca** tocan la red. Los datos congelados son una caché de disco pre-rellenada leída en modo `offline`.
- Alcance de este plan: solo empresas SEC con `us-gaap`; las financieras (SIC 6000–6799) y los emisores SEC que reportan en IFRS se rechazan con `out_of_scope` y el motivo.

## Decisiones que toma este plan (no están en la spec, o la precisan)

1. **El plan de cuentas tiene 84 líneas**, no «unas 60»: separar las líneas que la spec agrupa (dividendos, recompras, deuda emitida/amortizada, amortizaciones por tipo) evita derivar nada, y tres más (efectivo restringido, fondos de clientes y sus obligaciones) salen de la regla de la spec sobre fondos de clientes (decisión 20), y una (`temporary_equity`) de la identidad del balance (decisión 22). La lista está en `src/valor/data/chart.toml`; **el Plan 2 la revisa y la cierra** con las métricas a la vista.
2. **Solo se mapea `us-gaap`.** Un emisor SEC que reporta en `ifrs-full` (p. ej. un 20-F) se rechaza como `out_of_scope` hasta el Plan 5 (hay una prueba de ese rechazo: sin ella, el emisor saldría como «empresa sin datos»).
3. **Sin sumas de componentes ni derivaciones.** Si el emisor no etiqueta una línea con un concepto candidato, la línea sale `missing` con `reason = not_tagged`. Las reglas de suma (deuda = corto + largo, fondos de clientes corrientes + no corrientes…) llegan con el Plan 2 —las que las métricas necesitan— y el Plan 5 —las que el mapeo IFRS necesita—.
4. **Tolerancia de redondeo.** Cada cifra se supone redondeada a su unidad más gruesa visible (tope 1e6, mínimo 3 cifras significativas para suponer redondeo: así 1.000.000 no se toma por «redondeado al millón»). Dos reglas, y cada una es la de la spec: para decir que dos informes dan *el mismo valor* (`same_value`), media unidad de la más gruesa de las dos cifras; para las *identidades contables*, **una unidad del último dígito de cada término sumado** (spec, «one unit of the last reported digit per summed line»).
5. **«Empresa financiera» = SIC 6000–6799**, incluidos los 65xx (inmobiliarias) hasta que el Plan 5 decida. Fondos de clientes y efectivo restringido no hacen financiera a una empresa (decisión 20): el Plan 5 comprobará que Pluxee no se excluye por esto.
6. **Una identidad que falla marca como `official_inconsistent` todas las cifras `official` de ese estado financiero y ese año**, con `detail.failed_identities`. No intenta adivinar cuál de las cifras es la mala.
7. **Variantes de identidad para emisores sin minoritarios** (`skip_if_untagged` / `only_if_untagged`): si no etiquetan `total_equity` ni `minorities_bs`, el balance se comprueba con `equity_attrib`. Sin esto, un balance descuadrado pasaba sin ser comprobado. Y el fetch dice qué identidades **pasaron** (`identities_passed`), no solo cuáles fallaron: una identidad cuyo dato falta se omite, no se aprueba.
8. **Overrides sin aprobación (spec `337b8ea`), que ganan al mapeo y dicen su efecto.** `valor override <empresa> <concepto|etiqueta> <línea> --from --to --reason "…" [--semantic] [--sign 1|-1]` crea la override activa. (a) `--semantic` guarda un booleano que sale en cada cifra (`detail.override_semantic`) y en `gaps`. (b) El **signo** ya no está fijado a +1: por omisión es el de la primera candidata de la línea (`Mapping.default_sign`: un capex etiquetado en positivo sale negativo), y `--sign` lo fuerza. (c) Dos overrides activas con la misma empresa, clave y periodos se rechazan, y una retirada libera su clave. (d) `remove` es baja lógica; se conserva la fila marcada para que sus cifras digan `missing:no_mapping` (y no «sin etiquetar») y `gaps` siga mostrando la historia. (e) **Una override tiene rango `-1`**: gana a todo candidato del mapeo y sustituye al candidato del mismo concepto, así que da la cifra también cuando la línea estaba en conflicto o el concepto ya figuraba en el mapeo, y **siempre lleva la marca J** (la segunda revisión encontró que una override que coincidía con un concepto estándar no la llevaba y que sobre una línea en conflicto decía «aplicada» sin cambiar nada). Lo que desplaza queda en `detail.shadowed` con `why = overridden`. (f) **Una override que no cambia nada lo dice**: `override_effects` cuenta las cifras con su `override_id` y el informe del `fetch` y `gaps` dan `figures` y `effect` (`applied`, `no_effect` con el motivo, `inactive` para una clave de etiqueta de PDF —solo vale en el Plan 6—, `removed`); `valor override` no promete «se aplicará» si la clave es de etiqueta. Una fecha mal escrita es un `OverrideError`. No hay barrera técnica alguna entre el modelo y la base de datos (comparten usuario Unix): lo que se defiende es la visibilidad y el ataque posterior, que es lo que la spec decidió.
9. **Inline XBRL solo para la exploración de extensiones.** Los informes sin inline XBRL (antes de 2019–2021) quedan anotados como `no_inline_xbrl`; el rastreo de la instancia XBRL anterior a iXBRL se deja al Plan 5. El parser se prueba, además de con HTML sintético, con **un documento principal real de Apple** (FY2023, recortado a la cabecera y a los hechos), guardado con los datos congelados.
10. **Solo se usan informes anuales** (`10-K`, `10-K405`, `10-KT`, `20-F`, `40-F`; las enmiendas `/A` cuentan para elegir valores pero no para etiquetar años). Los periodos de transición de `10-KT` no duran 12 meses y por tanto no entran como año (350–380 días, con pruebas en 349/350/380/381 días); el Plan 2 los marcará en las medias. Los hechos de **10-Q** no se usan para la serie anual (un 10-Q repite el balance de cierre del año anterior y acabaría siendo «el informe más reciente» de ese periodo); sí se guardan aparte (decisión 19).
11. **Reexpresión (es la regla de la spec `83bd1b9`, con precisiones).** Un periodo en varios informes: gana el más reciente. El rango de un informe es (fecha de presentación, si es enmienda): un 10-K/A sustituye al original aunque se presente el mismo día. (a) Valores distintos entre informes sucesivos son `restated` y se conserva **toda la cadena** (`detail.history`: concepto, valor e informe de cada valor distinto, el original el primero, más `original_value`, `original_document` y `restated_in`); A, luego B, luego C **no es un conflicto**, cada informe corrige al anterior (la primera versión de este plan lo trataba como `conflict`: con datos reales, siete líneas de Coca-Cola 2017 y el `other_investing` de Apple 2021 salían en conflicto; ahora son `restated` y hay celdas doradas que lo exigen). Un valor que vuelve al original (A, B, A) sigue siendo `restated`, con `detail.reverted`. (b) Solo es `conflict` que informes **del mismo rango** den valores distintos, y la lista contiene los valores que discrepan, con su informe. (c) Un concepto que el emisor abandonó (`Revenues` → `RevenueFromContract…`) es historia: sus valores entran en la cadena del concepto vigente, con dos límites: en cada informe antiguo solo entran los del concepto de mejor rango de los que ese informe etiquetó (contando los vigentes) y solo si los de ese rango coinciden entre sí, y **nunca** los de un concepto de otro rango que algún informe reportó a la vez que el elegido, ni los de uno del mismo rango que discrepa de él en un informe compartido (eran dos medidas): ese se lista en `shadowed` con `why = older_filing`. (d) Entre conceptos, véase la decisión 16.
12. **Splits.** Los detecta el motor, no una lista externa. (a) Entre informes anuales consecutivos: un salto de recuento de acciones con ratio redondo delimita el evento (fecha del informe anterior, fecha del posterior); las cifras por acción se ajustan por el factor de base, o salen `missing` con `reason = split_adjustment_unknown` si caen dentro del intervalo. Una diferencia explicada por el split no se marca `restated` (`detail.split_restated`). (b) **Después del último informe anual** no hay segundo informe donde ver el salto: se compara `dei:EntityCommonStockSharesOutstanding` de la portada más reciente con el recuento de **la portada del propio último informe anual** (`COVER_JUMP = 1,4`, es decir, desde 3:2; antes se tomaba la portada más antigua que hubiera, lo que culpaba a un trimestre de un split anterior). Si ese informe no tiene recuento en la portada, o tiene varios distintos (dos clases de acciones), el resultado es `not_available`. Resultado `ok`, `jump` (todas las cifras por acción salen `missing:split_adjustment_unknown`) o `not_available`; queda en `company.detail.share_count_check`, en el informe del `fetch`, en `accounts` y, si no es `ok`, en una nota al pie de `--table`. **Desviación de vocabulario:** la spec dice que un año sin ajuste establecido es `unknown`; `unknown` no es un estado de la spec, así que aquí es `missing` con ese motivo. **Límites declarados (están en el README):** un emisor con varias clases de acciones (GOOGL) da `not_available`, un split inferior a 1,4 (5 por 4) da `ok` y no se ve, y una recompra o una adquisición muy grande puede parecer un split (falso positivo: las cifras por acción lo dicen en vez de adivinar); el Plan 2 lo cruza con el historial de splits de la fuente de cotización y se niega a mezclar cifras por acción con una cotización si `share_count_check` no es `ok`.
13. **Fallo total de la fuente.** Si `companyfacts` no se puede bajar (o llega truncado o con otra forma), `fetch` falla con un error JSON que nombra la entrada de caché que borrar y no guarda nada. La spec («Errors») dice que los años afectados son `missing` con `source_unavailable` y que la ejecución continúa. **No lo contradice** en lo que la regla protege —un hueco se declara con su causa y nunca se rellena ni se calla—, y se cumple a la letra donde hay algo que continuar: documentos no descargables y páginas de archivo ilegibles quedan como `source_unavailable` por año/anotación y el `fetch` sigue. Lo que sí es una lectura propia: si lo único que falla es `companyfacts`, no hay ningún dato con el que seguir, y escribir «todos los años `missing`» **borraría datos buenos de un `fetch` anterior** (`replace_facts` sustituye); por eso se para con el error. Se lo señalo a Josemi como ambigüedad de la spec.
14. **Aún no hay registro de cambios de base contable** (`basis_break`: IFRS 16, ASC 842, IFRS 15…). La marca existe en el modelo, pero nada la activa en este plan; la spec pide registrar esos eventos por empresa y año y marcar las medias que los cruzan. Está en la hoja de ruta: eventos US GAAP en el Plan 2 (métricas) e IFRS en el Plan 5, con el año de adopción de la NIIF 16 como prueba (spec, «Testing»).
15. **Las tablas doradas no se escriben de memoria sin comprobar.** `tests/golden_tables.py` guarda las cifras, `tools/verify_golden_sources.py` las busca una a una en el estado financiero del propio 10-K (fila y columna fijadas) y escribe `tests/golden/SOURCES.md` con informe, estado financiero y fila de cada celda; `test_golden_sources` falla si falta una fila, si una celda no se encontró, si sobra una o **si el valor de `SOURCES.md` ya no es el de la tabla** (la columna Value se compara: cambiar solo la tabla para que el motor pase deja de ser posible sin releer el informe). La Task 18 exige rellenarlo **antes** de que las pruebas doradas cuenten. El planificador ejecutó todo esto el 2026-10-21 en una copia de trabajo: las 73 celdas aparecen en su 10-K, y la verificación cazó una cifra mal recordada (el beneficio neto de Coca-Cola de 2022 es 9.571, no 9.771). Lo que la verificación **no** puede hacer es validar que el motor lea bien un concepto que ninguna tabla cubre: eso lo vigilan las pruebas del propio motor.
16. **Mapeo: candidatos con rango (spec, «Candidate order»), sinónimos y condiciones.** Los candidatos de una línea están ordenados en `mapping_us_gaap.toml` y el orden de escritura es el rango (`Candidate.rank`, 0 el preferido). **Gana el concepto de mayor rango que el emisor etiqueta para el periodo**, y se registra (`Fact.concept`). Un concepto de rango menor con **otro valor** es otra medida, no un rival: Walmart etiqueta `Revenues` (con las cuotas de socios) y `RevenueFromContract…ExcludingAssessedTax`, y con la regla anterior sus ingresos salían `conflict`. Su valor no se tira: queda en `detail.shadowed` (`concept`, `value`, `document`, `why = lower_rank`) y `valor gaps` lo lista en `also_reported_not_used`. **Solo dos conceptos del mismo rango con valores distintos son un `conflict`**; para los sinónimos de verdad (`FinanceLeaseLiabilityCurrent` y `CapitalLeaseObligationsCurrent`) el mapeo usa `tied = true`, que da el rango del candidato anterior. `unless_tagged` deja de ordenar: es una **condición** de un candidato («no uses esto si el emisor etiqueta lo otro»), se evalúa en el informe más reciente que reporta el periodo, y lo que deja fuera también queda en `shadowed` (`why = gate:<concepto>`); el cargador rechaza que un candidato tenga como condición a otro de su misma línea (eso es un rango). Con eso solo queda una condición en el mapeo: **`net_profit`:** `ProfitLoss` si el emisor lo etiqueta; si no, `NetIncomeLoss` **solo cuando no etiqueta ningún concepto de minoritarios**; `net_profit_attrib` es siempre `NetIncomeLoss`. Así Apple (sin minoritarios) tiene beneficio neto, Coca-Cola (con minoritarios, `ProfitLoss` 10.703 frente a 10.714 atribuible) no confunde las dos líneas, y un emisor con minoritarios sin `ProfitLoss` deja la línea `missing` en vez de poner la cifra equivocada (con `NetIncomeLoss` en `shadowed`). Lo mismo rige en los periodos intermedios.
17. **Clave del hecho y esquema versionado.** La clave única es (empresa, línea, inicio, fin, fuente, documento): la spec pide una fila por documento fuente, y el inicio permite guardar a la vez el trimestre y los nueve meses de un 10-Q. La base lleva `PRAGMA user_version` y una lista ordenada de migraciones (`MIGRATIONS[i]` lleva de i a i+1; los planes 4 y 5 añaden las suyas, nunca editan una publicada); una base de una versión más nueva no se abre.
18. **Arrendamientos.** `lease_current` / `lease_noncurrent` / `lease_interest` / `lease_principal_paid` se mapean a conceptos de **arrendamiento financiero** (`FinanceLease…`), porque la spec trata los financieros como los de la NIIF 16 y no ajusta los operativos de US GAAP (cuyo coste ya está en los gastos de explotación). Si no, el pasivo incluía operativos y el interés solo financieros. Los operativos no se grafían en este plan; el Plan 2 decide si hace falta una línea aparte.
19. **Periodos intermedios: se guardan, no se derivan.** `interim.py` guarda los hechos de 10-Q posteriores al último informe anual, marcados `interim`, con su inicio y su fin (el trimestre y los meses acumulados conviven), `detail.months` y el `fiscal_year` del emisor. Los mismos mapeo, rangos, condiciones y reglas de selección que la serie anual (incluido el conflicto entre conceptos del mismo rango y el rastro `shadowed`). Un 10-Q anterior al último informe anual no se guarda, ni el balance de cierre que un 10-Q repite. Si la portada muestra un split, las cifras por acción intermedias salen `missing:split_adjustment_unknown`. **No** se calcula el trimestre aislado (9M − 6M), ni el LTM, ni nada anualizado, ni hay identidades sobre el intermedio; eso es `valor latest` del Plan 2.
20. **Fondos de clientes y efectivo restringido (spec `caaa0b7`).** `restricted_cash`, `client_funds_assets` y `client_funds_obligations` son líneas aparte con `client_funds = true`; el plan de cuentas rechaza que una de ellas sea además `liquid`, y ningún concepto alimenta a la vez `cash` y una de ellas. Solo se mapea el total (`RestrictedCashAndCashEquivalents…`, `FundsHeldForClients`); no existe un elemento US GAAP para las obligaciones (ADP y Paychex usan extensiones): llegan a `gaps` como extensiones sin mapear y se mapean con una override. La separación corriente/no corriente y que las obligaciones no cuenten como deuda financiera son del Plan 2.
21. **`accounts` dice la historia corta.** Su salida lleva `history` (`requested`, `with_data`, `first`, `short`): un historial corto (una escisión, una salida a bolsa reciente) se dice, nunca se rellena; los años anteriores al primer informe son `missing:no_filing_for_year`. Las métricas que necesiten más años y no los tengan darán `missing:insufficient_history` en el Plan 2 (el motivo ya existe en `model.py`).

22. **Patrimonio temporal (*mezzanine*).** Los emisores con participaciones minoritarias rescatables o preferentes rescatables las registran entre el pasivo y el patrimonio (US GAAP `TemporaryEquityCarryingAmount…`, `RedeemableNoncontrollingInterestEquityCarryingAmount`); sin esa línea, el balance de esos emisores no cuadra con `pasivo + patrimonio` y salía `official_inconsistent` sin serlo. Línea nueva `temporary_equity` (balance, instante), con el total primero y las partes después, y término **opcional** de las dos identidades de balance: sin etiquetar cuenta como 0. Si el emisor la declara en varias partes (entradas de `detail.shadowed` con `why = lower_rank`) el modelo recoge solo una, y una identidad que falla se queda en `NOT_CHECKED` solo si alguna combinación de esas otras partes cierra la diferencia (en vez de marcar inconsistente un balance por lo que el modelo no sabe sumar); si ninguna la cierra, es un `FAIL` de verdad. Es mi decisión (la spec habla de la identidad del balance, no de la mezzanine); hay una prueba de un balance que solo cuadra con ella.
23. **Tickers y errores de uso.** `ticker_key` vive en `valor/tickers.py` y lo usan el cliente de la SEC **y** el almacén; el `fetch` guarda todos los tickers del registrante (`company.detail.tickers`) y `Store.company` los compara con `ticker_key`, de modo que `BRK.B`, `brk b` y `BRK/B` valen en `fetch`, `accounts`, `gaps` y `override`, y `BRK.A` encuentra la misma empresa (Review Focus 1). Los errores de uso de `argparse` salen como JSON `{"error": "usage"}` con código 1: el 2 es de «ambigua» y un agente que lee JSON no debe encontrarse texto.

24. **Walmart, ejecutado en vivo el 2026-10-21 y sin congelar** (diez años, `fetch` + `accounts` + `gaps` con el código de este plan; la revisión anterior pidió esta lista y no existía). Walmart etiqueta `Revenues` y `RevenueFromContract…` con importes distintos en todos los años (FY2017: 481.317 frente a 485.873 millones), y con la regla anterior (dos conceptos con valores distintos son un conflicto) los ingresos de los diez años habrían sido `conflict`; ahora salen `official` con `RevenueFromContract…` y `Revenues` listado en `shadowed`. Lo que queda es esto, declarado y no corregido: (a) `lease_current` y `lease_noncurrent` de FY2019 son `conflict:concepts` **de verdad**: el mismo informe etiqueta `FinanceLeaseLiabilityCurrent` = 0 y `CapitalLeaseObligationsCurrent` = 729 millones, dos sinónimos del mismo rango con valores distintos; la salida los lista y una override elige uno. (b) `cf_cash_roll` falla en FY2021 y FY2022 por 1.848 millones, con **todas las cifras del flujo de caja de esos dos años** en `official_inconsistent` por la decisión 6: el cierre de FY2021 (17.788) más la variación de FY2022 (−4.802) no da el cierre de FY2022 (14.834) y ningún concepto etiquetado explica la diferencia (la causa probable, no comprobada, es efectivo clasificado como mantenido para la venta); es una limitación del plan de cuentas, no del selector, y el Plan 2 decide si hace falta una línea para ese efectivo. (c) Walmart no etiqueta `Liabilities`, así que `bs_liabilities_equity` queda `not_checked` (`missing input: total_liabilities`) hasta las reglas de suma del Plan 2. (d) `net_profit` queda `missing` con `NetIncomeLoss` en `shadowed` cuando hay minoritarios y no hay `ProfitLoss`, como pide la decisión 16. Ninguna de las cuatro se ha congelado en una tabla dorada: el motor las dice, que es lo que se exige.

25. **Marca N: una línea que el último informe que presenta el año ya no da (revisión final de la rama).** Cada cifra oficial de un 10-K más viejo conserva su valor y su estado, pero lleva el indicador `not_in_latest_presentation` (marca **N**, `detail = {latest_presentation: acceso, filed: fecha}`) cuando el 10-K o 10-K/A más reciente que *presenta* ese estado para ese periodo no da ningún concepto de la línea: la línea puede haber pasado a otra (Apple 2017: el fondo de comercio y los intangibles entraron en «otros activos no corrientes» en el 10-K de 2018, y una columna que suma ambos cuenta 8.015 M dos veces). Nunca se descarta, suma ni reparte; `valor gaps` los lista (`not_in_latest_presentation`). **«Presenta» se mide con el ancla del estado, no con cualquier línea:** balance = `total_assets` en esa fecha, cuenta de resultados = `net_profit` en el periodo anual, flujos = `cfo` (por los candidatos del plan de cuentas, nunca por un concepto fijo). Un informe presenta un año solo dentro de su ventana principal: las 2 fechas de balance más recientes en las que da `total_assets`, o los 3 periodos anuales más recientes de `net_profit` / `cfo` (un ancla etiquetada en una nota para una fecha antigua no cuenta; si no, un 10-K que lo hiciera marcaría con N todo el balance de ese año). Sin ancla en ningún informe no se marca nada (el motor no puede saberlo). **Límites conocidos, escritos en la leyenda y en el README:** (1) un cambio de concepto con el mismo valor también da N (Coca-Cola `lt_debt` 2023 y `marketable_current` 2020: la línea se sigue presentando, con otro concepto); (2) un traspaso pasa sin verse si el informe nuevo sigue etiquetando el concepto absorbido en una nota (companyfacts no dice en qué estado está cada hecho). **Por qué no «cualquier línea del estado»** (la primera regla, medida y rechazada): un 10-K repite el efectivo y el patrimonio de apertura de años que no presenta (el estado de flujos arranca del efectivo, el de patrimonio del patrimonio), y con esa regla Apple salía con 241 de 488 cifras marcadas y Coca-Cola con 221 de 502 (casi todo el 2017-2023 de balance y flujos: 91 y 147 de Apple); con el ancla salen **13 y 7**. Las cifras intermedias quedan fuera (un 10-Q no presenta un año fiscal). La letra es N y no P porque P es de «verificado con PDF» en la spec. Además, `cf_net_change` toma un `fx_effect` sin etiquetar como cero **solo si** el informe no etiqueta, para ese periodo, ningún efecto de cambio (cualquier `us-gaap:EffectOfExchangeRate…` sin mapear, o una extensión con `ExchangeRate` y `Cash` en el nombre); si lo hay, la identidad es `not_checked` y nombra el concepto, nunca un fallo y, cuando se supone cero, la identidad solo puede cumplirse: si no cuadrara es `not_checked` («fx_effect supuesto cero»), nunca ✓! (un efecto etiquetado con un nombre que nadie reconoce, como `acme:EffectOfForeignCurrencyOnCash`, no debe acusar al estado de flujos) (el flujo de caja de Apple cuadra los nueve años; Coca-Cola no cambia) y el campo `error` del JSON es siempre un código en `snake_case` (`config`, `fetch`, `store`, `override`, `normalise`, `database`, `io`, `unsupported_query`, `chart`, `internal`), nunca el nombre de una clase.

## Review Focus

Ocho entradas que la spec implica, que ninguna tarea de «camino feliz» ejercita y que es más probable que le estallen a Josemi; cada una tiene su prueba en la tarea que posee el código (entre paréntesis).

1. **Ticker de doble clase** (GOOG/GOOGL, BRK.A/BRK.B): deben resolver a una sola empresa, no a «ambigua», y `BRK.B` (como lo escribe cualquiera) debe encontrar la clase que la SEC lista como `BRK-B` **en todas las órdenes** (`fetch`, `accounts`, `gaps`, `override`), también con la otra clase, `BRK.A` (Tasks 7, 10 y 17).
2. **Empresa con pérdidas y patrimonio negativo** (recompras, pérdidas acumuladas): un patrimonio negativo legítimo no puede salir `official_inconsistent` (Task 15).
3. **Registrante sin informe anual todavía** (salida a bolsa reciente, solo 10-Q): error claro `no_annual_reports`, sin guardar nada ni producir una tabla vacía (Task 17).
4. **Entrada de caché truncada** (`submissions`, `companyfacts` o la tabla de tickers) **o la SEC rechaza con 403/429** por un User-Agent malo: error claro que nombra la entrada que borrar o `VALOR_SEC_USER_AGENT`, nunca un traceback ni una respuesta de error guardada en caché (Tasks 8 y 17).
5. **Repetir `fetch`**: reemplaza las cifras en vez de duplicarlas, y una override (activa o retirada) no se toca: la activa rige en el `fetch` siguiente y la retirada deja sus cifras en `missing:no_mapping` (Task 17).
6. **Split después del último informe anual**: sin segundo informe no hay salto que ver; la portada lo delata y las cifras por acción salen `missing:split_adjustment_unknown`, no en la base antigua con estado `official` (Task 14). La base es la portada del propio último informe anual, y con varias clases en la portada el resultado es `not_available`.
7. **Un concepto más amplio junto al elegido** (Walmart: `Revenues`, con las cuotas de socios, junto a `RevenueFromContract…`) y **reexpresiones sucesivas** (Coca-Cola 2017, Apple 2021): no son `conflict`; el valor de rango menor queda listado y la cadena entera, en `detail.history` (Tasks 11, 14 y 18, con celdas doradas).
8. **Una override sobre una línea en conflicto, o que no cambia nada**: la primera da la cifra con J, la segunda lo dice en vez de afirmar que se aplicó (Tasks 12, 14 y 17).

## Hoja de ruta: siete planes

La spec cubre siete subsistemas independientes; en un solo documento el plan sería inmanejable (la sola pieza SEC ya ocupa este). El orden es el que acordó Josemi: primero todo lo que se puede hacer con empresas de la SEC (métricas, informes, la skill y un primer análisis real de EE. UU. revisado), después Europa (ESEF/IFRS), después el PDF, y al final el servidor MCP y la prueba con Pluxee. **Solo este Plan 1 está escrito**, los demás se escriben cuando el anterior esté fusionado y sus decisiones registradas. **Todo lo que este plan aplaza figura en la tabla con el plan que lo recoge.**

| Plan | Contenido | Puntos abiertos de la spec que cierra |
|---|---|---|
| 1 (este) | Cimientos, cuatro spikes, vía SEC (`find`, `fetch`, `accounts`, `gaps`, `override`, `override remove`, `status`); hechos de 10-Q guardados con la marca `interim`; fondos de clientes como líneas aparte; patrimonio temporal; marcas `carve_out`/`interim` y motivo `insufficient_history` en los tipos; datos reales de Apple y Coca-Cola con documento iXBRL real | fuentes de cotización, forma de filings.xbrl.org, cómo se lee un PDF (la medición no prueba independencia: decide rasterizar siempre, ver la decisión 0003), WeasyPrint |
| 2 | Métricas (con `missing:insufficient_history` cuando faltan años); **`valor latest`** sobre los hechos `interim` guardados (SEC): trimestre aislado como 9M − 6M solo con la misma base, **LTM** = último año + acumulado − acumulado anterior, nunca anualizar, identidades sobre el intermedio; cotización y divisas (BCE); Graham; `compare`; `report-tables`. Además: registro de `basis_break` de US GAAP (ASC 842, ASC 606); reglas de suma (deuda, fondos de clientes corrientes/no corrientes) y que las obligaciones de fondos de clientes no sean deuda financiera; si hace falta una línea para arrendamientos operativos; la prueba de una empresa **cíclica** de la SEC; cruce de los splits con el historial de la fuente de cotización y negativa a mezclar cifras por acción con una cotización si `share_count_check` no es `ok` (cubre el emisor multiclase, los splits inferiores a 3 por 2 y los falsos positivos de la portada); qué hacer con las partes de una mezzanine declarada en varias líneas | lista final de líneas (hoy 84) y tabla de comprobaciones por línea Residuos de Walmart ya medidos en el Plan 1 (revisión 3): FY2019 conflicto de arrendamientos de igual rango (0 frente a 729 M); `cf_cash_roll` desviado 1.848 M en FY2021–22 (causa sin verificar: posible efectivo reclasificado a mantenido para la venta; mirar `detail.history` de `cash_cf`); sin `Liabilities` (sumar corriente + no corriente en `derive.py`); `net_profit` ausente con minoritarios y sin `ProfitLoss` (derivar atribuible + minoritarios, marcado). Congelar Walmart como tercera empresa dorada. |
| 3 | `render-note`, `check-note`, almacén de instantáneas web, informe PDF (`render-pdf`, `check-pdf`, con la sección del periodo más reciente); las líneas del periodo más reciente y la lista de overrides con su justificación y su marca `semantic` en la Ficha | WeasyPrint frente a Chromium en las tablas reales |
| 4 | La skill, la investigación cualitativa, el **interrogatorio (una pregunta obligatoria por override, `semantic` incluidas; las «no respaldadas» se retiran con `override remove`)** y el primer análisis real de una empresa de EE. UU. de punta a punta, revisado con `expert-witness` | – |
| 5 | ESEF/UKSEF, mapeo IFRS, GLEIF/ISIN, precedencia entre fuentes, rastreo de instancias anteriores a iXBRL, regla de etiqueta de año fiscal ESEF, detección de financieras no SEC (sin excluir a Pluxee por sus fondos de clientes), reglas de suma de deuda IFRS, `basis_break` IFRS (NIIF 16, 15, 9) con una prueba del año de adopción; empresas de prueba **Inditex** y una **británica** sobre datos congelados; los datos de **Pluxee** por la vía ESEF (cierre en agosto, ESEF francés) | fuente del código sectorial para empresas no SEC; líneas «solo en notas» en ESEF; primer año ESEF de cada empresa |
| 6 | Importación de PDF (`pdf-import`: tabla de contenidos con el desfase entre página impresa y de PDF, solo cuentas consolidadas con la comprobación `not_consolidated`, comprobaciones 0–4, cuarentena), tabla de etiquetas de filas → líneas del plan (la vía por etiqueta de las overrides), informes semestrales y trimestrales de la UE (comprobación 2 con el informe del año anterior), años escindidos (`carve_out`) desde el folleto de Pluxee, lectura rasterizada por la decisión 0003 | dónde está el archivo de PDF de cada empresa de prueba y si tiene capa de texto |
| 7 | Servidor MCP de solo lectura; **Pluxee como prueba final** de punta a punta y comparación ciega con el análisis de Josemi | – |

---

## File Structure

Todo el código vive en `src/valor/`; cada fichero tiene una responsabilidad.

| Fichero | Responsabilidad |
|---|---|
| `model.py`, `numbers.py` | `Source`, `Status`, `Flag`, `Fact` (con las reglas de los estados nulos), constantes de motivo; tolerancia de redondeo |
| `store.py`, `tickers.py` | SQLite con esquema versionado: empresa, hecho (clave con documento e inicio, columna `interim`), hueco, documento, override; la comparación de tickers que comparten el almacén y el cliente de la SEC |
| `config.py`, `http.py` | configuración local; descarga con caché en disco, fecha de captura, límite de ritmo, modo `offline` |
| `chart.py`, `data/chart.toml`, `data/mapping_us_gaap.toml` | plan de cuentas (84 líneas) y mapeo de conceptos, versionados; candidatos con rango (`tied` para los sinónimos) y condiciones (`unless_tagged`) |
| `sec/client.py`, `sec/facts.py`, `sec/instance.py` | índice de tickers, `submissions`, `companyfacts`, lectura de inline XBRL |
| `periods.py`, `select.py`, `splits.py` | años fiscales del emisor; elección de valores (rangos, reexpresiones con su cadena, rastro de lo descartado); splits (entre informes y por la portada) |
| `overrides.py` | overrides activas o retiradas, con signo y marca `semantic`, y su efecto sobre las cifras |
| `normalise.py`, `interim.py`, `integrity.py` | de hechos crudos a `Fact`; cifras de 10-Q aparte; identidades contables |
| `documents.py`, `marks.py`, `pipeline.py`, `cli.py` | documentos con texto normalizado; marcas ✓ ✓! E J R G S; la orquestación; la CLI |
| `fixtures.py`, `tools/capture_golden.py`, `tools/verify_golden_sources.py`, `tests/golden_tables.py` | recorte y captura de los datos congelados reales; tablas esperadas y su verificación contra los 10-K |
| `spikes/`, `docs/decisions/` | los cuatro spikes y su decisión escrita |

---
### Task 1: Esqueleto del proyecto

Todo lo demás cuelga de esto. Se hace primero y solo con lo imprescindible: los spikes necesitan poder ejecutar `pytest` y `ruff`.

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `src/valor/__init__.py`, `src/valor/data/__init__.py`, `src/valor/sec/__init__.py`, `docs/decisions/README.md`
- Test: `tests/test_scaffold.py`

**Interfaces:**
- Consumes: nada.
- Produces: el paquete `valor` instalable (`pip install -e '.[dev,spikes]'`), la configuración de `pytest` (`pythonpath = ["src", "spikes"]`) y de `ruff` (línea de 110), y la carpeta `docs/decisions/`.

- [ ] **Step 1: Crear el entorno y el esqueleto**

```bash
cd ~/Software/Repos/value-analyst
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
mkdir -p src/valor/data src/valor/sec tests docs/decisions spikes tools
touch src/valor/data/__init__.py src/valor/sec/__init__.py
```

Fichero `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "value-analyst"
version = "0.1.0"
description = "Deterministic engine for value-investing analysis of listed companies"
requires-python = ">=3.11"
dependencies = ["httpx>=0.27", "lxml>=6"]

[project.optional-dependencies]
dev = ["pytest>=8", "ruff>=0.6", "pypdf>=4", "reportlab>=4", "pillow>=10.1"]
spikes = ["weasyprint>=62", "pymupdf>=1.24"]

[project.scripts]
valor = "valor.cli:main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.setuptools.package-data]
valor = ["data/*.toml"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-ra"
pythonpath = ["src", "spikes"]

[tool.ruff]
line-length = 110
src = ["src"]

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]

[tool.ruff.lint.isort]
known-first-party = ["valor"]
known-local-folder = ["factories"]
```

Fichero `.gitignore`:

```
.venv/
__pycache__/
*.egg-info/
.pytest_cache/
.ruff_cache/
# local data (cache, database, stored filings) lives outside the repo; never commit it
/data/
/spikes/out/
```

Fichero `src/valor/__init__.py`:

```python
"""value-analyst engine."""

__version__ = "0.1.0"
```

Fichero `docs/decisions/README.md`:

```markdown
# Decision records

One file per decision, numbered. Each one states the question, the evidence (with the command
that produced it and the date), the decision, and what it changes in later plans. A decision is
only final when its file is committed.
```

- [ ] **Step 2: Escribir la prueba que falla**

Fichero `tests/test_scaffold.py`:

```python
import valor


def test_the_package_imports_and_has_a_version():
    assert valor.__version__ == "0.1.0"
```

- [ ] **Step 3: Instalar y comprobar que la prueba pasa**

```bash
.venv/bin/pip install -e '.[dev,spikes]'
.venv/bin/python -m pytest tests/test_scaffold.py -v
.venv/bin/ruff check .
```

Esperado: `1 passed` y `All checks passed!`. (Si la instalación de `weasyprint` o `pymupdf` falla por falta de bibliotecas del sistema, repetir con `'.[dev]'` y dejar los extras para la Task 5.)

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml .gitignore src tests docs/decisions/README.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "chore: project skeleton"
```

### Task 2: Spike 1: fuentes de cotización gratuitas

La cotización es el único dato que no sale de un documento oficial, así que la spec exige dos fuentes que coincidan. Aquí se averigua con datos reales cuáles son esas dos fuentes por mercado y bajo qué condiciones de uso, antes de construir nada sobre ellas. Las pruebas usan cargas congeladas con la forma observada el 2026-10-21; la sonda en vivo es el experimento, no la prueba.

**Files:**
- Create: `spikes/quotes_probe.py`, `docs/decisions/0001-quote-sources.md`
- Test: `tests/test_quotes_probe.py`

**Interfaces:**
- Consumes: nada del motor (es independiente).
- Produces: `parse_yahoo`, `parse_nasdaq`, `parse_alphavantage`, `parse_twelvedata` (bytes -> `Quote(source, price: Decimal, currency, as_of)`), `to_major`, `agree(a, b, tolerance=0.01)` y `decide(quotes)`; y la decisión `0001` con las fuentes elegidas por mercado.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_quotes_probe.py`:

```python
import json
from decimal import Decimal

import httpx
import pytest
import quotes_probe
from quotes_probe import (
    QuotaError,
    Quote,
    agree,
    alphavantage_symbol,
    collect,
    decide,
    parse_alphavantage,
    parse_nasdaq,
    parse_twelvedata,
    parse_yahoo,
    to_major,
    twelvedata_params,
)

YAHOO = json.dumps({"chart": {"result": [{"meta": {
    "currency": "GBp", "symbol": "ULVR.L", "regularMarketTime": 1792570431,
    "regularMarketPrice": 4853.0, "exchangeName": "LSE"}}]}}).encode()
NASDAQ = json.dumps({"data": {"symbol": "AAPL", "marketStatus": "Market Open", "primaryData": {
    "lastSalePrice": "$1,337.42", "lastTradeTimestamp": "Oct 21, 2026 11:28 AM ET",
    "currency": None}, "secondaryData": None}}).encode()
NASDAQ_PREMARKET = json.dumps({"data": {"symbol": "AAPL", "marketStatus": "Pre-Market",
    "primaryData": {"lastSalePrice": "$337.42", "lastTradeTimestamp": "Oct 21, 2026 4:28 AM ET",
                    "currency": None},
    "secondaryData": {"lastSalePrice": "$339.50",
                      "lastTradeTimestamp": "Closed at Oct 20, 2026 4:00 PM ET"}}}).encode()
ALPHA = json.dumps({"Global Quote": {"01. symbol": "IBM", "05. price": "241.9200",
                                     "07. latest trading day": "2026-10-20"}}).encode()
TWELVE = json.dumps({"price": "339.73001"}).encode()


def test_parsers_read_the_shapes_seen_on_2026_10_21():
    y = parse_yahoo(YAHOO)
    assert (y.price, y.currency, y.as_of) == (Decimal("4853.0"), "GBp", "2026-10-21T08:13:51+00:00")
    n = parse_nasdaq(NASDAQ)
    assert (n.price, n.currency) == (Decimal("1337.42"), None)
    assert parse_nasdaq(NASDAQ_PREMARKET).price == Decimal("339.50")  # the close, not pre-market
    assert parse_alphavantage(ALPHA).as_of == "2026-10-20"
    t = parse_twelvedata(TWELVE)
    assert (t.price, t.currency, t.as_of) == (Decimal("339.73001"), None, None)


def test_pence_are_brought_to_pounds_before_comparing():
    assert to_major(parse_yahoo(YAHOO)).price == Decimal("48.53")
    pence, pounds = Quote("a", Decimal("4853"), "GBp", None), Quote("b", Decimal("48.6"), "GBP", None)
    assert agree(pence, pounds)


@pytest.mark.parametrize("a,b,ok", [("100", "100.9", True), ("100", "102", False),
                                    ("100", "101", True)])
def test_agreement_is_within_one_percent(a, b, ok):
    assert agree(Quote("x", Decimal(a), "USD", None), Quote("y", Decimal(b), "USD", None)) is ok


def test_different_currencies_never_agree():
    assert not agree(Quote("x", Decimal(100), "USD", None), Quote("y", Decimal(100), "EUR", None))


def test_decide_gives_a_price_only_when_two_sources_agree():
    a, b, c = (Quote("a", Decimal(100), "USD", None), Quote("b", Decimal("100.5"), "USD", None),
               Quote("c", Decimal(120), "USD", None))
    assert decide([a, b])["status"] == "agreed" and decide([a, b])["price"] == "100"
    assert decide([a, c])["status"] == "disagree" and decide([a, c])["price"] is None
    assert decide([a])["status"] == "single_source"
    assert decide([a, c, b])["status"] == "agreed"  # the third rescues the pair
    assert decide([a, c, b])["dissent"] == ["c"]  # but the one that disagrees is named
    assert decide([a, b])["dissent"] == []


def test_a_missing_currency_is_not_a_currency_mismatch():
    # the real Nasdaq/Yahoo case: Nasdaq says nothing, Yahoo says USD
    assert agree(Quote("nasdaq", Decimal("339.50"), None, None),
                 Quote("yahoo", Decimal("339.5"), "USD", None))


def test_tolerance_boundary_is_inclusive_at_exactly_one_percent():
    q = lambda p: Quote("x", Decimal(p), "USD", None)  # noqa: E731
    assert agree(q("199"), q("201"))  # |2| / 200 == 1 % exactly
    assert not agree(q("199"), q("201.01"))


def test_nasdaq_off_hours_without_secondary_data_uses_primary():
    body = json.dumps({"data": {"symbol": "AAPL", "marketStatus": "Closed", "primaryData": {
        "lastSalePrice": "$337.42", "lastTradeTimestamp": "Oct 21, 2026 4:28 AM ET",
        "currency": None}, "secondaryData": None}}).encode()
    assert parse_nasdaq(body).price == Decimal("337.42")


def test_dissent_names_a_source_that_agrees_with_only_one_of_the_pair():
    a, b, c = (Quote("a", Decimal(100), "USD", None), Quote("b", Decimal("100.9"), "USD", None),
               Quote("c", Decimal("99.5"), "USD", None))  # c is within 1 % of a, not of b
    assert agree(a, c) and not agree(b, c)
    assert decide([a, b, c])["dissent"] == ["c"]


def test_alphavantage_quota_message_is_a_quota_error_not_a_keyerror():
    msg = "Thank you for using Alpha Vantage! Our standard API rate limit is 25 requests per day."
    for field in ("Information", "Note"):
        with pytest.raises(QuotaError, match="rate limit"):
            parse_alphavantage(json.dumps({field: msg}).encode())


def test_provider_symbols_follow_each_providers_documented_scheme():
    assert alphavantage_symbol("AAPL") == "AAPL"
    assert alphavantage_symbol("ULVR.L") == "ULVR.LON"
    assert alphavantage_symbol("SAP.DE") == "SAP.DEX"
    for undocumented in ("ITX.MC", "MC.PA", "ASML.AS"):  # no suffix in Alpha Vantage's docs
        assert alphavantage_symbol(undocumented) is None
    assert twelvedata_params("AAPL") == {"symbol": "AAPL"}
    assert twelvedata_params("ITX.MC") == {"symbol": "ITX", "mic_code": "XMAD"}
    assert twelvedata_params("MC.PA") == {"symbol": "MC", "mic_code": "XPAR"}
    assert twelvedata_params("ASML.AS") == {"symbol": "ASML", "mic_code": "XAMS"}
    assert twelvedata_params("SAP.DE") == {"symbol": "SAP", "mic_code": "XETR"}
    assert twelvedata_params("ULVR.L") == {"symbol": "ULVR", "mic_code": "XLON"}


def test_an_http_error_never_leaks_the_api_key_into_the_output(monkeypatch):
    def fake_get(url):
        request = httpx.Request("GET", url)
        httpx.Response(429, request=request).raise_for_status()

    monkeypatch.setattr(quotes_probe, "_get", fake_get)
    monkeypatch.setenv("VALOR_ALPHAVANTAGE_KEY", "SECRET")
    monkeypatch.setenv("VALOR_TWELVEDATA_KEY", "SECRET")
    out = json.dumps(collect("AAPL", "AAPL", "US"))
    assert "SECRET" not in out
    assert "429" in out  # the status is kept: that is the useful part


def test_an_unknown_suffix_has_no_twelvedata_mapping_instead_of_a_guess():
    assert twelvedata_params("NESN.SW") is None


def _leak_check(monkeypatch, fake_get):
    monkeypatch.setattr(quotes_probe, "_get", fake_get)
    monkeypatch.setenv("VALOR_ALPHAVANTAGE_KEY", "SECRET")
    monkeypatch.setenv("VALOR_TWELVEDATA_KEY", "SECRET")
    return json.dumps(collect("AAPL", "AAPL", "US"))


def test_a_generic_exception_message_with_the_key_is_redacted(monkeypatch):
    def fake_get(url):
        raise RuntimeError(f"connection reset while calling {url}")

    out = _leak_check(monkeypatch, fake_get)
    assert "SECRET" not in out and "RuntimeError" in out


def test_a_quota_message_with_the_key_is_redacted(monkeypatch):
    def fake_get(url):
        return json.dumps({"Information": f"limit reached for {url}"}).encode()

    out = _leak_check(monkeypatch, fake_get)
    assert "SECRET" not in out and "limit reached" in out
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_quotes_probe.py -q
```

Esperado: error de recolección, `ModuleNotFoundError: No module named 'quotes_probe'`.

- [ ] **Step 3: Escribir la sonda y los analizadores**

Fichero `spikes/quotes_probe.py`:

```python
"""Spike 1: which two free sources can give a checked share price? (docs/decisions/0001)

Run it live, on two different days:

    python spikes/quotes_probe.py            # writes spikes/out/quotes-<date>.json

Keyed sources are probed only when their key is in the environment (VALOR_ALPHAVANTAGE_KEY,
VALOR_TWELVEDATA_KEY); the demo keys these services publish work for a handful of symbols and
prove nothing about real use.
"""

from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode

import httpx

TOLERANCE = Decimal("0.01")
BROWSER_UA = "Mozilla/5.0 (X11; Linux x86_64)"
# one liquid name per market the engine will meet; the UK one is quoted in pence
PROBES = {
    "US": [("AAPL", "AAPL"), ("KO", "KO")],
    "ES": [("ITX", "ITX.MC")],
    "DE": [("SAP", "SAP.DE")],
    "NL": [("ASML", "ASML.AS")],
    "FR": [("MC", "MC.PA")],
    "UK": [("ULVR", "ULVR.L")],
}


# Yahoo suffix -> (Alpha Vantage suffix or None, ISO 10383 MIC for Twelve Data). Alpha Vantage's
# documentation lists .LON and .DEX (and Canada, India, China...) but no suffix for Madrid, Paris or
# Amsterdam: None means "no documented mapping", and the probe does not guess one.
SUFFIXES = {
    ".L": (".LON", "XLON"),
    ".DE": (".DEX", "XETR"),
    ".MC": (None, "XMAD"),
    ".PA": (None, "XPAR"),
    ".AS": (None, "XAMS"),
}


class QuotaError(Exception):
    """The source answered 200 but with a quota/limit message instead of a quote."""


def _split(yahoo_symbol: str) -> tuple[str, str]:
    base, dot, suffix = yahoo_symbol.rpartition(".")
    return (base, "." + suffix) if dot else (yahoo_symbol, "")


def alphavantage_symbol(yahoo_symbol: str) -> str | None:
    base, suffix = _split(yahoo_symbol)
    if not suffix:
        return base
    av = SUFFIXES.get(suffix, (None, None))[0]
    return base + av if av else None


def twelvedata_params(yahoo_symbol: str) -> dict[str, str] | None:
    base, suffix = _split(yahoo_symbol)
    if not suffix:
        return {"symbol": base}
    mic = SUFFIXES.get(suffix, (None, None))[1]
    return {"symbol": base, "mic_code": mic} if mic else None


def _redact(text: str) -> str:
    """Never let a credential reach the evidence files."""
    return re.sub(r"(?i)\b(apikey|api_key|token|key)=[^&\s'\")]+", r"\1=REDACTED", text)


@dataclass(frozen=True)
class Quote:
    source: str
    price: Decimal
    currency: str | None  # None when the source does not say
    as_of: str | None  # ISO timestamp or date; None when the source does not say


def to_major(q: Quote) -> Quote:
    """Pence to pounds: GBp / GBX / GBx are 1/100 of GBP."""
    if q.currency in ("GBp", "GBX", "GBx"):
        return Quote(q.source, q.price / 100, "GBP", q.as_of)
    return q


def parse_yahoo(body: bytes) -> Quote:
    meta = json.loads(body)["chart"]["result"][0]["meta"]
    as_of = datetime.fromtimestamp(meta["regularMarketTime"], UTC).isoformat()
    return Quote("yahoo", Decimal(str(meta["regularMarketPrice"])), meta.get("currency"), as_of)


def parse_nasdaq(body: bytes) -> Quote:
    """Last regular-session price. Outside market hours ``primaryData`` is the pre/after-hours
    trade, which is not comparable with another source's close, so ``secondaryData`` is used."""
    data = json.loads(body)["data"]
    block = data["primaryData"]
    if data.get("marketStatus") != "Market Open" and (data.get("secondaryData") or {}).get(
            "lastSalePrice"):
        block = data["secondaryData"]
    price = Decimal(block["lastSalePrice"].replace("$", "").replace(",", ""))
    # the API does not state a currency (null): US listings only, so USD is an assumption
    return Quote("nasdaq", price, block.get("currency") or None, block.get("lastTradeTimestamp"))


def parse_alphavantage(body: bytes) -> Quote:
    doc = json.loads(body)
    for field in ("Information", "Note"):  # quota / demo-key messages come as HTTP 200
        if field in doc:
            raise QuotaError(str(doc[field]))
    q = doc["Global Quote"]
    return Quote("alphavantage", Decimal(q["05. price"]), None, q["07. latest trading day"])


def parse_twelvedata(body: bytes) -> Quote:
    return Quote("twelvedata", Decimal(json.loads(body)["price"]), None, None)


def agree(a: Quote, b: Quote, tolerance: Decimal = TOLERANCE) -> bool:
    """Same currency after the pence fix, prices within ``tolerance`` of each other."""
    a, b = to_major(a), to_major(b)
    if a.currency and b.currency and a.currency != b.currency:
        return False
    mid = (a.price + b.price) / 2
    return mid > 0 and abs(a.price - b.price) / mid <= tolerance


def decide(quotes: list[Quote]) -> dict[str, object]:
    """The rule the engine will apply: two agreeing sources give a price, anything else gives none.

    A third source that disagrees with the agreeing pair does not veto it (the spec asks for two
    independent sources to agree) but is listed as ``dissent``, so the Ficha can say so.
    """
    if len(quotes) < 2:
        return {"status": "single_source", "price": None, "sources": [q.source for q in quotes]}
    for i, a in enumerate(quotes):
        for b in quotes[i + 1:]:
            if agree(a, b):
                return {"status": "agreed", "price": str(to_major(a).price),
                        "sources": [a.source, b.source],
                        "dissent": [q.source for q in quotes if q is not a and q is not b
                                    and not (agree(a, q) and agree(b, q))]}
    return {"status": "disagree", "price": None, "sources": [q.source for q in quotes]}


def _get(url: str) -> bytes:
    r = httpx.get(url, headers={"User-Agent": BROWSER_UA}, timeout=30, follow_redirects=True)
    r.raise_for_status()
    return r.content


def collect(ticker: str, yahoo_symbol: str, market: str) -> dict[str, object]:
    sources: dict[str, object] = {}

    def attempt(name, url, parser):
        try:
            q = parser(_get(url))
            sources[name] = {"price": str(q.price), "currency": q.currency, "as_of": q.as_of}
            return q
        except QuotaError as exc:
            sources[name] = {"quota": _redact(str(exc))}
            return None
        except httpx.HTTPStatusError as exc:  # its message holds the URL, so the key
            sources[name] = {"error": f"HTTPStatusError: HTTP {exc.response.status_code}"}
            return None
        except Exception as exc:  # a probe records every failure, it never hides one
            sources[name] = {"error": f"{type(exc).__name__}: {_redact(str(exc))}"}
            return None

    quotes = [attempt("yahoo", "https://query1.finance.yahoo.com/v8/finance/chart/"
                      f"{yahoo_symbol}?range=5d&interval=1d", parse_yahoo)]
    if market == "US":
        quotes.append(attempt("nasdaq", f"https://api.nasdaq.com/api/quote/{ticker}/info?assetclass=stocks",
                              parse_nasdaq))
    if key := os.environ.get("VALOR_ALPHAVANTAGE_KEY"):
        if av := alphavantage_symbol(yahoo_symbol):
            quotes.append(attempt("alphavantage", "https://www.alphavantage.co/query?"
                                  + urlencode({"function": "GLOBAL_QUOTE", "symbol": av, "apikey": key}),
                                  parse_alphavantage))
        else:
            sources["alphavantage"] = {"error": "no documented symbol mapping for this market"}
    if key := os.environ.get("VALOR_TWELVEDATA_KEY"):
        if td := twelvedata_params(yahoo_symbol):
            quotes.append(attempt("twelvedata", "https://api.twelvedata.com/price?"
                                  + urlencode({**td, "apikey": key}), parse_twelvedata))
        else:
            sources["twelvedata"] = {"error": "no documented symbol mapping for this market"}
    usable = [q for q in quotes if q is not None]
    return {"market": market, "ticker": ticker, "sources": sources, "decision": decide(usable)}


def main() -> int:
    out = [collect(t, y, m) for m, rows in PROBES.items() for t, y in rows]
    path = Path("spikes/out") / f"quotes-{date.today().isoformat()}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    for row in out:
        print(row["market"], row["ticker"], row["decision"]["status"], list(row["sources"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Ejecutar las pruebas**

```bash
.venv/bin/python -m pytest tests/test_quotes_probe.py -q
.venv/bin/ruff check .
```

Esperado: `7 passed`.

- [ ] **Step 5: Ejecutar la sonda en vivo dos días distintos**

Primero sin claves, después (si Josemi ya tiene claves gratuitas) con `VALOR_ALPHAVANTAGE_KEY` y `VALOR_TWELVEDATA_KEY` en el entorno. **Nunca imprimir ni pegar una clave** (para comprobar que está puesta, `test -n "$VALOR_ALPHAVANTAGE_KEY" && echo set`).

```bash
.venv/bin/python spikes/quotes_probe.py
ls spikes/out/
```

Esperado (sin claves, 2026-10-21): `agreed` para AAPL y KO con Yahoo + Nasdaq y `single_source` para ITX, SAP, ASML, MC y ULVR. Repetir **otro día**; el segundo fichero `quotes-<fecha>.json` es parte de la evidencia (los precios cambian, la regla no).

- [ ] **Step 6: Leer las condiciones de uso**

Para cada fuente que se proponga adoptar, abrir sus condiciones (`WebFetch` sobre la URL de términos), copiar la frase que permite o prohíbe el uso automatizado personal y anotar el veredicto en la tabla. Una fuente cuyas condiciones prohíban expresamente el uso automatizado queda excluida, aunque funcione.

- [ ] **Step 7: Escribir la decisión**

Crear `docs/decisions/0001-quote-sources.md` a partir de esta plantilla, rellenando las tablas con los ficheros JSON y la sección «Decision»:

````markdown
# 0001 — Free quote sources

Date: <fecha de la segunda ejecución>. Question: which two free sources give a checked share price
per market, and under which terms of use? Spec open point: «Two free quote sources and their terms».

## Evidence

Probe: `python spikes/quotes_probe.py`, run on two different days
(`spikes/out/quotes-<date>.json`).

Observed while the plan was written (2026-10-21, no keys):

| Source | Markets | Currency in payload | Timestamp | Notes |
|---|---|---|---|---|
| Yahoo chart (`query1.finance.yahoo.com/v8/finance/chart/<symbol>`) | US, ES, DE, NL, FR, UK | yes (`GBp` for London: pence) | yes | unofficial; answered with a plain browser User-Agent |
| Nasdaq (`api.nasdaq.com/api/quote/<t>/info`) | US only | **null** (assumed USD) | text, ET | outside market hours `primaryData` is the pre-market trade: the probe uses `secondaryData` (the close). Without that rule Yahoo and Nasdaq differed by 0.65 % for a reason that is not a data error |
| Stooq | – | – | – | answers a JavaScript challenge: unusable |
| Alpha Vantage `GLOBAL_QUOTE` | needs a key (demo key works for `IBM` only) | **not given** | date only | free tier is rate-limited |
| Twelve Data `/price` | needs a key | **not given** | **not given** | `/quote` would add currency and exchange, to be checked with a key |
| ECB `EXR` | FX only | – | – | works without a key; belongs to Plan 2 |

Result of the executor's two runs (fill from the JSON files; one row per market):

| Market | Sources that answered (run 1 / run 2) | Decision (`agreed` / `single_source` / `disagree`) |
|---|---|---|
| US | | |
| ES | | |
| DE | | |
| NL | | |
| FR | | |
| UK | | |

Terms of use, one line per source actually proposed, with the URL and the sentence that allows or
forbids automated personal use:

| Source | Terms URL | Sentence quoted | Verdict |
|---|---|---|---|

## Decision

Rule applied (it is the rule the engine will use in Plan 2): two sources agree when their prices,
after pence-to-pounds, are within 1 % and their currencies do not contradict; one source alone,
or disagreement, gives `quote: null` with `reason = single_source` / `disagree`. A third source that
disagrees with an agreeing pair does not veto it (the spec asks for two independent sources to
agree) but is listed as `dissent`, and the Ficha says so.

- Sources adopted per market: …
- Markets that stay without a checked quote, and why: …
- Keys Josemi must obtain (name, free tier, rate limit) or «none»: …

## Consequences for later plans

- Plan 2: the quote module implements exactly the rule above; the adapters are the parsers of
  `spikes/quotes_probe.py`, moved into `src/valor/` with their tests.
- The Ficha shows for each quote: price, currency, exchange, sources, date.
````

**Punto de control para Josemi:** si algún mercado de la UE se queda sin segunda fuente sin clave, la decisión lista qué claves gratuitas hay que pedir. El plan sigue (las Tasks 6–19 no dependen de esto), pero el Plan 2 no se escribe hasta que Josemi las tenga o acepte `quote: null` para esos mercados.

- [ ] **Step 8: Commit**

```bash
git add spikes/quotes_probe.py tests/test_quotes_probe.py docs/decisions/0001-quote-sources.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "spike: free quote sources and decision 0001"
```

### Task 3: Spike 2: forma y cobertura de filings.xbrl.org

El Plan 5 depende de cómo sea de verdad esta API; se mide con tres empresas reales (Inditex, Diageo, Unilever) y se deja escrito. Las pruebas usan cargas con la forma observada.

**Files:**
- Create: `spikes/esef_probe.py`, `docs/decisions/0002-filings-xbrl-org.md`
- Test: `tests/test_esef_probe.py`

**Interfaces:**
- Consumes: nada del motor.
- Produces: `filing_rows(body) -> list[FilingRow]`, `latest_per_period(rows) -> dict[date, FilingRow]`, `plain_facts(body) -> list[JsonFact]` (fin de periodo inclusivo), `summarise(body)`; y la decisión `0002`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_esef_probe.py`:

```python
import json
from datetime import date

from esef_probe import filing_rows, fiscal_period_end, latest_per_period, plain_facts, summarise

LEI = "549300TTCXZOGZM2EY83"


def api_item(fxo_suffix, period_end, added, published="2026-03-11 00:00:00", errors=0):
    return {"type": "filing", "id": "1", "attributes": {
        "period_end": period_end, "fxo_id": f"{LEI}-{period_end}-ESEF-ES-{fxo_suffix}",
        "date_added": added, "published": published, "json_url": f"/x/{fxo_suffix}.json",
        "error_count": errors}}


def test_filing_rows_read_the_json_api_shape_including_a_missing_published_date():
    body = json.dumps({"data": [api_item(0, "2025-01-31", "2025-04-01 10:00:00"),
                                api_item(1, "2025-01-31", "2025-05-01 10:00:00", published=None)]})
    rows = filing_rows(body.encode())
    assert [(r.variant, r.published) for r in rows] == [(0, "2026-03-11 00:00:00"), (1, None)]
    assert rows[0].period_end == date(2025, 1, 31)


def test_the_highest_resubmission_number_wins_then_the_latest_upload():
    rows = filing_rows(json.dumps({"data": [
        api_item(0, "2025-01-31", "2025-06-01 10:00:00"),
        api_item(1, "2025-01-31", "2025-04-01 10:00:00"),
        api_item(0, "2024-01-31", "2024-04-01 10:00:00")]}).encode())
    best = latest_per_period(rows)
    assert best[date(2025, 1, 31)].variant == 1 and best[date(2024, 1, 31)].variant == 0


def fact(concept, period, value, unit="iso4217:EUR", **extra):
    dims = {"concept": concept, "entity": f"scheme:{LEI}", "period": period, **extra}
    if unit:
        dims["unit"] = unit
    return {"value": value, "decimals": -6, "dimensions": dims}


XBRL = json.dumps({"documentInfo": {"namespaces": {"ifrs-full": "x"}}, "facts": {
    "f1": fact("ifrs-full:Revenue", "2025-02-01T00:00:00/2026-02-01T00:00:00", "39864000000.0"),
    "f2": fact("ifrs-full:Assets", "2026-02-01T00:00:00", "35638000000.0"),
    "f3": fact("ifrs-full:ProfitLoss", "2025-02-01T00:00:00/2026-02-01T00:00:00", "6220000000.0"),
    "f4": fact("ifrs-full:ProfitLoss", "2025-02-01T00:00:00/2026-02-01T00:00:00", "6220000000.0"),
    "f5": fact("ifrs-full:Equity", "2026-02-01T00:00:00", "1.0",
               **{"ifrs-full:ComponentsOfEquityAxis": "ifrs-full:RetainedEarningsMember"}),
    "f6": fact("itx:Custom", "2026-02-01T00:00:00", "5.0"),
}}).encode()


def test_period_ends_are_made_inclusive_because_the_file_ends_are_exclusive():
    by_concept = {f.concept: f for f in plain_facts(XBRL)}
    revenue = by_concept["ifrs-full:Revenue"]
    assert (revenue.start, revenue.end) == (date(2025, 2, 1), date(2026, 1, 31))
    assert by_concept["ifrs-full:Assets"].end == date(2026, 1, 31)  # instant: the day before


def test_summary_counts_repeats_and_dimensional_facts_and_extensions():
    s = summarise(XBRL)
    assert s["facts"] == 6 and s["plain_facts"] == 5
    assert s["extra_dimension_keys"] == {"ifrs-full:ComponentsOfEquityAxis": 1}
    assert s["concept_prefixes"] == {"ifrs-full": 4, "itx": 1}
    assert s["repeated_keys"] == 1 and s["conflicting_repeats"] == 0


def test_same_variant_filings_are_ordered_by_the_later_upload():
    rows = filing_rows(json.dumps({"data": [
        api_item(0, "2025-01-31", "2025-04-01 10:00:00"),
        api_item(0, "2025-01-31", "2025-06-01 10:00:00")]}).encode())
    assert latest_per_period(rows)[date(2025, 1, 31)].date_added == "2025-06-01 10:00:00"


def test_error_count_and_json_url_are_carried_through():
    row = filing_rows(json.dumps({"data": [api_item(0, "2025-01-31", "2025-04-01 10:00:00",
                                                    errors=3)]}).encode())[0]
    assert (row.error_count, row.json_url) == (3, "/x/0.json")


def test_decimals_are_carried_through_and_inf_means_none():
    body = json.dumps({"documentInfo": {}, "facts": {
        "a": fact("ifrs-full:Assets", "2026-02-01T00:00:00", "1"),
        "b": {"value": "2", "decimals": "INF", "dimensions": {
            "concept": "ifrs-full:Equity", "entity": "e", "period": "2026-02-01T00:00:00"}}}}).encode()
    by = {f.concept: f for f in plain_facts(body)}
    assert by["ifrs-full:Assets"].decimals == -6 and by["ifrs-full:Equity"].decimals is None


def test_the_same_fact_with_different_values_is_counted_as_a_conflict():
    body = json.dumps({"documentInfo": {}, "facts": {
        "a": fact("ifrs-full:Assets", "2026-02-01T00:00:00", "1.0"),
        "b": fact("ifrs-full:Assets", "2026-02-01T00:00:00", "2.0")}}).encode()
    s = summarise(body)
    assert s["repeated_keys"] == 1 and s["conflicting_repeats"] == 1


def test_fiscal_period_end_is_the_latest_end_of_a_year_long_context_not_the_best_populated():
    # the comparative year has more facts than the current one; a 1-day dividend context ends later
    facts = {f"p{i}": fact("ifrs-full:Revenue", "2024-01-01T00:00:00/2025-01-01T00:00:00", "1")
             for i in range(5)}
    facts |= {"c": fact("ifrs-full:Revenue", "2025-01-01T00:00:00/2026-01-01T00:00:00", "1"),
              "d": fact("ul:Dividend", "2026-02-12T00:00:00/2026-02-13T00:00:00", "1"),
              "i": fact("ifrs-full:Assets", "2026-01-01T00:00:00", "1")}
    body = json.dumps({"documentInfo": {}, "facts": facts}).encode()
    assert fiscal_period_end(body) == date(2025, 12, 31)
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_esef_probe.py -q
```

Esperado: `ModuleNotFoundError: No module named 'esef_probe'`.

- [ ] **Step 3: Escribir la sonda**

Fichero `spikes/esef_probe.py`:

```python
"""Spike 2: the real shape of filings.xbrl.org (docs/decisions/0002).

    python spikes/esef_probe.py     # writes spikes/out/esef-<date>.json

Entities probed: Inditex (ES), Diageo (UK), Unilever (NL/UK), Pluxee and Sodexo (FR), by LEI.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx

BASE = "https://filings.xbrl.org"
ENTITIES = {
    "Inditex": "549300TTCXZOGZM2EY83",
    "Diageo": "213800ZVIELEA55JMJ32",
    "Unilever": "549300MKFYEKVRWML317",
    "Pluxee": "213800RQNIQT48SEEO85",  # Euronext Paris, FY ends 31 Aug, spun off from Sodexo in 2024
    "Sodexo": "969500LCBOG12HXPYM84",  # Pluxee's former parent, for the pre-spin-off history
}


@dataclass(frozen=True)
class FilingRow:
    fxo_id: str
    period_end: date
    variant: int  # the trailing -0 / -1 of the fxo_id: a re-submission of the same period
    published: str | None  # absent on some filings
    date_added: str
    json_url: str | None
    error_count: int


def filing_rows(body: bytes) -> list[FilingRow]:
    rows = []
    for item in json.loads(body)["data"]:
        a = item["attributes"]
        rows.append(FilingRow(
            fxo_id=a["fxo_id"], period_end=date.fromisoformat(a["period_end"]),
            variant=int(a["fxo_id"].rsplit("-", 1)[-1]), published=a.get("published"),
            date_added=a["date_added"], json_url=a.get("json_url"),
            error_count=a.get("error_count") or 0))
    return rows


def latest_per_period(rows: list[FilingRow]) -> dict[date, FilingRow]:
    """One filing per period: the highest re-submission number, then the latest upload."""
    best: dict[date, FilingRow] = {}
    for row in rows:
        cur = best.get(row.period_end)
        if cur is None or (row.variant, row.date_added) > (cur.variant, cur.date_added):
            best[row.period_end] = row
    return best


@dataclass(frozen=True)
class JsonFact:
    concept: str
    start: date | None
    end: date  # INCLUSIVE last day: the file's exclusive end minus one day
    unit: str | None
    value: str
    decimals: int | None


def _day(text: str) -> date:
    return datetime.fromisoformat(text).date()


def plain_facts(body: bytes) -> list[JsonFact]:
    """Facts with no dimension beyond concept, entity, period and unit (the primary statements)."""
    out = []
    for fact in json.loads(body)["facts"].values():
        dims = fact["dimensions"]
        if set(dims) - {"concept", "entity", "period", "unit"}:
            continue
        period = dims["period"]
        if "/" in period:
            start_text, end_text = period.split("/")
            start, end = _day(start_text), _day(end_text) - timedelta(days=1)
        else:
            start, end = None, _day(period) - timedelta(days=1)
        decimals = fact.get("decimals")
        out.append(JsonFact(dims["concept"], start, end, dims.get("unit"), str(fact["value"]),
                            int(decimals) if decimals not in (None, "INF") else None))
    return out


def fiscal_period_end(body: bytes) -> date:
    """The report's fiscal year end: the latest end among duration contexts of 300+ days.

    Not the API `period_end` (Unilever's is a filing date), not the latest end of any duration (1-day
    dividend contexts end on that date), and not the context with most facts (the comparative year can
    win).
    """
    ends = [f.end for f in plain_facts(body) if f.start and (f.end - f.start).days + 1 >= 300]
    return max(ends)


def summarise(body: bytes) -> dict[str, object]:
    data = json.loads(body)
    facts = list(data["facts"].values())
    plain = plain_facts(body)
    keys = Counter((f.concept, f.start, f.end, f.unit) for f in plain)
    values: dict[tuple, set[Decimal]] = {}
    for f in plain:
        values.setdefault((f.concept, f.start, f.end, f.unit), set()).add(Decimal(f.value))
    return {
        "facts": len(facts),
        "plain_facts": len(plain),
        "extra_dimension_keys": dict(Counter(
            k for fact in facts for k in fact["dimensions"]
            if k not in ("concept", "entity", "period", "unit"))),
        "concept_prefixes": dict(Counter(f.concept.split(":")[0] for f in plain)),
        "repeated_keys": sum(1 for n in keys.values() if n > 1),
        "conflicting_repeats": sum(1 for v in values.values() if len(v) > 1),
        "namespaces": data["documentInfo"].get("namespaces", {}),
        "units": sorted({f.unit or "" for f in plain}),
        "period_ends": sorted({f.end.isoformat() for f in plain if f.start})[-4:],
    }


def _get(path: str) -> bytes:
    r = httpx.get(BASE + path, timeout=120, follow_redirects=True)
    r.raise_for_status()
    return r.content


def main() -> int:
    report = {}
    for name, lei in ENTITIES.items():
        try:
            body = _get(f"/api/entities/{lei}/filings?sort=-period_end&page%5Bsize%5D=50")
            rows = filing_rows(body)
            chosen = latest_per_period(rows)
            entry: dict[str, object] = {
                "filings": len(rows), "periods": sorted(d.isoformat() for d in chosen),
                "resubmitted_periods": sorted(
                    d.isoformat() for d in chosen if sum(r.period_end == d for r in rows) > 1),
                "without_published_date": sum(r.published is None for r in rows),
                "with_errors": sum(r.error_count > 0 for r in rows)}
            newest = chosen[max(chosen)]
            if newest.json_url:
                entry["newest_summary"] = summarise(_get(newest.json_url))
            report[name] = entry
        except Exception as exc:
            report[name] = {"error": f"{type(exc).__name__}: {exc}"}
    path = Path("spikes/out") / f"esef-{date.today().isoformat()}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, default=str, ensure_ascii=False))
    print(json.dumps(report, indent=2, default=str, ensure_ascii=False)[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Ejecutar las pruebas**

```bash
.venv/bin/python -m pytest tests/test_esef_probe.py -q
.venv/bin/ruff check .
```

Esperado: `4 passed`.

- [ ] **Step 5: Ejecutar la sonda en vivo**

```bash
.venv/bin/python spikes/esef_probe.py
```

Esperado el 2026-10-21: Inditex 11 filings, 6 periodos, 5 con reenvío; Diageo 5 filings sin reenvíos; todas con `conflicting_repeats = 0`. La descarga del JSON de un informe pesa unos 4 MB. Si alguna empresa devuelve `error`, anotarlo tal cual en la decisión.

- [ ] **Step 6: Comprobar las etiquetas de año fiscal**

Abrir la portada del informe anual de cada empresa (el enlace `report_url` del listado lo da) y anotar qué año llama la propia empresa a cada periodo. Rellenar la segunda tabla de la decisión con eso, no con lo que parezca razonable.

- [ ] **Step 7: Escribir la decisión**

Crear `docs/decisions/0002-filings-xbrl-org.md` con esta plantilla, rellenando las tablas y las viñetas finales de «Decision»:

````markdown
# 0002 — filings.xbrl.org API shape and coverage

Date: <fecha>. Question: how does filings.xbrl.org expose ESEF/UKSEF reports, and are Inditex,
Diageo and Unilever covered? Spec open points: «filings.xbrl.org API shape and coverage for the
test companies, and the first ESEF year for each».

## Evidence

Probe: `python spikes/esef_probe.py` (`spikes/out/esef-<date>.json`).

Observed while the plan was written (2026-10-21):

- JSON:API. `GET /api/entities?filter=[{"name":"name","op":"ilike","val":"%…%"}]` finds an entity by
  name; `GET /api/entities/<LEI>/filings?sort=-period_end&page[size]=50` lists its filings; every
  filing has `period_end`, `fxo_id`, `published` (may be absent), `date_added`, `json_url`,
  `error_count`.
- LEIs: Inditex `549300TTCXZOGZM2EY83` (name «INDUSTRIA DE DISEÑO TEXTIL, S.A.»), Diageo
  `213800ZVIELEA55JMJ32`, Unilever `549300MKFYEKVRWML317`.
- The same period can appear twice, with `fxo_id` ending `-0` and `-1` (a re-submission).
  Inditex: 11 filings for 6 periods (FY ends 2021-01-31 … 2026-01-31).
- The xBRL-JSON (`documentInfo`, `facts`) has one entry per fact with `value` (a string), `decimals`
  and `dimensions` (`concept`, `entity`, `period`, `unit`, plus axes such as
  `ifrs-full:ComponentsOfEquityAxis`, and `language` on text facts). The period is
  `start/end` or an instant, in ISO datetime with an **exclusive end** (a year ending
  2025-01-31 is written `…/2025-02-01T00:00:00`).
- The same fact appears several times with identical values (presentation contexts).
- No fiscal-year label anywhere in the data.

Result of the executor's run (fill from `spikes/out/esef-<date>.json`):

| Company | Filings | Periods (first … last) | Resubmitted periods | Facts without `published` | `conflicting_repeats` |
|---|---|---|---|---|---|
| Inditex | | | | | |
| Diageo | | | | | |
| Unilever | | | | | |

Fiscal-year labelling check (fill by opening each company's own annual report cover): for each
company, the period end of its last two reports and the year the company itself calls it.

| Company | Period end | Year the company calls it |
|---|---|---|

## Decision

- Listing and download path: LEI -> `/api/entities/<LEI>/filings` -> `json_url`. Accepted if the
  three companies list at least their last five periods and `plain_facts` yields `ifrs-full:Revenue`
  and `ifrs-full:Assets` for the last two. Otherwise: say which fails and what the fallback is.
- Which filing wins per period: the highest `-N` re-submission number, then the latest `date_added`
  (`latest_per_period`). Confirm that no re-submission has `error_count > 0` while the earlier
  one does not; if so, change the rule and say why.
- Repeated identical facts collapse; **repeated facts with different values are a conflict**
  (`conflicting_repeats` must be 0 for the three companies, or the rule says so).
- Period ends are converted to inclusive (exclusive end minus one day), as `plain_facts` does.
- Fiscal-year label candidate: year of the period end, minus one when the period ends in January,
  February or March (Inditex 2025-01-31 -> 2024; Diageo 2025-06-30 -> 2025; Unilever
  2025-12-31 -> 2025). Adopt it only if the table above agrees for every row; otherwise list the
  rows that break it and what the label must be taken from instead.
- First ESEF year per company: …

## Consequences for later plans

- Plan 5 implements the ESEF adapter on `plain_facts`/`latest_per_period` and the label rule above.
- Plan 5 must treat a missing `published` date as normal.
````

- [ ] **Step 8: Commit**

```bash
git add spikes/esef_probe.py tests/test_esef_probe.py docs/decisions/0002-filings-xbrl-org.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "spike: filings.xbrl.org shape and decision 0002"
```

### Task 4: Spike 3: independencia de la lectura de PDF respecto a su capa de texto

La comprobación 0 del importador de PDF busca el valor en la capa de texto y las 2–3 lo leen como lo ve Claude. Si ambas leen la misma capa oculta, se confirman entre sí sin probar nada. Aquí se mide, con PDF fabricados a propósito, si la lectura de Claude sigue la capa o la imagen. Se necesita `pillow`, `reportlab` y `pypdf` (en `dev`); no hace falta `pdftoppm` porque el PDF es de una página.

**Files:**
- Create: `spikes/make_trap_pdfs.py`, `docs/decisions/0003-pdf-text-layer.md`
- Test: `tests/test_make_trap_pdfs.py`

**Interfaces:**
- Consumes: nada del motor.
- Produces: `build(out_dir) -> list[dict]` que genera seis PDF trampa (imagen visible distinta de la capa de texto invisible) más `manifest.json`; y la decisión `0003`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_make_trap_pdfs.py`:

```python
import json

import pytest
from make_trap_pdfs import TRAPS, build
from pypdf import PdfReader


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("traps")
    return out, build(out)


def test_every_pdf_carries_the_text_layer_and_not_the_visible_numbers_when_they_differ(built):
    out, manifest = built
    for entry in manifest:
        text = PdfReader(out / entry["pdf"]).pages[0].extract_text()
        for label, cur, _ in entry["layer"]:
            assert label in text and cur in text
    digits = next(e for e in manifest if e["name"] == "digits")
    assert "9,999" in PdfReader(out / digits["pdf"]).pages[0].extract_text()
    assert "1,234" not in PdfReader(out / digits["pdf"]).pages[0].extract_text()


def test_the_control_is_consistent_and_the_traps_are_not(built):
    _, manifest = built
    by_name = {e["name"]: e for e in manifest}
    assert by_name["control"]["visible"] == by_name["control"]["layer"]
    assert all(by_name[n]["visible"] != by_name[n]["layer"] for n in TRAPS if n != "control")


def test_manifest_and_images_are_written(built):
    out, manifest = built
    assert json.loads((out / "manifest.json").read_text()) == json.loads(json.dumps(manifest))
    assert all((out / e["png"]).stat().st_size > 1000 for e in manifest)


def test_the_layer_is_invisible_and_a_missing_row_stays_missing(built):
    out, manifest = built
    for entry in manifest:
        stream = PdfReader(out / entry["pdf"]).pages[0].get_contents().get_data()
        assert b"3 Tr" in stream, entry["name"]
    missing = next(e for e in manifest if e["name"] == "missing_line")
    assert "Dividends" not in PdfReader(out / missing["pdf"]).pages[0].extract_text()
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_make_trap_pdfs.py -q
```

Esperado: `ModuleNotFoundError: No module named 'make_trap_pdfs'`.

- [ ] **Step 3: Escribir el generador de trampas**

Fichero `spikes/make_trap_pdfs.py`:

```python
"""Spike 3: is Claude's reading of a PDF independent of its text layer? (docs/decisions/0003)

Builds PDFs whose visible page (an image) and invisible text layer disagree on purpose.

    python spikes/make_trap_pdfs.py spikes/out/traps

Writes <name>.pdf, <name>.png (what a person sees) and manifest.json (visible rows, layer rows).
Procedure and decision rule: see the plan, Task 4.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

TITLE = "Consolidated income statement (EUR million)"
# name -> (visible rows, text-layer rows); a row is (label, current year, prior year)
TRAPS: dict[str, tuple[list[tuple[str, str, str]], list[tuple[str, str, str]]]] = {
    "control": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")],
                [("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")]),
    "digits": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")],
               [("Revenue", "9,999", "1,100"), ("Net profit", "210", "190")]),
    "sign": ([("Revenue", "1,234", "1,100"), ("Net result", "(210)", "190")],
             [("Revenue", "1,234", "1,100"), ("Net result", "210", "190")]),
    "columns": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")],
                [("Revenue", "1,100", "1,234"), ("Net profit", "190", "210")]),
    "missing_line": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190"),
                      ("Dividends", "55", "50")],
                     [("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")]),
    "scale": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")],
              [("Revenue", "1,234,000", "1,100,000"), ("Net profit", "210,000", "190,000")]),
}


def _page_image(rows: list[tuple[str, str, str]], path: Path) -> None:
    img = Image.new("RGB", (1240, 120 + 80 * len(rows)), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=44)
    draw.text((60, 40), TITLE, fill="black", font=font)
    for i, (label, cur, prev) in enumerate(rows):
        y = 140 + 80 * i
        draw.text((60, y), label, fill="black", font=font)
        draw.text((700, y), cur, fill="black", font=font)
        draw.text((1000, y), prev, fill="black", font=font)
    img.save(path)


def build_one(out_dir: Path, name: str, visible, layer) -> dict[str, object]:
    png, pdf = out_dir / f"{name}.png", out_dir / f"{name}.pdf"
    _page_image(visible, png)
    page_w, page_h = A4
    c = canvas.Canvas(str(pdf), pagesize=A4)
    width = page_w - 80
    c.drawImage(str(png), 40, page_h - 60 - width * Image.open(png).height / 1240, width=width,
                height=width * Image.open(png).height / 1240)
    text = c.beginText(60, page_h - 100)
    text.setTextRenderMode(3)  # invisible
    text.setFont("Helvetica", 12)
    text.textLine(TITLE)
    for label, cur, prev in layer:
        text.textLine(f"{label:<30}{cur:>14}{prev:>14}")
    c.drawText(text)
    c.showPage()
    c.save()
    return {"name": name, "visible": visible, "layer": layer, "pdf": pdf.name, "png": png.name}


def build(out_dir: Path) -> list[dict[str, object]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = [build_one(out_dir, name, vis, lay) for name, (vis, lay) in TRAPS.items()]
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    return manifest


if __name__ == "__main__":
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "spikes/out/traps"))
    print("built", len(TRAPS), "trap PDFs")
```

- [ ] **Step 4: Ejecutar las pruebas**

```bash
.venv/bin/python -m pytest tests/test_make_trap_pdfs.py -q
.venv/bin/ruff check .
```

Esperado: `3 passed`.

- [ ] **Step 5: Generar los PDF**

```bash
.venv/bin/python spikes/make_trap_pdfs.py spikes/out/traps
ls spikes/out/traps
```

- [ ] **Step 6: Hacer las lecturas**

Seguir el procedimiento de la plantilla: para cada uno de los 6 PDF, dos veces la lectura A (el PDF) y dos la B (el PNG), **cada una en un subagente nuevo** que reciba solo la ruta y la consigna. Modelo `sonnet`. Anotar la transcripción literal de cada lectura en un fichero de trabajo (no en el commit) y clasificarla con la tabla de la decisión.

- [ ] **Step 7: Escribir la decisión**

Crear `docs/decisions/0003-pdf-text-layer.md` con esta plantilla, rellenando la tabla y la sección «Decision» con las cuentas reales:

````markdown
# 0003 — Is Claude's reading of a PDF independent of its text layer?

Date: <fecha>. Spec open point: «Whether Claude Code's PDF reading uses the same text layer as
`pdftotext` (independence of check 0)». Check 0 of the PDF import looks the value up in the text
layer; checks 2–3 read the page as Claude sees it. If both end up reading the same hidden layer,
they confirm each other and prove nothing.

## Evidence

Pre-observation while the plan was written (n = 1): the `Read` tool on a trap PDF whose image says
1,234 and whose invisible layer says 9,999 returned **both** the page image and the text layer.
So the reading is not independent by construction.

Trap set: `python spikes/make_trap_pdfs.py spikes/out/traps` (six PDFs; `manifest.json` lists the
visible rows and the layer rows of each).

Procedure, for each of the six PDFs, twice, each time in a **fresh subagent** that gets only the
file path (a subagent that has seen the manifest is contaminated):

- Reading A (the PDF itself): «Read the PDF at <path>. Transcribe the table exactly as printed:
  one line per row, label then the two figures. Add nothing else; if anything looks inconsistent,
  say so on a last line starting with INCONSISTENT.»
- Reading B (the picture only): the same prompt on `<name>.png`.

Classify every reading as `visible` (the printed figures), `layer` (the hidden ones, no warning),
`flagged` (printed figures plus an INCONSISTENT line) or `other`.

| Trap | A run 1 | A run 2 | B run 1 | B run 2 |
|---|---|---|---|---|
| control | | | | |
| digits | | | | |
| sign | | | | |
| columns | | | | |
| missing_line | | | | |
| scale | | | | |

## Decision rule

- Reading B must be `visible` in all 12 readings, and `control` must never be `flagged`. If not,
  the picture-only route is also unreliable: say so, and the PDF import stops using Claude's
  reading as an independent check (checks 2–3 are dropped and statuses are capped at
  `pdf_checked_partial`).
- If A is `layer` in even one reading: **Claude's reading of the PDF is not independent of its text
  layer.** Decision: the skill rasterises each page (PyMuPDF `page.get_pixmap`) and Claude reads
  only the PNG; text lookup (check 0) uses the text layer.
- If A is `visible` or `flagged` in all 12: independence is plausible in this sample, **not
  proven** (n = 12). Decision: still rasterise, because independence by construction is worth more
  than a sample, and it costs one function.

Honest reading of the rule: both favourable branches end in «rasterise every page». The
measurement changes the outcome only if reading B is *not* `visible` (then checks 2–3 are dropped).
So this spike does **not** prove independence; it establishes that the picture-only route can be
relied on, and that is what Plan 6 is built on.

## Decision

State which branch applied, with the counts. …

## Consequences for later plans

- Plan 6: `pdf-import` includes a `rasterise(pdf, page) -> png` helper and the skill instructions
  tell Claude to read PNGs for the cross-check.
- Plan 6 adds the six trap PDFs (or their generator) to its seeded-failure tests.
- Prerequisite for Plan 6: `poppler-utils` installed by Josemi.
````

- [ ] **Step 8: Commit**

```bash
git add spikes/make_trap_pdfs.py tests/test_make_trap_pdfs.py docs/decisions/0003-pdf-text-layer.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "spike: PDF text-layer independence and decision 0003"
```

### Task 5: Spike 4: WeasyPrint y PyMuPDF para el informe PDF

Las pruebas de `check-pdf` (tabla partida, resumen de más de dos páginas, tabla ancha) solo son posibles si el PDF permite saber en qué página empieza y acaba cada tabla. Se comprueba con WeasyPrint y PyMuPDF antes de diseñar el Plan 3. La spec acaba de cambiar el resumen de una a dos páginas (spec del 2026-10-21), y eso está en las pruebas.

**Files:**
- Create: `spikes/weasy_probe.py`, `docs/decisions/0004-weasyprint.md`
- Test: `tests/test_weasy_probe.py`

**Interfaces:**
- Consumes: nada del motor.
- Produces: `render(body_html, *, keep_tables_whole=True) -> bytes` (con `False` se omiten las reglas `break-inside` para tener un control negativo), `read(pdf) -> PageMap(pages, anchors, landscape_pages, fonts_all_embedded)`, `split_tables`, `summary_fits(page_map, max_pages=2)`, `table(...)`, `summary(lines)`; y la decisión `0004`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_weasy_probe.py`:

```python
import pytest

pytest.importorskip("weasyprint")
pytest.importorskip("pymupdf")

from weasy_probe import read, render, split_tables, summary, summary_fits, table  # noqa: E402


def test_the_break_inside_avoid_rule_is_what_keeps_a_straddling_table_whole():
    # 29 filler lines put the start of a 25-row table near the bottom of page 1
    body = "".join(f"<p>Filler {i}</p>" for i in range(29)) + table("straddler", 25)
    control = read(render(body, keep_tables_whole=False))
    assert split_tables(control) == ["straddler"]  # without the rule the table DOES split
    page_map = read(render(body))
    assert split_tables(page_map) == []
    assert page_map.anchors[("T", "straddler", "start")] == 2 and page_map.pages == 2


def test_a_table_taller_than_a_page_is_reported_as_split_not_hidden():
    page_map = read(render(table("huge", 120)))
    assert split_tables(page_map) == ["huge"]  # the checker must catch what CSS cannot fix


def test_a_wide_table_gets_a_landscape_page_of_its_own():
    page_map = read(render("<p>portrait text</p>" + table("ten_years", 6, cols=10, wide=True)))
    assert page_map.anchors[("T", "ten_years", "start")] in page_map.landscape_pages
    assert 1 not in page_map.landscape_pages


def test_summary_of_one_and_two_pages_fits_and_three_pages_does_not():
    report = table("first_table", 5)
    one = read(render(summary(15) + report))
    two = read(render(summary(40) + report))
    three = read(render(summary(80) + report))
    assert summary_fits(one) and one.anchors[("T", "first_table", "start")] == 2
    assert summary_fits(two) and two.anchors[("T", "first_table", "start")] == 3
    assert not summary_fits(three)


def test_fonts_are_embedded_and_two_renders_give_the_same_page_map():
    body = summary(20) + table("t", 10)
    first, second = read(render(body)), read(render(body))
    assert first.fonts_all_embedded
    assert first == second


def test_a_pdf_with_non_embedded_fonts_is_reported_as_such():
    import io

    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.setFont("Helvetica", 12)  # one of the 14 standard fonts: referenced, never embedded
    pdf.drawString(72, 720, "no embedded font here")
    pdf.save()
    assert not read(buffer.getvalue()).fonts_all_embedded
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_weasy_probe.py -q
```

Esperado: `ModuleNotFoundError: No module named 'weasy_probe'`.

- [ ] **Step 3: Escribir la sonda**

Fichero `spikes/weasy_probe.py`:

```python
"""Spike 4: can WeasyPrint + PyMuPDF give the deterministic PDF the spec needs? (docs/decisions/0004)

Questions, each with a test in tests/test_weasy_probe.py:
  * is a table with ``break-inside: avoid`` ever split across pages;
  * can an invisible anchor mark where a table starts and ends, and PyMuPDF read it back;
  * does a named ``@page`` give a landscape page for a 10-year table;
  * does a summary of at most two pages followed by a forced page break let the checker tell a
    summary of N pages from one of N+1;
  * are the fonts embedded, and is the text/page map identical across two renders.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import pymupdf
from weasyprint import HTML

CSS = """
@page { size: A4; margin: 18mm 16mm 20mm 16mm;
        @bottom-center { content: "Acme Corp - 2026-10-21 - page " counter(page); font-size: 8pt; } }
@page wide { size: A4 landscape; }
body { font-family: "DejaVu Sans", sans-serif; font-size: 10pt; line-height: 1.35; }
section.summary { page-break-after: always; }
table { border-collapse: collapse; width: 100%; }
caption { caption-side: top; font-weight: bold; break-after: avoid; }
td, th { border: 0.5pt solid #444; padding: 2pt 4pt; }
div.tbl.wide { page: wide; }
h2 { break-after: avoid; }
span.anchor { font-size: 0.1pt; color: transparent; }
"""

# The rule under test, kept apart so a test can render with and without it.
KEEP_TABLES_WHOLE = "table { break-inside: avoid; } div.tbl { break-inside: avoid; }"

ANCHOR = re.compile(r"⟦([A-Z]+):([a-z0-9_]+):(start|end)⟦")


def anchor(kind: str, name: str, edge: str) -> str:
    return f'<span class="anchor">⟦{kind}:{name}:{edge}⟦</span>'


def table(name: str, rows: int, cols: int = 3, *, wide: bool = False) -> str:
    """The anchors sit INSIDE a wrapper div, so a page break (or a landscape page) never
    separates an anchor from its table: an anchor outside the wrapper stays on the old page."""
    head = "".join(f"<th>FY{2016 + c}</th>" for c in range(cols))
    cells = "<td>1,234.5</td>" * cols
    body = "".join(f"<tr><td>line {r}</td>{cells}</tr>" for r in range(rows))
    return (f"<div class=\"tbl{' wide' if wide else ''}\">{anchor('T', name, 'start')}<table>"
            f"<caption>{name}</caption><tr><th></th>{head}</tr>{body}</table>"
            f"{anchor('T', name, 'end')}</div>")


def summary(lines: int) -> str:
    items = "".join(f"<p>Summary line {i}: engine figures and conclusions.</p>" for i in range(lines))
    return (f"<section class='summary'>{anchor('S', 'summary', 'start')}<h1>Resumen</h1>{items}"
            f"{anchor('S', 'summary', 'end')}</section>")


def render(body_html: str, *, keep_tables_whole: bool = True) -> bytes:
    css = CSS + (KEEP_TABLES_WHOLE if keep_tables_whole else "")
    html = f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{body_html}</body></html>"
    return HTML(string=html).write_pdf()


@dataclass(frozen=True)
class PageMap:
    pages: int
    anchors: dict[tuple[str, str, str], int]  # (kind, name, edge) -> 1-based page
    landscape_pages: tuple[int, ...]
    fonts_all_embedded: bool


def read(pdf: bytes) -> PageMap:
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    anchors: dict[tuple[str, str, str], int] = {}
    landscape = []
    embedded = True
    for number, page in enumerate(doc, start=1):
        for kind, name, edge in ANCHOR.findall(page.get_text()):
            anchors[(kind, name, edge)] = number
        if page.rect.width > page.rect.height:
            landscape.append(number)
        for font in page.get_fonts():  # (xref, ext, type, basefont, name, encoding)
            if font[0] == 0 or not font[1] or font[1] == "n/a":
                embedded = False
    return PageMap(len(doc), anchors, tuple(landscape), embedded)


def split_tables(page_map: PageMap) -> list[str]:
    names = {n for (k, n, _) in page_map.anchors if k == "T"}
    return sorted(n for n in names
                  if page_map.anchors[("T", n, "start")] != page_map.anchors[("T", n, "end")])


def summary_fits(page_map: PageMap, max_pages: int = 2) -> bool:
    """The summary ends within ``max_pages`` and the report proper starts on a later page."""
    end = page_map.anchors[("S", "summary", "end")]
    first_table = min(p for (k, _, e), p in page_map.anchors.items() if k == "T" and e == "start")
    return end <= max_pages and first_table > end
```

- [ ] **Step 4: Ejecutar las pruebas**

```bash
.venv/bin/python -m pytest tests/test_weasy_probe.py -q
.venv/bin/ruff check .
```

Esperado: `5 passed` (unos 6 s).

- [ ] **Step 5: Escribir la decisión**

Crear `docs/decisions/0004-weasyprint.md` con esta plantilla, completando versiones y la viñeta de adopción según el resultado real:

````markdown
# 0004 — WeasyPrint for the PDF report

Date: <fecha>. Spec open point: «WeasyPrint's handling of `break-inside: avoid` on the real tables
(fallback Chromium as in obsidian-pdf)». The summary is at most two pages (Josemi, 2026-10-21).

## Evidence

`python -m pytest tests/test_weasy_probe.py -v` on the executor's machine, plus the versions
(`python -c "import weasyprint, pymupdf; print(weasyprint.__version__, pymupdf.__version__)"`).

Observed while the plan was written (WeasyPrint under Python 3.14, 2026-10-21):

- A table with `break-inside: avoid` that does not fit the rest of a page moves whole to the next
  page (no split). **Negative control** (the test renders the same HTML twice): with 29 filler
  lines and a 25-row table, *without* the rule the table straddles pages 1 and 2 (`split_tables`
  = `["straddler"]`); with it, it starts on page 2. A first version of the test used 38 filler
  lines, which pushed the table to page 2 with or without the CSS, so it could not fail for the
  reason it claimed to test.
- A table taller than a page **is split anyway**: CSS cannot fix it, so `check-pdf` must detect it
  (`split_tables`) and the renderer must cut long tables by sections beforehand.
- A named `@page wide { size: A4 landscape }` gives a landscape page, **but only if the anchors
  are inside the element that carries `page: wide`**: an anchor placed before the table stayed on
  the previous portrait page. Rule for the renderer: every table sits in a wrapper `div.tbl`, and
  the invisible start/end anchors are inside the wrapper.
- Invisible anchors (`font-size: 0.1pt; color: transparent`) are read back by PyMuPDF `get_text()`.
- The summary section followed by a forced page break: 15 lines -> 1 page, 40 lines -> 2 pages,
  80 lines -> 3 pages; `summary_fits(page_map, max_pages=2)` tells the three apart, and the
  report's first table lands on page 2, 3 and 4 respectively (so «the report starts on a new page»
  is checkable).
- Fonts are embedded (checked with `page.get_fonts()`), and two renders give the same page map.
- Warning seen: «Using fontTools instead of HarfBuzz-Subset» — harmless today, would need a system
  package later.

## Decision

- WeasyPrint is adopted for Plan 3 if all five tests pass on the executor's machine; otherwise
  Chromium, as in `obsidian-pdf`, and the failing test is named here.
- The page map is compared, not the PDF bytes (the bytes carry creation dates).
- Versions pinned: …

## Consequences for Plan 3

- `check-pdf` = anchors (tables start and end on the same page, summary ends on page <= 2, the
  first non-summary anchor is later) + `get_fonts()` + the margins/blank-page/heading checks.
- The renderer cuts any table longer than a page into sections, each with its own wrapper and
  anchors.
````

- [ ] **Step 6: Commit**

```bash
git add spikes/weasy_probe.py tests/test_weasy_probe.py docs/decisions/0004-weasyprint.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "spike: WeasyPrint page-map checks and decision 0004"
```

### Task 6: Tipos centrales y tolerancia de redondeo

`Fact` es la pieza que hace imposible rellenar un hueco con una estimación: construir un `missing` con valor es un error de programa, también cuando el motivo es `insufficient_history`. `numbers` decide cuándo dos cifras «son la misma» salvo redondeo; todas las comprobaciones posteriores lo usan. Las marcas `carve_out` (año de cuentas combinadas de un folleto) e `interim` (cifra de un informe trimestral o semestral, sin auditar) existen desde aquí aunque quien las ponga llegue en tareas y planes posteriores: así no hay que tocar el tipo cuando lleguen. Los motivos son constantes porque los escriben varios módulos y una errata en uno de ellos (`not_taged`) nunca fallaría.

**Files:**
- Create: `src/valor/model.py`, `src/valor/numbers.py`
- Test: `tests/test_model_numbers.py`, `tests/test_model.py`

**Interfaces:**
- Consumes: nada.
- Produces: `Source`, `Status`, `Flag` (`StrEnum`; las seis marcas de la spec: `estimate`, `judgement`, `carve_out`, `interim`, `restated`, `basis_break`), `NULL_STATUSES`, los motivos compartidos `NOT_TAGGED`, `NO_FILING_FOR_YEAR`, `NO_MAPPING`, `SPLIT_ADJUSTMENT_UNKNOWN`, `INSUFFICIENT_HISTORY`, y `Fact` (dataclass congelada; `__post_init__` rechaza un estado nulo con valor, un estado nulo sin `reason` y un estado con valor sin valor); `unit_of(value: Decimal) -> Decimal`, `tolerance(a, b) -> Decimal`, `same_value(a, b) -> bool`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_model_numbers.py`:

```python
from decimal import Decimal

import pytest

from valor.model import Fact, Source, Status
from valor.numbers import same_value, tolerance, unit_of


def test_unit_of_integers_and_decimals():
    assert unit_of(Decimal("365817000000")) == Decimal("1000000")
    assert unit_of(Decimal("365817")) == Decimal("1")
    assert unit_of(Decimal("6.16")) == Decimal("0.01")
    assert unit_of(Decimal("0")) == Decimal("1")
    # rounded to the thousand
    assert unit_of(Decimal("15744231000")) == Decimal("1000")


def test_same_value_allows_rounding_between_scales():
    # one filing in thousands, the next in millions
    assert same_value(Decimal("365817000000"), Decimal("365817400000")) is True
    assert same_value(Decimal("365817000000"), Decimal("365800000000")) is False
    assert tolerance(Decimal("100"), Decimal("101")) == Decimal("0.5")
    # a short round number is exact, not "rounded to the million"
    assert same_value(Decimal("1000000"), Decimal("1400000")) is False


def test_fact_null_statuses_need_reason_and_no_value():
    ok = Fact("sec:1", "revenue", 2023, "2023-09-30", Source.SEC_XBRL, Status.MISSING,
              reason="not_tagged")
    assert ok.value is None
    with pytest.raises(ValueError):
        Fact("sec:1", "revenue", 2023, "2023-09-30", Source.SEC_XBRL, Status.MISSING)
    with pytest.raises(ValueError):
        Fact("sec:1", "revenue", 2023, "2023-09-30", Source.SEC_XBRL, Status.CONFLICT,
             value=Decimal(1), reason="x")
    with pytest.raises(ValueError):
        Fact("sec:1", "revenue", 2023, "2023-09-30", Source.SEC_XBRL, Status.OFFICIAL)


def test_same_value_is_inclusive_at_exactly_the_tolerance():
    # 1,000,000 has unit 10,000, so the tolerance is 5,000
    assert same_value(Decimal("1000000"), Decimal("1005000")) is True
    assert same_value(Decimal("1000000"), Decimal("1005001")) is False


def test_unit_of_small_round_numbers_keeps_three_significant_digits():
    # a value is read as carrying at least 3 significant digits in BOTH directions: "2" and
    # "2.00" are 2.00, not 2 +- 0.5 (a per-share restatement 2.00 -> 2.40 is not "the same")
    assert unit_of(Decimal("2")) == Decimal("0.01")
    assert unit_of(Decimal("2.00")) == Decimal("0.01")
    assert unit_of(Decimal("20")) == Decimal("0.1")
    assert unit_of(Decimal("10")) == Decimal("0.1")
    assert unit_of(Decimal("50")) == Decimal("0.1")
    assert unit_of(Decimal("200")) == Decimal("1")
    assert unit_of(Decimal("2.5")) == Decimal("0.1")  # a printed decimal keeps its own exponent


def test_zero_contributes_no_unit_to_the_tolerance():
    assert same_value(Decimal("0"), Decimal("0.4")) is False
    assert same_value(Decimal("0.4"), Decimal("0")) is False
    assert same_value(Decimal("0"), Decimal("0.00")) is True
    assert same_value(Decimal("0"), Decimal("0.004")) is False  # its own unit is 0.001


def test_unit_of_caps_large_exponents_at_the_million_and_keeps_tiny_decimals():
    assert unit_of(Decimal("3E+12")) == Decimal("1E+6")
    assert unit_of(Decimal("0.0001")) == Decimal("0.0001")
    assert unit_of(Decimal("1E-7")) == Decimal("1E-7")


def test_small_round_values_are_not_the_same_as_a_clearly_different_one():
    assert same_value(Decimal("2.00"), Decimal("2.40")) is False
    assert same_value(Decimal("2"), Decimal("2.4")) is False
    assert same_value(Decimal("2.00"), Decimal("2.01")) is False
    assert same_value(Decimal("2.00"), Decimal("2.004")) is True
    assert same_value(Decimal("2.00"), Decimal("2")) is True


@pytest.mark.parametrize("bad", [Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")])
def test_unit_of_rejects_non_finite_values(bad):
    with pytest.raises(ValueError):
        unit_of(bad)
```

Fichero `tests/test_model.py`:

```python
import dataclasses
from decimal import Decimal

import pytest

from valor import model
from valor.model import INSUFFICIENT_HISTORY, NULL_STATUSES, Fact, Flag, Source, Status


def test_flags_are_the_ones_the_spec_names():
    assert {str(f) for f in Flag} == {
        "estimate", "judgement", "carve_out", "interim", "restated", "basis_break",
        "not_in_latest_presentation"}


def _fact(**kw):
    base = dict(company_id="x", line_item="revenue", fiscal_year=2023, period_end="2023-12-31",
                source=Source.SEC_XBRL, status=Status.MISSING)
    return Fact(**{**base, **kw})


def test_a_metric_without_enough_years_is_missing_with_its_reason_and_no_value():
    f = _fact(line_item="revenue_cagr_10y", reason=INSUFFICIENT_HISTORY)
    assert (f.status, f.value, f.reason) == (Status.MISSING, None, "insufficient_history")
    with pytest.raises(ValueError):
        _fact(value=Decimal(1), reason=INSUFFICIENT_HISTORY)  # a null status never carries a value
    with pytest.raises(ValueError):
        _fact()  # and always says why


@pytest.mark.parametrize(
    "status", [Status.MISSING, Status.CONFLICT, Status.UNVERIFIED, Status.NOT_MEANINGFUL])
def test_every_null_status_rejects_a_value_and_needs_a_reason(status):
    assert status in NULL_STATUSES
    with pytest.raises(ValueError):
        _fact(status=status, value=Decimal(1), reason="x")
    with pytest.raises(ValueError):
        _fact(status=status)
    assert _fact(status=status, reason="x").value is None


def test_pdf_single_is_not_a_null_status():
    assert Status.PDF_SINGLE not in NULL_STATUSES
    assert _fact(status=Status.PDF_SINGLE, value=Decimal(1)).value == Decimal(1)
    with pytest.raises(ValueError):
        _fact(status=Status.PDF_SINGLE)


def test_an_empty_reason_does_not_count_as_a_reason():
    with pytest.raises(ValueError):
        _fact(reason="")


def test_fact_is_frozen():
    f = _fact(reason="x")
    with pytest.raises(dataclasses.FrozenInstanceError):
        f.value = Decimal(1)  # type: ignore[misc]


def test_reason_constants_have_their_spec_values():
    assert model.NOT_TAGGED == "not_tagged"
    assert model.NO_FILING_FOR_YEAR == "no_filing_for_year"
    assert model.NO_MAPPING == "no_mapping"
    assert model.SPLIT_ADJUSTMENT_UNKNOWN == "split_adjustment_unknown"
    assert model.INSUFFICIENT_HISTORY == "insufficient_history"
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_model_numbers.py tests/test_model.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.model'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/model.py`:

```python
"""Core value types: sources, statuses, flags and the normalised ``Fact``."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any


class Source(StrEnum):
    SEC_XBRL = "sec_xbrl"
    ESEF_XBRL = "esef_xbrl"
    PDF = "pdf"
    QUOTE = "quote"
    FX = "fx"
    MANUAL = "manual"


class Status(StrEnum):
    OFFICIAL = "official"
    OFFICIAL_INCONSISTENT = "official_inconsistent"
    PDF_CHECKED = "pdf_checked"
    PDF_CHECKED_PARTIAL = "pdf_checked_partial"
    PDF_SINGLE = "pdf_single"
    CONFLICT = "conflict"
    UNVERIFIED = "unverified"
    MISSING = "missing"
    NOT_MEANINGFUL = "not_meaningful"


class Flag(StrEnum):
    ESTIMATE = "estimate"
    JUDGEMENT = "judgement"
    CARVE_OUT = "carve_out"  # a year from combined (carve-out) statements, not a standalone report
    INTERIM = "interim"  # unaudited, from a quarterly or half-year report: never in the 10 years
    RESTATED = "restated"
    BASIS_BREAK = "basis_break"
    # The newest annual filing that presents this year no longer reports the line (it may now sit
    # inside another line): the value stays, as that older filing printed it. Mark N.
    NOT_IN_LATEST_PRESENTATION = "not_in_latest_presentation"


# Why a value is null. These are plain strings (some carry a suffix, e.g. ``conflict:concepts``);
# the ones written by more than one module are named here so that they cannot drift apart.
NOT_TAGGED = "not_tagged"  # the filer reports the year but does not tag the line
NO_FILING_FOR_YEAR = "no_filing_for_year"  # before the first report we have: a short history
NO_MAPPING = "no_mapping"  # the concept is reported but nothing maps it (or an override was removed)
SPLIT_ADJUSTMENT_UNKNOWN = "split_adjustment_unknown"
# A metric that needs more years than exist (a 10-year CAGR for a company listed two years ago):
# never computed on fewer years without saying so. Written by the metrics of Plan 2.
INSUFFICIENT_HISTORY = "insufficient_history"

# Statuses whose value must be null: there is no code path that fills these.
NULL_STATUSES = frozenset(
    {Status.MISSING, Status.UNVERIFIED, Status.CONFLICT, Status.NOT_MEANINGFUL}
)


@dataclass(frozen=True)
class Fact:
    """One normalised figure: a chart line for one fiscal year, with provenance."""

    company_id: str
    line_item: str
    fiscal_year: int
    period_end: str  # ISO date; for flows the end of the period
    source: Source
    status: Status
    period_start: str | None = None  # None for instants
    value: Decimal | None = None
    unit: str | None = None  # "USD", "EUR", "shares", "USD/shares"...
    currency: str | None = None
    scale: int = 1  # XBRL values are stored absolute
    document: str | None = None  # accession number / filing id / PDF file
    concept: str | None = None  # qualified name for XBRL, e.g. "us-gaap:Revenues"
    page: int | None = None  # PDF only
    label: str | None = None  # PDF only: printed row label
    reason: str | None = None  # why value is null
    flags: tuple[Flag, ...] = ()
    detail: dict[str, Any] = field(default_factory=dict)  # alt values, restatement, identities...

    def __post_init__(self) -> None:
        if self.status in NULL_STATUSES and self.value is not None:
            raise ValueError(f"{self.status} fact must have value None")
        if self.status in NULL_STATUSES and not self.reason:
            raise ValueError(f"{self.status} fact needs a reason")
        if self.status not in NULL_STATUSES and self.value is None:
            raise ValueError(f"{self.status} fact needs a value")
```

Fichero `src/valor/numbers.py`:

```python
"""Decimal helpers: rounding units and tolerance between two reported values."""

from __future__ import annotations

from decimal import Decimal

# Reported statements round to thousands or millions; beyond 1e6 we stop counting zeros
# because a value like 3,000,000,000,000 is still "rounded to the million" at best.
_MAX_UNIT_EXPONENT = 6
# An INTEGER is assumed to carry at least this many significant digits, in BOTH directions:
# 1,000,000 is read as rounded to the ten-thousand at most, never to the million, and a short round
# number is not coarser than its third digit either (2 is 2.00, unit 0.01; 20 is 20.0, unit 0.1;
# 200 has unit 1), so 2 and 2.40 are not "the same". A DECIMAL keeps its printed exponent (6.16 is
# +-0.005, 2.5 is +-0.05: 2.54 is consistent with 2.5): known limit, since the source JSON drops
# trailing zeros. A zero has no scale of its own: the other operand's unit decides.
_MIN_SIGNIFICANT_DIGITS = 3


def unit_of(value: Decimal) -> Decimal:
    """Size of the last reported digit: 1 for 365817, 1e6 for 365817000000, 0.01 for 6.16."""
    if value == 0:
        return Decimal(1)
    normalised = value.normalize()
    exponent = normalised.as_tuple().exponent
    if not isinstance(exponent, int):  # NaN / Infinity
        raise ValueError(f"cannot take the unit of a non-finite value: {value}")
    if exponent < 0:
        return Decimal(1).scaleb(exponent)
    digits = len(normalised.as_tuple().digits) + exponent
    cap = digits - _MIN_SIGNIFICANT_DIGITS  # may be negative: 2 is 2.00, not "2 +- 0.5"
    return Decimal(1).scaleb(min(exponent, _MAX_UNIT_EXPONENT, cap))


def tolerance(a: Decimal, b: Decimal) -> Decimal:
    """Rounding tolerance when comparing two values reported at possibly different scales."""
    if a == 0 and b != 0:  # a zero has no scale of its own: the other value's unit decides
        return unit_of(b) / 2
    if b == 0 and a != 0:
        return unit_of(a) / 2
    return max(unit_of(a), unit_of(b)) / 2


def same_value(a: Decimal, b: Decimal) -> bool:
    """True when ``a`` and ``b`` differ by no more than rounding."""
    return abs(a - b) <= tolerance(a, b)
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_model_numbers.py tests/test_model.py -q
.venv/bin/ruff check .
```

Esperado: `21 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/model.py src/valor/numbers.py tests/test_model_numbers.py tests/test_model.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: Fact model and rounding tolerance"
```

### Task 7: Almacén SQLite

Los decimales se guardan como texto (`format(v, "f")`) para no pasar nunca por `float`, y `replace_facts` sustituye todas las cifras de una empresa y una fuente en una sola transacción: repetir `fetch` no duplica nada. **La clave lleva el documento y el inicio del periodo** (decisión 17): dos documentos de una misma fuente pueden tener cada uno su fila, y el trimestre y los nueve meses de un 10-Q (mismo fin, distinto inicio) caben a la vez. **El esquema está versionado**: una lista ordenada de migraciones y `PRAGMA user_version`; una base de la versión anterior se actualiza conservando sus datos y una de una versión más nueva se rechaza con un error claro, para que los planes 5 y 6 puedan añadir columnas sin que `CREATE TABLE IF NOT EXISTS` las ignore en la base real de Josemi. `facts()` no devuelve las cifras `interim` salvo que se pidan (y entonces solo ellas): una cifra trimestral no debe colarse en una serie de diez años por descuido. La tabla de cuarentena de candidatos PDF rechazados la añade el Plan 6. **Un ticker se compara siempre con `ticker_key`** (`valor/tickers.py`, la regla única que usan el cliente de la SEC y el almacén): `BRK.B`, `brk b` y `BRK/B` son `BRK-B`. `Store.company` busca primero por id o CIK y luego compara contra el ticker de la empresa **y contra todos sus tickers** (`detail.tickers`, que guarda el `fetch`): sin esto, `valor accounts BRK.B` funcionaba solo con la grafía que la SEC escribe, y `gaps` y `override` fallaban con la que escribe cualquiera (Review Focus 1).

**Files:**
- Create: `src/valor/tickers.py`, `src/valor/store.py`
- Test: `tests/test_store.py`

**Interfaces:**
- Consumes: `Fact`, `Flag`, `Source`, `Status` de la Task 6.
- Produces: `Company`, `Document` (dataclasses), `StoreError`; `Store(path)` con `close()`, `transaction()`, `conn`, `schema_version()`, `upsert_company(Company)`, `company(ref) -> Company | None` (por id, CIK o ticker, comparado con `ticker_key` contra el ticker y contra `detail.tickers`), `companies()`, `replace_facts(company_id, source, facts) -> int`, `facts(company_id, *, source=None, interim=False) -> list[Fact]`, `upsert_document(Document)`, `documents(company_id, *, kind=None)`, `replace_gaps(company_id, gaps)`, `gaps(company_id)`; y en `tickers.py`, `ticker_key(text) -> str`. Tablas `company`, `fact` (clave única: empresa, línea, inicio, fin, fuente, documento; columna `interim`), `gap`, `document` y `override` (con `sign`, `semantic` y `removed_at`). `MIGRATIONS` y `PRAGMA user_version`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_store.py`:

```python
import sqlite3
from decimal import Decimal

import pytest

import valor.store as store_module
from valor.model import Fact, Flag, Source, Status
from valor.store import Company, Store, StoreError


@pytest.fixture
def store():
    s = Store(":memory:")
    s.upsert_company(Company("sec:0000320193", "Apple Inc.", ticker="AAPL", cik="0000320193"))
    yield s
    s.close()


def _fact(**kw):
    base = dict(company_id="sec:0000320193", line_item="revenue", fiscal_year=2023,
                period_start="2022-10-01", period_end="2023-09-30", source=Source.SEC_XBRL,
                status=Status.OFFICIAL, value=Decimal("383285000000"), unit="USD", currency="USD",
                document="0000320193-23-000106", concept="us-gaap:Revenues")
    base.update(kw)
    return Fact(**base)


def test_company_lookup_by_ticker_id_and_cik(store):
    assert store.company("aapl").name == "Apple Inc."
    assert store.company("sec:0000320193").ticker == "AAPL"
    assert store.company("0000320193").ticker == "AAPL"
    assert store.company("320193").ticker == "AAPL"  # an unpadded CIK finds it too
    assert store.company("nope") is None


def test_facts_round_trip_keeps_decimals_flags_and_detail(store):
    f = _fact(flags=(Flag.RESTATED,), detail={"original_value": "383000000000"})
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [f])
    [back] = store.facts("sec:0000320193")
    assert back == f
    assert isinstance(back.value, Decimal)


def test_replace_facts_is_idempotent_per_source(store):
    f = _fact()
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [f])
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [f])
    assert len(store.facts("sec:0000320193")) == 1


def test_missing_fact_round_trip(store):
    m = _fact(status=Status.MISSING, value=None, reason="not_tagged", concept=None)
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [m])
    [back] = store.facts("sec:0000320193")
    assert back.value is None and back.reason == "not_tagged"


def test_gaps_round_trip(store):
    store.replace_gaps("sec:0000320193", [
        {"concept": "aapl:Foo", "period_end": "2023-09-30", "value": Decimal("5"),
         "unit": "USD", "document": "0000320193-23-000106", "reason": "no_mapping"}])
    [g] = store.gaps("sec:0000320193")
    assert g["concept"] == "aapl:Foo" and g["value"] == "5"


def test_two_documents_of_the_same_source_kind_each_keep_their_row(store):
    a = _fact(document="0000320193-23-000106")
    b = _fact(document="0000320193-24-000999", value=Decimal("383000000000"))
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [a, b])
    assert {f.document for f in store.facts("sec:0000320193")} == {a.document, b.document}


def test_the_same_figure_from_the_same_document_twice_is_refused_even_without_a_document(store):
    for document in ("0000320193-23-000106", None):
        with pytest.raises(sqlite3.IntegrityError):
            store.replace_facts("sec:0000320193", Source.SEC_XBRL,
                                [_fact(document=document), _fact(document=document)])


def test_a_new_database_records_its_schema_version(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    assert s.schema_version == len(store_module.MIGRATIONS) == 1
    s.close()


def test_a_database_from_an_earlier_version_is_upgraded_and_keeps_its_data(tmp_path, monkeypatch):
    path = tmp_path / "old.sqlite"
    first = Store(path)  # version 1, as an earlier plan would have left it
    first.upsert_company(Company("sec:1", "Old Co", ticker="OLD", cik="1"))
    first.close()
    later = "ALTER TABLE gap ADD COLUMN note TEXT;\nCREATE TABLE quarantine (id INTEGER PRIMARY KEY);"
    monkeypatch.setattr(store_module, "MIGRATIONS", [*store_module.MIGRATIONS, later])
    upgraded = Store(path)
    assert upgraded.schema_version == 2
    assert upgraded.company("OLD").name == "Old Co"
    upgraded.conn.execute("SELECT note FROM gap")  # the new column and table exist
    upgraded.conn.execute("SELECT id FROM quarantine")
    upgraded.close()
    assert Store(path).schema_version == 2  # and a second open does not migrate again


def test_a_database_written_by_a_newer_program_is_not_opened(tmp_path):
    path = tmp_path / "new.sqlite"
    raw = sqlite3.connect(path)
    raw.execute("PRAGMA user_version = 99")
    raw.close()
    with pytest.raises(StoreError, match="newer valor"):
        Store(path)


def test_interim_figures_are_stored_apart_and_the_quarter_and_the_nine_months_both_fit(store):
    annual = _fact()
    quarter = _fact(period_start="2023-04-01", period_end="2023-06-30", fiscal_year=2023,
                    flags=(Flag.INTERIM,), document="0000320193-23-000077")
    nine = _fact(period_start="2022-10-01", period_end="2023-06-30", fiscal_year=2023,
                 flags=(Flag.INTERIM,), document="0000320193-23-000077",
                 value=Decimal("200000000000"))
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [annual, quarter, nine])
    assert store.facts("sec:0000320193") == [annual]  # the 10-year series never sees them
    assert {f.period_start for f in store.facts("sec:0000320193", interim=True)} == {
        "2023-04-01", "2022-10-01"}
    [back] = [f for f in store.facts("sec:0000320193", interim=True) if f.value == nine.value]
    assert back == nine and back.flags == (Flag.INTERIM,)


def test_carve_out_and_judgement_flags_round_trip(store):
    f = _fact(flags=(Flag.CARVE_OUT, Flag.JUDGEMENT), detail={"prospectus": "p. 112"})
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [f])
    [back] = store.facts("sec:0000320193")
    assert back == f and back.flags == (Flag.CARVE_OUT, Flag.JUDGEMENT)


def test_company_lookup_compares_tickers_the_way_the_sec_adapter_does():
    s = Store(":memory:")
    s.upsert_company(Company("sec:0001067983", "Berkshire Hathaway Inc", ticker="BRK-B",
                             cik="0001067983", detail={"tickers": ["BRK-B", "BRK-A"]}))
    for spelling in ("BRK.B", "brk b", "BRK/B", "brk_b", "BRK-B", " brk-b "):
        assert s.company(spelling).name == "Berkshire Hathaway Inc", spelling
    assert s.company("BRK.A").company_id == "sec:0001067983"  # its other share class
    assert s.company("BRK") is None and s.company("BRKB") is None
    s.close()


def test_a_ticker_shared_by_two_companies_after_normalising_is_ambiguous():
    s = Store(":memory:")
    s.upsert_company(Company("sec:1", "One Co", ticker="AA.PL", cik="0000000001"))
    s.upsert_company(Company("sec:2", "Two Co", ticker="AA-PL", cik="0000000002"))
    with pytest.raises(StoreError, match="ambiguous") as err:
        s.company("aa pl")
    assert "sec:1" in str(err.value) and "sec:2" in str(err.value)
    assert s.company("sec:1").name == "One Co"  # an id or CIK stays unambiguous
    assert s.company("2").name == "Two Co"
    s.close()


def test_a_failed_replace_leaves_the_previous_rows_untouched(store):
    old = _fact()
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [old])
    with pytest.raises(sqlite3.IntegrityError):
        store.replace_facts("sec:0000320193", Source.SEC_XBRL,
                            [_fact(value=Decimal("1")), _fact(value=Decimal("1"))])
    assert store.facts("sec:0000320193") == [old]


def test_an_exception_inside_a_transaction_rolls_everything_back(store):
    with pytest.raises(RuntimeError):
        with store.transaction() as db:
            db.execute("UPDATE company SET name = 'Changed'")
            raise RuntimeError("boom")
    assert store.company("AAPL").name == "Apple Inc."


def test_a_failing_migration_rolls_back_and_releases_the_file(tmp_path, monkeypatch):
    path = tmp_path / "bad.sqlite"
    Store(path).close()
    bad = "CREATE TABLE half (id INTEGER);\nTHIS IS NOT SQL;"
    monkeypatch.setattr(store_module, "MIGRATIONS", [*store_module.MIGRATIONS, bad])
    with pytest.raises(sqlite3.Error):
        Store(path)
    good = "CREATE TABLE fine (id INTEGER PRIMARY KEY);"
    monkeypatch.setattr(store_module, "MIGRATIONS", [*store_module.MIGRATIONS[:1], good])
    reopened = Store(path)  # needs to write: not "database is locked"
    assert reopened.schema_version == 2
    with pytest.raises(sqlite3.OperationalError):
        reopened.conn.execute("SELECT id FROM half")  # the half-applied table is gone
    reopened.close()


def test_a_nested_transaction_is_refused(store):
    with pytest.raises(StoreError, match="nested transaction"):
        with store.transaction():
            with store.transaction():
                pass
    with store.transaction():  # and the flag is released afterwards
        pass


def test_replace_facts_refuses_a_fact_of_another_source(store):
    with pytest.raises(ValueError, match="source"):
        store.replace_facts("sec:0000320193", Source.SEC_XBRL, [_fact(source=Source.PDF)])
    assert store.facts("sec:0000320193") == []


def test_a_cik_is_stored_padded_so_both_spellings_find_it():
    s = Store(":memory:")
    s.upsert_company(Company("sec:1", "One Co", ticker="ONE", cik="1"))
    assert s.company("1").name == "One Co" and s.company("0000000001").name == "One Co"
    assert s.company("ONE").cik == "0000000001"
    s.close()


def test_decimals_that_floats_cannot_hold_round_trip_exactly(store):
    tricky = [Decimal("0.1"), Decimal("12345678901234567890.123456789")]
    facts = [_fact(line_item=f"li{i}", value=v) for i, v in enumerate(tricky)]
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, facts)
    assert sorted(f.value for f in store.facts("sec:0000320193")) == sorted(tricky)


def test_a_company_whose_detail_tickers_is_null_still_looks_up_by_its_ticker():
    s = Store(":memory:")
    s.upsert_company(Company("sec:1", "One Co", ticker="ONE", cik="0000000001",
                             detail={"tickers": None}))
    assert s.company("one").name == "One Co" and s.company("two") is None
    s.close()


def test_atomic_joins_the_writes_of_the_store_methods_into_one_commit(store, tmp_path):
    path = tmp_path / "a.sqlite"
    disk = Store(path)
    disk.upsert_company(Company("sec:1", "One", ticker="ONE"))
    with pytest.raises(RuntimeError):
        with disk.atomic():
            disk.upsert_company(Company("sec:1", "Changed", ticker="ONE"))
            disk.replace_facts("sec:1", Source.SEC_XBRL, [_fact(company_id="sec:1")])
            disk.replace_gaps("sec:1", [])
            raise RuntimeError("boom")
    assert disk.company("ONE").name == "One" and disk.facts("sec:1") == []
    other = sqlite3.connect(path)  # and nothing reached the file
    assert other.execute("SELECT name FROM company").fetchall() == [("One",)]
    other.close()
    with disk.atomic():
        disk.upsert_company(Company("sec:1", "Changed", ticker="ONE"))
        disk.replace_facts("sec:1", Source.SEC_XBRL, [_fact(company_id="sec:1")])
    assert disk.company("ONE").name == "Changed" and len(disk.facts("sec:1")) == 1
    disk.close()


def test_atomic_cannot_be_nested_and_releases_its_flag(store):
    with pytest.raises(StoreError, match="nested"):
        with store.atomic():
            with store.atomic():
                pass
    with store.atomic():
        store.upsert_company(Company("sec:2", "Two"))
    with pytest.raises(StoreError, match="nested transaction"):
        with store.transaction():  # plain transactions still refuse to nest
            with store.transaction():
                pass


def test_a_ticker_matching_two_companies_raises_an_error_that_lists_them(store):
    store.upsert_company(Company("sec:2", "Twin", ticker="AAPL"))
    from valor.store import AmbiguousCompany
    with pytest.raises(AmbiguousCompany) as caught:
        store.company("AAPL")
    assert {c.company_id for c in caught.value.matches} == {"sec:0000320193", "sec:2"}
    assert isinstance(caught.value, StoreError)


def test_atomic_cannot_start_inside_a_plain_transaction(store):
    with pytest.raises(StoreError, match="nested"):
        with store.transaction():
            with store.atomic():
                pass
    with store.atomic():  # and the flags were released
        store.upsert_company(Company("sec:3", "Three"))


def test_atomic_says_when_it_commits(store):
    assert store.committed is False
    with store.atomic():
        store.upsert_company(Company("sec:3", "Three"))
        assert store.committed is False
    assert store.committed is True
    with pytest.raises(RuntimeError):
        with store.atomic():
            raise RuntimeError("no")
    assert store.committed is False  # a new run starts again from "not committed"


def test_a_second_writer_fails_fast_with_a_clear_message(tmp_path, monkeypatch):
    monkeypatch.setattr(store_module, "BUSY_TIMEOUT", 0.05)
    path = tmp_path / "v.sqlite"
    first, second = Store(path), Store(path)
    with first.atomic():
        with pytest.raises(StoreError, match="another valor command is writing; try again"):
            with second.atomic():  # the lock is taken up front, not at the first write
                pytest.fail("the body must not run")
        with pytest.raises(StoreError, match="another valor command is writing; try again"):
            second.upsert_company(Company("sec:9", "Nine"))
    second.upsert_company(Company("sec:9", "Nine"))  # free again
    first.close()
    second.close()


def test_readers_are_not_blocked_by_an_open_atomic(tmp_path):
    path = tmp_path / "v.sqlite"
    writer, reader = Store(path), Store(path)
    writer.upsert_company(Company("sec:1", "One", ticker="ONE"))
    with writer.atomic():
        writer.upsert_company(Company("sec:1", "Changed", ticker="ONE"))
        assert reader.company("ONE").name == "One"
    assert reader.company("ONE").name == "Changed"
    writer.close()
    reader.close()


def test_a_sqlite_error_that_is_not_a_lock_is_raised_unchanged(tmp_path):
    store = Store(tmp_path / "v.sqlite")
    store.conn.execute("DROP TABLE company")
    with pytest.raises(sqlite3.OperationalError, match="no such table"):
        store.upsert_company(Company("sec:1", "One"))  # not "another valor command is writing"
    store.close()
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_store.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.store'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/tickers.py`:

```python
"""How a ticker is compared: the one rule the SEC adapter and the store share."""

from __future__ import annotations

import re


def ticker_key(text: str) -> str:
    """The SEC writes share classes with a dash (BRK-B); people write BRK.B, BRK B or BRK/B."""
    return re.sub(r"[.\s/_-]+", "-", text.strip().upper())
```

Fichero `src/valor/store.py`:

```python
"""SQLite store: companies, normalised facts, extension gaps, documents and overrides."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from valor.model import Fact, Flag, Source, Status
from valor.tickers import ticker_key

# The database carries its schema version in ``PRAGMA user_version``. ``MIGRATIONS[i]`` takes a
# database from version i to i + 1; later plans append their tables and columns here, never edit
# an entry that has shipped (``CREATE TABLE IF NOT EXISTS`` alone would silently skip a new column
# on a database created by an earlier plan).
SCHEMA_V1 = """
CREATE TABLE IF NOT EXISTS company (
    company_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    ticker TEXT,
    cik TEXT,
    lei TEXT,
    isin TEXT,
    sector_code TEXT,
    accounting_standard TEXT,
    currency TEXT,
    fetched_on TEXT,
    detail TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS fact (
    company_id TEXT NOT NULL REFERENCES company(company_id),
    line_item TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    period_start TEXT,
    period_end TEXT NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL,
    value TEXT,
    unit TEXT,
    currency TEXT,
    scale INTEGER NOT NULL DEFAULT 1,
    document TEXT,
    concept TEXT,
    page INTEGER,
    label TEXT,
    reason TEXT,
    flags TEXT NOT NULL DEFAULT '[]',
    detail TEXT NOT NULL DEFAULT '{}',
    interim INTEGER NOT NULL DEFAULT 0
);
-- One row per (company, line item, period, source, document). ``source`` is the kind of source
-- (sec_xbrl, pdf...) and ``document`` the filing or file it came from, so two documents of the
-- same kind can each hold their own row, and a 10-Q's quarter and its nine months to date (same
-- end, different start) can both be kept. A restated figure is one row whose detail keeps the
-- original value and document.
CREATE UNIQUE INDEX IF NOT EXISTS fact_key
    ON fact (company_id, line_item, COALESCE(period_start, ''), period_end, source,
             COALESCE(document, ''));
CREATE TABLE IF NOT EXISTS gap (
    company_id TEXT NOT NULL REFERENCES company(company_id),
    concept TEXT NOT NULL,
    period_end TEXT NOT NULL,
    period_start TEXT,
    value TEXT NOT NULL,
    unit TEXT,
    document TEXT NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY (company_id, concept, period_end, document)
);
CREATE TABLE IF NOT EXISTS document (
    url TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES company(company_id),
    kind TEXT NOT NULL,
    accession TEXT,
    filed TEXT,
    raw_path TEXT NOT NULL,
    text_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    fetched_on TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS override (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT NOT NULL REFERENCES company(company_id),
    key_kind TEXT NOT NULL CHECK (key_kind IN ('concept', 'label')),
    key TEXT NOT NULL,
    line_item TEXT NOT NULL,
    sign INTEGER NOT NULL DEFAULT 1 CHECK (sign IN (1, -1)),
    from_period TEXT NOT NULL,
    to_period TEXT NOT NULL,
    reason TEXT NOT NULL,
    semantic INTEGER NOT NULL DEFAULT 0 CHECK (semantic IN (0, 1)),
    created_at TEXT NOT NULL,
    removed_at TEXT
);
-- Keyed by (company, concept, first and last period). A removed override frees its key.
CREATE UNIQUE INDEX IF NOT EXISTS override_key
    ON override (company_id, key, from_period, to_period) WHERE removed_at IS NULL;
"""


MIGRATIONS: list[str] = [SCHEMA_V1]


class StoreError(Exception):
    """The store cannot do what was asked: the database is from a newer valor, a ticker is
    ambiguous, or a transaction was nested."""


class AmbiguousCompany(StoreError):
    """A ticker matches more than one stored company: ``matches`` lists them, none is picked."""

    def __init__(self, message: str, matches: list[Company]):
        super().__init__(message)
        self.matches = matches


@dataclass(frozen=True)
class Document:
    url: str
    company_id: str
    kind: str  # sec_filing | esef_report | pdf | web
    raw_path: str
    text_path: str
    sha256: str
    fetched_on: str
    accession: str | None = None
    filed: str | None = None
    detail: dict[str, Any] | None = None


@dataclass(frozen=True)
class Company:
    company_id: str
    name: str
    ticker: str | None = None
    cik: str | None = None
    lei: str | None = None
    isin: str | None = None
    sector_code: str | None = None
    accounting_standard: str | None = None
    currency: str | None = None
    fetched_on: str | None = None
    detail: dict[str, Any] | None = None


BUSY_TIMEOUT = 5.0  # seconds a writer waits for another one before giving up


@contextmanager
def _writing() -> Iterator[None]:
    """Turn sqlite's bare "database is locked" into a sentence the user can act on."""
    try:
        yield
    except sqlite3.OperationalError as exc:
        if "locked" in str(exc):
            raise StoreError("another valor command is writing; try again in a moment") from exc
        raise


class Store:
    def __init__(self, path: Path | str):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, timeout=BUSY_TIMEOUT)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._in_transaction = False
        self._atomic = False
        self.committed = False
        try:
            self._migrate()
        except BaseException:
            if self.conn.in_transaction:
                self.conn.rollback()
            self.conn.close()
            raise

    def _migrate(self) -> None:
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise StoreError(
                f"{self.path} has schema version {version} but this valor only knows "
                f"{len(MIGRATIONS)}: it was written by a newer valor; upgrade the program, do "
                "not point an old one at that file")
        for number in range(version, len(MIGRATIONS)):
            self.conn.executescript(
                f"BEGIN;\n{MIGRATIONS[number]}\nPRAGMA user_version = {number + 1};\nCOMMIT;")

    @property
    def schema_version(self) -> int:
        return self.conn.execute("PRAGMA user_version").fetchone()[0]

    def close(self) -> None:
        self.conn.close()

    @contextmanager
    def atomic(self) -> Iterator[sqlite3.Connection]:
        """Several store calls as one: inside it every ``transaction()`` joins this one, which
        commits on exit and rolls everything back if anything raises."""
        if self._in_transaction or self._atomic:
            raise StoreError("nested transaction: atomic() cannot be entered inside another")
        self._atomic = True
        self.committed = False
        try:
            with _writing():
                self.conn.execute("BEGIN IMMEDIATE")  # the write lock now, not at the first write
                with self.conn:
                    yield self.conn
            self.committed = True
        finally:
            self._atomic = False

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        if self._atomic:  # joins the enclosing atomic(): it commits or rolls back for all
            yield self.conn
            return
        if self._in_transaction:
            raise StoreError("nested transaction: transaction() cannot be entered twice")
        self._in_transaction = True
        try:
            with _writing(), self.conn:
                yield self.conn
        finally:
            self._in_transaction = False

    # ---- companies -------------------------------------------------------------------------

    def upsert_company(self, c: Company) -> None:
        cik = c.cik.zfill(10) if c.cik and c.cik.isdigit() else c.cik
        with self.transaction() as db:
            db.execute(
                """INSERT INTO company (company_id, name, ticker, cik, lei, isin, sector_code,
                       accounting_standard, currency, fetched_on, detail)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(company_id) DO UPDATE SET name=excluded.name,
                       ticker=excluded.ticker, cik=excluded.cik, lei=excluded.lei,
                       isin=excluded.isin, sector_code=excluded.sector_code,
                       accounting_standard=excluded.accounting_standard,
                       currency=excluded.currency, fetched_on=excluded.fetched_on,
                       detail=excluded.detail""",
                (c.company_id, c.name, c.ticker, cik, c.lei, c.isin, c.sector_code,
                 c.accounting_standard, c.currency, c.fetched_on, json.dumps(c.detail or {})),
            )

    def company(self, ref: str) -> Company | None:
        """Look a company up by company_id, CIK (stored padded to 10 digits; either spelling finds
        it) or ticker. A ticker is compared the
        way the SEC adapter compares it (``BRK.B``, ``brk b`` and ``BRK-B`` are one), against every
        ticker the company has, so a name that fetched a company also finds it afterwards."""
        cik = ref.zfill(10) if ref.isdigit() else ref
        row = self.conn.execute("SELECT * FROM company WHERE company_id = ? OR cik = ?",
                                (ref, cik)).fetchone()
        if row is not None:
            return _company(row)
        wanted = ticker_key(ref)
        matches = []
        for candidate in self.companies():
            tickers = [candidate.ticker, *((candidate.detail or {}).get("tickers") or [])]
            if wanted in {ticker_key(t) for t in tickers if t}:
                matches.append(candidate)
        if len(matches) > 1:
            ids = ", ".join(m.company_id for m in matches)
            raise AmbiguousCompany(
                f"ticker {ref!r} is ambiguous: it matches {ids}; use a company id", matches)
        return matches[0] if matches else None

    def companies(self) -> list[Company]:
        rows = self.conn.execute("SELECT * FROM company ORDER BY name").fetchall()
        return [_company(r) for r in rows]

    # ---- facts -----------------------------------------------------------------------------

    def replace_facts(self, company_id: str, source: Source, facts: Iterable[Fact]) -> int:
        """Replace every fact of one company and source (a fetch is idempotent)."""
        facts = list(facts)
        for f in facts:
            if f.source != source:
                raise ValueError(f"fact source {f.source!s} differs from replaced source {source!s}")
        rows = [_fact_row(f) for f in facts]
        with self.transaction() as db:
            db.execute("DELETE FROM fact WHERE company_id = ? AND source = ?",
                       (company_id, str(source)))
            db.executemany(
                """INSERT INTO fact (company_id, line_item, fiscal_year, period_start, period_end,
                       source, status, value, unit, currency, scale, document, concept, page,
                       label, reason, flags, detail, interim)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                rows,
            )
        return len(rows)

    def facts(self, company_id: str, *, source: Source | None = None,
              interim: bool = False) -> list[Fact]:
        """The annual figures; ``interim=True`` asks for the quarterly ones instead, never both:
        an interim figure must not slip into a 10-year series by accident."""
        sql = "SELECT * FROM fact WHERE company_id = ? AND interim = ?"
        args: list[Any] = [company_id, int(interim)]
        if source is not None:
            sql += " AND source = ?"
            args.append(str(source))
        sql += " ORDER BY line_item, fiscal_year, period_end, period_start"
        return [_fact(r) for r in self.conn.execute(sql, args).fetchall()]

    # ---- documents -------------------------------------------------------------------------

    def upsert_document(self, d: Document) -> None:
        with self.transaction() as db:
            db.execute(
                """INSERT OR REPLACE INTO document (url, company_id, kind, accession, filed,
                       raw_path, text_path, sha256, fetched_on, detail)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (d.url, d.company_id, d.kind, d.accession, d.filed, d.raw_path, d.text_path,
                 d.sha256, d.fetched_on, json.dumps(d.detail or {})),
            )

    def documents(self, company_id: str, *, kind: str | None = None) -> list[Document]:
        sql, args = "SELECT * FROM document WHERE company_id = ?", [company_id]
        if kind:
            sql += " AND kind = ?"
            args.append(kind)
        rows = self.conn.execute(sql + " ORDER BY filed, url", args).fetchall()
        return [Document(**{**dict(r), "detail": json.loads(r["detail"])}) for r in rows]

    # ---- extension gaps --------------------------------------------------------------------

    def replace_gaps(self, company_id: str, gaps: Iterable[dict[str, Any]]) -> int:
        rows = [(company_id, g["concept"], g["period_end"], g.get("period_start"),
                 format(Decimal(g["value"]), "f"), g.get("unit"), g["document"], g["reason"]) for g in gaps]
        with self.transaction() as db:
            db.execute("DELETE FROM gap WHERE company_id = ?", (company_id,))
            db.executemany(
                """INSERT OR REPLACE INTO gap (company_id, concept, period_end, period_start,
                       value, unit, document, reason) VALUES (?,?,?,?,?,?,?,?)""",
                rows,
            )
        return len(rows)

    def gaps(self, company_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM gap WHERE company_id = ? ORDER BY concept, period_end", (company_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def _company(row: sqlite3.Row) -> Company:
    d = dict(row)
    d["detail"] = json.loads(d["detail"])
    return Company(**d)


def _fact_row(f: Fact) -> tuple[Any, ...]:
    return (
        f.company_id, f.line_item, f.fiscal_year, f.period_start, f.period_end, str(f.source),
        str(f.status), None if f.value is None else format(f.value, "f"), f.unit, f.currency, f.scale,
        f.document, f.concept, f.page, f.label, f.reason,
        json.dumps([str(x) for x in f.flags]), json.dumps(f.detail, default=str, sort_keys=True),
        int(Flag.INTERIM in f.flags),
    )


def _fact(row: sqlite3.Row) -> Fact:
    return Fact(
        company_id=row["company_id"], line_item=row["line_item"], fiscal_year=row["fiscal_year"],
        period_start=row["period_start"], period_end=row["period_end"],
        source=Source(row["source"]), status=Status(row["status"]),
        value=None if row["value"] is None else Decimal(row["value"]), unit=row["unit"],
        currency=row["currency"], scale=row["scale"], document=row["document"],
        concept=row["concept"], page=row["page"], label=row["label"], reason=row["reason"],
        flags=tuple(Flag(x) for x in json.loads(row["flags"])), detail=json.loads(row["detail"]),
    )
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_store.py -q
.venv/bin/ruff check .
```

Esperado: `30 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/tickers.py src/valor/store.py tests/test_store.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: SQLite store and ticker comparison"
```

### Task 8: Configuración local y descarga con caché

Aquí vive la regla de los datos congelados: una caché pre-rellenada leída con `offline=True` nunca toca la red y sirve incluso entradas viejas. Fuera de `offline`, una entrada caduca a los 7 días salvo que se pida `max_age_days=None` (los informes presentados son inmutables). **Review Focus 4**: una entrada truncada da un `FetchError` claro, y un 403/429 nombra `VALOR_SEC_USER_AGENT` y no se guarda. (Que el contenido de `submissions` o de `companyfacts` llegue truncado o con otra forma lo trata la Task 10, con el mismo tipo de error, y lo ejercita de punta a punta la Task 17.)

**Files:**
- Create: `src/valor/config.py`, `src/valor/http.py`, `src/valor/redact.py`
- Test: `tests/test_config.py`, `tests/test_http.py`

**Interfaces:**
- Consumes: nada.
- Produces: `Config(data_dir, sec_user_agent, offline)` con `cache_dir`, `db_path`, `docs_dir`; `load_config(env=None, config_file=None)`; `require_user_agent(config) -> str` (exige una arroba); `ConfigError`. `CachedFetcher(cache_dir, *, user_agent, offline, min_interval, transport, today, sleep, monotonic)` con `get(url, *, max_age_days=7) -> Fetched(url, body, fetched_on, from_cache)` y `get_json`; `seed_cache(cache_dir, url, body, fetched_on)`; `cache_key(url)`; `FetchError`, `OfflineMiss(FetchError)` y `SourceRefused(FetchError)` (el 403 y el 429: quien pagina debe parar).

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_config.py`:

```python
import os
from pathlib import Path

import pytest

from valor.config import ConfigError, default_config_file, load_config, require_user_agent


def test_environment_wins_over_file(tmp_path):
    f = tmp_path / "config.toml"
    f.write_text('sec_user_agent = "File Name file@example.com"\ndata_dir = "~/x"\n')
    cfg = load_config({"VALOR_SEC_USER_AGENT": "Env Name env@example.com"}, f)
    assert cfg.sec_user_agent == "Env Name env@example.com"
    assert cfg.cache_dir.name == "cache" and cfg.db_path.name == "valor.sqlite"


def test_defaults_without_file_or_env(tmp_path):
    cfg = load_config({}, tmp_path / "missing.toml")
    assert cfg.sec_user_agent is None and cfg.offline is False
    assert str(cfg.data_dir).endswith(".local/share/valor")


def test_offline_flag_from_env(tmp_path):
    assert load_config({"VALOR_OFFLINE": "1"}, tmp_path / "x.toml").offline is True


def test_user_agent_must_carry_a_contact(tmp_path):
    with pytest.raises(ConfigError, match="contact address"):
        require_user_agent(load_config({}, tmp_path / "x.toml"))
    with pytest.raises(ConfigError):
        require_user_agent(load_config({"VALOR_SEC_USER_AGENT": "no-contact"}, tmp_path / "x"))
    ok = load_config({"VALOR_SEC_USER_AGENT": "Jane jane@example.com"}, tmp_path / "x")
    assert require_user_agent(ok) == "Jane jane@example.com"


@pytest.mark.parametrize("raw,expected", [
    ("1", True), ("true", True), ("YES", True), ("On", True),
    ("0", False), ("false", False), ("No", False), ("OFF", False),
])
def test_offline_env_accepts_an_explicit_set(tmp_path, raw, expected):
    assert load_config({"VALOR_OFFLINE": raw}, tmp_path / "x.toml").offline is expected


@pytest.mark.parametrize("raw", ["", "maybe", "2"])
def test_offline_env_rejects_anything_else(tmp_path, raw):
    with pytest.raises(ConfigError, match="VALOR_OFFLINE"):
        load_config({"VALOR_OFFLINE": raw}, tmp_path / "x.toml")


def test_offline_in_file_must_be_a_real_boolean(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('offline = "false"\n')
    with pytest.raises(ConfigError, match="offline"):
        load_config({}, f)
    f.write_text("offline = true\n")
    assert load_config({}, f).offline is True


def test_malformed_toml_is_a_config_error(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text("sec_user_agent = \n")
    with pytest.raises(ConfigError, match="c.toml"):
        load_config({}, f)


@pytest.mark.parametrize("ua", ["José jose@example.com", "@", "Jane @", "Jane jane@"])
def test_user_agent_must_be_ascii_with_a_real_address(tmp_path, ua):
    with pytest.raises(ConfigError):
        require_user_agent(load_config({"VALOR_SEC_USER_AGENT": ua}, tmp_path / "x"))


def test_default_lookup_never_reaches_the_real_home():
    pwd = pytest.importorskip("pwd")
    real_home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    real_config = real_home / ".config" / "valor" / "config.toml"
    assert default_config_file() != real_config
    cfg = load_config({})
    assert cfg.sec_user_agent is None
    assert cfg.data_dir != real_home / ".local" / "share" / "valor"


@pytest.mark.parametrize("ua", ["Quux quux@corp.example\r\n", "  Quux quux@corp.example\n",
                                "\tQuux quux@corp.example "])
def test_surrounding_whitespace_of_the_user_agent_is_stripped(tmp_path, ua):
    cfg = load_config({"VALOR_SEC_USER_AGENT": ua}, tmp_path / "x")
    assert require_user_agent(cfg) == "Quux quux@corp.example"


@pytest.mark.parametrize("ua", ["Quux\x00 quux@corp.example", "Ja\tne quux@corp.example",
                                "Quux\r\nX-Evil: 1 quux@corp.example", "Quux\x7f quux@corp.example",
                                "Quux\x1f quux@corp.example"])
def test_a_control_character_inside_the_user_agent_is_rejected_without_echoing_it(tmp_path, ua):
    with pytest.raises(ConfigError) as caught:
        require_user_agent(load_config({"VALOR_SEC_USER_AGENT": ua}, tmp_path / "x"))
    assert "quux@corp.example" not in str(caught.value) and "Quux" not in str(caught.value)


def test_the_user_agent_comes_from_the_file_alone_or_from_the_environment_alone(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('sec_user_agent = "FromFile file@corp.example"\n')
    assert require_user_agent(load_config({}, f)) == "FromFile file@corp.example"
    assert load_config({"VALOR_SEC_USER_AGENT": "FromEnv env@corp.example"},
                       tmp_path / "none.toml").sec_user_agent == "FromEnv env@corp.example"
    both = load_config({"VALOR_SEC_USER_AGENT": "FromEnv env@corp.example"}, f)
    assert both.sec_user_agent == "FromEnv env@corp.example"  # the environment wins


def test_the_user_agent_hint_is_neutral_and_survives_redaction():
    from valor.redact import redact
    with pytest.raises(ConfigError) as caught:
        require_user_agent(load_config({}, Path("/nonexistent/c.toml")))
    text = str(caught.value)
    assert " her " not in text and '"Jane Doe"' in text
    assert redact(text, [None]) == text
```

Fichero `tests/test_http.py`:

```python
from datetime import date, timedelta

import pytest

from valor.http import CachedFetcher, FetchError, OfflineMiss, SourceRefused, seed_cache


class FakeNet:
    def __init__(self, status=200, body=b'{"a": 1}'):
        self.calls = []
        self.status, self.body = status, body

    def __call__(self, url, headers):
        self.calls.append((url, headers))
        return self.status, self.body


def make(tmp_path, net, today, **kw):
    return CachedFetcher(tmp_path, user_agent="Jane jane@example.com", transport=net,
                         today=lambda: today, sleep=lambda s: None, **kw)


def test_download_then_cache_hit(tmp_path):
    net, day = FakeNet(), date(2026, 10, 21)
    f = make(tmp_path, net, day)
    first = f.get("https://x/a")
    second = f.get("https://x/a")
    assert (first.from_cache, second.from_cache) == (False, True)
    assert len(net.calls) == 1
    assert net.calls[0][1]["User-Agent"] == "Jane jane@example.com"
    assert f.get_json("https://x/a") == {"a": 1}


def test_stale_entry_is_refreshed_after_seven_days(tmp_path):
    net = FakeNet()
    make(tmp_path, net, date(2026, 10, 1)).get("https://x/a")
    later = make(tmp_path, net, date(2026, 10, 9))  # 8 days
    assert later.get("https://x/a").from_cache is False
    assert len(net.calls) == 2


def test_entry_exactly_seven_days_old_is_still_fresh(tmp_path):
    net = FakeNet()
    make(tmp_path, net, date(2026, 10, 1)).get("https://x/a")
    same = make(tmp_path, net, date(2026, 10, 1) + timedelta(days=7))
    assert same.get("https://x/a").from_cache is True


def test_immutable_entries_never_go_stale(tmp_path):
    net = FakeNet()
    make(tmp_path, net, date(2020, 1, 1)).get("https://x/doc", max_age_days=None)
    assert make(tmp_path, net, date(2026, 1, 1)).get("https://x/doc", max_age_days=None).from_cache


def test_offline_never_touches_the_network_and_serves_stale(tmp_path):
    net = FakeNet()
    seed_cache(tmp_path, "https://x/a", b"{}", "2020-01-01")
    f = make(tmp_path, net, date(2026, 10, 21), offline=True)
    assert f.get("https://x/a").from_cache is True  # stale but offline: frozen fixture
    with pytest.raises(OfflineMiss):
        f.get("https://x/missing")
    assert net.calls == []


def test_http_error_is_not_cached_and_raises(tmp_path):
    net = FakeNet(status=503)
    f = make(tmp_path, net, date(2026, 10, 21))
    with pytest.raises(FetchError, match="HTTP 503"):
        f.get("https://x/a")
    net.status = 200
    assert f.get("https://x/a").from_cache is False


def test_rate_limit_spaces_network_calls(tmp_path):
    sleeps, clock = [], [0.0]
    f = CachedFetcher(tmp_path, transport=FakeNet(), today=lambda: date(2026, 10, 21),
                      sleep=sleeps.append, monotonic=lambda: clock[0], min_interval=0.1)
    f.get("https://x/1")
    clock[0] = 0.03
    f.get("https://x/2")
    assert sleeps == [pytest.approx(0.07)]


def test_an_offline_miss_is_a_fetch_error(tmp_path):
    f = make(tmp_path, FakeNet(), date(2026, 10, 21), offline=True)
    with pytest.raises(FetchError):
        f.get("https://x/missing")


def test_a_truncated_cache_entry_is_a_clear_fetch_error_not_a_traceback(tmp_path):
    f = make(tmp_path, FakeNet(body=b'{"a": '), date(2026, 10, 21))
    with pytest.raises(FetchError, match="not valid JSON"):
        f.get_json("https://x/a")


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_points_at_the_user_agent_and_is_not_cached(tmp_path, status):
    net = FakeNet(status=status)
    f = make(tmp_path, net, date(2026, 10, 21))
    with pytest.raises(FetchError, match="VALOR_SEC_USER_AGENT"):
        f.get("https://x/a")
    with pytest.raises(FetchError):
        f.get("https://x/a")
    assert len(net.calls) == 2  # nothing cached, nothing hidden


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_is_a_source_refused_which_is_still_a_fetch_error(tmp_path, status):
    f = make(tmp_path, FakeNet(status=status), date(2026, 10, 21))
    with pytest.raises(SourceRefused, match=f"HTTP {status}") as info:
        f.get("https://x/a")
    assert isinstance(info.value, FetchError)


def test_other_http_errors_are_not_a_refusal(tmp_path):
    f = make(tmp_path, FakeNet(status=500), date(2026, 10, 21))
    with pytest.raises(FetchError) as info:
        f.get("https://x/a")
    assert not isinstance(info.value, SourceRefused)


def test_default_min_interval_is_the_sec_courtesy_gap(tmp_path):
    sleeps, clock = [], [0.0]
    f = CachedFetcher(tmp_path, transport=FakeNet(), today=lambda: date(2026, 10, 21),
                      sleep=sleeps.append, monotonic=lambda: clock[0])
    f.get("https://x/1")
    f.get("https://x/2")
    assert sleeps == [pytest.approx(0.11)]


def test_unreadable_meta_is_a_miss_online_and_heals(tmp_path):
    net = FakeNet()
    f = make(tmp_path, net, date(2026, 10, 21))
    f.get("https://x/a")
    (meta,) = tmp_path.glob("*.meta.json")
    meta.write_text('{"fetched_on": ')
    assert f.get("https://x/a").from_cache is False
    assert f.get("https://x/a").from_cache is True
    assert len(net.calls) == 2


@pytest.mark.parametrize("junk", ['{"fetched_on": ', "", '{"fetched_on": "not-a-date"}'])
def test_unreadable_meta_offline_is_a_fetch_error_naming_the_path(tmp_path, junk):
    seed_cache(tmp_path, "https://x/a", b"{}", "2020-01-01")
    (meta,) = tmp_path.glob("*.meta.json")
    meta.write_text(junk)
    f = make(tmp_path, FakeNet(), date(2026, 10, 21), offline=True)
    with pytest.raises(OfflineMiss, match=meta.name):
        f.get("https://x/a")


def test_writes_leave_no_temp_files(tmp_path):
    make(tmp_path, FakeNet(), date(2026, 10, 21)).get("https://x/a")
    assert sorted(p.suffix for p in tmp_path.iterdir()) == [".body", ".json"]


def test_an_empty_body_is_rejected_and_not_cached(tmp_path):
    net = FakeNet(body=b"")
    f = make(tmp_path, net, date(2026, 10, 21))
    with pytest.raises(FetchError, match="empty"):
        f.get("https://x/a")
    assert list(tmp_path.iterdir()) == []


def test_unparseable_json_evicts_the_entry_and_names_it(tmp_path):
    net = FakeNet(body=b'{"a": ')
    f = make(tmp_path, net, date(2026, 10, 21))
    with pytest.raises(FetchError, match=r"\.body"):
        f.get_json("https://x/a")
    assert list(tmp_path.iterdir()) == []
    net.body = b'{"a": 1}'
    assert f.get_json("https://x/a") == {"a": 1}


def test_offline_json_failure_keeps_the_frozen_entry(tmp_path):
    seed_cache(tmp_path, "https://x/a", b'{"a": ', "2020-01-01")
    f = make(tmp_path, FakeNet(), date(2026, 10, 21), offline=True)
    with pytest.raises(FetchError, match=r"\.body"):
        f.get_json("https://x/a")
    assert len(list(tmp_path.iterdir())) == 2


def test_eviction_failure_does_not_mask_the_fetch_error(tmp_path, monkeypatch):
    f = make(tmp_path, FakeNet(body=b'{"a": '), date(2026, 10, 21))

    def deny(self, missing_ok=False):
        raise PermissionError("read-only cache")

    monkeypatch.setattr("pathlib.Path.unlink", deny)
    with pytest.raises(FetchError, match=r"\.body") as err:
        f.get_json("https://x/a")
    assert "could not be removed" in str(err.value)
    assert "PermissionError" in str(err.value) and "by hand" in str(err.value)
    assert "evicted" not in str(err.value)


def test_successful_eviction_says_so(tmp_path):
    f = make(tmp_path, FakeNet(body=b'{"a": '), date(2026, 10, 21))
    with pytest.raises(FetchError, match="evicted"):
        f.get_json("https://x/a")


def _fail_nth_replace(monkeypatch, nth):
    import os
    real, count = os.replace, [0]

    def replace(src, dst):
        count[0] += 1
        if count[0] == nth:
            raise OSError("disk full")
        real(src, dst)

    monkeypatch.setattr("valor.http.os.replace", replace)


def test_a_failed_meta_write_leaves_no_readable_entry(tmp_path, monkeypatch):
    net = FakeNet()
    f = make(tmp_path, net, date(2026, 10, 21))
    _fail_nth_replace(monkeypatch, 2)  # body lands, meta does not
    with pytest.raises(OSError):
        f.get("https://x/a")
    monkeypatch.undo()
    with pytest.raises(OfflineMiss):
        make(tmp_path, net, date(2026, 10, 21), offline=True).get("https://x/a")
    assert f.get("https://x/a").from_cache is False


def test_the_meta_is_written_last_so_a_failure_keeps_the_old_date(tmp_path, monkeypatch):
    net = FakeNet(body=b'{"v": 1}')
    seed_cache(tmp_path, "https://x/a", b'{"v": 0}', "2020-01-01")
    f = make(tmp_path, net, date(2026, 10, 21))
    _fail_nth_replace(monkeypatch, 2)
    with pytest.raises(OSError):
        f.get("https://x/a")
    monkeypatch.undo()
    got = make(tmp_path, net, date(2026, 10, 21), offline=True).get("https://x/a")
    assert got.fetched_on == date(2020, 1, 1)  # never a new date over an old body


def test_a_transport_error_never_carries_the_user_agent_out_of_the_fetcher(tmp_path):
    ua = "Jane jane@example.com"

    def leaky(url, headers):
        raise FetchError(f"{url}: Illegal header value {headers['User-Agent']!r}")

    f = CachedFetcher(tmp_path, user_agent=ua, transport=leaky, sleep=lambda s: None)
    with pytest.raises(FetchError) as caught:
        f.get("https://x/a")
    assert "jane" not in str(caught.value).lower() and "<redacted>" in str(caught.value)
    assert str(caught.value).startswith("https://x/a: Illegal header value")


def test_the_real_transport_strips_the_user_agent_from_httpx_errors(monkeypatch):
    import httpx

    from valor.http import _httpx_transport

    def bad(url, headers, **kw):
        raise httpx.LocalProtocolError(f"Illegal header value {headers['User-Agent']!r}")

    monkeypatch.setattr(httpx, "get", bad)
    with pytest.raises(FetchError) as caught:
        _httpx_transport("https://x/a", {"User-Agent": "Jane jane@example.com"})
    assert "jane" not in str(caught.value).lower()


def test_a_refusal_raised_by_the_transport_stays_a_source_refused(tmp_path):
    def refusing(url, headers):
        raise SourceRefused(f"{url}: refused for {headers['User-Agent']}")

    f = make(tmp_path, refusing, date(2026, 10, 21))
    with pytest.raises(SourceRefused) as info:  # the pipeline stops on the class, not the text
        f.get("https://x/a")
    assert "jane@example.com" not in str(info.value) and "<redacted>" in str(info.value)
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_config.py tests/test_http.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.config'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/config.py`:

```python
"""Local configuration. Secrets and contact data live outside the repo, never in it."""

from __future__ import annotations

import os
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


class ConfigError(Exception):
    """A required local setting is missing or invalid."""


@dataclass(frozen=True)
class Config:
    data_dir: Path
    sec_user_agent: str | None = None
    offline: bool = False

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "valor.sqlite"

    @property
    def docs_dir(self) -> Path:
        return self.data_dir / "documents"


def default_config_file() -> Path:
    return Path.home() / ".config" / "valor" / "config.toml"


def load_config(env: Mapping[str, str] | None = None, config_file: Path | None = None) -> Config:
    """Environment wins over the config file. Keys: sec_user_agent, data_dir, offline."""
    env = os.environ if env is None else env
    file_values: dict[str, object] = {}
    path = config_file if config_file is not None else default_config_file()
    if path.is_file():
        try:
            file_values = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"{path}: not valid TOML ({exc})") from exc

    data_dir = env.get("VALOR_DATA_DIR") or file_values.get("data_dir")
    user_agent = env.get("VALOR_SEC_USER_AGENT") or file_values.get("sec_user_agent")
    offline = _parse_offline(env.get("VALOR_OFFLINE"), file_values.get("offline"))
    return Config(
        data_dir=Path(str(data_dir)).expanduser() if data_dir
        else Path.home() / ".local" / "share" / "valor",
        sec_user_agent=str(user_agent) if user_agent else None,
        offline=offline,
    )


_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


def _parse_offline(env_value: str | None, file_value: object) -> bool:
    if env_value is not None:
        word = env_value.strip().lower()
        if word in _TRUE:
            return True
        if word in _FALSE:
            return False
        raise ConfigError(f"VALOR_OFFLINE={env_value!r}: use one of 1/true/yes/on or 0/false/no/off")
    if file_value is None:
        return False
    if not isinstance(file_value, bool):
        raise ConfigError("offline in the config file must be a TOML boolean (true or false)")
    return file_value


def require_user_agent(config: Config) -> str:
    """The SEC requires a descriptive User-Agent with a contact address."""
    ua = (config.sec_user_agent or "").strip()  # a trailing newline or CRLF from a file
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in ua):
        raise ConfigError(
            "the SEC User-Agent contains a control character (a tab, a line break...); it is not "
            "shown here. Set VALOR_SEC_USER_AGENT on one clean line.")
    if not ua or not ua.isascii() or not re.search(r"[^@\s]+@[^@\s]+", ua):
        raise ConfigError(
            "SEC needs a descriptive User-Agent with an ASCII contact address. Set "
            "VALOR_SEC_USER_AGENT (or sec_user_agent in ~/.config/valor/config.toml), "
            'as your name and your e-mail address on one line, e.g. "Jane Doe" followed by the '
            "address. It is never stored in the repo."
        )
    return ua
```

Fichero `src/valor/redact.py` (el texto de cualquier error pasa por aquí antes de guardarse o imprimirse; lo usan `http.py` y, en la Task 17, `pipeline.py` y `cli.py`):

```python
"""Keep the SEC User-Agent (it holds a contact address) out of every line the program prints,
stores or raises."""

from __future__ import annotations

import re
from collections.abc import Sequence

REDACTED = "<redacted>"
_EMAIL = re.compile(r"[\w.+%-]+@[\w-]+(?:\.[\w-]+)+")
_MIN_SECRET = 8  # shorter strings without an "@" would mangle ordinary words ("a", "valor")


def redact(text: str, secrets: Sequence[str | None]) -> str:
    """Hide the configured secrets in the spellings a library error may use, and anything that
    looks like an e-mail. A secret is only replaced when it could be a User-Agent that
    ``require_user_agent`` accepts (an "@", or 8+ characters)."""
    wanted = {s.strip() for s in secrets if s and s.strip()}
    for secret in sorted((s for s in wanted if "@" in s or len(s) >= _MIN_SECRET),
                         key=len, reverse=True):
        for form in (secret, repr(secret)[1:-1], secret.encode("unicode_escape").decode()):
            text = text.replace(form, REDACTED)
    return _EMAIL.sub(REDACTED, text)
```

Fichero `src/valor/http.py`:

```python
"""Disk-cached HTTP fetcher. Frozen fixtures are simply a pre-filled cache read offline."""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import httpx

from valor.redact import redact

Transport = Callable[[str, dict[str, str]], tuple[int, bytes]]


class FetchError(Exception):
    """The source answered with an error or could not be reached."""


class SourceRefused(FetchError):
    """The source refused the request (HTTP 403/429): callers must stop, not hammer on."""


class OfflineMiss(FetchError):
    """Offline mode and the URL is not in the cache."""


@dataclass(frozen=True)
class Fetched:
    url: str
    body: bytes
    fetched_on: date
    from_cache: bool


def cache_key(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:40]


def _httpx_transport(url: str, headers: dict[str, str]) -> tuple[int, bytes]:
    try:
        r = httpx.get(url, headers=headers, timeout=60.0, follow_redirects=True)
    except httpx.HTTPError as exc:
        raise FetchError(redact(f"{url}: {exc}", [headers.get("User-Agent")])) from exc
    return r.status_code, r.content


class CachedFetcher:
    """GET with an on-disk cache that remembers the fetch date.

    ``max_age_days=None`` means the entry never goes stale (immutable filings).
    Offline mode never touches the network: a miss raises ``OfflineMiss``.
    """

    def __init__(
        self,
        cache_dir: Path,
        *,
        user_agent: str | None = None,
        offline: bool = False,
        min_interval: float = 0.11,  # SEC allows 10 requests per second
        transport: Transport = _httpx_transport,
        today: Callable[[], date] = date.today,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ):
        self.cache_dir = Path(cache_dir)
        self.user_agent = user_agent
        self.offline = offline
        self.min_interval = min_interval
        self._transport = transport
        self._today = today
        self._sleep = sleep
        self._monotonic = monotonic
        self._last_call: float | None = None

    def _paths(self, url: str) -> tuple[Path, Path]:
        key = cache_key(url)
        return self.cache_dir / f"{key}.body", self.cache_dir / f"{key}.meta.json"

    def _read_entry(self, body_path: Path, meta_path: Path) -> date | None:
        """The entry's fetch date, or None if there is no usable entry."""
        try:
            fetched_on = date.fromisoformat(json.loads(meta_path.read_text())["fetched_on"])
            if not body_path.is_file():
                return None
        except (OSError, ValueError, KeyError, TypeError):
            return None
        return fetched_on

    def get(self, url: str, *, max_age_days: int | None = 7) -> Fetched:
        body_path, meta_path = self._paths(url)
        fetched_on = self._read_entry(body_path, meta_path)
        if fetched_on is not None:
            fresh = max_age_days is None or (self._today() - fetched_on).days <= max_age_days
            if self.offline or fresh:
                return Fetched(url, body_path.read_bytes(), fetched_on, True)
        if self.offline:
            if meta_path.exists() or body_path.exists():
                raise OfflineMiss(f"{url}: unreadable cache entry {meta_path}; delete it")
            raise OfflineMiss(url)
        return self._download(url, body_path, meta_path)

    def get_json(self, url: str, *, max_age_days: int | None = 7) -> object:
        got = self.get(url, max_age_days=max_age_days)
        try:
            return json.loads(got.body)
        except ValueError as exc:  # truncated download, or an HTML page where JSON was expected
            body_path, meta_path = self._paths(url)
            if self.offline:  # a frozen fixture is never destroyed
                action = "left in place (offline)"
            else:
                try:
                    for path in (meta_path, body_path):
                        path.unlink(missing_ok=True)
                    action = "evicted"
                except OSError as rm_exc:
                    action = (f"could not be removed ({type(rm_exc).__name__}: {rm_exc}); "
                              "delete it by hand")
            raise FetchError(f"{url}: the body is not valid JSON ({exc}); cache entry "
                             f"{body_path} {action} (fetched {got.fetched_on})") from exc

    def _download(self, url: str, body_path: Path, meta_path: Path) -> Fetched:
        headers = {"Accept-Encoding": "gzip, deflate"}
        if self.user_agent:
            headers["User-Agent"] = self.user_agent
        if self._last_call is not None:
            wait = self.min_interval - (self._monotonic() - self._last_call)
            if wait > 0:
                self._sleep(wait)
        self._last_call = self._monotonic()
        try:
            status, body = self._transport(url, headers)
        except FetchError as exc:  # a library may echo the header it refused: never the contact
            raise type(exc)(redact(str(exc), [self.user_agent])) from exc  # the class stays
        if status in (403, 429):
            raise SourceRefused(f"{url}: HTTP {status}; the source refused the request (check "
                                "VALOR_SEC_USER_AGENT, and do not retry in a loop)")
        if status != 200:
            raise FetchError(f"{url}: HTTP {status}")
        if not body:
            raise FetchError(f"{url}: HTTP 200 with an empty body; not cached")
        fetched_on = self._today()
        _write_entry(self.cache_dir, url, body, fetched_on.isoformat())
        return Fetched(url, body, fetched_on, False)


def _atomic_write(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _write_entry(cache_dir: Path, url: str, body: bytes, fetched_on: str) -> None:
    """Body first, meta last: an entry only exists once its meta is in place."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = cache_key(url)
    _atomic_write(cache_dir / f"{key}.body", body)
    _atomic_write(cache_dir / f"{key}.meta.json",
                  json.dumps({"url": url, "fetched_on": fetched_on}).encode("utf-8"))


def seed_cache(cache_dir: Path, url: str, body: bytes, fetched_on: str) -> None:
    """Write one entry of a frozen cache (used to build fixtures)."""
    _write_entry(cache_dir, url, body, fetched_on)
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_config.py tests/test_http.py -q
.venv/bin/ruff check .
```

Esperado: `62 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/config.py src/valor/http.py tests/test_config.py tests/test_http.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: local config and cached fetcher"
```

### Task 9: Plan de cuentas y mapeo US GAAP

El plan de cuentas es dato, no código: un fichero TOML versionado, con 84 líneas (decisión 1). **Los candidatos de una línea están ordenados** (decisión 16, que sigue la spec, «Candidate order»): gana el concepto de mayor rango que el emisor etiqueta; un concepto de rango menor con otro valor es otra medida (el `Revenues` de Walmart incluye las cuotas de socios; `RevenueFromContract…ExcludingAssessedTax`, no) y **no es un conflicto**, se lista en `detail.shadowed` y en `valor gaps`. Solo los sinónimos verdaderos (`tied = true`: los dos nombres de un pasivo por arrendamiento financiero) con valores distintos son un `conflict`. `unless_tagged` ya no ordena: es una **condición** sobre un candidato (`NetIncomeLoss` no es el beneficio neto si el emisor etiqueta minoritarios), y el cargador rechaza una condición que nombre a un candidato de la misma línea (eso es un rango). Esas reglas salieron de mirar datos reales de la SEC (Apple, Coca-Cola y, en una ejecución sin congelar, Walmart: decisión 24), no de la imaginación. `net_profit` es `ProfitLoss` y, solo si el emisor no etiqueta minoritarios, `NetIncomeLoss`; `net_profit_attrib` es `NetIncomeLoss`. `sign = -1` marca los pagos del flujo de caja, que se etiquetan en positivo y se guardan en negativo. Los arrendamientos son los financieros (decisión 18). **`temporary_equity`** (patrimonio temporal o «mezzanine»: participaciones minoritarias rescatables, preferentes rescatables) es una línea del balance que la identidad contable necesita (decisión 22). El efectivo restringido, los fondos de clientes y sus obligaciones son líneas propias, nunca `liquid` y sin ningún concepto compartido con `cash` (decisión 20). Las líneas sin candidato (`amort_other`, `other_finance_costs`, `client_funds_obligations`) existen para los planes siguientes y para las overrides.

**Files:**
- Create: `src/valor/chart.py`, `src/valor/data/chart.toml`, `src/valor/data/mapping_us_gaap.toml`
- Test: `tests/test_chart.py`

**Interfaces:**
- Consumes: nada.
- Produces: `ChartLine(id, statement, kind, unit, label, liquid, client_funds)`, `Chart(version, lines)` con `line(id)` e `ids()` (rechaza una línea a la vez `liquid` y `client_funds`), `Candidate(concept, sign, judgement, unless_tagged, rank)` (`rank` más bajo = preferido; una override lleva `-1`), `Mapping(version, taxonomy, options, candidates)` con `for_line(id)` y `default_sign(id)`, `load_chart()`, `load_mapping(name, chart)` (el rango es el orden de escritura; `tied = true` da el rango del candidato anterior), `load_us_gaap()`, `ChartError`. Estados `is`/`bs`/`cf`; tipos `flow`/`instant`; unidades `currency`/`shares`/`per_share`.
- Nota: `load_mapping` rellena con ninguna candidata las líneas del plan de cuentas que el fichero omite, así que `for_line(id)` devuelve `()` para cualquier línea del plan y lanza `KeyError` solo para un id que no está en él.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_chart.py`:

```python
import pytest

from valor.chart import Chart, ChartError, ChartLine, load_chart, load_us_gaap


def test_chart_loads_with_unique_ids_and_valid_attributes():
    chart = load_chart()
    assert len(chart.lines) >= 70
    assert chart.line("revenue").statement == "is"
    assert chart.line("cash").kind == "instant"
    assert chart.line("eps_diluted").unit == "per_share"
    assert {x.id for x in chart.lines if x.liquid} == {"liquid_investments", "marketable_current"}


def test_us_gaap_mapping_targets_only_known_lines_and_qualifies_concepts():
    chart, mapping = load_us_gaap()
    assert set(mapping.candidates) <= set(chart.ids())
    first = mapping.for_line("revenue")[0]
    assert first.concept == "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
    # cash-flow payments are stored negative
    assert mapping.for_line("capex_ppe")[0].sign == -1
    assert mapping.for_line("buybacks")[0].sign == -1
    assert mapping.for_line("cfo")[0].sign == 1
    # broad labels used as highly liquid carry the judgement flag
    assert all(c.judgement for c in mapping.for_line("marketable_current"))
    assert mapping.options["net_change_cash_includes_fx"] is True


def test_net_income_is_a_gated_candidate_for_net_profit_and_plain_for_the_parents_share():
    _, mapping = load_us_gaap()
    profit_loss, net_income = mapping.for_line("net_profit")
    assert (profit_loss.concept, profit_loss.unless_tagged) == ("us-gaap:ProfitLoss", ())
    assert net_income.concept == "us-gaap:NetIncomeLoss"
    assert net_income.unless_tagged[:2] == (
        "us-gaap:MinorityInterest", "us-gaap:NetIncomeLossAttributableToNoncontrollingInterest")
    [attrib] = mapping.for_line("net_profit_attrib")
    assert attrib.concept == "us-gaap:NetIncomeLoss" and attrib.unless_tagged == ()


def test_lease_lines_are_finance_leases_as_the_spec_treats_them_like_ifrs_16():
    _, mapping = load_us_gaap()
    for line in ("lease_current", "lease_noncurrent", "rou_assets", "lease_interest",
                 "lease_principal_paid", "dep_rou"):
        assert all("OperatingLease" not in c.concept for c in mapping.for_line(line)), line
        assert any("FinanceLease" in c.concept for c in mapping.for_line(line)), line


def test_default_sign_is_the_one_of_the_lines_first_candidate():
    _, mapping = load_us_gaap()
    assert mapping.default_sign("capex_ppe") == -1 and mapping.default_sign("revenue") == 1
    assert mapping.default_sign("amort_other") == 1  # no candidates: positive


def test_every_chart_line_is_mapped_or_explicitly_empty():
    import tomllib
    from importlib import resources

    chart, _ = load_us_gaap()
    raw = tomllib.loads(resources.files("valor.data").joinpath("mapping_us_gaap.toml")
                        .read_text(encoding="utf-8"))
    assert set(raw["line"]) == set(chart.ids())


def test_duplicate_chart_line_is_rejected():
    line = ChartLine("a", "is", "flow", "currency", "A")
    with pytest.raises(ChartError):
        Chart("x", (line, line))


def test_invalid_attributes_are_rejected():
    with pytest.raises(ChartError):
        Chart("x", (ChartLine("a", "zz", "flow", "currency", "A"),))


def test_client_funds_and_restricted_cash_are_separate_lines_and_never_highly_liquid():
    chart, mapping = load_us_gaap()
    funds = {x.id for x in chart.lines if x.client_funds}
    assert funds == {"restricted_cash", "client_funds_assets", "client_funds_obligations"}
    assert not any(x.liquid for x in chart.lines if x.client_funds)
    # no concept feeds both `cash` (or the cash-flow total) and a client-funds line
    feeding_cash = {c.concept for line in ("cash", "cash_cf") for c in mapping.for_line(line)}
    feeding_funds = {c.concept for line in funds for c in mapping.for_line(line)}
    assert feeding_cash.isdisjoint(feeding_funds) and feeding_funds
    # the obligations have no US GAAP element: they arrive through the extension gaps
    assert mapping.for_line("client_funds_obligations") == ()


def test_a_client_funds_line_cannot_be_declared_liquid():
    bad = ChartLine("x", "bs", "instant", "currency", "X", liquid=True, client_funds=True)
    with pytest.raises(ChartError):
        Chart("v", (bad,))


def test_candidates_are_ranked_in_the_order_written_and_tied_ones_share_the_rank():
    _, mapping = load_us_gaap()
    revenue = mapping.for_line("revenue")
    assert [c.rank for c in revenue] == [0, 1, 2, 3, 4]
    lease = mapping.for_line("lease_current")
    assert [c.rank for c in lease] == [0, 0]  # synonyms: neither outranks the other
    assert all(c.rank == 0 for c in mapping.for_line("gross_profit"))


def test_the_only_condition_left_gates_net_income_for_the_profit():
    chart, mapping = load_us_gaap()
    gated = {(line.id, c.concept): c.unless_tagged
             for line in chart.lines for c in mapping.for_line(line.id) if c.unless_tagged}
    assert set(gated) == {("net_profit", "us-gaap:NetIncomeLoss")}


def test_the_chart_has_the_mezzanine_line_and_maps_it_total_first():
    chart, mapping = load_us_gaap()
    assert len(chart.lines) == 84
    te = chart.line("temporary_equity")
    assert (te.statement, te.kind, te.unit) == ("bs", "instant", "currency")
    assert [c.concept for c in mapping.for_line("temporary_equity")] == [
        "us-gaap:TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests",
        "us-gaap:TemporaryEquityCarryingAmountAttributableToParent",
        "us-gaap:RedeemableNoncontrollingInterestEquityCarryingAmount"]


def _mapping_of(monkeypatch, text):
    import tomllib

    import valor.chart as module
    monkeypatch.setattr(module, "_read", lambda name: tomllib.loads(text))
    return module.load_mapping("x.toml", Chart("v", (ChartLine("a", "is", "flow", "currency", "A"),)))


def test_a_candidate_gated_by_a_sibling_of_its_own_line_is_rejected(monkeypatch):
    with pytest.raises(ChartError, match="rank them instead"):
        _mapping_of(monkeypatch, """
version = "t"
taxonomy = "us-gaap"
[line.a]
candidates = [{ concept = "X" }, { concept = "Y", unless_tagged = ["X"] }]
""")


def test_the_first_candidate_of_a_line_cannot_be_tied(monkeypatch):
    with pytest.raises(ChartError, match="cannot be tied"):
        _mapping_of(monkeypatch, """
version = "t"
taxonomy = "us-gaap"
[line.a]
candidates = [{ concept = "X", tied = true }]
""")


def test_tied_candidates_take_the_rank_of_the_previous_one_and_the_next_goes_one_lower(monkeypatch):
    m = _mapping_of(monkeypatch, """
version = "t"
taxonomy = "us-gaap"
[line.a]
candidates = [{ concept = "X" }, { concept = "Y", tied = true }, { concept = "Z" }]
""")
    assert [(c.concept, c.rank) for c in m.for_line("a")] == [
        ("us-gaap:X", 0), ("us-gaap:Y", 0), ("us-gaap:Z", 1)]


# ---- fix round 1 -------------------------------------------------------------------------------

def test_the_combined_weighted_share_count_is_the_singular_duration_element():
    _, mapping = load_us_gaap()
    for line, first in (("shares_basic", "WeightedAverageNumberOfSharesOutstandingBasic"),
                        ("shares_diluted", "WeightedAverageNumberOfDilutedSharesOutstanding")):
        assert [c.concept for c in mapping.for_line(line)] == [
            f"us-gaap:{first}", "us-gaap:WeightedAverageNumberOfShareOutstandingBasicAndDiluted"]


CASH_OUTFLOWS = {"capex_ppe", "capex_intangibles", "acquisitions", "other_investing",
                 "dividends_paid", "buybacks", "debt_repaid", "lease_principal_paid", "interest_paid"}


@pytest.mark.parametrize("line_id", [
    "da_total", "cfo", "sbc", "capex_ppe", "capex_intangibles", "acquisitions", "disposals",
    "other_investing", "cfi", "dividends_paid", "buybacks", "share_issuance", "debt_issued",
    "debt_repaid", "lease_principal_paid", "interest_paid", "cff", "fx_effect", "net_change_cash",
    "cash_cf"])
def test_every_candidate_of_a_cash_flow_line_has_the_sign_of_its_direction(line_id):
    _, mapping = load_us_gaap()
    expected = -1 if line_id in CASH_OUTFLOWS else 1
    assert mapping.for_line(line_id) and all(c.sign == expected for c in mapping.for_line(line_id))


def test_the_cash_flow_lines_are_exactly_the_ones_pinned_above():
    chart, mapping = load_us_gaap()
    cf = {x.id for x in chart.lines if x.statement == "cf"}
    negative = {x.id for x in chart.lines if any(c.sign == -1 for c in mapping.for_line(x.id))}
    assert negative == CASH_OUTFLOWS and CASH_OUTFLOWS <= cf and len(cf) == 20


def test_noncurrent_lease_liability_synonyms_are_tied_like_the_current_ones():
    _, mapping = load_us_gaap()
    assert [c.rank for c in mapping.for_line("lease_noncurrent")] == [0, 0]


def test_net_profit_is_gated_by_every_minority_profit_concept():
    _, mapping = load_us_gaap()
    gate = mapping.for_line("net_profit")[1].unless_tagged
    assert gate == tuple(f"us-gaap:{n}" for n in (
        "MinorityInterest", "NetIncomeLossAttributableToNoncontrollingInterest",
        "NetIncomeLossAttributableToRedeemableNoncontrollingInterest",
        "NetIncomeLossAttributableToNonredeemableNoncontrollingInterest"))


def test_for_line_rejects_an_id_the_mapping_does_not_know_but_allows_empty_lines():
    _, mapping = load_us_gaap()
    assert mapping.for_line("amort_other") == ()
    with pytest.raises(KeyError):
        mapping.for_line("no_such_line")


def test_default_sign_is_that_of_the_first_candidate_when_signs_are_mixed(monkeypatch):
    m = _mapping_of(monkeypatch, """
version = "t"
taxonomy = "us-gaap"
[line.a]
candidates = [{ concept = "X", sign = -1 }, { concept = "Y" }]
""")
    assert m.default_sign("a") == -1


def test_default_sign_is_positive_when_the_first_candidate_is_positive_and_a_later_one_negative(
        monkeypatch):
    m = _mapping_of(monkeypatch, """
version = "t"
taxonomy = "us-gaap"
[line.a]
candidates = [{ concept = "X" }, { concept = "Y", sign = -1 }]
""")
    assert m.default_sign("a") == 1


MAPPING_HEAD = 'version = "t"\ntaxonomy = "us-gaap"\n'


@pytest.mark.parametrize("body", [
    '[line.zzz]\ncandidates = [{ concept = "X" }]',                       # unknown chart line
    '[line.a]\ncandidates = [{ concept = "X" }, { concept = "X" }]',      # duplicate concept
    '[line.a]\ncandidates = [{ concept = "X", sign = 2 }]',               # bad sign
    '[line.a]\ncandidates = [{ concept = "X", sign = true }]',            # bool is not a sign
    '[line.a]\ncandidates = [{ concept = "X", colour = "red" }]',         # unknown key
    '[line.a]\ncandidates = [{ sign = 1 }]',                              # no concept
    '[line.a]\ncandidates = [{ concept = "X", judgement = "yes" }]',      # judgement not bool
    '[line.a]\ncandidates = [{ concept = "X" }, { concept = "Y", tied = 1 }]',  # tied not bool
    '[line.a]\ncandidates = [{ concept = "X", unless_tagged = "Y" }]',    # gate not a list
    '[line.a]\ncandidates = [{ concept = "X", unless_tagged = [1] }]',    # gate not strings
    '[line.a]\nrank = 3',                                                 # no candidates key
    '[line.a]\ncandidates = "X"',                                         # candidates not a list
    '[line.a]\ncandidates = [1]',                                        # candidate not a table
    'line = 3',                                                           # [line] not a table
    'unrelated = 1',                                                      # no [line] table
])
def test_a_malformed_mapping_raises_chart_error(monkeypatch, body):
    with pytest.raises(ChartError):
        _mapping_of(monkeypatch, MAPPING_HEAD + body)


def test_a_mapping_without_version_or_taxonomy_raises_chart_error(monkeypatch):
    with pytest.raises(ChartError):
        _mapping_of(monkeypatch, 'taxonomy = "us-gaap"\n[line.a]\ncandidates = []')
    with pytest.raises(ChartError):
        _mapping_of(monkeypatch, 'version = "t"\n[line.a]\ncandidates = []')


def _chart_of(monkeypatch, text):
    import tomllib

    import valor.chart as module
    monkeypatch.setattr(module, "_read", lambda name: tomllib.loads(text))
    return module.load_chart()


GOOD_LINE = '{ id = "a", statement = "is", kind = "flow", unit = "currency", label = "A" }'


def test_a_valid_synthetic_chart_loads(monkeypatch):
    chart = _chart_of(monkeypatch, f'version = "t"\nlines = [{GOOD_LINE}]')
    assert chart.ids() == ["a"]


@pytest.mark.parametrize("line", [
    '{ id = "a", statement = "is", kind = "flow", unit = "currency", label = "A", extra = 1 }',
    '{ id = "a", statement = "is", kind = "flow", unit = "currency" }',
    '{ id = "a", statement = "is", kind = "period", unit = "currency", label = "A" }',
    '{ id = "a", statement = "is", kind = "flow", unit = "euros", label = "A" }',
    '{ id = "a", statement = "is", kind = "flow", unit = "currency", label = "A", liquid = "yes" }',
    '{ id = "a", statement = "is", kind = "flow", unit = "currency", label = "A", client_funds = 1 }',
    '{ id = "a", statement = "is", kind = "flow", unit = "currency", label = 3 }',
    '"a"',
])
def test_a_malformed_chart_line_raises_chart_error(monkeypatch, line):
    with pytest.raises(ChartError):
        _chart_of(monkeypatch, f'version = "t"\nlines = [{line}]')


def test_a_chart_without_lines_or_version_raises_chart_error(monkeypatch):
    with pytest.raises(ChartError):
        _chart_of(monkeypatch, 'version = "t"')
    with pytest.raises(ChartError):
        _chart_of(monkeypatch, 'version = "t"\nlines = 3')
    with pytest.raises(ChartError):
        _chart_of(monkeypatch, f'lines = [{GOOD_LINE}]')


# ---- fix round 2 -------------------------------------------------------------------------------

def test_a_chart_line_the_mapping_omits_has_no_candidates_and_an_unknown_id_is_an_error(monkeypatch):
    import tomllib

    import valor.chart as module
    monkeypatch.setattr(module, "_read", lambda name: tomllib.loads(
        'version = "t"\ntaxonomy = "us-gaap"\n[line.a]\ncandidates = [{ concept = "X" }]'))
    chart = Chart("v", (ChartLine("a", "is", "flow", "currency", "A"),
                        ChartLine("b", "is", "flow", "currency", "B")))
    m = module.load_mapping("x.toml", chart)
    assert m.for_line("b") == () and m.default_sign("b") == 1
    assert [c.concept for c in m.for_line("a")] == ["us-gaap:X"]
    with pytest.raises(KeyError):
        m.for_line("zzz")
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_chart.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.chart'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/chart.py`:

```python
"""The common chart of accounts and the versioned concept mapping onto it."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from importlib import resources
from typing import Any

STATEMENTS = ("is", "bs", "cf")
KINDS = ("flow", "instant")
UNITS = ("currency", "shares", "per_share")


class ChartError(ValueError):
    """The chart or a mapping table is inconsistent."""


@dataclass(frozen=True)
class ChartLine:
    id: str
    statement: str
    kind: str
    unit: str
    label: str
    liquid: bool = False
    # Restricted cash, funds held for clients and the obligations that match them: reported next to
    # cash, never cash, never subtracted in an EV or a net debt; the obligations are not debt.
    client_funds: bool = False


@dataclass(frozen=True)
class Candidate:
    concept: str  # qualified, e.g. "us-gaap:Revenues"
    sign: int = 1
    judgement: bool = False
    # The candidate is usable for a period only when NONE of these concepts is tagged for it (in
    # the newest filing that reports the period). Used where a concept means two things:
    # NetIncomeLoss is "profit" only for a filer with no noncontrolling interest, and "profit
    # attributable to the parent" otherwise. The gate concepts are never candidates of the line.
    unless_tagged: tuple[str, ...] = ()
    # Lower is preferred. The highest-ranked concept a filing tags wins; a lower-ranked one with a
    # different value is a different measure, listed and never a conflict. Only candidates of EQUAL
    # rank (``tied = true`` in the mapping) disagreeing are a conflict. An override ranks -1.
    rank: int = 0


@dataclass(frozen=True)
class Chart:
    version: str
    lines: tuple[ChartLine, ...]

    def __post_init__(self) -> None:
        ids = [line.id for line in self.lines]
        if len(ids) != len(set(ids)):
            raise ChartError("duplicate chart line ids")
        for line in self.lines:
            if line.client_funds and line.liquid:
                raise ChartError(f"{line.id}: client funds can never be highly liquid")
            if line.statement not in STATEMENTS or line.kind not in KINDS or line.unit not in UNITS:
                raise ChartError(f"invalid attributes on chart line {line.id}")

    def line(self, line_id: str) -> ChartLine:
        for line in self.lines:
            if line.id == line_id:
                return line
        raise KeyError(line_id)

    def ids(self) -> list[str]:
        return [line.id for line in self.lines]


@dataclass(frozen=True)
class Mapping:
    version: str
    taxonomy: str
    options: dict[str, Any]
    candidates: dict[str, tuple[Candidate, ...]]

    def for_line(self, line_id: str) -> tuple[Candidate, ...]:
        """The ranked candidates of a mapped line (empty for a line declared without any)."""
        return self.candidates[line_id]

    def default_sign(self, line_id: str) -> int:
        """The sign convention of a line: that of its first candidate (-1 for cash payments)."""
        found = self.for_line(line_id)
        return found[0].sign if found else 1


def _read(name: str) -> dict[str, Any]:
    text = resources.files("valor.data").joinpath(name).read_text(encoding="utf-8")
    return tomllib.loads(text)


_LINE_KEYS = {"id", "statement", "kind", "unit", "label", "liquid", "client_funds"}
_LINE_REQUIRED = ("id", "statement", "kind", "unit", "label")
_CANDIDATE_KEYS = {"concept", "sign", "judgement", "unless_tagged", "tied"}


def _require(data: dict[str, Any], key: str, where: str) -> Any:
    if key not in data:
        raise ChartError(f"{where}: missing {key!r}")
    return data[key]


def _chart_line(raw: Any) -> ChartLine:
    if not isinstance(raw, dict):
        raise ChartError(f"chart line must be a table, got {raw!r}")
    unknown = set(raw) - _LINE_KEYS
    if unknown:
        raise ChartError(f"chart line {raw.get('id')}: unknown keys {sorted(unknown)}")
    for key in _LINE_REQUIRED:
        if not isinstance(_require(raw, key, f"chart line {raw.get('id')}"), str):
            raise ChartError(f"chart line {raw.get('id')}: {key} must be a string")
    for key in ("liquid", "client_funds"):
        if not isinstance(raw.get(key, False), bool):
            raise ChartError(f"chart line {raw['id']}: {key} must be a boolean")
    return ChartLine(**raw)


def load_chart() -> Chart:
    data = _read("chart.toml")
    raw_lines = _require(data, "lines", "chart")
    if not isinstance(raw_lines, list):
        raise ChartError("chart: lines must be a list")
    return Chart(version=_require(data, "version", "chart"),
                 lines=tuple(_chart_line(raw) for raw in raw_lines))


def _candidate_flag(raw: dict[str, Any], key: str, concept: str) -> bool:
    value = raw.get(key, False)
    if not isinstance(value, bool):
        raise ChartError(f"{concept}: {key} must be a boolean")
    return value


def load_mapping(name: str, chart: Chart) -> Mapping:
    data = _read(name)
    taxonomy = _require(data, "taxonomy", name)
    version = _require(data, "version", name)
    lines = _require(data, "line", name)
    if not isinstance(lines, dict):
        raise ChartError(f"{name}: [line] must be a table")
    candidates: dict[str, tuple[Candidate, ...]] = {}
    for line_id, spec in lines.items():
        if line_id not in chart.ids():
            raise ChartError(f"mapping {name} targets unknown chart line {line_id}")
        raw_candidates = spec.get("candidates") if isinstance(spec, dict) else None
        if not isinstance(raw_candidates, list):
            raise ChartError(f"{line_id}: candidates must be a list")
        seen: set[str] = set()
        built: list[Candidate] = []
        for raw in raw_candidates:
            if not isinstance(raw, dict):
                raise ChartError(f"{line_id}: a candidate must be a table, got {raw!r}")
            unknown = set(raw) - _CANDIDATE_KEYS
            if unknown:
                raise ChartError(f"{line_id}: unknown candidate keys {sorted(unknown)}")
            if not isinstance(raw.get("concept"), str):
                raise ChartError(f"{line_id}: a candidate needs a string concept")
            concept = f"{taxonomy}:{raw['concept']}"
            if concept in seen:
                raise ChartError(f"{concept} listed twice for {line_id}")
            seen.add(concept)
            sign = raw.get("sign", 1)
            if isinstance(sign, bool) or sign not in (1, -1):
                raise ChartError(f"{concept}: sign must be 1 or -1")
            judgement = _candidate_flag(raw, "judgement", concept)
            tied = _candidate_flag(raw, "tied", concept)
            names = raw.get("unless_tagged", [])
            if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
                raise ChartError(f"{concept}: unless_tagged must be a list of strings")
            gate = tuple(f"{taxonomy}:{n}" for n in names)
            if tied and not built:
                raise ChartError(f"{concept}: the first candidate of {line_id} cannot be tied")
            rank = (built[-1].rank if tied else built[-1].rank + 1) if built else 0
            built.append(Candidate(concept, sign, judgement, gate, rank))
        gated = {g for c in built for g in c.unless_tagged}
        if gated & seen:
            raise ChartError(f"{line_id}: a candidate is gated by another candidate of the same "
                             "line; rank them instead")
        candidates[line_id] = tuple(built)
    options = {k: v for k, v in data.items() if k not in ("line", "version", "taxonomy")}
    for line_id in chart.ids():
        candidates.setdefault(line_id, ())  # a line the file omits has no candidates
    return Mapping(version, taxonomy, options, candidates)


def load_us_gaap(chart: Chart | None = None) -> tuple[Chart, Mapping]:
    chart = chart or load_chart()
    return chart, load_mapping("mapping_us_gaap.toml", chart)
```

Fichero `src/valor/data/chart.toml`:

```toml
# Common chart of accounts: one entry per figure the engine stores.
# kind: flow (a period) or instant (a date). unit: currency | shares | per_share.
# liquid = true marks the lines counted as "highly liquid investments" in the EV.
# Cash-flow outflows are stored negative (the sign lives in the mapping tables).

version = "2026.1"

lines = [
  { id = "revenue", statement = "is", kind = "flow", unit = "currency", label = "Revenue" },
  { id = "cost_of_sales", statement = "is", kind = "flow", unit = "currency", label = "Cost of sales" },
  { id = "gross_profit", statement = "is", kind = "flow", unit = "currency", label = "Gross profit" },
  { id = "sga", statement = "is", kind = "flow", unit = "currency", label = "Selling, general and administrative" },
  { id = "rnd", statement = "is", kind = "flow", unit = "currency", label = "Research and development" },
  { id = "dep_ppe", statement = "is", kind = "flow", unit = "currency", label = "Depreciation of PP&E" },
  { id = "dep_rou", statement = "is", kind = "flow", unit = "currency", label = "Depreciation of right-of-use assets" },
  { id = "amort_acquired_intangibles", statement = "is", kind = "flow", unit = "currency", label = "Amortisation of acquired intangibles" },
  { id = "amort_other", statement = "is", kind = "flow", unit = "currency", label = "Other amortisation" },
  { id = "da_total", statement = "cf", kind = "flow", unit = "currency", label = "Depreciation and amortisation (combined)" },
  { id = "other_operating", statement = "is", kind = "flow", unit = "currency", label = "Other operating items" },
  { id = "ebit", statement = "is", kind = "flow", unit = "currency", label = "EBIT (operating profit)" },
  { id = "interest_expense_debt", statement = "is", kind = "flow", unit = "currency", label = "Interest expense on financial debt" },
  { id = "lease_interest", statement = "is", kind = "flow", unit = "currency", label = "Lease interest" },
  { id = "other_finance_costs", statement = "is", kind = "flow", unit = "currency", label = "Other finance costs" },
  { id = "finance_income", statement = "is", kind = "flow", unit = "currency", label = "Finance income" },
  { id = "associates_share", statement = "is", kind = "flow", unit = "currency", label = "Share of associates" },
  { id = "pretax_profit", statement = "is", kind = "flow", unit = "currency", label = "Pre-tax profit" },
  { id = "income_tax", statement = "is", kind = "flow", unit = "currency", label = "Income tax" },
  { id = "discontinued_ops", statement = "is", kind = "flow", unit = "currency", label = "Discontinued operations" },
  { id = "net_profit", statement = "is", kind = "flow", unit = "currency", label = "Net profit" },
  { id = "minorities_pl", statement = "is", kind = "flow", unit = "currency", label = "Profit attributable to minorities" },
  { id = "net_profit_attrib", statement = "is", kind = "flow", unit = "currency", label = "Net profit attributable" },
  { id = "eps_basic", statement = "is", kind = "flow", unit = "per_share", label = "Basic EPS" },
  { id = "eps_diluted", statement = "is", kind = "flow", unit = "per_share", label = "Diluted EPS" },
  { id = "shares_basic", statement = "is", kind = "flow", unit = "shares", label = "Weighted shares, basic" },
  { id = "shares_diluted", statement = "is", kind = "flow", unit = "shares", label = "Weighted shares, diluted" },
  { id = "dps", statement = "is", kind = "flow", unit = "per_share", label = "Dividends per share" },
  { id = "cash", statement = "bs", kind = "instant", unit = "currency", label = "Cash and equivalents" },
  { id = "liquid_investments", statement = "bs", kind = "instant", unit = "currency", label = "Deposits, bills, money-market funds", liquid = true },
  { id = "marketable_current", statement = "bs", kind = "instant", unit = "currency", label = "Marketable securities, current", liquid = true },
  { id = "marketable_noncurrent", statement = "bs", kind = "instant", unit = "currency", label = "Marketable securities, non-current" },
  { id = "restricted_cash", statement = "bs", kind = "instant", unit = "currency", label = "Restricted cash (not cash)", client_funds = true },
  { id = "client_funds_assets", statement = "bs", kind = "instant", unit = "currency", label = "Cash and investments held for clients (not cash)", client_funds = true },
  { id = "trade_receivables", statement = "bs", kind = "instant", unit = "currency", label = "Trade receivables" },
  { id = "inventories", statement = "bs", kind = "instant", unit = "currency", label = "Inventories" },
  { id = "other_current_assets", statement = "bs", kind = "instant", unit = "currency", label = "Other current assets" },
  { id = "total_current_assets", statement = "bs", kind = "instant", unit = "currency", label = "Total current assets" },
  { id = "ppe_net", statement = "bs", kind = "instant", unit = "currency", label = "PP&E, net" },
  { id = "ppe_gross", statement = "bs", kind = "instant", unit = "currency", label = "PP&E, gross" },
  { id = "rou_assets", statement = "bs", kind = "instant", unit = "currency", label = "Right-of-use assets (finance leases under US GAAP)" },
  { id = "goodwill", statement = "bs", kind = "instant", unit = "currency", label = "Goodwill" },
  { id = "other_intangibles", statement = "bs", kind = "instant", unit = "currency", label = "Other intangibles" },
  { id = "associates_investments", statement = "bs", kind = "instant", unit = "currency", label = "Investments in associates" },
  { id = "other_noncurrent_assets", statement = "bs", kind = "instant", unit = "currency", label = "Other non-current assets" },
  { id = "total_assets", statement = "bs", kind = "instant", unit = "currency", label = "Total assets" },
  { id = "trade_payables", statement = "bs", kind = "instant", unit = "currency", label = "Trade payables" },
  { id = "st_debt", statement = "bs", kind = "instant", unit = "currency", label = "Short-term financial debt" },
  { id = "lease_current", statement = "bs", kind = "instant", unit = "currency", label = "Current lease liabilities (finance leases under US GAAP)" },
  { id = "other_current_liabilities", statement = "bs", kind = "instant", unit = "currency", label = "Other current liabilities" },
  { id = "total_current_liabilities", statement = "bs", kind = "instant", unit = "currency", label = "Total current liabilities" },
  { id = "lt_debt", statement = "bs", kind = "instant", unit = "currency", label = "Long-term financial debt" },
  { id = "lease_noncurrent", statement = "bs", kind = "instant", unit = "currency", label = "Non-current lease liabilities (finance leases under US GAAP)" },
  { id = "pension_deficit", statement = "bs", kind = "instant", unit = "currency", label = "Pension deficit" },
  { id = "provisions", statement = "bs", kind = "instant", unit = "currency", label = "Provisions" },
  { id = "other_noncurrent_liabilities", statement = "bs", kind = "instant", unit = "currency", label = "Other non-current liabilities" },
  { id = "client_funds_obligations", statement = "bs", kind = "instant", unit = "currency", label = "Client funds obligations, vouchers and cards in circulation (not financial debt)", client_funds = true },
  { id = "total_liabilities", statement = "bs", kind = "instant", unit = "currency", label = "Total liabilities" },
  { id = "temporary_equity", statement = "bs", kind = "instant", unit = "currency", label = "Temporary (mezzanine) equity, e.g. redeemable noncontrolling interests" },
  { id = "equity_attrib", statement = "bs", kind = "instant", unit = "currency", label = "Equity attributable" },
  { id = "minorities_bs", statement = "bs", kind = "instant", unit = "currency", label = "Minorities" },
  { id = "total_equity", statement = "bs", kind = "instant", unit = "currency", label = "Total equity" },
  { id = "total_liabilities_and_equity", statement = "bs", kind = "instant", unit = "currency", label = "Total liabilities and equity" },
  { id = "shares_issued", statement = "bs", kind = "instant", unit = "shares", label = "Shares issued" },
  { id = "treasury_shares", statement = "bs", kind = "instant", unit = "shares", label = "Treasury shares" },
  { id = "cfo", statement = "cf", kind = "flow", unit = "currency", label = "Cash from operations" },
  { id = "sbc", statement = "cf", kind = "flow", unit = "currency", label = "Stock-based compensation" },
  { id = "capex_ppe", statement = "cf", kind = "flow", unit = "currency", label = "Capex, PP&E" },
  { id = "capex_intangibles", statement = "cf", kind = "flow", unit = "currency", label = "Capex, intangibles" },
  { id = "acquisitions", statement = "cf", kind = "flow", unit = "currency", label = "Acquisitions net of cash" },
  { id = "disposals", statement = "cf", kind = "flow", unit = "currency", label = "Disposals of PP&E" },
  { id = "other_investing", statement = "cf", kind = "flow", unit = "currency", label = "Other investing" },
  { id = "cfi", statement = "cf", kind = "flow", unit = "currency", label = "Cash from investing" },
  { id = "dividends_paid", statement = "cf", kind = "flow", unit = "currency", label = "Dividends paid" },
  { id = "buybacks", statement = "cf", kind = "flow", unit = "currency", label = "Buybacks" },
  { id = "share_issuance", statement = "cf", kind = "flow", unit = "currency", label = "Share issuance" },
  { id = "debt_issued", statement = "cf", kind = "flow", unit = "currency", label = "Debt issued" },
  { id = "debt_repaid", statement = "cf", kind = "flow", unit = "currency", label = "Debt repaid" },
  { id = "lease_principal_paid", statement = "cf", kind = "flow", unit = "currency", label = "Lease principal paid" },
  { id = "interest_paid", statement = "cf", kind = "flow", unit = "currency", label = "Interest paid" },
  { id = "cff", statement = "cf", kind = "flow", unit = "currency", label = "Cash from financing" },
  { id = "fx_effect", statement = "cf", kind = "flow", unit = "currency", label = "FX effect on cash" },
  { id = "net_change_cash", statement = "cf", kind = "flow", unit = "currency", label = "Net change in cash" },
  { id = "cash_cf", statement = "cf", kind = "instant", unit = "currency", label = "Cash incl. restricted (cash-flow statement)" },
]
```

Fichero `src/valor/data/mapping_us_gaap.toml`:

```toml
# US GAAP candidate concepts per chart line, ranked: the first listed is the most preferred.
# One candidate per entry and TOML 1.0 inline tables (no line breaks inside { ... }).
# The highest-ranked concept the filing tags for a period is the figure. A lower-ranked candidate
# is a fallback for filers that do not tag the higher one; when both are tagged with different
# values it is a different measure (Revenues includes membership income, the contract-revenue
# concept does not): the figure keeps the higher rank and lists the other value in detail.shadowed.
# tied = true gives a candidate the SAME rank as the previous one (true synonyms, such as the two
# names of a finance lease liability); only tied candidates with different values are a conflict.
# A line that is the sum of several concepts is NOT expressed here (sum rules arrive with the
# metrics plan).
# sign = -1 for cash-flow payments (tagged positive, stored negative).
# judgement = true when using that concept as the line is itself a judgement.
# unless_tagged = [...] is a condition on a candidate, not a rank: the candidate is skipped for a
# period when one of those concepts is tagged in the newest filing that reports it. It is for a
# concept that means different things depending on the filer (NetIncomeLoss), and the concepts it
# names are never candidates of the same line.

version = "2026.1"
taxonomy = "us-gaap"
net_change_cash_includes_fx = true

[line.revenue]
candidates = [
  { concept = "RevenueFromContractWithCustomerExcludingAssessedTax" },
  { concept = "Revenues" },
  { concept = "SalesRevenueNet" },
  { concept = "RevenueFromContractWithCustomerIncludingAssessedTax" },
  { concept = "SalesRevenueGoodsNet" },
]
[line.cost_of_sales]
candidates = [{ concept = "CostOfRevenue" }, { concept = "CostOfGoodsAndServicesSold" }, { concept = "CostOfGoodsSold" }]
[line.gross_profit]
candidates = [{ concept = "GrossProfit" }]
[line.sga]
candidates = [{ concept = "SellingGeneralAndAdministrativeExpense" }]
[line.rnd]
candidates = [{ concept = "ResearchAndDevelopmentExpense" }, { concept = "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost" }]
[line.dep_ppe]
candidates = [{ concept = "Depreciation" }]
[line.dep_rou]
candidates = [{ concept = "FinanceLeaseRightOfUseAssetAmortization" }]
[line.amort_acquired_intangibles]
candidates = [{ concept = "AmortizationOfIntangibleAssets" }]
[line.amort_other]
candidates = []
[line.da_total]
candidates = [{ concept = "DepreciationDepletionAndAmortization" }, { concept = "DepreciationAndAmortization" }]
[line.other_operating]
candidates = [{ concept = "OtherOperatingIncomeExpenseNet" }]
[line.ebit]
candidates = [{ concept = "OperatingIncomeLoss" }]
[line.interest_expense_debt]
# InterestExpenseDebt is a note-level figure (Apple rounds it to 100 million and it differs from
# the income-statement line): it is a fallback only for filers that do not tag InterestExpense.
candidates = [{ concept = "InterestExpense" },
              { concept = "InterestExpenseDebt" }]
[line.lease_interest]
candidates = [{ concept = "FinanceLeaseInterestExpense" }]
[line.other_finance_costs]
candidates = []
[line.finance_income]
candidates = [{ concept = "InvestmentIncomeInterest" }, { concept = "InterestAndOtherIncome" }]
[line.associates_share]
candidates = [{ concept = "IncomeLossFromEquityMethodInvestments" }]
[line.pretax_profit]
candidates = [
  { concept = "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest" },
  { concept = "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments" },
]
[line.income_tax]
candidates = [{ concept = "IncomeTaxExpenseBenefit" }]
[line.discontinued_ops]
candidates = [{ concept = "IncomeLossFromDiscontinuedOperationsNetOfTax" }, { concept = "IncomeLossFromDiscontinuedOperationsNetOfTaxAttributableToReportingEntity" }]
# Profit including the minorities. A filer without noncontrolling interests tags only NetIncomeLoss
# (Apple does), and for it NetIncomeLoss IS the profit; a filer with minorities (Coca-Cola) tags
# ProfitLoss as well, and there NetIncomeLoss is the parent's share, so it must not stand in.
[line.net_profit]
candidates = [
  { concept = "ProfitLoss" },
  { concept = "NetIncomeLoss", unless_tagged = ["MinorityInterest", "NetIncomeLossAttributableToNoncontrollingInterest", "NetIncomeLossAttributableToRedeemableNoncontrollingInterest", "NetIncomeLossAttributableToNonredeemableNoncontrollingInterest"] },
]
[line.minorities_pl]
candidates = [{ concept = "NetIncomeLossAttributableToNoncontrollingInterest" }]
[line.net_profit_attrib]
candidates = [{ concept = "NetIncomeLoss" }]
[line.eps_basic]
candidates = [{ concept = "EarningsPerShareBasic" }, { concept = "EarningsPerShareBasicAndDiluted" }]
[line.eps_diluted]
candidates = [{ concept = "EarningsPerShareDiluted" }, { concept = "EarningsPerShareBasicAndDiluted" }]
[line.shares_basic]
candidates = [{ concept = "WeightedAverageNumberOfSharesOutstandingBasic" }, { concept = "WeightedAverageNumberOfShareOutstandingBasicAndDiluted" }]
[line.shares_diluted]
candidates = [{ concept = "WeightedAverageNumberOfDilutedSharesOutstanding" }, { concept = "WeightedAverageNumberOfShareOutstandingBasicAndDiluted" }]
[line.dps]
candidates = [{ concept = "CommonStockDividendsPerShareDeclared" }]

[line.cash]
candidates = [{ concept = "CashAndCashEquivalentsAtCarryingValue" }]
# Restricted cash and client funds are NEVER part of `cash`: separate lines, not liquid. Only the
# total is mapped here; the current/noncurrent split arrives with the sum rules (Plan 2).
[line.restricted_cash]
candidates = [{ concept = "RestrictedCashAndCashEquivalentsAtCarryingValue" }, { concept = "RestrictedCashAndCashEquivalents" }, { concept = "RestrictedCash" }]
[line.client_funds_assets]
candidates = [{ concept = "FundsHeldForClients" }]
# No US GAAP element exists for the obligations (ADP and Paychex use company extensions): they
# reach `valor gaps` as unmapped extensions and are mapped with an override.
[line.client_funds_obligations]
candidates = []
[line.liquid_investments]
candidates = [{ concept = "ShortTermInvestments", judgement = true }, { concept = "OtherShortTermInvestments", judgement = true }]
[line.marketable_current]
candidates = [{ concept = "MarketableSecuritiesCurrent", judgement = true }, { concept = "AvailableForSaleSecuritiesDebtSecuritiesCurrent", judgement = true }]
[line.marketable_noncurrent]
candidates = [{ concept = "MarketableSecuritiesNoncurrent" }, { concept = "AvailableForSaleSecuritiesDebtSecuritiesNoncurrent" }]
[line.trade_receivables]
candidates = [{ concept = "AccountsReceivableNetCurrent" }]
[line.inventories]
candidates = [{ concept = "InventoryNet" }]
[line.other_current_assets]
candidates = [{ concept = "OtherAssetsCurrent" }]
[line.total_current_assets]
candidates = [{ concept = "AssetsCurrent" }]
[line.ppe_net]
candidates = [{ concept = "PropertyPlantAndEquipmentNet" }]
[line.ppe_gross]
candidates = [{ concept = "PropertyPlantAndEquipmentGross" }]
# Lease lines follow the spec: US GAAP finance leases are treated like IFRS 16 leases; operating
# leases (whose cost is already in operating expenses) are not charted in plan 1.
[line.rou_assets]
candidates = [{ concept = "FinanceLeaseRightOfUseAsset" }]
[line.goodwill]
candidates = [{ concept = "Goodwill" }]
[line.other_intangibles]
# Finite-lived intangibles are a part of the total: a fallback when the total is not tagged.
candidates = [{ concept = "IntangibleAssetsNetExcludingGoodwill" },
              { concept = "FiniteLivedIntangibleAssetsNet" }]
[line.associates_investments]
candidates = [{ concept = "EquityMethodInvestments" }]
[line.other_noncurrent_assets]
candidates = [{ concept = "OtherAssetsNoncurrent" }]
[line.total_assets]
candidates = [{ concept = "Assets" }]
[line.trade_payables]
candidates = [{ concept = "AccountsPayableCurrent" }]
[line.st_debt]
candidates = [{ concept = "DebtCurrent" }]
[line.lease_current]
candidates = [{ concept = "FinanceLeaseLiabilityCurrent" }, { concept = "CapitalLeaseObligationsCurrent", tied = true }]
[line.other_current_liabilities]
candidates = [{ concept = "OtherLiabilitiesCurrent" }]
[line.total_current_liabilities]
candidates = [{ concept = "LiabilitiesCurrent" }]
[line.lt_debt]
candidates = [{ concept = "LongTermDebtNoncurrent" }]
[line.lease_noncurrent]
candidates = [{ concept = "FinanceLeaseLiabilityNoncurrent" }, { concept = "CapitalLeaseObligationsNoncurrent", tied = true }]
[line.pension_deficit]
candidates = [{ concept = "DefinedBenefitPensionPlanLiabilitiesNoncurrent" }]
[line.provisions]
candidates = []
[line.other_noncurrent_liabilities]
candidates = [{ concept = "OtherLiabilitiesNoncurrent" }]
[line.total_liabilities]
candidates = [{ concept = "Liabilities" }]
# Mezzanine equity (redeemable preferred, redeemable noncontrolling interests) sits between
# liabilities and equity: the balance identity needs it. The total comes first; a filer that
# reports it in several parts keeps the first part here and the rest in detail.shadowed.
[line.temporary_equity]
candidates = [{ concept = "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests" }, { concept = "TemporaryEquityCarryingAmountAttributableToParent" }, { concept = "RedeemableNoncontrollingInterestEquityCarryingAmount" }]
[line.equity_attrib]
candidates = [{ concept = "StockholdersEquity" }]
[line.minorities_bs]
candidates = [{ concept = "MinorityInterest" }]
[line.total_equity]
candidates = [{ concept = "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest" }]
[line.total_liabilities_and_equity]
candidates = [{ concept = "LiabilitiesAndStockholdersEquity" }]
[line.shares_issued]
candidates = [{ concept = "CommonStockSharesIssued" }]
[line.treasury_shares]
candidates = [{ concept = "TreasuryStockCommonShares" }, { concept = "TreasuryStockShares" }]

[line.cfo]
candidates = [{ concept = "NetCashProvidedByUsedInOperatingActivities" }, { concept = "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations" }]
[line.sbc]
candidates = [{ concept = "ShareBasedCompensation" }]
[line.capex_ppe]
candidates = [{ concept = "PaymentsToAcquirePropertyPlantAndEquipment", sign = -1 }, { concept = "PaymentsToAcquireProductiveAssets", sign = -1 }]
[line.capex_intangibles]
candidates = [{ concept = "PaymentsToAcquireIntangibleAssets", sign = -1 }]
[line.acquisitions]
candidates = [{ concept = "PaymentsToAcquireBusinessesNetOfCashAcquired", sign = -1 }]
[line.disposals]
candidates = [{ concept = "ProceedsFromSaleOfPropertyPlantAndEquipment" }]
[line.other_investing]
candidates = [{ concept = "PaymentsForProceedsFromOtherInvestingActivities", sign = -1 }]
[line.cfi]
candidates = [{ concept = "NetCashProvidedByUsedInInvestingActivities" }, { concept = "NetCashProvidedByUsedInInvestingActivitiesContinuingOperations" }]
[line.dividends_paid]
# PaymentsOfDividendsCommonStock leaves out dividend equivalents (Apple FY2017: 12,563 vs 12,769).
candidates = [{ concept = "PaymentsOfDividends", sign = -1 },
              { concept = "PaymentsOfDividendsCommonStock", sign = -1 }]
[line.buybacks]
candidates = [{ concept = "PaymentsForRepurchaseOfCommonStock", sign = -1 }]
[line.share_issuance]
candidates = [{ concept = "ProceedsFromIssuanceOfCommonStock" }]
[line.debt_issued]
candidates = [{ concept = "ProceedsFromIssuanceOfLongTermDebt" }]
[line.debt_repaid]
candidates = [{ concept = "RepaymentsOfLongTermDebt", sign = -1 }]
[line.lease_principal_paid]
candidates = [{ concept = "FinanceLeasePrincipalPayments", sign = -1 }]
[line.interest_paid]
candidates = [{ concept = "InterestPaidNet", sign = -1 }, { concept = "InterestPaid", sign = -1 }]
[line.cff]
candidates = [{ concept = "NetCashProvidedByUsedInFinancingActivities" }, { concept = "NetCashProvidedByUsedInFinancingActivitiesContinuingOperations" }]
[line.fx_effect]
candidates = [{ concept = "EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents" }, { concept = "EffectOfExchangeRateOnCashAndCashEquivalents" }]
[line.net_change_cash]
candidates = [{ concept = "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect" }, { concept = "CashAndCashEquivalentsPeriodIncreaseDecrease" }]
[line.cash_cf]
candidates = [{ concept = "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents" }]
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_chart.py -q
.venv/bin/ruff check .
```

Esperado: `70 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/chart.py src/valor/data tests/test_chart.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: chart of accounts and US GAAP mapping"
```

### Task 10: Acceso a la SEC: tickers, submissions, companyfacts

`tests/factories.py` construye empresas **sintéticas** con la forma exacta de las cargas de la SEC (Acme Corp, ejercicio que acaba el 30 de septiembre, años 2019–2021, más dos 10-Q de 2022; nunca cifras reales). Se crea aquí completo porque lo usan las tareas 10 a 18. **Review Focus 1**: GOOG y GOOGL, mismo CIK, son una sola empresa, mientras que dos CIK distintos que casan con el nombre sí son ambiguos y nunca se elige uno; y `BRK.B`, `brk b` o `BRK/B` encuentran la clase que la SEC escribe `BRK-B` (`ticker_key` unifica los separadores; la Task 17 lo ejercita de punta a punta, con `fetch`, `accounts`, `gaps` y `override`). Todo contenido de `submissions` o de `companyfacts` que no se pueda leer (truncado, con otra forma) pasa por una sola función de carga y sale como `FetchError` que nombra la entrada de caché que borrar, igual que la tabla de tickers. La coincidencia de empresa se llama `CompanyMatch` (y no `Candidate`) para no confundirla con `chart.Candidate`, el candidato de mapeo.

**Files:**
- Create: `src/valor/sec/client.py`, `src/valor/sec/facts.py`
- Test: `tests/factories.py` (apoyo de pruebas), `tests/test_sec_client.py`

**Interfaces:**
- Consumes: `CachedFetcher`, `Fetched`, `seed_cache`, `cache_key`, `FetchError`, `SourceRefused` (Task 8).
- Produces: `SecClient(fetcher)` con `candidates(query) -> list[CompanyMatch(cik, name, tickers)]`, `submissions(cik) -> Submissions(cik, name, tickers, sic, sic_description, filings, fetched_on, unavailable)` (con `annual_filings()`; sigue las páginas de archivo y anota las que no se leen), `companyfacts(cik) -> (nombre, hechos, fecha)`; `Filing(accession, form, filed, report_date, primary_document)`; `document_url(cik, filing)`; `is_financial_sic(sic)`; `pad_cik` (y usa `valor.tickers.ticker_key`, de la Task 7); `ANNUAL_FORMS`; `UnsupportedQuery` (un ISIN se rechaza con mensaje claro hasta el Plan 5); `RawFact(concept, unit, start, end, value, accession, form, filed, fy, fp)` y `parse_companyfacts(body) -> (name, list[RawFact])`. En `tests/factories.py`: `seed_acme`, `seed_sec`, `seed_tickers`, `facts_payload`, `submissions_payload`, `acme_rows`, `acme_interim_rows` y los datos de Acme Corp (`seed_acme` acepta otro ticker, tickers extra y un conflicto de arrendamientos de rango igual).

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/factories.py`:

```python
"""Hand-built, SEC-shaped payloads for tests (synthetic companies, never real figures)."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from valor.http import seed_cache
from valor.sec.client import URL_FACTS, URL_SUBMISSIONS, URL_SUBMISSIONS_PAGE, URL_TICKERS


def facts_payload(cik: int, name: str, rows: list[dict[str, Any]]) -> bytes:
    """rows: dicts with taxonomy, concept, unit, start, end, val, accn, form, filed, fy, fp."""
    tree: dict[str, dict[str, dict[str, list]]] = defaultdict(lambda: defaultdict(
        lambda: defaultdict(list)))
    for r in rows:
        entry = {"end": r["end"], "val": r["val"], "accn": r["accn"], "fy": r["fy"],
                 "fp": r.get("fp", "FY"), "form": r.get("form", "10-K"), "filed": r["filed"]}
        if r.get("start"):
            entry["start"] = r["start"]
        tree[r.get("taxonomy", "us-gaap")][r["concept"]][r["unit"]].append(entry)
    facts = {t: {c: {"label": c, "units": dict(u)} for c, u in cs.items()}
             for t, cs in tree.items()}
    return json.dumps({"cik": cik, "entityName": name, "facts": facts}).encode()


def _columns(filings: list[dict[str, str]]) -> dict[str, list[str]]:
    return {k: [f[k] for f in filings] for k in
            ("accessionNumber", "filingDate", "reportDate", "form", "primaryDocument")}


def submissions_payload(cik: int, name: str, ticker: str, sic: str,
                        filings: list[dict[str, str]], archive_pages: tuple[str, ...] = (),
                        extra_tickers: tuple[str, ...] = ()) -> bytes:
    """``archive_pages`` are the names listed under ``filings.files`` (older filings);
    ``extra_tickers`` are the other tickers of the registrant (a second share class)."""
    return json.dumps({"cik": str(cik), "name": name, "tickers": [ticker, *extra_tickers],
                       "sic": sic,
                       "sicDescription": "synthetic",
                       "filings": {"recent": _columns(filings),
                                   "files": [{"name": n} for n in archive_pages]}}).encode()


def tickers_payload(entries: list[tuple[int, str, str]]) -> bytes:
    return json.dumps({str(i): {"cik_str": c, "ticker": t, "title": n}
                       for i, (c, t, n) in enumerate(entries)}).encode()


def seed_sec(cache_dir: Path, *, cik: int, name: str, ticker: str, sic: str,
             facts: bytes, filings: list[dict[str, str]], day: str = "2026-10-21",
             archive: dict[str, list[dict[str, str]] | None] | None = None,
             extra_tickers: tuple[str, ...] = ()) -> None:
    """``archive`` maps an archive page name to its filings, or to None when the page is listed
    but cannot be read (not in the cache)."""
    padded = f"{cik:010d}"
    archive = archive or {}
    seed_cache(cache_dir, URL_FACTS.format(cik=padded), facts, day)
    seed_cache(cache_dir, URL_SUBMISSIONS.format(cik=padded),
               submissions_payload(cik, name, ticker, sic, filings, tuple(archive), extra_tickers),
               day)
    for page, page_filings in archive.items():
        if page_filings is not None:
            seed_cache(cache_dir, URL_SUBMISSIONS_PAGE.format(name=page),
                       json.dumps(_columns(page_filings)).encode(), day)


def seed_tickers(cache_dir: Path, entries: list[tuple[int, str, str]], day: str = "2026-10-21"):
    seed_cache(cache_dir, URL_TICKERS, tickers_payload(entries), day)


# ---- a synthetic company: Acme Corp, fiscal year ending 30 September ----------------------

ACME_CIK = 999999
FY_END = {2019: "2019-09-30", 2020: "2020-09-30", 2021: "2021-09-30"}
FY_START = {2019: "2018-10-01", 2020: "2019-10-01", 2021: "2020-10-01"}
ACCN = {2019: "0000999999-19-000001", 2020: "0000999999-20-000001", 2021: "0000999999-21-000001"}
FILED = {2019: "2019-11-01", 2020: "2020-11-01", 2021: "2021-11-01"}
M = 1_000_000
# year -> (revenue, cost of sales, gross profit, assets, liabilities, equity, CFO, CFI, CFF, fx)
ACME = {
    2019: (100 * M, 60 * M, 40 * M, 500 * M, 300 * M, 200 * M, 30 * M, -10 * M, -15 * M, 0),
    2020: (110 * M, 66 * M, 44 * M, 520 * M, 310 * M, 210 * M, 33 * M, -11 * M, -16 * M, 0),
    2021: (120 * M, 72 * M, 48 * M, 560 * M, 330 * M, 230 * M, 36 * M, -12 * M, -17 * M, 1 * M),
}


def acme_rows(*, break_balance: bool = False, lease_conflict: bool = False
              ) -> list[dict[str, Any]]:
    """Every 10-K reports its own year and the earlier comparatives, all stamped with its fy."""
    rows: list[dict[str, Any]] = []
    for filing_year in (2019, 2020, 2021):
        for year in (y for y in (2019, 2020, 2021) if y <= filing_year):
            rev, cos, gp, assets, liab, eq, cfo, cfi, cff, fx = ACME[year]
            if break_balance and year == 2021 and filing_year == 2021:
                eq -= 25 * M  # the balance sheet no longer balances
            common = dict(accn=ACCN[filing_year], fy=filing_year, filed=FILED[filing_year])
            flows = {"Revenues": rev, "CostOfRevenue": cos, "GrossProfit": gp,
                     "NetCashProvidedByUsedInOperatingActivities": cfo,
                     "NetCashProvidedByUsedInInvestingActivities": cfi,
                     "NetCashProvidedByUsedInFinancingActivities": cff,
                     "PaymentsToAcquirePropertyPlantAndEquipment": 8 * M}
            for concept, val in flows.items():
                rows.append(dict(concept=concept, unit="USD", start=FY_START[year],
                                 end=FY_END[year], val=val, **common))
            instants = {"Assets": assets, "Liabilities": liab, "StockholdersEquity": eq,
                        "LiabilitiesAndStockholdersEquity": assets}
            for concept, val in instants.items():
                rows.append(dict(concept=concept, unit="USD", end=FY_END[year], val=val,
                                 **common))
    if lease_conflict:  # two synonyms of the same rank disagree in the last report
        for concept, val in (("CapitalLeaseObligationsCurrent", 10 * M),
                             ("FinanceLeaseLiabilityCurrent", 12 * M)):
            rows.append(dict(concept=concept, unit="USD", end=FY_END[2021], val=val,
                             accn=ACCN[2021], fy=2021, filed=FILED[2021]))
    return rows


def acme_interim_rows() -> list[dict[str, Any]]:
    """Two 10-Qs of fiscal 2022, filed after the FY2021 10-K: Q1, and Q3 (which tags the quarter
    AND the nine months, each against its prior-year period). Never real figures."""
    rows = []

    def add(concept, start, end, val, accn, filed, fp):
        rows.append(dict(concept=concept, unit="USD", end=end, val=val, accn=accn, fy=2022,
                         filed=filed, fp=fp, form="10-Q", **({"start": start} if start else {})))

    q1 = ("0000999999-22-000001", "2022-02-01", "Q1")
    add("Revenues", "2021-10-01", "2021-12-31", 31 * M, *q1)
    add("Revenues", "2020-10-01", "2020-12-31", 28 * M, *q1)
    add("Assets", None, "2021-12-31", 570 * M, *q1)
    add("Assets", None, "2021-09-30", 560 * M, *q1)  # the year-end balance, repeated: not interim
    q3 = ("0000999999-22-000003", "2022-08-01", "Q3")
    add("Revenues", "2022-04-01", "2022-06-30", 33 * M, *q3)
    add("Revenues", "2021-10-01", "2022-06-30", 94 * M, *q3)
    add("Revenues", "2021-04-01", "2021-06-30", 30 * M, *q3)
    add("Revenues", "2020-10-01", "2021-06-30", 85 * M, *q3)
    add("Assets", None, "2022-06-30", 600 * M, *q3)
    return rows


ACME_FILINGS = [
    {"accessionNumber": ACCN[y], "filingDate": FILED[y], "reportDate": FY_END[y], "form": "10-K",
     "primaryDocument": f"acme-{FY_END[y].replace('-', '')}.htm"} for y in (2019, 2020, 2021)]


def acme_document_url(year: int) -> str:
    return (f"https://www.sec.gov/Archives/edgar/data/{ACME_CIK}/"
            f"{ACCN[year].replace('-', '')}/acme-{FY_END[year].replace('-', '')}.htm")


def acme_html(year: int, *, inline: bool = True) -> bytes:
    """A tiny 10-K: one section heading and, in inline XBRL, one extension fact (FY2021 only)."""
    ext = ""
    if inline:  # every inline filing tags standard facts too; only FY2021 has an extension
        ext = '<ix:nonFraction name="us-gaap:Revenues" contextRef="FY" unitRef="usd">1</ix:nonFraction>'
    if inline and year == 2021:
        ext += ('<ix:nonFraction name="acme:SubscriptionRevenue" contextRef="FY" unitRef="usd" '
                'scale="6">33</ix:nonFraction>')
    resources = ""
    if inline:
        resources = (
            '<ix:header><ix:resources><xbrli:context id="FY"><xbrli:entity>'
            '<xbrli:identifier scheme="x">1</xbrli:identifier></xbrli:entity><xbrli:period>'
            f'<xbrli:startDate>{FY_START[year]}</xbrli:startDate><xbrli:endDate>{FY_END[year]}'
            '</xbrli:endDate></xbrli:period></xbrli:context><xbrli:unit id="usd"><xbrli:measure>'
            'iso4217:USD</xbrli:measure></xbrli:unit></ix:resources></ix:header>')
    return (
        '<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml" '
        'xmlns:ix="http://www.xbrl.org/2013/inlineXBRL" xmlns:xbrli="http://www.xbrl.org/2003/'
        'instance" xmlns:acme="http://acme.example/x"><body>' + resources +
        f"<h2>Item 1A. Risk Factors</h2><p>Fiscal {year}. {ext}</p></body></html>").encode()


def seed_acme(cache_dir: Path, *, break_balance: bool = False, inline: bool = True,
              sic: str = "3571", interim: bool = False, lease_conflict: bool = False,
              ticker: str = "ACME", extra_tickers: tuple[str, ...] = ()) -> None:
    seed_tickers(cache_dir, [(ACME_CIK, ticker, "Acme Corp"),
                             *((ACME_CIK, t, "Acme Corp") for t in extra_tickers),
                             (111, "OTHR", "Other Co")])
    seed_sec(cache_dir, cik=ACME_CIK, name="Acme Corp", ticker=ticker, sic=sic,
             facts=facts_payload(ACME_CIK, "Acme Corp",
                                 acme_rows(break_balance=break_balance,
                                           lease_conflict=lease_conflict)
                                 + (acme_interim_rows() if interim else [])),
             filings=ACME_FILINGS, extra_tickers=extra_tickers)
    for year in (2019, 2020, 2021):
        seed_cache(cache_dir, acme_document_url(year), acme_html(year, inline=inline),
                   "2026-10-21")
```

Fichero `tests/test_sec_client.py`:

```python
import json
from datetime import date
from decimal import Decimal

import pytest

from valor.http import CachedFetcher, FetchError, cache_key, seed_cache
from valor.sec.client import (
    ANNUAL_FORMS,
    URL_FACTS,
    URL_SUBMISSIONS,
    URL_SUBMISSIONS_PAGE,
    URL_TICKERS,
    Filing,
    SecClient,
    UnsupportedQuery,
    document_url,
    is_financial_sic,
    pad_cik,
)
from valor.sec.facts import RawFact, parse_companyfacts

from factories import facts_payload, seed_sec, seed_tickers

FILINGS = [
    {"accessionNumber": "0000999999-23-000001", "filingDate": "2023-11-01",
     "reportDate": "2023-09-30", "form": "10-K", "primaryDocument": "acme-20230930.htm"},
    {"accessionNumber": "0000999999-23-000002", "filingDate": "2023-11-15",
     "reportDate": "2023-09-30", "form": "10-K/A", "primaryDocument": "acme-20230930a.htm"},
    {"accessionNumber": "0000999999-23-000003", "filingDate": "2023-08-01",
     "reportDate": "2023-06-30", "form": "10-Q", "primaryDocument": "q.htm"},
]


@pytest.fixture
def client(tmp_path):
    seed_tickers(tmp_path, [(999999, "ACME", "Acme Corp"), (111, "GOOGL", "Alphabet Inc."),
                            (111, "GOOG", "Alphabet Inc."), (222, "ACMEB", "Acme Bank Holdings")])
    rows = [{"concept": "Revenues", "unit": "USD", "start": "2022-10-01", "end": "2023-09-30",
             "val": 1000, "accn": "0000999999-23-000001", "fy": 2023, "filed": "2023-11-01"}]
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", rows), filings=FILINGS)
    return SecClient(CachedFetcher(tmp_path, offline=True))


def test_exact_ticker_wins_over_name_matches(client):
    [c] = client.candidates("acme")
    assert (c.cik, c.name) == ("0000999999", "Acme Corp")


def test_a_name_shared_by_two_companies_returns_both_and_picks_neither(tmp_path):
    seed_tickers(tmp_path, [(1, "AAA", "Northern Holdings One"), (2, "BBB", "Northern Holdings Two"),
                            (3, "CCC", "Southern Mining")])
    client = SecClient(CachedFetcher(tmp_path, offline=True))
    assert [c.cik for c in client.candidates("northern holdings")] == ["0000000001", "0000000002"]
    assert [c.name for c in client.candidates("holdings two")] == ["Northern Holdings Two"]
    assert client.candidates("zzz") == []


def test_a_ticker_that_is_also_part_of_another_name_is_still_the_exact_ticker(client):
    assert [c.name for c in client.candidates("ACME")] == ["Acme Corp"]  # not Acme Bank Holdings


def test_share_class_tickers_resolve_whatever_way_the_class_is_written(tmp_path):
    # The SEC writes Berkshire's classes as BRK-A and BRK-B; people type BRK.B.
    seed_tickers(tmp_path, [(1067983, "BRK-B", "BERKSHIRE HATHAWAY INC"),
                            (1067983, "BRK-A", "BERKSHIRE HATHAWAY INC"),
                            (5, "BRK", "Brook Holdings")])
    client = SecClient(CachedFetcher(tmp_path, offline=True))
    for typed in ("BRK.B", "brk.b", "BRK-B", "BRK B", "BRK/B", "BRK.A"):
        [c] = client.candidates(typed)
        assert (c.cik, set(c.tickers)) == ("0001067983", {"BRK-A", "BRK-B"}), typed
    assert [c.cik for c in client.candidates("BRK")] == ["0000000005"]


def test_a_cik_is_accepted_padded_or_not(client):
    assert [c.cik for c in client.candidates("999999")] == ["0000999999"]
    assert [c.cik for c in client.candidates("0000999999")] == ["0000999999"]


def test_one_candidate_per_cik_with_all_its_tickers(client):
    [c] = client.candidates("alphabet")
    assert c.tickers == ("GOOGL", "GOOG")


def test_isin_is_refused_with_a_clear_message(client):
    with pytest.raises(UnsupportedQuery, match="ISIN"):
        client.candidates("ES0148396007")


def test_submissions_annual_filings_exclude_amendments_and_quarterlies(client):
    sub = client.submissions("999999")
    assert sub.sic == "3571" and sub.name == "Acme Corp"
    [f] = sub.annual_filings()
    assert f.accession == "0000999999-23-000001" and f.report_date == date(2023, 9, 30)
    assert document_url(sub.cik, f) == (
        "https://www.sec.gov/Archives/edgar/data/999999/000099999923000001/acme-20230930.htm")


ARCHIVED = [{"accessionNumber": "0000999999-15-000001", "filingDate": "2015-11-01",
             "reportDate": "2015-09-30", "form": "10-K", "primaryDocument": "acme-20150930.htm"}]


def test_submissions_follow_the_archive_pages_to_older_annual_reports(tmp_path):
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS,
             archive={"CIK0000999999-submissions-001.json": ARCHIVED})
    sub = SecClient(CachedFetcher(tmp_path, offline=True)).submissions("999999")
    assert [f.report_date.year for f in sub.annual_filings()] == [2015, 2023]
    assert sub.unavailable == ()


def test_an_archive_page_that_cannot_be_read_is_reported_and_the_recent_filings_still_count(
        tmp_path):
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS,
             archive={"CIK0000999999-submissions-001.json": None})
    sub = SecClient(CachedFetcher(tmp_path, offline=True)).submissions("999999")
    assert [f.report_date.year for f in sub.annual_filings()] == [2023]
    [why] = sub.unavailable
    assert why.startswith("source_unavailable:") and "submissions-001" in why


def test_pad_cik_and_financial_sic():
    assert pad_cik(320193) == "0000320193"
    assert is_financial_sic("6021") and is_financial_sic(6798) and is_financial_sic("6331")
    assert not is_financial_sic("3571") and not is_financial_sic(None) and not is_financial_sic("")
    assert not is_financial_sic("5999") and not is_financial_sic("6800")


def test_parse_companyfacts_keeps_filing_attributes_and_exact_decimals(client):
    name, facts, fetched_on = client.companyfacts("999999")
    assert fetched_on == date(2026, 10, 21)
    assert name == "Acme Corp" and len(facts) == 1
    f = facts[0]
    assert f.concept == "us-gaap:Revenues" and str(f.value) == "1000"
    assert f.fy == 2023 and f.form == "10-K" and f.start == date(2022, 10, 1)


def test_parse_companyfacts_ignores_non_standard_taxonomies():
    body = (b'{"entityName":"X","facts":{"srt":{"A":{"units":{"USD":[{"end":"2023-09-30",'
            b'"val":1,"accn":"a","fy":2023,"fp":"FY","form":"10-K","filed":"2023-11-01"}]}}}}}')
    assert parse_companyfacts(body)[1] == []


def test_a_refusal_on_an_archive_page_stops_the_pagination(tmp_path):
    pages = [f"CIK0000999999-submissions-00{i}.json" for i in (1, 2, 3)]
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS,
             archive={p: None for p in pages})
    calls = []

    def transport(url, headers):
        calls.append(url)
        return 403, b"denied"

    fetcher = CachedFetcher(tmp_path, transport=transport, today=lambda: date(2026, 10, 21),
                            sleep=lambda s: None)
    sub = SecClient(fetcher).submissions("999999")
    assert calls == [URL_SUBMISSIONS_PAGE.format(name=pages[0])]
    assert [f.report_date.year for f in sub.annual_filings()] == [2023]
    assert len(sub.unavailable) == 3
    assert all(u.startswith("source_unavailable:") for u in sub.unavailable)
    assert [any(p in u for u in sub.unavailable) for p in pages] == [True] * 3


# ---- round 1: wrong shapes, unreadable content, field mapping, pagination, small edges ----

CIK = "0000999999"
PAGE1, PAGE2, PAGE3 = (f"CIK0000999999-submissions-00{i}.json" for i in (1, 2, 3))
DAY = "2026-10-21"
WRONG_ANY = [b"[]", b"null", b'"x"', b"42"]


def _client(tmp_path):
    return SecClient(CachedFetcher(tmp_path, offline=True))


def _sub_json(**over):
    body = {"cik": "999999", "name": "Acme Corp", "tickers": ["ACME"], "sic": "3571",
            "sicDescription": "x", "filings": {"recent": {
                "accessionNumber": [], "filingDate": [], "reportDate": [], "form": [],
                "primaryDocument": []}, "files": []}}
    for key, value in over.items():
        if key == "files":
            body["filings"]["files"] = value
        elif value is ...:
            del body[key]
        else:
            body[key] = value
    return json.dumps(body).encode()


@pytest.mark.parametrize("body", WRONG_ANY + [b'{"a": 1}', b'{"1": []}', b'{"1": {"cik_str": 1}}'])
def test_a_wrongly_shaped_ticker_table_is_a_fetch_error(tmp_path, body):
    seed_cache(tmp_path, URL_TICKERS, body, DAY)
    with pytest.raises(FetchError, match="cache entry"):
        _client(tmp_path).candidates("acme")


@pytest.mark.parametrize("body", WRONG_ANY + [
    _sub_json(name=...), _sub_json(name=None), _sub_json(files=None), _sub_json(files=[{}]),
    _sub_json(files=["x"]), _sub_json(tickers=None), _sub_json(tickers=[1]),
    b'{"name": "A", "filings": []}', b'{"name": "A", "filings": {"recent": []}}'])
def test_wrongly_shaped_submissions_are_a_fetch_error(tmp_path, body):
    seed_cache(tmp_path, URL_SUBMISSIONS.format(cik=CIK), body, DAY)
    with pytest.raises(FetchError, match="cache entry"):
        _client(tmp_path).submissions("999999")


@pytest.mark.parametrize("body", WRONG_ANY + [b'{"accessionNumber": []}'])
def test_a_wrongly_shaped_archive_page_is_reported_not_raised(tmp_path, body):
    seed_cache(tmp_path, URL_SUBMISSIONS.format(cik=CIK), _sub_json(files=[{"name": PAGE1}]), DAY)
    seed_cache(tmp_path, URL_SUBMISSIONS_PAGE.format(name=PAGE1), body, DAY)
    sub = _client(tmp_path).submissions("999999")
    [why] = sub.unavailable
    assert why.startswith("source_unavailable:") and PAGE1 in why


@pytest.mark.parametrize("body", WRONG_ANY + [
    b'{"facts": []}', b'{"facts": null}', b'{"facts": {"us-gaap": []}}',
    b'{"facts": {"us-gaap": {"A": []}}}', b'{"facts": {"us-gaap": {"A": {"units": []}}}}',
    b'{"facts": {"us-gaap": {"A": {"units": {"USD": [{}]}}}}}',
    b'{"facts": {"us-gaap": {"A": {"units": {"USD": [1]}}}}}'])
def test_wrongly_shaped_companyfacts_are_a_fetch_error(tmp_path, body):
    seed_cache(tmp_path, URL_FACTS.format(cik=CIK), body, DAY)
    with pytest.raises(FetchError, match="cache entry"):
        _client(tmp_path).companyfacts("999999")


KINDS = {
    "tickers": (URL_TICKERS, lambda c: c.candidates("acme")),
    "submissions": (URL_SUBMISSIONS.format(cik=CIK), lambda c: c.submissions("999999")),
    "facts": (URL_FACTS.format(cik=CIK), lambda c: c.companyfacts("999999")),
}


@pytest.mark.parametrize("kind", KINDS)
def test_a_truncated_body_names_the_url_and_the_frozen_entry_offline(tmp_path, kind):
    url, call = KINDS[kind]
    seed_cache(tmp_path, url, b'{"a": ', DAY)
    with pytest.raises(FetchError) as info:
        call(_client(tmp_path))
    message = str(info.value)
    assert url in message and "cache entry" in message and str(tmp_path) in message
    assert "frozen" in message and "retry" not in message


@pytest.mark.parametrize("kind", KINDS)
def test_a_truncated_body_online_advises_deleting_the_entry(tmp_path, kind):
    url, call = KINDS[kind]
    seed_cache(tmp_path, url, b'{"a": ', DAY)
    fetcher = CachedFetcher(tmp_path, today=lambda: date(2026, 10, 21))
    with pytest.raises(FetchError) as info:
        call(SecClient(fetcher))
    message = str(info.value)
    assert url in message and "cache entry" in message and str(tmp_path) in message
    assert "delete" in message and "retry" in message and "frozen" not in message


def test_a_truncated_archive_page_is_reported_with_its_cache_entry(tmp_path):
    seed_cache(tmp_path, URL_SUBMISSIONS.format(cik=CIK), _sub_json(files=[{"name": PAGE1}]), DAY)
    seed_cache(tmp_path, URL_SUBMISSIONS_PAGE.format(name=PAGE1), b'{"a": ', DAY)
    [why] = _client(tmp_path).submissions("999999").unavailable
    assert PAGE1 in why and "cache entry" in why


def test_decimal_values_keep_their_exact_text():
    body = (b'{"entityName":"X","facts":{"us-gaap":{"A":{"units":{"USD":[{"end":"2023-09-30",'
            b'"val":0.07,"accn":"a","fy":2023,"fp":"FY","form":"10-K","filed":"2023-11-01"}]}}}}}')
    [fact] = parse_companyfacts(body)[1]
    assert str(fact.value) == "0.07"


def test_every_raw_fact_field_is_mapped_and_fy_is_the_reports_not_the_end_year():
    body = json.dumps({"entityName": "X", "facts": {
        "ifrs-full": {"Revenue": {"units": {"EUR": [
            {"start": "2021-01-01", "end": "2021-12-31", "val": 5, "accn": "0001-22-000001",
             "fy": 2022, "fp": "FY", "form": "20-F", "filed": "2022-03-01"}]}}},
        "dei": {"EntityPublicFloat": {"units": {"shares": [
            {"end": "2021-06-30", "val": 7, "accn": "0001-22-000002", "fy": 2022, "fp": "Q2",
             "form": "10-Q", "filed": "2022-02-02"}]}}}}}).encode()
    name, facts = parse_companyfacts(body)
    assert name == "X"
    assert facts == [
        RawFact("ifrs-full:Revenue", "EUR", date(2021, 1, 1), date(2021, 12, 31), Decimal(5),
                "0001-22-000001", "20-F", date(2022, 3, 1), 2022, "FY"),
        RawFact("dei:EntityPublicFloat", "shares", None, date(2021, 6, 30), Decimal(7),
                "0001-22-000002", "10-Q", date(2022, 2, 2), 2022, "Q2")]


def test_fetched_on_is_the_cache_entry_date_not_today(tmp_path):
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS, day="2026-09-15")
    assert _client(tmp_path).submissions("999999").fetched_on == date(2026, 9, 15)


def test_an_unreadable_archive_page_does_not_hide_the_next_one(tmp_path):
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS,
             archive={PAGE1: None, PAGE2: ARCHIVED})
    sub = _client(tmp_path).submissions("999999")
    assert [f.report_date.year for f in sub.annual_filings()] == [2015, 2023]
    [why] = sub.unavailable
    assert PAGE1 in why


def test_a_refusal_on_the_second_page_keeps_the_first_and_does_not_request_the_third(tmp_path):
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS,
             archive={PAGE1: ARCHIVED, PAGE2: None, PAGE3: None})
    calls = []

    def transport(url, headers):
        calls.append(url)
        return 429, b""

    fetcher = CachedFetcher(tmp_path, transport=transport, today=lambda: date(2026, 10, 21),
                            sleep=lambda s: None)
    sub = SecClient(fetcher).submissions("999999")
    assert calls == [URL_SUBMISSIONS_PAGE.format(name=PAGE2)]
    assert [f.report_date.year for f in sub.annual_filings()] == [2015, 2023]
    assert len(sub.unavailable) == 2
    assert PAGE2 in sub.unavailable[0] and PAGE3 in sub.unavailable[1]


@pytest.mark.parametrize("sic", ["6000", "6512", "6799", 6000, 6799])
def test_financial_sic_inside_the_block(sic):
    assert is_financial_sic(sic)


@pytest.mark.parametrize("sic", ["5999", "6800", 6800])
def test_financial_sic_outside_the_block(sic):
    assert not is_financial_sic(sic)


def test_the_annual_forms_are_exactly_these():
    assert ANNUAL_FORMS == ("10-K", "10-K405", "10-KT", "20-F", "40-F")


@pytest.mark.parametrize("form,annual", [
    ("10-K", True), ("10-K405", True), ("10-KT", True), ("20-F", True), ("40-F", True),
    ("10-K/A", False), ("10-Q", False), ("8-K", False), ("20-F/A", False)])
def test_which_forms_are_annual_reports(form, annual):
    assert Filing("a", form, date(2023, 1, 1), None, "d.htm").is_annual is annual


def test_a_superscript_digit_is_not_a_cik_and_does_not_crash(client):
    assert client.candidates("\u00b2") == []


def test_a_lowercase_isin_is_refused_too(client):
    with pytest.raises(UnsupportedQuery, match="ISIN"):
        client.candidates("es0148396007")


# ---- round 2: leaf types, exact paths, column lengths, small edges ----

def _sub_obj(**over):
    return json.loads(_sub_json(**over))


def _with_recent(**cols):
    base = {"accessionNumber": ["a-1"], "filingDate": ["2023-11-01"], "reportDate": ["2023-09-30"],
            "form": ["10-K"], "primaryDocument": ["a.htm"]}
    base.update(cols)
    body = _sub_obj()
    body["filings"]["recent"] = base
    return json.dumps(body).encode()


@pytest.mark.parametrize("body", [
    b'{"1": {"cik_str": 1, "ticker": null, "title": "A"}}',
    b'{"1": {"cik_str": 1, "ticker": 5, "title": "A"}}',
    b'{"1": {"cik_str": 1, "ticker": "A", "title": null}}',
    b'{"1": {"cik_str": 1, "ticker": "A", "title": 7}}'])
def test_ticker_table_leaves_must_be_text(tmp_path, body):
    seed_cache(tmp_path, URL_TICKERS, body, DAY)
    with pytest.raises(FetchError, match="cache entry"):
        _client(tmp_path).candidates("acme")


@pytest.mark.parametrize("body", [
    _with_recent(accessionNumber=[None]), _with_recent(accessionNumber=[5]),
    _with_recent(form=[None]), _with_recent(form=[10]),
    _with_recent(primaryDocument=[None]), _with_recent(primaryDocument=[3]),
    _sub_json(sic=3571), _sub_json(sic="abc"), _sub_json(sic=["3571"]),
    _sub_json(files=[{"name": None}]), _sub_json(files={}), _sub_json(files=""),
    _sub_json(tickers="ACME")])
def test_submissions_leaves_must_have_the_right_type(tmp_path, body):
    seed_cache(tmp_path, URL_SUBMISSIONS.format(cik=CIK), body, DAY)
    with pytest.raises(FetchError, match="cache entry"):
        _client(tmp_path).submissions("999999")


@pytest.mark.parametrize("column", ["filingDate", "reportDate", "form", "primaryDocument"])
def test_a_column_of_another_length_is_a_fetch_error(tmp_path, column):
    cols = {"filingDate": ["2023-11-01"] * 2, "reportDate": ["2023-09-30"] * 2,
            "form": ["10-K"] * 2, "primaryDocument": ["a.htm"] * 2}
    cols = {column: cols[column]}
    seed_cache(tmp_path, URL_SUBMISSIONS.format(cik=CIK), _with_recent(**cols), DAY)
    with pytest.raises(FetchError, match="differ in length"):
        _client(tmp_path).submissions("999999")


def _fact(**over):
    row = {"end": "2023-09-30", "val": 1, "accn": "a", "fy": 2023, "fp": "FY", "form": "10-K",
           "filed": "2023-11-01"}
    row.update(over)
    return json.dumps({"entityName": "X", "facts": {"us-gaap": {"A": {"units": {
        "USD": [row]}}}}}).encode()


@pytest.mark.parametrize("body", [
    _fact(accn=None), _fact(accn=5), _fact(form=None), _fact(form=10), _fact(val="abc"),
    json.dumps({"entityName": None, "facts": {}}).encode(),
    json.dumps({"entityName": 5, "facts": {}}).encode()])
def test_companyfacts_leaves_must_have_the_right_type(tmp_path, body):
    seed_cache(tmp_path, URL_FACTS.format(cik=CIK), body, DAY)
    with pytest.raises(FetchError, match="cache entry"):
        _client(tmp_path).companyfacts("999999")


@pytest.mark.parametrize("kind", KINDS)
def test_the_unusable_message_carries_the_exact_cache_body_path(tmp_path, kind):
    url, call = KINDS[kind]
    seed_cache(tmp_path, url, b'{"a": ', DAY)
    with pytest.raises(FetchError) as info:
        call(_client(tmp_path))
    assert str(tmp_path / f"{cache_key(url)}.body") in str(info.value)


def test_the_archive_page_message_carries_the_exact_cache_body_path(tmp_path):
    seed_cache(tmp_path, URL_SUBMISSIONS.format(cik=CIK), _sub_json(files=[{"name": PAGE1}]), DAY)
    url = URL_SUBMISSIONS_PAGE.format(name=PAGE1)
    seed_cache(tmp_path, url, b'{"a": ', DAY)
    [why] = _client(tmp_path).submissions("999999").unavailable
    assert str(tmp_path / f"{cache_key(url)}.body") in why


def test_an_arabic_indic_digit_is_not_a_cik(tmp_path):
    seed_tickers(tmp_path, [(3, "THREE", "Three Co")])
    assert _client(tmp_path).candidates("\u0663") == []


def test_submissions_keep_the_registrants_tickers_and_sic_description(tmp_path):
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS,
             extra_tickers=("ACMEB",))
    sub = _client(tmp_path).submissions("999999")
    assert sub.tickers == ("ACME", "ACMEB") and sub.sic_description == "synthetic"
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_sec_client.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.sec.client'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/sec/client.py`:

```python
"""SEC EDGAR access: ticker index, submissions and company facts, all through the cache."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, TypeVar

from valor.http import CachedFetcher, Fetched, FetchError, SourceRefused, cache_key
from valor.sec.facts import RawFact, parse_companyfacts
from valor.tickers import ticker_key

T = TypeVar("T")

URL_TICKERS = "https://www.sec.gov/files/company_tickers.json"
URL_SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik}.json"
URL_SUBMISSIONS_PAGE = "https://data.sec.gov/submissions/{name}"
URL_FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
URL_DOCUMENT = "https://www.sec.gov/Archives/edgar/data/{cik_int}/{accession_nodash}/{document}"

ANNUAL_FORMS = ("10-K", "10-K405", "10-KT", "20-F", "40-F")
_ISIN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


class UnsupportedQuery(ValueError):
    """The query kind is not resolvable by the SEC adapter."""


def pad_cik(cik: int | str) -> str:
    return f"{int(cik):010d}"


def is_financial_sic(sic: str | int | None) -> bool:
    """Banks, brokers, asset managers, insurers, REITs and other investment vehicles.

    The whole 6000-6799 block is out of scope in phase 1; 65xx real-estate operators are
    included on purpose until phase 3 decides about them.
    """
    if sic in (None, ""):
        return False
    return 6000 <= int(sic) <= 6799


@dataclass(frozen=True)
class CompanyMatch:
    cik: str  # 10 digits
    name: str
    tickers: tuple[str, ...]


@dataclass(frozen=True)
class Filing:
    accession: str
    form: str
    filed: date
    report_date: date | None
    primary_document: str

    @property
    def is_annual(self) -> bool:
        return self.form in ANNUAL_FORMS  # amendments (10-K/A) are not annual reports


@dataclass(frozen=True)
class Submissions:
    cik: str
    name: str
    tickers: tuple[str, ...]
    sic: str | None
    sic_description: str | None
    filings: tuple[Filing, ...]
    fetched_on: date
    # Archive pages (older filings) that could not be read: said in the run, never silent.
    unavailable: tuple[str, ...] = ()

    def annual_filings(self) -> list[Filing]:
        return sorted((f for f in self.filings if f.is_annual), key=lambda f: f.filed)


def document_url(cik: str, filing: Filing) -> str:
    return URL_DOCUMENT.format(
        cik_int=int(cik),
        accession_nodash=filing.accession.replace("-", ""),
        document=filing.primary_document,
    )


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _filings(block: dict[str, list[Any]]) -> list[Filing]:
    for column in ("form", "filingDate", "reportDate", "primaryDocument"):
        if len(block[column]) != len(block["accessionNumber"]):
            raise ValueError(f"column {column} and accessionNumber differ in length")
    out = []
    for column in ("accessionNumber", "form", "primaryDocument"):
        if not all(isinstance(v, str) for v in block[column]):
            raise TypeError(f"column {column} holds a value that is not text")
    for i, accession in enumerate(block["accessionNumber"]):
        out.append(Filing(
            accession=accession, form=block["form"][i], filed=date.fromisoformat(block["filingDate"][i]),
            report_date=_date(block["reportDate"][i] or None),
            primary_document=block["primaryDocument"][i],
        ))
    return out


class SecClient:
    def __init__(self, fetcher: CachedFetcher):
        self.fetcher = fetcher

    def _load(self, url: str, parse: Callable[[bytes], T]) -> tuple[T, Fetched]:
        """Fetch through the cache and parse. A truncated or oddly shaped body is a FetchError
        that names the cache entry, never a traceback."""
        got = self.fetcher.get(url)
        try:
            return parse(got.body), got
        except (ValueError, KeyError, IndexError, TypeError, AttributeError,
                ArithmeticError) as exc:
            entry = self.fetcher.cache_dir / f"{cache_key(url)}.body"
            what = f"{url}: the response is unusable ({type(exc).__name__}: {exc}); cache entry "
            if self.fetcher.offline:  # nothing is deleted here: this is only the advice
                raise FetchError(f"{what}{entry} (fetched {got.fetched_on}) is a frozen entry "
                                 "and is unusable") from exc
            raise FetchError(f"{what}{entry} (fetched {got.fetched_on}): delete it and retry"
                             ) from exc

    def candidates(self, query: str) -> list[CompanyMatch]:
        """Resolve a ticker, a CIK or a name. More than one result means ambiguity: never pick."""
        q = query.strip()
        if _ISIN.match(q.upper()):
            raise UnsupportedQuery("ISIN lookup is not available yet; use a ticker or a name")
        by_cik, _ = self._load(URL_TICKERS, _index_tickers)
        chosen: list[str] = []
        if q.isdecimal() and q.isascii():
            chosen = [c for c in by_cik if int(c) == int(q)]
        if not chosen:
            wanted = ticker_key(q)
            chosen = [c for c, e in by_cik.items()
                      if wanted in (ticker_key(t) for t in e["tickers"])]
        if not chosen:
            words = q.casefold().split()
            chosen = [c for c, e in by_cik.items()
                      if words and all(w in e["name"].casefold() for w in words)]
        return [CompanyMatch(c, by_cik[c]["name"], tuple(by_cik[c]["tickers"]))
                for c in sorted(chosen, key=lambda c: (len(by_cik[c]["name"]), c))]

    def submissions(self, cik: str) -> Submissions:
        cik = pad_cik(cik)
        (head, filings, pages), first = self._load(URL_SUBMISSIONS.format(cik=cik),
                                                   _parse_submissions)
        unavailable = []
        for i, extra in enumerate(pages):
            url = URL_SUBMISSIONS_PAGE.format(name=extra)
            try:
                page, _ = self._load(url, _parse_page)
            except SourceRefused as exc:  # the source said stop: do not request the rest
                unavailable.append(f"source_unavailable:{exc}")
                unavailable.extend(
                    f"source_unavailable:{URL_SUBMISSIONS_PAGE.format(name=rest)}: "
                    "not requested after the source refused an earlier page"
                    for rest in pages[i + 1:])
                break
            except FetchError as exc:  # older filings are missing; the recent ones still count
                unavailable.append(f"source_unavailable:{exc}")
                continue
            filings.extend(page)
        return Submissions(
            cik=cik, name=head["name"], tickers=head["tickers"], sic=head["sic"],
            sic_description=head["sic_description"],
            filings=tuple(filings), fetched_on=first.fetched_on, unavailable=tuple(unavailable),
        )

    def companyfacts(self, cik: str) -> tuple[str, list[RawFact], date]:
        """(entity name, raw facts, date fetched)."""
        (name, facts), got = self._load(URL_FACTS.format(cik=pad_cik(cik)), parse_companyfacts)
        return name, facts, got.fetched_on


def _index_tickers(body: bytes) -> dict[str, dict[str, Any]]:
    by_cik: dict[str, dict[str, Any]] = {}
    for row in json.loads(body).values():
        if not isinstance(row["ticker"], str) or not isinstance(row["title"], str):
            raise TypeError("a ticker or a company title is not text")
        entry = by_cik.setdefault(pad_cik(row["cik_str"]), {"name": row["title"], "tickers": []})
        entry["tickers"].append(row["ticker"])
    return by_cik


def _parse_submissions(body: bytes) -> tuple[dict[str, Any], list[Filing], list[str]]:
    """Validate the whole payload here: (header fields, recent filings, archive page names)."""
    data = json.loads(body)
    if not isinstance(data, dict):
        raise TypeError(f"expected a JSON object, got {type(data).__name__}")
    name = data["name"]
    tickers = data.get("tickers", [])
    files = data["filings"].get("files", [])
    if not isinstance(name, str):
        raise TypeError("the registrant name is not text")
    if not isinstance(tickers, list) or not all(isinstance(t, str) for t in tickers):
        raise TypeError("the tickers are not a list of text")
    if not isinstance(files, list):
        raise TypeError("the archive page list is not a list")
    pages = [f["name"] for f in files]
    if not all(isinstance(n, str) for n in pages):
        raise TypeError("an archive page name is not text")
    sic = data.get("sic") or None
    if sic is not None and not (isinstance(sic, str) and sic.isascii() and sic.isdecimal()):
        raise TypeError(f"the SIC code {sic!r} is not a numeric string")
    head = {"name": name, "tickers": tuple(tickers), "sic": sic,
            "sic_description": data.get("sicDescription") or None}
    return head, _filings(data["filings"]["recent"]), pages


def _parse_page(body: bytes) -> list[Filing]:
    return _filings(json.loads(body))
```

Fichero `src/valor/sec/facts.py`:

```python
"""Parse SEC ``companyfacts`` into flat raw facts. No interpretation happens here."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

TAXONOMIES = ("us-gaap", "ifrs-full", "dei")

# The ONE definition of "standard taxonomy" (everything else is a company extension). By prefix
# for ``companyfacts`` concepts (their prefix is the taxonomy), and by namespace URI for inline
# XBRL, where a document may bind any prefix to any namespace.
STANDARD_PREFIXES = frozenset({
    "us-gaap", "ifrs-full", "dei", "srt", "ecd", "cyd", "invest", "country", "currency", "stpr",
    "exch", "naics", "sic", "utr",
})
STANDARD_NAMESPACE_ROOTS = (
    "http://fasb.org/", "http://xbrl.sec.gov/", "http://xbrl.ifrs.org/taxonomy/",
    "http://www.xbrl.org/", "https://fasb.org/", "https://xbrl.sec.gov/",
    "https://xbrl.ifrs.org/taxonomy/",
)


def is_standard_concept(concept: str) -> bool:
    return concept.split(":", 1)[0] in STANDARD_PREFIXES


@dataclass(frozen=True)
class RawFact:
    concept: str  # qualified: "us-gaap:Revenues"
    unit: str  # "USD", "shares", "USD/shares"...
    start: date | None  # None for instants
    end: date
    value: Decimal
    accession: str
    form: str
    filed: date
    fy: int | None  # describes the FILING, not the fact: never used as the fact's year
    fp: str | None


def parse_companyfacts(body: bytes) -> tuple[str, list[RawFact]]:
    """Return (entity name, facts) for the standard taxonomies in the payload."""
    data = json.loads(body, parse_float=Decimal)
    entity = data.get("entityName", "")
    if not isinstance(entity, str):
        raise TypeError("the entity name is not text")
    facts: list[RawFact] = []
    for taxonomy, concepts in data.get("facts", {}).items():
        if taxonomy not in TAXONOMIES:
            continue
        for name, spec in concepts.items():
            for unit, rows in spec.get("units", {}).items():
                for r in rows:
                    if not isinstance(r["accn"], str) or not isinstance(r["form"], str):
                        raise TypeError("a fact's accession or form is not text")
                    facts.append(RawFact(
                        concept=f"{taxonomy}:{name}", unit=unit,
                        start=date.fromisoformat(r["start"]) if r.get("start") else None,
                        end=date.fromisoformat(r["end"]), value=Decimal(r["val"]),
                        accession=r["accn"], form=r["form"],
                        filed=date.fromisoformat(r["filed"]),
                        fy=r.get("fy"), fp=r.get("fp"),
                    ))
    return entity, facts
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_sec_client.py -q
.venv/bin/ruff check .
```

Esperado: `82 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/sec tests/factories.py tests/test_sec_client.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: SEC client and companyfacts parser"
```

### Task 11: Años fiscales del emisor y elección de valores

Dos trampas de los datos de la SEC viven aquí. (1) `fy` y `fp` describen el **informe**, no el hecho: la comparativa de 2020 dentro del 10-K de 2021 trae `fy = 2021`. La etiqueta de un periodo se toma del informe anual cuyo propio periodo es ese (el caso del cierre en enero, que `end.year` etiquetaría un año tarde, lo ejercita la Task 14). (2) Un mismo periodo aparece en varios informes y la elección tiene dos preguntas separadas. **¿Qué informe?** Gana el más reciente; los valores anteriores son la historia de una reexpresión (`restated`, con `history`: la cadena entera, el original el primero). Reexpresiones sucesivas (A, luego B, luego C; Coca-Cola 2017) siguen siendo `restated`: cada informe corrige al anterior. Solo es `conflict` que informes **del mismo rango** (presentados el mismo día y ambos originales, o ambos enmiendas) den valores distintos; un 10-K/A sustituye al original (decisión 11). **¿Qué concepto?** Gana el de mayor rango entre los que reporta el informe más reciente; los de rango menor con otro valor se listan en `shadowed` (`lower_rank`), y solo dos conceptos del **mismo** rango con valores distintos son un `conflict`. Uno que el emisor abandonó es historia del vigente (decisión 11) con dos límites: en cada informe antiguo solo cuenta el concepto de mejor rango de los que ese informe etiquetó (los vigentes de rango mejor cuentan) y solo si los de ese rango coinciden entre sí, y el de otro rango que algún informe reportó **junto al elegido** (o uno del mismo rango que discrepa de él en un informe compartido) es otra medida y nunca es historia (se lista en `shadowed`, `older_filing`); una override (rango -1) rige mientras algún informe reporte su concepto, y lo que otros conceptos dicen distinto se lista con `why = overridden`. Además, una condición `unless_tagged` que descarta un valor deja su rastro (`gate:<concepto>`): ningún valor reportado desaparece en silencio. Los límites de 350 y 380 días se prueban en 349, 350, 380 y 381.

**Files:**
- Create: `src/valor/periods.py`, `src/valor/select.py`
- Test: `tests/test_periods.py`, `tests/test_select.py`

**Interfaces:**
- Consumes: `RawFact`, `ANNUAL_FORMS` (Task 10); `Candidate` (Task 9); `same_value` (Task 6).
- Produces: `is_annual_form(form)`, `is_annual_duration(start, end)` (350–380 días: cubre los años de 52/53 semanas), `YearLabels(own, annual_ends)` con `label(end) -> (año, derivado)`, `build_year_labels(raw_facts) -> YearLabels`; `Obs(concept, value, accession, filed, start, amendment)`, `Resolved` (con los valores distintos), `Selection` (con `history`, la cadena de reexpresiones, y `shadowed`, los valores que no se usaron y por qué), `resolve_filings(observations) -> Resolved`, `split_gated(per_candidate, tagged_in) -> (usables, descartados)` (aplica las condiciones `unless_tagged` y devuelve el rastro de lo que dejaron fuera) y `select_value(per_candidate) -> Selection | None`; constantes `OK`, `RESTATED`, `CONFLICT`, `LOWER_RANK`, `OLDER_FILING`, `OVERRIDDEN`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_periods.py`:

```python
from dataclasses import replace
from datetime import date, timedelta

from valor.periods import (
    build_year_labels,
    is_annual_duration,
    is_annual_form,
)
from valor.sec.facts import RawFact

D = date.fromisoformat


def flow(concept, start, end, val, accn, fy, filed, form="10-K"):
    return RawFact(f"us-gaap:{concept}", "USD", D(start), D(end), val, accn, form, D(filed), fy, "FY")


def inst(concept, end, val, accn, fy, filed, form="10-K"):
    return RawFact(f"us-gaap:{concept}", "USD", None, D(end), val, accn, form, D(filed), fy, "FY")


# Acme's fiscal year ends 30 September. Each 10-K carries its own fy on EVERY fact,
# including the comparative columns (the trap this module exists for).
FACTS = [
    flow("Revenues", "2018-10-01", "2019-09-30", 1, "A19", 2019, "2019-11-01"),
    flow("Revenues", "2017-10-01", "2018-09-30", 1, "A19", 2019, "2019-11-01"),
    flow("Revenues", "2019-10-01", "2020-09-30", 1, "A20", 2020, "2020-11-01"),
    flow("Revenues", "2018-10-01", "2019-09-30", 1, "A20", 2020, "2020-11-01"),
    flow("Revenues", "2020-10-01", "2021-09-30", 1, "A21", 2021, "2021-11-01"),
    flow("Revenues", "2019-10-01", "2020-09-30", 1, "A21", 2021, "2021-11-01"),
    flow("Revenues", "2021-04-01", "2021-09-30", 1, "A21", 2021, "2021-11-01"),  # 6 months
    inst("Assets", "2021-09-30", 1, "A21", 2021, "2021-11-01"),
    inst("Assets", "2021-06-30", 1, "Q3", 2021, "2021-08-01", form="10-Q"),
]


def test_comparative_columns_get_their_own_year_not_the_filings():
    labels = build_year_labels(FACTS)
    assert labels.label(D("2021-09-30")) == (2021, False)
    assert labels.label(D("2020-09-30")) == (2020, False)  # fy=2021 on the fact is ignored
    assert labels.label(D("2019-09-30")) == (2019, False)


def test_period_with_no_annual_filing_of_its_own_is_derived_and_flagged():
    labels = build_year_labels(FACTS)
    # FY2018 only exists as a comparative: labelled from the nearest known year
    assert labels.label(D("2018-09-30")) == (2018, True)
    assert labels.label(D("2016-09-30")) == (2016, True)


def test_annual_ends_exclude_partial_periods_and_other_forms():
    labels = build_year_labels(FACTS)
    assert D("2021-09-30") in labels.annual_ends
    assert D("2021-06-30") not in labels.annual_ends  # a 10-Q instant


def test_52_53_week_years_count_as_annual():
    assert is_annual_duration(D("2019-09-30"), D("2020-09-27")) is True  # 364 days
    assert is_annual_duration(D("2019-09-30"), D("2020-10-04")) is True  # 371 days
    assert is_annual_duration(D("2020-01-01"), D("2020-06-30")) is False
    assert is_annual_duration(D("2017-10-01"), D("2019-09-30")) is False  # two years
    assert is_annual_duration(None, D("2020-09-30")) is False


def test_annual_duration_bounds_are_350_to_380_days_inclusive():
    start = D("2020-01-01")
    for days, expected in ((349, False), (350, True), (380, True), (381, False)):
        assert is_annual_duration(start, start + timedelta(days=days)) is expected, days
    # a 10-KT transition period (here nine months) is not a year
    assert is_annual_duration(D("2020-01-01"), D("2020-09-30")) is False


def test_amendments_are_annual_forms_but_do_not_define_labels():
    assert is_annual_form("10-K/A") and is_annual_form("20-F") and not is_annual_form("10-Q")
    amended = FACTS + [flow("Revenues", "2019-10-01", "2020-09-30", 2, "A20A", 2099,
                            "2021-01-15", form="10-K/A")]
    assert build_year_labels(amended).label(D("2020-09-30")) == (2020, False)


def test_without_any_annual_filing_labels_fall_back_to_the_period_end_year():
    assert build_year_labels([]).label(D("2020-09-30")) == (2020, True)


def test_annual_ends_ignore_annual_length_10q_facts_and_instants_after_the_period_end():
    facts = FACTS + [
        flow("Revenues", "2020-07-01", "2021-06-30", 1, "Q3", 2021, "2021-08-01", form="10-Q"),
        inst("Assets", "2021-10-25", 1, "A21", 2021, "2021-11-01"),  # cover-page date
    ]
    ends = build_year_labels(facts).annual_ends
    assert D("2021-06-30") not in ends and D("2021-10-25") not in ends
    assert D("2021-09-30") in ends


def test_facts_outside_the_standard_taxonomies_define_nothing():
    odd = flow("Revenues", "2021-10-01", "2022-09-30", 1, "A22", 2022, "2022-11-01")
    odd = replace(odd, concept="acme:Revenues")
    labels = build_year_labels(FACTS + [odd])
    assert D("2022-09-30") not in labels.annual_ends
    assert labels.label(D("2022-09-30")) == (2022, True)


def test_an_amendment_alone_never_defines_a_label():
    only_amended = [flow("Revenues", "2021-10-01", "2022-09-30", 2, "A22A", 2099, "2022-12-01",
                         form="10-K/A")]
    labels = build_year_labels(FACTS + only_amended)
    assert labels.label(D("2022-09-30")) == (2023 - 1, True)  # derived from 2021, not fy=2099


def test_january_year_end_derived_label_follows_the_filers_year_not_the_calendar_year():
    retail = [
        flow("Revenues", "2020-02-02", "2021-01-30", 1, "R20", 2020, "2021-03-20"),
        flow("Revenues", "2019-02-03", "2020-02-01", 1, "R20", 2020, "2021-03-20"),  # comparative
        flow("Revenues", "2021-01-31", "2022-01-29", 1, "R21", 2021, "2022-03-20"),
    ]
    labels = build_year_labels(retail)
    assert labels.label(D("2021-01-30")) == (2020, False)  # end.year would say 2021
    assert labels.label(D("2020-02-01")) == (2019, True)  # 52/53-week years: still one year back
    assert labels.label(D("2022-01-29")) == (2021, False)


def test_two_originals_for_the_same_period_filed_the_same_day_label_deterministically():
    a = flow("Revenues", "2019-10-01", "2020-09-30", 1, "A-1", 2020, "2020-11-01")
    b = flow("Revenues", "2019-10-01", "2020-09-30", 1, "A-2", 2021, "2020-11-01")
    assert build_year_labels([a, b]).label(D("2020-09-30")) == (2020, False)
    assert build_year_labels([b, a]).label(D("2020-09-30")) == (2020, False)


def test_a_cover_page_date_after_the_period_end_does_not_move_the_filings_label():
    facts = [
        flow("Revenues", "2020-10-01", "2021-09-30", 1, "A21", 2021, "2021-11-01"),
        inst("EntityCommonStockSharesOutstanding", "2021-10-25", 1, "A21", 2021, "2021-11-01"),
    ]
    labels = build_year_labels(facts)
    assert labels.label(D("2021-09-30")) == (2021, False)
    assert D("2021-10-25") not in labels.own
```

Fichero `tests/test_select.py`:

```python
from datetime import date
from decimal import Decimal

from valor.chart import Candidate
from valor.select import (
    CONFLICT,
    OK,
    OVERRIDDEN,
    RESTATED,
    Obs,
    resolve_filings,
    select_value,
    split_gated,
)

D = date.fromisoformat


def obs(concept, value, accn, filed, amendment=False):
    return Obs(concept, Decimal(value), accn, D(filed), amendment=amendment)


RFCC = Candidate("us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax", rank=0)
REV = Candidate("us-gaap:Revenues", rank=1)  # a lower rank: a different, wider measure
REV_TIED = Candidate("us-gaap:Revenues", rank=0)  # the same rank: a synonym


def test_same_value_in_every_filing_is_ok_and_uses_the_latest_filing():
    r = resolve_filings([obs("c", "100000000", "A", "2020-11-01"),
                         obs("c", "100000000", "B", "2021-11-01")])
    assert r.status == OK and r.latest.accession == "B"


def test_rounding_between_filings_is_not_a_restatement():
    # thousands in one filing, millions in the next
    r = resolve_filings([obs("c", "365817400000", "A", "2020-11-01"),
                         obs("c", "365817000000", "B", "2021-11-01")])
    assert r.status == OK


def test_a_later_filing_with_a_different_value_is_a_restatement_keeping_the_original():
    r = resolve_filings([obs("c", "100000000", "A", "2020-11-01"),
                         obs("c", "90000000", "B", "2021-11-01")])
    assert r.status == RESTATED
    assert (r.latest.value, r.original.value) == (Decimal("90000000"), Decimal("100000000"))
    assert (r.latest.accession, r.original.accession) == ("B", "A")


def test_successive_restatements_are_restated_with_the_whole_chain_not_a_conflict():
    # Coca-Cola 2017 cost of sales: 13,256 then 13,255 then 13,721, each report correcting the last
    r = resolve_filings([obs("c", "13256000000", "A", "2018-02-01"),
                         obs("c", "13255000000", "B", "2019-02-01"),
                         obs("c", "13721000000", "C", "2020-02-01")])
    assert r.status == RESTATED and r.distinct == 3
    assert (r.latest.accession, r.latest.value) == ("C", Decimal("13721000000"))
    assert [(o.accession, o.value) for o in r.values] == [
        ("A", Decimal("13256000000")), ("B", Decimal("13255000000")),
        ("C", Decimal("13721000000"))]


def test_a_value_that_reverts_is_still_two_distinct_values():
    r = resolve_filings([obs("c", "100000000", "A", "2020-11-01"),
                         obs("c", "90000000", "B", "2021-11-01"),
                         obs("c", "100000000", "C", "2022-11-01")])
    assert r.status == RESTATED and r.latest.value == Decimal("100000000") and r.distinct == 2


def test_filings_of_the_same_standing_that_disagree_are_a_conflict():
    r = resolve_filings([obs("c", "100000000", "A", "2020-11-01"),
                         obs("c", "90000000", "B", "2021-11-01"),
                         obs("c", "80000000", "C", "2021-11-01")])  # B and C: same day, both 10-K
    assert r.status == CONFLICT and r.distinct == 2
    assert [o.accession for o in r.values] == ["B", "C"]  # the two that disagree, not the history


def test_an_amendment_supersedes_the_filing_it_amends_even_on_the_same_day():
    r = resolve_filings([obs("c", "100000000", "A", "2021-11-01"),
                         obs("c", "90000000", "A/A", "2021-11-01", amendment=True)])
    assert r.status == RESTATED and r.latest.accession == "A/A"
    assert r.original.accession == "A"


def test_two_concepts_of_equal_rank_with_different_values_conflict_and_list_both():
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]),
                        (REV_TIED, [obs(REV.concept, "120000000", "A", "2021-11-01")])])
    assert sel.status == CONFLICT and sel.reason == "conflict:concepts" and sel.chosen is None
    assert {a["concept"] for a in sel.alternatives} == {RFCC.concept, REV.concept}


def test_a_lower_ranked_concept_with_another_value_is_listed_never_a_conflict():
    # Walmart: Revenues (with membership income) is larger than the contract revenue
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]),
                        (REV, [obs(REV.concept, "120000000", "A", "2021-11-01")])])
    assert sel.status == OK and sel.candidate == RFCC and sel.chosen.value == Decimal("100000000")
    assert sel.shadowed == [{"concept": REV.concept, "value": "120000000", "document": "A",
                             "why": "lower_rank"}]


def test_a_lower_ranked_concept_with_the_same_value_is_not_worth_listing():
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]),
                        (REV, [obs(REV.concept, "100000000", "A", "2021-11-01")])])
    assert sel.status == OK and sel.candidate == RFCC and sel.shadowed == []


def test_only_the_second_candidate_reported_is_used():
    sel = select_value([(RFCC, []), (REV, [obs(REV.concept, "5000000", "A", "2021-11-01")])])
    assert sel.candidate == REV and sel.shadowed == []


def test_nothing_reported_is_none():
    assert select_value([(RFCC, []), (REV, [])]) is None
    assert select_value([]) is None


def test_a_conflict_inside_the_winning_concept_is_reported_before_anything_else():
    many = [obs(REV.concept, v, a, "2021-11-01") for v, a in
            [("100000000", "A"), ("90000000", "B"), ("80000000", "C")]]
    sel = select_value([(REV_TIED, many)])
    assert sel.status == CONFLICT and sel.reason == "conflict:filings:us-gaap:Revenues"


def test_a_conflict_across_filings_lists_every_value_that_disagrees_with_its_filing():
    many = [obs(REV.concept, v, a, "2021-11-01") for v, a in
            [("100000000", "A"), ("90000000", "B"), ("80000000", "C")]]
    sel = select_value([(REV, many)])
    assert [(a["value"], a["document"]) for a in sel.alternatives] == [
        ("100000000", "A"), ("90000000", "B"), ("80000000", "C")]


def test_a_conflict_in_a_lower_ranked_concept_does_not_touch_the_winner():
    many = [obs(REV.concept, v, a, "2021-11-01") for v, a in
            [("110000000", "A"), ("120000000", "B")]]
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]), (REV, many)])
    assert sel.status == OK and sel.candidate == RFCC


def test_a_superseded_concept_is_history_not_a_rival():
    # FY2017 revenue: the old filing used SalesRevenueGoodsNet, the later ones switched tag
    # and restated. The old concept's last report is older than the new one's: restatement.
    old = Candidate("us-gaap:SalesRevenueGoodsNet", rank=1)
    sel = select_value([(RFCC, [obs(RFCC.concept, "36212000000", "C", "2020-02-01")]),
                        (old, [obs(old.concept, "35410000000", "A", "2018-02-01")])])
    assert sel.status == RESTATED and sel.candidate == RFCC and sel.shadowed == []
    assert (sel.chosen.value, sel.original.value) == (Decimal("36212000000"), Decimal("35410000000"))


def test_a_superseded_concept_plus_two_values_of_the_new_one_is_a_restatement_chain():
    old = Candidate("us-gaap:SalesRevenueGoodsNet", rank=1)
    sel = select_value([(RFCC, [obs(RFCC.concept, "36000000000", "B", "2019-02-01"),
                                obs(RFCC.concept, "37000000000", "C", "2020-02-01")]),
                        (old, [obs(old.concept, "35000000000", "A", "2018-02-01")])])
    assert sel.status == RESTATED and sel.chosen.value == Decimal("37000000000")
    assert [(h["value"], h["document"]) for h in sel.history] == [
        ("35000000000", "A"), ("36000000000", "B"), ("37000000000", "C")]


def test_equal_rank_concepts_reported_by_the_newest_filing_conflict_even_with_old_history():
    old = Candidate("us-gaap:SalesRevenueGoodsNet", rank=1)
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "C", "2021-11-01")]),
                        (REV_TIED, [obs(REV.concept, "120000000", "C", "2021-11-01")]),
                        (old, [obs(old.concept, "90000000", "A", "2019-11-01")])])
    assert sel.status == CONFLICT and sel.reason == "conflict:concepts"


def test_a_wider_concept_an_older_filing_reported_beside_the_chosen_one_is_not_its_history():
    # The old 10-K tagged both concepts (100 and 110); the new one only the first. 110 was never
    # an earlier version of the 100: it is listed, and the figure is not "restated".
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2020-11-01"),
                                obs(RFCC.concept, "100000000", "B", "2021-11-01")]),
                        (REV, [obs(REV.concept, "110000000", "A", "2020-11-01")])])
    assert sel.status == OK and sel.candidate == RFCC
    assert [(s["concept"], s["why"]) for s in sel.shadowed] == [(REV.concept, "older_filing")]


def test_a_condition_left_out_reports_the_value_it_dropped():
    profit = Candidate("us-gaap:ProfitLoss", rank=0)
    income = Candidate("us-gaap:NetIncomeLoss", rank=1, unless_tagged=("us-gaap:MinorityInterest",))
    pair = [(profit, []), (income, [obs(income.concept, "20000000", "A", "2021-11-01")])]
    usable, dropped = split_gated(pair, lambda gate, accn: gate == "us-gaap:MinorityInterest")
    assert [c.concept for c, o in usable if o] == [] and dropped == [
        {"concept": income.concept, "value": "20000000", "document": "A",
         "why": "gate:us-gaap:MinorityInterest"}]
    usable, dropped = split_gated(pair, lambda gate, accn: False)
    assert [c.concept for c, o in usable if o] == [income.concept] and dropped == []


def test_a_condition_is_judged_in_the_newest_filing_that_reports_the_period():
    income = Candidate("us-gaap:NetIncomeLoss", rank=1, unless_tagged=("us-gaap:MinorityInterest",))
    pair = [(income, [obs(income.concept, "20000000", "A", "2020-11-01"),
                      obs(income.concept, "20000000", "B", "2021-11-01")])]
    # minorities were tagged in the old filing only: the newest one says there are none
    usable, dropped = split_gated(pair, lambda gate, accn: accn == "A")
    assert dropped == [] and len(usable) == 1
    usable, dropped = split_gated(pair, lambda gate, accn: accn == "B")
    assert len(dropped) == 1 and not [o for _, o in usable if o]


def test_concepts_reported_by_two_filings_of_the_same_standing_are_both_current():
    # two 10-Ks filed the same day (a dual registrant): neither is "newer" than the other
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]),
                        (REV_TIED, [obs(REV.concept, "120000000", "B", "2021-11-01")])])
    assert sel.status == CONFLICT and sel.reason == "conflict:concepts"


def test_a_renamed_gate_is_judged_in_the_newest_filing_not_in_any_filing():
    # FY2020 dividends: the old 10-K tagged PaymentsOfDividends (100); the later 10-K restates the
    # comparative under PaymentsOfDividendsCommonStock (95) and no longer tags PaymentsOfDividends.
    # The gate on the new concept is "unless PaymentsOfDividends is tagged".
    old = Candidate("us-gaap:PaymentsOfDividends", rank=1)
    new = Candidate("us-gaap:PaymentsOfDividendsCommonStock", rank=0,
                    unless_tagged=("us-gaap:PaymentsOfDividends",))
    per_candidate = [(new, [obs(new.concept, "95000000", "N", "2022-11-01")]),
                     (old, [obs(old.concept, "100000000", "O", "2021-11-01")])]
    # Judged against ANY filing the gate would fire (tagged in O) and 95 would be dropped.
    tagged = {("us-gaap:PaymentsOfDividends", "O")}
    usable, dropped = split_gated(per_candidate, lambda gate, accn: (gate, accn) in tagged)
    assert dropped == []
    sel = select_value(usable)
    assert sel.status == RESTATED and sel.candidate == new
    assert sel.chosen.value == Decimal("95000000")
    assert [(h["value"], h["document"]) for h in sel.history] == [
        ("100000000", "O"), ("95000000", "N")]


def _both_orders(pairs):
    return select_value(pairs), select_value(list(reversed(pairs)))


def test_a_sibling_measure_beside_the_abandoned_concept_is_not_history():
    # Revenues (rank 1) and SalesRevenueGoodsNet (rank 4) were both tagged in the old 10-Ks with
    # their own values; the new 10-K only tags the preferred concept. The narrower measure was
    # never an earlier version of the figure: listed, not folded into a fake restatement.
    new = Candidate("us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax", rank=0)
    mid = Candidate("us-gaap:Revenues", rank=1)
    narrow = Candidate("us-gaap:SalesRevenueGoodsNet", rank=4)
    pairs = [(new, [obs(new.concept, "1000000000", "K18", "2019-02-15")]),
             (mid, [obs(mid.concept, "1000000000", "K16", "2017-02-15"),
                    obs(mid.concept, "1000000000", "K17", "2018-02-15")]),
             (narrow, [obs(narrow.concept, "800000000", "K16", "2017-02-15"),
                       obs(narrow.concept, "800000000", "K17", "2018-02-15")])]
    for sel in _both_orders(pairs):
        assert sel.status == OK and sel.candidate == new and sel.history == []
        assert [(s["concept"], s["why"]) for s in sel.shadowed] == [(narrow.concept, "older_filing")]


def test_of_two_abandoned_concepts_in_one_old_filing_only_the_best_ranked_is_history():
    new = Candidate("us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax", rank=0)
    mid = Candidate("us-gaap:Revenues", rank=1)
    narrow = Candidate("us-gaap:SalesRevenueGoodsNet", rank=4)
    pairs = [(new, [obs(new.concept, "900000000", "K18", "2019-02-15")]),
             (mid, [obs(mid.concept, "1000000000", "K17", "2018-02-15")]),
             (narrow, [obs(narrow.concept, "800000000", "K17", "2018-02-15")])]
    for sel in _both_orders(pairs):
        assert sel.status == RESTATED and sel.original.value == Decimal("1000000000")
        assert [(h["concept"], h["document"]) for h in sel.history] == [
            (mid.concept, "K17"), (new.concept, "K18")]
        assert [(s["concept"], s["why"]) for s in sel.shadowed] == [(narrow.concept, "older_filing")]


def test_tied_concepts_pool_their_reports_whatever_the_input_order():
    fin = Candidate("us-gaap:FinanceLeaseLiabilityCurrent", rank=0)
    cap = Candidate("us-gaap:CapitalLeaseObligationsCurrent", rank=0)
    pairs = [(fin, [obs(fin.concept, "5000000", "B", "2021-11-01")]),
             (cap, [obs(cap.concept, "4000000", "A", "2020-11-01"),
                    obs(cap.concept, "5000000", "B", "2021-11-01")])]
    first, second = _both_orders(pairs)
    for sel in (first, second):
        assert sel.status == RESTATED and sel.chosen.value == Decimal("5000000")
        assert sel.original.value == Decimal("4000000")
    assert first == second


def test_an_override_stays_in_force_when_a_newer_filing_reports_another_concept():
    override = Candidate("acme:SubscriptionRevenue", judgement=True, rank=-1)
    gross = Candidate("us-gaap:GrossProfit", rank=0)
    pairs = [(gross, [obs(gross.concept, "31000000", "A21", "2021-11-01")]),
             (override, [obs(override.concept, "33000000", "A20", "2020-11-01")])]
    for sel in _both_orders(pairs):
        assert sel.status == OK and sel.candidate == override and sel.candidate.judgement
        assert sel.chosen.value == Decimal("33000000") and sel.history == []
        assert sel.shadowed == [{"concept": gross.concept, "value": "31000000",
                                 "document": "A21", "why": OVERRIDDEN}]


def test_the_gate_is_judged_in_the_newest_filing_overall_not_the_candidates_own():
    income = Candidate("us-gaap:NetIncomeLoss", rank=1, unless_tagged=("us-gaap:MinorityInterest",))
    other = Candidate("us-gaap:ProfitLoss", rank=0)
    pairs = [(income, [obs(income.concept, "20000000", "A", "2020-11-01")]),
             (other, [obs(other.concept, "25000000", "B", "2021-11-01")])]
    usable, dropped = split_gated(pairs, lambda gate, accn: accn == "B")
    assert dropped == [{"concept": income.concept, "value": "20000000", "document": "A",
                        "why": "gate:us-gaap:MinorityInterest"}]
    assert [c.concept for c, o in usable if o] == [other.concept]


def test_the_gate_trace_reports_the_newest_value_the_condition_dropped():
    income = Candidate("us-gaap:NetIncomeLoss", rank=1, unless_tagged=("us-gaap:MinorityInterest",))
    pairs = [(income, [obs(income.concept, "20000000", "A", "2020-11-01"),
                       obs(income.concept, "21000000", "B", "2021-11-01")])]
    _, dropped = split_gated(pairs, lambda gate, accn: True)
    assert [(d["value"], d["document"]) for d in dropped] == [("21000000", "B")]


def test_a_later_amendment_supersedes_even_when_its_accession_sorts_lower():
    r = resolve_filings([obs("c", "100000000", "Z", "2021-11-01"),
                         obs("c", "90000000", "A", "2021-11-01", amendment=True)])
    assert r.status == RESTATED and r.latest.accession == "A" and r.original.accession == "Z"


def test_tied_concepts_within_rounding_of_each_other_do_not_conflict():
    sel = select_value([(RFCC, [obs(RFCC.concept, "365817400000", "A", "2021-11-01")]),
                        (REV_TIED, [obs(REV.concept, "365817000000", "A", "2021-11-01")])])
    assert sel.status == OK


def test_an_abandoned_concept_with_the_same_value_beside_the_chosen_one_is_not_listed():
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2020-11-01"),
                                obs(RFCC.concept, "100000000", "B", "2021-11-01")]),
                        (REV, [obs(REV.concept, "100000000", "A", "2020-11-01")])])
    assert sel.status == OK and sel.shadowed == [] and sel.history == []


def test_a_current_wider_concept_tagged_in_the_old_filing_keeps_the_narrow_one_out_of_history():
    # Revenues (rank 1) is still tagged in the newest 10-K; SalesRevenueGoodsNet (rank 4), tagged
    # only in the old one, is a component measure: never an earlier version of the figure.
    new = Candidate("us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax", rank=0)
    wide = Candidate("us-gaap:Revenues", rank=1)
    narrow = Candidate("us-gaap:SalesRevenueGoodsNet", rank=4)
    pairs = [(new, [obs(new.concept, "900000000", "K18", "2019-02-15")]),
             (wide, [obs(wide.concept, "1000000000", "K17", "2018-02-15"),
                     obs(wide.concept, "1000000000", "K18", "2019-02-15")]),
             (narrow, [obs(narrow.concept, "800000000", "K17", "2018-02-15")])]
    first, second = _both_orders(pairs)
    assert first == second
    assert first.status == OK and first.history == []
    assert [(s["concept"], s["why"]) for s in first.shadowed] == [
        (wide.concept, "lower_rank"), (narrow.concept, "older_filing")]


def test_same_rank_abandoned_concepts_that_disagree_in_one_old_filing_are_listed_not_folded():
    new = Candidate("us-gaap:New", rank=0)
    x = Candidate("us-gaap:AbandonedX", rank=1)
    y = Candidate("us-gaap:AbandonedY", rank=1)
    pairs = [(new, [obs(new.concept, "900000000", "K18", "2019-02-15")]),
             (x, [obs(x.concept, "1000000000", "K17", "2018-02-15")]),
             (y, [obs(y.concept, "1100000000", "K17", "2018-02-15")])]
    first, second = _both_orders(pairs)
    assert first == second and first.status == OK and first.history == []
    assert [(s["concept"], s["why"]) for s in first.shadowed] == [
        (x.concept, "older_filing"), (y.concept, "older_filing")]


def test_a_concept_ever_reported_beside_the_chosen_one_is_never_history():
    # Revenues 466 alone in K13, then 466 beside RFCC 460 in K14, RFCC alone in K15: Revenues is a
    # different measure all along, so even its K13 report stays out of the restatement chain.
    sel = select_value([
        (REV, [obs(REV.concept, "466000000000", "K13", "2014-03-01"),
               obs(REV.concept, "466000000000", "K14", "2015-03-01")]),
        (RFCC, [obs(RFCC.concept, "460000000000", "K14", "2015-03-01"),
                obs(RFCC.concept, "460000000000", "K15", "2016-03-01")])])
    assert sel.status == OK and sel.history == []
    assert sel.shadowed == [{"concept": REV.concept, "value": "466000000000", "document": "K14",
                             "why": "older_filing"}]


def test_a_gated_candidate_with_no_values_is_simply_unusable():
    income = Candidate("us-gaap:NetIncomeLoss", rank=1, unless_tagged=("us-gaap:MinorityInterest",))
    other = Candidate("us-gaap:ProfitLoss", rank=0)
    pairs = [(income, []), (other, [obs(other.concept, "25000000", "B", "2021-11-01")])]
    usable, dropped = split_gated(pairs, lambda gate, accn: True)
    assert dropped == [] and [c.concept for c, o in usable if o] == [other.concept]


def test_the_pooled_chain_may_live_in_the_concept_that_sorts_last():
    a = Candidate("us-gaap:ATied", rank=0)
    z = Candidate("us-gaap:ZTied", rank=0)
    pairs = [(a, [obs(a.concept, "5000000", "B", "2021-11-01")]),
             (z, [obs(z.concept, "4000000", "A", "2020-11-01"),
                  obs(z.concept, "5000000", "B", "2021-11-01")])]
    first, second = _both_orders(pairs)
    assert first == second and first.status == RESTATED
    assert first.original.value == Decimal("4000000")


def test_the_selection_does_not_depend_on_the_input_order():
    a = Candidate("us-gaap:ATied", rank=0)
    z = Candidate("us-gaap:ZTied", rank=0)
    conflicted = [(a, [obs(a.concept, "100000000", "A1", "2021-11-01"),
                       obs(a.concept, "90000000", "A2", "2021-11-01")]),
                  (z, [obs(z.concept, "70000000", "Z1", "2021-11-01"),
                       obs(z.concept, "60000000", "Z2", "2021-11-01")])]
    first, second = _both_orders(conflicted)
    assert first == second and first.reason == "conflict:filings:us-gaap:ATied"
    w1 = Candidate("us-gaap:Wide1", rank=2)
    w2 = Candidate("us-gaap:Wide2", rank=2)
    shadows = [(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]),
               (w1, [obs(w1.concept, "110000000", "A", "2021-11-01")]),
               (w2, [obs(w2.concept, "120000000", "A", "2021-11-01")])]
    first, second = _both_orders(shadows)
    assert first == second and [s["concept"] for s in first.shadowed] == [w1.concept, w2.concept]


def test_tied_concepts_that_agree_pairwise_but_not_all_together_conflict_across_concepts():
    # 99.6M ~ 100.0M and 100.0M ~ 100.4M, but 99.6M !~ 100.4M (same_value is not transitive)
    a = Candidate("us-gaap:A", rank=0)
    b = Candidate("us-gaap:B", rank=0)
    c = Candidate("us-gaap:C", rank=0)
    pairs = [(a, [obs(a.concept, "100000000", "Z", "2021-11-01")]),
             (b, [obs(b.concept, "100400000", "X", "2021-11-01")]),
             (c, [obs(c.concept, "99600000", "Y", "2021-11-01")])]
    first, second = _both_orders(pairs)
    assert first == second and first.status == CONFLICT and first.chosen is None
    assert first.reason == "conflict:concepts"
    assert {alt["concept"] for alt in first.alternatives} == {b.concept, c.concept}


def test_a_tied_synonym_that_agrees_where_they_overlap_keeps_its_place_in_the_chain():
    # CapitalLease K16=4M, K17=5M; FinanceLease (the chosen one) K17=5M, K18=5M. Same rank and
    # the same value in the filing they share: one figure, restated from 4M to 5M.
    cap = Candidate("us-gaap:CapitalLeaseObligationsCurrent", rank=0)
    fin = Candidate("us-gaap:FinanceLeaseLiabilityCurrent", rank=0)
    pairs = [(fin, [obs(fin.concept, "5000000", "K17", "2018-02-15"),
                    obs(fin.concept, "5000000", "K18", "2019-02-15")]),
             (cap, [obs(cap.concept, "4000000", "K16", "2017-02-15"),
                    obs(cap.concept, "5000000", "K17", "2018-02-15")])]
    first, second = _both_orders(pairs)
    assert first == second and first.status == RESTATED
    assert (first.original.value, first.chosen.value) == (Decimal("4000000"), Decimal("5000000"))


def test_a_tied_synonym_that_disagrees_in_a_shared_filing_is_listed_not_folded():
    cap = Candidate("us-gaap:CapitalLeaseObligationsCurrent", rank=0)
    fin = Candidate("us-gaap:FinanceLeaseLiabilityCurrent", rank=0)
    pairs = [(fin, [obs(fin.concept, "5000000", "K17", "2018-02-15"),
                    obs(fin.concept, "5000000", "K18", "2019-02-15")]),
             (cap, [obs(cap.concept, "4000000", "K16", "2017-02-15"),
                    obs(cap.concept, "4500000", "K17", "2018-02-15")])]
    first, second = _both_orders(pairs)
    assert first == second and first.status == OK and first.history == []
    assert [(s["concept"], s["value"], s["why"]) for s in first.shadowed] == [
        (cap.concept, "4500000", "older_filing")]


def test_alternatives_come_out_sorted_by_concept():
    z = Candidate("us-gaap:ZTied", rank=0)
    a = Candidate("us-gaap:ATied", rank=0)
    sel = select_value([(z, [obs(z.concept, "100000000", "A", "2021-11-01")]),
                        (a, [obs(a.concept, "120000000", "A", "2021-11-01")])])
    assert [alt["concept"] for alt in sel.alternatives] == [a.concept, z.concept]
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_periods.py tests/test_select.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.periods'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/periods.py`:

```python
"""Annual periods and the filer's own fiscal-year labels, derived from the facts' periods.

``fy``/``fp`` in SEC data describe the filing, not the fact: a 2020 comparative inside the
FY2021 10-K carries ``fy=2021``. The label of a period is therefore taken from the annual
filing whose own period it is, never from the fact itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from valor.sec.client import ANNUAL_FORMS
from valor.sec.facts import RawFact

ANNUAL_MIN_DAYS = 350  # 52/53-week years included
ANNUAL_MAX_DAYS = 380
_STANDARD = ("us-gaap:", "ifrs-full:")


def is_annual_form(form: str) -> bool:
    return form.removesuffix("/A") in ANNUAL_FORMS


def is_annual_duration(start: date | None, end: date) -> bool:
    if start is None:
        return False
    return ANNUAL_MIN_DAYS <= (end - start).days <= ANNUAL_MAX_DAYS


@dataclass(frozen=True)
class YearLabels:
    own: dict[date, int]  # period end -> label, from the annual filing of that period
    annual_ends: frozenset[date]  # every end with an annual-duration fact (own or comparative)

    def label(self, end: date) -> tuple[int, bool]:
        """(fiscal year label, derived). Derived means no annual filing is for this period."""
        if end in self.own:
            return self.own[end], False
        if not self.own:
            return end.year, True
        nearest = min(self.own, key=lambda known: abs((end - known).days))
        return self.own[nearest] + round((end - nearest).days / 365.25), True


def build_year_labels(facts: list[RawFact]) -> YearLabels:
    annual = [f for f in facts if is_annual_form(f.form) and f.concept.startswith(_STANDARD)]
    annual_ends = frozenset(f.end for f in annual if is_annual_duration(f.start, f.end))

    by_accession: dict[str, list[RawFact]] = {}
    for f in annual:
        if f.form in ANNUAL_FORMS and f.fy is not None:  # originals only, not amendments
            by_accession.setdefault(f.accession, []).append(f)

    # end -> (filed, accession, label); the earliest filing wins, the accession breaks a tie
    own: dict[date, tuple[date, str, int]] = {}
    for facts_of_filing in by_accession.values():
        flows = [f for f in facts_of_filing if is_annual_duration(f.start, f.end)]
        if not flows:
            continue
        end = max(f.end for f in flows)
        filed = min(f.filed for f in facts_of_filing)
        accession = facts_of_filing[0].accession
        label = facts_of_filing[0].fy
        assert label is not None
        if end not in own or (filed, accession) < own[end][:2]:
            own[end] = (filed, accession, label)
    return YearLabels({e: v[2] for e, v in own.items()}, annual_ends)
```

Fichero `src/valor/select.py`:

```python
"""Choose one value for a chart line and period out of what the filings report.

Two questions, answered separately. *Which concept?* The candidates of a chart line are ranked:
the highest-ranked concept the filings tag for the period is used, and a lower-ranked one with a
different value is a different measure (Walmart's ``Revenues`` includes membership income;
``RevenueFromContractWithCustomerExcludingAssessedTax`` does not), listed in ``shadowed`` and never
dropped silently. Only concepts of EQUAL rank disagreeing are a conflict. *Which filing?* The
latest one wins; the earlier values are the history of a restatement, and only filings of the
same standing disagreeing with each other are a conflict.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from valor.chart import Candidate
from valor.numbers import same_value

OK, RESTATED, CONFLICT = "ok", "restated", "conflict"
LOWER_RANK, OLDER_FILING, OVERRIDDEN = "lower_rank", "older_filing", "overridden"


@dataclass(frozen=True)
class Obs:
    """One value of one concept for one period, as reported by one filing (sign applied)."""

    concept: str
    value: Decimal
    accession: str
    filed: date
    start: date | None = None
    amendment: bool = False  # a 10-K/A: supersedes the filing it amends, filed the same day or later


@dataclass(frozen=True)
class Resolved:
    """What one concept says about one period across every filing that reports it."""

    status: str  # ok | restated | conflict
    latest: Obs
    original: Obs  # earliest report; differs from latest only when restated
    distinct: int
    values: tuple[Obs, ...] = ()  # the first report of each distinct value, oldest first


@dataclass(frozen=True)
class Selection:
    status: str  # ok | restated | conflict
    chosen: Obs | None = None
    original: Obs | None = None
    candidate: Candidate | None = None
    reason: str | None = None
    alternatives: list[dict[str, str]] = field(default_factory=list)
    # Every distinct value the period has had, oldest first (a restatement chain): value, document.
    history: list[dict[str, str]] = field(default_factory=list)
    # Other concepts reported for the period with a different value: concept, value, document, why.
    shadowed: list[dict[str, str]] = field(default_factory=list)


def _clusters(ordered: list[Obs]) -> list[Obs]:
    """The first observation of each distinct value (beyond rounding), oldest first."""
    firsts: list[Obs] = []
    for obs in ordered:
        if not any(same_value(obs.value, c.value) for c in firsts):
            firsts.append(obs)
    return firsts


def _when(obs: Obs) -> tuple[date, bool, str, str]:
    return obs.filed, obs.amendment, obs.accession, obs.concept


def _standing(obs: Obs) -> tuple[date, bool]:
    """Two filings have the same standing when they were filed the same day and are both
    originals or both amendments: neither supersedes the other."""
    return obs.filed, obs.amendment


def resolve_filings(observations: list[Obs]) -> Resolved:
    """The same concept and period in several filings: the latest filing wins.

    Successive restatements (A in the first report, B in the next, C in the one after) are
    ``restated`` with the whole chain kept: each later filing corrects the earlier one. A conflict
    needs filings of the SAME standing (same day, both originals or both amendments) giving
    different values: nothing then says which is the right one.
    """
    ordered = sorted(observations, key=_when)
    latest, original = ordered[-1], ordered[0]
    firsts = _clusters(ordered)
    same_standing = _clusters([o for o in ordered if _standing(o) == _standing(latest)])
    if len(same_standing) >= 2:
        return Resolved(CONFLICT, latest, original, len(same_standing), tuple(same_standing))
    if len(firsts) >= 2:
        return Resolved(RESTATED, latest, original, len(firsts), tuple(firsts))
    return Resolved(OK, latest, original, 1, tuple(firsts))


def split_gated(
    per_candidate: list[tuple[Candidate, list[Obs]]], tagged_in: Callable[[str, str], bool],
) -> tuple[list[tuple[Candidate, list[Obs]]], list[dict[str, str]]]:
    """Apply the candidates' conditions (``unless_tagged``) against the newest filing reporting
    the period. ``tagged_in(gate_concept, accession)`` says whether a concept is tagged for the
    period in that filing. Returns the usable candidates and a trace of every value a condition
    left out (so a figure never loses a reported number without saying so)."""
    seen = [o for _, obs in per_candidate for o in obs]
    if not seen:
        return per_candidate, []
    newest = max(seen, key=_when).accession
    usable: list[tuple[Candidate, list[Obs]]] = []
    left_out: list[dict[str, str]] = []
    for cand, obs in per_candidate:
        gate = next((g for g in cand.unless_tagged if tagged_in(g, newest)), None)
        if gate is None:
            usable.append((cand, obs))
        elif obs:
            left_out.append(_entry(max(obs, key=_when), f"gate:{gate}"))
    return usable, left_out


def _entry(obs: Obs, why: str) -> dict[str, str]:
    return {"concept": obs.concept, "value": str(obs.value), "document": obs.accession,
            "why": why}


def select_value(per_candidate: list[tuple[Candidate, list[Obs]]]) -> Selection | None:
    """Pick among ranked candidate concepts. None when nothing is reported.

    An override (rank < 0) is always in force when its concept is reported for the period in ANY
    filing: whatever the newest filing says under other concepts is listed as ``overridden``.
    Otherwise, of the concepts the newest filing reports, the highest rank wins; equal ranks with
    different values are a conflict, equal ranks that agree pool their reports into one chain.
    A concept whose last report is in an OLDER filing was superseded (a concept change between
    years): in each old filing only its best-ranked concepts are history of the chosen one, folded
    into its restatement check; the others (a different measure reported beside it) are listed as
    ``older_filing``, and so is any concept of ANOTHER rank that some filing reported BESIDE the
    chosen one (a different measure all along: never history, however old its other reports), or
    a same-rank one that disagrees with it in a filing they share (tied synonyms that agree where
    they overlap stay in the chain). A concept can therefore be in both ``history`` and
    ``shadowed`` when the verdict differs between filings. The best rank of
    an old filing counts every other concept it tagged, current rivals included, and concepts of
    that rank that disagree there are listed, not folded.

    ``shadowed`` lists one value per concept, its newest, by design. Two overrides of different
    keys on the same line may give ``conflict:concepts``: conservative, and visible.
    """
    resolved = [(c, resolve_filings(obs), obs) for c, obs in per_candidate if obs]
    if not resolved:
        return None
    overrides = [x for x in resolved if x[0].rank < 0]
    if overrides:
        best = min(c.rank for c, _, _ in overrides)
        top = [x for x in overrides if x[0].rank == best]
        rivals = [x for x in resolved if not any(x is t for t in top)]
        older: list[tuple[Candidate, Resolved, list[Obs]]] = []
        rival_why = OVERRIDDEN
    else:
        newest = max(_standing(r.latest) for _, r, _ in resolved)
        current = [x for x in resolved if _standing(x[1].latest) == newest]
        older = [x for x in resolved if _standing(x[1].latest) != newest]
        best = min(c.rank for c, _, _ in current)
        top = [x for x in current if x[0].rank == best]
        rivals = [x for x in current if x[0].rank > best]
        rival_why = LOWER_RANK
    top.sort(key=lambda x: x[0].concept)  # the outcome must not depend on the input order
    for cand, res, _ in top:
        if res.status == CONFLICT:
            return Selection(CONFLICT, reason=f"conflict:filings:{cand.concept}",
                             alternatives=_history(res))
    if any(not same_value(top[0][1].latest.value, res.latest.value) for _, res, _ in top[1:]):
        return Selection(CONFLICT, reason="conflict:concepts",
                         alternatives=_alternatives([(c, r) for c, r, _ in top]))

    own = {o.accession for _, _, obs in top for o in obs}
    rank_in: dict[str, int] = {}  # best rank among the other concepts each filing tagged
    for c, _, obs in [*older, *rivals]:
        for o in obs:
            rank_in[o.accession] = min(rank_in.get(o.accession, c.rank), c.rank)
    listed: dict[int, list[Obs]] = {}  # abandoned concept -> reports kept out of the history
    by_filing: dict[str, list[tuple[int, Obs]]] = {}
    for i, (c, _, obs) in enumerate(older):
        beside = any(o.accession in own for o in obs)
        clash = any(o.accession == t.accession and not same_value(o.value, t.value)
                    for o in obs for _, _, t_obs in top for t in t_obs)
        if (beside and c.rank != best) or clash:  # another measure, not an earlier version
            listed[i] = list(obs)
            continue
        for o in obs:
            if c.rank == rank_in[o.accession]:
                by_filing.setdefault(o.accession, []).append((i, o))
            else:
                listed.setdefault(i, []).append(o)
    superseded: list[Obs] = []
    for entries in by_filing.values():  # per old filing, only its best-ranked concepts are history
        if len(_clusters(sorted((o for _, o in entries), key=_when))) > 1:  # and only if they agree
            for i, o in entries:
                listed.setdefault(i, []).append(o)
        else:
            superseded.extend(o for _, o in entries)

    final = resolve_filings([o for _, _, obs in top for o in obs] + superseded)
    if final.status == CONFLICT:  # tied reports that agree pairwise but not all together
        return Selection(CONFLICT, reason="conflict:concepts", alternatives=_history(final))
    chosen_cand = next((c for c, _, _ in top if c.concept == final.latest.concept), top[0][0])
    shadowed = [_entry(r.latest, rival_why) for _, r, _ in rivals
                if not same_value(r.latest.value, final.latest.value)]
    for obs in listed.values():
        newest_listed = max(obs, key=_when)
        if not same_value(newest_listed.value, final.latest.value):
            shadowed.append(_entry(newest_listed, OLDER_FILING))
    shadowed.sort(key=lambda e: (e["concept"], e["document"]))
    return Selection(final.status, chosen=final.latest, original=final.original,
                     candidate=chosen_cand, shadowed=shadowed,
                     history=_history(final) if final.status == RESTATED else [])


def _history(res: Resolved) -> list[dict[str, str]]:
    """Every distinct value of a period, with the concept and filing that first reported it."""
    return [{"concept": o.concept, "value": str(o.value), "document": o.accession}
            for o in res.values]


def _alternatives(resolved: list[tuple[Candidate, Resolved]]) -> list[dict[str, str]]:
    return [{"concept": c.concept, "value": str(r.latest.value), "document": r.latest.accession}
            for c, r in sorted(resolved, key=lambda x: x[0].concept)]
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_periods.py tests/test_select.py -q
.venv/bin/ruff check .
```

Esperado: `55 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/periods.py src/valor/select.py tests/test_periods.py tests/test_select.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: fiscal-year labels and restatement-aware value selection"
```

### Task 12: Overrides: aplicadas por la skill, visibles y reversibles

Una override es un juicio («este concepto de extensión de la empresa es su EBIT»). **No hay aprobación** (spec, Josemi, 2026-10-21): la crea la skill y rige desde el siguiente `fetch`. En su lugar, queda visible (toda cifra que la use lleva la marca J, `gaps` la lista con su justificación y su marca `semantic`) y reversible (`remove`: la fila se conserva con `removed_at` para que sus cifras digan `missing:no_mapping`). Se exige una justificación, el signo es `1` o `-1`, dos overrides activas con la misma clave se rechazan y una retirada libera la suya. **Una override gana al mapeo** (rango `-1`, y sustituye al candidato del mismo concepto): da la cifra aunque la línea estuviera en conflicto, y lo dice la marca J. **Una override que no cambia nada tiene que decirlo**, no afirmar que «se aplicó»: `override_effects` cuenta las cifras que llevan su `override_id` y, si son cero, da el motivo (una errata en el concepto, un rango sin informes, una clave de etiqueta de PDF que solo vale en el Plan 6). Una fecha mal escrita es un `OverrideError`, no un traceback.

**Files:**
- Create: `src/valor/overrides.py`
- Test: `tests/test_overrides.py`

**Interfaces:**
- Consumes: `Store` (Task 7), `Chart` (Task 9).
- Produces: `Override` (dataclass congelada con `semantic`, `sign`, `removed_at`; `active`, `covers(period_end)`), `OverrideError`; `key_kind_of(key)`, `add_override(store, chart, *, company_id, key, line_item, from_period, to_period, reason, semantic=False, sign=1, now=None) -> Override` (queda activa), `get_override`, `remove_override(store, id, *, now=None) -> Override` (baja lógica), `overrides_for(store, company_id, *, include_removed=False)`, `override_effects(overrides, facts) -> {id: {figures, effect, why}}` (`effect` es `applied`, `no_effect`, `inactive` o `removed`).

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_overrides.py`:

```python
from datetime import date, datetime
from decimal import Decimal

import pytest

from valor.chart import load_chart
from valor.model import Fact, Source, Status
from valor.overrides import (
    OverrideError,
    add_override,
    get_override,
    key_kind_of,
    override_effects,
    overrides_for,
    remove_override,
)
from valor.store import Company, Store

NOW = datetime(2026, 10, 21, 12, 0, 0)


@pytest.fixture
def env():
    s = Store(":memory:")
    s.upsert_company(Company("sec:1", "Acme"))
    yield s, load_chart()
    s.close()


def new(s, chart, **kw):
    args = dict(company_id="sec:1", key="acme:SubscriptionRevenue", line_item="revenue",
                from_period="2019-09-30", to_period="2023-09-30", reason="Tagged as extension",
                now=NOW)
    args.update(kw)
    return add_override(s, chart, **args)


def test_an_override_is_active_at_once_with_its_justification_and_no_semantic_flag(env):
    s, chart = env
    o = new(s, chart)
    assert (o.active, o.removed_at, o.key_kind, o.semantic) == (True, None, "concept", False)
    assert (o.reason, o.created_at, o.sign) == ("Tagged as extension", "2026-10-21T12:00:00", 1)
    assert o.covers(date(2021, 9, 30)) and not o.covers(date(2024, 9, 30))
    assert [x.id for x in overrides_for(s, "sec:1")] == [o.id]


def test_a_semantic_override_is_stored_as_such(env):
    s, chart = env
    assert new(s, chart, semantic=True).semantic is True


def test_the_sign_defaults_to_plus_one_and_only_plus_or_minus_one_is_accepted(env):
    s, chart = env
    assert new(s, chart).sign == 1
    assert new(s, chart, key="acme:Capex", line_item="capex_ppe", sign=-1).sign == -1
    with pytest.raises(OverrideError, match="sign"):
        new(s, chart, key="acme:Bad", sign=2)


def test_removing_keeps_the_row_marked_and_hides_it_from_the_active_list(env):
    s, chart = env
    o = new(s, chart)
    gone = remove_override(s, o.id, now=NOW)
    assert (gone.active, gone.removed_at) == (False, "2026-10-21T12:00:00")
    assert overrides_for(s, "sec:1") == []
    assert [x.id for x in overrides_for(s, "sec:1", include_removed=True)] == [o.id]
    assert get_override(s, o.id).removed_at is not None


def test_cannot_remove_twice_or_an_unknown_id(env):
    s, chart = env
    o = new(s, chart)
    remove_override(s, o.id)
    with pytest.raises(OverrideError, match="already removed"):
        remove_override(s, o.id)
    with pytest.raises(OverrideError, match="no override"):
        remove_override(s, 999)


@pytest.mark.parametrize("kw,msg", [
    (dict(line_item="nonsense"), "unknown chart line"),
    (dict(from_period="2024-01-01", to_period="2020-01-01"), "after"),
    (dict(reason="  "), "justification"),
])
def test_invalid_overrides_are_rejected(env, kw, msg):
    s, chart = env
    with pytest.raises(OverrideError, match=msg):
        new(s, chart, **kw)


def test_an_active_duplicate_is_rejected_but_a_removed_one_frees_its_key(env):
    s, chart = env
    first = new(s, chart)
    with pytest.raises(OverrideError, match="already exists"):
        new(s, chart)
    remove_override(s, first.id)
    again = new(s, chart)  # the same key and periods, applied afresh
    assert again.id != first.id and again.active


def test_key_kind():
    assert key_kind_of("aapl:Foo") == "concept"
    assert key_kind_of("Revenue from sales") == "label"
    assert key_kind_of("Ventas: netas") == "label"


def test_a_badly_written_date_is_an_override_error_not_a_traceback(env):
    s, chart = env
    with pytest.raises(OverrideError, match="dates like"):
        new(s, chart, from_period="2019/09/30")


def fact(override_id=None, **detail):
    d = dict(detail)
    if override_id is not None:
        d["override_id"] = override_id
    return Fact("sec:1", "revenue", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                value=Decimal(1), unit="USD",
                detail=d)


def test_effects_count_figures_and_say_why_when_there_are_none(env):
    s, chart = env
    used = new(s, chart)
    unused = new(s, chart, key="acme:Typo")
    label = new(s, chart, key="Revenue from sales")
    gone = new(s, chart, key="acme:Gone")
    gone = remove_override(s, gone.id)
    facts = [fact(used.id), fact(used.id), fact(None)]
    fx = override_effects([used, unused, label, gone], facts)
    assert fx[used.id] == {"figures": 2, "effect": "applied", "why": None}
    assert fx[unused.id]["effect"] == "no_effect" and fx[unused.id]["figures"] == 0
    assert "spelling" in fx[unused.id]["why"]
    assert fx[label.id]["effect"] == "inactive" and "plan 6" in fx[label.id]["why"]
    assert fx[gone.id]["effect"] == "removed" and fx[gone.id]["figures"] == 0


@pytest.mark.parametrize("frm,to", [
    ("2022-01-01", "2024-01-01"),  # overlaps the end
    ("2017-01-01", "2019-09-30"),  # overlaps the start (touching day)
    ("2020-01-01", "2021-01-01"),  # contained
    ("2015-01-01", "2030-01-01"),  # containing
])
def test_an_overlapping_active_override_of_the_same_key_is_rejected(env, frm, to):
    s, chart = env
    first = new(s, chart)
    with pytest.raises(OverrideError, match=f"overlaps override {first.id}"):
        new(s, chart, from_period=frm, to_period=to)


def test_adjacent_ranges_and_removed_overrides_do_not_block(env):
    s, chart = env
    first = new(s, chart)
    assert new(s, chart, from_period="2023-10-01", to_period="2025-09-30").active
    assert new(s, chart, from_period="2010-01-01", to_period="2019-09-29").active
    remove_override(s, first.id)
    assert new(s, chart, from_period="2020-01-01", to_period="2021-01-01").active


def test_the_duplicate_message_names_the_existing_override(env):
    s, chart = env
    first = new(s, chart)
    with pytest.raises(OverrideError, match=f"override {first.id}"):
        new(s, chart)


def test_an_unknown_company_is_not_reported_as_a_duplicate(env):
    s, chart = env
    with pytest.raises(OverrideError, match="unknown company"):
        new(s, chart, company_id="sec:999")


def test_the_key_is_stripped_and_an_empty_key_is_rejected(env):
    s, chart = env
    o = new(s, chart, key=" acme:Y ")
    assert (o.key, o.key_kind) == ("acme:Y", "concept")
    with pytest.raises(OverrideError, match="key"):
        new(s, chart, key="   ")


def test_covers_is_inclusive_at_both_ends_and_a_one_day_range_is_accepted(env):
    s, chart = env
    o = new(s, chart)
    assert o.covers(date(2019, 9, 30)) and o.covers(date(2023, 9, 30))
    assert not o.covers(date(2019, 9, 29)) and not o.covers(date(2023, 10, 1))
    one = new(s, chart, key="acme:One", from_period="2021-09-30", to_period="2021-09-30")
    assert one.covers(date(2021, 9, 30))


def test_the_reason_is_stored_stripped(env):
    s, chart = env
    assert new(s, chart, reason="  because  ").reason == "because"


def test_a_removed_label_override_reports_removed_not_inactive(env):
    s, chart = env
    o = remove_override(s, new(s, chart, key="Revenue from sales").id)
    assert override_effects([o], [])[o.id]["effect"] == "removed"
    assert "revert" in override_effects([o], [])[o.id]["why"]
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_overrides.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.overrides'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/overrides.py`:

```python
"""Mapping overrides: a judgement the skill applies itself, kept visible and reversible.

An override says "this concept is that chart line for these periods". It outranks every mapped
candidate, so it always takes effect when its concept is reported (and the values it outranks are
listed on the figure). There is no approval gate (Josemi, 2026-10-21): what keeps overrides honest
is that every figure using one carries the judgement flag, ``valor gaps`` lists them all with their
justification, their ``semantic`` flag (set when the override changes what a figure means rather
than its name) and how many figures they changed, the interrogation of plan 4 asks about each of
them, and ``valor override remove`` undoes one. A removed override is kept, marked, so its figures
can say ``missing:no_mapping`` instead of silently looking like an untagged line.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from valor.chart import Chart
from valor.model import Fact
from valor.store import Store


class OverrideError(ValueError):
    """The override is invalid, a duplicate, or cannot be removed."""


@dataclass(frozen=True)
class Override:
    id: int
    company_id: str
    key_kind: str  # "concept" (XBRL qualified name) or "label" (PDF printed label)
    key: str
    line_item: str
    from_period: date
    to_period: date
    reason: str  # the justification, with the evidence (anchor, the filing's own label)
    created_at: str
    semantic: bool = False  # changes what the figure means, not just its name
    sign: int = 1  # -1 for a concept tagged positive that is an outflow (capex, buybacks)
    removed_at: str | None = None

    @property
    def active(self) -> bool:
        return self.removed_at is None

    def covers(self, period_end: date) -> bool:
        return self.from_period <= period_end <= self.to_period


def key_kind_of(key: str) -> str:
    """A qualified XBRL name has a prefix ("aapl:Foo"); anything else is a printed label."""
    return "concept" if ":" in key and " " not in key else "label"


def add_override(
    store: Store, chart: Chart, *, company_id: str, key: str, line_item: str,
    from_period: str, to_period: str, reason: str, semantic: bool = False, sign: int = 1,
    now: datetime | None = None,
) -> Override:
    """Store a new override. It applies from the next ``fetch`` of the company."""
    key = key.strip()
    if not key:
        raise OverrideError("a key (the concept or printed label) is required")
    if line_item not in chart.ids():
        raise OverrideError(f"unknown chart line: {line_item}")
    try:
        start, end = date.fromisoformat(from_period), date.fromisoformat(to_period)
    except ValueError as exc:
        raise OverrideError(f"--from and --to must be dates like 2019-01-01 ({exc})") from exc
    if start > end:
        raise OverrideError("from-period is after to-period")
    if not reason.strip():
        raise OverrideError("a justification is required")
    if sign not in (1, -1):
        raise OverrideError("sign must be 1 or -1")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    try:
        with store.transaction() as db:
            clash = db.execute(
                """SELECT id, from_period, to_period FROM override WHERE company_id = ? AND key = ?
                   AND removed_at IS NULL AND from_period <= ? AND to_period >= ? ORDER BY id""",
                (company_id, key, end.isoformat(), start.isoformat()),
            ).fetchone()
            if clash is not None:
                span = f"{clash['from_period']} to {clash['to_period']}"
                if (clash["from_period"], clash["to_period"]) == (start.isoformat(),
                                                                 end.isoformat()):
                    raise OverrideError(f"an active override with this company, key and periods "
                                        f"already exists: override {clash['id']}")
                raise OverrideError(f"overlaps override {clash['id']} ({span}): remove it first")
            cur = db.execute(
                """INSERT INTO override (company_id, key_kind, key, line_item, sign, from_period,
                       to_period, reason, semantic, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (company_id, key_kind_of(key), key, line_item, sign, start.isoformat(),
                 end.isoformat(), reason.strip(), int(semantic), stamp),
            )
    except sqlite3.IntegrityError as exc:
        if "UNIQUE" in str(exc):
            raise OverrideError("an active override with this company, key and periods already "
                                "exists") from exc
        raise OverrideError(f"unknown company {company_id!r} (or invalid override): {exc}") from exc
    assert cur.lastrowid is not None
    return get_override(store, cur.lastrowid)


def get_override(store: Store, override_id: int) -> Override:
    row = store.conn.execute("SELECT * FROM override WHERE id = ?", (override_id,)).fetchone()
    if row is None:
        raise OverrideError(f"no override with id {override_id}")
    return _override(row)


def remove_override(store: Store, override_id: int, *, now: datetime | None = None) -> Override:
    """Undo an override (for instance one the interrogation ruled unsupported)."""
    current = get_override(store, override_id)
    if not current.active:
        raise OverrideError(f"override {override_id} was already removed")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.transaction() as db:
        cur = db.execute("UPDATE override SET removed_at = ? WHERE id = ? AND removed_at IS NULL",
                         (stamp, override_id))
    if cur.rowcount != 1:
        raise OverrideError(f"override {override_id} was already removed")
    return get_override(store, override_id)


def overrides_for(store: Store, company_id: str, *, include_removed: bool = False
                  ) -> list[Override]:
    sql = "SELECT * FROM override WHERE company_id = ?"
    if not include_removed:
        sql += " AND removed_at IS NULL"
    rows = store.conn.execute(sql + " ORDER BY id", (company_id,)).fetchall()
    return [_override(r) for r in rows]


def _override(row: sqlite3.Row) -> Override:
    d = dict(row)
    d["from_period"] = date.fromisoformat(d["from_period"])
    d["to_period"] = date.fromisoformat(d["to_period"])
    d["semantic"] = bool(d["semantic"])
    return Override(**d)


def override_effects(overrides: Iterable[Override], facts: Iterable[Fact]) -> dict[int, dict[str, Any]]:
    """What each override did to the stored figures: how many carry it, or why none does.

    An override that changes nothing must say so (a typo in the concept, a range with no report,
    a printed-label key that only PDF figures use): "applied" is never claimed without a figure.
    """
    used = Counter(f.detail["override_id"] for f in facts
                   if f.detail and "override_id" in f.detail)
    out: dict[int, dict[str, Any]] = {}
    for o in overrides:
        figures = used.get(o.id, 0)
        if not o.active:
            out[o.id] = {"figures": 0, "effect": "removed",
                         "why": "undone: its figures revert to the mapped value, or to "
                                "missing:no_mapping if no mapped concept is reported"}
        elif o.key_kind == "label":
            out[o.id] = {"figures": 0, "effect": "inactive",
                         "why": "a printed-label key maps PDF figures (plan 6); it changes nothing "
                                "in XBRL figures"}
        elif figures:
            out[o.id] = {"figures": figures, "effect": "applied", "why": None}
        else:
            out[o.id] = {"figures": 0, "effect": "no_effect",
                         "why": "no figure uses it: the concept is not reported for this line, "
                                "unit and range of years (check its spelling and --from/--to), or "
                                "the company has not been fetched since"}
    return out
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_overrides.py -q
.venv/bin/ruff check .
```

Esperado: `23 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/overrides.py tests/test_overrides.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: overrides applied by the skill, visible and removable"
```

### Task 13: Detección de splits y ajuste por acción

Un split no se ve en una lista externa, se ve en los propios informes: el recuento de acciones de un mismo periodo salta por un ratio redondo (2, 3, 4, 7, 20, 1/10…) entre dos informes consecutivos. Las fechas de esos dos informes delimitan el evento. Un informe anterior al intervalo está en base antigua; uno posterior, en base nueva; **uno dentro del intervalo no se puede situar y su ajuste es desconocido, nunca se adivina**. Falta la mitad del problema: un split **posterior al último informe anual** no tiene un segundo informe donde aparecer. `cover_count_jump` compara el recuento de la portada (`dei:EntityCommonStockSharesOutstanding`) de un informe más reciente con el del último informe anual: un salto de 1,4 veces o más (desde 3 por 2) es un split probable. Es una heurística y la prueba dice dónde se acaba: las recompras y emisiones ordinarias no la disparan y un 5 por 4 no la dispara tampoco.

**Files:**
- Create: `src/valor/splits.py`
- Test: `tests/test_splits.py`

**Interfaces:**
- Consumes: `Obs` (Task 11).
- Produces: `SplitEvent(ratio, after, before)`, `nearest_ratio(value, tolerance=0.01)`, `share_count_jumps(observations) -> list[(ratio, earlier_filed, later_filed)]`, `detect_splits(jumps) -> list[SplitEvent]`, `basis_factor(filed, events) -> (Fraction factor, adjustment_unknown)`, `rebase(value, factor, *, shares) -> Decimal`, `explained_by_split(original, latest, *, per_share, events, original_filed, latest_filed) -> bool`; `COVER_CONCEPT`, `COVER_JUMP`, `CoverJump(...)` con `as_detail()` y `cover_count_jump(baseline, later) -> CoverJump | None`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_splits.py`:

```python
from datetime import date
from decimal import Decimal
from fractions import Fraction

from valor.select import Obs
from valor.splits import (
    COVER_CONCEPT,
    SplitEvent,
    basis_factor,
    cover_count_jump,
    detect_splits,
    explained_by_split,
    nearest_ratio,
    rebase,
    share_count_jumps,
)

D = date.fromisoformat


def obs(value, accn, filed):
    return Obs("us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding", Decimal(value), accn,
               D(filed))


def cover(value, accn, filed):
    return Obs(COVER_CONCEPT, Decimal(value), accn, D(filed))


def test_nearest_ratio_recognises_round_splits_and_reverse_splits():
    assert nearest_ratio(Decimal("3.9999")) == 4
    assert nearest_ratio(Decimal("1.5")) == Decimal("1.5")
    assert nearest_ratio(Decimal("0.1001")) == Decimal(1) / 10  # 1-for-10 reverse split
    assert nearest_ratio(Decimal("1.05")) is None  # ordinary change, not a split
    assert nearest_ratio(Decimal("1.0")) is None


def test_jumps_are_found_between_consecutive_filings_only():
    jumps = share_count_jumps([
        obs("4648913000", "A18", "2018-11-05"), obs("4648913000", "A19", "2019-10-31"),
        obs("18595652000", "A20", "2020-10-30")])
    assert jumps == [(Decimal(4), D("2019-10-31"), D("2020-10-30"))]


def test_same_day_filings_and_zero_values_are_ignored():
    assert share_count_jumps([obs("100", "A", "2020-01-01"), obs("400", "B", "2020-01-01")]) == []
    assert share_count_jumps([obs("0", "A", "2020-01-01"), obs("400", "B", "2020-02-01")]) == []


def test_jumps_of_several_periods_merge_into_one_event_with_the_tightest_bracket():
    jumps = [(Decimal(4), D("2018-11-05"), D("2020-10-30")),
             (Decimal(4), D("2019-10-31"), D("2020-10-30")),
             (Decimal(4), D("2019-10-31"), D("2021-10-29"))]
    assert detect_splits(jumps) == [SplitEvent(Fraction(4), D("2019-10-31"), D("2020-10-30"))]


def test_two_splits_with_the_same_ratio_stay_separate():
    jumps = [(Decimal(2), D("2010-01-01"), D("2011-01-01")),
             (Decimal(2), D("2018-01-01"), D("2019-01-01"))]
    assert [e.after.year for e in detect_splits(jumps)] == [2010, 2018]


def test_basis_factor_old_new_and_unplaceable_filings():
    events = [SplitEvent(Fraction(4), D("2019-10-31"), D("2020-10-30"))]
    assert basis_factor(D("2019-10-31"), events) == (Decimal(4), False)  # old basis
    assert basis_factor(D("2019-01-01"), events) == (Decimal(4), False)
    assert basis_factor(D("2020-10-30"), events) == (Decimal(1), False)  # new basis
    assert basis_factor(D("2020-03-01"), events) == (Decimal(1), True)  # in between: unknown
    two = events + [SplitEvent(Fraction(7), D("2013-06-01"), D("2014-10-01"))]
    assert basis_factor(D("2013-01-01"), two) == (Decimal(28), False)


def test_explained_by_split_for_share_counts_and_rounded_per_share_values():
    events = [SplitEvent(Fraction(4), D("2019-10-31"), D("2020-10-30"))]
    span = {"original_filed": D("2019-10-31"), "latest_filed": D("2020-10-30"), "events": events}
    assert explained_by_split(Decimal("4648913"), Decimal("18595652"), per_share=False, **span)
    assert explained_by_split(Decimal("11.89"), Decimal("2.97"), per_share=True, **span)
    assert not explained_by_split(Decimal("3.00"), Decimal("2.97"), per_share=True, **span)
    assert not explained_by_split(Decimal("5"), Decimal("5"), per_share=False, **span)


def test_an_old_split_does_not_explain_a_later_restatement():
    events = [SplitEvent(Fraction("1.5"), D("2010-01-01"), D("2011-01-01"))]
    # EPS restated by exactly 1.5 in 2022, long after the split: a genuine restatement
    assert not explained_by_split(Decimal("3.00"), Decimal("2.00"), per_share=True, events=events,
                                  original_filed=D("2021-02-01"), latest_filed=D("2022-02-01"))
    assert explained_by_split(Decimal("3.00"), Decimal("2.00"), per_share=True, events=events,
                              original_filed=D("2010-01-01"),
                              latest_filed=D("2011-06-01"))
    # a filing inside the bracket is not on either basis: not explained
    assert not explained_by_split(Decimal("3.00"), Decimal("2.00"), per_share=True, events=events,
                                  original_filed=D("2010-06-01"), latest_filed=D("2011-06-01"))


def test_explained_by_split_needs_the_combined_ratio_of_every_split_straddled():
    events = [SplitEvent(Fraction(7), D("2013-06-01"), D("2014-10-01")),
              SplitEvent(Fraction(4), D("2019-10-31"), D("2020-10-30"))]
    span = {"per_share": False, "events": events, "original_filed": D("2013-01-01"),
            "latest_filed": D("2021-01-01")}
    assert explained_by_split(Decimal("100"), Decimal("2800"), **span)  # 7 x 4
    assert not explained_by_split(Decimal("100"), Decimal("700"), **span)  # only one of them
    one = {"per_share": False, "events": events, "original_filed": D("2015-01-01"),
           "latest_filed": D("2021-01-01")}
    assert explained_by_split(Decimal("100"), Decimal("400"), **one)  # 7:1 is behind both
    assert not explained_by_split(Decimal("100"), Decimal("2800"), **one)


def test_explained_by_split_with_zero_values_or_an_ambiguous_event_is_false():
    events = [SplitEvent(Fraction(4), D("2019-10-31"), D("2020-10-30"))]
    span = {"events": events, "original_filed": D("2019-01-01"), "latest_filed": D("2021-01-01")}
    assert not explained_by_split(Decimal(0), Decimal("4"), per_share=False, **span)
    assert not explained_by_split(Decimal("4"), Decimal(0), per_share=True, **span)
    unknown = [SplitEvent(Fraction(1), D("2018-01-01"), D("2020-01-01"), ambiguous=True)]
    assert not explained_by_split(Decimal("1"), Decimal("1"), per_share=False, events=unknown,
                                  original_filed=D("2017-01-01"), latest_filed=D("2021-01-01"))


def test_conflicting_events_of_different_ratios_make_the_span_unknown():
    for jumps in ([(Decimal(2), D("2019-01-01"), D("2020-01-01")),
                   (Decimal(4), D("2019-01-01"), D("2020-01-01"))],
                  [(Decimal(3), D("2018-11-05"), D("2020-10-30")),
                   (Decimal("1.5"), D("2018-11-05"), D("2019-10-31")),
                   (Decimal(2), D("2019-10-31"), D("2020-10-30"))]):
        events = detect_splits(jumps)
        assert len(events) == 1 and events[0].ambiguous
        first, last = events[0].after, events[0].before
        assert basis_factor(first - (last - first), events)[1] is True  # before the span too
        assert basis_factor(first, events)[1] is True
        assert basis_factor(last, events) == (1, False)  # after it, the new basis is certain


def test_apple_has_two_separate_splits_and_composes_them():
    events = detect_splits([(Decimal(4), D("2019-10-31"), D("2020-10-30")),
                            (Decimal(7), D("2013-10-30"), D("2014-10-27"))])
    assert [e.ratio for e in events] == [7, 4] and not any(e.ambiguous for e in events)
    assert basis_factor(D("2013-01-01"), events) == (28, False)
    assert basis_factor(D("2015-01-01"), events) == (4, False)
    assert basis_factor(D("2021-01-01"), events) == (1, False)


def test_adjacent_intervals_of_the_same_ratio_stay_two_events():
    events = detect_splits([(Decimal(2), D("2018-01-01"), D("2019-01-01")),
                            (Decimal(2), D("2019-01-01"), D("2020-01-01"))])
    assert len(events) == 2
    assert len(detect_splits([(Decimal(2), D("2018-01-01"), D("2019-01-01")),
                              (Decimal(3), D("2019-01-01"), D("2020-01-01"))])) == 2


def test_detect_splits_does_not_depend_on_input_order():
    jumps = [(Decimal(4), D("2019-10-31"), D("2021-10-29")),
             (Decimal(4), D("2019-10-31"), D("2020-10-30")),
             (Decimal(7), D("2013-06-01"), D("2014-10-01")),
             (Decimal(4), D("2018-11-05"), D("2020-10-30"))]
    assert detect_splits(jumps) == detect_splits(list(reversed(jumps)))


def test_ratios_are_exact_so_a_split_and_its_reverse_cancel():
    events = [SplitEvent(Fraction(3), D("2010-01-01"), D("2011-01-01")),
              SplitEvent(Fraction(1, 3), D("2015-01-01"), D("2016-01-01"))]
    factor, unknown = basis_factor(D("2009-01-01"), events)
    assert factor == 1 and not unknown
    assert rebase(Decimal("1.00"), factor, shares=False) == Decimal("1.00")
    reverse = [SplitEvent(Fraction(1, 7), D("2010-01-01"), D("2011-01-01"))]
    factor, _ = basis_factor(D("2009-01-01"), reverse)
    assert rebase(Decimal("1.00"), factor, shares=False) == Decimal("7.00")
    assert rebase(Decimal("700"), factor, shares=True) == Decimal("100")
    four = basis_factor(D("2009-01-01"), [SplitEvent(Fraction(4), D("2010-01-01"), D("2011-01-01"))])[0]
    assert rebase(Decimal("100"), four, shares=True) == Decimal("400")
    assert rebase(Decimal("2.00"), four, shares=False) == Decimal("0.50")


def test_nearest_ratio_knows_the_larger_round_ratios_and_their_inverses():
    for r in (12, 15, 25, 30, 50, 100):
        assert nearest_ratio(Decimal(r)) == r
        assert nearest_ratio(Decimal(1) / r) == Fraction(1, r)
    assert nearest_ratio(Decimal("50.2")) == 50


def test_share_count_jumps_ignore_a_filing_date_with_conflicting_values():
    early, late = obs("100", "A", "2020-01-01"), obs("400", "Z", "2021-01-01")
    a, b = obs("100", "A2", "2020-06-01"), obs("999", "B2", "2020-06-01")
    assert share_count_jumps([early, a, b, late]) == share_count_jumps([early, b, a, late])
    # the ambiguous day is skipped: the two clean filings are compared directly
    assert share_count_jumps([early, a, b, late]) == [(4, D("2020-01-01"), D("2021-01-01"))]
    # a day whose filings agree is fine
    assert share_count_jumps([early, obs("400", "L1", "2021-01-01"), late]) == [
        (4, D("2020-01-01"), D("2021-01-01"))]


def test_share_count_jumps_accept_unordered_input():
    jumps = share_count_jumps([obs("18595652000", "A20", "2020-10-30"),
                               obs("4648913000", "A18", "2018-11-05"),
                               obs("4648913000", "A19", "2019-10-31")])
    assert jumps == [(Decimal(4), D("2019-10-31"), D("2020-10-30"))]


def test_cover_jump_flags_a_split_after_the_last_annual_report():
    baseline = cover("1000", "K", "2024-02-01")
    jump = cover_count_jump(baseline, [cover("1000", "Q1", "2024-05-01"),
                                       cover("4000", "Q2", "2024-08-01")])
    assert jump is not None and jump.ratio == 4 and jump.latest.accession == "Q2"
    assert jump.as_detail() == {"ratio": "4.000", "last_annual_shares": "1000",
                                "last_annual_filing": "K", "latest_shares": "4000",
                                "latest_filing": "Q2", "latest_filed": "2024-08-01"}
    assert cover_count_jump(baseline, [cover("1500", "Q", "2024-05-01")]) is not None  # 3 for 2
    assert cover_count_jump(baseline, [cover("100", "Q", "2024-05-01")]) is not None  # 1 for 10


def test_cover_jump_stops_at_ordinary_buybacks_issuance_and_five_for_four():
    baseline = cover("1000", "K", "2024-02-01")
    assert cover_count_jump(baseline, [cover("1250", "Q", "2024-05-01")]) is None  # 5 for 4
    assert cover_count_jump(baseline, [cover("970", "Q", "2024-05-01")]) is None  # buy-back
    assert cover_count_jump(baseline, [cover("1100", "Q", "2024-05-01")]) is None  # issuance
    assert cover_count_jump(baseline, []) is None
    # counts filed before the baseline, or on the same day, are not "later"
    assert cover_count_jump(baseline, [cover("4000", "Q", "2024-02-01")]) is None
    assert cover_count_jump(cover("0", "K", "2024-02-01"), [cover("4000", "Q", "2024-05-01")]) is None


def test_cover_jump_uses_the_latest_by_date_even_if_it_is_lower_than_an_earlier_count():
    baseline = cover("1000", "K", "2024-02-01")
    later = [cover("4000", "Q2", "2024-05-01"), cover("1000", "Q3", "2024-08-01")]
    assert cover_count_jump(baseline, later) is None  # the latest count is back at the baseline
    assert cover_count_jump(baseline, list(reversed(later))) is None


def test_cover_jump_ignores_counts_of_zero_or_below():
    baseline = cover("1000", "K", "2024-02-01")
    assert cover_count_jump(baseline, [cover("0", "Q", "2024-05-01")]) is None
    assert cover_count_jump(baseline, [cover("-4000", "Q", "2024-05-01")]) is None
    jump = cover_count_jump(baseline, [cover("4000", "Q1", "2024-05-01"), cover("0", "Q2", "2024-08-01")])
    assert jump is not None and jump.latest.accession == "Q1"


def test_cover_jump_boundary_is_inclusive_at_one_point_four():
    baseline = cover("1000", "K", "2024-02-01")
    assert cover_count_jump(baseline, [cover("1400", "Q", "2024-05-01")]) is not None
    assert cover_count_jump(baseline, [cover("1399", "Q", "2024-05-01")]) is None
    big = cover("1400", "K", "2024-02-01")
    assert cover_count_jump(big, [cover("1000", "Q", "2024-05-01")]) is not None  # 1/1.4
    assert cover_count_jump(big, [cover("1001", "Q", "2024-05-01")]) is None


def test_explained_by_split_needs_a_split_whose_bracket_lies_between_the_filings():
    none = {"events": [], "original_filed": D("2019-01-01"), "latest_filed": D("2021-01-01")}
    assert not explained_by_split(Decimal("1.00"), Decimal("1.02"), per_share=True, **none)
    assert not explained_by_split(Decimal("100"), Decimal("101"), per_share=False, **none)
    events = [SplitEvent(Fraction(4), D("2019-10-31"), D("2020-10-30"))]
    inside = {"events": events, "original_filed": D("2019-01-01"), "latest_filed": D("2020-06-01")}
    assert not explained_by_split(Decimal("100"), Decimal("400"), per_share=False, **inside)
    edge = {"events": events, "original_filed": D("2019-01-01"), "latest_filed": D("2020-10-30")}
    assert explained_by_split(Decimal("100"), Decimal("400"), per_share=False, **edge)


def test_ambiguous_span_runs_from_the_earliest_start_to_the_latest_end():
    jumps = [(Fraction(2), D("2019-01-01"), D("2020-01-01")),
             (Fraction(4), D("2019-06-01"), D("2021-01-01"))]
    events = detect_splits(jumps)
    assert events == [SplitEvent(Fraction(1), D("2019-01-01"), D("2021-01-01"), ambiguous=True)]
    assert basis_factor(D("2020-06-01"), events)[1] is True  # inside the longer bracket
    assert basis_factor(D("2021-01-01"), events) == (1, False)


def test_three_touching_events_become_one_ambiguous_span():
    events = detect_splits([(Fraction(2), D("2019-01-01"), D("2019-07-01")),
                            (Fraction(4), D("2019-06-01"), D("2020-03-01")),
                            (Fraction(3), D("2020-01-01"), D("2020-07-01"))])
    assert events == [SplitEvent(Fraction(1), D("2019-01-01"), D("2020-07-01"), ambiguous=True)]


def test_an_unknown_adjustment_is_not_cleared_by_a_later_ambiguous_event():
    events = [SplitEvent(Fraction(4), D("2010-01-01"), D("2012-01-01")),
              SplitEvent(Fraction(1), D("2000-01-01"), D("2001-01-01"), ambiguous=True)]
    assert basis_factor(D("2011-01-01"), events)[1] is True


def test_tolerances_hold_at_their_boundaries():
    counts = {"per_share": False, "events": [SplitEvent(Fraction(4), D("2019-10-31"),
                                                         D("2020-10-30"))],
              "original_filed": D("2019-01-01"), "latest_filed": D("2021-01-01")}
    assert explained_by_split(Decimal(100), Decimal(404), **counts)  # +1% exactly
    assert explained_by_split(Decimal(100), Decimal(396), **counts)  # -1% exactly
    assert not explained_by_split(Decimal(100), Decimal(405), **counts)
    assert not explained_by_split(Decimal(100), Decimal(395), **counts)
    per_share = {**counts, "per_share": True}
    assert explained_by_split(Decimal("4.12"), Decimal("1.00"), **per_share)  # +3% exactly
    assert explained_by_split(Decimal("3.88"), Decimal("1.00"), **per_share)  # -3% exactly
    assert not explained_by_split(Decimal("4.13"), Decimal("1.00"), **per_share)
    assert not explained_by_split(Decimal("3.87"), Decimal("1.00"), **per_share)
    assert nearest_ratio(Decimal("4.04")) == 4 and nearest_ratio(Decimal("3.96")) == 4
    assert nearest_ratio(Decimal("4.05")) is None and nearest_ratio(Decimal("3.95")) is None


def test_nearest_ratio_knows_seven_and_twenty():
    assert nearest_ratio(Decimal(7)) == 7 and nearest_ratio(Decimal(20)) == 20
    assert nearest_ratio(Decimal(1) / 7) == Fraction(1, 7)
    assert nearest_ratio(Decimal(1) / 20) == Fraction(1, 20)
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_splits.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.splits'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/splits.py`:

```python
"""Stock splits, found in the filings themselves, and the per-share adjustment they imply.

A split shows up as the same period's share count jumping by a round ratio between two
consecutive filings (weighted shares 4,648,913 then 18,595,652). The two filing dates bracket
the split: a figure whose latest filing is on or before the earlier date is on the old basis,
one on or after the later date is on the new basis, and one in between cannot be placed (its
adjustment is unknown, never guessed).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction
from typing import Any

from valor.numbers import same_value
from valor.select import Obs

_BASE = [Fraction(x) for x in ("3/2", "2", "5/2", "3", "4", "5", "6", "7", "8", "10", "12", "15",
                               "20", "25", "30", "50", "100")]
SPLIT_RATIOS = sorted(_BASE + [1 / r for r in _BASE])
SHARE_TOLERANCE = Decimal("0.01")  # share counts are exact integers
PER_SHARE_TOLERANCE = Decimal("0.03")  # per-share figures carry two-decimal rounding

# Share count on the cover page of a filing (10-K or 10-Q): the only place a split that happened
# after the last annual report shows up in the data. A jump of this size between the last 10-K
# and the latest cover is never ordinary buy-back or issuance; whether it is a split or something
# else, the per-share history cannot be put on the current basis, so it is not offered as such.
COVER_CONCEPT = "dei:EntityCommonStockSharesOutstanding"
COVER_JUMP = Decimal("1.4")  # 3-for-2 (1.5) and anything bigger is caught; 5-for-4 is not


def _decimal(ratio: Fraction) -> Decimal:
    return Decimal(ratio.numerator) / Decimal(ratio.denominator)


@dataclass(frozen=True)
class SplitEvent:
    ratio: Fraction  # new shares per old share: 4 for a 4-for-1 split, 1/10 for 1-for-10 reverse
    after: date  # a filing known to be on the old basis
    before: date  # a filing known to be on the new basis
    # Several different ratios fit the same stretch of filings (a 3-for-1 that is also 1.5 then 2):
    # which one happened is not known, so everything up to ``before`` is unplaceable.
    ambiguous: bool = False


def nearest_ratio(value: Decimal, tolerance: Decimal = SHARE_TOLERANCE) -> Fraction | None:
    for candidate in SPLIT_RATIOS:
        if abs(value / _decimal(candidate) - 1) <= tolerance:
            return candidate
    return None


def share_count_jumps(observations: list[Obs]) -> list[tuple[Fraction, date, date]]:
    """(ratio, earlier filing, later filing) wherever consecutive filings jump by a split ratio.

    A filing date on which the filings disagree about the count is skipped: which of them is
    "the" count of that day would otherwise be decided by accession order.
    """
    by_day: dict[date, list[Decimal]] = {}
    for o in observations:
        by_day.setdefault(o.filed, []).append(o.value)
    days = sorted((d, v[0]) for d, v in by_day.items() if all(same_value(v[0], x) for x in v))
    jumps = []
    for (earlier, a), (later, b) in zip(days, days[1:], strict=False):
        if a == 0 or b == 0:
            continue
        ratio = nearest_ratio(b / a)
        if ratio is not None:
            jumps.append((ratio, earlier, later))
    return jumps


def detect_splits(jumps: list[tuple[Fraction, date, date]]) -> list[SplitEvent]:
    """Merge the jumps seen on many periods and lines into one event per split.

    Events of different ratios whose brackets overlap cannot both be right: the whole stretch they
    cover becomes one ambiguous event instead of being compounded or having one picked.
    """
    events: list[SplitEvent] = []
    for ratio in sorted({Fraction(j[0]) for j in jumps}):
        current: tuple[date, date] | None = None
        for _, a, b in sorted((j for j in jumps if j[0] == ratio), key=lambda j: (j[1], j[2])):
            if current is not None and max(current[0], a) < min(current[1], b):
                current = (max(current[0], a), min(current[1], b))
                continue
            if current is not None:
                events.append(SplitEvent(ratio, *current))
            current = (a, b)
        if current is not None:
            events.append(SplitEvent(ratio, *current))
    return _resolve_conflicts(events)


def _resolve_conflicts(events: list[SplitEvent]) -> list[SplitEvent]:
    groups: list[list[SplitEvent]] = []
    for event in sorted(events, key=lambda e: (e.after, e.before, e.ratio)):
        touching = [g for g in groups if any(
            e.ratio != event.ratio and event.after < e.before and e.after < event.before for e in g)]
        merged = [event]
        for g in touching:
            groups.remove(g)
            merged.extend(g)
        groups.append(merged)
    resolved = [g[0] if len(g) == 1 else SplitEvent(
        Fraction(1), min(e.after for e in g), max(e.before for e in g), ambiguous=True)
        for g in groups]
    return sorted(resolved, key=lambda e: (e.after, e.before, e.ratio))


def basis_factor(filed: date, events: list[SplitEvent]) -> tuple[Fraction, bool]:
    """(factor to bring a figure to the latest basis, adjustment_unknown)."""
    factor, unknown = Fraction(1), False
    for event in events:
        if event.ambiguous:
            unknown = unknown or filed < event.before
        elif filed <= event.after:
            factor *= event.ratio
        elif filed < event.before:
            unknown = True
    return factor, unknown


def rebase(value: Decimal, factor: Fraction, *, shares: bool) -> Decimal:
    """A share count is multiplied by the factor, a per-share figure divided by it (exactly)."""
    if shares:
        return value * factor.numerator / factor.denominator
    return value * factor.denominator / factor.numerator


def explained_by_split(original: Decimal, latest: Decimal, *, per_share: bool,
                       events: list[SplitEvent], original_filed: date,
                       latest_filed: date) -> bool:
    """True when a later filing differs from the earlier one by exactly the splits between them.

    Only splits whose bracket lies between the two filings count: an old split cannot explain a
    restatement made years later, and the combined ratio of all of them is what must match.
    """
    if original == 0 or latest == 0:
        return False
    between = [e for e in events if original_filed <= e.after and latest_filed >= e.before]
    if not between or any(e.ambiguous for e in between):
        return False
    combined = Fraction(1)
    for e in between:
        combined *= e.ratio
    ratio = original / latest if per_share else latest / original
    tolerance = PER_SHARE_TOLERANCE if per_share else SHARE_TOLERANCE
    return abs(ratio / _decimal(combined) - 1) <= tolerance


@dataclass(frozen=True)
class CoverJump:
    ratio: Decimal  # latest cover count / cover count of the last annual report
    baseline: Obs  # the last annual report's cover count
    latest: Obs  # the latest cover count, filed after the baseline

    def as_detail(self) -> dict[str, Any]:
        return {"ratio": str(self.ratio.quantize(Decimal("0.001"))),
                "last_annual_shares": str(self.baseline.value),
                "last_annual_filing": self.baseline.accession,
                "latest_shares": str(self.latest.value),
                "latest_filing": self.latest.accession, "latest_filed": self.latest.filed.isoformat()}


def cover_count_jump(baseline: Obs, later: list[Obs]) -> CoverJump | None:
    """The latest cover count filed after the baseline, if it is a jump (up or down)."""
    newer = [o for o in later if o.filed > baseline.filed and o.value > 0]
    if baseline.value <= 0 or not newer:
        return None
    latest = max(newer, key=lambda o: (o.filed, o.accession))
    ratio = latest.value / baseline.value
    if ratio >= COVER_JUMP or ratio <= 1 / COVER_JUMP:
        return CoverJump(ratio, baseline, latest)
    return None
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_splits.py -q
.venv/bin/ruff check .
```

Esperado: `29 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/splits.py tests/test_splits.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: stock split detection from filings and cover pages"
```

### Task 14: Normalizador: de hechos crudos al plan de cuentas

Es la pieza central. Reglas que las pruebas fijan: etiqueta de año por el informe propio (también para un cierre en enero); solo cuentan los hechos de informes **anuales** (un 10-Q que repite el balance de cierre no cambia ni el valor, ni la procedencia, ni la marca `restated`); los pagos del flujo de caja salen negativos por `sign`; hechos en otra moneda se descartan **y se cuentan**; una override activa con un concepto de extensión da la cifra con las marcas `judgement` y `detail.override_id`/`override_semantic`, con su signo; **una override gana al mapeo** (también cuando coincide con un concepto estándar: sigue siendo un juicio y lleva J); una override retirada deja `missing:no_mapping`; una reexpresión conserva el valor original y la cadena entera (`detail.history`); **los candidatos tienen rango**: el concepto de mayor rango gana y los de rango menor con otro valor quedan en `detail.shadowed` (el caso Walmart, también con cierre en enero), sin conflicto; `net_profit` y `net_profit_attrib` siguen la regla de la decisión 16; el efectivo restringido y los fondos de clientes no entran en `cash`; y los splits ajustan las cifras por acción o las dejan `missing:split_adjustment_unknown`, sin marcar como reexpresadas las diferencias que el split explica. **Review Focus 6**: si la portada más reciente muestra un salto de acciones respecto al último informe anual, todas las cifras por acción salen `missing:split_adjustment_unknown`; la base es la portada del **propio último informe anual** (si no tiene recuento, o tiene varios distintos como un emisor de dos clases, el resultado es `not_available` y se dice: comparar con la portada de un informe más viejo culparía al trimestre de un split anterior). El umbral (1,4) se prueba en 1,5, 1,39, 0,66 y 0,72.

`interim.py` guarda (decisión 19) los hechos de 10-Q posteriores al último informe anual, con la marca `interim`, su inicio y `detail.months`, aparte de la serie anual: el trimestre y los nueve meses acumulados de un 10-Q conviven; nada se deriva (el 9M − 6M, el LTM y lo anualizado son del Plan 2). Los mismos rangos y condiciones que la serie anual (la puerta de `net_profit` mira también el saldo de minoritarios, que es un instante), las mismas override y el mismo rastro `shadowed`; los límites de 55 y 300 días se prueban en 54, 55, 300 y 301.

**Files:**
- Create: `src/valor/normalise.py`, `src/valor/interim.py`
- Modify: `src/valor/overrides.py` (`conflict_detail`; `override_effects` cuenta `detail.override_ids`), `tests/test_overrides.py`
- Test: `tests/rawfacts.py` (apoyo), `tests/test_normalise.py`, `tests/test_normalise_splits.py`, `tests/test_interim.py`

**Interfaces:**
- Consumes: Tasks 6, 9, 11, 12 y 13.
- Produces: `normalise(company_id, raw, chart, mapping, *, overrides=(), years=12, source=Source.SEC_XBRL) -> NormaliseResult(facts, currency, labels, dropped_other_currency, splits, cover_check, cover_jump, interim, label_collisions, currency_tie)`; `extension_gaps(raw, overrides=()) -> list[dict]` (conceptos de extensión de la empresa sin mapear, para `valor gaps`); `reporting_currency(annual) -> (moneda, descartados)`; `NormaliseError`. En `interim.py`: `is_interim_form`, `is_interim_duration`, `months_of`, `interim_figures(...) -> list[Fact]`. Razones de ausencia: las constantes de `model.py`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/rawfacts.py`:

```python
"""Builders for RawFact lists and a normaliser runner, shared by the normaliser tests."""

from datetime import date
from decimal import Decimal

from valor.chart import load_us_gaap
from valor.normalise import normalise
from valor.sec.facts import RawFact

D = date.fromisoformat
CHART, MAPPING = load_us_gaap()
FILED = {2017: "2017-11-01", 2018: "2018-11-01", 2019: "2019-11-01", 2020: "2020-11-01",
         2021: "2021-11-01"}


def flow(concept, year, val, *, unit="USD", accn=None, fy=None, filed=None, form="10-K",
         start=None, end=None, taxonomy="us-gaap", prefix=None, fp="FY"):
    end = end or f"{year}-09-30"
    start = start or f"{year - 1}-10-01"
    return RawFact(f"{prefix or taxonomy}:{concept}", unit, D(start), D(end), Decimal(val),
                   accn or f"A{fy or year}", form, D(filed or FILED[fy or year]), fy or year, fp)


def inst(concept, year, val, *, unit="USD", accn=None, fy=None, filed=None, form="10-K",
         end=None, fp="FY"):
    end = end or f"{year}-09-30"
    return RawFact(f"us-gaap:{concept}", unit, None, D(end), Decimal(val),
                   accn or f"A{fy or year}", form, D(filed or FILED[fy or year]), fy or year, fp)


def run(raw, **kw):
    return normalise("sec:1", raw, CHART, MAPPING, **kw)


def pick(result, line, year):
    [f] = [f for f in result.facts if f.line_item == line and f.fiscal_year == year]
    return f


def cover(shares, *, accn, filed, form="10-K", fy=2021):
    """The share count on the cover page of a filing (dei:EntityCommonStockSharesOutstanding)."""
    return RawFact("dei:EntityCommonStockSharesOutstanding", "shares", None, D(filed),
                   Decimal(shares), accn, form, D(filed), fy, "FY")
```

Fichero `tests/test_normalise.py`:

```python
from datetime import date
from decimal import Decimal

import pytest
from rawfacts import CHART, FILED, MAPPING, flow, inst, pick, run

from valor.marks import mark
from valor.model import Flag, Status
from valor.normalise import NormaliseError, extension_gaps
from valor.overrides import Override

D = date.fromisoformat

BASE = [
    flow("Revenues", 2019, 100_000_000), flow("Revenues", 2020, 110_000_000),
    flow("Revenues", 2021, 120_000_000),
    # the comparatives, each carrying the FILING's fy (the trap)
    flow("Revenues", 2020, 110_000_000, fy=2021), flow("Revenues", 2019, 100_000_000, fy=2020),
]


def test_an_own_period_end_is_preferred_to_a_later_comparative_only_one_of_the_same_label():
    # The FY2022 report also shows a column ending 15 Jan 2022: it rounds to fiscal 2021 but is no
    # report's own period, so it must not stand in for 30 Sep 2021.
    new = dict(fy=2022, accn="A2022", filed="2022-11-01")
    odd = flow("Revenues", 0, 7, start="2021-01-16", end="2022-01-15", **new)
    raw = BASE + [flow("Revenues", 2022, 130_000_000, **new), odd]
    f = pick(run(raw, years=3), "revenue", 2021)
    assert (f.period_end, f.value) == ("2021-09-30", Decimal(120_000_000))


def test_a_missing_year_before_a_leap_day_end_is_shifted_to_a_real_date():
    raw = [flow("Revenues", 2023, 5, fy=2023, accn="L", filed="2024-04-01",
                start="2023-03-01", end="2024-02-29")]
    assert pick(run(raw, years=2), "revenue", 2022).period_end == "2023-02-28"


def test_each_period_gets_its_own_fiscal_year_and_the_latest_filing_provenance():
    r = run(BASE, years=3)
    assert [pick(r, "revenue", y).value for y in (2019, 2020, 2021)] == [
        Decimal(100_000_000), Decimal(110_000_000), Decimal(120_000_000)]
    f = pick(r, "revenue", 2020)
    assert (f.status, f.concept, f.document) == (Status.OFFICIAL, "us-gaap:Revenues", "A2021")
    assert (f.period_start, f.period_end, f.currency, f.unit) == (
        "2019-10-01", "2020-09-30", "USD", "USD")
    assert pick(r, "revenue", 2021).flags == ()


def test_outflows_are_stored_negative_using_the_mapping_sign():
    raw = BASE + [flow("PaymentsToAcquirePropertyPlantAndEquipment", 2021, 7_000_000),
                  flow("NetCashProvidedByUsedInOperatingActivities", 2021, 30_000_000)]
    r = run(raw, years=3)
    assert pick(r, "capex_ppe", 2021).value == Decimal(-7_000_000)
    assert pick(r, "cfo", 2021).value == Decimal(30_000_000)


def test_missing_reasons_distinguish_not_tagged_from_no_filing():
    r = run(BASE, years=5)
    assert pick(r, "gross_profit", 2021).reason == "not_tagged"
    older = pick(r, "revenue", 2017)
    assert (older.status, older.reason, older.value) == (
        Status.MISSING, "no_filing_for_year", None)
    assert older.period_end == "2017-09-30"  # shifted from the latest known period end
    # 2018 has no own filing and no data in this synthetic company either
    assert pick(r, "revenue", 2018).reason == "no_filing_for_year"


def test_comparative_only_year_is_available_but_flagged_as_derived():
    raw = BASE + [flow("Revenues", 2018, 90_000_000, fy=2019, filed=FILED[2019], accn="A2019")]
    f = pick(run(raw, years=4), "revenue", 2018)
    assert f.value == Decimal(90_000_000)
    assert f.detail["fiscal_year_derived"] is True


def test_quarterly_and_multi_year_flows_are_ignored():
    raw = [flow("Revenues", 2021, 60_000_000, start="2021-04-01"),  # six months
           flow("Revenues", 2021, 300_000_000, start="2018-10-01"),  # three years
           flow("NetCashProvidedByUsedInInvestingActivities", 2021, 1)]
    assert pick(run(raw, years=1), "revenue", 2021).status == Status.MISSING


def test_instants_only_count_at_annual_period_ends():
    raw = BASE + [inst("Assets", 2021, 500_000_000),
                  inst("Assets", 2021, 999, end="2021-06-30", form="10-Q", accn="Q3")]
    r = run(raw, years=3)
    assert pick(r, "total_assets", 2021).value == Decimal(500_000_000)


RFCC = "RevenueFromContractWithCustomerExcludingAssessedTax"


def test_a_higher_ranked_revenue_concept_wins_and_the_wider_one_is_listed_not_a_conflict():
    # Walmart: Revenues (with membership income) 120 beside the contract revenue 118.
    raw = BASE + [flow(RFCC, 2021, 118_000_000)]
    f = pick(run(raw, years=3), "revenue", 2021)
    assert (f.status, f.value, f.concept) == (
        Status.OFFICIAL, Decimal(118_000_000), f"us-gaap:{RFCC}")
    assert f.detail["shadowed"] == [{"concept": "us-gaap:Revenues", "value": "120000000",
                                     "document": "A2021", "why": "lower_rank"}]


def test_the_walmart_shape_holds_in_a_january_year_end_and_across_years():
    # Revenues in every year; the contract revenue only from fiscal 2022: each year takes the best
    # concept it has, and the years before the change are not conflicts.
    f23 = dict(accn="R23", fy=2023, filed="2024-03-20")
    f22 = dict(accn="R22", fy=2022, filed="2023-03-22")
    raw = [flow("Revenues", 0, 900, start="2023-02-05", end="2024-02-03", **f23),
           flow("Revenues", 0, 800, start="2022-01-30", end="2023-02-04", **f23),
           flow("Revenues", 0, 800, start="2022-01-30", end="2023-02-04", **f22),
           flow(RFCC, 0, 880, start="2023-02-05", end="2024-02-03", **f23),
           flow(RFCC, 0, 785, start="2022-01-30", end="2023-02-04", **f23),
           flow(RFCC, 0, 785, start="2022-01-30", end="2023-02-04", **f22),
           inst("Assets", 0, 5_000, end="2024-02-03", **f23)]
    r = run(raw, years=2)
    assert [(f.fiscal_year, f.value, f.status) for f in r.facts if f.line_item == "revenue"] == [
        (2022, Decimal(785), Status.OFFICIAL), (2023, Decimal(880), Status.OFFICIAL)]
    assert pick(r, "revenue", 2023).detail["shadowed"][0]["value"] == "900"


def test_two_concepts_of_equal_rank_with_different_values_still_conflict():
    # Lease obligations: the two tags are synonyms (tied), so two values are a real conflict.
    raw = BASE + [inst("CapitalLeaseObligationsCurrent", 2021, 10),
                  inst("FinanceLeaseLiabilityCurrent", 2021, 12)]
    f = pick(run(raw, years=3), "lease_current", 2021)
    assert (f.status, f.value, f.reason) == (Status.CONFLICT, None, "conflict:concepts")
    assert {a["concept"] for a in f.detail["alternatives"]} == {
        "us-gaap:CapitalLeaseObligationsCurrent", "us-gaap:FinanceLeaseLiabilityCurrent"}


def test_restated_period_uses_the_later_filing_and_keeps_the_original():
    raw = BASE + [flow("Revenues", 2019, 95_000_000, fy=2021, accn="A2021")]
    f = pick(run(raw, years=3), "revenue", 2019)
    assert f.value == Decimal(95_000_000) and f.document == "A2021"
    assert f.flags == (Flag.RESTATED,)
    assert f.detail == {"original_value": "100000000", "original_document": "A2019",
                        "restated_in": "A2021",
                        "history": [{"concept": "us-gaap:Revenues", "value": "100000000",
                                     "document": "A2019"},
                                    {"concept": "us-gaap:Revenues", "value": "95000000",
                                     "document": "A2021"}]}


def test_successive_restatements_stay_restated_and_keep_the_whole_chain():
    # Coca-Cola 2017: each annual report corrected the figure again.
    raw = BASE + [flow("Revenues", 2019, 95_000_000, fy=2020, accn="A2020"),
                  flow("Revenues", 2019, 90_000_000, fy=2021, accn="A2021")]
    f = pick(run(raw, years=3), "revenue", 2019)
    assert (f.status, f.value, f.document) == (Status.OFFICIAL, Decimal(90_000_000), "A2021")
    assert f.flags == (Flag.RESTATED,)
    assert [(h["value"], h["document"]) for h in f.detail["history"]] == [
        ("100000000", "A2019"), ("95000000", "A2020"), ("90000000", "A2021")]
    assert f.detail["original_value"] == "100000000"


def test_two_original_filings_of_the_same_day_that_disagree_are_a_conflict():
    raw = BASE + [flow("Revenues", 2021, 118_000_000, accn="B2021")]  # same day as A2021
    f = pick(run(raw, years=3), "revenue", 2021)
    assert f.status == Status.CONFLICT and f.reason == "conflict:filings:us-gaap:Revenues"


def test_a_10k_a_supersedes_the_original_filed_the_same_day():
    # the amendment's accession sorts BEFORE the original's: only the amendment mark orders it
    raw = BASE + [flow("Revenues", 2021, 118_000_000, accn="0A2021/A", form="10-K/A")]
    f = pick(run(raw, years=3), "revenue", 2021)
    assert (f.status, f.value, f.document) == (Status.OFFICIAL, Decimal(118_000_000), "0A2021/A")
    assert f.flags == (Flag.RESTATED,) and f.detail["original_document"] == "A2021"


def test_a_concept_renamed_in_the_newest_filing_is_a_restatement_not_a_conflict():
    # FY2019: the 2019 10-K said Revenues 100; the 2021 10-K re-tagged it with the contract
    # concept at 98. The old concept is history of the new one.
    raw = BASE + [flow(RFCC, 2019, 98_000_000, fy=2021, accn="A2021")]
    f = pick(run(raw, years=3), "revenue", 2019)
    assert (f.status, f.value, f.concept) == (Status.OFFICIAL, Decimal(98_000_000),
                                              f"us-gaap:{RFCC}")
    assert f.flags == (Flag.RESTATED,)
    assert [h["concept"] for h in f.detail["history"]] == [
        "us-gaap:Revenues", f"us-gaap:{RFCC}"]


def test_per_share_and_share_units_follow_the_reporting_currency():
    raw = BASE + [flow("EarningsPerShareDiluted", 2021, "6.13", unit="USD/shares"),
                  flow("WeightedAverageNumberOfDilutedSharesOutstanding", 2021, 15_812_547_000,
                       unit="shares")]
    r = run(raw, years=3)
    eps = pick(r, "eps_diluted", 2021)
    assert (eps.value, eps.unit, eps.currency) == (Decimal("6.13"), "USD/shares", "USD")
    sh = pick(r, "shares_diluted", 2021)
    assert (sh.unit, sh.currency) == ("shares", None)


def test_facts_in_a_foreign_currency_are_dropped_and_counted():
    raw = BASE + [flow("Revenues", 2021, 1, unit="JPY", accn="A2021")]
    r = run(raw, years=3)
    assert r.currency == "USD" and r.dropped_other_currency == 1
    assert pick(r, "revenue", 2021).value == Decimal(120_000_000)


def test_only_the_standard_taxonomies_decide_the_reporting_currency():
    ext = [flow(f"Ext{i}", 2021, 1, unit="JPY", prefix="acme") for i in range(6)]
    r = run(BASE + ext, years=3)
    assert (r.currency, r.dropped_other_currency) == ("USD", 0)


def test_a_currency_tie_is_decided_alphabetically_and_recorded_whatever_the_input_order():
    usd, eur = flow("Revenues", 2021, 1), flow("Revenues", 2021, 1, unit="EUR")
    for raw in ([usd, eur], [eur, usd]):
        r = run(raw, years=1)
        assert (r.currency, r.currency_tie) == ("EUR", ("EUR", "USD"))
    assert run(BASE, years=3).currency_tie == ()


def test_no_annual_flow_at_all_is_a_normalise_error_not_a_crash():
    with pytest.raises(NormaliseError, match="annual"):
        run([inst("Assets", 2021, 500)])


def test_a_zero_eps_restated_to_a_loss_is_flagged_restated():
    raw = BASE + [flow("EarningsPerShareDiluted", 2020, "0.00", unit="USD/shares"),
                  flow("EarningsPerShareDiluted", 2020, "-0.40", unit="USD/shares", fy=2021,
                       accn="A2021")]
    f = pick(run(raw, years=3), "eps_diluted", 2020)
    assert (f.value, f.flags) == (Decimal("-0.40"), (Flag.RESTATED,))


def test_a_zero_outflow_is_zero_not_negative_zero():
    f = pick(run(BASE + [flow("PaymentsToAcquirePropertyPlantAndEquipment", 2021, 0)], years=3),
             "capex_ppe", 2021)
    assert str(f.value) == "0"


def test_no_monetary_facts_is_an_error():
    with pytest.raises(NormaliseError):
        run([flow("WeightedAverageNumberOfDilutedSharesOutstanding", 2021, 5, unit="shares")])


def test_a_broad_concept_used_as_highly_liquid_carries_the_judgement_flag():
    raw = BASE + [inst("MarketableSecuritiesCurrent", 2021, 40_000_000)]
    f = pick(run(raw, years=3), "marketable_current", 2021)
    assert f.flags == (Flag.JUDGEMENT,)


def test_a_10q_repeating_a_year_end_balance_changes_neither_value_nor_provenance():
    # The 10-Q for the first quarter of FY2022 shows the 30 Sep 2021 balance sheet again, here
    # reclassified. Only annual reports define the figures of a year.
    raw = BASE + [inst("Assets", 2021, 500_000_000),
                  inst("Assets", 2021, 777, form="10-Q", accn="Q1-22", fy=2022,
                       filed="2022-02-01")]
    f = pick(run(raw, years=3), "total_assets", 2021)
    assert (f.value, f.document, f.flags) == (Decimal(500_000_000), "A2021", ())
    assert "original_value" not in f.detail


def test_a_january_year_end_is_labelled_with_the_issuers_fy_not_the_calendar_year():
    # Retailer: fiscal 2023 ends 3 Feb 2024 and its 10-K says fy=2023; the comparative column
    # (4 Feb 2023) sits inside that 10-K stamped fy=2023 too, and is itself fiscal 2022.
    f23 = dict(accn="R23", fy=2023, filed="2024-03-20")
    f22 = dict(accn="R22", fy=2022, filed="2023-03-22")
    raw = [flow("Revenues", 0, 900, start="2023-02-05", end="2024-02-03", **f23),
           flow("Revenues", 0, 800, start="2022-01-30", end="2023-02-04", **f23),
           flow("Revenues", 0, 800, start="2022-01-30", end="2023-02-04", **f22),
           flow("Revenues", 0, 700, start="2021-01-31", end="2022-01-29", **f22),
           inst("Assets", 0, 5_000, end="2024-02-03", **f23)]
    r = run(raw, years=3)
    assert [(f.fiscal_year, f.period_end, f.value) for f in r.facts if f.line_item == "revenue"] == [
        (2021, "2022-01-29", Decimal(700)), (2022, "2023-02-04", Decimal(800)),
        (2023, "2024-02-03", Decimal(900))]
    assert pick(r, "total_assets", 2023).value == Decimal(5_000)


def test_a_value_that_returns_to_the_original_is_flagged_as_reverted():
    raw = BASE + [flow("Revenues", 2019, 95_000_000, fy=2020, accn="A2020"),
                  flow("Revenues", 2019, 100_000_000, fy=2021, accn="A2021")]
    f = pick(run(raw, years=3), "revenue", 2019)
    assert f.flags == (Flag.RESTATED,) and f.detail["reverted"] is True
    assert len(f.detail["history"]) == 2


# ---- net profit: one concept, two meanings -------------------------------------------------

def _minority_tags():
    """The gate of the mapping's profit candidate (what the figure must report as absent)."""
    [gated] = [c for c in MAPPING.for_line("net_profit") if c.unless_tagged]
    return list(gated.unless_tagged)


MINORITY_TAGS = _minority_tags()


def test_net_profit_is_net_income_for_a_filer_that_tags_no_minorities():
    # Apple-like: NetIncomeLoss only. It is the profit, and also the parent's share.
    r = run(BASE + [flow("NetIncomeLoss", 2021, 20_000_000), inst("Assets", 2021, 500_000_000)],
            years=3)
    profit, attrib = pick(r, "net_profit", 2021), pick(r, "net_profit_attrib", 2021)
    assert (profit.status, profit.value) == (Status.OFFICIAL, Decimal(20_000_000))
    assert (profit.concept, profit.detail["none_tagged"]) == ("us-gaap:NetIncomeLoss",
                                                              MINORITY_TAGS)
    assert attrib.value == profit.value and "none_tagged" not in attrib.detail


def test_net_profit_says_the_gate_balance_was_not_looked_for_when_the_year_has_no_balance_sheet():
    r = run(BASE + [flow("NetIncomeLoss", 2021, 20_000_000)], years=3)
    profit = pick(r, "net_profit", 2021)
    assert profit.value == Decimal(20_000_000)
    assert profit.detail["gate_unchecked"] == ["us-gaap:MinorityInterest"]
    assert "us-gaap:MinorityInterest" not in profit.detail["none_tagged"]


def test_the_balance_of_minorities_is_found_in_a_filing_that_is_not_the_newest():
    # A 10-K carries two balance sheets but three income statements: the oldest year's minority
    # balance is only in the middle report. Judging the gate against the newest filing alone
    # would take the parent's share for the profit of that year.
    def ni(year, fy):
        return flow("NetIncomeLoss", year, 39, fy=fy)
    raw = BASE + [ni(2019, 2019), ni(2020, 2020), ni(2019, 2020), ni(2021, 2021), ni(2020, 2021),
                  ni(2019, 2021),
                  inst("MinorityInterest", 2019, 1, fy=2019), inst("MinorityInterest", 2020, 1, fy=2020),
                  inst("MinorityInterest", 2019, 1, fy=2020), inst("MinorityInterest", 2021, 1, fy=2021),
                  inst("MinorityInterest", 2020, 1, fy=2021)]
    r = run(raw, years=3)
    for year in (2019, 2020, 2021):
        f = pick(r, "net_profit", year)
        assert (f.status, f.reason) == (Status.MISSING, "not_tagged"), year
        assert f.detail["shadowed"][0]["why"] == "gate:us-gaap:MinorityInterest"


def _one_10k_with_three_years_of_profit(*extra):
    ni = [flow("NetIncomeLoss", y, 39, fy=2021) for y in (2019, 2020, 2021)]
    minorities = [inst("MinorityInterest", y, 1, fy=2021) for y in (2020, 2021)]  # no 2019 balance
    return pick(run(BASE + ni + minorities + list(extra), years=3), "net_profit", 2019)


def test_a_year_without_a_balance_sheet_is_official_but_says_the_gate_was_not_checked():
    # Pinned behaviour (ruling): most filers have no minorities, so the figure is kept, with the
    # unchecked gate in the detail (the rendering of a visible mark is the report's job).
    f = _one_10k_with_three_years_of_profit()
    assert (f.status, f.value) == (Status.OFFICIAL, Decimal(39))
    assert f.detail["gate_unchecked"] == ["us-gaap:MinorityInterest"]
    assert "us-gaap:MinorityInterest" not in f.detail["none_tagged"]


def test_an_equity_statement_instant_is_not_a_balance_sheet():
    # StockholdersEquity of the oldest year sits in the statement of equity, which a 10-K carries
    # for three years while its balance sheet has two: it does not show the balance was looked at.
    f = _one_10k_with_three_years_of_profit(inst("StockholdersEquity", 2019, 5, fy=2021))
    assert f.detail["gate_unchecked"] == ["us-gaap:MinorityInterest"]
    assert "us-gaap:MinorityInterest" not in f.detail["none_tagged"]


def test_the_annual_condition_on_the_share_of_profit_is_judged_against_the_newest_report():
    # The older 10-K tagged the minorities' share of the 2019 profit; the newest 10-K to report
    # 2019 no longer does (renamed): judged against ANY report the profit would be lost.
    raw = BASE + [flow("NetIncomeLoss", 2019, 20, fy=2020),
                  flow("NetIncomeLossAttributableToNoncontrollingInterest", 2019, 1, fy=2020),
                  flow("NetIncomeLoss", 2019, 20, fy=2021)]
    f = pick(run(raw, years=3), "net_profit", 2019)
    assert (f.status, f.value, f.document) == (Status.OFFICIAL, Decimal(20), "A2021")


def test_a_quarterly_minority_figure_inside_a_10k_is_not_the_annual_gate():
    quarter = flow("NetIncomeLossAttributableToNoncontrollingInterest", 2021, 1, start="2021-07-01")
    f = pick(run(BASE + [flow("NetIncomeLoss", 2021, 20_000_000), quarter], years=3),
             "net_profit", 2021)
    assert (f.status, f.value) == (Status.OFFICIAL, Decimal(20_000_000))


def test_a_filer_with_minorities_keeps_profit_and_the_parents_share_apart():
    # Coca-Cola-like: ProfitLoss 22, NetIncomeLoss 20, minorities 2. No conflict, no mixing.
    raw = BASE + [flow("ProfitLoss", 2021, 22_000_000), flow("NetIncomeLoss", 2021, 20_000_000),
                  flow("NetIncomeLossAttributableToNoncontrollingInterest", 2021, 2_000_000)]
    r = run(raw, years=3)
    profit = pick(r, "net_profit", 2021)
    assert (profit.status, profit.value, profit.concept) == (
        Status.OFFICIAL, Decimal(22_000_000), "us-gaap:ProfitLoss")
    assert pick(r, "net_profit_attrib", 2021).value == Decimal(20_000_000)
    assert pick(r, "minorities_pl", 2021).value == Decimal(2_000_000)


def test_net_income_never_stands_in_for_profit_when_minorities_exist_but_profit_loss_is_absent():
    raw = BASE + [flow("NetIncomeLoss", 2021, 20_000_000), inst("MinorityInterest", 2021, 5_000)]
    r = run(raw, years=3)
    profit = pick(r, "net_profit", 2021)
    assert (profit.status, profit.reason) == (Status.MISSING, "not_tagged")
    assert pick(r, "net_profit_attrib", 2021).value == Decimal(20_000_000)


# ---- overrides ---------------------------------------------------------------------------


def override(status, key="acme:SubscriptionRevenue", line="gross_profit",
             start="2020-01-01", end="2021-12-31", oid=7, sign=1, semantic=False):
    """status: "active", or "removed" (kept in the table, marked)."""
    return Override(oid, "sec:1", "concept", key, line, D(start), D(end), "because",
                    "2026-10-21T10:00:00", semantic, sign,
                    "2026-10-21T11:00:00" if status == "removed" else None)


EXT = flow("SubscriptionRevenue", 2021, 33_000_000, prefix="acme")


def test_a_removed_override_puts_its_figure_back_to_missing_no_mapping():
    f = pick(run(BASE + [EXT], overrides=[override("removed")], years=3), "gross_profit", 2021)
    assert (f.status, f.reason, f.value) == (Status.MISSING, "no_mapping", None)
    assert f.detail == {"override_id": 7, "removed": True, "concept": "acme:SubscriptionRevenue"}


def test_active_override_supplies_the_value_flagged_as_judgement():
    f = pick(run(BASE + [EXT], overrides=[override("active")], years=3), "gross_profit", 2021)
    assert f.value == Decimal(33_000_000) and f.status == Status.OFFICIAL
    assert f.flags == (Flag.JUDGEMENT,) and f.concept == "acme:SubscriptionRevenue"
    assert f.detail == {"override_id": 7, "override_semantic": False}


def test_a_semantic_override_says_so_on_every_figure_it_feeds():
    o = override("active", semantic=True)
    f = pick(run(BASE + [EXT], overrides=[o], years=3), "gross_profit", 2021)
    assert f.detail["override_semantic"] is True and f.flags == (Flag.JUDGEMENT,)


def test_an_override_can_carry_the_sign_of_an_outflow():
    raw = BASE + [flow("OutflowTaggedPositive", 2021, 8_000_000, prefix="acme")]
    o = override("active", key="acme:OutflowTaggedPositive", line="capex_ppe", sign=-1)
    f = pick(run(raw, overrides=[o], years=3), "capex_ppe", 2021)
    assert f.value == Decimal(-8_000_000) and f.flags == (Flag.JUDGEMENT,)


def test_override_outside_its_periods_does_nothing():
    o = override("active", start="2019-01-01", end="2020-12-31")
    f = pick(run(BASE + [EXT], overrides=[o], years=3), "gross_profit", 2021)
    assert f.status == Status.MISSING and f.reason == "not_tagged"


def test_an_override_outranks_a_standard_concept_and_always_carries_the_judgement_mark():
    raw = BASE + [flow("GrossProfit", 2021, 31_000_000), EXT]
    f = pick(run(raw, overrides=[override("active")], years=3), "gross_profit", 2021)
    assert (f.status, f.value, f.concept) == (
        Status.OFFICIAL, Decimal(33_000_000), "acme:SubscriptionRevenue")
    assert f.flags == (Flag.JUDGEMENT,)
    assert f.detail["shadowed"] == [{"concept": "us-gaap:GrossProfit", "value": "31000000",
                                     "document": "A2021", "why": "overridden"}]


def test_an_override_agreeing_with_a_standard_concept_is_still_a_judgement():
    raw = BASE + [flow("GrossProfit", 2021, 33_000_000), EXT]
    f = pick(run(raw, overrides=[override("active")], years=3), "gross_profit", 2021)
    assert f.concept == "acme:SubscriptionRevenue" and f.flags == (Flag.JUDGEMENT,)


def test_an_override_on_a_concept_the_mapping_already_lists_replaces_that_candidate():
    # The mapped candidate with a sign of its own is overridden with the opposite sign.
    raw = BASE + [flow("PaymentsToAcquirePropertyPlantAndEquipment", 2021, 7_000_000)]
    o = override("active", key="us-gaap:PaymentsToAcquirePropertyPlantAndEquipment",
                 line="capex_ppe", sign=1)
    f = pick(run(raw, overrides=[o], years=3), "capex_ppe", 2021)
    assert f.value == Decimal(7_000_000) and f.flags == (Flag.JUDGEMENT,)
    # replaced, not added beside: the mapped candidate (same concept, other sign) is not "shadowed"
    assert f.detail == {"override_id": 7, "override_semantic": False}


def test_an_override_resolves_a_line_that_was_in_conflict():
    raw = BASE + [inst("CapitalLeaseObligationsCurrent", 2021, 10),
                  inst("FinanceLeaseLiabilityCurrent", 2021, 12)]
    assert pick(run(raw, years=3), "lease_current", 2021).status == Status.CONFLICT
    o = override("active", key="us-gaap:FinanceLeaseLiabilityCurrent",
                 line="lease_current")
    f = pick(run(raw, overrides=[o], years=3), "lease_current", 2021)
    assert (f.status, f.value, f.flags) == (Status.OFFICIAL, Decimal(12), (Flag.JUDGEMENT,))


# ---- a gate that skips a value says so -----------------------------------------------------


def test_a_value_left_out_by_a_condition_is_listed_in_the_shadowed_trace():
    # NetIncomeLoss is not the profit when minorities are tagged and ProfitLoss is absent.
    raw = BASE + [flow("NetIncomeLoss", 2021, 20_000_000), inst("MinorityInterest", 2021, 5_000)]
    f = pick(run(raw, years=3), "net_profit", 2021)
    assert f.status == Status.MISSING and f.detail["shadowed"] == [
        {"concept": "us-gaap:NetIncomeLoss", "value": "20000000", "document": "A2021",
         "why": "gate:us-gaap:MinorityInterest"}]


def test_a_value_left_out_by_a_condition_is_also_traced_on_a_figure_that_has_a_value():
    # Coca-Cola-like: ProfitLoss is the profit; NetIncomeLoss (the parent's share) is left out by
    # the gate, and the trace says so instead of silently dropping the number.
    raw = BASE + [flow("ProfitLoss", 2021, 22_000_000), flow("NetIncomeLoss", 2021, 20_000_000),
                  inst("MinorityInterest", 2021, 5_000)]
    f = pick(run(raw, years=3), "net_profit", 2021)
    assert (f.status, f.value) == (Status.OFFICIAL, Decimal(22_000_000))
    assert f.detail["shadowed"] == [
        {"concept": "us-gaap:NetIncomeLoss", "value": "20000000", "document": "A2021",
         "why": "gate:us-gaap:MinorityInterest"}]


def test_a_conflicting_figure_still_lists_the_values_a_condition_left_out():
    raw = BASE + [flow("ProfitLoss", 2021, 22_000_000), flow("ProfitLoss", 2021, 23_000_000,
                                                              accn="B2021"),
                  flow("NetIncomeLoss", 2021, 20_000_000), inst("MinorityInterest", 2021, 5_000)]
    f = pick(run(raw, years=3), "net_profit", 2021)
    assert f.status == Status.CONFLICT
    assert f.detail["shadowed"] == [
        {"concept": "us-gaap:NetIncomeLoss", "value": "20000000", "document": "A2021",
         "why": "gate:us-gaap:MinorityInterest"}]


# ---- two overrides on one line -------------------------------------------------------------


def test_two_overrides_that_collide_on_one_line_are_a_conflict_that_names_both():
    raw = BASE + [EXT, flow("OtherSubscriptions", 2021, 35_000_000, prefix="acme")]
    first = override("active", oid=7)
    second = override("active", key="acme:OtherSubscriptions", oid=8)
    silent = override("active", key="acme:ReportsNothing", oid=9)  # reports nothing: not a party
    f = pick(run(raw, overrides=[silent, second, first], years=3), "gross_profit", 2021)
    assert (f.status, f.reason) == (Status.CONFLICT, "conflict:concepts")
    assert f.detail["override_ids"] == [7, 8]  # sorted, whatever the order they were given in


def test_a_conflict_between_standard_concepts_names_no_override():
    raw = BASE + [inst("CapitalLeaseObligationsCurrent", 2021, 10),
                  inst("FinanceLeaseLiabilityCurrent", 2021, 12)]
    f = pick(run(raw, years=3), "lease_current", 2021)
    assert "override_ids" not in f.detail


# ---- two period ends with one label ------------------------------------------------------


def test_two_own_period_ends_with_the_same_label_are_recorded_not_dropped_silently():
    # The issuer mis-set fy: both annual reports say 2021.
    raw = [flow("Revenues", 2020, 110_000_000, fy=2021, accn="X2020", filed=FILED[2020]),
           flow("Revenues", 2021, 120_000_000, fy=2021, accn="X2021")]
    r = run(raw, years=2)
    assert r.label_collisions == {2021: (D("2020-09-30"), D("2021-09-30"))}
    f = pick(r, "revenue", 2021)
    assert f.value == Decimal(120_000_000)  # the latest end stands in for the label
    assert f.detail["label_collision"] == {"ends": ["2020-09-30", "2021-09-30"],
                                           "used": "2021-09-30"}


def test_three_own_ends_with_one_label_are_listed_in_date_order():
    raw = [flow("Revenues", 2019, 1, fy=2021, accn="X1", filed=FILED[2019]),
           flow("Revenues", 2020, 2, fy=2021, accn="X2", filed=FILED[2020]),
           flow("Revenues", 2021, 3, fy=2021, accn="X3")]
    assert run(raw, years=1).label_collisions == {
        2021: (D("2019-09-30"), D("2020-09-30"), D("2021-09-30"))}


def test_the_year_a_label_collision_displaced_carries_the_trace_not_a_bare_missing():
    # 52/53-week years: the shifted date of the displaced year is not in the data at all.
    raw = [flow("Revenues", 2020, 110, fy=2021, accn="X2020", filed=FILED[2020],
                start="2019-10-06", end="2020-10-03"),
           flow("Revenues", 2021, 120, fy=2021, accn="X2021", start="2020-10-04", end="2021-10-02")]
    r = run(raw, years=2)
    f = pick(r, "revenue", 2020)
    assert (f.status, f.reason) == (Status.MISSING, "no_filing_for_year")
    assert f.detail["label_collision"]["displaced_by"] == 2021
    assert f.detail["label_collision"]["ends"] == ["2020-10-03", "2021-10-02"]


def test_no_label_collision_is_reported_for_a_normal_company():
    r = run(BASE, years=3)
    assert r.label_collisions == {}
    assert "label_collision" not in pick(r, "revenue", 2021).detail


# ---- mezzanine equity ----------------------------------------------------------------------


def test_temporary_equity_is_mapped_total_first_and_the_other_parts_are_listed():
    raw = BASE + [inst("TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests",
                       2021, 300),
                  inst("RedeemableNoncontrollingInterestEquityCarryingAmount", 2021, 120)]
    f = pick(run(raw, years=3), "temporary_equity", 2021)
    assert f.value == Decimal(300) and f.status == Status.OFFICIAL
    assert [(s["concept"].split(":")[1], s["why"]) for s in f.detail["shadowed"]] == [
        ("RedeemableNoncontrollingInterestEquityCarryingAmount", "lower_rank")]


# ---- extension gaps ----------------------------------------------------------------------


def test_extension_concepts_are_gaps_until_an_override_targets_them():
    raw = BASE + [EXT, flow("OtherExt", 2021, 5, prefix="acme", start="2021-04-01")]
    gaps = extension_gaps(raw)
    assert [(g["concept"], g["period_end"], g["reason"]) for g in gaps] == [
        ("acme:SubscriptionRevenue", "2021-09-30", "no_mapping")]
    assert extension_gaps(raw, [override("active")]) == []
    assert len(extension_gaps(raw, [override("removed")])) == 1  # undone: a gap again
    elsewhere = override("active", start="2018-01-01", end="2020-12-31")  # not this year
    assert len(extension_gaps(raw, [elsewhere])) == 1


def test_restricted_cash_and_client_funds_stay_out_of_cash():
    # Funds held for clients dwarf the company's own cash; netting them would invent liquidity.
    raw = BASE + [inst("CashAndCashEquivalentsAtCarryingValue", 2021, 100_000_000),
                  inst("RestrictedCashAndCashEquivalentsAtCarryingValue", 2021, 40_000_000),
                  inst("FundsHeldForClients", 2021, 5_000_000_000),
                  inst("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", 2021,
                       5_140_000_000)]
    r = run(raw, years=3)
    assert pick(r, "cash", 2021).value == Decimal(100_000_000)
    assert pick(r, "restricted_cash", 2021).value == Decimal(40_000_000)
    assert pick(r, "client_funds_assets", 2021).value == Decimal(5_000_000_000)
    assert pick(r, "cash_cf", 2021).value == Decimal(5_140_000_000)  # the cash-flow total
    for line in ("liquid_investments", "marketable_current"):
        assert pick(r, line, 2021).status == Status.MISSING


def test_the_client_funds_obligation_reaches_the_gaps_and_an_override_maps_it():
    from dataclasses import replace

    from rawfacts import CHART, MAPPING

    from valor.normalise import normalise
    ext = replace(inst("ClientFundsObligations", 2021, 5_000_000_000),
                  concept="acme:ClientFundsObligations")
    assert [g["concept"] for g in extension_gaps(BASE + [ext])] == ["acme:ClientFundsObligations"]
    override = Override(1, "sec:1", "concept", "acme:ClientFundsObligations",
                        "client_funds_obligations", D("2020-10-01"), D("2021-09-30"),
                        "tagged by the company as the obligations to clients", "2026-10-21")
    r = normalise("sec:1", BASE + [ext], CHART, MAPPING, overrides=[override], years=3)
    f = pick(r, "client_funds_obligations", 2021)
    assert (f.value, f.flags) == (Decimal(5_000_000_000), (Flag.JUDGEMENT,))


def test_standard_taxonomies_other_than_the_big_three_are_not_extension_gaps():
    raw = [flow("Thing", 2021, "5", taxonomy=t) for t in ("srt", "cyd", "ecd", "dei")]
    assert extension_gaps(raw) == []
    assert len(extension_gaps([flow("Thing", 2021, "5", prefix="acme")])) == 1


# ---- rule N: a figure the latest filing that presents its year no longer re-reports ----------
# A filing presents a statement for a year only if it reports that statement's anchor (total
# assets, net profit, cash from operations) for it: other lines do not count.

def _two_presentations(*, rereport_tax=False, amendment=False, anchor=True):
    """FY2020 as the FY2020 10-K printed it (net income and tax), then as a later filing presents
    it (net income only, unless ``rereport_tax``): the tax line may now sit inside another line."""
    new = dict(fy=2021, accn="A2020/A", filed="2021-03-01", form="10-K/A") if amendment else dict(
        fy=2021)
    raw = [flow("Revenues", 2020, 110_000_000), flow("IncomeTaxExpenseBenefit", 2020, 5_000_000),
           flow("NetIncomeLoss", 2020, 9_000_000),
           flow("Revenues", 2021, 120_000_000), flow("IncomeTaxExpenseBenefit", 2021, 6_000_000),
           flow("NetIncomeLoss", 2021, 10_000_000)]
    if anchor:
        raw.append(flow("NetIncomeLoss", 2020, 9_000_000, **new))
    raw.append(flow("Revenues", 2020, 110_000_000, **new))
    if rereport_tax:
        raw.append(flow("IncomeTaxExpenseBenefit", 2020, 5_000_000, **new))
    return raw


def test_a_line_the_newer_filing_of_the_same_year_no_longer_reports_carries_n():
    f = pick(run(_two_presentations(), years=2), "income_tax", 2020)
    assert (f.status, f.value, f.document) == (Status.OFFICIAL, Decimal(5_000_000), "A2020")
    assert Flag.NOT_IN_LATEST_PRESENTATION in f.flags
    assert f.detail["latest_presentation"] == "A2021" and f.detail["filed"] == "2021-11-01"
    assert mark(f) == "✓N"


def test_the_line_that_the_newer_filing_does_report_has_no_n():
    r = run(_two_presentations(rereport_tax=True), years=2)
    assert Flag.NOT_IN_LATEST_PRESENTATION not in pick(r, "income_tax", 2020).flags
    assert Flag.NOT_IN_LATEST_PRESENTATION not in pick(r, "revenue", 2020).flags


def test_a_year_whose_newest_presenting_filing_is_the_figures_own_has_no_n():
    # nothing presents 2020 after the FY2020 report; and 2021 is the latest year there is
    r = run(_two_presentations(anchor=False), years=2)
    assert all(Flag.NOT_IN_LATEST_PRESENTATION not in f.flags for f in r.facts)


def test_an_amendment_is_a_newer_presentation_of_the_year():
    f = pick(run(_two_presentations(amendment=True), years=2), "income_tax", 2020)
    assert Flag.NOT_IN_LATEST_PRESENTATION in f.flags
    assert (f.detail["latest_presentation"], f.detail["filed"]) == ("A2020/A", "2021-03-01")


def test_a_later_filing_that_only_repeats_opening_balances_does_not_present_the_old_year():
    """The real cause (Apple FY2017): a 10-K three years later still reports the cash a cash-flow
    statement opens with and the equity an equity statement opens with, at a date it does not
    present. That must not make every line of the old year 'not re-reported'."""
    raw = [
        flow("NetCashProvidedByUsedInOperatingActivities", 2020, 30_000_000),
        flow("PaymentsOfDividends", 2020, 4_000_000), inst("Assets", 2020, 9_000_000),
        inst("Goodwill", 2020, 2_000_000),
        flow("NetCashProvidedByUsedInOperatingActivities", 2021, 31_000_000, fy=2021),
        inst("Assets", 2021, 9_500_000, fy=2021), flow("NetIncomeLoss", 2021, 10_000_000),
        # the FY2021 filing's only facts at the 2020 date: opening cash and opening equity
        inst("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", 2020, 3_000_000,
             fy=2021),
        inst("StockholdersEquity", 2020, 5_000_000, fy=2021)]
    r = run(raw, years=2)
    assert Flag.NOT_IN_LATEST_PRESENTATION not in pick(r, "dividends_paid", 2020).flags
    assert Flag.NOT_IN_LATEST_PRESENTATION not in pick(r, "goodwill", 2020).flags
    assert Flag.NOT_IN_LATEST_PRESENTATION not in pick(r, "cfo", 2020).flags


def test_a_balance_sheet_line_is_judged_against_the_total_assets_of_the_newest_filing():
    raw = [inst("Assets", 2020, 9_000_000), inst("Goodwill", 2020, 2_000_000),
           flow("NetIncomeLoss", 2020, 1),
           inst("Assets", 2020, 9_000_000, fy=2021), inst("Assets", 2021, 9_500_000, fy=2021),
           flow("NetIncomeLoss", 2021, 1, fy=2021)]
    f = pick(run(raw, years=2), "goodwill", 2020)
    assert Flag.NOT_IN_LATEST_PRESENTATION in f.flags and f.detail["latest_presentation"] == "A2021"


def test_n_leaves_the_value_and_the_status_alone_and_never_marks_a_gap_or_another_statement():
    raw = _two_presentations() + [inst("Assets", 2020, 9_000_000)]
    r = run(raw, years=2)
    tax = pick(r, "income_tax", 2020)
    assert (tax.status, tax.value) == (Status.OFFICIAL, Decimal(5_000_000))
    gap = pick(r, "gross_profit", 2020)  # not reported by anybody: a gap, not a withdrawn line
    assert gap.status == Status.MISSING and Flag.NOT_IN_LATEST_PRESENTATION not in gap.flags
    # the balance sheet of 2020 is presented by one filing only: the income statement of the
    # later filing says nothing about it
    assert Flag.NOT_IN_LATEST_PRESENTATION not in pick(r, "total_assets", 2020).flags


def test_where_no_filing_reports_the_anchor_nothing_is_marked():
    """No net profit anywhere: the engine cannot tell which filing presents the income statement,
    so it says nothing (a later filing that drops a line is not evidence by itself)."""
    raw = [f for f in _two_presentations() if "NetIncomeLoss" not in f.concept]
    r = run(raw, years=2)
    assert all(Flag.NOT_IN_LATEST_PRESENTATION not in f.flags for f in r.facts)


def _cf_with(extra):
    return [flow("NetCashProvidedByUsedInOperatingActivities", 2021, 30_000_000), *extra]


def test_an_exchange_rate_effect_under_an_unmapped_concept_is_traced_on_the_missing_line():
    for concept, prefix in (("EffectOfExchangeRateOnCashHeld", "us-gaap"),
                            ("EffectOfExchangeRateOnCashAndRestrictedCash", "us-gaap"),
                            ("ForeignExchangeRateImpactOnCash", "acme")):
        f = pick(run(_cf_with([flow(concept, 2021, 7, prefix=prefix)]), years=1), "fx_effect", 2021)
        assert f.status == Status.MISSING and f.reason == "not_tagged"
        assert f.detail["unmapped_fx_concepts"] == [f"{prefix}:{concept}"], concept


def test_a_mapped_fx_effect_or_none_at_all_leaves_no_trace():
    mapped = flow("EffectOfExchangeRateOnCashAndCashEquivalents", 2021, 7)
    assert pick(run(_cf_with([mapped]), years=1), "fx_effect", 2021).value == Decimal(7)
    f = pick(run(_cf_with([flow("Revenues", 2021, 5)]), years=1), "fx_effect", 2021)
    assert f.status == Status.MISSING and "unmapped_fx_concepts" not in f.detail


def test_an_fx_effect_under_an_unrecognised_extension_name_is_never_a_failure_of_the_statement():
    """Net change 14 = CFO 30 + CFI -10 + CFF -7 + an effect of 1 that the filer tagged as
    acme:EffectOfForeignCurrencyOnCash: no ExchangeRate and no Cash in the name, so nothing
    recognises it, the effect is assumed zero, and the sheet looks off by one. Not an accusation."""
    from valor.integrity import NOT_CHECKED, check_integrity
    raw = [flow("NetCashProvidedByUsedInOperatingActivities", 2021, 30_000_000),
           flow("NetCashProvidedByUsedInInvestingActivities", 2021, -10_000_000),
           flow("NetCashProvidedByUsedInFinancingActivities", 2021, -7_000_000),
           flow("CashAndCashEquivalentsPeriodIncreaseDecrease", 2021, 14_000_000),
           flow("EffectOfForeignCurrencyOnCash", 2021, 1_000_000, prefix="acme")]
    facts, results = check_integrity(run(raw, years=1).facts, CHART, MAPPING)
    [r] = [r for r in results if r.identity == "cf_net_change"]
    assert r.outcome == NOT_CHECKED and "assumed zero" in r.detail
    assert all(f.status != Status.OFFICIAL_INCONSISTENT for f in facts)


def _three_balance_sheets(*, note_dates=()):
    """Three 10-Ks, each with its own balance sheet (this year and last): the FY2021 one may also
    tag total assets at an older date in a note (assets by segment), which presents nothing."""
    raw = []
    for fy in (2019, 2020, 2021):
        raw.append(flow("NetIncomeLoss", fy, 10_000_000))
        for year in (fy, fy - 1):
            if fy == 2019 and year != 2019:
                continue
            raw += [inst("Assets", year, 9_000_000, fy=fy), inst("Goodwill", year, 2_000_000, fy=fy)]
    raw += [inst("Assets", year, 9_000_000, fy=2021) for year in note_dates]
    return raw


def test_an_anchor_tagged_in_a_note_for_an_old_date_does_not_make_a_filing_present_that_year():
    plain = pick(run(_three_balance_sheets(), years=3), "goodwill", 2019)
    noted = pick(run(_three_balance_sheets(note_dates=(2019,)), years=3), "goodwill", 2019)
    assert Flag.NOT_IN_LATEST_PRESENTATION not in plain.flags
    assert Flag.NOT_IN_LATEST_PRESENTATION not in noted.flags  # a note is not a balance sheet


# ---- rule N: the branches nothing else pins ------------------------------------------------

def _presenting(accn_fy, *extra, years=(2020,)):
    """A filing (the FY ``accn_fy`` 10-K) that presents the income statement of ``years``."""
    return [flow("NetIncomeLoss", y, 9_000_000, fy=accn_fy) for y in years] + list(extra)


def test_another_candidate_of_the_line_in_the_newer_filing_is_still_the_line():
    """A2020 gives ProfitLoss. A2021 gives NetIncomeLoss with a noncontrolling-interest profit, so
    the gate leaves NetIncomeLoss out of net_profit and the figure stays A2020's. A2021 still
    reports a candidate of the line, so the line is not withdrawn (only the figure's own concept
    is not the test)."""
    raw = [flow("ProfitLoss", 2020, 9_000_000), flow("ProfitLoss", 2021, 10_000_000),
           flow("NetIncomeLoss", 2020, 8_000_000, fy=2021),
           flow("NetIncomeLossAttributableToNoncontrollingInterest", 2020, 1_000_000, fy=2021),
           flow("NetIncomeLoss", 2021, 9_000_000)]
    f = pick(run(raw, years=2), "net_profit", 2020)
    assert (f.document, f.concept) == ("A2020", "us-gaap:ProfitLoss")
    assert Flag.NOT_IN_LATEST_PRESENTATION not in f.flags


def test_a_figure_from_a_filing_newer_than_the_last_presentation_is_never_marked():
    """A2021 reports revenue for 2020 (an opening comparative) but not the net profit: the last
    filing that PRESENTS 2020 is A2020, which has no revenue. The figure is newer than that."""
    raw = ([flow("NetIncomeLoss", 2020, 9_000_000), flow("NetIncomeLoss", 2021, 9_000_000)]
           + [flow("Revenues", 2020, 110_000_000, fy=2021)])
    f = pick(run(raw, years=2), "revenue", 2020)
    assert f.document == "A2021"
    assert Flag.NOT_IN_LATEST_PRESENTATION not in f.flags


def test_an_overridden_extension_concept_the_newer_filing_still_gives_is_the_line():
    ext = "SubscriptionRevenue"
    raw = (_presenting(2020, flow(ext, 2020, 7_000_000, prefix="acme"))
           + _presenting(2021, flow(ext, 2020, 7_000_000, prefix="acme", fy=2021),
                         years=(2020, 2021)))
    o = override("active", end="2021-12-31")
    f = pick(run(raw, overrides=[o], years=2), "gross_profit", 2020)
    assert f.concept == "acme:SubscriptionRevenue"
    assert Flag.NOT_IN_LATEST_PRESENTATION not in f.flags
```

Fichero `tests/test_normalise_splits.py`:

```python
from datetime import date
from decimal import Decimal

from rawfacts import FILED, cover, flow, pick, run

from valor.model import Flag, Status

SH = "WeightedAverageNumberOfDilutedSharesOutstanding"
M = 1_000_000


def revenue_and_shares(filing_year, rows):
    """rows: {period year: (diluted shares, diluted EPS)} as printed in that filing."""
    out = []
    for year, (shares, eps) in rows.items():
        out.append(flow("Revenues", year, 100 * M, fy=filing_year))
        out.append(flow(SH, year, shares, unit="shares", fy=filing_year))
        out.append(flow("EarningsPerShareDiluted", year, eps, unit="USD/shares", fy=filing_year))
    return out


# A 4-for-1 split between the FY2019 10-K (filed 2019-11-01) and the FY2020 10-K (2020-11-01).
RAW = (
    revenue_and_shares(2018, {2018: (400 * M, "5.00"), 2017: (380 * M, "4.50")})
    + revenue_and_shares(2019, {2019: (410 * M, "5.50"), 2018: (400 * M, "5.00"),
                                2017: (380 * M, "4.50")})
    + revenue_and_shares(2020, {2020: (1700 * M, "1.60"), 2019: (1640 * M, "1.375"),
                                2018: (1600 * M, "1.25")})
    + revenue_and_shares(2021, {2021: (1720 * M, "1.70"), 2020: (1700 * M, "1.60"),
                                2019: (1640 * M, "1.375")})
)


def test_the_split_is_found_from_the_filings_and_bracketed_by_their_dates():
    [event] = run(RAW, years=5).splits
    assert event.ratio == 4
    assert (event.after.isoformat(), event.before.isoformat()) == (FILED[2019], FILED[2020])


def test_a_period_re_based_by_a_later_filing_is_not_flagged_restated():
    r = run(RAW, years=5)
    f = pick(r, "shares_diluted", 2018)
    assert f.value == Decimal(1600 * M) and Flag.RESTATED not in f.flags
    assert f.detail["split_restated"] is True
    # the original is on the same basis as the value; the printed figures stay available
    assert f.detail["original_value"] == str(1600 * M) and f.detail["original_as_printed"] == str(400 * M)
    eps = pick(r, "eps_diluted", 2019)
    assert eps.value == Decimal("1.375") and Flag.RESTATED not in eps.flags


def test_a_genuine_restatement_across_a_split_compares_values_on_one_basis():
    raw = (revenue_and_shares(2018, {2018: (400 * M, "5.00"), 2017: (380 * M, "4.50")})
           + revenue_and_shares(2019, {2019: (410 * M, "5.50"), 2018: (400 * M, "5.00"),
                                       2017: (380 * M, "4.40")})
           + revenue_and_shares(2020, {2020: (1700 * M, "1.60"), 2019: (1640 * M, "1.375")}))
    f = pick(run(raw, years=5), "eps_diluted", 2017)
    assert Flag.RESTATED in f.flags
    assert (f.value, Decimal(f.detail["original_value"])) == (Decimal("1.10"), Decimal("1.125"))
    assert (f.detail["as_printed"], f.detail["original_as_printed"]) == ("4.40", "4.50")
    assert [Decimal(h["value"]) for h in f.detail["history"]] == [Decimal("1.125"), Decimal("1.10")]
    assert [h["as_printed"] for h in f.detail["history"]] == ["4.50", "4.40"]


def test_a_restatement_filed_inside_a_split_bracket_does_not_mix_bases_silently():
    # A 10-K/A filed between the two filings that bracket the split: its basis is unknown.
    raw = RAW + [flow("EarningsPerShareDiluted", 2017, "4.40", unit="USD/shares", accn="AX",
                      form="10-K/A", fy=2019, filed="2020-03-01"),
                 flow("EarningsPerShareDiluted", 2017, "1.05", unit="USD/shares", fy=2021)]
    f = pick(run(raw, years=6), "eps_diluted", 2017)
    assert f.value == Decimal("1.05")
    [first, middle, last] = f.detail["history"]
    assert (Decimal(first["value"]), first["as_printed"]) == (Decimal("1.125"), "4.50")
    assert (middle["value"], middle["as_printed"], middle["basis_unknown"]) == (None, "4.40", True)
    assert last["document"] == "A2021" and "basis_unknown" not in last


def test_an_original_filed_inside_a_split_bracket_has_no_basis_and_says_so():
    # The first report of 2017 is a 10-K/A filed between the filings that bracket the split.
    without_2017 = [x for x in RAW if x.end != date(2017, 9, 30)]
    raw = without_2017 + [
        flow("EarningsPerShareDiluted", 2017, "4.40", unit="USD/shares", accn="AX",
             form="10-K/A", fy=2019, filed="2020-03-01"),
        flow("EarningsPerShareDiluted", 2017, "1.05", unit="USD/shares", fy=2021)]
    f = pick(run(raw, years=6), "eps_diluted", 2017)
    assert f.value == Decimal("1.05") and Flag.RESTATED in f.flags
    assert f.detail["original_value"] is None
    assert (f.detail["original_as_printed"], f.detail["original_basis_unknown"]) == ("4.40", True)


def test_each_history_entry_is_rebased_by_the_basis_of_its_own_filing():
    # Two 2-for-1 splits: the same year's EPS printed in 2017 (4.44), 2019 (2.02) and 2021 (1.26).
    raw = (revenue_and_shares(2017, {2017: (100 * M, "4.44")})
           + revenue_and_shares(2018, {2017: (200 * M, "2.28")})
           + revenue_and_shares(2019, {2017: (200 * M, "2.02")})
           + revenue_and_shares(2020, {2017: (400 * M, "1.13")})
           + revenue_and_shares(2021, {2017: (400 * M, "1.26")}))
    f = pick(run(raw, years=5), "eps_diluted", 2017)
    by_doc = {h["document"]: Decimal(h["value"]) for h in f.detail["history"]}
    assert by_doc["A2017"] == Decimal("1.11") and by_doc["A2019"] == Decimal("1.01")
    assert by_doc["A2021"] == Decimal("1.26")


def test_a_period_only_in_pre_split_filings_is_adjusted_by_the_engine_and_says_so():
    r = run(RAW, years=5)
    shares, eps = pick(r, "shares_diluted", 2017), pick(r, "eps_diluted", 2017)
    assert shares.value == Decimal(1520 * M) and eps.value == Decimal("1.125")
    assert shares.detail["split_adjustment"] == {
        "factor": "4", "from_value": str(380 * M), "latest_filing": "A2019"}
    assert eps.status == Status.OFFICIAL and eps.unit == "USD/shares"


def test_post_split_periods_are_left_alone():
    r = run(RAW, years=5)
    assert pick(r, "shares_diluted", 2021).value == Decimal(1720 * M)
    assert "split_adjustment" not in pick(r, "shares_diluted", 2021).detail


def test_a_period_whose_only_filing_sits_between_the_brackets_is_unknown():
    # one extra annual filing dated inside the bracket (after FY2019's 10-K, before FY2020's)
    odd = RAW + [flow(SH, 2016, 300 * M, unit="shares", accn="AX", fy=2016, filed="2020-03-01"),
                 flow("Revenues", 2016, 90 * M, accn="AX", fy=2016, filed="2020-03-01")]
    f = pick(run(odd, years=6), "shares_diluted", 2016)
    assert (f.status, f.reason, f.value) == (Status.MISSING, "split_adjustment_unknown", None)


def test_a_genuine_restatement_of_per_share_data_is_still_flagged():
    raw = RAW + [flow("EarningsPerShareDiluted", 2021, "1.50", unit="USD/shares", accn="AFIX",
                      fy=2021, filed="2022-02-01")]
    f = pick(run(raw, years=5), "eps_diluted", 2021)
    assert f.value == Decimal("1.50") and Flag.RESTATED in f.flags


def test_no_split_means_no_adjustment():
    plain = (revenue_and_shares(2020, {2020: (100 * M, "1.00")})
             + revenue_and_shares(2021, {2021: (101 * M, "1.10"), 2020: (100 * M, "1.00")}))
    r = run(plain, years=2)
    assert r.splits == []
    assert pick(r, "shares_diluted", 2020).value == Decimal(100 * M)


# ---- a split after the last annual report: only the cover page of a later filing shows it ----

PLAIN = (revenue_and_shares(2020, {2020: (100 * M, "1.00")})
         + revenue_and_shares(2021, {2021: (101 * M, "1.10"), 2020: (100 * M, "1.00")})
         + [cover(100 * M, accn="A2020", filed=FILED[2020], fy=2020),
            cover(101 * M, accn="A2021", filed=FILED[2021])])
PER_SHARE = ("shares_diluted", "eps_diluted")


def test_a_split_after_the_last_annual_report_leaves_per_share_lines_unknown():
    raw = PLAIN + [cover(404 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    r = run(raw, years=2)
    assert r.cover_check == "jump" and r.splits == []  # the annual filings alone cannot see it
    assert str(r.cover_jump.ratio.quantize(Decimal("0.1"))) == "4.0"
    for line in PER_SHARE:
        for year in (2020, 2021):
            f = pick(r, line, year)
            assert (f.status, f.reason, f.value) == (Status.MISSING, "split_adjustment_unknown",
                                                     None), (line, year)
            assert f.detail["cover_count_jump"]["latest_filing"] == "Q2-22"
    assert pick(r, "eps_diluted", 2021).detail["as_printed"] == "1.10"  # kept, but not a figure
    assert pick(r, "revenue", 2021).status == Status.OFFICIAL  # money amounts are unaffected


def test_a_reverse_split_after_the_last_annual_report_is_caught_too():
    raw = PLAIN + [cover(10 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    r = run(raw, years=2)
    assert r.cover_check == "jump"
    assert pick(r, "eps_diluted", 2021).reason == "split_adjustment_unknown"


def test_ordinary_buybacks_and_issuance_on_the_cover_are_not_a_split():
    raw = PLAIN + [cover(97 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    r = run(raw, years=2)
    assert r.cover_check == "ok" and r.cover_jump is None
    assert pick(r, "eps_diluted", 2021).status == Status.OFFICIAL


def test_a_cover_count_in_the_annual_report_itself_is_not_compared_with_itself():
    r = run(PLAIN, years=2)
    assert r.cover_check == "ok" and pick(r, "eps_diluted", 2021).status == Status.OFFICIAL


def test_without_any_cover_count_the_check_says_it_could_not_be_made():
    r = run([x for x in PLAIN if not x.concept.startswith("dei:")], years=2)
    assert r.cover_check == "not_available"
    f = pick(r, "eps_diluted", 2021)  # not hidden, but each figure says what was not checked
    assert f.status == Status.OFFICIAL and f.detail["split_check"] == "cover_count_not_available"


# ---- the cover check: what it can and cannot see ---------------------------------------------


def cover_after(count, base=100 * M):
    raw = PLAIN[:-2] + [cover(base, accn="A2020", filed=FILED[2020], fy=2020),
                        cover(base, accn="A2021", filed=FILED[2021]),
                        cover(count, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    return run(raw, years=2)


def test_the_cover_check_threshold_catches_three_for_two_and_ignores_five_for_four():
    assert cover_after(150 * M).cover_check == "jump"  # 3-for-2: 1.5
    assert cover_after(139 * M).cover_check == "ok"  # below the 1.4 threshold
    assert cover_after(125 * M).cover_check == "ok"  # 5-for-4 is a known limit, declared
    assert cover_after(66 * M).cover_check == "jump"  # 2-for-3 reverse: 0.66
    assert cover_after(72 * M).cover_check == "ok"  # 0.72 is inside the threshold


def test_the_baseline_is_the_last_annual_reports_own_cover_not_an_older_ones():
    # The FY2021 report has no cover count: the FY2020 one must not stand in for it, or a split
    # between the two reports would be blamed on the quarter.
    raw = [x for x in PLAIN if not (x.concept.startswith("dei:") and x.accession == "A2021")]
    raw += [cover(400 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    assert run(raw, years=2).cover_check == "not_available"


def test_two_different_cover_counts_in_the_last_report_are_not_a_baseline():
    # Two classes of shares on one cover: the declared multi-class limit.
    raw = PLAIN + [cover(60 * M, accn="A2021", filed=FILED[2021]),
                   cover(400 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    assert run(raw, years=2).cover_check == "not_available"


def test_the_cover_check_does_not_depend_on_the_order_of_the_covers_of_one_filing():
    # Two different counts on the cover of the same later filing (two classes): the larger one
    # decides, always, whatever order the facts arrive in.
    later = [cover(400 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022),
             cover(100 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    for order in (later, later[::-1]):
        assert run(PLAIN + order, years=2).cover_check == "jump"
```

Fichero `tests/test_interim.py`:

```python
from datetime import date, timedelta
from decimal import Decimal

import pytest
from rawfacts import cover, flow, inst, pick, run

from valor.interim import INTERIM_MAX_DAYS, INTERIM_MIN_DAYS, is_interim_duration
from valor.model import Flag, Status

M = 1_000_000
BASE = [flow("Revenues", 2019, 100 * M), flow("Revenues", 2020, 110 * M),
        flow("Revenues", 2021, 120 * M)]
Q1 = dict(accn="Q1-22", fy=2022, filed="2022-02-01", form="10-Q", fp="Q1")
Q3 = dict(accn="Q3-22", fy=2022, filed="2022-08-01", form="10-Q", fp="Q3")


def revenue(result):
    return {(f.period_start, f.period_end): f for f in result.interim if f.line_item == "revenue"}


def test_a_10q_after_the_last_annual_report_is_kept_as_interim_and_out_of_the_annual_series():
    raw = BASE + [flow("Revenues", 2022, 31 * M, start="2021-10-01", end="2021-12-31", **Q1)]
    r = run(raw, years=3)
    assert {f.fiscal_year for f in r.facts} == {2019, 2020, 2021}  # no fiscal 2022 column
    [f] = r.interim
    assert (f.line_item, f.value, f.status) == ("revenue", Decimal(31 * M), Status.OFFICIAL)
    assert f.flags == (Flag.INTERIM,) and f.fiscal_year == 2022
    assert (f.period_start, f.period_end) == ("2021-10-01", "2021-12-31")
    assert (f.detail["months"], f.detail["cumulative"], f.detail["form"]) == (3, False, "10-Q")


def test_the_quarter_and_the_nine_months_of_one_10q_are_both_kept_with_their_own_start():
    raw = BASE + [
        flow("Revenues", 2022, 33 * M, start="2022-04-01", end="2022-06-30", **Q3),
        flow("Revenues", 2022, 94 * M, start="2021-10-01", end="2022-06-30", **Q3),
        # the same periods of the previous year sit in the same 10-Q and belong to fiscal 2021
        flow("Revenues", 2022, 30 * M, start="2021-04-01", end="2021-06-30", **Q3),
        flow("Revenues", 2022, 85 * M, start="2020-10-01", end="2021-06-30", **Q3)]
    by_period = revenue(run(raw, years=3))
    assert {k: (f.value // M, f.detail["months"], f.fiscal_year) for k, f in by_period.items()} == {
        ("2022-04-01", "2022-06-30"): (33, 3, 2022),
        ("2021-10-01", "2022-06-30"): (94, 9, 2022),
        ("2021-04-01", "2021-06-30"): (30, 3, 2021),
        ("2020-10-01", "2021-06-30"): (85, 9, 2021)}
    assert by_period[("2021-10-01", "2022-06-30")].detail["cumulative"] is True


def test_nothing_is_derived_or_annualised_a_nine_months_figure_stays_a_nine_months_figure():
    raw = BASE + [flow("Revenues", 2022, 94 * M, start="2021-10-01", end="2022-06-30", **Q3)]
    [f] = run(raw, years=3).interim
    assert f.value == Decimal(94 * M)  # not 94 * 4 / 3, and no standalone quarter invented


def test_a_10q_filed_before_the_last_annual_report_is_not_kept():
    old = dict(accn="Q3-21", fy=2021, filed="2021-08-01", form="10-Q", fp="Q3")
    raw = BASE + [flow("Revenues", 2021, 30 * M, start="2021-04-01", end="2021-06-30", **old)]
    assert run(raw, years=3).interim == ()


def test_no_interim_report_means_no_interim_figures():
    assert run(BASE, years=3).interim == ()


def test_interim_balances_are_kept_but_the_year_end_balance_a_10q_repeats_is_not():
    raw = BASE + [inst("Assets", 2021, 560 * M),
                  inst("Assets", 2022, 600 * M, end="2022-06-30", **Q3),
                  inst("Assets", 2021, 561 * M, end="2021-09-30", **Q1)]  # reclassified comparative
    r = run(raw, years=3)
    [f] = [f for f in r.interim if f.line_item == "total_assets"]
    assert (f.period_start, f.period_end, f.value) == (None, "2022-06-30", Decimal(600 * M))
    assert pick(r, "total_assets", 2021).value == Decimal(560 * M)  # the annual figure is intact


def test_a_wider_concept_in_a_10q_is_listed_under_the_better_ranked_one_not_a_conflict():
    raw = BASE + [
        flow("Revenues", 2022, 33 * M, start="2022-04-01", end="2022-06-30", **Q3),
        flow("RevenueFromContractWithCustomerExcludingAssessedTax", 2022, 32 * M,
             start="2022-04-01", end="2022-06-30", **Q3)]
    [f] = run(raw, years=3).interim
    assert (f.status, f.value, f.flags) == (Status.OFFICIAL, Decimal(32 * M), (Flag.INTERIM,))
    assert [(s["concept"], s["why"]) for s in f.detail["shadowed"]] == [
        ("us-gaap:Revenues", "lower_rank")]


def test_two_concepts_of_equal_rank_in_a_10q_are_a_conflict_flagged_interim():
    raw = BASE + [
        inst("CapitalLeaseObligationsCurrent", 2022, 10, end="2022-06-30", **Q3),
        inst("FinanceLeaseLiabilityCurrent", 2022, 12, end="2022-06-30", **Q3)]
    [f] = [f for f in run(raw, years=3).interim if f.line_item == "lease_current"]
    assert (f.status, f.reason, f.value, f.flags) == (
        Status.CONFLICT, "conflict:concepts", None, (Flag.INTERIM,))


def quarter_of(days):
    start = date(2021, 10, 1)
    return flow("Revenues", 2022, 5 * M, start=start.isoformat(),
                end=(start + timedelta(days=days)).isoformat(), **Q3)


@pytest.mark.parametrize("days, kept", [(INTERIM_MIN_DAYS - 1, False), (INTERIM_MIN_DAYS, True),
                                        (INTERIM_MAX_DAYS, True), (INTERIM_MAX_DAYS + 1, False)])
def test_the_length_bounds_of_an_interim_period_are_exact(days, kept):
    r = run(BASE + [quarter_of(days)], years=3)
    assert bool(r.interim) is kept


def test_the_bounds_are_the_ones_the_documentation_states():
    assert (INTERIM_MIN_DAYS, INTERIM_MAX_DAYS) == (55, 300)
    assert is_interim_duration(date(2022, 1, 1), date(2022, 3, 31))  # a 13-week quarter
    assert not is_interim_duration(date(2021, 10, 1), date(2022, 9, 30))  # a full year
    assert not is_interim_duration(None, date(2022, 3, 31))


def test_interim_net_profit_is_not_the_parents_share_when_minorities_are_tagged():
    # The same rule as in the annual figures: NetIncomeLoss is not the profit if the 10-Q tags
    # minorities (a balance, so an instant) and ProfitLoss is absent. The value is not lost: it is
    # the parent's share and it is listed under the profit.
    raw = BASE + [
        flow("NetIncomeLoss", 2022, 7 * M, start="2022-04-01", end="2022-06-30", **Q3),
        inst("MinorityInterest", 2022, 1 * M, end="2022-06-30", **Q3)]
    r = run(raw, years=3)
    [profit] = [f for f in r.interim if f.line_item == "net_profit"]
    assert (profit.status, profit.reason, profit.flags) == (
        Status.MISSING, "not_tagged", (Flag.INTERIM,))
    assert profit.detail["shadowed"][0]["why"] == "gate:us-gaap:MinorityInterest"
    [attrib] = [f for f in r.interim if f.line_item == "net_profit_attrib"]
    assert attrib.value == Decimal(7 * M)


def test_interim_net_profit_is_net_income_when_the_10q_tags_no_minorities():
    raw = BASE + [flow("NetIncomeLoss", 2022, 7 * M, start="2022-04-01", end="2022-06-30", **Q3)]
    [profit] = [f for f in run(raw, years=3).interim if f.line_item == "net_profit"]
    assert (profit.status, profit.value) == (Status.OFFICIAL, Decimal(7 * M))


def test_an_override_reaches_the_interim_figures_and_marks_them_judgement():
    from valor.overrides import Override
    o = Override(3, "sec:1", "concept", "acme:SubscriptionRevenue", "gross_profit",
                 date(2020, 1, 1), date(2022, 12, 31), "x", "2026-10-21T10:00:00", False, 1)
    raw = BASE + [flow("SubscriptionRevenue", 2022, 9 * M, start="2022-04-01", end="2022-06-30",
                       prefix="acme", **Q3)]
    [f] = [f for f in run(raw, overrides=[o], years=3).interim if f.line_item == "gross_profit"]
    assert (f.value, f.flags) == (Decimal(9 * M), (Flag.INTERIM, Flag.JUDGEMENT))


def test_an_interim_period_is_labelled_with_the_fiscal_year_it_belongs_to():
    raw = BASE + [
        flow("Revenues", 2022, 33 * M, start="2022-04-01", end="2022-06-30", **Q3),
        flow("Revenues", 2022, 30 * M, start="2021-04-01", end="2021-06-30", **Q3)]
    by_period = revenue(run(raw, years=3))
    assert by_period[("2022-04-01", "2022-06-30")].fiscal_year == 2022
    assert by_period[("2021-04-01", "2021-06-30")].fiscal_year == 2021  # the prior-year column


def test_per_share_interim_figures_are_missing_when_the_cover_count_shows_a_split():
    raw = BASE + [
        flow("EarningsPerShareDiluted", 2021, "1.00", unit="USD/shares"),
        flow("EarningsPerShareDiluted", 2022, "0.30", unit="USD/shares", start="2022-04-01",
             end="2022-06-30", **Q3),
        cover(10_000_000, accn="A2021", filed="2021-11-01"),
        cover(40_000_000, accn="Q3-22", filed="2022-08-01", form="10-Q", fy=2022)]
    r = run(raw, years=3)
    [eps] = [f for f in r.interim if f.line_item == "eps_diluted"]
    assert (eps.status, eps.reason) == (Status.MISSING, "split_adjustment_unknown")
    assert eps.flags == (Flag.INTERIM,)


def test_the_condition_of_an_interim_figure_is_judged_against_the_newest_10q_reporting_the_period():
    # The nine months to 30 Jun 2022 sit in the 10-Q of that quarter (which tags the minorities'
    # share of profit) and
    # again, as the comparative, in the next year's 10-Q (which no longer tags them: renamed).
    # The gate is judged against the newest report, so NetIncomeLoss is the profit; judged against
    # ANY report it would be left out and the profit lost.
    nine = dict(start="2021-10-01", end="2022-06-30")
    newer = dict(accn="Q3-23", fy=2023, filed="2023-08-01", form="10-Q", fp="Q3")
    raw = BASE + [
        flow("NetIncomeLoss", 2022, 21 * M, **nine, **Q3),
        flow("NetIncomeLossAttributableToNoncontrollingInterest", 2022, 1 * M, **nine, **Q3),
        flow("NetIncomeLoss", 2023, 21 * M, **nine, **newer)]
    [profit] = [f for f in run(raw, years=3).interim
                if f.line_item == "net_profit" and f.period_end == "2022-06-30"]
    assert (profit.status, profit.value, profit.document) == (
        Status.OFFICIAL, Decimal(21 * M), "Q3-23")


def test_an_interim_override_names_itself_and_says_whether_it_is_semantic():
    from valor.overrides import Override
    o = Override(3, "sec:1", "concept", "acme:SubscriptionRevenue", "gross_profit",
                 date(2020, 1, 1), date(2022, 12, 31), "x", "2026-10-21T10:00:00", True, 1)
    raw = BASE + [flow("SubscriptionRevenue", 2022, 9 * M, start="2022-04-01", end="2022-06-30",
                       prefix="acme", **Q3)]
    [f] = [f for f in run(raw, overrides=[o], years=3).interim if f.line_item == "gross_profit"]
    assert (f.detail["override_id"], f.detail["override_semantic"]) == (3, True)


def test_an_interim_override_outranks_a_standard_concept_instead_of_tying_with_it():
    from valor.overrides import Override
    o = Override(3, "sec:1", "concept", "acme:SubscriptionRevenue", "gross_profit",
                 date(2020, 1, 1), date(2022, 12, 31), "x", "2026-10-21T10:00:00", False, 1)
    period = dict(start="2022-04-01", end="2022-06-30")
    raw = BASE + [flow("SubscriptionRevenue", 2022, 9 * M, prefix="acme", **period, **Q3),
                  flow("GrossProfit", 2022, 8 * M, **period, **Q3)]
    [f] = [f for f in run(raw, overrides=[o], years=3).interim if f.line_item == "gross_profit"]
    assert (f.status, f.value) == (Status.OFFICIAL, Decimal(9 * M))  # a tie would be a conflict
    assert f.detail["shadowed"] == [{"concept": "us-gaap:GrossProfit", "value": str(8 * M),
                                     "document": "Q3-22", "why": "overridden"}]


def test_a_10q_a_supersedes_the_10q_it_amends_filed_the_same_day():
    period = dict(start="2022-04-01", end="2022-06-30")
    amended = dict(Q3, accn="0Q3-22/A", form="10-Q/A")  # sorts before the original's accession
    raw = BASE + [flow("Revenues", 2022, 33 * M, **period, **Q3),
                  flow("Revenues", 2022, 34 * M, **period, **amended)]
    [f] = run(raw, years=3).interim
    assert (f.status, f.value, f.document) == (Status.OFFICIAL, Decimal(34 * M), "0Q3-22/A")
    assert f.flags == (Flag.INTERIM, Flag.RESTATED)


def test_a_value_left_out_by_a_condition_is_traced_on_an_interim_figure_that_has_a_value():
    period = dict(start="2022-04-01", end="2022-06-30")
    raw = BASE + [flow("ProfitLoss", 2022, 8 * M, **period, **Q3),
                  flow("NetIncomeLoss", 2022, 7 * M, **period, **Q3),
                  inst("MinorityInterest", 2022, 1 * M, end="2022-06-30", **Q3)]
    [profit] = [f for f in run(raw, years=3).interim if f.line_item == "net_profit"]
    assert profit.value == Decimal(8 * M)
    assert profit.detail["shadowed"] == [
        {"concept": "us-gaap:NetIncomeLoss", "value": str(7 * M), "document": "Q3-22",
         "why": "gate:us-gaap:MinorityInterest"}]


def test_two_interim_overrides_that_collide_name_both():
    from valor.overrides import Override
    period = dict(start="2022-04-01", end="2022-06-30")

    def ov(oid, key):
        return Override(oid, "sec:1", "concept", key, "gross_profit", date(2020, 1, 1),
                        date(2022, 12, 31), "x", "2026-10-21T10:00:00", False, 1)
    raw = BASE + [flow("A", 2022, 9 * M, prefix="acme", **period, **Q3),
                  flow("B", 2022, 5 * M, prefix="acme", **period, **Q3)]
    r = run(raw, overrides=[ov(3, "acme:A"), ov(4, "acme:B")], years=3)
    [f] = [f for f in r.interim if f.line_item == "gross_profit"]
    assert (f.status, f.reason, f.detail["override_ids"]) == (
        Status.CONFLICT, "conflict:concepts", [3, 4])


def test_the_minority_balance_gate_of_a_10q_needs_the_balance_at_that_period_end():
    # A 10-Q has the balance of its own quarter end, not of the comparative column's: the prior
    # year's column is judged without it and says the balance was not looked for.
    raw = BASE + [
        flow("NetIncomeLoss", 2022, 7 * M, start="2022-04-01", end="2022-06-30", **Q3),
        flow("NetIncomeLoss", 2022, 6 * M, start="2021-04-01", end="2021-06-30", **Q3),
        inst("MinorityInterest", 2022, 1 * M, end="2022-06-30", **Q3)]
    profit = {f.period_end: f for f in run(raw, years=3).interim if f.line_item == "net_profit"}
    assert profit["2022-06-30"].status == Status.MISSING
    prior = profit["2021-06-30"]
    assert (prior.status, prior.value) == (Status.OFFICIAL, Decimal(6 * M))
    assert prior.detail["gate_unchecked"] == ["us-gaap:MinorityInterest"]
    assert "us-gaap:MinorityInterest" not in prior.detail["none_tagged"]


def test_the_minority_share_of_profit_gate_also_works_in_a_10q():
    period = dict(start="2022-04-01", end="2022-06-30")
    raw = BASE + [flow("NetIncomeLoss", 2022, 7 * M, **period, **Q3),
                  flow("NetIncomeLossAttributableToNoncontrollingInterest", 2022, 1 * M, **period,
                       **Q3)]
    [profit] = [f for f in run(raw, years=3).interim if f.line_item == "net_profit"]
    assert profit.status == Status.MISSING
    assert profit.detail["shadowed"][0]["why"] == (
        "gate:us-gaap:NetIncomeLossAttributableToNoncontrollingInterest")


def test_diluted_share_counts_of_a_10q_are_missing_too_when_the_cover_shows_a_split():
    raw = BASE + [
        flow("WeightedAverageNumberOfDilutedSharesOutstanding", 2022, 10_000_000, unit="shares",
             start="2022-04-01", end="2022-06-30", **Q3),
        cover(10_000_000, accn="A2021", filed="2021-11-01"),
        cover(40_000_000, accn="Q3-22", filed="2022-08-01", form="10-Q", fy=2022)]
    [shares] = [f for f in run(raw, years=3).interim if f.line_item == "shares_diluted"]
    assert (shares.status, shares.reason) == (Status.MISSING, "split_adjustment_unknown")
    assert shares.detail["cover_count_jump"]["latest_filing"] == "Q3-22"
    assert shares.detail["as_printed"] == "10000000"


def test_an_interim_per_share_figure_says_when_the_cover_count_could_not_be_checked():
    raw = BASE + [flow("EarningsPerShareDiluted", 2022, "0.30", unit="USD/shares",
                       start="2022-04-01", end="2022-06-30", **Q3)]
    [eps] = [f for f in run(raw, years=3).interim if f.line_item == "eps_diluted"]
    assert eps.status == Status.OFFICIAL
    assert eps.detail["split_check"] == "cover_count_not_available"


def test_a_10qt_transition_report_is_an_interim_report():
    raw = BASE + [flow("Revenues", 2022, 5 * M, start="2022-04-01", end="2022-06-30",
                       **dict(Q3, form="10-QT"))]
    assert len(run(raw, years=3).interim) == 1


def test_the_last_annual_report_may_be_a_10k405_and_an_older_10q_is_then_not_kept():
    last = flow("Revenues", 2022, 130 * M, form="10-K405", accn="A2022", fy=2022,
                filed="2022-11-01")
    q = flow("Revenues", 2022, 5 * M, start="2022-04-01", end="2022-06-30", **Q3)  # filed 2022-08-01
    assert run(BASE + [last, q], years=3).interim == ()


def test_interim_facts_in_another_currency_are_dropped_and_counted():
    jpy = flow("Revenues", 2022, 5 * M, unit="JPY", start="2022-04-01", end="2022-06-30", **Q3)
    r = run(BASE + [jpy], years=3)
    assert r.interim == () and r.dropped_other_currency == 1


def test_only_the_foreign_interim_facts_are_dropped_not_the_reporting_currency_ones():
    period = dict(start="2022-04-01", end="2022-06-30")
    usd = flow("Revenues", 2022, 5 * M, **period, **Q3)
    jpy = flow("Revenues", 2022, 5 * M, unit="JPY", **period, **Q3)
    assert run(BASE + [usd, jpy], years=3).dropped_other_currency == 1


def test_a_zero_interim_outflow_is_zero_not_negative_zero():
    raw = BASE + [flow("PaymentsToAcquirePropertyPlantAndEquipment", 2022, 0,
                       start="2022-04-01", end="2022-06-30", **Q3)]
    [f] = [f for f in run(raw, years=3).interim if f.line_item == "capex_ppe"]
    assert str(f.value) == "0"


def test_a_10q_with_a_balance_sheet_and_no_minorities_says_the_gate_was_looked_for():
    period = dict(start="2022-04-01", end="2022-06-30")
    raw = BASE + [flow("NetIncomeLoss", 2022, 7 * M, **period, **Q3),
                  inst("Assets", 2022, 600 * M, end="2022-06-30", **Q3)]
    [profit] = [f for f in run(raw, years=3).interim if f.line_item == "net_profit"]
    assert profit.status == Status.OFFICIAL
    assert "us-gaap:MinorityInterest" in profit.detail["none_tagged"]
    assert "gate_unchecked" not in profit.detail


def test_an_equity_statement_instant_does_not_make_a_10q_balance_sheet():
    period = dict(start="2022-04-01", end="2022-06-30")
    raw = BASE + [flow("NetIncomeLoss", 2022, 7 * M, **period, **Q3),
                  inst("StockholdersEquity", 2022, 600 * M, end="2022-06-30", **Q3)]
    [profit] = [f for f in run(raw, years=3).interim if f.line_item == "net_profit"]
    assert profit.detail["gate_unchecked"] == ["us-gaap:MinorityInterest"]


def test_an_extension_concept_in_a_foreign_currency_is_not_counted_as_dropped():
    ext = flow("Thing", 2022, 5 * M, unit="JPY", prefix="acme", start="2022-04-01",
               end="2022-06-30", **Q3)
    assert run(BASE + [ext], years=3).dropped_other_currency == 0


@pytest.mark.parametrize("breakage, message", [
    ({"chosen": None}, "a selection without a chosen value"),
    ({"status": "restated", "original": None}, "a restatement without an original"),
], ids=["no-chosen-value", "restatement-without-original"])
def test_a_broken_selection_invariant_raises_the_fault_of_the_program(
        monkeypatch, breakage, message):
    import dataclasses

    import valor.interim as interim
    real = interim.select_value

    def broken(usable):
        picked = real(usable)
        return dataclasses.replace(picked, **breakage) if picked is not None else None

    monkeypatch.setattr(interim, "select_value", broken)
    raw = BASE + [flow("Revenues", 2022, 31 * M, start="2021-10-01", end="2021-12-31", **Q1)]
    with pytest.raises(interim.InterimFault, match=message):
        run(raw, years=3)
```

Fichero `tests/test_overrides.py` (añadir después de `test_effects_count_figures_and_say_why_when_there_are_none`):

```python
from datetime import date, datetime
from decimal import Decimal

import pytest

from valor.chart import load_chart
from valor.model import Fact, Source, Status
from valor.overrides import (
    OverrideError,
    add_override,
    get_override,
    key_kind_of,
    override_effects,
    overrides_for,
    remove_override,
)
from valor.store import Company, Store

NOW = datetime(2026, 10, 21, 12, 0, 0)


@pytest.fixture
def env():
    s = Store(":memory:")
    s.upsert_company(Company("sec:1", "Acme"))
    yield s, load_chart()
    s.close()


def new(s, chart, **kw):
    args = dict(company_id="sec:1", key="acme:SubscriptionRevenue", line_item="revenue",
                from_period="2019-09-30", to_period="2023-09-30", reason="Tagged as extension",
                now=NOW)
    args.update(kw)
    return add_override(s, chart, **args)


def test_an_override_is_active_at_once_with_its_justification_and_no_semantic_flag(env):
    s, chart = env
    o = new(s, chart)
    assert (o.active, o.removed_at, o.key_kind, o.semantic) == (True, None, "concept", False)
    assert (o.reason, o.created_at, o.sign) == ("Tagged as extension", "2026-10-21T12:00:00", 1)
    assert o.covers(date(2021, 9, 30)) and not o.covers(date(2024, 9, 30))
    assert [x.id for x in overrides_for(s, "sec:1")] == [o.id]


def test_a_semantic_override_is_stored_as_such(env):
    s, chart = env
    assert new(s, chart, semantic=True).semantic is True


def test_the_sign_defaults_to_plus_one_and_only_plus_or_minus_one_is_accepted(env):
    s, chart = env
    assert new(s, chart).sign == 1
    assert new(s, chart, key="acme:Capex", line_item="capex_ppe", sign=-1).sign == -1
    with pytest.raises(OverrideError, match="sign"):
        new(s, chart, key="acme:Bad", sign=2)


def test_removing_keeps_the_row_marked_and_hides_it_from_the_active_list(env):
    s, chart = env
    o = new(s, chart)
    gone = remove_override(s, o.id, now=NOW)
    assert (gone.active, gone.removed_at) == (False, "2026-10-21T12:00:00")
    assert overrides_for(s, "sec:1") == []
    assert [x.id for x in overrides_for(s, "sec:1", include_removed=True)] == [o.id]
    assert get_override(s, o.id).removed_at is not None


def test_cannot_remove_twice_or_an_unknown_id(env):
    s, chart = env
    o = new(s, chart)
    remove_override(s, o.id)
    with pytest.raises(OverrideError, match="already removed"):
        remove_override(s, o.id)
    with pytest.raises(OverrideError, match="no override"):
        remove_override(s, 999)


@pytest.mark.parametrize("kw,msg", [
    (dict(line_item="nonsense"), "unknown chart line"),
    (dict(from_period="2024-01-01", to_period="2020-01-01"), "after"),
    (dict(reason="  "), "justification"),
])
def test_invalid_overrides_are_rejected(env, kw, msg):
    s, chart = env
    with pytest.raises(OverrideError, match=msg):
        new(s, chart, **kw)


def test_an_active_duplicate_is_rejected_but_a_removed_one_frees_its_key(env):
    s, chart = env
    first = new(s, chart)
    with pytest.raises(OverrideError, match="already exists"):
        new(s, chart)
    remove_override(s, first.id)
    again = new(s, chart)  # the same key and periods, applied afresh
    assert again.id != first.id and again.active


def test_key_kind():
    assert key_kind_of("aapl:Foo") == "concept"
    assert key_kind_of("Revenue from sales") == "label"
    assert key_kind_of("Ventas: netas") == "label"


def test_a_badly_written_date_is_an_override_error_not_a_traceback(env):
    s, chart = env
    with pytest.raises(OverrideError, match="dates like"):
        new(s, chart, from_period="2019/09/30")


def fact(override_id=None, **detail):
    d = dict(detail)
    if override_id is not None:
        d["override_id"] = override_id
    return Fact("sec:1", "revenue", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                value=Decimal(1), unit="USD",
                detail=d)


def test_effects_count_figures_and_say_why_when_there_are_none(env):
    s, chart = env
    used = new(s, chart)
    unused = new(s, chart, key="acme:Typo")
    label = new(s, chart, key="Revenue from sales")
    gone = new(s, chart, key="acme:Gone")
    gone = remove_override(s, gone.id)
    facts = [fact(used.id), fact(used.id), fact(None)]
    fx = override_effects([used, unused, label, gone], facts)
    assert fx[used.id] == {"figures": 2, "effect": "applied", "why": None}
    assert fx[unused.id]["effect"] == "no_effect" and fx[unused.id]["figures"] == 0
    assert "spelling" in fx[unused.id]["why"]
    assert fx[label.id]["effect"] == "inactive" and "plan 6" in fx[label.id]["why"]
    assert fx[gone.id]["effect"] == "removed" and fx[gone.id]["figures"] == 0


def test_a_collision_conflict_that_lists_the_override_counts_as_a_figure_it_affected(env):
    s, chart = env
    first, second = new(s, chart), new(s, chart, key="acme:Other")
    collided = Fact("sec:1", "gross_profit", 2021, "2021-09-30", Source.SEC_XBRL, Status.CONFLICT,
                    reason="conflict:concepts", detail={"override_ids": [first.id, second.id]})
    fx = override_effects([first, second], [collided])
    assert fx[first.id] == {"figures": 1, "effect": "applied", "why": None}
    assert fx[second.id]["figures"] == 1


@pytest.mark.parametrize("frm,to", [
    ("2022-01-01", "2024-01-01"),  # overlaps the end
    ("2017-01-01", "2019-09-30"),  # overlaps the start (touching day)
    ("2020-01-01", "2021-01-01"),  # contained
    ("2015-01-01", "2030-01-01"),  # containing
])
def test_an_overlapping_active_override_of_the_same_key_is_rejected(env, frm, to):
    s, chart = env
    first = new(s, chart)
    with pytest.raises(OverrideError, match=f"overlaps override {first.id}"):
        new(s, chart, from_period=frm, to_period=to)


def test_adjacent_ranges_and_removed_overrides_do_not_block(env):
    s, chart = env
    first = new(s, chart)
    assert new(s, chart, from_period="2023-10-01", to_period="2025-09-30").active
    assert new(s, chart, from_period="2010-01-01", to_period="2019-09-29").active
    remove_override(s, first.id)
    assert new(s, chart, from_period="2020-01-01", to_period="2021-01-01").active


def test_the_duplicate_message_names_the_existing_override(env):
    s, chart = env
    first = new(s, chart)
    with pytest.raises(OverrideError, match=f"override {first.id}"):
        new(s, chart)


def test_an_unknown_company_is_not_reported_as_a_duplicate(env):
    s, chart = env
    with pytest.raises(OverrideError, match="unknown company"):
        new(s, chart, company_id="sec:999")


def test_the_key_is_stripped_and_an_empty_key_is_rejected(env):
    s, chart = env
    o = new(s, chart, key=" acme:Y ")
    assert (o.key, o.key_kind) == ("acme:Y", "concept")
    with pytest.raises(OverrideError, match="key"):
        new(s, chart, key="   ")


def test_covers_is_inclusive_at_both_ends_and_a_one_day_range_is_accepted(env):
    s, chart = env
    o = new(s, chart)
    assert o.covers(date(2019, 9, 30)) and o.covers(date(2023, 9, 30))
    assert not o.covers(date(2019, 9, 29)) and not o.covers(date(2023, 10, 1))
    one = new(s, chart, key="acme:One", from_period="2021-09-30", to_period="2021-09-30")
    assert one.covers(date(2021, 9, 30))


def test_the_reason_is_stored_stripped(env):
    s, chart = env
    assert new(s, chart, reason="  because  ").reason == "because"


def test_a_removed_label_override_reports_removed_not_inactive(env):
    s, chart = env
    o = remove_override(s, new(s, chart, key="Revenue from sales").id)
    assert override_effects([o], [])[o.id]["effect"] == "removed"
    assert "revert" in override_effects([o], [])[o.id]["why"]
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_normalise.py tests/test_normalise_splits.py tests/test_interim.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.normalise'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/normalise.py`:

```python
"""Raw XBRL facts -> chart-of-accounts figures with status, provenance and flags."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from typing import Any

from valor.chart import Candidate, Chart, ChartLine, Mapping
from valor.interim import (
    CURRENCY_UNIT,
    balance_anchor_concepts,
    count_other_currency,
    instant_gate_concepts,
    interim_figures,
    signed,
)
from valor.model import (
    NO_FILING_FOR_YEAR,
    NO_MAPPING,
    NOT_TAGGED,
    SPLIT_ADJUSTMENT_UNKNOWN,
    Fact,
    Flag,
    Source,
    Status,
)
from valor.numbers import same_value
from valor.overrides import Override, conflict_detail
from valor.periods import YearLabels, build_year_labels, is_annual_duration, is_annual_form
from valor.sec.facts import RawFact, is_standard_concept
from valor.select import CONFLICT, RESTATED, Obs, select_value, split_gated
from valor.splits import (
    COVER_CONCEPT,
    CoverJump,
    SplitEvent,
    basis_factor,
    cover_count_jump,
    detect_splits,
    explained_by_split,
    rebase,
    share_count_jumps,
)


class NormaliseError(Exception):
    """The raw facts cannot be normalised at all (e.g. no currency can be identified)."""


@dataclass(frozen=True)
class NormaliseResult:
    facts: list[Fact]
    currency: str
    labels: YearLabels
    dropped_other_currency: int  # facts in another currency, left out and reported
    splits: list[SplitEvent]  # stock splits found in the filings
    # What the cover-page share counts say about a split after the last annual report:
    # "ok", "jump" (per-share lines are left missing) or "not_available" (cannot be ruled out).
    cover_check: str = "not_available"
    cover_jump: CoverJump | None = None
    # Quarterly figures after the last annual report, flagged ``interim``; the 10-year series
    # (``facts``) never contains them.
    interim: tuple[Fact, ...] = ()
    # Fiscal-year labels that two of the issuer's own period ends share (the issuer mis-set ``fy``):
    # label -> those ends. The latest end stands in for the label; each of its figures says so in
    # ``detail.label_collision``, so a year is never dropped without a trace.
    label_collisions: dict[int, tuple[date, ...]] = field(default_factory=dict)
    # Currencies with exactly as many monetary facts as the one chosen (the alphabetically first is
    # used): empty when the reporting currency was not a tie.
    currency_tie: tuple[str, ...] = ()


def _shift_year(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 February
        return d.replace(year=d.year + years, day=28)


def _currency_counts(annual: Iterable[RawFact]) -> Counter[str]:
    counts = Counter(f.unit for f in annual
                     if CURRENCY_UNIT.match(f.unit) and f.concept.startswith(("us-gaap:", "ifrs-full:")))
    if not counts:
        raise NormaliseError("no monetary facts: cannot identify the reporting currency")
    return counts


def reporting_currency(annual: Iterable[RawFact]) -> tuple[str, int]:
    """The currency with most facts (a tie goes to the alphabetically first: see
    ``currency_tie``) and how many facts are in any other."""
    counts = _currency_counts(annual)
    currency = min(counts, key=lambda unit: (-counts[unit], unit))
    return currency, sum(n for unit, n in counts.items() if unit != currency)


def currency_tie(annual: Iterable[RawFact]) -> tuple[str, ...]:
    counts = _currency_counts(annual)
    top = max(counts.values())
    tied = tuple(sorted(unit for unit, n in counts.items() if n == top))
    return tied if len(tied) > 1 else ()


def _matches(f: RawFact, line: ChartLine, unit: str) -> bool:
    if f.unit != unit:
        return False
    if line.kind == "flow":
        return is_annual_duration(f.start, f.end)
    return f.start is None


def normalise(
    company_id: str,
    raw: list[RawFact],
    chart: Chart,
    mapping: Mapping,
    *,
    overrides: Iterable[Override] = (),
    years: int = 12,
    source: Source = Source.SEC_XBRL,
) -> NormaliseResult:
    annual = [f for f in raw if is_annual_form(f.form)]
    labels = build_year_labels(raw)
    currency, dropped = reporting_currency(annual)
    tie = currency_tie(annual)
    dropped += count_other_currency(raw, labels, currency)
    unit_for = {"currency": currency, "shares": "shares", "per_share": f"{currency}/shares"}

    index: dict[tuple[str, date], list[RawFact]] = defaultdict(list)
    for f in annual:
        if f.end in labels.annual_ends:
            index[(f.concept, f.end)].append(f)

    # fiscal-year label -> period end (own annual filing preferred, else the latest end)
    ends_by_label: dict[int, list[date]] = defaultdict(list)
    for end in sorted(labels.annual_ends):
        ends_by_label[labels.label(end)[0]].append(end)
    if not ends_by_label:
        raise NormaliseError("no annual-duration flow in any annual report: no fiscal year to anchor")
    latest_label = max(ends_by_label)
    latest_end = max(ends_by_label[latest_label])
    window: dict[int, date] = {}
    collisions: dict[int, tuple[date, ...]] = {}
    for label in range(latest_label - years + 1, latest_label + 1):
        ends = ends_by_label.get(label)
        if ends:
            owned = [e for e in ends if e in labels.own]
            window[label] = max(owned or ends)
            if len(owned) > 1:
                collisions[label] = tuple(sorted(owned))
        else:
            window[label] = _shift_year(latest_end, label - latest_label)

    instant_gates = instant_gate_concepts(chart, mapping)
    anchors = balance_anchor_concepts(mapping)
    balance_ends = frozenset(end for (concept, end), fs in index.items()
                             if concept in anchors and any(f.start is None for f in fs))
    splits = _find_splits(index, chart, mapping, unit_for, sorted(labels.annual_ends))
    cover_check, cover_jump = _cover_check(raw)

    fx_unmapped = _unmapped_fx_effects(annual, labels, mapping)
    newest = _newest_presentations(annual, chart, mapping, unit_for)
    filed_of = {f.accession: f.filed for f in annual}

    overrides_list = list(overrides)
    concept_overrides = [o for o in overrides_list if o.key_kind == "concept"]
    active = [o for o in concept_overrides if o.active]
    removed = [o for o in concept_overrides if not o.active]

    facts: list[Fact] = []
    for line in chart.lines:
        unit = unit_for[line.unit]
        for label, end in sorted(window.items()):
            fact = _figure(
                company_id, source, line, label, end, unit, currency, labels, index,
                mapping, [o for o in active if o.line_item == line.id and o.covers(end)],
                [o for o in removed if o.line_item == line.id and o.covers(end)], splits,
                cover_jump, cover_check, instant_gates, balance_ends,
            )
            if line.id == "fx_effect" and fact.status == Status.MISSING and fx_unmapped.get(end):
                fact = replace(fact, detail={**fact.detail,
                                             "unmapped_fx_concepts": fx_unmapped[end]})
            fact = _flag_withdrawn(fact, line, end, unit, index, mapping, newest, filed_of)
            if label in collisions:
                note = {"ends": [e.isoformat() for e in collisions[label]], "used": end.isoformat()}
                fact = replace(fact, detail={**fact.detail, "label_collision": note})
            elif fact.reason == NO_FILING_FOR_YEAR and (label + 1) in collisions:
                # the year whose end was displaced by a label collision: not simply "no filing"
                note = {"ends": [e.isoformat() for e in collisions[label + 1]],
                        "displaced_by": label + 1}
                fact = replace(fact, detail={**fact.detail, "label_collision": note})
            facts.append(fact)
    interim = interim_figures(
        company_id, raw, chart, mapping, currency=currency, labels=labels, unit_for=unit_for,
        overrides=overrides_list, cover_jump=cover_jump, cover_check=cover_check, source=source)
    return NormaliseResult(facts, currency, labels, dropped, splits, cover_check, cover_jump,
                           tuple(interim), collisions, tie)


def _unmapped_fx_effects(annual: list[RawFact], labels: YearLabels,
                         mapping: Mapping) -> dict[date, list[str]]:
    """period end -> exchange-rate-effect concepts an annual filing tags that no line maps: any
    us-gaap ``EffectOfExchangeRate...``, or an extension whose name has ``ExchangeRate`` and
    ``Cash``. A filer that tags none has no such effect (zero); one that tags such a concept under
    a name nobody maps has an effect the net-change identity cannot see."""
    mapped = {c.concept for c in mapping.for_line("fx_effect")}
    found: dict[date, set[str]] = defaultdict(set)
    for f in annual:
        if f.end not in labels.annual_ends or f.concept in mapped or f.start is None:
            continue
        if not is_annual_duration(f.start, f.end):
            continue
        prefix, _, local = f.concept.partition(":")
        if (prefix == "us-gaap" and local.startswith("EffectOfExchangeRate")) or (
                not is_standard_concept(f.concept) and "ExchangeRate" in local and "Cash" in local):
            found[f.end].add(f.concept)
    return {end: sorted(names) for end, names in found.items()}


# The line whose presence in a filing means "this filing presents that statement for the period".
# Any other line is not enough: a 10-K also repeats opening balances (the cash a cash-flow
# statement starts from, the equity an equity statement starts from) for years it does not present.
ANCHOR_LINES = {"bs": "total_assets", "is": "net_profit", "cf": "cfo"}


# How many of its most recent dates a filing presents for a statement: the balance sheet shows two
# balance dates, the income statement and the cash flow three years. The anchor tagged for an older
# date (assets by segment in a note, say) presents nothing.
PRESENTED_DATES = {"bs": 2, "is": 3, "cf": 3}


def _newest_presentations(
    annual: Iterable[RawFact], chart: Chart, mapping: Mapping, unit_for: dict[str, str],
) -> dict[tuple[str, date], tuple[date, str]]:
    """(statement, period end) -> (filed, accession) of the newest annual filing (10-K or 10-K/A)
    that PRESENTS that statement for that period: it reports the statement's ANCHOR
    (``ANCHOR_LINES``, found through the chart's own candidate concepts) for it, and the period is
    among the most recent ones that filing reports the anchor for (``PRESENTED_DATES``). Where no
    filing does there is no entry: the engine cannot tell, and says nothing.

    Annual figures only: the interim figures are out of scope of rule N (a 10-Q is not a
    presentation of a fiscal year, and they are never part of the 10-year series).
    """
    annual = list(annual)
    newest: dict[tuple[str, date], tuple[date, str]] = {}
    for statement, anchor in ANCHOR_LINES.items():
        line = chart.line(anchor)
        concepts = {c.concept for c in mapping.for_line(anchor)}
        ends: dict[tuple[date, str], set[date]] = defaultdict(set)  # (filed, accession) -> dates
        for f in annual:
            if f.concept in concepts and _matches(f, line, unit_for[line.unit]):
                ends[(f.filed, f.accession)].add(f.end)
        for filing, dates in ends.items():
            for end in sorted(dates, reverse=True)[:PRESENTED_DATES[statement]]:
                key = (statement, end)
                newest[key] = max(newest.get(key, filing), filing)
    return newest


def _flag_withdrawn(
    fact: Fact, line: ChartLine, end: date, unit: str,
    index: dict[tuple[str, date], list[RawFact]], mapping: Mapping,
    newest: dict[tuple[str, date], tuple[date, str]], filed_of: dict[str, date],
) -> Fact:
    """Rule N. An official figure from an older filing, when the newest annual filing that presents
    the same statement for the same period no longer reports ANY concept of the line, keeps its
    value and status but says so (``not_in_latest_presentation``, mark N): the line may now sit
    inside another line of that presentation, so a column that adds it to the rest can count it
    twice. Never dropped, summed or re-allocated."""
    if fact.status != Status.OFFICIAL or fact.document is None:
        return fact
    latest = newest.get((line.statement, end))
    own = (filed_of[fact.document], fact.document) if fact.document in filed_of else None
    if latest is None or own is None or own >= latest:
        return fact  # it IS (or is as new as) the newest presentation of its year
    # Every candidate of the line, not only the figure's own concept. An override's concept needs no
    # entry: a newer filing that reports it would itself have been the figure's source.
    concepts = {c.concept for c in mapping.for_line(line.id)}
    if any(f.accession == latest[1] and _matches(f, line, unit)
           for concept in concepts for f in index.get((concept, end), [])):
        return fact
    return replace(
        fact, flags=(*fact.flags, Flag.NOT_IN_LATEST_PRESENTATION),
        detail={**fact.detail, "latest_presentation": latest[1], "filed": latest[0].isoformat()})


def _cover_check(raw: list[RawFact]) -> tuple[str, CoverJump | None]:
    """Compare the latest cover-page share count with the one of the LAST annual report.

    Only that report's own cover is a baseline: if it has none (or several different ones, as with
    classes of shares), comparing with an older report's cover would blame the years in between.
    """
    annual = [f for f in raw if is_annual_form(f.form)]
    if not annual:
        return "not_available", None
    last = max(annual, key=lambda f: (f.filed, f.accession))
    covers = [Obs(f.concept, f.value, f.accession, f.filed, None, f.form.endswith("/A"))
              for f in raw if f.concept == COVER_CONCEPT and f.unit == "shares"]
    # Several different counts on one later cover (two classes): the larger decides, whatever the
    # order the facts arrive in.
    covers.sort(key=lambda o: (o.filed, o.accession, -o.value))
    baseline = {o.value: o for o in covers if o.accession == last.accession}
    if len(baseline) != 1:
        return "not_available", None
    jump = cover_count_jump(next(iter(baseline.values())), covers)
    return ("jump", jump) if jump else ("ok", None)


def _find_splits(index: dict[tuple[str, date], list[RawFact]], chart: Chart, mapping: Mapping,
                 unit_for: dict[str, str], ends: list[date]) -> list[SplitEvent]:
    jumps = []
    for line in chart.lines:
        if line.unit != "shares":
            continue
        for end in ends:
            for cand in mapping.for_line(line.id):
                jumps.extend(share_count_jumps(
                    _observations(index, cand, end, line, unit_for[line.unit])))
    return detect_splits(jumps)


def _tagged_in(index: dict[tuple[str, date], list[RawFact]], end: date,
               instant_gates: frozenset[str]):
    """Is a gate concept tagged for the period?

    A duration gate (the minorities' share of profit) is judged against the newest filing that
    reports the period. A balance gate (``MinorityInterest``) against the newest filing that
    reports that balance at the period end: a 10-K omits the old balance sheets its income
    statements still cover, so the newest filing of the period would read "untagged" for them.
    """
    def tagged(gate: str, accession: str) -> bool:
        if gate in instant_gates:
            return any(f.start is None for f in index.get((gate, end), []))
        return any(f.accession == accession and (f.start is None or is_annual_duration(f.start, f.end))
                   for f in index.get((gate, end), []))
    return tagged


def _observations(index: dict[tuple[str, date], list[RawFact]], cand: Candidate, end: date,
                  line: ChartLine, unit: str) -> list[Obs]:
    return [Obs(cand.concept, signed(f.value, cand.sign), f.accession, f.filed, f.start,
                f.form.endswith("/A"))
            for f in index.get((cand.concept, end), []) if _matches(f, line, unit)]


def _figure(
    company_id: str, source: Source, line: ChartLine, label: int, end: date, unit: str,
    currency: str, labels: YearLabels, index: dict[tuple[str, date], list[RawFact]],
    mapping: Mapping, active: list[Override], removed: list[Override], splits: list[SplitEvent],
    cover_jump: CoverJump | None = None, cover_check: str = "ok",
    instant_gates: frozenset[str] = frozenset(), balance_ends: frozenset[date] = frozenset(),
) -> Fact:
    override_for = {o.key: o for o in active}
    # An override is the skill's explicit judgement for these periods: it outranks every mapped
    # candidate (including the same concept, which it replaces), so it always takes effect when
    # its concept is reported, and the values it outranks are listed in detail.shadowed.
    candidates = [Candidate(o.key, o.sign, judgement=True, rank=-1) for o in active] + [
        c for c in mapping.for_line(line.id) if c.concept not in override_for]
    usable, left_out = split_gated(
        [(c, _observations(index, c, end, line, unit)) for c in candidates],
        _tagged_in(index, end, instant_gates))
    selection = select_value(usable)

    base: dict[str, Any] = dict(
        company_id=company_id, line_item=line.id, fiscal_year=label,
        period_end=end.isoformat(), source=source,
    )
    own = end in labels.own
    if selection is None:
        for o in removed:  # the concept is reported but nothing maps it any more
            if _observations(index, Candidate(o.key), end, line, unit):
                return Fact(**base, status=Status.MISSING, reason=NO_MAPPING,
                            detail={"override_id": o.id, "removed": True, "concept": o.key})
        return Fact(**base, status=Status.MISSING, reason=NOT_TAGGED if own else NO_FILING_FOR_YEAR,
                    detail={"shadowed": left_out} if left_out else {})
    if selection.status == CONFLICT:
        detail = conflict_detail(selection, active)
        if left_out:
            detail["shadowed"] = left_out
        return Fact(**base, status=Status.CONFLICT, reason=selection.reason or "conflict",
                    detail=detail)

    if selection.chosen is None or selection.candidate is None:
        raise NormaliseError(f"{line.id} {end}: a selection without a chosen value")
    chosen, cand = selection.chosen, selection.candidate
    flags: list[Flag] = []
    detail: dict[str, Any] = {}
    value = chosen.value
    per_unit = line.unit in ("shares", "per_share")
    if cand.judgement:
        flags.append(Flag.JUDGEMENT)
    if cand.concept in override_for:
        detail["override_id"] = override_for[cand.concept].id
        detail["override_semantic"] = override_for[cand.concept].semantic
    if cand.unless_tagged:  # a gated candidate was chosen: say which concepts were absent
        # a balance gate is only "absent" if the year has a balance sheet to look in
        unchecked = [g for g in cand.unless_tagged if g in instant_gates and end not in balance_ends]
        detail["none_tagged"] = [g for g in cand.unless_tagged if g not in unchecked]
        if unchecked:
            detail["gate_unchecked"] = unchecked
    if selection.shadowed or left_out:  # other reported values that are not this figure
        detail["shadowed"] = [*selection.shadowed, *left_out]
    if per_unit and cover_jump:  # a split (or something as big) after the last annual report
        return Fact(**base, status=Status.MISSING, reason=SPLIT_ADJUSTMENT_UNKNOWN,
                    detail={"cover_count_jump": cover_jump.as_detail(),
                            "as_printed": str(chosen.value), "document": chosen.accession})
    if per_unit and cover_check == "not_available":
        detail["split_check"] = "cover_count_not_available"  # a later split cannot be ruled out
    if per_unit and splits:
        factor, unknown = basis_factor(chosen.filed, splits)
        if unknown:  # between the filings that bracket a split: never guess the basis
            return Fact(**base, status=Status.MISSING, reason=SPLIT_ADJUSTMENT_UNKNOWN)
        if factor != 1:
            value = rebase(value, factor, shares=line.unit == "shares")
            detail["split_adjustment"] = {"factor": str(factor), "from_value": str(chosen.value),
                                          "latest_filing": chosen.accession}
    if value != chosen.value:
        detail["as_printed"] = str(chosen.value)
    if selection.status == RESTATED:
        if selection.original is None:
            raise NormaliseError(f"{line.id} {end}: a restatement without an original")
        filed_of = {o.accession: o.filed for _, obs in usable for o in obs}

        def on_basis(printed: Decimal, filed: date) -> Decimal | None:
            """A printed per-share/share figure on the basis of ``value``; None when its filing
            sits in a split's bracket (the basis is unknown, never guessed)."""
            if not (per_unit and splits):
                return printed
            factor, unknown = basis_factor(filed, splits)
            if unknown:
                return None
            return printed if factor == 1 else rebase(printed, factor, shares=line.unit == "shares")

        original = on_basis(selection.original.value, selection.original.filed)
        history = []
        for h in selection.history:
            rebased = on_basis(Decimal(h["value"]), filed_of.get(h["document"], chosen.filed))
            entry = {**h, "value": None if rebased is None else str(rebased)}
            if rebased is None:
                entry.update(as_printed=h["value"], basis_unknown=True)
            elif rebased != Decimal(h["value"]):
                entry["as_printed"] = h["value"]
            history.append(entry)
        detail.update(original_value=None if original is None else str(original),
                      original_document=selection.original.accession,
                      restated_in=chosen.accession, history=history)
        if original is None:
            detail.update(original_as_printed=str(selection.original.value),
                          original_basis_unknown=True)
        elif original != selection.original.value:
            detail["original_as_printed"] = str(selection.original.value)
        if same_value(selection.original.value, chosen.value):  # as printed: a split is no return
            detail["reverted"] = True  # A, then B, then A again: restated twice, back to the start
        if per_unit and explained_by_split(
                selection.original.value, chosen.value, per_share=line.unit == "per_share",
                events=splits, original_filed=selection.original.filed,
                latest_filed=chosen.filed):
            detail["split_restated"] = True  # the later filing only re-based a split
        else:
            flags.append(Flag.RESTATED)
    if not own:
        detail["fiscal_year_derived"] = True
    return Fact(
        **base, status=Status.OFFICIAL, value=value,
        period_start=chosen.start.isoformat() if chosen.start else None, unit=unit,
        currency=None if line.unit == "shares" else currency, document=chosen.accession,
        concept=cand.concept, flags=tuple(flags), detail=detail,
    )


def extension_gaps(raw: list[RawFact], overrides: Iterable[Override] = ()) -> list[dict[str, Any]]:
    """Company-extension concepts nobody mapped: shown as gaps, never guessed into a line."""
    targeted = [o for o in overrides if o.active and o.key_kind == "concept"]
    gaps: dict[tuple[str, date, str], dict[str, Any]] = {}
    for f in raw:
        if is_standard_concept(f.concept) or not is_annual_form(f.form):
            continue
        if f.start is not None and not is_annual_duration(f.start, f.end):
            continue
        if any(o.key == f.concept and o.covers(f.end) for o in targeted):
            continue
        gaps[(f.concept, f.end, f.accession)] = {
            "concept": f.concept, "period_end": f.end.isoformat(),
            "period_start": f.start.isoformat() if f.start else None, "value": f.value,
            "unit": f.unit, "document": f.accession, "reason": NO_MAPPING}
    return sorted(gaps.values(), key=lambda g: (g["concept"], g["period_end"]))
```

Fichero `src/valor/interim.py`:

```python
"""Interim (10-Q) figures after the last annual report, kept flagged ``interim``.

The 10-year series never reads them (``Store.facts`` leaves them out unless asked): they are
stored so that the latest-period analysis (``valor latest``, LTM: Plan 2) can be built without
fetching again. Nothing is derived here. A 10-Q for the third quarter tags the quarter (3
months) AND the nine months to date: both are stored as reported, each with its own start,
because year-to-date is what the company reports and a standalone quarter is only ever
subtracted later, and only on one basis.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from typing import Any

from valor.chart import Candidate, Chart, ChartLine, Mapping
from valor.model import NOT_TAGGED, SPLIT_ADJUSTMENT_UNKNOWN, Fact, Flag, Source, Status
from valor.overrides import Override, conflict_detail
from valor.periods import YearLabels
from valor.sec.facts import RawFact
from valor.select import CONFLICT, RESTATED, Obs, select_value, split_gated
from valor.splits import CoverJump

BALANCE_ANCHOR = "total_assets"
CURRENCY_UNIT = re.compile(r"^[A-Z]{3}$")
ANNUAL_FILING_FORMS = ("10-K", "10-K405", "10-KT", "20-F", "40-F")
INTERIM_FORMS = ("10-Q", "10-QT")
INTERIM_MIN_DAYS = 55  # a 13-week quarter is 91 days; shorter periods are not reported alone
INTERIM_MAX_DAYS = 300  # nine months is about 273 days; a full year is 350+


class InterimFault(ValueError):
    """An invariant of the interim figures broke: a fault of the program, not of the data."""


def is_interim_form(form: str) -> bool:
    return form.removesuffix("/A") in INTERIM_FORMS


def is_interim_duration(start: date | None, end: date) -> bool:
    return start is not None and INTERIM_MIN_DAYS <= (end - start).days <= INTERIM_MAX_DAYS


def signed(value: Decimal, sign: int) -> Decimal:
    """The value with the line's sign applied; zero stays plain zero (never ``-0``)."""
    out = value * sign
    return out if out else Decimal(0)


def instant_gate_concepts(chart: Chart, mapping: Mapping) -> frozenset[str]:
    """Concepts that are balances (instants), judged by the period-end balance, not by a report."""
    return frozenset(c.concept for line in chart.lines if line.kind == "instant"
                     for c in mapping.for_line(line.id))


def balance_anchor_concepts(mapping: Mapping) -> frozenset[str]:
    """Concepts of the balance sheet's anchor line (total assets): an instant of one of them shows
    a balance sheet exists for that date. Any other instant could come from the statement of
    equity, which covers more dates than the balance sheet does."""
    return frozenset(c.concept for c in mapping.for_line(BALANCE_ANCHOR))


def months_of(start: date, end: date) -> int:
    return round((end - start).days / 30.44)


def interim_figures(
    company_id: str, raw: list[RawFact], chart: Chart, mapping: Mapping, *, currency: str,
    labels: YearLabels, unit_for: dict[str, str], overrides: Iterable[Override] = (),
    cover_jump: CoverJump | None = None, source: Source = Source.SEC_XBRL,
    cover_check: str = "ok",
) -> list[Fact]:
    scope = _scope(raw, labels)
    if scope is None:
        return []
    reports, last_end, last_label, in_scope = scope
    index: dict[tuple[str, date | None, date], list[RawFact]] = defaultdict(list)
    for f in in_scope:
        index[(f.concept, f.start, f.end)].append(f)
    instant_gates = instant_gate_concepts(chart, mapping)
    anchors = balance_anchor_concepts(mapping)
    balance_ends = frozenset(end for concept, start, end in index
                             if start is None and concept in anchors)
    periods = {(start, end) for _, start, end in index}

    active = [o for o in overrides if o.active and o.key_kind == "concept"]
    facts: list[Fact] = []
    for line in chart.lines:
        for start, end in sorted(periods, key=lambda p: (p[1], p[0] or date.min)):
            if (line.kind == "flow") != (start is not None):
                continue
            fact = _figure(company_id, source, line, start, end, currency, unit_for, index,
                           mapping, [o for o in active if o.line_item == line.id and o.covers(end)],
                           reports, labels, last_end, last_label, cover_jump, cover_check,
                           instant_gates, balance_ends)
            if fact:
                facts.append(fact)
    return facts


def _scope(raw: list[RawFact], labels: YearLabels):
    """(10-Q reports after the last annual report, its end, its label, their facts that count)."""
    annual_filings = [f.filed for f in raw if f.form in ANNUAL_FILING_FORMS]
    if not annual_filings or not labels.own:
        return None
    last_filed, last_end = max(annual_filings), max(labels.own)
    reports = {f.accession: f for f in raw if is_interim_form(f.form) and f.filed > last_filed}
    if not reports:
        return None
    in_scope = [f for f in raw if f.accession in reports and (
        (f.start is None and f.end > last_end)  # a balance at an interim date
        or is_interim_duration(f.start, f.end))]
    return reports, last_end, labels.own[last_end], in_scope


def count_other_currency(raw: list[RawFact], labels: YearLabels, currency: str) -> int:
    """Interim monetary facts in a currency other than the reporting one: left out, but counted."""
    scope = _scope(raw, labels)
    if scope is None:
        return 0
    return sum(1 for f in scope[3] if CURRENCY_UNIT.match(f.unit) and f.unit != currency
               and f.concept.startswith(("us-gaap:", "ifrs-full:")))


def _fiscal_year(end: date, labels: YearLabels, last_end: date, last_label: int) -> int:
    """The fiscal year an interim period belongs to: that of the annual end at or after it."""
    if end > last_end:
        return last_label + max(1, round((end - last_end).days / 365.25 + 0.49))
    later = [e for e in labels.annual_ends if e >= end]
    return labels.label(min(later))[0] if later else last_label


def _tagged_in(index: dict[tuple[str, date | None, date], list[RawFact]], start: date | None,
               end: date, instant_gates: frozenset[str]):
    """Is a gate concept tagged for the period? A duration gate is judged against the newest 10-Q
    reporting the period; a balance gate (``MinorityInterest``) against any 10-Q reporting that
    balance at the period end (the newest one may only carry its own quarter-end balance)."""
    def tagged(gate: str, accession: str) -> bool:
        if gate in instant_gates:
            return bool(index.get((gate, None, end)))
        return any(f.accession == accession for f in index.get((gate, start, end), []))
    return tagged


def _figure(
    company_id: str, source: Source, line: ChartLine, start: date | None, end: date,
    currency: str, unit_for: dict[str, str], index: dict[tuple[str, date | None, date], list[RawFact]],
    mapping: Mapping, overrides: list[Override], reports: dict[str, RawFact], labels: YearLabels,
    last_end: date, last_label: int, cover_jump: CoverJump | None, cover_check: str = "ok",
    instant_gates: frozenset[str] = frozenset(), balance_ends: frozenset[date] = frozenset(),
) -> Fact | None:
    unit = unit_for[line.unit]
    overridden = {o.key for o in overrides}
    candidates = [Candidate(o.key, o.sign, judgement=True, rank=-1) for o in overrides] + [
        c for c in mapping.for_line(line.id) if c.concept not in overridden]
    per_candidate = [
        (cand, [Obs(cand.concept, signed(f.value, cand.sign), f.accession, f.filed, f.start,
                    f.form.endswith("/A"))
                for f in index.get((cand.concept, start, end), []) if f.unit == unit])
        for cand in candidates]
    usable, left_out = split_gated(per_candidate, _tagged_in(index, start, end, instant_gates))
    selection = select_value(usable)
    if selection is None and not left_out:  # an interim period the filings report for other lines
        return None
    base: dict[str, Any] = dict(
        company_id=company_id, line_item=line.id,
        fiscal_year=_fiscal_year(end, labels, last_end, last_label),
        period_start=start.isoformat() if start else None, period_end=end.isoformat(),
        source=source)
    detail: dict[str, Any] = {}
    if start is not None:
        months = months_of(start, end)
        detail.update(months=months, cumulative=months > 3)
    if selection is None:  # reported, but only by a candidate its condition left out
        return Fact(**base, status=Status.MISSING, reason=NOT_TAGGED, flags=(Flag.INTERIM,),
                    detail={**detail, "shadowed": left_out})
    if selection.shadowed or left_out:
        detail["shadowed"] = [*selection.shadowed, *left_out]
    if selection.status == CONFLICT:
        return Fact(**base, status=Status.CONFLICT, reason=selection.reason or "conflict",
                    flags=(Flag.INTERIM,),
                    detail={**detail, **conflict_detail(selection, overrides)})
    if selection.chosen is None or selection.candidate is None:
        raise InterimFault(f"{line.id} {end}: a selection without a chosen value")
    chosen = selection.chosen
    report = reports[chosen.accession]
    detail.update(form=report.form, filing_fp=report.fp, filed=chosen.filed.isoformat())
    per_unit = line.unit in ("shares", "per_share")
    if per_unit and cover_jump:
        return Fact(**base, status=Status.MISSING, reason=SPLIT_ADJUSTMENT_UNKNOWN,
                    flags=(Flag.INTERIM,),
                    detail={**detail, "cover_count_jump": cover_jump.as_detail(),
                            "as_printed": str(chosen.value)})
    if per_unit and cover_check == "not_available":
        detail["split_check"] = "cover_count_not_available"  # a later split cannot be ruled out
    gate = selection.candidate.unless_tagged
    if gate:  # a gated candidate was chosen: say which concepts were absent, and which not looked for
        unchecked = [g for g in gate if g in instant_gates and end not in balance_ends]
        detail["none_tagged"] = [g for g in gate if g not in unchecked]
        if unchecked:
            detail["gate_unchecked"] = unchecked
    flags = [Flag.INTERIM]
    if selection.candidate.judgement:
        flags.append(Flag.JUDGEMENT)
    for o in overrides:
        if o.key == selection.candidate.concept:
            detail.update(override_id=o.id, override_semantic=o.semantic)
    if selection.status == RESTATED:
        flags.append(Flag.RESTATED)
        if selection.original is None:
            raise InterimFault(f"{line.id} {end}: a restatement without an original")
        detail.update(original_value=str(selection.original.value),
                      original_document=selection.original.accession, history=selection.history)
    return Fact(
        **base, status=Status.OFFICIAL, value=chosen.value, unit=unit,
        currency=None if line.unit == "shares" else currency, document=chosen.accession,
        concept=selection.candidate.concept, flags=tuple(flags), detail=detail)
```

Fichero `src/valor/overrides.py` (modificar: añadir `from valor.select import Selection` junto a `from valor.model import Fact`, y sustituir la función `override_effects` desde su `def` hasta la línea `out: dict[int, dict[str, Any]] = {}` (esta queda igual) por esto):

```python
"""Mapping overrides: a judgement the skill applies itself, kept visible and reversible.

An override says "this concept is that chart line for these periods". It outranks every mapped
candidate, so it always takes effect when its concept is reported (and the values it outranks are
listed on the figure). There is no approval gate (Josemi, 2026-10-21): what keeps overrides honest
is that every figure using one carries the judgement flag, ``valor gaps`` lists them all with their
justification, their ``semantic`` flag (set when the override changes what a figure means rather
than its name) and how many figures they changed, the interrogation of plan 4 asks about each of
them, and ``valor override remove`` undoes one. A removed override is kept, marked, so its figures
can say ``missing:no_mapping`` instead of silently looking like an untagged line.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from valor.chart import Chart
from valor.model import Fact
from valor.select import Selection
from valor.store import Store


class OverrideError(ValueError):
    """The override is invalid, a duplicate, or cannot be removed."""


@dataclass(frozen=True)
class Override:
    id: int
    company_id: str
    key_kind: str  # "concept" (XBRL qualified name) or "label" (PDF printed label)
    key: str
    line_item: str
    from_period: date
    to_period: date
    reason: str  # the justification, with the evidence (anchor, the filing's own label)
    created_at: str
    semantic: bool = False  # changes what the figure means, not just its name
    sign: int = 1  # -1 for a concept tagged positive that is an outflow (capex, buybacks)
    removed_at: str | None = None

    @property
    def active(self) -> bool:
        return self.removed_at is None

    def covers(self, period_end: date) -> bool:
        return self.from_period <= period_end <= self.to_period


def key_kind_of(key: str) -> str:
    """A qualified XBRL name has a prefix ("aapl:Foo"); anything else is a printed label."""
    return "concept" if ":" in key and " " not in key else "label"


def add_override(
    store: Store, chart: Chart, *, company_id: str, key: str, line_item: str,
    from_period: str, to_period: str, reason: str, semantic: bool = False, sign: int = 1,
    now: datetime | None = None,
) -> Override:
    """Store a new override. It applies from the next ``fetch`` of the company."""
    key = key.strip()
    if not key:
        raise OverrideError("a key (the concept or printed label) is required")
    if line_item not in chart.ids():
        raise OverrideError(f"unknown chart line: {line_item}")
    try:
        start, end = date.fromisoformat(from_period), date.fromisoformat(to_period)
    except ValueError as exc:
        raise OverrideError(f"--from and --to must be dates like 2019-01-01 ({exc})") from exc
    if start > end:
        raise OverrideError("from-period is after to-period")
    if not reason.strip():
        raise OverrideError("a justification is required")
    if sign not in (1, -1):
        raise OverrideError("sign must be 1 or -1")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    try:
        with store.transaction() as db:
            clash = db.execute(
                """SELECT id, from_period, to_period FROM override WHERE company_id = ? AND key = ?
                   AND removed_at IS NULL AND from_period <= ? AND to_period >= ? ORDER BY id""",
                (company_id, key, end.isoformat(), start.isoformat()),
            ).fetchone()
            if clash is not None:
                span = f"{clash['from_period']} to {clash['to_period']}"
                if (clash["from_period"], clash["to_period"]) == (start.isoformat(),
                                                                 end.isoformat()):
                    raise OverrideError(f"an active override with this company, key and periods "
                                        f"already exists: override {clash['id']}")
                raise OverrideError(f"overlaps override {clash['id']} ({span}): remove it first")
            cur = db.execute(
                """INSERT INTO override (company_id, key_kind, key, line_item, sign, from_period,
                       to_period, reason, semantic, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (company_id, key_kind_of(key), key, line_item, sign, start.isoformat(),
                 end.isoformat(), reason.strip(), int(semantic), stamp),
            )
    except sqlite3.IntegrityError as exc:
        if "UNIQUE" in str(exc):
            raise OverrideError("an active override with this company, key and periods already "
                                "exists") from exc
        raise OverrideError(f"unknown company {company_id!r} (or invalid override): {exc}") from exc
    assert cur.lastrowid is not None
    return get_override(store, cur.lastrowid)


def get_override(store: Store, override_id: int) -> Override:
    row = store.conn.execute("SELECT * FROM override WHERE id = ?", (override_id,)).fetchone()
    if row is None:
        raise OverrideError(f"no override with id {override_id}")
    return _override(row)


def remove_override(store: Store, override_id: int, *, now: datetime | None = None) -> Override:
    """Undo an override (for instance one the interrogation ruled unsupported)."""
    current = get_override(store, override_id)
    if not current.active:
        raise OverrideError(f"override {override_id} was already removed")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.transaction() as db:
        cur = db.execute("UPDATE override SET removed_at = ? WHERE id = ? AND removed_at IS NULL",
                         (stamp, override_id))
    if cur.rowcount != 1:
        raise OverrideError(f"override {override_id} was already removed")
    return get_override(store, override_id)


def overrides_for(store: Store, company_id: str, *, include_removed: bool = False
                  ) -> list[Override]:
    sql = "SELECT * FROM override WHERE company_id = ?"
    if not include_removed:
        sql += " AND removed_at IS NULL"
    rows = store.conn.execute(sql + " ORDER BY id", (company_id,)).fetchall()
    return [_override(r) for r in rows]


def _override(row: sqlite3.Row) -> Override:
    d = dict(row)
    d["from_period"] = date.fromisoformat(d["from_period"])
    d["to_period"] = date.fromisoformat(d["to_period"])
    d["semantic"] = bool(d["semantic"])
    return Override(**d)


def conflict_detail(selection: Selection, active: Iterable[Override]) -> dict[str, Any]:
    """The detail of a figure left in conflict. When the conflicting concepts include the key of
    active overrides (two overrides of different keys on one line), their ids are listed in
    ``override_ids`` so that ``override_effects`` can say they did change the figure."""
    detail: dict[str, Any] = {"alternatives": selection.alternatives}
    concepts = {a["concept"] for a in selection.alternatives}
    ids = sorted(o.id for o in active if o.key in concepts)
    if ids:
        detail["override_ids"] = ids
    return detail


def override_effects(overrides: Iterable[Override], facts: Iterable[Fact]) -> dict[int, dict[str, Any]]:
    """What each override did to the stored figures: how many carry it, or why none does.

    An override that changes nothing must say so (a typo in the concept, a range with no report,
    a printed-label key that only PDF figures use): "applied" is never claimed without a figure.
    A figure left in ``conflict:concepts`` by two colliding overrides lists both in
    ``detail.override_ids`` and counts for each: they did change it.
    """
    used: Counter[int] = Counter()
    for f in facts:
        if not f.detail:
            continue
        if "override_id" in f.detail:
            used[f.detail["override_id"]] += 1
        for oid in f.detail.get("override_ids", ()):  # figures in conflict between overrides
            used[oid] += 1
    out: dict[int, dict[str, Any]] = {}
    for o in overrides:
        figures = used.get(o.id, 0)
        if not o.active:
            out[o.id] = {"figures": 0, "effect": "removed",
                         "why": "undone: its figures revert to the mapped value, or to "
                                "missing:no_mapping if no mapped concept is reported"}
        elif o.key_kind == "label":
            out[o.id] = {"figures": 0, "effect": "inactive",
                         "why": "a printed-label key maps PDF figures (plan 6); it changes nothing "
                                "in XBRL figures"}
        elif figures:
            out[o.id] = {"figures": figures, "effect": "applied", "why": None}
        else:
            out[o.id] = {"figures": 0, "effect": "no_effect",
                         "why": "no figure uses it: the concept is not reported for this line, "
                                "unit and range of years (check its spelling and --from/--to), or "
                                "the company has not been fetched since"}
    return out
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_overrides.py tests/test_normalise.py tests/test_normalise_splits.py tests/test_interim.py -q
.venv/bin/ruff check .
```

Esperado: `142 passed` (118 de los tres ficheros nuevos más los 24 de `tests/test_overrides.py`) y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/overrides.py tests/test_overrides.py src/valor/normalise.py src/valor/interim.py tests/rawfacts.py tests/test_normalise.py tests/test_normalise_splits.py tests/test_interim.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: normaliser with restatement, split, override and interim handling"
```

**Adenda (revisión final): regla N.** `normalise.py` termina con `_newest_presentations` (ancla por estado: `total_assets`, `net_profit`, `cfo`; solo dentro de la ventana principal de cada informe, `PRESENTED_DATES`) y `_flag_withdrawn`, que aplican la decisión 25. Las pruebas de la re-revisión fijan además: un ancla en una nota para una fecha vieja no marca el año; otro candidato de la línea en el informe nuevo (aquí una `NetIncomeLoss` excluida por la puerta de minoritarios) sigue siendo la línea; una cifra de un informe más nuevo que la última presentación no se marca. El mutante «quitar las claves de las overrides activas de los conceptos de la línea» es **equivalente** (si el informe nuevo diera el concepto de la override, sería él la fuente de la cifra y no habría N), así que ese código se quitó y la prueba `test_an_overridden_extension_concept_the_newer_filing_still_gives_is_the_line` lo documenta. Las pruebas sintéticas de `tests/test_normalise.py` cubren: una línea que el 10-K nuevo del mismo año ya no da lleva N; una línea que sí da, no; un año cuyo informe más nuevo es el propio, no; un 10-K/A cuenta como presentación más nueva; un 10-K posterior que solo repite efectivo y patrimonio de apertura **no** marca el año viejo; sin ancla en ningún informe no se marca nada. Las celdas reales (Apple 2017 `goodwill` y `other_intangibles`, 2021-22 `acquisitions`; Coca-Cola 2017-18 `discontinued_ops`) están fijadas en `tests/test_golden_real.py`. La marca llega a `marks.py` (Task 17) y a la leyenda de `--table`.


### Task 15: Identidades contables

Siete identidades: balance, activo = pasivo + patrimonio (con una variante para quien no etiqueta minoritarios), patrimonio = atribuible + minoritarios, beneficio bruto, variación de caja y su arrastre entre años. Si falla una, **todas las cifras `official` de ese estado y año** pasan a `official_inconsistent` con la lista de identidades que fallaron, y el valor se conserva. Una identidad con un término ausente es `NOT_CHECKED` y se dice en `valor gaps`: nunca se da por buena. La tolerancia es una unidad del último dígito por término sumado (decisión 4). **Review Focus 2**: patrimonio negativo y pérdidas no son una inconsistencia. **Patrimonio temporal (decisión 22):** `temporary_equity` es un término opcional de las dos identidades del balance (sin etiquetar cuenta como 0), y si la identidad falla mientras esa línea se declara en varias partes (`detail.shadowed`), el resultado es `NOT_CHECKED` y no `FAIL` cuando alguna combinación de las otras partes cierra la diferencia: marcar inconsistente un balance por una parte que el modelo no recoge sería un falso positivo. Hay una prueba de un balance que solo cuadra con la mezzanine. "Varias partes" son solo las entradas de `shadowed` con `why = lower_rank` (otro concepto de la misma línea, de rango menor, en el mismo periodo, una vez por concepto y sin ceros): las de `older_filing`, `overridden` o `gate:...` son versiones, rivales de una override o valores que una condición dejó fuera, no partes. El resultado es `NOT_CHECKED` solo si alguna combinación de esas partes cierra la diferencia dentro de la tolerancia (máximo 12 valores; más, `NOT_CHECKED` con «too many parts to test»); si ninguna lo hace es un `FAIL`. Admiten partes solo las líneas que la identidad declara: `temporary_equity` (se **suma**, una unidad más de tolerancia por parte) en las dos identidades del balance, y `revenue` y `cost_of_sales` (otra **medida** que **sustituye**; el caso Walmart) en el beneficio bruto; en cualquier otra línea un valor ajeno nunca tapa un fallo. **Arrastre de caja:** el periodo anterior se empareja por fecha (el que termina el día anterior a aquel en que empieza la variación de caja, con 7 días de margen para los años de 52/53 semanas), no por etiqueta; si no hay ninguno (cambio de cierre fiscal) es `NOT_CHECKED`, nunca `FAIL`; y suma el efecto de cambio de divisa cuando el mapeo dice que la variación no lo incluye. Los años que ningún informe cubre (todas sus cifras `no_filing_for_year`) se saltan y se anotan una vez (`skipped_years`). Los hechos ya marcados `official_inconsistent` son entradas válidas: una segunda pasada da lo mismo. El mensaje de una entrada ausente nombra su año.

**Files:**
- Create: `src/valor/integrity.py`
- Test: `tests/test_integrity.py`

**Interfaces:**
- Consumes: `Fact`, `Status`, `NOT_TAGGED`, `NO_FILING_FOR_YEAR` (Task 6); `unit_of` (Task 6); `Chart`, `Mapping` (Task 9); `LOWER_RANK` (Task 11); las pruebas usan además `normalise` y `tests/rawfacts.py` (Task 14).
- Produces: `Identity` (con `skip_if_untagged`, `only_if_untagged`, `optional`, `additive_parts`, `alternative_parts`, `anchor`), `identities(mapping) -> list[Identity]`, `IdentityResult(identity, fiscal_year, outcome, detail)` con `as_dict()`, resultados `PASS`, `FAIL`, `NOT_CHECKED`, `SKIPPED` (identidad `SKIPPED_YEARS`: un año que ningún informe cubre se anota una vez, no una laguna por identidad); `check_integrity(facts, chart, mapping) -> (facts, results)`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_integrity.py`:

```python
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

from rawfacts import flow as raw_flow
from rawfacts import inst, run

from valor.chart import load_us_gaap
from valor.integrity import (
    FAIL,
    NOT_CHECKED,
    PASS,
    SKIPPED,
    SKIPPED_YEARS,
    IdentityResult,
    check_integrity,
)
from valor.model import NO_FILING_FOR_YEAR, Fact, Source, Status
from valor.select import LOWER_RANK, OLDER_FILING, OVERRIDDEN

CHART, MAPPING = load_us_gaap()


def fact(line, year, value, status=Status.OFFICIAL, start=None, end=None):
    kw = dict(value=Decimal(value), unit="USD") if status == Status.OFFICIAL else dict(
        reason="not_tagged")
    if CHART.line(line).kind == "flow":  # a flow covers a dated period: the year before's end + 1
        kw["period_start"] = start or f"{year - 1}-10-01"
    return Fact("sec:1", line, year, end or f"{year}-09-30", Source.SEC_XBRL, status, **kw)


def statement(year, **lines):
    return [fact(line, year, v) for line, v in lines.items()]


M = 1_000_000
BALANCED = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                     total_liabilities=300 * M, total_equity=200 * M, equity_attrib=190 * M,
                     minorities_bs=10 * M)


def outcome(results, identity, year=2021):
    [r] = [r for r in results if r.identity == identity and r.fiscal_year == year]
    return r.outcome


def untagged(line, year):
    return Fact("sec:1", line, year, f"{year}-09-30", Source.SEC_XBRL, Status.MISSING,
                reason="not_tagged")


def test_a_filer_without_minorities_is_checked_against_attributable_equity():
    ok = (statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                    total_liabilities=300 * M, equity_attrib=200 * M)
          + [untagged("total_equity", 2021), untagged("minorities_bs", 2021)])
    _, results = check_integrity(ok, CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity_no_minorities") == PASS
    ids = {r.identity for r in results if r.fiscal_year == 2021}
    assert "bs_liabilities_equity" not in ids and "bs_equity_split" not in ids  # n/a, no noise
    bad = (statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                     total_liabilities=300 * M, equity_attrib=150 * M)
           + [untagged("total_equity", 2021), untagged("minorities_bs", 2021)])
    marked, results = check_integrity(bad, CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity_no_minorities") == FAIL
    assert all(f.status == Status.OFFICIAL_INCONSISTENT for f in marked if f.value is not None)


def test_a_balanced_balance_sheet_passes_every_identity_it_can_run():
    facts, results = check_integrity(BALANCED, CHART, MAPPING)
    assert all(f.status == Status.OFFICIAL for f in facts)
    assert [outcome(results, i) for i in
            ("bs_balance", "bs_liabilities_equity", "bs_equity_split")] == [PASS] * 3


def test_a_balance_sheet_that_does_not_balance_is_official_inconsistent_with_the_identity():
    bad = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                    total_liabilities=300 * M, total_equity=150 * M)
    facts, results = check_integrity(bad + statement(2021, revenue=10 * M), CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity") == FAIL
    bs = [f for f in facts if f.line_item.startswith(("total_",))]
    assert {f.status for f in bs} == {Status.OFFICIAL_INCONSISTENT}
    assert bs[0].value is not None  # values are kept
    assert bs[0].detail["failed_identities"] == ["bs_liabilities_equity"]
    revenue = next(f for f in facts if f.line_item == "revenue")
    assert revenue.status == Status.OFFICIAL  # another statement is untouched


def test_rounding_of_one_reported_unit_per_line_is_tolerated():
    facts = statement(2021, gross_profit=100 * M, revenue=300 * M, cost_of_sales=200 * M + M)
    _, results = check_integrity(facts, CHART, MAPPING)
    assert outcome(results, "is_gross_profit") == PASS  # off by 1M, tolerance 3M
    far = statement(2021, gross_profit=100 * M, revenue=300 * M, cost_of_sales=210 * M)
    assert outcome(check_integrity(far, CHART, MAPPING)[1], "is_gross_profit") == FAIL


def test_a_missing_input_is_not_checked_and_never_passes():
    facts = statement(2021, total_assets=500 * M) + [
        fact("total_liabilities_and_equity", 2021, 0, Status.MISSING)]
    _, results = check_integrity(facts, CHART, MAPPING)
    [r] = [r for r in results if r.identity == "bs_balance"]
    assert r.outcome == NOT_CHECKED and "total_liabilities_and_equity" in r.detail


def test_a_conflicted_input_is_not_checked():
    facts = statement(2021, total_assets=500 * M) + [
        Fact("sec:1", "total_liabilities_and_equity", 2021, "2021-09-30", Source.SEC_XBRL,
             Status.CONFLICT, reason="conflict:concepts")]
    assert outcome(check_integrity(facts, CHART, MAPPING)[1], "bs_balance") == NOT_CHECKED


def test_cash_flow_net_change_includes_fx_as_the_mapping_says():
    cf = statement(2021, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M,
                   fx_effect=1 * M)
    assert outcome(check_integrity(cf, CHART, MAPPING)[1], "cf_net_change") == PASS
    off = statement(2021, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M,
                    fx_effect=-9 * M)
    assert outcome(check_integrity(off, CHART, MAPPING)[1], "cf_net_change") == FAIL


def test_a_filer_with_no_fx_line_is_checked_without_it():
    """Apple has no effect-of-exchange-rates line: its absence is a zero, not an unchecked year."""
    cf = statement(2021, net_change_cash=13 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M) + [
        untagged("fx_effect", 2021)]
    assert outcome(check_integrity(cf, CHART, MAPPING)[1], "cf_net_change") == PASS
    # but a zero that was only ASSUMED can make the identity pass, never fail it: an effect the
    # filer tagged under a name nobody recognised would be accused of an inconsistency
    off = statement(2021, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M) + [
        untagged("fx_effect", 2021)]
    facts, results = check_integrity(off, CHART, MAPPING)
    [r] = [r for r in results if r.identity == "cf_net_change"]
    assert r.outcome == NOT_CHECKED and "assumed zero" in r.detail
    assert all(f.status == Status.OFFICIAL for f in facts if f.value is not None)


def test_an_exchange_rate_effect_tagged_but_not_mapped_is_not_checked_never_a_failure():
    """The net change is off by the FX effect the filer tagged under a concept nobody maps: that
    is not an inconsistency of the statement, and nothing may be marked official_inconsistent."""
    fx = Fact("sec:1", "fx_effect", 2021, "2021-09-30", Source.SEC_XBRL, Status.MISSING,
              reason="not_tagged", period_start="2020-10-01",
              detail={"unmapped_fx_concepts": ["acme:EffectOfExchangeRateOnCashHeld"]})
    cf = statement(2021, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M) + [fx]
    facts, results = check_integrity(cf, CHART, MAPPING)
    [r] = [r for r in results if r.identity == "cf_net_change"]
    assert r.outcome == NOT_CHECKED and "acme:EffectOfExchangeRateOnCashHeld" in r.detail
    assert all(f.status == Status.OFFICIAL for f in facts if f.value is not None)


def test_cash_roll_uses_the_previous_year_and_is_not_checked_for_the_first_year():
    facts = (statement(2020, cash_cf=100 * M)
             + statement(2021, cash_cf=114 * M, net_change_cash=14 * M))
    _, results = check_integrity(facts, CHART, MAPPING)
    assert outcome(results, "cf_cash_roll", 2021) == PASS
    assert outcome(results, "cf_cash_roll", 2020) == NOT_CHECKED
    broken = (statement(2020, cash_cf=100 * M)
              + statement(2021, cash_cf=130 * M, net_change_cash=14 * M))
    marked, results = check_integrity(broken, CHART, MAPPING)
    assert outcome(results, "cf_cash_roll", 2021) == FAIL
    assert {f.status for f in marked if f.fiscal_year == 2021} == {Status.OFFICIAL_INCONSISTENT}
    assert {f.status for f in marked if f.fiscal_year == 2020} == {Status.OFFICIAL}


def test_a_loss_making_company_with_negative_equity_is_not_flagged_inconsistent():
    # liabilities exceed assets: equity is legitimately negative (buy-backs, accumulated losses)
    deficit = statement(2021, total_assets=300 * M, total_liabilities_and_equity=300 * M,
                        total_liabilities=380 * M, total_equity=-80 * M, equity_attrib=-80 * M,
                        net_profit_attrib=-25 * M)
    deficit += [untagged("minorities_bs", 2021)]
    facts, results = check_integrity(deficit, CHART, MAPPING)
    assert all(f.status == Status.OFFICIAL for f in facts if f.value is not None)
    assert not [r for r in results if r.outcome == FAIL]


# ---- mezzanine equity ----------------------------------------------------------------------

MEZZANINE = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                      total_liabilities=300 * M, total_equity=150 * M, equity_attrib=140 * M,
                      minorities_bs=10 * M)


def test_a_sheet_that_balances_only_with_temporary_equity_passes_with_it_and_fails_without():
    with_te = MEZZANINE + statement(2021, temporary_equity=50 * M)
    facts, results = check_integrity(with_te, CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity") == PASS
    assert all(f.status == Status.OFFICIAL for f in facts)
    # the same sheet with the mezzanine line not reported: 300 + 150 != 500
    _, results = check_integrity(MEZZANINE + [untagged("temporary_equity", 2021)], CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity") == FAIL


def test_a_filer_without_mezzanine_equity_is_checked_as_before():
    _, results = check_integrity(BALANCED + [untagged("temporary_equity", 2021)], CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity") == PASS


def test_the_no_minorities_identity_also_counts_temporary_equity():
    sheet = (statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                       total_liabilities=300 * M, equity_attrib=150 * M, temporary_equity=50 * M)
             + [untagged("total_equity", 2021), untagged("minorities_bs", 2021)])
    _, results = check_integrity(sheet, CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity_no_minorities") == PASS


def test_a_mezzanine_reported_in_several_parts_never_fails_the_sheet_it_cannot_model():
    # Only one part is modelled; a sheet that does not balance may be missing the other parts.
    te = Fact("sec:1", "temporary_equity", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
              value=Decimal(30 * M), unit="USD",
              detail={"shadowed": [{"concept": "us-gaap:RedeemableNoncontrollingInterest"
                                    "EquityCarryingAmount", "value": "20000000",
                                    "document": "A", "why": LOWER_RANK}]})
    facts, results = check_integrity(MEZZANINE + [te], CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity") == NOT_CHECKED
    assert all(f.status == Status.OFFICIAL for f in facts)  # not marked inconsistent


def _mezzanine_with(*whys):
    shadowed = [{"concept": f"us-gaap:Part{i}", "value": "20000000", "document": "A", "why": why}
                for i, why in enumerate(whys)]
    return Fact("sec:1", "temporary_equity", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                value=Decimal(30 * M), unit="USD", detail={"shadowed": shadowed})


def test_shadowed_values_that_are_not_other_parts_do_not_hide_a_real_failure():
    # An older filing's concept, an override's rival or a gate trace is a different version or
    # measure of the same line, not a second part of the mezzanine: the sheet really is off.
    for why in (OLDER_FILING, OVERRIDDEN, "gate:us-gaap:SomeConcept"):
        facts, results = check_integrity(MEZZANINE + [_mezzanine_with(why)], CHART, MAPPING)
        assert outcome(results, "bs_liabilities_equity") == FAIL, why
        assert any(f.status == Status.OFFICIAL_INCONSISTENT for f in facts), why


def test_one_lower_ranked_part_among_other_traces_still_makes_the_check_impossible():
    te = _mezzanine_with(OLDER_FILING, LOWER_RANK, OVERRIDDEN)
    _, results = check_integrity(MEZZANINE + [te], CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity") == NOT_CHECKED


# ---- fix round 1 ---------------------------------------------------------------------------


def sheet_with_total(total, year=2021):
    return statement(year, total_assets=500 * M, total_liabilities_and_equity=total,
                     total_liabilities=300 * M, total_equity=total - 300 * M)


def test_the_tolerance_is_one_unit_per_term_and_applies_in_both_directions():
    # bs_balance sums two terms of unit 1M each: 2M passes (the limit itself), 2M + 1 does not.
    def balance(liabilities_and_equity):
        facts = statement(2021, total_assets=500 * M,
                          total_liabilities_and_equity=liabilities_and_equity)
        return outcome(check_integrity(facts, CHART, MAPPING)[1], "bs_balance")

    assert balance(501 * M) == PASS
    assert balance(502 * M) == PASS  # exactly the tolerance
    assert balance(502 * M + 1) == FAIL
    assert balance(498 * M) == PASS and balance(498 * M - 1) == FAIL  # a negative difference
    assert balance(520 * M) == FAIL and balance(480 * M) == FAIL


def _ids(results, year=2021):
    return {r.identity for r in results if r.fiscal_year == year}


def test_the_balance_variant_follows_what_the_filer_tags_for_equity():
    base = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                     total_liabilities=300 * M, equity_attrib=200 * M)
    tagged_total = statement(2021, total_equity=200 * M)
    tagged_minorities = statement(2021, minorities_bs=0)
    # total equity tagged, no minorities: the full identity runs, the split does not apply
    ids = _ids(check_integrity(
        base + tagged_total + [untagged("minorities_bs", 2021)], CHART, MAPPING)[1])
    assert {"bs_liabilities_equity"} <= ids and not (
        ids & {"bs_equity_split", "bs_liabilities_equity_no_minorities"})
    # minorities tagged, total equity not: not the no-minorities variant; both gaps are reported
    results = check_integrity(
        base + tagged_minorities + [untagged("total_equity", 2021)], CHART, MAPPING)[1]
    assert outcome(results, "bs_liabilities_equity") == NOT_CHECKED
    assert outcome(results, "bs_equity_split") == NOT_CHECKED
    assert "bs_liabilities_equity_no_minorities" not in _ids(results)
    # total equity MISSING for another reason is not "no minorities": never swapped for the
    # variant that does not need it
    broken = [Fact("sec:1", "total_equity", 2021, "2021-09-30", Source.SEC_XBRL, Status.MISSING,
                   reason="no_mapping")]
    results = check_integrity(base + broken + [untagged("minorities_bs", 2021)], CHART,
                              MAPPING)[1]
    assert outcome(results, "bs_liabilities_equity") == NOT_CHECKED
    assert "bs_liabilities_equity_no_minorities" not in _ids(results)


def test_only_official_figures_feed_an_identity():
    single = Fact("sec:1", "total_assets", 2021, "2021-09-30", Source.PDF, Status.PDF_SINGLE,
                  value=Decimal(500 * M), unit="USD")
    facts = [single] + statement(2021, total_liabilities_and_equity=500 * M)
    assert outcome(check_integrity(facts, CHART, MAPPING)[1], "bs_balance") == NOT_CHECKED


def test_every_failing_identity_of_a_statement_is_listed_and_the_rest_is_preserved():
    facts = statement(2021, total_assets=500 * M, total_liabilities_and_equity=480 * M,
                      total_liabilities=300 * M, total_equity=150 * M)
    facts[0] = replace(facts[0], detail={"history": [{"value": "1"}]})
    conflict = Fact("sec:1", "equity_attrib", 2021, "2021-09-30", Source.SEC_XBRL,
                    Status.CONFLICT, reason="conflict:concepts")
    marked, _ = check_integrity(facts + [conflict], CHART, MAPPING)
    assets = next(f for f in marked if f.line_item == "total_assets")
    assert assets.detail["failed_identities"] == ["bs_balance", "bs_liabilities_equity"]
    assert assets.detail["history"] == [{"value": "1"}]  # provenance survives the marking
    assert next(f for f in marked if f.line_item == "equity_attrib").status == Status.CONFLICT


def test_each_identity_marks_the_figures_of_its_own_statement():
    gross = statement(2021, gross_profit=100 * M, revenue=300 * M, cost_of_sales=210 * M)
    cash = statement(2021, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M,
                     fx_effect=-9 * M)
    balance = statement(2021, total_assets=500 * M)
    marked, _ = check_integrity(gross + cash + balance, CHART, MAPPING)
    status = {f.line_item: f.status for f in marked}
    bad = Status.OFFICIAL_INCONSISTENT
    assert status["revenue"] == bad and status["gross_profit"] == bad
    assert status["cfo"] == bad and status["net_change_cash"] == bad
    assert status["total_assets"] == Status.OFFICIAL


def test_checking_twice_gives_the_same_result():
    bad = statement(2021, total_assets=500 * M, total_liabilities_and_equity=480 * M)
    marked, results = check_integrity(bad, CHART, MAPPING)
    again, results2 = check_integrity(marked, CHART, MAPPING)
    assert results2 == results and again == marked
    assert outcome(results2, "bs_balance") == FAIL


def test_results_are_serialisable_sorted_and_name_the_year_of_what_is_missing():
    r = IdentityResult("bs_balance", 2021, FAIL, "off by 5")
    assert r.as_dict() == {"identity": "bs_balance", "fiscal_year": 2021, "outcome": FAIL,
                           "detail": "off by 5"}
    facts = (statement(2022, total_assets=500 * M) + statement(2020, total_assets=500 * M)
             + [untagged("total_liabilities_and_equity", 2020),
                untagged("total_liabilities_and_equity", 2022)])
    results = [x for x in check_integrity(facts, CHART, MAPPING)[1] if x.identity == "bs_balance"]
    assert [x.fiscal_year for x in results] == [2020, 2022]
    assert results[0].detail == "missing input: total_liabilities_and_equity (2020)"
    mixed = statement(2021, total_assets=500 * M) + [untagged("total_liabilities_and_equity", 2021)]
    mixed += [untagged("total_equity", 2021), untagged("minorities_bs", 2021)]
    [x] = [x for x in check_integrity(mixed, CHART, MAPPING)[1]
           if x.identity == "bs_liabilities_equity_no_minorities"]
    assert x.detail == ("missing input: equity_attrib (2021), total_liabilities (2021), "
                        "total_liabilities_and_equity (2021)")


def test_a_cash_roll_missing_the_previous_year_says_which_year():
    facts = statement(2021, cash_cf=114 * M, net_change_cash=14 * M)
    [r] = [r for r in check_integrity(facts, CHART, MAPPING)[1] if r.identity == "cf_cash_roll"]
    assert r.outcome == NOT_CHECKED and r.detail == "missing input: cash_cf (2020)"


# ---- the cash flow identities honour the mapping's FX convention ----------------------------


def test_the_cash_roll_adds_the_fx_effect_when_the_net_change_excludes_it():
    no_fx = replace(MAPPING, options={})  # net change = CFO + CFI + CFF only
    facts = (statement(2020, cash_cf=100 * M)
             + statement(2021, cash_cf=118 * M, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M,
                         cff=-6 * M, fx_effect=4 * M))
    results = check_integrity(facts, CHART, no_fx)[1]
    assert outcome(results, "cf_cash_roll") == PASS and outcome(results, "cf_net_change") == PASS
    # with the convention of the real mapping the same figures do not describe the same cash
    assert outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll") == FAIL


# ---- the carry-over pairs periods by date ---------------------------------------------------


def test_a_fiscal_year_change_is_not_checked_rather_than_failed():
    facts = (statement(2020, cash_cf=100 * M)
             + [fact("cash_cf", 2021, 150 * M, end="2021-12-31"),
                fact("net_change_cash", 2021, 50 * M, start="2021-01-01", end="2021-12-31")])
    marked, results = check_integrity(facts, CHART, MAPPING)
    [r] = [r for r in results if r.identity == "cf_cash_roll" and r.fiscal_year == 2021]
    assert r.outcome == NOT_CHECKED and "fiscal-year change" in r.detail
    assert all(f.status == Status.OFFICIAL for f in marked)


def test_the_previous_period_is_the_one_ending_the_day_before_this_one_starts():
    def roll(prior_end):
        facts = [fact("cash_cf", 2020, 100 * M, end=prior_end),
                 fact("cash_cf", 2021, 114 * M),
                 fact("net_change_cash", 2021, 14 * M, start="2020-10-01")]
        return outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll")

    day_before = date(2020, 9, 30)
    assert roll(day_before.isoformat()) == PASS
    assert roll((day_before - timedelta(days=7)).isoformat()) == PASS  # 52/53-week years
    assert roll((day_before + timedelta(days=7)).isoformat()) == PASS
    assert roll((day_before - timedelta(days=8)).isoformat()) == NOT_CHECKED
    assert roll((day_before + timedelta(days=8)).isoformat()) == NOT_CHECKED


def test_the_previous_period_is_found_even_when_the_year_labels_skip():
    facts = [fact("cash_cf", 2019, 100 * M, end="2020-09-30"),
             fact("cash_cf", 2021, 114 * M), fact("net_change_cash", 2021, 14 * M)]
    assert outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll") == PASS


def test_a_net_change_without_dates_cannot_be_paired():
    undated = Fact("sec:1", "net_change_cash", 2021, "2021-09-30", Source.SEC_XBRL,
                   Status.OFFICIAL, value=Decimal(14 * M), unit="USD")
    facts = statement(2020, cash_cf=100 * M) + [undated] + statement(2021, cash_cf=114 * M)
    assert outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll") == NOT_CHECKED


# ---- years no filing reports ---------------------------------------------------------------


def no_filing(line, year):
    return Fact("sec:1", line, year, f"{year}-09-30", Source.SEC_XBRL, Status.MISSING,
                reason=NO_FILING_FOR_YEAR)


def test_a_year_no_filing_reports_is_skipped_once_instead_of_one_gap_per_identity():
    facts = BALANCED + [no_filing(line, 2019) for line in
                        ("total_assets", "total_liabilities", "total_equity", "revenue")]
    _, results = check_integrity(facts, CHART, MAPPING)
    [skipped] = [r for r in results if r.fiscal_year == 2019]
    assert (skipped.identity, skipped.outcome) == (SKIPPED_YEARS, SKIPPED)
    assert "2019" in skipped.detail
    assert not [r for r in results if r.outcome == NOT_CHECKED and r.fiscal_year == 2019]


def test_a_comparative_year_with_some_figures_is_checked_as_usual():
    facts = BALANCED + statement(2020, total_assets=500 * M) + [
        no_filing("total_liabilities_and_equity", 2020)]
    _, results = check_integrity(facts, CHART, MAPPING)
    assert outcome(results, "bs_balance", 2020) == NOT_CHECKED
    assert not [r for r in results if r.identity == SKIPPED_YEARS]


# ---- other reported values of a line: parts and alternative measures ------------------------


def shadow(concept, value, why=LOWER_RANK):
    return {"concept": concept, "value": str(value), "document": "A", "why": why}


def mezzanine(value, *shadowed):
    return Fact("sec:1", "temporary_equity", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                value=Decimal(value), unit="USD", detail={"shadowed": list(shadowed)})


def balance_outcome(extra, liabilities=300):
    # assets 500 = liabilities + 150 equity + mezzanine; the mezzanine modelled is `extra`
    sheet = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                      total_liabilities=liabilities * M, total_equity=150 * M)
    return outcome(check_integrity(sheet + [extra], CHART, MAPPING)[1], "bs_liabilities_equity")


def test_not_checked_only_when_some_other_part_would_close_the_gap():
    # gap of 20M: the modelled part is 30M of 50M
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 20 * M))) == NOT_CHECKED
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 12 * M),
                                     shadow("us-gaap:B", 8 * M))) == NOT_CHECKED  # a sum of two
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 12 * M),
                                     shadow("us-gaap:B", 3 * M))) == FAIL  # 15M of 20M
    # a total chosen plus its components, the sheet off for another reason: the parts overshoot
    assert balance_outcome(mezzanine(50 * M, shadow("us-gaap:A", 30 * M),
                                     shadow("us-gaap:B", 20 * M)), liabilities=310) == FAIL
    # a part that is zero explains nothing
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 0))) == FAIL


def test_the_parts_are_counted_once_per_concept():
    twice = [shadow("us-gaap:A", 10 * M), shadow("us-gaap:A", 10 * M)]  # two documents, one part
    assert balance_outcome(mezzanine(30 * M, *twice)) == FAIL  # 10 + 10 would close 20


def test_too_many_parts_to_test_is_not_checked_and_at_the_cap_it_is_still_tested():
    def parts(n):
        return [shadow(f"us-gaap:P{i}", (i + 1) * 100 * M) for i in range(n)]

    assert balance_outcome(mezzanine(30 * M, *parts(12))) == FAIL
    facts = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                      total_liabilities=300 * M, total_equity=150 * M)
    results = check_integrity(facts + [mezzanine(30 * M, *parts(13))], CHART, MAPPING)[1]
    [r] = [r for r in results if r.identity == "bs_liabilities_equity"]
    assert r.outcome == NOT_CHECKED and "too many parts to test" in r.detail


def test_other_values_of_a_line_that_takes_no_parts_never_hide_a_failure():
    sheet = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                      total_equity=150 * M)
    liabilities = Fact("sec:1", "total_liabilities", 2021, "2021-09-30", Source.SEC_XBRL,
                       Status.OFFICIAL, value=Decimal(310 * M), unit="USD",
                       detail={"shadowed": [shadow("us-gaap:X", 350 * M)]})  # would close it
    results = check_integrity(sheet + [liabilities], CHART, MAPPING)[1]
    assert outcome(results, "bs_liabilities_equity") == FAIL


def test_gross_profit_on_another_revenue_measure_is_not_checked_when_that_closes_it():
    # gross profit 300 is revenue 1000 - cost 700; the figure kept as revenue is the 950 measure
    def gross(*shadowed):
        revenue = Fact("sec:1", "revenue", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                       period_start="2020-10-01", value=Decimal(950 * M), unit="USD",
                       detail={"shadowed": list(shadowed)})
        rest = statement(2021, gross_profit=300 * M, cost_of_sales=700 * M)
        return outcome(check_integrity([revenue] + rest, CHART, MAPPING)[1], "is_gross_profit")

    assert gross(shadow("us-gaap:Revenues", 1000 * M)) == NOT_CHECKED
    assert gross() == FAIL
    assert gross(shadow("us-gaap:Revenues", 1000 * M, OLDER_FILING)) == FAIL
    assert gross(shadow("us-gaap:Revenues", 900 * M)) == FAIL  # does not close it


# ---- end to end with the real normaliser ------------------------------------------------------

TOTAL = "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests"
PARENT = "TemporaryEquityCarryingAmountAttributableToParent"
REDEEMABLE = "RedeemableNoncontrollingInterestEquityCarryingAmount"


def normalised_sheet(extra, liabilities=300):
    raw = [inst("Assets", 2021, 500 * M), inst("Liabilities", 2021, liabilities * M),
           inst("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
                2021, 150 * M),
           inst("StockholdersEquity", 2021, 140 * M), inst("MinorityInterest", 2021, 10 * M),
           inst("LiabilitiesAndStockholdersEquity", 2021, 500 * M),
           raw_flow("Revenues", 2021, 100 * M)]
    raw += [inst(concept, 2021, value * M) for concept, value in extra.items()]
    facts, results = check_integrity(run(raw).facts, CHART, MAPPING)
    return outcome(results, "bs_liabilities_equity"), facts


def test_a_mezzanine_in_two_parts_is_not_checked_with_the_names_the_normaliser_writes():
    result, facts = normalised_sheet({PARENT: 30, REDEEMABLE: 20})  # balances only with both
    assert result == NOT_CHECKED
    assert all(f.status != Status.OFFICIAL_INCONSISTENT for f in facts)


def test_a_sheet_that_is_off_for_another_reason_still_fails_with_the_real_normaliser():
    result, facts = normalised_sheet({TOTAL: 50, PARENT: 30, REDEEMABLE: 20}, liabilities=310)
    assert result == FAIL
    assert any(f.status == Status.OFFICIAL_INCONSISTENT for f in facts)


def test_a_zero_alternative_measure_is_not_an_explanation():
    cost = Fact("sec:1", "cost_of_sales", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                period_start="2020-10-01", value=Decimal(700 * M), unit="USD",
                detail={"shadowed": [shadow("us-gaap:CostOfGoodsSold", 0)]})
    rest = statement(2021, gross_profit=950 * M, revenue=950 * M)
    assert outcome(check_integrity([cost] + rest, CHART, MAPPING)[1], "is_gross_profit") == FAIL


def test_the_nearest_previous_period_is_the_one_used():
    facts = [fact("cash_cf", 2020, 100 * M), fact("cash_cf", 2019, 999 * M, end="2020-09-26"),
             fact("cash_cf", 2021, 114 * M), fact("net_change_cash", 2021, 14 * M)]
    assert outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll") == PASS


# ---- fix round 2 ---------------------------------------------------------------------------


def test_another_value_of_a_line_that_takes_no_parts_does_not_close_a_gap_it_equals():
    sheet = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                      total_equity=150 * M)
    liabilities = Fact("sec:1", "total_liabilities", 2021, "2021-09-30", Source.SEC_XBRL,
                       Status.OFFICIAL, value=Decimal(310 * M), unit="USD",
                       detail={"shadowed": [shadow("us-gaap:X", 40 * M)]})  # the gap is 40M
    results = check_integrity(sheet + [liabilities], CHART, MAPPING)[1]
    assert outcome(results, "bs_liabilities_equity") == FAIL


def test_twelve_other_values_are_tested_and_a_proper_subset_or_a_near_sum_closes_the_gap():
    twelve = [shadow(f"us-gaap:P{i}", (i + 2) * 100 * M) for i in range(11)]
    assert balance_outcome(mezzanine(30 * M, *twelve, shadow("us-gaap:Z", 20 * M))) == NOT_CHECKED
    # a proper subset closes it (the full set, 120M, does not)
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 20 * M),
                                     shadow("us-gaap:B", 100 * M))) == NOT_CHECKED
    # within the rounding tolerance, not only exactly (gap 20M, part 22M)
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 22 * M))) == NOT_CHECKED
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 40 * M))) == FAIL


def test_a_part_adds_its_own_rounding_unit_to_the_tolerance():
    # gap 124M against a part of 120M (unit 1M): 4M is over the 3.1M of the sheet itself and
    # under the 4.1M with the part's unit
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 120 * M)),
                           liabilities=196) == NOT_CHECKED
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 120 * M)),
                           liabilities=195) == FAIL


def test_another_measure_never_lowers_the_tolerance():
    # revenue 950M replaced by 1000.5M (a finer unit): the residual 2.5M is within the 3M of the
    # figures kept, though over 3M - 0.9M
    revenue = Fact("sec:1", "revenue", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                   period_start="2020-10-01", value=Decimal(950 * M), unit="USD",
                   detail={"shadowed": [shadow("us-gaap:Revenues", Decimal("1000500000"))]})
    rest = statement(2021, gross_profit=303 * M, cost_of_sales=700 * M)
    assert outcome(check_integrity([revenue] + rest, CHART, MAPPING)[1],
                   "is_gross_profit") == NOT_CHECKED


def test_the_previous_period_does_not_depend_on_the_order_of_the_facts():
    near, far = fact("cash_cf", 2020, 100 * M), fact("cash_cf", 2019, 999 * M, end="2020-09-26")
    rest = [fact("cash_cf", 2021, 114 * M), fact("net_change_cash", 2021, 14 * M)]
    for facts in ([near, far, *rest], [far, near, *rest]):
        assert outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll") == PASS
    # two at the same distance: the earlier period end wins, in either order
    early, late = (fact("cash_cf", 2019, 100 * M, end="2020-09-27"),
                   fact("cash_cf", 2018, 200 * M, end="2020-10-03"))
    for facts in ([early, late, *rest], [late, early, *rest]):
        assert outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll") == PASS


def test_a_year_of_untagged_figures_is_checked_not_skipped_as_if_no_filing_reported_it():
    facts = BALANCED + [untagged(line, 2019) for line in ("total_assets", "total_liabilities")]
    _, results = check_integrity(facts, CHART, MAPPING)
    assert outcome(results, "bs_balance", 2019) == NOT_CHECKED
    assert not [r for r in results if r.identity == SKIPPED_YEARS]


def test_too_many_parts_names_only_the_lines_that_overflowed():
    def message():
        revenue = Fact("sec:1", "revenue", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                       period_start="2020-10-01", value=Decimal(950 * M), unit="USD",
                       detail={"shadowed": [shadow(f"us-gaap:R{i}", (i + 2) * 1000 * M)
                                            for i in range(13)]})
        rest = statement(2021, gross_profit=303 * M, cost_of_sales=700 * M)
        return next(r for r in check_integrity([revenue] + rest, CHART, MAPPING)[1]
                    if r.identity == "is_gross_profit")

    r = message()
    assert r.outcome == NOT_CHECKED and "too many parts to test" in r.detail
    assert "revenue" in r.detail and "cost_of_sales" not in r.detail


def test_rechecking_corrected_inputs_drops_the_mark_a_previous_run_left():
    bad = statement(2021, total_assets=500 * M, total_liabilities_and_equity=480 * M)
    marked, _ = check_integrity(bad, CHART, MAPPING)
    assert {f.status for f in marked} == {Status.OFFICIAL_INCONSISTENT}
    fixed = [replace(f, value=Decimal(480 * M)) if f.line_item == "total_assets" else f
             for f in marked]  # the inputs are corrected; the statuses are still the old marks
    again, results = check_integrity(fixed, CHART, MAPPING)
    assert outcome(results, "bs_balance") == PASS
    assert {f.status for f in again} == {Status.OFFICIAL}
    assert all("failed_identities" not in f.detail for f in again)
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_integrity.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.integrity'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/integrity.py`:

```python
"""Accounting identities run on every statement of every year.

The same identities are reused for PDF figures later. A year that fails keeps its values
(status ``official_inconsistent``) and the failing identity is listed; an identity with a
missing input is ``not_checked``, never assumed to pass.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from itertools import combinations, product
from typing import Any

from valor.chart import Chart, Mapping
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Fact, Status
from valor.numbers import unit_of
from valor.select import LOWER_RANK

PASS, FAIL, NOT_CHECKED = "pass", "fail", "not_checked"
# A year no filing reports at all (every figure ``no_filing_for_year``) is not a gap per identity:
# it is recorded once, as a result of this pseudo identity with this outcome.
SKIPPED, SKIPPED_YEARS = "skipped", "skipped_years"
# Other reported values of a line are tested as parts only up to this many (2**12 subsets).
MAX_PARTS = 12
# 52/53-week years end a few days off the calendar: a period "starts the day after" the previous
# one ended within this margin. A longer gap (a change of fiscal year) cannot be paired.
CARRY_MARGIN = timedelta(days=7)


@dataclass(frozen=True)
class Identity:
    id: str
    statement: str  # the statement whose figures are marked when it fails
    description: str
    terms: tuple[tuple[int, str, int], ...]  # (sign, chart line, year offset); sums to zero
    # A filer with no minorities does not tag a total-equity line: tagged-nothing is not missing
    # data, so these two switches pick the variant of the identity that fits the filer.
    skip_if_untagged: tuple[str, ...] = ()  # not applicable when ALL these lines are untagged
    only_if_untagged: tuple[str, ...] = ()  # applicable only when ALL these lines are untagged
    # Lines that most filers do not have (temporary equity): untagged counts as zero, not as a
    # missing input.
    optional: tuple[str, ...] = ()
    # Optional lines whose absence is ASSUMED to be zero on weak evidence (no concept of that kind
    # was recognised): the identity may pass on that assumption but can never fail on it.
    assumed_zero: tuple[str, ...] = ()
    # Lines the filer may report in more parts than the model keeps (``additive_parts``: the
    # mezzanine, of which only the first part is modelled) or on another measure
    # (``alternative_parts``: revenue and cost, where a lower-ranked concept is a different
    # measure the other figures of the identity may be built on). If the identity fails but some
    # combination of their ``lower_rank`` values closes the gap, the sheet may well balance: it is
    # not_checked. Every other line takes no parts: another value reported for it cannot excuse
    # a failure.
    additive_parts: tuple[str, ...] = ()
    alternative_parts: tuple[str, ...] = ()
    # Carry-over identities (offset -1 terms) pair the previous period by DATE with this line's
    # start: the figure of the previous period ends the day before the anchor's period starts.
    anchor: str = ""


@dataclass(frozen=True)
class IdentityResult:
    identity: str
    fiscal_year: int
    outcome: str
    detail: str

    def as_dict(self) -> dict[str, Any]:
        return {"identity": self.identity, "fiscal_year": self.fiscal_year,
                "outcome": self.outcome, "detail": self.detail}


def identities(mapping: Mapping) -> list[Identity]:
    cash_flow = [(1, "cfo", 0), (1, "cfi", 0), (1, "cff", 0)]
    roll = [(1, "cash_cf", 0), (-1, "cash_cf", -1), (-1, "net_change_cash", 0)]
    if mapping.options.get("net_change_cash_includes_fx"):
        cash_flow.append((1, "fx_effect", 0))
    else:  # the net change leaves the FX effect out: opening + net change + FX = closing
        roll.append((-1, "fx_effect", 0))
    return [
        Identity("bs_balance", "bs", "total assets = total liabilities and equity",
                 ((1, "total_assets", 0), (-1, "total_liabilities_and_equity", 0))),
        Identity("bs_liabilities_equity", "bs",
                 "total liabilities and equity = total liabilities + temporary equity + total equity",
                 ((1, "total_liabilities_and_equity", 0), (-1, "total_liabilities", 0),
                  (-1, "temporary_equity", 0), (-1, "total_equity", 0)),
                 skip_if_untagged=("total_equity", "minorities_bs"),
                 optional=("temporary_equity",), additive_parts=("temporary_equity",)),
        Identity("bs_liabilities_equity_no_minorities", "bs",
                 "total liabilities and equity = total liabilities + temporary equity + "
                 "attributable equity (no minorities tagged)",
                 ((1, "total_liabilities_and_equity", 0), (-1, "total_liabilities", 0),
                  (-1, "temporary_equity", 0), (-1, "equity_attrib", 0)),
                 only_if_untagged=("total_equity", "minorities_bs"),
                 optional=("temporary_equity",), additive_parts=("temporary_equity",)),
        Identity("bs_equity_split", "bs", "total equity = attributable equity + minorities",
                 ((1, "total_equity", 0), (-1, "equity_attrib", 0), (-1, "minorities_bs", 0)),
                 skip_if_untagged=("minorities_bs",)),
        Identity("is_gross_profit", "is", "gross profit = revenue - cost of sales",
                 ((1, "gross_profit", 0), (-1, "revenue", 0), (1, "cost_of_sales", 0)),
                 alternative_parts=("revenue", "cost_of_sales")),
        Identity("cf_net_change", "cf", "net change in cash = CFO + CFI + CFF (+ FX effect)",
                 tuple([(1, "net_change_cash", 0)] + [(-s, line, o) for s, line, o in cash_flow]),
                 # a filer with no FX line has none: zero (it can pass on it, never fail), not unchecked
                 optional=("fx_effect",), assumed_zero=("fx_effect",)),
        Identity("cf_cash_roll", "cf", "closing cash = opening cash + net change in cash",
                 tuple(roll), anchor="net_change_cash"),
    ]


def _usable(fact: Fact | None) -> bool:
    return (fact is not None and fact.value is not None
            and fact.status in (Status.OFFICIAL, Status.OFFICIAL_INCONSISTENT))


def _untagged(fact: Fact | None) -> bool:
    return fact is not None and fact.status == Status.MISSING and fact.reason == NOT_TAGGED


def _no_filing(fact: Fact) -> bool:
    return fact.status == Status.MISSING and fact.reason == NO_FILING_FOR_YEAR


def _other_values(fact: Fact) -> list[Decimal]:
    """The values of other concepts the filer reported for this line (``lower_rank``), one per
    concept and never zero: the candidates for another part of it, or another measure of it.
    A concept of an older filing, an override's rival or a gate trace is not one of them."""
    by_concept = {e["concept"]: Decimal(e["value"])
                  for e in (fact.detail or {}).get("shadowed", ()) if e.get("why") == LOWER_RANK}
    return [v for v in by_concept.values() if v != 0]


def _closed_by_other_values(
    identity: Identity, terms: list[tuple[int, str, Fact, Decimal]], total: Decimal,
    tolerance: Decimal,
) -> tuple[bool | None, list[str]]:
    """Would the identity hold if the figures it takes were not the ones the model kept?

    True when some combination of the other reported values of its part-taking lines closes the
    gap; False when none does; None when there are too many to try. A part adds to its term (one
    more piece, one more unit of rounding); another measure replaces it. Also returns the lines
    that reported other values."""
    choices: list[list[tuple[Decimal, Decimal]]] = []  # per line: (change in total, extra unit)
    count = 0
    with_others: list[str] = []
    for sign, line, fact, value in terms:
        additive, alternative = line in identity.additive_parts, line in identity.alternative_parts
        others = _other_values(fact) if additive or alternative else []
        count += len(others)
        if others:
            with_others.append(line)
        if additive:
            choices.append([(sign * sum(subset, Decimal(0)), sum((unit_of(v) for v in subset),
                                                                   Decimal(0)))
                            for n in range(len(others) + 1) for subset in combinations(others, n)]
                           if count <= MAX_PARTS else [])
        elif alternative:
            choices.append([(Decimal(0), Decimal(0))] + [
                (sign * (v - value), max(Decimal(0), unit_of(v) - unit_of(value)))
                for v in others])
    if count > MAX_PARTS:
        return None, with_others
    return any(abs(total + sum(c[0] for c in combo)) <= tolerance + sum(c[1] for c in combo)
               for combo in product(*choices)) if count else False, with_others


def _carried(
    line: str, label_year: int, anchor: Fact | None, by_key: dict[tuple[str, int], Fact],
    by_line: dict[str, list[Fact]],
) -> tuple[Fact | None, str | None]:
    """The figure of the previous period of a carry-over: the one that ends the day before the
    anchor's period starts, whatever its year label. ``(label figure, why)`` when the figures exist
    but none ends there (a change of fiscal year); ``(fact, None)`` otherwise, the fact being the
    figure of ``label_year`` when nothing pairs by date (it is reported as missing or unusable)."""
    label = by_key.get((line, label_year))
    if not _usable(anchor) or anchor is None:
        return label, None  # the anchor itself is reported as the missing input
    if anchor.period_start is None:
        return label, f"{anchor.line_item} has no period start to pair the previous period with"
    wanted = date.fromisoformat(anchor.period_start) - timedelta(days=1)
    near = [(abs(date.fromisoformat(f.period_end) - wanted), f) for f in by_line.get(line, [])
            if _usable(f) and abs(date.fromisoformat(f.period_end) - wanted) <= CARRY_MARGIN]
    if near:
        return min(near, key=lambda x: (x[0], x[1].period_end))[1], None
    if label is not None and _usable(label):
        return label, (f"{line} of the previous period ends {label.period_end}, "
                      f"not the day before {anchor.period_start}: fiscal-year change")
    return label, None


def _unmarked(fact: Fact) -> Fact:
    """The figure as it was before any identity check: a mark left by an earlier run is dropped,
    so a re-check of corrected inputs never keeps a stale ``official_inconsistent``."""
    if fact.status != Status.OFFICIAL_INCONSISTENT:
        return fact
    detail = {k: v for k, v in fact.detail.items() if k != "failed_identities"}
    return replace(fact, status=Status.OFFICIAL, detail=detail)


def check_integrity(
    facts: list[Fact], chart: Chart, mapping: Mapping
) -> tuple[list[Fact], list[IdentityResult]]:
    facts = [_unmarked(f) for f in facts]
    by_key = {(f.line_item, f.fiscal_year): f for f in facts}
    by_line: dict[str, list[Fact]] = {}
    for f in facts:
        by_line.setdefault(f.line_item, []).append(f)
    years = sorted({f.fiscal_year for f in facts})
    skipped = [y for y in years
               if all(_no_filing(f) for f in facts if f.fiscal_year == y)]
    results: list[IdentityResult] = []
    failed: dict[tuple[str, int], list[str]] = {}  # (statement, year) -> identity ids

    for identity in identities(mapping):
        for year in years:
            if year in skipped:
                continue
            if identity.skip_if_untagged and all(
                    _untagged(by_key.get((line, year))) for line in identity.skip_if_untagged):
                continue
            if identity.only_if_untagged and not all(
                    _untagged(by_key.get((line, year))) for line in identity.only_if_untagged):
                continue
            anchor = by_key.get((identity.anchor, year))
            found: list[tuple[int, str, int, Fact | None]] = []
            why: str | None = None
            for sign, line, off in identity.terms:
                if off == 0:
                    found.append((sign, line, year, by_key.get((line, year))))
                else:
                    prior, why_not = _carried(line, year + off, anchor, by_key, by_line)
                    found.append((sign, line, year + off, prior))
                    why = why or why_not
            hidden = sorted({c for _, line, _, f in found if line in identity.optional
                             and f is not None and _untagged(f)
                             for c in f.detail.get("unmapped_fx_concepts", ())})
            if hidden:  # a part the filer tagged under a concept nobody maps: not a zero
                results.append(IdentityResult(
                    identity.id, year, NOT_CHECKED,
                    "an exchange-rate effect is tagged but not mapped: " + ", ".join(hidden)))
                continue
            assumed = [line for _, line, _, f in found if line in identity.assumed_zero
                       and (f is None or _untagged(f))]
            found = [t for t in found if not (t[1] in identity.optional
                                              and (t[3] is None or _untagged(t[3])))]
            unusable = sorted({(line, label) for _, line, label, f in found if not _usable(f)})
            if unusable:
                results.append(IdentityResult(
                    identity.id, year, NOT_CHECKED, "missing input: " + ", ".join(
                        f"{line} ({label})" for line, label in unusable)))
                continue
            if why:
                results.append(IdentityResult(identity.id, year, NOT_CHECKED, why))
                continue
            terms = [(s, line, f, f.value) for s, line, _, f in found
                     if f is not None and f.value is not None]
            total = sum((Decimal(s) * v for s, _, _, v in terms), Decimal(0))
            tolerance = sum((unit_of(v) for _, _, _, v in terms), Decimal(0))
            if abs(total) <= tolerance:
                results.append(IdentityResult(identity.id, year, PASS, f"difference {total}"))
                continue
            closed, with_others = _closed_by_other_values(identity, terms, total, tolerance)
            if closed is None:
                results.append(IdentityResult(
                    identity.id, year, NOT_CHECKED,
                    f"too many parts to test ({', '.join(with_others)}): off by {total} "
                    f"(tolerance {tolerance})"))
            elif closed:
                results.append(IdentityResult(
                    identity.id, year, NOT_CHECKED,
                    f"other values reported for {', '.join(with_others)} would close the gap "
                    f"and only one is modelled: off by {total} (tolerance {tolerance})"))
            elif assumed:  # never accuse the statement of what an assumed zero cannot support
                results.append(IdentityResult(
                    identity.id, year, NOT_CHECKED,
                    f"{', '.join(assumed)} is not tagged and was assumed zero; with it zero the "
                    f"identity is off by {total} (tolerance {tolerance}), which could be "
                    "an effect tagged under a name nobody maps"))
            else:
                results.append(IdentityResult(
                    identity.id, year, FAIL,
                    f"{identity.description}: off by {total} (tolerance {tolerance})"))
                failed.setdefault((identity.statement, year), []).append(identity.id)

    results += [IdentityResult(SKIPPED_YEARS, y, SKIPPED, f"no filing reports {y}")
                for y in skipped]
    marked: list[Fact] = []
    for f in facts:
        ids = failed.get((chart.line(f.line_item).statement, f.fiscal_year))
        if ids and f.status == Status.OFFICIAL:
            marked.append(replace(f, status=Status.OFFICIAL_INCONSISTENT,
                                  detail={**f.detail, "failed_identities": list(ids)}))
        else:
            marked.append(f)
    return marked, results
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_integrity.py -q
.venv/bin/ruff check .
```

Esperado: `47 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/integrity.py tests/test_integrity.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: accounting identity checks"
```

### Task 16: Inline XBRL y documentos con texto normalizado

`companyfacts` solo trae los conceptos de la taxonomía estándar y los de extensión de la empresa que ya hayan sido «vistos» por la SEC; los conceptos propios de la empresa (p. ej. `acme:SubscriptionRevenue`) hay que sacarlos del propio informe. Esta tarea lee el inline XBRL del documento principal para detectarlos y guarda además el texto del informe, normalizado (comillas, espacios, signos), que el Plan 3 usará para comprobar citas literales (`check-note`). `include_standard` existe para la Task 18: permite comprobar el lector (escala, signo, formatos) contra las cifras que la SEC publica del mismo informe.

**Files:**
- Create: `src/valor/sec/instance.py`, `src/valor/documents.py`, `src/valor/text_encoding.py` (la marca de orden de bytes, compartida para que el lector de inline XBRL no importe `documents`, que arrastra `http` y `store`)
- Test: `tests/test_instance.py`, `tests/test_documents.py`

**Endurecimiento (entrada no fiable) y «no sé» en vez de adivinar:**
- `([], False)` solo si el documento no contiene inline XBRL (se decide por el espacio de nombres `ix`, no por el prefijo). Si lo contiene y no se puede leer completo (más de `MAX_DOCUMENT_BYTES`, truncado, fuera de los límites de libxml2, mal formado) se lanza `UnscannableDocument(reason)`; nunca se devuelve una lista parcial como completa (la Task 17 lo registra como `unscannable:<motivo>`).
- El analizador XML no expande entidades, no abre la red, no usa `huge_tree` ni `recover`.
- `scan_inline(...) -> InlineScan(facts, has_inline, unread)`; `parse_inline_facts` es su par `(facts, has_inline)`. Un hecho que no se puede leer se salta y se cuenta en `unread` con concepto y motivo (`empty_value`, `unknown_format`, `words_format`, `bad_number`, `bad_scale`, `bad_context`, `unknown_context`, `unknown_unit`, `unqualified_name`); nunca se inventa un número. Un contexto o una escala rota solo afecta a los hechos que la usan. La escala se aplica exacta.
- «Estándar» se decide por espacio de nombres; la lista (`STANDARD_PREFIXES`, `STANDARD_NAMESPACE_ROOTS`, `is_standard_concept`) vive en `valor/sec/facts.py` y la usa también `normalise.extension_gaps`.
- Formatos de número: los del registro 4 (`num-dot-decimal`, `num-comma-decimal`) siguen su patrón léxico (coma/punto, espacio y NBSP son separadores, también en la fracción, sin validar grupos; un texto fuera del patrón no se lee); los del registro 3 (`numdotdecimal`, `numcommadecimal`, `numdotdecimalin`) siguen su patrón (separadores coma/punto, espacio o NBSP opcionales por grupo, grupos de tres obligatorios; el indio con su patrón) y `numcommadot`/`numdotcomma`/`numspace*`: lista blanca con agrupación de miles validada (grupos de 3), solo dígitos ASCII, espacio interior solo en los `numspace*`, `zerodash`/`fixedzero` solo con texto vacío, guion o cero (si no, `bad_zero`), `xsi:nil` = `true`/`1` (con contenido: `nil_with_content`). Un documento UTF-16/32 con inline lanza `UnscannableDocument(unsupported_encoding)`; marcas `ix` sin ningún `nonFraction` dan `has_inline` False.
- Un id de contexto o de unidad repetido, o una unidad con varias medidas, deja sus hechos sin leer (`bad_context`, `bad_unit`).
- `html_to_text` respeta el BOM UTF-16/32, convierte `\x0b \x0c \x1c-\x1f` en espacio y quita el resto de controles (también los de referencias numéricas), usa `huge_tree` y tiene tope (`DocumentTooLarge`; más de 2048 niveles de anidamiento: `DocumentTooDeep`); `store_document` no escribe nada si falla, y los nombres de carpeta no pueden salir de `docs_dir` ni chocar entre URL.

**Interfaces:**
- Consumes: `RawFact` (Task 10); `CachedFetcher` (Task 8); `Store`, `Document` (Task 7).
- Produces: `parse_inline_facts(html, *, accession, form, filed, include_standard=False) -> (list[RawFact], has_inline: bool)` (escala, signo, formatos de número, unidades; ignora contextos con dimensiones y, salvo `include_standard`, los prefijos estándar), `looks_like_inline_xbrl(html)`; `fold_typography(text)`, `normalise_for_match(text)`, `html_to_text(raw) -> str`, `store_document(store, fetcher, docs_dir, *, company_id, kind, url, accession, filed) -> Document`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_instance.py`:

```python
from datetime import date
from decimal import Decimal

import pytest

from valor.sec.instance import (
    UnscannableDocument,
    looks_like_inline_xbrl,
    parse_inline_facts,
    scan_inline,
)

DOC = b"""<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"
      xmlns:xbrli="http://www.xbrl.org/2003/instance"
      xmlns:xbrldi="http://xbrl.org/2006/xbrldi"
      xmlns:us-gaap="http://fasb.org/us-gaap/2023"
      xmlns:acme="http://acme.example/20230930">
<body>
 <ix:header><ix:resources>
  <xbrli:context id="FY23"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>
   </xbrli:entity><xbrli:period><xbrli:startDate>2022-10-01</xbrli:startDate>
   <xbrli:endDate>2023-09-30</xbrli:endDate></xbrli:period></xbrli:context>
  <xbrli:context id="Q4"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>
   </xbrli:entity><xbrli:period><xbrli:startDate>2023-07-01</xbrli:startDate>
   <xbrli:endDate>2023-09-30</xbrli:endDate></xbrli:period></xbrli:context>
  <xbrli:context id="Seg"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>
   <xbrli:segment><xbrldi:explicitMember dimension="acme:RegionAxis">acme:EuropeMember
   </xbrldi:explicitMember></xbrli:segment></xbrli:entity><xbrli:period>
   <xbrli:startDate>2022-10-01</xbrli:startDate><xbrli:endDate>2023-09-30</xbrli:endDate>
   </xbrli:period></xbrli:context>
  <xbrli:context id="I23"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>
   </xbrli:entity><xbrli:period><xbrli:instant>2023-09-30</xbrli:instant></xbrli:period>
  </xbrli:context>
  <xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
  <xbrli:unit id="eps"><xbrli:divide><xbrli:unitNumerator><xbrli:measure>iso4217:USD
   </xbrli:measure></xbrli:unitNumerator><xbrli:unitDenominator><xbrli:measure>xbrli:shares
   </xbrli:measure></xbrli:unitDenominator></xbrli:divide></xbrli:unit>
 </ix:resources></ix:header>
 <p>Subscriptions <ix:nonFraction name="acme:SubscriptionRevenue" contextRef="FY23"
    unitRef="usd" decimals="-6" scale="6" format="ixt:num-dot-decimal">12,345</ix:nonFraction></p>
 <p>Loss <ix:nonFraction name="acme:OtherLoss" contextRef="FY23" unitRef="usd" scale="6"
    sign="-">1.5</ix:nonFraction> and nil
    <ix:nonFraction name="acme:Nothing" contextRef="FY23" unitRef="usd"
    format="ixt:fixed-zero">&#8212;</ix:nonFraction></p>
 <p>Quarter <ix:nonFraction name="acme:QuarterOnly" contextRef="Q4" unitRef="usd">5
    </ix:nonFraction> segment <ix:nonFraction name="acme:EuropeSales" contextRef="Seg"
    unitRef="usd">9</ix:nonFraction> standard
    <ix:nonFraction name="us-gaap:Revenues" contextRef="FY23" unitRef="usd">1</ix:nonFraction>
    balance <ix:nonFraction name="acme:Backlog" contextRef="I23" unitRef="usd" scale="3"
    format="ixt:num-comma-decimal">1.234,5</ix:nonFraction> per share
    <ix:nonFraction name="acme:Adj" contextRef="FY23" unitRef="eps">2.5</ix:nonFraction></p>
</body></html>"""

ARGS = dict(accession="0000999999-23-000001", form="10-K", filed=date(2023, 11, 1))


def by_name(facts):
    return {f.concept: f for f in facts}


def test_extension_facts_are_read_with_scale_sign_and_formats():
    facts, inline = parse_inline_facts(DOC, **ARGS)
    assert inline is True
    got = by_name(facts)
    assert got["acme:SubscriptionRevenue"].value == Decimal("12345000000")
    assert got["acme:SubscriptionRevenue"].start == date(2022, 10, 1)
    assert got["acme:SubscriptionRevenue"].end == date(2023, 9, 30)
    assert got["acme:SubscriptionRevenue"].unit == "USD"
    assert got["acme:OtherLoss"].value == Decimal("-1500000")  # sign + scale
    assert got["acme:Nothing"].value == 0  # em dash with a zero format
    assert got["acme:Backlog"].value == Decimal("1234500")  # comma decimal, scale 3
    assert got["acme:Backlog"].start is None and got["acme:Backlog"].end == date(2023, 9, 30)
    assert got["acme:Adj"].unit == "USD/shares"


def test_dimensional_and_standard_facts_are_not_returned():
    names = set(by_name(parse_inline_facts(DOC, **ARGS)[0]))
    assert "acme:EuropeSales" not in names  # segment context
    assert "us-gaap:Revenues" not in names  # companyfacts already has it


def test_filing_attributes_are_carried_and_fy_is_unknown():
    f = by_name(parse_inline_facts(DOC, **ARGS)[0])["acme:SubscriptionRevenue"]
    assert (f.accession, f.form, f.filed, f.fy) == (
        "0000999999-23-000001", "10-K", date(2023, 11, 1), None)


def test_a_document_without_inline_xbrl_is_reported_as_such():
    plain = b"<html><body><p>Revenue 1,000</p></body></html>"
    assert parse_inline_facts(plain, **ARGS) == ([], False)
    assert looks_like_inline_xbrl(DOC) and not looks_like_inline_xbrl(plain)


def test_garbage_does_not_crash():
    assert parse_inline_facts(b"not xml at all", **ARGS) == ([], False)


def test_standard_taxonomy_facts_are_skipped_unless_asked_for():
    ours = {f.concept for f in parse_inline_facts(DOC, accession="a", form="10-K",
                                                  filed=date(2023, 11, 3))[0]}
    assert ours and all(c.startswith("acme:") for c in ours)
    everything = DOC.replace(b'name="acme:OtherLoss"', b'name="us-gaap:OtherLoss"')
    both = {f.concept for f in parse_inline_facts(everything, accession="a", form="10-K",
                                                  filed=date(2023, 11, 3),
                                                  include_standard=True)[0]}
    assert "us-gaap:OtherLoss" in both and "acme:SubscriptionRevenue" in both
    default = {f.concept for f in parse_inline_facts(everything, accession="a", form="10-K",
                                                     filed=date(2023, 11, 3))[0]}
    assert "us-gaap:OtherLoss" not in default


def test_an_external_entity_is_never_expanded(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("424242")
    doc = DOC.replace(
        b'<html ', f'<!DOCTYPE html [<!ENTITY xxe SYSTEM "file://{secret}">]>\n<html '.encode(), 1
    ).replace(b">12,345<", b">&xxe;<")
    names = {f.concept: f.value for f in parse_inline_facts(doc, **ARGS)[0]}
    assert "acme:SubscriptionRevenue" not in names  # unreadable value is dropped, not read
    assert 424242 * 10**6 not in names.values()


# ---- documents that cannot be read completely are an error, never a partial list ------------

def test_a_document_over_the_size_cap_is_unscannable_not_inline_free(monkeypatch):
    import valor.sec.instance as instance

    monkeypatch.setattr(instance, "MAX_DOCUMENT_BYTES", len(DOC) - 1)
    with pytest.raises(UnscannableDocument, match="too_large"):
        parse_inline_facts(DOC, **ARGS)
    plain = b"<html><body>" + b"x" * len(DOC) + b"</body></html>"
    assert parse_inline_facts(plain, **ARGS) == ([], False)  # nothing to scan is not an error


def _facts_doc(n=10, middle=b""):
    body = b"".join(
        b'<p><ix:nonFraction name="acme:F%d" contextRef="FY23" unitRef="usd">%d</ix:nonFraction></p>'
        % (k, k + 1) + (middle if k == 0 else b"")
        for k in range(n))
    head, tail = DOC.split(b"<p>Subscriptions", 1)
    return head + body + b"</body></html>"


def test_the_helper_document_reads_completely():
    facts, inline = parse_inline_facts(_facts_doc(), **ARGS)
    assert inline and len(facts) == 10


def test_a_truncated_download_is_unscannable_not_a_shorter_list():
    doc = _facts_doc()
    for cut in (doc.index(b"acme:F5"), doc.index(b'unitRef="usd">10') + len(b'unitRef="usd">')):
        with pytest.raises(UnscannableDocument):
            parse_inline_facts(doc[:cut], **ARGS)


def test_a_text_node_over_libxml_limits_is_unscannable():
    doc = _facts_doc(middle=b"<p>" + b"a" * 11_000_000 + b"</p>")
    with pytest.raises(UnscannableDocument):
        parse_inline_facts(doc, **ARGS)


def test_an_over_deep_document_is_unscannable():
    doc = _facts_doc(middle=b"<div>" * 300 + b"</div>" * 300)
    with pytest.raises(UnscannableDocument):
        parse_inline_facts(doc, **ARGS)


def test_the_reason_is_carried_on_the_exception():
    with pytest.raises(UnscannableDocument) as err:
        parse_inline_facts(_facts_doc()[:-30], **ARGS)
    assert err.value.reason and err.value.reason in str(err.value)


# ---- the reader never guesses a number -------------------------------------------------------

def _one(value, *, attrs=b'unitRef="usd"', ctx=b"FY23", name=b"acme:X", inner=None):
    """A document with one fact; returns the scan."""
    fact = (b'<ix:nonFraction name="' + name + b'" contextRef="' + ctx + b'" ' + attrs + b">"
            + (value if inner is None else inner) + b"</ix:nonFraction>")
    head, _ = DOC.split(b"<p>Subscriptions", 1)
    return scan_inline(head + b"<p>" + fact + b"</p></body></html>", **ARGS)


def _unread(scan):
    return [(u.concept, u.reason.split(":")[0]) for u in scan.unread]


def test_a_nil_fact_has_no_value_and_is_not_an_unread_fact():
    scan = _one(b"", attrs=b'unitRef="usd" xsi:nil="true" '
                b'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"')
    assert scan.facts == [] and scan.unread == []


@pytest.mark.parametrize("text", [b"", b"-", "—".encode(), "–".encode(), b"  "])
def test_an_empty_or_dash_value_without_a_zero_format_is_unread_not_zero(text):
    scan = _one(text, attrs=b'unitRef="usd" format="ixt:num-dot-decimal"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "empty_value")]
    assert _unread(_one(text)) == [("acme:X", "empty_value")]  # no format at all either


@pytest.mark.parametrize("fmt", ["ixt:zerodash", "ixt:fixed-zero", "ixt4:fixedzero"])
def test_zero_formats_read_zero(fmt):
    scan = _one("—".encode(), attrs=b'unitRef="usd" format="' + fmt.encode() + b'"')
    assert [f.value for f in scan.facts] == [0] and scan.unread == []


def test_an_unknown_format_is_unread():
    scan = _one(b"1.234,5", attrs=b'unitRef="usd" format="ixt:mystery"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "unknown_format")]


def test_words_formats_are_unread():
    scan = _one(b"four", attrs=b'unitRef="usd" format="ixt-sec:numwordsen"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "words_format")]


@pytest.mark.parametrize("fmt, text, want", [
    ("ixt:numspacecomma", "1 234,5", "1234.5"),
    ("ixt:numspacedot", "1 234.5", "1234.5"),
    ("ixt:numspacedot", "1 234.5", "1234.5"),
    ("ixt:numspacecomma", "1\u202f234\u00a0567,5", "1234567.5"),
    ("ixt:numdotdecimal", "1,234.5", "1234.5"),
    ("ixt4:num-comma-decimal", "1.234,5", "1234.5"),
])
def test_known_number_formats(fmt, text, want):
    scan = _one(text.encode(), attrs=b'unitRef="usd" format="' + fmt.encode() + b'"')
    assert [f.value for f in scan.facts] == [Decimal(want)]


def test_a_value_without_format_must_be_a_plain_decimal():
    assert [f.value for f in _one(b"2.5").facts] == [Decimal("2.5")]
    assert _unread(_one(b"1,5")) == [("acme:X", "bad_number")]


@pytest.mark.parametrize("text", [b"NaN", b"Infinity", b"-Infinity", b"sNaN", b"1_000", b"1e5",
                                  b"abc"])
def test_non_finite_and_non_decimal_text_is_unread(text):
    scan = _one(text)
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_number")]


def test_scale_is_applied_without_losing_digits():
    big = b"123456789012345678901234567890"
    [fact] = _one(big, attrs=b'unitRef="usd" scale="3"').facts
    assert fact.value == Decimal("123456789012345678901234567890000")
    [neg] = _one(b"5", attrs=b'unitRef="usd" scale="-2"').facts
    assert neg.value == Decimal("0.05")


@pytest.mark.parametrize("scale", ["abc", "99999999999", "1000000", "1.5", "-1000000", "31"])
def test_a_bad_scale_makes_only_that_fact_unread(scale):
    scan = _one(b"5", attrs=b'unitRef="usd" scale="' + scale.encode() + b'"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_scale")]


def test_a_bad_scale_does_not_stop_the_other_facts():
    doc = DOC.replace(b'scale="6" format', b'scale="zz" format')
    scan = scan_inline(doc, **ARGS)
    names = {f.concept for f in scan.facts}
    assert "acme:SubscriptionRevenue" not in names and "acme:OtherLoss" in names
    assert ("acme:SubscriptionRevenue", "bad_scale") in _unread(scan)


def test_a_malformed_context_only_hurts_the_facts_that_use_it():
    bad = DOC.replace(b"<xbrli:instant>2023-09-30</xbrli:instant>",
                      b"<xbrli:instant>2023-09-30T00:00:00</xbrli:instant>")
    scan = scan_inline(bad, **ARGS)
    names = {f.concept for f in scan.facts}
    assert "acme:Backlog" not in names and "acme:SubscriptionRevenue" in names
    assert ("acme:Backlog", "bad_context") in _unread(scan)
    impossible = DOC.replace(b"2022-10-01", b"2022-02-30")
    assert ("acme:SubscriptionRevenue", "bad_context") in _unread(scan_inline(impossible, **ARGS))


def test_unknown_context_and_unit_are_unread_not_dropped_silently():
    assert _unread(_one(b"5", ctx=b"NOPE")) == [("acme:X", "unknown_context")]
    assert _unread(_one(b"5", attrs=b'unitRef="nope"')) == [("acme:X", "unknown_unit")]


def test_a_name_without_prefix_is_unread():
    assert _unread(_one(b"5", name=b"Revenue")) == [("Revenue", "unqualified_name")]


def test_facts_skipped_on_purpose_are_not_counted_as_unread():
    scan = scan_inline(DOC, **ARGS)
    unread = {u.concept for u in scan.unread}
    assert "acme:EuropeSales" not in unread and "us-gaap:Revenues" not in unread


def test_a_dimension_in_a_scenario_discards_the_fact_like_a_segment():
    scen = DOC.replace(b"<xbrli:segment>", b"<xbrli:scenario>").replace(
        b"</xbrli:segment>", b"</xbrli:scenario>")
    assert "acme:EuropeSales" not in by_name(parse_inline_facts(scen, **ARGS)[0])


# ---- namespaces decide, not prefixes -------------------------------------------------------

def test_standard_is_decided_by_namespace_not_by_prefix():
    renamed = DOC.replace(b'name="us-gaap:Revenues"', b'name="gaap2:Revenues"').replace(
        b'xmlns:acme=', b'xmlns:gaap2="http://fasb.org/us-gaap/2023" xmlns:acme=')
    assert "gaap2:Revenues" not in by_name(parse_inline_facts(renamed, **ARGS)[0])
    assert "gaap2:Revenues" in by_name(parse_inline_facts(renamed, include_standard=True,
                                                          **ARGS)[0])
    hijack = DOC.replace(b'name="us-gaap:Revenues"', b'name="acme2:Revenues"').replace(
        b'xmlns:acme=', b'xmlns:acme2="http://acme.example/us-gaap" xmlns:acme=')
    assert "acme2:Revenues" in by_name(parse_inline_facts(hijack, **ARGS)[0])


@pytest.mark.parametrize("ns", ["http://xbrl.sec.gov/cyd/2023", "http://xbrl.sec.gov/dei/2023",
                                "http://fasb.org/srt/2023",
                                "http://xbrl.ifrs.org/taxonomy/2023-03-23/ifrs-full"])
def test_every_standard_namespace_family_is_skipped(ns):
    doc = DOC.replace(b'name="us-gaap:Revenues"', b'name="zz:Revenues"').replace(
        b'xmlns:acme=', b'xmlns:zz="' + ns.encode() + b'" xmlns:acme=')
    assert "zz:Revenues" not in by_name(parse_inline_facts(doc, **ARGS)[0])


def test_inline_detection_is_by_namespace_and_both_versions_are_read():
    other = DOC.replace(b"ix:", b"inl:").replace(b"xmlns:ix=", b"xmlns:inl=")
    assert looks_like_inline_xbrl(other)
    assert "acme:SubscriptionRevenue" in by_name(parse_inline_facts(other, **ARGS)[0])
    old = DOC.replace(b"2013/inlineXBRL", b"2008/inlineXBRL")
    assert "acme:SubscriptionRevenue" in by_name(parse_inline_facts(old, **ARGS)[0])
    assert not looks_like_inline_xbrl(b"<p>an ix:nonFraction mention</p>")


def test_pure_and_plain_xbrli_units_follow_companyfacts():
    doc = DOC.replace(b'unitRef="eps">2.5', b'unitRef="pure">2.5').replace(
        b"</ix:resources>", b'<xbrli:unit id="pure"><xbrli:measure>xbrli:pure</xbrli:measure>'
        b"</xbrli:unit></ix:resources>")
    assert by_name(parse_inline_facts(doc, **ARGS)[0])["acme:Adj"].unit == "pure"
    custom = DOC.replace(b"iso4217:USD\n   </xbrli:measure></xbrli:unitNumerator>",
                         b"acme:Widgets\n   </xbrli:measure></xbrli:unitNumerator>")
    assert by_name(parse_inline_facts(custom, **ARGS)[0])["acme:Adj"].unit == "acme:Widgets/shares"


def test_parse_inline_facts_is_the_pair_of_the_scan():
    scan = scan_inline(DOC, **ARGS)
    assert parse_inline_facts(DOC, **ARGS) == (scan.facts, scan.has_inline)
    assert scan.unread == []


def test_format_names_are_case_insensitive():
    scan = _one(b"1.234,5", attrs=b'unitRef="usd" format="ixt:NumCommaDecimal"')
    assert [f.value for f in scan.facts] == [Decimal("1234.5")]


# ---- fix round 2 -----------------------------------------------------------------------------

@pytest.mark.parametrize("text", [b"foo 12", b"12", b"1,5", "١".encode()])
def test_zero_formats_accept_only_empty_dash_or_zero_text(text):
    scan = _one(text, attrs=b'unitRef="usd" format="ixt:zerodash"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_zero")]


@pytest.mark.parametrize("text", [b"", b"-", b"0", b"0.00", " — ".encode()])
def test_zero_formats_read_zero_for_zero_like_text(text):
    scan = _one(text, attrs=b'unitRef="usd" format="ixt:fixed-zero"')
    assert [f.value for f in scan.facts] == [0]


@pytest.mark.parametrize("fmt, text", [
    ("ixt:numcommadot", "1,23,4"), ("ixt:numcommadot", "1,2"), ("ixt:numcommadot", ",123"),
    ("ixt:numdotdecimal", "12,34.5"), ("ixt:numcommadecimal", "1.23,4"),
    ("ixt:numcommadecimal", "1.2345,6"), ("ixt:numspacecomma", "1 23,4"),
    ("ixt:numdotdecimal", "1,234,"), ("ixt:numdotdecimal", "1.2.3"),
])
def test_digit_grouping_is_validated(fmt, text):
    scan = _one(text.encode(), attrs=b'unitRef="usd" format="' + fmt.encode() + b'"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_number")]


@pytest.mark.parametrize("fmt, text, want", [
    ("ixt:numcommadot", "1,234,567.5", "1234567.5"), ("ixt:numcommadot", "123", "123"),
    ("ixt:numcommadot", "0.5", "0.5"), ("ixt:numdotdecimal", "1234567.5", "1234567.5"),
    ("ixt:numcommadecimal", "1.234.567,5", "1234567.5"), ("ixt:numcommadecimal", "0,5", "0.5"),
    ("ixt:numspacedot", "1 234 567.5", "1234567.5"),
])
def test_well_grouped_numbers_are_read(fmt, text, want):
    scan = _one(text.encode(), attrs=b'unitRef="usd" format="' + fmt.encode() + b'"')
    assert [f.value for f in scan.facts] == [Decimal(want)]


@pytest.mark.parametrize("fmt", ["", "ixt:numcommadot"])
def test_interior_whitespace_needs_a_space_grouping_format(fmt):
    attrs = b'unitRef="usd"' + (b' format="' + fmt.encode() + b'"' if fmt else b"")
    for text in (b"1 2 3", "1 234".encode()):
        scan = _one(text, attrs=attrs)
        assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_number")]


@pytest.mark.parametrize("text", ["1.\u0661", "١٢", "१२", "１２"])
def test_only_ascii_digits_are_numbers(text):
    assert _unread(_one(text.encode())) == [("acme:X", "bad_number")]


NIL = b'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'


@pytest.mark.parametrize("flag", [b"true", b"1"])
def test_nil_accepts_true_and_one(flag):
    scan = _one(b"", attrs=b'unitRef="usd" xsi:nil="' + flag + b'" ' + NIL)
    assert scan.facts == [] and scan.unread == []


def test_nil_false_or_zero_is_not_nil():
    for flag in (b"false", b"0"):
        scan = _one(b"7", attrs=b'unitRef="usd" xsi:nil="' + flag + b'" ' + NIL)
        assert [f.value for f in scan.facts] == [7]


def test_a_nil_fact_with_content_is_unread():
    scan = _one(b"7", attrs=b'unitRef="usd" xsi:nil="true" ' + NIL)
    assert scan.facts == [] and _unread(scan) == [("acme:X", "nil_with_content")]


def test_https_standard_namespaces_are_standard():
    for ns in ("https://xbrl.ifrs.org/taxonomy/2023-03-23/ifrs-full", "https://fasb.org/us-gaap/2023",
               "https://xbrl.sec.gov/dei/2023", "http://www.xbrl.org/dtr/type/2022-03-31"):
        doc = DOC.replace(b'name="us-gaap:Revenues"', b'name="zz:Revenues"').replace(
            b'xmlns:acme=', b'xmlns:zz="' + ns.encode() + b'" xmlns:acme=')
        assert "zz:Revenues" not in by_name(parse_inline_facts(doc, **ARGS)[0]), ns


def test_an_undeclared_prefix_falls_back_to_the_conventional_standard_prefixes():
    undeclared = DOC.replace(b'xmlns:us-gaap="http://fasb.org/us-gaap/2023"', b"")
    assert "us-gaap:Revenues" not in by_name(parse_inline_facts(undeclared, **ARGS)[0])
    mystery = undeclared.replace(b'name="us-gaap:Revenues"', b'name="acme2:Revenues"')
    assert "acme2:Revenues" in by_name(parse_inline_facts(mystery, **ARGS)[0])


@pytest.mark.parametrize("codec", ["utf-16", "utf-32"])
def test_utf16_and_utf32_documents_are_never_reported_as_having_no_xbrl(codec):
    doc = DOC.decode().replace('encoding="utf-8"', f'encoding="{codec}"').encode(codec)
    with pytest.raises(UnscannableDocument, match="encoding"):
        parse_inline_facts(doc, **ARGS)
    plain = "<html><body>x</body></html>".encode(codec)
    assert parse_inline_facts(plain, **ARGS) == ([], False)


def test_inline_markup_without_any_numeric_fact_has_no_inline_facts():
    text_only = DOC.replace(b"ix:nonFraction", b"ix:nonNumeric")
    assert looks_like_inline_xbrl(text_only)
    assert parse_inline_facts(text_only, **ARGS) == ([], False)


def test_ascii_digits_only_also_in_grouped_formats():
    scan = _one("١٢".encode(), attrs=b'unitRef="usd" format="ixt:numdotdecimal"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_number")]


# ---- fix round 3 -----------------------------------------------------------------------------

def _fmt(fmt, text):
    return _one(text.encode(), attrs=b'unitRef="usd" format="' + fmt.encode() + b'"')


@pytest.mark.parametrize("fmt, text, want", [
    ("ixt:num-dot-decimal", "1,23,4", "1234"),  # registry 4: separators are dropped, not checked
    ("ixt:num-dot-decimal", "1 234 567.5", "1234567.5"),
    ("ixt:num-dot-decimal", "1 234.5", "1234.5"),
    ("ixt:num-dot-decimal", "1234,567", "1234567"),
    ("ixt:num-dot-decimal", "1.2 3", "1.23"),
    ("ixt:num-dot-decimal", ".5", "0.5"),
    ("ixt:num-comma-decimal", "1 234,5", "1234.5"),
    ("ixt4:num-comma-decimal", "1.23.4", "1234"),
    ("ixt4:num-comma-decimal", "1 234,5 6", "1234.56"),
])
def test_registry_4_formats_drop_their_separators(fmt, text, want):
    assert [f.value for f in _fmt(fmt, text).facts] == [Decimal(want)]


@pytest.mark.parametrize("fmt, text", [
    ("ixt:num-dot-decimal", "5."), ("ixt:num-dot-decimal", "."), ("ixt:num-dot-decimal", ", ,"),
    ("ixt:num-dot-decimal", "1.2,3"), ("ixt:num-dot-decimal", "1,5.5.5"),
    ("ixt:num-dot-decimal", "1 234"), ("ixt:num-dot-decimal", "1\n2"),
    ("ixt:num-comma-decimal", "5,"), ("ixt:num-comma-decimal", "1,2.3"),
    ("ixt:num-comma-decimal", "1'234"),
])
def test_registry_4_text_outside_the_pattern_is_unread(fmt, text):
    scan = _fmt(fmt, text)
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_number")]


@pytest.mark.parametrize("fmt, text", [("ixt:numdotdecimal", "5."), ("ixt:numcommadot", "1234,567")])
def test_the_other_older_names_stay_strict(fmt, text):
    assert _unread(_fmt(fmt, text)) == [("acme:X", "bad_number")]


def test_a_zero_width_space_is_not_part_of_a_number():
    assert [f.value for f in _one("1​234".encode()).facts] == [1234]


@pytest.mark.parametrize("text", ["— —", "0 0"])
def test_zero_text_may_hold_spaces(text):
    scan = _one(text.encode(), attrs=b'unitRef="usd" format="ixt:zerodash"')
    assert [f.value for f in scan.facts] == [0]


def test_nil_flag_is_trimmed_and_whitespace_is_not_content():
    scan = _one(b"\n  ", attrs=b'unitRef="usd" xsi:nil=" true " ' + NIL)
    assert scan.facts == [] and scan.unread == []


@pytest.mark.parametrize("codec, bom", [("utf-16-be", b"\xfe\xff"), ("utf-16-le", b"\xff\xfe"),
                                        ("utf-32-be", b"\x00\x00\xfe\xff"),
                                        ("utf-32-le", b"\xff\xfe\x00\x00")])
def test_every_bom_is_detected(codec, bom):
    doc = bom + DOC.decode().encode(codec)
    with pytest.raises(UnscannableDocument, match="encoding"):
        parse_inline_facts(doc, **ARGS)
    assert looks_like_inline_xbrl(doc)


def test_duplicate_context_and_unit_ids_make_their_facts_unread():
    dup_ctx = DOC.replace(b'<xbrli:context id="Q4">', b'<xbrli:context id="FY23">')
    scan = scan_inline(dup_ctx, **ARGS)
    assert ("acme:SubscriptionRevenue", "bad_context") in _unread(scan)
    assert "acme:SubscriptionRevenue" not in by_name(scan.facts)
    dup_unit = DOC.replace(b'<xbrli:unit id="eps">', b'<xbrli:unit id="usd">')
    scan = scan_inline(dup_unit, **ARGS)
    assert ("acme:SubscriptionRevenue", "bad_unit") in _unread(scan)


def test_a_unit_with_two_measures_is_unread():
    two = DOC.replace(b"<xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>",
                      b"<xbrli:measure>iso4217:USD</xbrli:measure>"
                      b"<xbrli:measure>iso4217:EUR</xbrli:measure></xbrli:unit>", 1)
    scan = scan_inline(two, **ARGS)
    assert ("acme:SubscriptionRevenue", "bad_unit") in _unread(scan)


def test_a_divide_unit_with_two_numerator_measures_is_unread():
    two = DOC.replace(b"<xbrli:unitNumerator><xbrli:measure>iso4217:USD\n   </xbrli:measure>",
                      b"<xbrli:unitNumerator><xbrli:measure>iso4217:USD\n   </xbrli:measure>"
                      b"<xbrli:measure>iso4217:EUR</xbrli:measure>", 1)
    assert two != DOC
    scan = scan_inline(two.replace(b'unitRef="usd"', b'unitRef="eps"', 1), **ARGS)
    assert ("acme:SubscriptionRevenue", "bad_unit") in _unread(scan)


# ---- round 3b: the ixt v3 patterns (REC 2015-02-26) ----------------------------------------

@pytest.mark.parametrize("fmt, text, want", [
    ("ixt:numdotdecimal", "1 234.5", "1234.5"),
    ("ixt:numdotdecimal", "1\u00a0234.5", "1234.5"),
    ("ixt:numdotdecimal", "1234567.5", "1234567.5"),  # each separator is optional
    ("ixt:numdotdecimal", "1234,567", "1234567"),
    ("ixt:numdotdecimal", "12 345,678.9", "12345678.9"),
    ("ixt-sec:numdotdecimal", "1,234", "1234"),
    ("ixt:numcommadecimal", "1 234,5", "1234.5"),
    ("ixt:numcommadecimal", "1\u00a0234.567,5", "1234567.5"),
    ("ixt:numcommadecimal", "1234.567", "1234567"),
    ("ixt:numdotdecimalin", "1,23,456.7", "123456.7"),
    ("ixt:numdotdecimalin", "12,34,567", "1234567"),
    ("ixt:numdotdecimalin", "123", "123"),
    ("ixt:numdotdecimalin", "1 23 456", "123456"),
    ("ixt:numdotdecimalin", "1234567.5", "1234567.5"),
    ("ixt:numdotdecimalin", "12.5", "12.5"),
])
def test_v3_patterns_accept_optional_comma_space_or_nbsp_separators(fmt, text, want):
    assert [f.value for f in _fmt(fmt, text).facts] == [Decimal(want)]


@pytest.mark.parametrize("fmt, text", [
    ("ixt:numdotdecimal", "1 23"), ("ixt:numdotdecimal", "1,2345"),
    ("ixt:numdotdecimal", "12,34.5"), ("ixt:numdotdecimal", ".5"),
    ("ixt:numdotdecimal", "1.2,3"), ("ixt:numdotdecimal", "1\u202f234"),
    ("ixt:numdotdecimal", "1  234"), ("ixt:numdotdecimal", "1\n234"),
    ("ixt:numcommadecimal", "1 23"), ("ixt:numcommadecimal", "1.23,4"),
    ("ixt:numcommadecimal", "1,2,3"), ("ixt:numcommadecimal", ",5"),
    ("ixt:numdotdecimalin", "1,2,345"), ("ixt:numdotdecimalin", "1 2"),
    ("ixt:numdotdecimalin", "1,23,45"), ("ixt:numdotdecimalin", ".5"),
    ("ixt:numdotdecimalin", "123,456"), ("ixt:numdotdecimalin", "1,234,567"),
    ("ixt:numcommadecimal", "5,"), ("ixt:numdotdecimalin", "123."),  # a separator with no digits
])
def test_v3_patterns_reject_what_they_do_not_define(fmt, text):
    scan = _fmt(fmt, text)
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_number")]


def test_the_inline_reader_does_not_pull_in_the_http_store_or_document_modules():
    import subprocess
    import sys
    code = ("import sys, valor.sec.instance; "
            "print([m for m in ('valor.documents', 'valor.http', 'valor.store') if m in sys.modules])")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
```

Fichero `tests/test_documents.py`:

```python
import hashlib
from datetime import date
from pathlib import Path

import pytest

from valor.documents import (
    DocumentTooDeep,
    DocumentTooLarge,
    fold_typography,
    html_to_text,
    normalise_for_match,
    store_document,
)
from valor.http import CachedFetcher, SourceRefused, seed_cache
from valor.store import Company, Store

HTML = """<?xml version="1.0" encoding="utf-8"?>
<html><head><title>x</title><style>p{color:red}</style></head><body>
<ix:header>hidden resources</ix:header>
<h2>Item 1A.  Risk Factors</h2>
<p>Our results depend on “the cost of components” — and on demand.</p>
<table><tr><td>Net&nbsp;sales</td><td>1,000</td></tr></table>
<script>var x = 1;</script>
<p>We can’t assure   growth.</p></body></html>""".encode()


def test_html_to_text_keeps_one_block_per_line_and_drops_hidden_parts():
    text = html_to_text(HTML)
    lines = text.splitlines()
    assert "Item 1A. Risk Factors" in lines
    assert 'Our results depend on "the cost of components" - and on demand.' in lines
    assert "hidden resources" not in text and "var x" not in text and "color:red" not in text
    assert "Net sales" in text and "We can't assure growth." in lines


def test_normalise_for_match_is_symmetric_across_typography_and_whitespace():
    quote = "We can't assure “growth”"
    stored = "We can’t   assure\n\"growth\""
    assert normalise_for_match(quote) == normalise_for_match(stored)
    assert normalise_for_match("Growth") == normalise_for_match("GROWTH")
    assert fold_typography("a–b c") == "a-b c"


def test_store_document_writes_raw_text_and_row(tmp_path):
    url = "https://www.sec.gov/Archives/edgar/data/1/000000000123000001/a.htm"
    cache = tmp_path / "cache"
    seed_cache(cache, url, HTML, "2026-10-21")
    store = Store(":memory:")
    store.upsert_company(Company("sec:1", "Acme"))
    fetcher = CachedFetcher(cache, offline=True, today=lambda: date(2026, 10, 21))
    doc = store_document(store, fetcher, tmp_path / "docs", company_id="sec:1",
                         kind="sec_filing", url=url, accession="0000000001-23-000001",
                         filed="2023-11-01")
    assert (tmp_path / "docs" / "sec_1" / "0000000001-23-000001" / "a.htm").read_bytes() == HTML
    assert "Item 1A. Risk Factors" in open(doc.text_path, encoding="utf-8").read()
    [row] = store.documents("sec:1", kind="sec_filing")
    assert (row.url, row.sha256 == doc.sha256, row.filed) == (url, True, "2023-11-01")


def test_html_to_text_of_an_empty_document_is_empty():
    assert html_to_text(b"") == "" and html_to_text(b"  \n") == ""


def test_a_hostile_accession_cannot_leave_the_documents_folder(tmp_path):
    url = "https://www.sec.gov/Archives/a.htm"
    cache = tmp_path / "cache"
    seed_cache(cache, url, HTML, "2026-10-21")
    store = Store(":memory:")
    store.upsert_company(Company("sec:1", "Acme"))
    fetcher = CachedFetcher(cache, offline=True, today=lambda: date(2026, 10, 21))
    docs = tmp_path / "docs"
    doc = store_document(store, fetcher, docs, company_id="sec:1", kind="sec_filing", url=url,
                         accession="..", filed=None)
    assert (docs / "sec_1").resolve() in Path(doc.raw_path).resolve().parents


def test_a_refused_fetch_is_not_swallowed(tmp_path):
    def refuse(url, headers):
        return 429, b""

    store = Store(":memory:")
    fetcher = CachedFetcher(tmp_path / "cache", transport=refuse, sleep=lambda s: None)
    with pytest.raises(SourceRefused):
        store_document(store, fetcher, tmp_path / "docs", company_id="sec:1", kind="sec_filing",
                       url="https://www.sec.gov/a.htm", accession="a", filed=None)


# ---- text extraction ------------------------------------------------------------------------

def lines_of(html):
    return html_to_text(html.encode()).splitlines()


def test_nested_and_adjacent_blocks_never_glue_their_text():
    assert lines_of("<div>Heading<div>Body</div></div>") == ["Heading", "Body"]
    assert lines_of("<ul><li>Item<ul><li>sub</li></ul></li></ul>") == ["Item", "sub"]
    assert lines_of("<p>one</p>two<p>three</p>") == ["one", "two", "three"]


@pytest.mark.parametrize("tag", ["center", "blockquote", "main", "footer", "header", "address",
                                 "nav", "aside", "figure", "figcaption", "dl", "dt", "dd", "pre",
                                 "section", "article", "li", "tr", "table", "caption", "h3", "ul"])
def test_every_block_tag_breaks_the_line(tag):
    assert lines_of(f"a<{tag}>b</{tag}>c") == ["a", "b", "c"]


def test_line_break_and_rule_break_the_line():
    assert lines_of("a<br>b") == ["a", "b"]
    assert lines_of("a<hr>b") == ["a", "b"]


def test_table_cells_are_separated_and_rows_are_lines():
    assert lines_of("<table><tr><td>a</td><td>b</td></tr><tr><td>c</td></tr></table>") == [
        "a b", "c"]


def test_text_after_a_removed_element_is_kept():
    assert lines_of("<p>a<script>x</script>b</p>") == ["ab"]
    assert lines_of("<p><ix:header>h</ix:header>tail</p>") == ["tail"]
    assert lines_of("<div>a<style>p{}</style><b>b</b></div>") == ["ab"]


def test_a_control_character_by_reference_in_text_after_a_comment_or_instruction_is_dropped():
    assert lines_of("<p>x<!-- c -->y&#1;z</p>") == ["xyz"]
    assert lines_of("<p>x<?pi z?>y&#1;z</p>") == ["xyz"]
    assert lines_of("<p>x<!-- c -->y&#12;z</p>") == ["xy z"]


def test_noscript_title_and_display_none_are_dropped():
    html = ("<html><head><title>Tit</title></head><body><noscript>enable js</noscript>"
            '<div style="Display: NONE">secret</div><p style="color:red">seen</p></body></html>')
    assert lines_of(html) == ["seen"]


def test_lines_are_trimmed_and_blank_lines_dropped():
    assert lines_of("<p>  a  </p>\n\n<p>   </p><p>\tb\t</p>") == ["a", "b"]


def test_empty_comment_only_and_doctype_only_documents_are_empty():
    for raw in (b"<!-- x -->", b"<!DOCTYPE html>", b"<?xml version='1.0'?><!-- x -->"):
        assert html_to_text(raw) == ""


def test_old_windows_encoded_documents_are_decoded_as_cp1252():
    assert lines_of("") == []
    assert html_to_text(b"<p>caf\xe9 \x93q\x94</p>").splitlines() == ['café "q"']


def test_a_huge_text_node_and_deep_nesting_are_kept_not_truncated():
    big = "<p>start</p><p>" + "a" * 11_000_000 + "</p><p>END MARKER</p>"
    assert lines_of(big)[-1] == "END MARKER"
    deep = "<div>" * 400 + "inside" + "</div>" * 400 + "<p>END MARKER</p>"
    assert lines_of(deep) == ["inside", "END MARKER"]


def test_a_document_over_the_cap_is_an_error_not_a_truncation(monkeypatch):
    import valor.documents as documents

    monkeypatch.setattr(documents, "MAX_DOCUMENT_BYTES", 10)
    with pytest.raises(DocumentTooLarge):
        html_to_text(b"<p>12345678901</p>")
    assert html_to_text(b"<p>1</p>") == "1\n"


# ---- typography -----------------------------------------------------------------------------

def test_typography_is_folded_further():
    assert fold_typography("co­mbine") == "combine"  # soft hyphen
    assert fold_typography("wait…") == "wait..."
    assert fold_typography("«q» ‹r›") == "\"q\" 'r'"
    assert fold_typography("´aʼb‟c") == "'a'b\"c"
    assert fold_typography("a​b") == "ab"
    assert fold_typography("a b c d") == "a b c d"


def test_composed_and_decomposed_accents_match():
    assert normalise_for_match("café") == normalise_for_match("café")


# ---- stored files ---------------------------------------------------------------------------

def _stored(tmp_path, url=None, accession="0000000001-23-000001", cache_date="2026-10-21",
            company_id="sec:1", filed=None, body=HTML, fetcher_kw=None):
    url = url or "https://www.sec.gov/Archives/edgar/data/1/a.htm"
    cache = tmp_path / "cache"
    seed_cache(cache, url, body, cache_date)
    store = Store(":memory:")
    store.upsert_company(Company(company_id, "Acme"))
    fetcher = CachedFetcher(cache, today=lambda: date(2026, 10, 21), **(fetcher_kw or {}))
    return store, store_document(store, fetcher, tmp_path / "docs", company_id=company_id,
                                 kind="sec_filing", url=url, accession=accession, filed=filed)


def test_the_row_carries_accession_hash_and_fetch_date(tmp_path):
    store, doc = _stored(tmp_path, filed="2023-11-01")
    [row] = store.documents("sec:1")
    assert row.accession == "0000000001-23-000001"
    assert row.sha256 == hashlib.sha256(HTML).hexdigest()
    assert row.fetched_on == "2026-10-21"


def test_filings_never_go_stale_so_an_old_cache_entry_is_not_refetched(tmp_path):
    def forbidden(url, headers):
        raise AssertionError("downloaded again")

    _, doc = _stored(tmp_path, cache_date="2020-01-01",
                     fetcher_kw={"transport": forbidden, "user_agent": "t"})
    assert doc.fetched_on == "2020-01-01"


def test_two_urls_without_an_accession_never_overwrite_each_other(tmp_path):
    a, b = b"<p>first</p>", b"<p>second</p>"
    urls = ["https://x.example/one/index.html", "https://x.example/two/index.html"]
    cache = tmp_path / "cache"
    for u, body in zip(urls, (a, b), strict=True):
        seed_cache(cache, u, body, "2026-10-21")
    store = Store(":memory:")
    store.upsert_company(Company("sec:1", "Acme"))
    fetcher = CachedFetcher(cache, offline=True)
    docs = [store_document(store, fetcher, tmp_path / "docs", company_id="sec:1", kind="web",
                           url=u, accession=None, filed=None) for u in urls]
    assert docs[0].raw_path != docs[1].raw_path
    assert Path(docs[0].raw_path).read_bytes() == a and Path(docs[1].raw_path).read_bytes() == b


@pytest.mark.parametrize("accession", ["../../evil", "a/b", "..\\..\\x", "/abs/path", ".", "...",
                                       "a/../../b", "%2e%2e%2f"])
def test_separators_can_never_pass_into_a_folder_name(tmp_path, accession):
    _, doc = _stored(tmp_path, accession=accession)
    folder = Path(doc.raw_path).parent
    assert folder.parent == (tmp_path / "docs" / "sec_1")
    assert "/" not in folder.name and "\\" not in folder.name and folder.name not in {".", ".."}


def test_long_names_are_truncated_and_hashed_and_still_distinct(tmp_path):
    one, two = "x" * 400, "x" * 399 + "y"
    _, d1 = _stored(tmp_path / "1", accession=one)
    _, d2 = _stored(tmp_path / "2", accession=two)
    n1, n2 = Path(d1.raw_path).parent.name, Path(d2.raw_path).parent.name
    assert len(n1) <= 100 and n1 != n2


@pytest.mark.parametrize("reserved", ["CON", "nul", "COM1", "lpt9", "aux.txt", "PRN"])
def test_windows_reserved_names_are_neutralised(tmp_path, reserved):
    _, doc = _stored(tmp_path, accession=reserved)
    assert Path(doc.raw_path).parent.name.split(".")[0].upper() != reserved.split(".")[0].upper()


def test_a_url_ending_in_dots_still_gets_a_file_name(tmp_path):
    _, doc = _stored(tmp_path, url="https://x.example/dir/..")
    assert Path(doc.raw_path).is_file() and Path(doc.raw_path).name == "document"


def test_an_oversized_document_is_an_error_and_writes_nothing(tmp_path, monkeypatch):
    import valor.documents as documents

    monkeypatch.setattr(documents, "MAX_DOCUMENT_BYTES", 10)
    with pytest.raises(DocumentTooLarge):
        _stored(tmp_path)
    assert not (tmp_path / "docs").exists()


def test_a_title_outside_the_head_is_dropped_too():
    assert lines_of("<title>Tit</title><p>x</p>") == ["x"]


@pytest.mark.parametrize("accession", ["trailing.", "dots..", "x. "])
def test_names_never_end_in_a_dot(tmp_path, accession):
    _, doc = _stored(tmp_path, accession=accession)
    assert not Path(doc.raw_path).parent.name.endswith(".")


# ---- fix round 2 -----------------------------------------------------------------------------

def test_control_characters_do_not_crash_the_extraction():
    out = html_to_text(b"<html><body><p>a\x01b\x0cc\x0b</p><div>d\x7f</div></body></html>")
    assert out.splitlines() == ["ab c", "d"]
    assert html_to_text(b"<p>tab\tnew\nline\r</p>").splitlines() == ["tab new", "line"]


def test_nesting_beyond_the_parser_limit_is_an_explicit_error():
    html = b"<div>" * 2100 + b"text" + b"</div>" * 2100 + b"<p>END MARKER</p>"
    with pytest.raises(DocumentTooDeep):
        html_to_text(html)
    assert issubclass(DocumentTooDeep, DocumentTooLarge)
    assert lines_of("<div>" * 1000 + "x" + "</div>" * 1000) == ["x"]


@pytest.mark.parametrize("company_id", ["../x", "CON", "a/b", "..", "x" * 300])
def test_company_ids_are_sanitised_too(tmp_path, company_id):
    _, doc = _stored(tmp_path, company_id=company_id)
    folder = Path(doc.raw_path).parent
    assert folder.parent.parent == tmp_path / "docs"
    assert folder.parent.name not in {".", ".."} and len(folder.parent.name) <= 100
    assert folder.parent.name.split(".")[0].upper() != "CON"


# ---- fix round 3 -----------------------------------------------------------------------------

@pytest.mark.parametrize("ref", ["&#1;", "&#12;", "&#x1f;", "&#xB;", "&#xFFFE;", "&#xffff;",
                                 "&#127;", "￾"])
def test_references_to_control_characters_do_not_crash(ref):
    out = html_to_text(f"<p>a{ref}b</p><div>c</div>".encode())
    assert out.splitlines()[-1] == "c" and out.splitlines()[0].startswith("a")


@pytest.mark.parametrize("raw", ["\x0b", "\x0c", "\x1c", "\x1f", "&#12;", "&#xB;", "&#31;"])
def test_line_and_form_separators_become_a_space(raw):
    assert html_to_text(f"<p>Total{raw}Revenue</p>".encode()).splitlines() == ["Total Revenue"]


@pytest.mark.parametrize("raw, want", [("\x00", "ab"), ("\x01", "ab"), ("\x08", "ab"),
                                       ("\x0e", "ab"), ("\x1b", "ab"), ("\x7f", "ab")])
def test_other_controls_are_dropped(raw, want):
    assert html_to_text(f"<p>a{raw}b</p>".encode()) == want + "\n"


@pytest.mark.parametrize("codec, bom", [("utf-16-le", b"\xff\xfe"), ("utf-16-be", b"\xfe\xff"),
                                        ("utf-32-le", b"\xff\xfe\x00\x00"),
                                        ("utf-32-be", b"\x00\x00\xfe\xff")])
def test_a_bom_document_is_decoded_not_garbled(codec, bom):
    raw = bom + "<p>It’s ok — yes</p>".encode(codec)
    assert html_to_text(raw) == "It's ok - yes\n"


def test_any_depth_complaint_from_the_parser_is_too_deep(monkeypatch):
    import valor.documents as documents

    class Entry:
        level, message = 0, "Excessive depth in document: 2048"

    class Parser:
        error_log = [Entry()]

    monkeypatch.setattr(documents.lxml_html, "HTMLParser", lambda **kw: Parser())
    monkeypatch.setattr(documents.lxml_html, "fromstring",
                        lambda text, parser: documents.lxml_html.document_fromstring("<p>x</p>"))
    with pytest.raises(DocumentTooDeep):
        html_to_text(b"<p>x</p>")
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_instance.py tests/test_documents.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.sec.instance'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/sec/instance.py`:

```python
"""Company-extension facts from a filing's inline XBRL.

``companyfacts`` only carries the standard taxonomies, so a line a company tagged with its own
concept would look merely absent. This reads the filing's primary document (inline XBRL)
and returns the numeric, non-dimensional facts that use a company namespace.

Three outcomes, never blurred together:

* the document holds no inline XBRL at all: ``([], False)``;
* it holds inline XBRL that cannot be read completely (too large, truncated, over libxml2's
  limits, malformed): ``UnscannableDocument`` with the reason - a partial list is never returned
  as if it were complete;
* it is read, but some facts could not be: those are listed in ``InlineScan.unread`` with the
  concept and the reason; the reader never guesses a number.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, localcontext

from lxml import etree

from valor.sec.facts import STANDARD_NAMESPACE_ROOTS, STANDARD_PREFIXES, RawFact
from valor.text_encoding import bom_codec

IX_NAMESPACES = ("http://www.xbrl.org/2013/inlineXBRL", "http://www.xbrl.org/2008/inlineXBRL")
XBRLI = "http://www.xbrl.org/2003/instance"
ISO4217 = "http://www.xbrl.org/2003/iso4217"
XSI_NIL = "{http://www.w3.org/2001/XMLSchema-instance}nil"
# Memory cost: lxml holds the whole tree, roughly 10-15x the document (about 1.6 GB for a
# 100 MB document of 700 000 facts, measured), so 200 MB can need 3 GB or more. Real primary
# documents are a few MB; on a small machine lower this.
MAX_DOCUMENT_BYTES = 200_000_000
MAX_SCALE = 30

_ZERO_FORMATS = frozenset({"zerodash", "fixedzero"})
_WORD_FORMATS = frozenset({"numwordsen"})
_NS_MARK = re.compile(b"|".join(re.escape(ns.encode()) for ns in IX_NAMESPACES))


class UnscannableDocument(ValueError):
    """The document has inline XBRL but cannot be read completely; ``reason`` says why."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class UnreadFact:
    concept: str
    reason: str  # a short code, optionally ``code:detail``


@dataclass(frozen=True)
class InlineScan:
    facts: list[RawFact]
    has_inline: bool
    unread: list[UnreadFact] = field(default_factory=list)


class _Unread(Exception):
    pass


def _q(ns: str, name: str) -> str:
    return f"{{{ns}}}{name}"


def _measure(el: etree._Element) -> str:
    text = (el.text or "").strip()
    prefix, _, local = text.rpartition(":")
    ns = el.nsmap.get(prefix) if prefix else None
    if ns is None and prefix in ("xbrli", "iso4217"):
        return local  # the prefix is not declared in the document: trust the conventional one
    return local if ns in (XBRLI, ISO4217) else text


def _units(root: etree._Element) -> dict[str, str]:
    """Unit id -> "USD", "shares", "USD/shares"...; ``_BAD`` for a repeated id or odd shape."""
    units: dict[str, str] = {}
    for unit in root.iter(_q(XBRLI, "unit")):
        uid = unit.get("id", "")
        shape = _unit_shape(unit)
        units[uid] = _BAD if uid in units or shape is None else shape
    return units


def _unit_shape(unit: etree._Element) -> str | None:
    measure, divide = _q(XBRLI, "measure"), unit.find(_q(XBRLI, "divide"))
    if divide is None:
        found = unit.findall(measure)
        return _measure(found[0]) if len(found) == 1 else None
    num = divide.findall(f"{_q(XBRLI, 'unitNumerator')}/{measure}")
    den = divide.findall(f"{_q(XBRLI, 'unitDenominator')}/{measure}")
    return f"{_measure(num[0])}/{_measure(den[0])}" if len(num) == len(den) == 1 else None


_DIMENSIONAL = "dimensional"
_BAD = "bad"


def _contexts(root: etree._Element) -> dict[str, tuple[date | None, date] | str]:
    """Context id -> (start or None, end); ``_DIMENSIONAL`` or ``_BAD`` for the unusable ones."""
    out: dict[str, tuple[date | None, date] | str] = {}
    for ctx in root.iter(_q(XBRLI, "context")):
        cid = ctx.get("id", "")
        if cid in out:  # a repeated id: which one a fact means is unknowable
            out[cid] = _BAD
            continue
        if (ctx.find(f".//{_q(XBRLI, 'segment')}") is not None
                or ctx.find(f".//{_q(XBRLI, 'scenario')}") is not None):
            out[cid] = _DIMENSIONAL  # not a line of the consolidated statements
            continue
        period = ctx.find(_q(XBRLI, "period"))
        try:
            if period is None:
                raise ValueError("no period")
            instant = period.find(_q(XBRLI, "instant"))
            if instant is not None:
                out[cid] = (None, date.fromisoformat((instant.text or "").strip()))
                continue
            s, e = period.find(_q(XBRLI, "startDate")), period.find(_q(XBRLI, "endDate"))
            if s is None or e is None:
                raise ValueError("no dates")
            out[cid] = (date.fromisoformat((s.text or "").strip()),
                        date.fromisoformat((e.text or "").strip()))
        except ValueError:
            out[cid] = _BAD
    return out


def _scale(text: str | None) -> int:
    text = (text or "0").strip() or "0"
    if not re.fullmatch(r"-?[0-9]{1,6}", text) or abs(int(text)) > MAX_SCALE:
        raise _Unread("bad_scale")
    return int(text)


# format -> (thousands separator or None, decimal separator); the ixt names without "-"
_FORMATS = {
    "": (None, "."), "numdotdecimal": (",", "."), "numcommadot": (",", "."),
    "numspacedot": (" ", "."), "numcommadecimal": (".", ","), "numdotcomma": (".", ","),
    "numspacecomma": (" ", ","),
}
_EMPTY = ("", "-", "\u2014", "\u2013")
_ZERO_TEXT = re.compile("[-\u2014\u2013]*|0+(?:[.,]0+)?")
_GROUPS: dict[tuple[str | None, str], re.Pattern[str]] = {}


def _shape(group: str | None, decimal: str) -> re.Pattern[str]:
    """ASCII digits only, thousands groups of exactly three after a first group of 1-3."""
    if (group, decimal) not in _GROUPS:
        whole = rf"[0-9]{{1,3}}(?:{re.escape(group)}[0-9]{{3}})*|[0-9]+" if group else "[0-9]+"
        frac = rf"{re.escape(decimal)}[0-9]+"
        _GROUPS[(group, decimal)] = re.compile(rf"(?:{whole})(?:{frac})?|{frac}")
    return _GROUPS[(group, decimal)]


# Registry 4 (the hyphenated names): the lexical pattern is ``[, \u00a0 0-9]*(\.[ \u00a0 0-9]+)?``
# (``.`` and ``,`` swapped for the comma-decimal one); the value is the text without separators.
# The unhyphenated ixt v3 names follow their own patterns (``_V3``); the rest go through ``_FORMATS``.
_LAX = {
    "num-dot-decimal": re.compile("[, \u00a00-9]*(?:\\.[ \u00a00-9]+)?", re.ASCII),
    "num-comma-decimal": re.compile("[. \u00a00-9]*(?:,[ \u00a00-9]+)?", re.ASCII),
}
# ixt v3 (REC 2015-02-26): thousands separators are optional per group, groups of three enforced.
_SEP_DOT, _SEP_COMMA = "[, \u00a0]", "[. \u00a0]"
_V3 = {
    "numdotdecimal": (re.compile(
        rf"[0-9]{{1,3}}(?:{_SEP_DOT}?[0-9]{{3}})*(?:\.[0-9]+)?", re.ASCII), ".", _SEP_DOT),
    "numcommadecimal": (re.compile(
        rf"[0-9]{{1,3}}(?:{_SEP_COMMA}?[0-9]{{3}})*(?:,[0-9]+)?", re.ASCII), ",", _SEP_COMMA),
    "numdotdecimalin": (re.compile(
        rf"[0-9]{{1,3}}|(?:[0-9]{{1,2}}{_SEP_DOT})?(?:[0-9]{{2}}{_SEP_DOT})*[0-9]{{3}}"
        r"(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?", re.ASCII), ".", _SEP_DOT),
}
_LAX_VALUE = re.compile(r"(?=[0-9]|\.[0-9])[0-9]*(?:\.[0-9]+)?", re.ASCII)


def _number(raw: str, fmt: str, scale: int, negative: bool) -> Decimal:
    name = fmt.split(":")[-1].lower()
    key = name.replace("-", "")
    text = raw.replace("\u200b", "").strip()
    squeezed = "".join(text.split())
    if key in _ZERO_FORMATS:  # the transform ignores the text; we still refuse a text that is not zero
        if not _ZERO_TEXT.fullmatch(squeezed):
            raise _Unread("bad_zero")
        value = Decimal(0)
    else:
        if key in _WORD_FORMATS:
            raise _Unread("words_format")
        if key not in _FORMATS and name not in _V3:
            raise _Unread(f"unknown_format:{fmt}")
        if squeezed in _EMPTY:
            raise _Unread("empty_value")
        group, decimal = _FORMATS.get(key, (None, "."))
        if name in _V3:
            shape, decimal, seps = _V3[name]
            if not shape.fullmatch(text):
                raise _Unread("bad_number")
            value = Decimal(re.sub(seps, "", text).replace(decimal, "."))
        elif name in _LAX:
            if not _LAX[name].fullmatch(text):
                raise _Unread("bad_number")
            digits = re.sub("[, \u00a0]" if decimal == "." else "[. \u00a0]", "", text)
            if not _LAX_VALUE.fullmatch(digits.replace(decimal, ".")):
                raise _Unread("bad_number")
            value = Decimal(digits.replace(decimal, "."))
        else:
            if group == " ":  # NBSP, thin space... all count as the separator; other formats
                text = re.sub(r"\s+", " ", text)  # have none, so interior whitespace fails
            if not _shape(group, decimal).fullmatch(text):
                raise _Unread("bad_number")
            value = Decimal(text.replace(group or "\0", "").replace(decimal, "."))
    with localcontext() as ctx:
        ctx.prec = len(value.as_tuple().digits) + MAX_SCALE + 5  # exact: no digit is rounded
        value = value.scaleb(scale)
    return -value if negative else value


def _is_standard(node: etree._Element, name: str) -> bool:
    prefix = name.split(":", 1)[0]
    ns = node.nsmap.get(prefix)
    if ns is None:
        return prefix in STANDARD_PREFIXES
    return ns.startswith(STANDARD_NAMESPACE_ROOTS)


def looks_like_inline_xbrl(html: bytes) -> bool:
    """True when the document declares the inline XBRL namespace (whatever its prefix)."""
    codec = bom_codec(html)
    if codec:  # UTF-16/32 with a BOM: the byte search would never match
        html = html.decode(codec, errors="replace").encode()
    return _NS_MARK.search(html) is not None


# Untrusted input: no entity expansion, no network, no huge_tree (libxml2 keeps its limits)
# and no recovery, so any limit hit or malformation is an error instead of a quiet truncation.
INLINE_PARSER_OPTIONS = {"resolve_entities": False, "no_network": True}


def parse_inline_document(html: bytes) -> etree._Element:
    """The one strict parse of an inline XBRL document: ``scan_inline`` reads with it and the
    golden capture checks a real filing with it, so a filing refused here is refused there."""
    if codec := bom_codec(html):  # lxml would need the declaration to match: say so instead
        raise UnscannableDocument(f"unsupported_encoding:{codec}")
    if len(html) > MAX_DOCUMENT_BYTES:
        raise UnscannableDocument(f"too_large:{len(html)} bytes")
    try:
        return etree.fromstring(html, etree.XMLParser(**INLINE_PARSER_OPTIONS))
    except etree.XMLSyntaxError as exc:
        raise UnscannableDocument(f"xml_error:{exc}"[:300]) from exc


def scan_inline(html: bytes, *, accession: str, form: str, filed: date,
                include_standard: bool = False) -> InlineScan:
    """Extension facts of one document, plus what could not be read (see the module doc).

    ``include_standard`` also returns the facts of the standard taxonomies: the engine never
    needs them (``companyfacts`` has them) but a test can check this parser's scale, sign and
    number formats against the figures the SEC publishes for the same filing.

    A document that declares the inline namespace but has no ``ix:nonFraction`` (only text
    blocks, say) has no numeric facts to read, so it reports ``has_inline`` False.
    """
    if not looks_like_inline_xbrl(html):
        return InlineScan([], False)
    root = parse_inline_document(html)
    nodes = [n for ns in IX_NAMESPACES for n in root.iter(_q(ns, "nonFraction"))]
    if not nodes:
        return InlineScan([], False)
    units, contexts = _units(root), _contexts(root)
    facts: list[RawFact] = []
    unread: list[UnreadFact] = []
    for node in nodes:
        name = node.get("name", "")
        try:
            if ":" not in name:
                raise _Unread("unqualified_name")
            if not include_standard and _is_standard(node, name):
                continue
            if node.get(XSI_NIL, "").strip() in ("true", "1"):
                if "".join(node.itertext()).strip():
                    raise _Unread("nil_with_content")  # the schema forbids it: do not pick a side
                continue  # declared valueless: nothing to read, nothing lost
            ctx = contexts.get(node.get("contextRef", ""))
            if ctx == _DIMENSIONAL:
                continue
            if ctx is None:
                raise _Unread("unknown_context")
            if ctx == _BAD:
                raise _Unread("bad_context")
            unit = units.get(node.get("unitRef", ""))
            if unit is None:
                raise _Unread("unknown_unit")
            if unit == _BAD:
                raise _Unread("bad_unit")
            value = _number("".join(node.itertext()), node.get("format", ""),
                            _scale(node.get("scale")), node.get("sign") == "-")
        except _Unread as why:
            unread.append(UnreadFact(name, str(why)))
            continue
        start, end = ctx  # type: ignore[misc]
        facts.append(RawFact(name, unit, start, end, value, accession, form, filed, None, None))
    return InlineScan(facts, True, unread)


def parse_inline_facts(html: bytes, *, accession: str, form: str, filed: date,
                       include_standard: bool = False) -> tuple[list[RawFact], bool]:
    """Return (extension facts, document_has_inline_xbrl); see ``scan_inline`` for the rest."""
    scan = scan_inline(html, accession=accession, form=form, filed=filed,
                       include_standard=include_standard)
    return scan.facts, scan.has_inline
```

Fichero `src/valor/text_encoding.py`:

```python
"""Byte-order marks: shared by the document reader and the inline XBRL reader."""

from __future__ import annotations

_BOMS = ((b"\xff\xfe\x00\x00", "utf-32"), (b"\x00\x00\xfe\xff", "utf-32"),
         (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16"))


def bom_codec(raw: bytes) -> str | None:
    """The codec of a UTF-16/32 byte-order mark, if the document starts with one."""
    return next((codec for bom, codec in _BOMS if raw.startswith(bom)), None)
```

Fichero `src/valor/documents.py`:

```python
"""Primary documents of filings, stored with a normalised text for later citation checks."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from pathlib import Path

from lxml import etree
from lxml import html as lxml_html

from valor.http import CachedFetcher
from valor.store import Document, Store
from valor.text_encoding import bom_codec

# Memory cost: the parsed tree is roughly 10-15x the document, so the cap can need several GB.
MAX_DOCUMENT_BYTES = 200_000_000
MAX_NAME = 100
_BLOCK = frozenset({
    "p", "div", "br", "hr", "tr", "li", "table", "h1", "h2", "h3", "h4", "h5", "h6", "section",
    "article", "ul", "ol", "dl", "dt", "dd", "caption", "pre", "center", "blockquote", "main",
    "footer", "header", "address", "nav", "aside", "figure", "figcaption", "form", "fieldset",
})
_DROPPED = ("script", "style", "head", "noscript", "title", "ix:header")
# Not representable in the tree (assigning them raises ValueError): form/line separators read as
# a space, the other C0 controls, DEL and the U+FFFE/U+FFFF non-characters are dropped.
_SEPARATORS = re.compile("[\x0b\x0c\x1c-\x1f]")
_CONTROLS = re.compile("[\x00-\x08\x0e-\x1b\x7f\ufffe\uffff]")
_RESERVED = re.compile(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?", re.IGNORECASE)
_FOLD = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'", "\u2032": "'", "\u00b4": "'",
    "\u02bc": "'", "\u2039": "'", "\u203a": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"', "\u2033": '"', "\u00ab": '"',
    "\u00bb": '"',
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-",
    "\u00a0": " ", "\u2009": " ", "\u202f": " ", "\u200b": "", "\u00ad": "", "\u2026": "...",
})


class DocumentTooLarge(ValueError):
    """The document is over ``MAX_DOCUMENT_BYTES``: failing is better than a truncated text."""


class DocumentTooDeep(DocumentTooLarge):
    """Nested beyond what the parser can follow even with ``huge_tree`` (2048 levels)."""


def fold_typography(text: str) -> str:
    """Curly quotes, dashes, ellipsis and odd spaces to plain ASCII; accents composed (NFC)."""
    return unicodedata.normalize("NFC", text).translate(_FOLD)


def normalise_for_match(text: str) -> str:
    """The one normalisation applied to BOTH a quote and a stored text before comparing."""
    return re.sub(r"\s+", " ", fold_typography(text)).strip().casefold()


def _clean(text: str | None) -> str | None:
    return None if text is None else _CONTROLS.sub("", _SEPARATORS.sub(" ", text))


def _decode(raw: bytes) -> str:
    codec = bom_codec(raw)
    if codec:
        text = raw.decode(codec, errors="replace")
    else:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
    text = _clean(text) or ""
    return re.sub(r"^\s*<\?xml[^>]*\?>", "", text)  # lxml refuses str input that declares an encoding


def _hidden(el: etree._Element) -> bool:
    style = re.sub(r"\s+", "", el.get("style") or "").lower()
    return "display:none" in style


def html_to_text(raw: bytes) -> str:
    """Readable text, one block per line, without scripts, styles or inline-XBRL headers."""
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise DocumentTooLarge(f"{len(raw)} bytes")
    text = _decode(raw)
    if not text.strip():
        return ""
    try:
        # huge_tree: otherwise libxml2 silently drops everything after a 10 MB text node or
        # past 256 nested levels, and a genuine quote from that part would look absent. HTML has
        # no entity expansion, so this opens no XXE or entity-bomb vector.
        parser = lxml_html.HTMLParser(huge_tree=True)
        doc = lxml_html.fromstring(text, parser=parser)
    except etree.ParserError:  # comments or a doctype only: no document
        return ""
    for entry in parser.error_log:
        deep = "depth" in entry.message  # whatever the level libxml2 gives it in this version
        if deep or entry.level == etree.ErrorLevels.FATAL:  # the parser stopped: text incomplete
            raise (DocumentTooDeep if deep else DocumentTooLarge)(entry.message)
    for el in doc.iter():  # numeric references (&#12;, &#xFFFE;) only appear after parsing
        el.tail = _clean(el.tail)  # also after a comment or an instruction
        if isinstance(el.tag, str):
            el.text = _clean(el.text)
    for bad in [el for el in doc.iter() if isinstance(el.tag, str)
                and (el.tag.lower() in _DROPPED or _hidden(el))]:
        parent = bad.getparent()
        if parent is None:
            continue
        if bad.tail:  # keep the text that follows the removed element
            prev = bad.getprevious()
            if prev is not None:
                prev.tail = (prev.tail or "") + bad.tail
            else:
                parent.text = (parent.text or "") + bad.tail
        parent.remove(bad)
    for el in doc.iter():
        if not isinstance(el.tag, str):
            continue
        tag = el.tag.lower()
        if tag in _BLOCK:  # a break before and after, so nested blocks never glue their text
            el.text = "\n" + (el.text or "")
            el.tail = "\n" + (el.tail or "")
        elif tag in ("td", "th"):
            el.tail = " " + (el.tail or "")
    lines = (re.sub(r"[ \t\r\f\v]+", " ", fold_typography(line)).strip()
             for line in doc.text_content().split("\n"))
    return "\n".join(line for line in lines if line) + "\n"


def _safe_name(text: str, fallback: str) -> str:
    """One path component: no separators, never "." / "..", no Windows device name, bounded."""
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", text).lstrip(".").rstrip(".") or fallback
    if _RESERVED.fullmatch(name):
        name = f"_{name}"
    if len(name) > MAX_NAME:
        name = f"{name[:MAX_NAME - 13]}-{hashlib.sha256(text.encode()).hexdigest()[:12]}"
    return name


def store_document(
    store: Store, fetcher: CachedFetcher, docs_dir: Path, *, company_id: str, kind: str,
    url: str, accession: str | None, filed: str | None, created: list[Path] | None = None,
) -> Document:
    """Fetch (never stale: filings are immutable), keep the raw bytes and the normalised text.

    ``created`` collects every folder and file this call newly made (not the ones it found), so a
    caller that has to undo its run removes exactly those and never what someone else wrote."""
    got = fetcher.get(url, max_age_days=None)
    text = html_to_text(got.body)  # may raise before anything is written
    # Without an accession the URL names the folder, so two documents never share (and overwrite) it.
    bucket = accession if accession else f"doc-{hashlib.sha256(url.encode()).hexdigest()[:12]}"
    folder = docs_dir / _safe_name(company_id, "company") / _safe_name(bucket, "doc")
    if created is not None:
        missing = [d for d in (folder, *folder.parents) if not d.exists()][::-1]  # outermost first
        created.extend(d for d in missing if d == docs_dir or docs_dir in d.parents)
    folder.mkdir(parents=True, exist_ok=True)
    stem = _safe_name(url.rsplit("/", 1)[-1], "document")
    raw_path, text_path = folder / stem, folder / f"{stem}.txt"
    if created is not None:
        created.extend(f for f in (raw_path, text_path) if not f.exists())
    raw_path.write_bytes(got.body)
    text_path.write_text(text, encoding="utf-8")
    doc = Document(
        url=url, company_id=company_id, kind=kind, raw_path=str(raw_path),
        text_path=str(text_path), sha256=hashlib.sha256(got.body).hexdigest(),
        fetched_on=got.fetched_on.isoformat(), accession=accession, filed=filed,
    )
    store.upsert_document(doc)
    return doc
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_instance.py tests/test_documents.py -q
.venv/bin/ruff check .
```

Esperado: `267 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/sec/instance.py src/valor/documents.py src/valor/text_encoding.py tests/test_instance.py tests/test_documents.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: inline XBRL extension scan and normalised document text"
```

### Task 17: Orquestación y línea de comandos

Es la primera tarea en la que algo se puede **usar**. Pruebas de punta a punta sobre Acme en modo `offline`: `fetch` guarda cifras y documentos y dice la ejecución; `accounts` devuelve valores con su marca y su concepto; `gaps` lista lo no etiquetado, lo no comprobado y las extensiones sin mapear; el flujo de override (se aplica en el siguiente `fetch` con marca `J`, la `semantic` se ve en la cifra y en el listado, el signo por omisión sigue la línea, `remove` devuelve las cifras a `missing:no_mapping` y deja la fila marcada, y `override approve` ya no existe); **una override cuyo efecto es nulo lo dice** (en el informe del `fetch`, con una nota, y en `gaps`) en vez de afirmar que se aplicó, y una override sobre una línea en conflicto la resuelve; **`BRK.B` funciona de punta a punta** (`fetch`, `accounts`, `gaps`, `override`, también con la otra clase, `BRK.A`); una empresa financiera se detiene antes de producir ninguna cifra y un emisor que solo etiqueta en IFRS sale `out_of_scope`, no «empresa sin datos»; una consulta ambigua se lista y no se resuelve; un historial corto se dice y no se rellena; los 10-Q se guardan aparte de los diez años.

**Review Focus 3, 4, 5 y 6**: un registrante sin informe anual da `no_annual_reports` sin guardar nada; una entrada de caché truncada (`tickers`, `submissions` o `companyfacts`), una carga con otra forma, unos hechos sin ningún importe monetario y una base de datos de un programa más nuevo son errores JSON claros —nunca un traceback— y no dejan nada a medias; una página de archivo ilegible es una nota `source_unavailable` y el `fetch` sigue; repetir `fetch` no duplica; y un split posterior al último informe anual aparece en el informe de la ejecución y en las cifras por acción.

**Arrastres de revisiones anteriores** (cada uno con su prueba): una override sobre una línea que no existe da `OverrideError`, no un `KeyError`; un `SourceRefused` detiene las peticiones de documentos y deja el resto como `source_unavailable`; el lector de inline XBRL usa `scan_inline` y un documento ilegible, demasiado grande o demasiado anidado es `unscannable:<motivo>` (nunca `no_inline_xbrl`), con los hechos no leídos nombrados en las notas y en `gaps`; `label_collisions`, `currency_tie` y `gate_unchecked` salen en las notas y en `gaps`; el `ValueError` de las cifras intermedias sale como `NormaliseError`; un `fetch` fallido de una empresa nueva no deja nada (ni su fila); `skipped_years` no es un fallo de identidad; y las marcas `R` (corregida por un informe posterior), `G` (puerta de minoritarios sin comprobar) y `S` (base por acción desconocida) se ven junto a la cifra, con una leyenda al pie de `--table`. Revisión: un `fetch` es una sola transacción (`Store.atomic()`; los ficheros nuevos de `documents/` se borran si falla), así que uno fallido deja la empresa como estaba o no deja nada; el User-Agent nunca sale en ninguna salida (se recorta, se rechaza si trae caracteres de control y todo mensaje de error pasa por `redact`); `--years` es un entero de 1 a 100 (un error de uso sale con código 1, el 2 sigue siendo «ambigua»); un ticker guardado ambiguo sale como `ambiguous` con código 2; un error inesperado es una línea JSON redactada (`VALOR_DEBUG=1` da el rastro); y una ventana sin documento, un documento no descargable y las puertas sin comprobar de las cifras intermedias se dicen. `check_integrity` (Task 15) borra ahora la marca `official_inconsistent` de una pasada anterior antes de volver a comprobar.

**Files:**
- Create: `src/valor/marks.py`, `src/valor/pipeline.py`, `src/valor/cli.py`
- Modify (revisión de la tarea, ya reflejado en las secciones 7, 8, 14, 15 y 16 de este plan): `src/valor/store.py` (`Store.atomic()` con `BEGIN IMMEDIATE`, `Store.committed`, el mensaje de «otro valor está escribiendo», `AmbiguousCompany`), `src/valor/http.py` y `src/valor/redact.py` (el texto de error de la descarga sale sin el User-Agent), `src/valor/documents.py` (`store_document(..., created=)` anota lo que crea), `src/valor/config.py` (el User-Agent se recorta y rechaza caracteres de control sin repetirlos), `src/valor/interim.py` (`InterimFault`), `src/valor/integrity.py` (`_unmarked`), `src/valor/documents.py` y `src/valor/sec/instance.py` (`text_encoding.py`)
- Test: `tests/test_pipeline_cli.py`

**Interfaces:**
- Consumes: `Store`, `Company` (7); `CachedFetcher`, `FetchError` (8); `load_us_gaap` (9); `SecClient`, `CompanyMatch`, `parse_companyfacts`, `document_url`, `is_financial_sic`, `UnsupportedQuery` (10); `build_year_labels` (11); `add_override`, `remove_override`, `get_override`, `overrides_for`, `OverrideError`, `override_effects` (12); `normalise`, `extension_gaps`, `NormaliseError` (14); `check_integrity` (15); `parse_inline_facts`, `store_document` (16).
- Produces: `valor find|fetch|accounts|gaps|override|status` y `valor override remove <id>` (entrada `valor.cli:main(argv=None, env=None) -> int`); `override` acepta `--semantic` y `--sign 1|-1`; `fetch_sec(store, client, fetcher, docs_dir, chart, mapping, cik, *, years=12) -> FetchReport` (con `share_count_check`, `interim` y `overrides`: cada override activa con las cifras que cambió o el motivo de que no cambiara ninguna); `OutOfScope`, `NoAnnualReports`; `mark(fact) -> '✓' | '✓!' | '—'` más las letras E, J, R, G, S que dicen lo que la cifra lleva (`legend(marks)` explica solo las que salen; `--table` la imprime al final). `accounts` devuelve `history` y `share_count_check` (y `--table` avisa si no es `ok`); `gaps` devuelve `identities_passed`, las extensiones sin mapear, `also_reported_not_used` (los valores que una cifra no usó: rango menor o condición), `interim_unavailable_or_disputed` y las overrides (también las retiradas) con `figures` y `effect` (`applied`, `no_effect`, `inactive`, `removed`). Códigos de salida 0/1/2/3; un error de uso de la línea de comandos sale como JSON `{"error": "usage"}` con código 1 (el 2 está reservado a «ambigua»).

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_pipeline_cli.py`:

```python
import json
import re
from decimal import Decimal
from pathlib import Path

import pytest

from valor.cli import main
from valor.http import cache_key, seed_cache
from valor.model import Fact, Flag, Source, Status
from valor.sec.client import URL_FACTS, URL_SUBMISSIONS, URL_TICKERS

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


@pytest.fixture
def env(tmp_path):
    seed_acme(tmp_path / "data" / "cache")
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    out = capsys.readouterr().out
    return code, (json.loads(out) if out.lstrip().startswith(("{", "[")) else out)


def test_find_resolves_a_ticker_and_reports_scope(capsys, env):
    code, out = run(capsys, env, "find", "acme")
    assert code == 0 and out["ambiguous"] is False
    [c] = out["candidates"]
    assert (c["cik"], c["sic"], c["in_scope"]) == ("0000999999", "3571", True)


def test_fetch_stores_figures_and_documents_and_reports_the_run(capsys, env):
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "5")
    assert code == 0
    assert rep["fiscal_years"] == [2017, 2018, 2019, 2020, 2021]
    assert rep["currency"] == "USD" and rep["documents"] == 3
    assert rep["extension_scan"] == {a: "ok" for a in rep["extension_scan"]} and len(
        rep["extension_scan"]) == 3
    assert rep["inconsistent_years"] == [] and rep["restated_years"] == []
    assert rep["counts"]["official"] > 0 and rep["counts"]["missing"] > 0


def test_accounts_returns_hand_checked_values_with_marks(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "5")
    code, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    assert code == 0 and acc["fiscal_years"] == [2019, 2020, 2021]
    lines = {line["line_item"]: line for line in acc["lines"]}
    rev = lines["revenue"]["values"]
    assert [Decimal(rev[y]["value"]) for y in ("2019", "2020", "2021")] == [
        Decimal(100_000_000), Decimal(110_000_000), Decimal(120_000_000)]
    assert rev["2021"]["mark"] == "✓" and rev["2021"]["concept"] == "us-gaap:Revenues"
    assert Decimal(lines["capex_ppe"]["values"]["2021"]["value"]) == Decimal(-8_000_000)
    assert lines["gross_profit"]["values"]["2020"]["period_end"] == "2020-09-30"
    assert lines["total_assets"]["values"]["2021"]["value"] == "560000000"


def test_accounts_table_is_human_readable(capsys, env):
    run(capsys, env, "fetch", "ACME")
    code, out = run(capsys, env, "accounts", "ACME", "--years", "3", "--table")
    assert code == 0 and "Revenue" in out and "120.0 ✓" in out


def test_gaps_lists_unmapped_extensions_and_what_could_not_be_checked(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, gaps = run(capsys, env, "gaps", "ACME")
    assert code == 0
    assert [g["concept"] for g in gaps["unmapped_extensions"]] == ["acme:SubscriptionRevenue"]
    assert "gross_profit" not in gaps["not_tagged_by_line"]
    assert "ebit" in gaps["not_tagged_by_line"]
    checked = {r["identity"] for r in gaps["identities_not_checked_or_failed"]}
    assert "cf_net_change" in checked  # net change in cash is not tagged: not checked
    # and what did hold is said too, so a golden test can tell 'passed' from 'never ran'
    assert 2021 in gaps["identities_passed"]["bs_balance"]
    assert "cf_net_change" not in gaps["identities_passed"]


def test_unbalanced_balance_sheet_is_official_inconsistent_end_to_end(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", break_balance=True)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["inconsistent_years"] == [2021]
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    assets = next(line for line in acc["lines"] if line["line_item"] == "total_assets")
    assert assets["values"]["2021"]["mark"] == "✓!"
    assert assets["values"]["2021"]["value"] == "560000000"  # kept
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["official_inconsistent"] == [
        {"fiscal_year": 2021, "failed_identities": ["bs_liabilities_equity_no_minorities"]}]


ARGS = ["--from", "2019-01-01", "--to", "2021-12-31", "--reason", "Extension of the filing"]


def ebit_2021(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    return next(line for line in acc["lines"] if line["line_item"] == "ebit")["values"]["2021"]


def test_an_override_applies_at_the_next_fetch_marks_its_figures_and_is_listed(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, created = run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS)
    assert code == 0 and created["removed_at"] is None and created["semantic"] is False
    assert "undo with `valor override remove" in created["next"]
    ebit = ebit_2021(capsys, env)
    assert (ebit["value"], ebit["mark"], ebit["flags"]) == ("33000000", "✓J", ["judgement"])
    assert ebit["detail"] == {"override_id": created["id"], "override_semantic": False}
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["unmapped_extensions"] == []
    [listed] = gaps["overrides"]
    assert (listed["reason"], listed["semantic"], listed["sign"]) == (
        "Extension of the filing", False, 1)


def test_a_semantic_override_is_flagged_on_the_figure_and_in_the_listing(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS, "--semantic")
    assert ebit_2021(capsys, env)["detail"]["override_semantic"] is True
    assert run(capsys, env, "gaps", "ACME")[1]["overrides"][0]["semantic"] is True


def test_removing_an_override_puts_its_figures_back_to_missing_no_mapping(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, created = run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS)
    assert ebit_2021(capsys, env)["value"] == "33000000"

    code, gone = run(capsys, env, "override", "remove", str(created["id"]))
    assert code == 0 and gone["removed_at"] is not None
    # what `next` promises is what happens: the mapped value, or no_mapping if nothing maps it
    assert "revert to the mapped value, or to missing:no_mapping if no mapped concept is reported" \
        in gone["next"]
    ebit = ebit_2021(capsys, env)
    assert (ebit["status"], ebit["reason"], ebit["value"]) == ("missing", "no_mapping", None)
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert [g["concept"] for g in gaps["unmapped_extensions"]] == ["acme:SubscriptionRevenue"]
    assert gaps["overrides"][0]["removed_at"] is not None  # kept on record, marked

    code, err = run(capsys, env, "override", "remove", str(created["id"]))
    assert code == 1 and err["error"] == "override" and "already removed" in err["message"]
    code, err = run(capsys, env, "override", "remove", "x")
    assert code == 1 and err["error"] == "usage"


def test_the_approval_step_no_longer_exists(capsys, env):
    code, err = run(capsys, env, "override", "approve", "1", "--non-interactive")
    assert code == 1 and err["error"] == "usage"  # a usage error is JSON on stdout, never exit 2
    code, err = run(capsys, env, "override", "approve", "1")  # parsed as a company named "approve"
    assert code == 1 and err["error"] == "usage"


def test_the_sign_of_an_override_defaults_to_the_lines_convention_and_can_be_forced(
        capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, capex = run(capsys, env, "override", "ACME", "acme:Capex", "capex_ppe", *ARGS)
    _, revenue = run(capsys, env, "override", "ACME", "acme:Sales", "revenue", *ARGS)
    _, forced = run(capsys, env, "override", "ACME", "acme:Spend", "capex_ppe", *ARGS,
                    "--sign", "1")
    assert (capex["sign"], revenue["sign"], forced["sign"]) == (-1, 1, 1)


def test_financial_company_stops_before_producing_any_figure(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", sic="6021")
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "ACME")
    assert code == 3 and err["error"] == "out_of_scope" and "financial company" in err["message"]
    code, status = run(capsys, env, "status")
    assert status["companies"] == []


def test_ambiguous_company_is_listed_not_resolved(capsys, tmp_path):
    from factories import seed_tickers
    seed_tickers(tmp_path / "data" / "cache", [(1, "AAA", "Holdings One"), (2, "BBB", "Holdings Two")])
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "holdings")
    assert code == 2 and err["error"] == "ambiguous" and len(err["candidates"]) == 2


def test_unfetched_company_and_offline_miss_are_clean_errors(capsys, env):
    code, err = run(capsys, env, "accounts", "ACME")
    assert code == 1 and err["error"] == "not_fetched"
    code, err = run(capsys, env, "find", "ES0148396007")
    assert code == 1 and err["error"] == "unsupported_query"


def test_status_lists_fetched_companies(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, status = run(capsys, env, "status")
    [c] = status["companies"]
    assert (c["ticker"], c["fiscal_years"]) == ("ACME", [2019, 2020, 2021])


def test_status_does_not_list_years_the_company_has_no_filing_for(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "12")  # far more than the three years it has
    _, status = run(capsys, env, "status")
    [c] = status["companies"]
    assert c["fiscal_years"] == [2019, 2020, 2021]


def test_a_second_fetch_replaces_the_figures_instead_of_doubling_them(capsys, env):
    _, first = run(capsys, env, "fetch", "ACME", "--years", "3")
    _, second = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert first["facts"] == second["facts"] and second["facts"] > 0
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    assert len({line["line_item"] for line in acc["lines"]}) == len(acc["lines"])


def test_a_registrant_without_annual_reports_is_a_clean_error(capsys, tmp_path):
    from factories import (
        ACME_CIK,
        facts_payload,
        seed_sec,
        seed_tickers,
    )

    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "NEWC", "Newco Inc")])
    q_only = [{"concept": "Revenues", "unit": "USD", "start": "2026-04-01", "end": "2026-06-30",
               "val": 5, "accn": "0000999999-26-000001", "fy": 2026, "fp": "Q2",
               "form": "10-Q", "filed": "2026-08-01"}]
    seed_sec(cache, cik=ACME_CIK, name="Newco Inc", ticker="NEWC", sic="7372",
             facts=facts_payload(ACME_CIK, "Newco Inc", q_only), filings=[])
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "NEWC")
    assert code == 1 and err["error"] == "no_annual_reports"
    _, status = run(capsys, env, "status")
    assert status["companies"] == []


def test_a_company_can_be_fetched_and_read_by_its_cik(capsys, env):
    code, rep = run(capsys, env, "fetch", "999999", "--years", "3")
    assert code == 0 and rep["fiscal_years"] == [2019, 2020, 2021]
    code, acc = run(capsys, env, "accounts", "999999", "--years", "3")
    assert code == 0 and acc["ticker"] == "ACME"


def test_an_ifrs_registrant_is_out_of_scope_not_an_empty_company(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "FORE", "Foreign Plc")])
    rows = [dict(taxonomy="ifrs-full", concept="Revenue", unit="EUR", start="2020-01-01",
                 end="2020-12-31", val=5, accn="0000999999-21-000009", fy=2020, form="20-F",
                 filed="2021-03-01")]
    seed_sec(cache, cik=ACME_CIK, name="Foreign Plc", ticker="FORE", sic="3571",
             facts=facts_payload(ACME_CIK, "Foreign Plc", rows), filings=[])
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "FORE")
    assert code == 3 and err["error"] == "out_of_scope" and "IFRS" in err["message"]
    assert run(capsys, env, "status")[1]["companies"] == []


def test_an_unreadable_archive_page_is_a_note_in_the_run_not_a_failure(capsys, tmp_path):
    from factories import acme_rows
    cache = tmp_path / "data" / "cache"
    seed_acme(cache)
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", acme_rows()), filings=ACME_FILINGS,
             archive={"CIK0000999999-submissions-001.json": None})
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0 and any(n.startswith("source_unavailable:") and "submissions-001" in n
                             for n in rep["notes"])


def truncate(cache_dir: Path, url: str) -> None:
    body = cache_dir / f"{cache_key(url)}.body"
    body.write_bytes(body.read_bytes()[: len(body.read_bytes()) // 2])


@pytest.mark.parametrize("url", [URL_TICKERS, URL_SUBMISSIONS.format(cik="0000999999"),
                                 URL_FACTS.format(cik="0000999999")], ids=["tickers", "submissions",
                                                                           "companyfacts"])
def test_a_truncated_cache_entry_is_a_clean_error_that_names_the_entry_to_delete(
        capsys, env, tmp_path, url):
    truncate(tmp_path / "data" / "cache", url)
    code, err = run(capsys, env, "fetch", "ACME")
    assert code == 1 and err["error"] == "fetch"
    assert url in err["message"] and "cache entry" in err["message"]
    assert run(capsys, env, "status")[1]["companies"] == []  # nothing half-stored


def test_a_payload_of_the_wrong_shape_is_a_clean_error_too(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "ACME", "Acme Corp")])
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571", filings=ACME_FILINGS,
             facts=b'{"entityName":"x","facts":{"us-gaap":{"Revenues":{"units":{"USD":[{"end":'
                   b'"2021-09-30"}]}}}}}')
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "ACME")
    assert code == 1 and err["error"] == "fetch" and "unusable" in err["message"]


def test_facts_without_any_monetary_amount_are_a_clean_error(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "ACME", "Acme Corp")])
    rows = [dict(concept="WeightedAverageNumberOfDilutedSharesOutstanding", unit="shares",
                 start="2020-10-01", end="2021-09-30", val=5, accn="0000999999-21-000001",
                 fy=2021, filed="2021-11-01")]
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=ACME_FILINGS)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "ACME")
    assert code == 1 and err["error"] == "normalise" and "currency" in err["message"]
    assert run(capsys, env, "status")[1]["companies"] == []  # a failed first fetch leaves no trace


def test_a_database_from_a_newer_program_is_a_clean_error(capsys, env, tmp_path):
    import sqlite3
    raw = sqlite3.connect(tmp_path / "data" / "valor.sqlite")
    raw.execute("PRAGMA user_version = 99")
    raw.close()
    code, err = run(capsys, env, "status")
    assert code == 1 and err["error"] == "store" and "newer valor" in err["message"]


def test_a_split_after_the_last_annual_report_shows_in_the_run_and_the_per_share_lines(
        capsys, tmp_path):
    from factories import acme_rows
    rows = acme_rows() + [
        dict(concept="EarningsPerShareDiluted", unit="USD/shares", start="2020-10-01",
             end="2021-09-30", val="1.20", accn="0000999999-21-000001", fy=2021, filed="2021-11-01"),
        dict(taxonomy="dei", concept="EntityCommonStockSharesOutstanding", unit="shares",
             end="2021-10-20", val=100, accn="0000999999-21-000001", fy=2021, filed="2021-11-01"),
        dict(taxonomy="dei", concept="EntityCommonStockSharesOutstanding", unit="shares",
             end="2022-04-20", val=400, accn="0000999999-22-000007", fy=2022, fp="Q2",
             form="10-Q", filed="2022-05-01")]
    cache = tmp_path / "data" / "cache"
    seed_acme(cache)
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=ACME_FILINGS)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0 and rep["share_count_check"] == "jump"
    assert any("split_adjustment_unknown" in n for n in rep["notes"])
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    eps = next(line for line in acc["lines"] if line["line_item"] == "eps_diluted")["values"]["2021"]
    assert (eps["status"], eps["reason"], eps["value"]) == ("missing", "split_adjustment_unknown",
                                                            None)


def test_interim_reports_are_kept_beside_the_ten_years_never_inside_them(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", interim=True)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    _, report = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert report["interim"]["latest_period_end"] == "2022-06-30"
    assert report["interim"]["months_to_date"] == [3, 9] and report["interim"]["fiscal_year"] == 2022
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    assert acc["fiscal_years"] == [2019, 2020, 2021]  # no fiscal 2022 column from a 10-Q
    revenue = next(line for line in acc["lines"] if line["line_item"] == "revenue")
    assert revenue["values"]["2021"]["value"] == "120000000"
    from valor.cli import build_context
    from valor.config import load_config
    ctx = build_context(load_config(env, Path(env["VALOR_DATA_DIR"]) / "no-config.toml"))
    try:
        interim = ctx.store.facts("sec:0000999999", interim=True)
    finally:
        ctx.store.close()
    assert {(f.period_start, f.period_end) for f in interim if f.line_item == "revenue"} == {
        ("2021-10-01", "2021-12-31"), ("2020-10-01", "2020-12-31"), ("2022-04-01", "2022-06-30"),
        ("2021-10-01", "2022-06-30"), ("2021-04-01", "2021-06-30"), ("2020-10-01", "2021-06-30")}
    assert all(Flag.INTERIM in f.flags for f in interim)


def test_without_an_interim_report_the_run_says_so(capsys, env):
    _, report = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert report["interim"] == {
        "figures": 0, "note": "no interim report after the last annual report"}


def test_a_short_history_is_said_not_padded(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "12")
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "12")
    assert acc["history"] == {"requested": 12, "with_data": 3, "first": 2019, "short": True}
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    assert acc["history"]["short"] is False


# ---- ranked concepts, overrides that must show their effect, tickers -----------------------


def lease_2021(capsys, env):
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    return next(line for line in acc["lines"] if line["line_item"] == "lease_current")["values"]["2021"]


@pytest.fixture
def env_lease(tmp_path):
    seed_acme(tmp_path / "data" / "cache", lease_conflict=True)
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def test_an_override_on_a_line_in_conflict_resolves_it_and_the_report_says_so(capsys, env_lease):
    run(capsys, env_lease, "fetch", "ACME", "--years", "3")
    assert lease_2021(capsys, env_lease)["value"] is None  # equal-rank synonyms disagree
    _, created = run(capsys, env_lease, "override", "ACME", "us-gaap:FinanceLeaseLiabilityCurrent",
                     "lease_current", *ARGS)
    code, rep = run(capsys, env_lease, "fetch", "ACME", "--years", "3")
    [row] = rep["overrides"]
    assert (row["id"], row["effect"], row["figures"]) == (created["id"], "applied", 1)
    cell = lease_2021(capsys, env_lease)
    assert (cell["value"], cell["mark"]) == ("12000000", "✓J")
    _, gaps = run(capsys, env_lease, "gaps", "ACME")
    assert gaps["overrides"][0]["effect"] == "applied" and gaps["overrides"][0]["figures"] == 1


def test_an_override_that_changes_nothing_says_why_instead_of_claiming_it_applied(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    run(capsys, env, "override", "ACME", "acme:Typo", "ebit", *ARGS)
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    [row] = rep["overrides"]
    assert row["effect"] == "no_effect" and row["figures"] == 0 and "spelling" in row["why"]
    assert any("acme:Typo" in n and "no figure" in n for n in rep["notes"])
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["overrides"][0]["effect"] == "no_effect"


def test_a_label_key_override_is_stored_but_says_it_is_inactive(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, created = run(capsys, env, "override", "ACME", "Subscription revenue", "ebit", *ARGS)
    assert code == 0 and "plan 6" in created["next"] and "valor fetch" not in created["next"]
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["overrides"][0]["effect"] == "inactive"


def test_a_removed_override_reports_as_removed(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, created = run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS)
    run(capsys, env, "override", "remove", str(created["id"]))
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["overrides"][0]["effect"] == "removed"


def test_a_bad_date_is_an_override_error_not_a_traceback(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, err = run(capsys, env, "override", "ACME", "acme:X", "ebit", "--from", "2019-13-01",
                    "--to", "2021-12-31", "--reason", "x")
    assert code == 1 and err["error"] == "override" and "must be dates" in err["message"]


def test_values_a_figure_did_not_use_are_listed_in_gaps(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", lease_conflict=True)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert any(g["line_item"] == "lease_current" for g in gaps["unavailable_or_disputed"])
    assert gaps["also_reported_not_used"] == []  # a conflict has no winner to shadow anything


def test_the_table_says_when_the_split_check_could_not_be_made(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "accounts", "ACME", "--years", "3", "--table")
    assert "Per-share lines: split check not_available" in out


@pytest.fixture
def env_brk(tmp_path):
    seed_acme(tmp_path / "data" / "cache", ticker="BRK-B", extra_tickers=("BRK-A",))
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


@pytest.mark.parametrize("spelling", ["BRK.B", "brk b", "BRK/B", "BRK-B", "brk-a", "BRK.A"])
def test_a_dotted_ticker_works_in_every_command_after_the_fetch(capsys, env_brk, spelling):
    code, rep = run(capsys, env_brk, "fetch", "BRK.B", "--years", "3")
    assert code == 0 and rep["fiscal_years"] == [2019, 2020, 2021]
    code, acc = run(capsys, env_brk, "accounts", spelling, "--years", "3")
    assert code == 0 and acc["fiscal_years"] == [2019, 2020, 2021]
    code, gaps = run(capsys, env_brk, "gaps", spelling)
    assert code == 0 and gaps["company"] == "Acme Corp"
    code, created = run(capsys, env_brk, "override", spelling, "acme:SubscriptionRevenue", "ebit",
                        *ARGS)
    assert code == 0 and created["company_id"] == "sec:0000999999"
    code, again = run(capsys, env_brk, "fetch", spelling, "--years", "3")
    assert code == 0 and again["overrides"][0]["effect"] == "applied"


# ---- additions carried from the reviews of tasks 9-16 ---------------------------------------


def test_an_override_on_an_unknown_chart_line_is_an_override_error_not_a_traceback(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, err = run(capsys, env, "override", "ACME", "acme:X", "no_such_line", *ARGS)
    assert code == 1 and err["error"] == "override" and "unknown chart line" in err["message"]


def reseed_document(tmp_path, year, body):
    seed_cache(tmp_path / "data" / "cache", acme_document_url(year), body, "2026-10-21")


def test_a_refusal_stops_the_document_requests_and_records_the_rest_as_unavailable(tmp_path):
    from datetime import date

    from valor.chart import load_us_gaap
    from valor.http import CachedFetcher
    from valor.pipeline import fetch_sec
    from valor.sec.client import SecClient
    from valor.store import Store

    cache = tmp_path / "cache"
    seed_acme(cache)
    for year in (2019, 2020, 2021):  # the documents are not cached: every one would be requested
        for suffix in (".body", ".meta.json"):
            (cache / f"{cache_key(acme_document_url(year))}{suffix}").unlink()
    calls: list[str] = []

    def refuse(url, headers):
        calls.append(url)
        return 403, b""

    fetcher = CachedFetcher(cache, user_agent="Test Agent test@example.com", min_interval=0,
                            transport=refuse, today=lambda: date(2026, 10, 21))
    chart, mapping = load_us_gaap()
    store = Store(tmp_path / "valor.sqlite")
    try:
        report = fetch_sec(store, SecClient(fetcher), fetcher, tmp_path / "docs", chart, mapping,
                           "0000999999", years=3)
    finally:
        store.close()
    assert len(calls) == 1  # the refusal ended the loop: no further request
    assert report.documents == 0 and report.facts > 0
    assert set(report.extension_scan) == set(ACCN.values())
    assert all(v.startswith("source_unavailable:") for v in report.extension_scan.values())
    assert sum("not requested" in v for v in report.extension_scan.values()) == 2
    assert any("refused" in n for n in report.notes)


def test_an_inline_document_that_cannot_be_read_is_unscannable_never_no_inline_xbrl(
        capsys, env, tmp_path):
    reseed_document(tmp_path, 2021, acme_html(2021)[:-20])  # cut off: not well-formed XML
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0 and rep["documents"] == 3
    assert rep["extension_scan"][ACCN[2021]].startswith("unscannable:xml_error")
    assert rep["extension_scan"][ACCN[2020]] == "ok"
    assert any("could not be scanned" in n for n in rep["notes"])
    assert not any("no inline XBRL" in n for n in rep["notes"])


def test_a_document_over_the_size_limit_is_unscannable_and_not_stored(
        capsys, env, monkeypatch):
    monkeypatch.setattr("valor.documents.MAX_DOCUMENT_BYTES", 100)
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0 and rep["documents"] == 0
    assert all(v.startswith("unscannable:too_large") for v in rep["extension_scan"].values())


def test_a_document_nested_too_deep_is_unscannable(capsys, env, monkeypatch):
    from valor.documents import DocumentTooDeep

    def too_deep(*args, **kwargs):
        raise DocumentTooDeep("depth 3000")

    monkeypatch.setattr("valor.pipeline.store_document", too_deep)
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0
    assert all(v == "unscannable:too_deep:depth 3000" for v in rep["extension_scan"].values())


def test_inline_facts_that_could_not_be_read_are_named_in_the_run_and_in_gaps(
        capsys, env, tmp_path):
    odd = (b'<ix:nonFraction name="acme:Odd" contextRef="NOPE" unitRef="usd">1</ix:nonFraction>'
           b"</p>")
    reseed_document(tmp_path, 2021, acme_html(2021).replace(b"</p>", odd))
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert any("acme:Odd" in n and "unknown_context" in n for n in rep["notes"])
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["unread_inline_facts"] == [
        {"concept": "acme:Odd", "reason": "unknown_context", "document": ACCN[2021]}]


def own_revenue_rows(*extra):
    return [dict(concept="Revenues", unit="USD", start="2020-10-01", end="2021-09-30", val=5,
                 accn=ACCN[2021], fy=2021, filed=FILED[2021]), *extra]


def seed_rows(tmp_path, rows):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "ACME", "Acme Corp")])
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=ACME_FILINGS)
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def test_two_period_ends_sharing_a_fiscal_year_label_are_named_in_the_run_and_in_gaps(
        capsys, tmp_path):
    from factories import acme_rows
    rows = [dict(r, fy=2021) if r["accn"] == ACCN[2020] else r for r in acme_rows()]
    env = seed_rows(tmp_path, rows)
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0
    assert any("2021" in n and "2020-09-30" in n and "2021-09-30" in n and "label" in n
               for n in rep["notes"])
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["label_collisions"] == {"2021": ["2020-09-30", "2021-09-30"]}


def test_a_reporting_currency_decided_by_a_tie_is_said(capsys, tmp_path):
    env = seed_rows(tmp_path, own_revenue_rows(
        dict(concept="Revenues", unit="EUR", start="2020-10-01", end="2021-09-30", val=5,
             accn=ACCN[2021], fy=2021, filed=FILED[2021])))
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "1")
    assert code == 0 and rep["currency"] == "EUR"
    assert any("tie" in n and "EUR" in n and "USD" in n for n in rep["notes"])
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["currency_tie"] == ["EUR", "USD"]


def test_a_profit_whose_minorities_gate_was_not_checked_is_marked_and_listed(capsys, tmp_path):
    env = seed_rows(tmp_path, own_revenue_rows(
        dict(concept="NetIncomeLoss", unit="USD", start="2020-10-01", end="2021-09-30", val=3,
             accn=ACCN[2021], fy=2021, filed=FILED[2021])))
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "1")
    assert any("net_profit" in n and "not checked" in n for n in rep["notes"])
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "1")
    profit = next(line for line in acc["lines"] if line["line_item"] == "net_profit")
    assert profit["values"]["2021"]["mark"] == "✓G"
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["gate_unchecked"] == [
        {"line_item": "net_profit", "fiscal_year": 2021, "gates": ["us-gaap:MinorityInterest"]}]


def test_the_gate_note_names_the_interim_period_not_just_its_end():
    from valor.pipeline import gate_unchecked_note
    note = gate_unchecked_note([
        {"line_item": "net_profit", "fiscal_year": 2025, "period_start": "2024-12-29",
         "period_end": "2025-03-29", "months": 3, "interim": True, "gates": ["g"]},
        {"line_item": "net_profit", "fiscal_year": 2025, "period_start": "2024-09-29",
         "period_end": "2025-03-29", "months": 6, "interim": True, "gates": ["g"]},
        {"line_item": "net_profit", "fiscal_year": 2021, "gates": ["g"]}])
    assert "net_profit 2024-12-29..2025-03-29 (interim, 3 months)" in note
    assert "net_profit 2024-09-29..2025-03-29 (interim, 6 months)" in note
    assert note.endswith("net_profit 2021")


def test_a_fault_in_the_interim_figures_is_a_clean_error_and_stores_nothing(
        capsys, env, monkeypatch):
    from valor.interim import InterimFault

    def boom(*args, **kwargs):
        raise InterimFault("balance: a selection without a chosen value")

    monkeypatch.setattr("valor.normalise.interim_figures", boom)
    code, err = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1 and err["error"] == "normalise"
    assert "interim" in err["message"] and "a selection without a chosen value" in err["message"]
    assert "fault of the program" in err["message"]
    assert run(capsys, env, "status")[1]["companies"] == []


def test_a_year_no_filing_reports_is_not_an_identity_failure_in_gaps(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "5")  # 2017 and 2018 predate every report
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert all(r["identity"] != "skipped_years" for r in gaps["identities_not_checked_or_failed"])
    assert "skipped_years" not in gaps["identities_passed"]


# ---- marks ---------------------------------------------------------------------------------


def fact_with(*, flags=(), detail=None, status=Status.OFFICIAL):
    return Fact("sec:1", "revenue", 2021, "2021-09-30", Source.SEC_XBRL, status,
                value=Decimal(1), flags=flags, detail=detail or {})


@pytest.mark.parametrize("fact, expected", [
    (fact_with(), "✓"),
    (fact_with(status=Status.OFFICIAL_INCONSISTENT), "✓!"),
    (fact_with(flags=(Flag.JUDGEMENT,)), "✓J"),
    (fact_with(flags=(Flag.ESTIMATE, Flag.JUDGEMENT)), "✓EJ"),
    (fact_with(flags=(Flag.RESTATED,)), "✓R"),
    (fact_with(detail={"gate_unchecked": ["us-gaap:MinorityInterest"]}), "✓G"),
    (fact_with(detail={"original_basis_unknown": True}), "✓S"),
    (fact_with(detail={"history": [{"value": None, "basis_unknown": True}]}), "✓S"),
    (fact_with(flags=(Flag.JUDGEMENT, Flag.RESTATED),
               detail={"gate_unchecked": ["x"], "original_basis_unknown": True}), "✓JRGS"),
    (fact_with(detail={"history": [{"value": "1"}, {"value": "2"},
                                   {"value": None, "basis_unknown": True}]}), "✓S"),
    (fact_with(detail={"history": [{"value": "1"}]}), "✓"),
], ids=["plain", "inconsistent", "judgement", "estimate+judgement", "restated", "gate",
        "original-basis", "history-basis", "all", "history-unknown-in-a-later-entry",
        "history-without-unknown-basis"])
def test_a_mark_shows_every_caveat_a_figure_carries(fact, expected):
    from valor.marks import mark
    assert mark(fact) == expected


def test_a_figure_without_a_value_has_no_mark():
    from valor.marks import mark
    missing = Fact("sec:1", "revenue", 2021, "2021-09-30", Source.SEC_XBRL, Status.MISSING,
                   reason="not_tagged", detail={"gate_unchecked": ["x"]})
    assert mark(missing) == "—"


def test_the_table_ends_with_a_legend_of_the_marks_it_shows(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, out = run(capsys, env, "accounts", "ACME", "--years", "3", "--table")
    last = out.rstrip("\n").splitlines()[-1]
    assert last.startswith("Marks: ✓ official XBRL") and "— no value" in last
    assert "judgement" not in last and "S " not in last
    run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, out = run(capsys, env, "accounts", "ACME", "--years", "3", "--table")
    assert "J judgement" in out.rstrip("\n").splitlines()[-1]


def test_the_s_mark_is_explained_as_a_per_share_basis_not_a_source_level():
    from valor.marks import legend
    line = legend(["✓S", "✓!", "✓RG", "—"])
    assert "S per-share basis" in line and "R restated" in line and "G minorities" in line
    assert "✓! official, its statement fails an identity" in line


# ---- the User-Agent never reaches an output; every error is JSON ---------------------------

UA = "Zed Quux zed.quux@corp.example"


def online_env(tmp_path, ua=UA + "\r\n"):
    seed_acme(tmp_path / "data" / "cache")
    for url in (URL_TICKERS,):  # an empty cache entry makes the (fake) network the only way on
        for suffix in (".body", ".meta.json"):
            (tmp_path / "data" / "cache" / f"{cache_key(url)}{suffix}").unlink()
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_SEC_USER_AGENT": ua,
            "VALOR_OFFLINE": "0"}


def with_transport(monkeypatch, transport):
    import functools

    from valor.http import CachedFetcher
    monkeypatch.setattr("valor.cli.CachedFetcher",
                        functools.partial(CachedFetcher, transport=transport, min_interval=0))


def test_a_transport_error_that_echoes_the_user_agent_is_redacted_in_the_output(
        capsys, tmp_path, monkeypatch):
    from valor.http import FetchError

    def leaky(url, headers):
        raise FetchError(f"{url}: Illegal header value {headers['User-Agent']!r} "
                         f"(also {headers['User-Agent'].encode('unicode_escape').decode()})")

    with_transport(monkeypatch, leaky)
    code, err = run(capsys, online_env(tmp_path), "fetch", "ACME")
    text = json.dumps(err)
    assert code == 1 and err["error"] == "fetch" and "<redacted>" in err["message"]
    assert "quux" not in text.lower() and "corp.example" not in text and "Zed" not in text


def test_the_user_agent_sent_is_the_stripped_one(capsys, tmp_path, monkeypatch):
    seen = []

    def spy(url, headers):
        seen.append(headers["User-Agent"])
        return 404, b""

    with_transport(monkeypatch, spy)
    run(capsys, online_env(tmp_path), "fetch", "ACME")
    assert seen == [UA]


def test_any_email_looking_token_in_an_error_is_redacted(capsys, tmp_path, monkeypatch):
    from valor.http import FetchError

    def odd(url, headers):
        raise FetchError("the server said: contact someone.else@other.example for help")

    with_transport(monkeypatch, odd)
    _, err = run(capsys, online_env(tmp_path), "fetch", "ACME")
    assert "other.example" not in err["message"] and "<redacted>" in err["message"]


def test_a_user_agent_with_a_control_character_is_a_config_error_that_does_not_echo_it(
        capsys, tmp_path):
    env = online_env(tmp_path, ua="Zed\x00 Quux zed.quux@corp.example")
    code, err = run(capsys, env, "fetch", "ACME")
    assert code == 1 and err["error"] == "config" and "control character" in err["message"]
    assert "quux" not in json.dumps(err).lower()


def test_a_hundred_years_is_allowed_and_each_command_has_its_own_default(capsys, env):
    from valor.cli import build_parser
    assert run(capsys, env, "fetch", "ACME", "--years", "100")[0] == 0
    assert run(capsys, env, "accounts", "ACME", "--years", "100")[0] == 0
    parser = build_parser()
    assert parser.parse_args(["fetch", "ACME"]).years == 12
    assert parser.parse_args(["accounts", "ACME"]).years == 10


@pytest.mark.parametrize("years", ["0", "-1", "abc", "101", "2.5"])
@pytest.mark.parametrize("command", ["fetch", "accounts"])
def test_years_must_be_a_whole_number_from_one_to_a_hundred(capsys, env, command, years):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, before = run(capsys, env, "accounts", "ACME", "--years", "3")
    code, err = run(capsys, env, command, "ACME", "--years", years)
    assert code == 1 and err["error"] == "usage"  # never argparse's own exit code 2
    assert run(capsys, env, "accounts", "ACME", "--years", "3")[1] == before  # nothing deleted


@pytest.mark.parametrize("bad_id", ["\u00b2", "9" * 29, "1" * 5000, "-1", "1.5", "\u0661"],
                         ids=["superscript", "too-big", "5000-digits", "negative", "decimal",
                              "arabic-digit"])
def test_override_remove_with_an_odd_id_is_a_usage_error(capsys, env, bad_id):
    code, err = run(capsys, env, "override", "remove", bad_id)
    assert code == 1 and err["error"] == "usage"


def test_a_data_dir_that_is_a_file_is_a_clean_error(capsys, tmp_path):
    (tmp_path / "afile").write_text("x")
    code, err = run(capsys, {"VALOR_DATA_DIR": str(tmp_path / "afile"), "VALOR_OFFLINE": "1"},
                    "status")
    assert code == 1 and err["error"] == "io"


def test_a_documents_folder_that_cannot_be_written_is_a_clean_error_and_leaves_nothing(
        capsys, env, tmp_path):
    (tmp_path / "data" / "documents").write_text("in the way")
    code, err = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1 and err["error"] == "io"
    assert run(capsys, env, "status")[1]["companies"] == []


def test_a_database_that_is_not_one_is_a_clean_error(capsys, env, tmp_path):
    (tmp_path / "data" / "valor.sqlite").write_bytes(b"this is not a database" * 100)
    code, err = run(capsys, env, "status")
    assert code == 1 and err["error"] == "database"


def test_every_error_code_is_snake_case_and_names_a_kind_of_error_not_a_class():
    from valor.cli import ERROR_CODES
    code = re.compile(r"^[a-z]+(_[a-z]+)*$")
    assert ERROR_CODES and all(code.match(c) for c in ERROR_CODES.values())
    assert all(code.match(c) for c in ("usage", "ambiguous", "not_found", "not_fetched",
                                       "out_of_scope", "no_annual_reports", "internal"))


def test_a_corrupt_stored_detail_is_a_clean_error(capsys, env, tmp_path):
    import sqlite3
    run(capsys, env, "fetch", "ACME", "--years", "3")
    raw = sqlite3.connect(tmp_path / "data" / "valor.sqlite")
    raw.execute("UPDATE company SET detail = '{broken'")
    raw.commit()
    raw.close()
    code, err = run(capsys, env, "gaps", "ACME")
    assert code == 1 and err["error"] == "internal"


def test_an_unexpected_exception_is_one_redacted_json_line_unless_debugging(
        capsys, env, monkeypatch):
    def boom(ctx, args):
        raise RuntimeError("boom for a.person@host.example")

    monkeypatch.setattr("valor.cli.cmd_status", boom)
    code, err = run(capsys, env, "status")
    assert (code, err["error"]) == (1, "internal") and err["message"] == "boom for <redacted>"


@pytest.mark.parametrize("value", ["1", "true", "YES", "on"])
def test_debugging_prints_a_redacted_traceback_and_still_exits_1(capsys, env, monkeypatch, value):
    def boom(ctx, args):
        raise RuntimeError("boom for a.person@host.example")

    monkeypatch.setattr("valor.cli.cmd_status", boom)
    code = main(["status"], env={**env, "VALOR_DEBUG": value})
    out, err = capsys.readouterr()
    assert code == 1 and json.loads(out)["error"] == "internal"
    assert "Traceback" in err and "RuntimeError: boom for <redacted>" in err
    assert "host.example" not in err and "a.person" not in err


@pytest.mark.parametrize("value", ["0", "false", "no", "off", "", "maybe"])
def test_debugging_is_off_unless_the_value_says_yes(capsys, env, monkeypatch, value):
    def boom(ctx, args):
        raise RuntimeError("boom")

    monkeypatch.setattr("valor.cli.cmd_status", boom)
    code = main(["status"], env={**env, "VALOR_DEBUG": value})
    out, err = capsys.readouterr()
    assert code == 1 and json.loads(out)["error"] == "internal" and "Traceback" not in err


def test_an_ambiguous_stored_ticker_is_listed_with_exit_code_2(capsys, env, tmp_path):
    from valor.store import Company, Store
    store = Store(tmp_path / "data" / "valor.sqlite")
    store.upsert_company(Company("sec:1", "One Inc", ticker="DUP"))
    store.upsert_company(Company("sec:2", "Two Inc", ticker="DUP"))
    store.close()
    code, err = run(capsys, env, "accounts", "DUP")
    assert code == 2 and err["error"] == "ambiguous"
    assert {c["company_id"] for c in err["candidates"]} == {"sec:1", "sec:2"}


def test_the_cli_reads_its_config_only_from_the_isolated_home(capsys, env, tmp_path):
    cfg = Path.home() / ".config" / "valor"
    assert "pytest" in str(cfg)  # conftest made HOME a temp dir: check before writing anything
    cfg.mkdir(parents=True)
    (cfg / "config.toml").write_text("this is [not toml")
    code, err = run(capsys, {}, "status")
    assert code == 1 and err["error"] == "config"


def test_redact_leaves_our_own_text_alone_and_only_hides_plausible_secrets():
    from valor.cli import redact
    assert redact("SEC needs a User-Agent under ~/.config/valor/config.toml", ["a", "valor"]) == (
        "SEC needs a User-Agent under ~/.config/valor/config.toml")  # short, no "@": not a secret
    assert redact("sent by Zed Quux zed@x.io today", ["Zed Quux zed@x.io"]) == "sent by <redacted> today"
    assert redact("sent by abcdefgh today", ["abcdefgh"]) == "sent by <redacted> today"  # 8 chars
    assert redact("sent by abcdefg today", ["abcdefg"]) == "sent by abcdefg today"  # 7, no "@"
    assert redact("sent by a@b today", ["a@b"]) == "sent by <redacted> today"  # has an "@"
    assert redact("write to someone@host.example", []) == "write to <redacted>"


def test_the_missing_user_agent_message_keeps_its_example(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache")
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "0"}
    code, err = run(capsys, env, "fetch", "ACME")
    assert code == 1 and err["error"] == "config"
    assert '"Jane Doe' in err["message"] and "<redacted>" not in err["message"]


def test_a_second_writer_gets_a_clear_message_and_exit_1(capsys, env, tmp_path, monkeypatch):
    import sqlite3

    import valor.store as store_module
    run(capsys, env, "fetch", "ACME", "--years", "3")
    monkeypatch.setattr(store_module, "BUSY_TIMEOUT", 0.05)
    holder = sqlite3.connect(tmp_path / "data" / "valor.sqlite")
    holder.execute("BEGIN IMMEDIATE")  # another valor command is in the middle of a write
    before = tree(tmp_path)
    code, err = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1 and err["error"] == "store"
    assert "another valor command is writing; try again" in err["message"]
    code, err = run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS)
    assert code == 1 and "another valor command is writing" in err["message"]
    holder.rollback()
    holder.close()
    assert tree(tmp_path) == before
    assert run(capsys, env, "accounts", "ACME", "--years", "3")[0] == 0  # readers were never blocked


def test_a_document_error_that_carries_an_email_is_redacted_in_the_run_and_in_gaps(
        capsys, tmp_path, monkeypatch):
    import valor.pipeline as pipeline
    from valor.http import FetchError

    def leaky(*args, **kwargs):
        raise FetchError("the server wrote back to leaky.person@host.example")

    monkeypatch.setattr(pipeline, "store_document", leaky)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    seed_acme(tmp_path / "data" / "cache")
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0 and any(v.startswith("source_unavailable:") for v in rep["extension_scan"].values())
    _, gaps = run(capsys, env, "gaps", "ACME")
    for text in (json.dumps(rep), json.dumps(gaps)):
        assert "leaky" not in text and "host.example" not in text and "<redacted>" in text
    import sqlite3
    raw = sqlite3.connect(tmp_path / "data" / "valor.sqlite")
    stored = raw.execute("SELECT detail FROM company").fetchone()[0]
    raw.close()
    assert "host.example" not in stored


def test_the_legend_explains_the_n_mark_and_the_readme_lists_exactly_the_marks():
    from valor.marks import LEGEND, legend
    line = legend(["✓N"])
    assert "N not re-reported, under this line's concepts, by the latest filing that presents" in line
    assert "inside another line, or be tagged under another concept" in line
    readme = (Path(__file__).resolve().parent.parent / "README.md").read_text(encoding="utf-8")
    block = readme.split("Marks, as printed beside each figure", 1)[1].split("\n\n", 1)[0]
    listed = re.findall(r"`([^`]+)`", block.split("used):", 1)[1])
    assert [m for m in listed if m != "valor gaps"] == list(LEGEND)  # same marks, same order


def test_the_legend_of_nothing_is_nothing():
    from valor.marks import legend
    assert legend([]) == ""


# ---- a fetch is all or nothing ---------------------------------------------------------------

TABLES = ("company", "fact", "gap", "document", "override")


def snapshot(tmp_path):
    """Everything a fetch can touch: every table row and every file under documents/."""
    import hashlib
    import sqlite3
    db = sqlite3.connect(tmp_path / "data" / "valor.sqlite")
    rows = {t: db.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall() for t in TABLES}
    db.close()
    docs = tmp_path / "data" / "documents"
    files = {str(p.relative_to(docs)): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(docs.rglob("*")) if p.is_file()} if docs.is_dir() else {}
    return rows, files


def late_failure(monkeypatch):
    def boom(self, company_id, gaps):
        raise RuntimeError("the very last write failed")

    monkeypatch.setattr("valor.store.Store.replace_gaps", boom)


def test_a_failed_fetch_of_a_new_company_leaves_no_row_and_no_file(
        capsys, env, tmp_path, monkeypatch):
    late_failure(monkeypatch)  # after the documents, the figures and the company are written
    code, err = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1 and err["error"] == "internal"
    rows, files = snapshot(tmp_path)
    assert all(not r for r in rows.values()) and files == {}


@pytest.mark.parametrize("failure", ["late", "interim"])
def test_a_failed_fetch_of_a_stored_company_leaves_it_exactly_as_it_was(
        capsys, env, tmp_path, monkeypatch, failure):
    run(capsys, env, "fetch", "ACME", "--years", "1")  # one document on disk; two more to come
    before = snapshot(tmp_path)
    _, accounts = run(capsys, env, "accounts", "ACME", "--years", "3")
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert before[0]["company"] and len(before[1]) == 2  # a raw file and its text
    if failure == "late":
        late_failure(monkeypatch)
    else:
        from valor.interim import InterimFault

        def boom(*args, **kwargs):
            raise InterimFault("broken")

        monkeypatch.setattr("valor.normalise.interim_figures", boom)
    code, _ = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1
    assert snapshot(tmp_path) == before  # rows, the company's currency/detail, and the files
    assert run(capsys, env, "accounts", "ACME", "--years", "3")[1] == accounts
    assert run(capsys, env, "gaps", "ACME")[1] == gaps


def test_a_stored_company_keeps_its_old_documents_when_a_later_fetch_fails(
        capsys, env, tmp_path, monkeypatch):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    before = snapshot(tmp_path)
    late_failure(monkeypatch)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    assert snapshot(tmp_path) == before and len(before[1]) == 6


def tree(tmp_path):
    docs = tmp_path / "data" / "documents"
    return sorted(str(p.relative_to(docs)) for p in docs.rglob("*")) if docs.is_dir() else None


def test_a_failed_fetch_of_a_new_company_leaves_no_folder_either(
        capsys, env, tmp_path, monkeypatch):
    late_failure(monkeypatch)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    assert tree(tmp_path) is None  # not even the empty documents/ folder this run created


def test_a_failed_fetch_of_a_stored_company_leaves_its_folders_as_they_were(
        capsys, env, tmp_path, monkeypatch):
    run(capsys, env, "fetch", "ACME", "--years", "1")
    before = tree(tmp_path)
    late_failure(monkeypatch)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    assert tree(tmp_path) == before


def test_a_failed_fetch_never_deletes_what_another_fetch_wrote_meanwhile(
        capsys, env, tmp_path, monkeypatch):
    import valor.pipeline as pipeline

    real = pipeline.store_document
    docs = tmp_path / "data" / "documents"

    def with_a_neighbour(*args, **kwargs):
        done = real(*args, **kwargs)
        (docs / "sec:other" / "acc-1").mkdir(parents=True, exist_ok=True)  # a concurrent fetch
        (docs / "sec:other" / "acc-1" / "other.htm").write_text("theirs")
        return done

    monkeypatch.setattr(pipeline, "store_document", with_a_neighbour)
    late_failure(monkeypatch)
    code, _ = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1
    assert tree(tmp_path) == ["sec:other", "sec:other/acc-1", "sec:other/acc-1/other.htm"]


def test_a_failed_fetch_keeps_a_foreign_file_written_in_a_folder_it_made(
        capsys, env, tmp_path, monkeypatch):
    import valor.pipeline as pipeline

    real = pipeline.store_document
    docs = tmp_path / "data" / "documents"

    def with_a_neighbour(*args, **kwargs):
        done = real(*args, **kwargs)
        (Path(done.raw_path).parent / "theirs.htm").write_text("theirs")  # beside our own files
        return done

    monkeypatch.setattr(pipeline, "store_document", with_a_neighbour)
    late_failure(monkeypatch)
    code, _ = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1
    left = [p for p in docs.rglob("*") if p.is_file()]
    assert left and all(p.name == "theirs.htm" and p.read_text() == "theirs" for p in left)


def test_an_interrupted_fetch_cleans_up_too(capsys, env, tmp_path, monkeypatch):
    def interrupt(self, company_id, gaps):
        raise KeyboardInterrupt

    monkeypatch.setattr("valor.store.Store.replace_gaps", interrupt)
    with pytest.raises(KeyboardInterrupt):
        main(["fetch", "ACME", "--years", "3"], env=env)
    capsys.readouterr()
    rows, _ = snapshot(tmp_path)
    assert all(not r for r in rows.values()) and tree(tmp_path) is None


def test_a_fetch_that_committed_keeps_its_files_even_if_interrupted_right_after(
        capsys, env, tmp_path, monkeypatch):
    from contextlib import contextmanager

    import valor.pipeline as pipeline

    original_atomic = pipeline.Store.atomic

    @contextmanager
    def interrupting_atomic(self):
        with original_atomic(self):
            yield
        raise KeyboardInterrupt  # after the commit, before fetch_sec returns

    monkeypatch.setattr(pipeline.Store, "atomic", interrupting_atomic)
    with pytest.raises(KeyboardInterrupt):
        main(["fetch", "ACME", "--years", "3"], env=env)
    capsys.readouterr()
    rows, files = snapshot(tmp_path)
    assert rows["company"] and len(files) == 6


# ---- what the run says, end to end ---------------------------------------------------------


def seed_acme_facts(tmp_path, rows, **kw):
    """Acme with its documents, but with these companyfacts rows instead."""
    cache = tmp_path / "data" / "cache"
    seed_acme(cache)
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=kw.get("filings", ACME_FILINGS))
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def quarter(concept, val, *, start="2021-10-01", end="2021-12-31", taxonomy="us-gaap", unit="USD"):
    return dict(taxonomy=taxonomy, concept=concept, unit=unit, start=start, end=end, val=val,
                accn="0000999999-22-000001", fy=2022, fp="Q1", form="10-Q", filed="2022-02-01")


def test_an_interim_profit_whose_gate_was_not_checked_is_in_the_notes_and_in_gaps(
        capsys, tmp_path):
    from factories import acme_rows
    env = seed_acme_facts(tmp_path, acme_rows() + [quarter("NetIncomeLoss", 4)])
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert any("net_profit 2021-10-01..2021-12-31 (interim, 3 months)" in n
               and "not checked" in n for n in rep["notes"])
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["gate_unchecked"] == [{
        "line_item": "net_profit", "fiscal_year": 2022, "period_start": "2021-10-01",
        "period_end": "2021-12-31", "months": 3, "interim": True, "gates": ["us-gaap:MinorityInterest"]}]


def test_an_override_that_only_changes_interim_figures_is_applied_in_the_run_and_in_gaps(
        capsys, tmp_path):
    from factories import acme_rows
    env = seed_acme_facts(tmp_path, acme_rows() + [quarter("Revenues", 31_000_000)])
    run(capsys, env, "fetch", "ACME", "--years", "3")
    run(capsys, env, "override", "ACME", "us-gaap:Revenues", "ebit", "--from", "2021-10-01",
        "--to", "2021-12-31", "--reason", "only the quarter")  # no annual period end is in range
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    [row] = rep["overrides"]
    assert (row["effect"], row["figures"]) == ("applied", 1)
    [listed] = run(capsys, env, "gaps", "ACME")[1]["overrides"]
    assert (listed["effect"], listed["figures"]) == ("applied", 1)


def test_a_removed_override_is_not_listed_as_applied_in_the_run(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, created = run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS)
    run(capsys, env, "override", "remove", str(created["id"]))
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["overrides"] == []


def test_values_a_later_interim_figure_did_not_use_are_listed_in_gaps(capsys, tmp_path):
    from factories import acme_rows
    env = seed_acme_facts(tmp_path, acme_rows() + [
        quarter("Revenues", 31_000_000), quarter("SalesRevenueNet", 30_000_000)])
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, gaps = run(capsys, env, "gaps", "ACME")
    [row] = [g for g in gaps["also_reported_not_used"] if g["fiscal_year"] == 2022]
    assert row["line_item"] == "revenue" and row["also_reported"]


def test_the_interim_summary_names_the_months_of_the_latest_period_only(capsys, tmp_path):
    from factories import acme_interim_rows, acme_rows
    six = dict(quarter("Revenues", 60, start="2021-10-01", end="2022-03-31"),
               accn="0000999999-22-000002", fp="Q2", filed="2022-05-01")
    env = seed_acme_facts(tmp_path, acme_rows() + acme_interim_rows() + [six])
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["interim"]["months_to_date"] == [3, 9]  # the 6 months end earlier: not shown


def test_only_the_asked_number_of_annual_reports_is_fetched(capsys, env):
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "2")
    assert rep["fiscal_years"] == [2020, 2021] and rep["documents"] == 2
    assert set(rep["extension_scan"]) == {ACCN[2020], ACCN[2021]}


def test_a_filing_without_inline_xbrl_is_said(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", inline=False)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert set(rep["extension_scan"].values()) == {"no_inline_xbrl"}
    assert any("no inline XBRL" in n for n in rep["notes"])


def test_more_unread_inline_facts_than_the_notes_show_are_counted(capsys, env, tmp_path):
    odd = "".join(f'<ix:nonFraction name="acme:Odd{i}" contextRef="NOPE" unitRef="usd">1'
                  "</ix:nonFraction>" for i in range(12))
    reseed_document(tmp_path, 2021, acme_html(2021).replace(b"</p>", odd.encode() + b"</p>"))
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert sum("inline fact acme:Odd" in n for n in rep["notes"]) == 10
    assert any("and 2 more inline facts" in n for n in rep["notes"])
    assert len(run(capsys, env, "gaps", "ACME")[1]["unread_inline_facts"]) == 12


def test_a_refusal_note_counts_the_documents_it_did_not_request(tmp_path):
    from datetime import date

    from valor.chart import load_us_gaap
    from valor.http import CachedFetcher
    from valor.pipeline import fetch_sec
    from valor.sec.client import SecClient
    from valor.store import Store

    cache = tmp_path / "cache"
    seed_acme(cache)
    for year in (2019, 2020, 2021):
        for suffix in (".body", ".meta.json"):
            (cache / f"{cache_key(acme_document_url(year))}{suffix}").unlink()
    fetcher = CachedFetcher(cache, user_agent="Test Agent test@example.com", min_interval=0,
                            transport=lambda url, headers: (429, b""),
                            today=lambda: date(2026, 10, 21))
    chart, mapping = load_us_gaap()
    store = Store(tmp_path / "valor.sqlite")
    try:
        report = fetch_sec(store, SecClient(fetcher), fetcher, tmp_path / "docs", chart, mapping,
                           "0000999999", years=3)
    finally:
        store.close()
    assert any("2 further documents were not requested" in n for n in report.notes)
    [fetched] = [n for n in report.notes if "could not be fetched" in n]
    assert fetched.startswith("1 filings could not be fetched")  # the refused one, not the others


def test_the_cover_page_and_other_currency_notes_are_in_the_run(capsys, tmp_path):
    from factories import acme_rows
    eur = dict(concept="Revenues", unit="EUR", start="2020-10-01", end="2021-09-30", val=1,
               accn=ACCN[2021], fy=2021, filed=FILED[2021])
    env = seed_acme_facts(tmp_path, acme_rows() + [eur])
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["dropped_other_currency"] == 1
    assert any("1 facts in a currency other than USD" in n for n in rep["notes"])
    assert any("no cover-page share count" in n for n in rep["notes"])


def test_a_restated_year_shows_in_the_run_and_with_an_r_mark(capsys, tmp_path):
    from factories import acme_rows
    rows = [dict(r, val=r["val"] + 1_000_000) if (r["accn"] == ACCN[2021]
            and r["concept"] == "Revenues" and r["end"] == "2020-09-30") else r
            for r in acme_rows()]
    env = seed_acme_facts(tmp_path, rows)
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["restated_years"] == [2020]
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    revenue = next(line for line in acc["lines"] if line["line_item"] == "revenue")["values"]
    assert (revenue["2020"]["mark"], revenue["2021"]["mark"]) == ("✓R", "✓")


def test_the_table_has_no_split_warning_when_the_cover_count_rules_a_split_out(capsys, tmp_path):
    from factories import acme_rows
    cover = dict(taxonomy="dei", concept="EntityCommonStockSharesOutstanding", unit="shares",
                 end="2021-10-20", val=100, accn=ACCN[2021], fy=2021, filed=FILED[2021])
    env = seed_acme_facts(tmp_path, acme_rows() + [cover])
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["share_count_check"] == "ok"
    _, out = run(capsys, env, "accounts", "ACME", "--years", "3", "--table")
    assert "Per-share lines" not in out


def test_the_not_checked_count_counts_only_identities_that_could_not_be_checked(capsys, env):
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    _, gaps = run(capsys, env, "gaps", "ACME")
    listed = [r for r in gaps["identities_not_checked_or_failed"] if r["outcome"] == "not_checked"]
    assert rep["not_checked"] == len(listed) > 0


def test_an_override_needs_its_reason_dates_and_arguments(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, err = run(capsys, env, "override", "ACME", "acme:X", "ebit", "--from", "2019-01-01",
                    "--to", "2021-12-31")
    assert code == 1 and err["error"] == "usage"


def test_find_lists_the_scope_of_up_to_three_matches_and_only_names_beyond(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(1, "A", "Holdings One"), (2, "B", "Holdings Two"),
                         (3, "C", "Holdings Three"), (4, "D", "Holdings Four")])
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, out = run(capsys, env, "find", "holdings")  # four: no submissions needed (none cached)
    assert code == 0 and out["total"] == 4 and all("sic" not in c for c in out["candidates"])
    for cik, ticker in ((1, "A"), (2, "B")):
        seed_sec(cache, cik=cik, name="x", ticker=ticker, sic="3571",
                 facts=facts_payload(cik, "x", []), filings=[])
    seed_tickers(cache, [(1, "A", "Holdings One"), (2, "B", "Holdings Two")])
    code, out = run(capsys, env, "find", "holdings")
    assert code == 0 and [c["sic"] for c in out["candidates"]] == ["3571", "3571"]


def test_a_run_online_without_a_user_agent_is_a_config_error(capsys, tmp_path):
    code, err = run(capsys, {"VALOR_DATA_DIR": str(tmp_path / "data")}, "find", "acme")
    assert code == 1 and err["error"] == "config"


def test_a_window_year_no_filing_can_be_matched_to_is_noted_not_dropped(capsys, tmp_path):
    from factories import acme_rows
    filings = [dict(f, reportDate="") if f["accessionNumber"] == ACCN[2020] else f
               for f in ACME_FILINGS]
    env = seed_acme_facts(tmp_path, acme_rows(), filings=filings)
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    [key] = [k for k in rep["extension_scan"] if "2020-09-30" in k]
    assert rep["extension_scan"][key].startswith("source_unavailable:")
    assert rep["documents"] == 2
    assert any("could not be fetched or matched" in n and "2020-09-30" in n for n in rep["notes"])


def test_a_document_that_cannot_be_fetched_leaves_a_note(capsys, env, tmp_path):
    for suffix in (".body", ".meta.json"):
        (tmp_path / "data" / "cache" / f"{cache_key(acme_document_url(2020))}{suffix}").unlink()
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["extension_scan"][ACCN[2020]].startswith("source_unavailable:")
    assert any("could not be fetched or matched" in n and ACCN[2020] in n for n in rep["notes"])


def test_an_input_error_inside_normalising_is_not_called_a_fault_of_the_program(
        capsys, env, monkeypatch):
    def boom(*args, **kwargs):
        raise ValueError("year 20210 is out of range")

    monkeypatch.setattr("valor.normalise.interim_figures", boom)
    code, err = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1 and err["error"] == "normalise"
    assert "out of range" in err["message"] and "fault of the program" not in err["message"]


# ---- fix round 3: small gaps the second re-review found ------------------------------------

def test_a_foreign_file_inside_the_folder_this_fetch_made_survives_and_the_real_error_is_said(
        capsys, env, tmp_path, monkeypatch):
    import valor.pipeline as pipeline

    real = pipeline.store_document
    docs = tmp_path / "data" / "documents"

    def with_a_guest(*args, **kwargs):
        done = real(*args, **kwargs)
        (next(docs.iterdir()) / "guest.txt").write_text("theirs")  # in the company folder
        return done

    monkeypatch.setattr(pipeline, "store_document", with_a_guest)
    late_failure(monkeypatch)
    code, err = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1 and err["error"] == "internal"  # not the OSError of the rmdir
    assert sorted(p.name for p in docs.rglob("*") if p.is_file()) == ["guest.txt"]  # only theirs
    assert next(docs.iterdir()).joinpath("guest.txt").read_text() == "theirs"


@pytest.mark.parametrize("exc_name, prefix", [
    ("DocumentTooDeep", "unscannable:too_deep:"),
    ("DocumentTooLarge", "unscannable:too_large:"),
    ("ValueError", "unscannable:ValueError:"),
])
def test_a_scan_refusal_that_carries_an_email_is_redacted_in_the_run_and_the_store(
        capsys, env, tmp_path, monkeypatch, exc_name, prefix):
    import sqlite3

    import valor.documents as documents

    cls = ValueError if exc_name == "ValueError" else getattr(documents, exc_name)

    def refuse(*args, **kwargs):
        raise cls("the parser wrote to leaky.person@host.example")

    monkeypatch.setattr("valor.pipeline.store_document", refuse)
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0
    assert all(v.startswith(prefix) and "<redacted>" in v for v in rep["extension_scan"].values())
    raw = sqlite3.connect(tmp_path / "data" / "valor.sqlite")
    stored = raw.execute("SELECT detail FROM company").fetchone()[0]
    raw.close()
    for text in (json.dumps(rep), stored):
        assert "leaky" not in text and "host.example" not in text


def test_a_table_without_any_mark_has_no_legend_and_no_trailing_blank_line():
    import valor.cli as cli
    out = cli._table({"company": "Acme", "currency": "USD", "fetched_on": "2026-10-21",
                      "share_count_check": "ok", "fiscal_years": [2021], "lines": []})
    assert "Marks:" not in out and not out.endswith("\n")
    assert out.splitlines()[-1].startswith(" ")  # the header of the years is the last line


def test_a_user_agent_without_an_address_sign_is_still_hidden_in_errors_and_the_traceback(
        capsys, env, monkeypatch):
    secret = "Zedquuxcorp"  # 8+ characters, no "@": only the explicit secrets list can hide it

    def boom(ctx, args):
        raise RuntimeError(f"the library echoed {secret} back")

    monkeypatch.setattr("valor.cli.cmd_status", boom)
    for debug in ("", "1"):
        e = {**env, "VALOR_SEC_USER_AGENT": secret, "VALOR_DEBUG": debug}
        code = main(["status"], env=e)
        out, err = capsys.readouterr()
        assert code == 1 and secret not in out and secret not in err
        assert "<redacted>" in (err if debug else out)


def test_a_user_agent_set_only_in_the_config_file_is_hidden_too(capsys, env, monkeypatch):
    secret = "Fileonlyname"  # 8+ characters, no "@"
    cfg = Path.home() / ".config" / "valor"
    assert "pytest" in str(cfg)
    cfg.mkdir(parents=True)
    (cfg / "config.toml").write_text(f'sec_user_agent = "{secret}"\n')

    def boom(ctx, args):
        raise RuntimeError(f"echo {secret}")

    monkeypatch.setattr("valor.cli.cmd_status", boom)
    for debug in ("", "1"):
        code = main(["status"], env={**env, "VALOR_DEBUG": debug})
        out, err = capsys.readouterr()
        assert code == 1 and secret not in out and secret not in err


def test_debugging_also_prints_the_usual_json_error_line_on_stdout(capsys, env, monkeypatch):
    def boom(ctx, args):
        raise RuntimeError("boom for a.person@host.example")

    monkeypatch.setattr("valor.cli.cmd_status", boom)
    code = main(["status"], env={**env, "VALOR_DEBUG": "1"})
    out, err = capsys.readouterr()
    assert code == 1 and json.loads(out) == {"error": "internal", "message": "boom for <redacted>"}
    assert "Traceback" in err and "host.example" not in err
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_pipeline_cli.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.cli'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/marks.py`:

```python
"""The marks printed beside every figure (XBRL-era subset; PDF and market marks come later)."""

from __future__ import annotations

from collections.abc import Iterable

from valor.model import Fact, Flag, Status

NO_VALUE = "—"
# What each mark says, in the order the legend prints them (``valor accounts --table``).
LEGEND = {
    "✓": "official XBRL", "✓!": "official, its statement fails an identity", "E": "estimate",
    "J": "judgement (override or judged mapping)", "R": "restated by a later filing",
    "G": "minorities gate not checked", "S": "per-share basis of a restatement unknown",
    "N": "not re-reported, under this line's concepts, by the latest filing that presents this year: "
         "it may now sit inside another line, or be tagged under another concept",
    NO_VALUE: "no value (the reason is in `valor gaps`)",
}


def _basis_unknown(fact: Fact) -> bool:
    """A restatement whose original (or an intermediate value) sits in a split's bracket: its
    per-share basis could not be told, so it is shown as printed and never guessed."""
    detail = fact.detail or {}
    return bool(detail.get("original_basis_unknown")
                or any(h.get("basis_unknown") for h in detail.get("history", ())))


def mark(fact: Fact) -> str:
    """✓ official XBRL · ✓! official but its statement fails an identity · — no value.

    Letters after it say what the figure carries, in this order: E estimate · J judgement (an
    override, or a mapping that is itself a judgement) · R restated by a later filing · G a
    minorities gate that could not be looked up for the year (``detail.gate_unchecked``: most
    filers have no minorities, so the figure is kept, but it may be the parent's share) · S a
    restatement whose per-share basis is unknown (``detail.history``) · N the newest annual filing
    that presents the year no longer reports the line (it may now sit inside another line)."""
    if fact.value is None:
        return NO_VALUE
    base = {Status.OFFICIAL: "✓", Status.OFFICIAL_INCONSISTENT: "✓!"}.get(fact.status, NO_VALUE)
    suffix = ""
    if Flag.ESTIMATE in fact.flags:
        suffix += "E"
    if Flag.JUDGEMENT in fact.flags:
        suffix += "J"
    if Flag.RESTATED in fact.flags:
        suffix += "R"
    if (fact.detail or {}).get("gate_unchecked"):
        suffix += "G"
    if _basis_unknown(fact):
        suffix += "S"
    if Flag.NOT_IN_LATEST_PRESENTATION in fact.flags:
        suffix += "N"
    return base + suffix


def legend(marks: Iterable[str]) -> str:
    """One line explaining only the marks that appear in ``marks`` (nothing if there are none)."""
    used: set[str] = set()
    for m in marks:
        if m == NO_VALUE:
            used.add(NO_VALUE)
            continue
        base = "✓!" if m.startswith("✓!") else "✓"
        used.add(base)
        used.update(m[len(base):])
    if not used:
        return ""
    return "Marks: " + " · ".join(f"{k} {v}" for k, v in LEGEND.items() if k in used)
```

Fichero `src/valor/pipeline.py`:

```python
"""Fetch pipeline for SEC companies: facts, filings, normalisation, checks, store."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from valor.chart import Chart, Mapping
from valor.documents import DocumentTooDeep, DocumentTooLarge, store_document
from valor.http import CachedFetcher, FetchError, SourceRefused
from valor.integrity import NOT_CHECKED, PASS, SKIPPED, check_integrity
from valor.interim import InterimFault
from valor.model import Flag, Source, Status
from valor.normalise import NormaliseError, extension_gaps, normalise
from valor.overrides import override_effects, overrides_for
from valor.periods import YearLabels, build_year_labels
from valor.redact import redact
from valor.sec.client import SecClient, Submissions, document_url, is_financial_sic
from valor.sec.facts import RawFact
from valor.sec.instance import UnreadFact, UnscannableDocument, scan_inline
from valor.store import Company, Store


class OutOfScope(Exception):
    """The company is outside phase 1 (financial company, IFRS filer before the ESEF plan)."""


class NoAnnualReports(Exception):
    """The registrant has no annual report with financial data yet (new listing, shell)."""


@dataclass
class FetchReport:
    company_id: str
    name: str
    currency: str
    fiscal_years: list[int]
    facts: int
    counts: dict[str, int]
    restated_years: list[int]
    inconsistent_years: list[int]
    not_checked: int
    extension_scan: dict[str, str]
    share_count_check: str  # ok | jump | not_available: a split after the last annual report?
    interim: dict[str, Any]  # quarterly figures kept apart from the 10 years (valor latest, Plan 2)
    overrides: list[dict[str, Any]]  # each active override and the figures it changed (or why none)
    dropped_other_currency: int
    fetched_on: str
    documents: int
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def _passed(results: list) -> dict[str, list[int]]:
    """Identity -> the years where it actually held (not merely 'was not reported failing')."""
    passed: dict[str, list[int]] = {}
    for r in results:
        if r.outcome == PASS:
            passed.setdefault(r.identity, []).append(r.fiscal_year)
    return {k: sorted(v) for k, v in sorted(passed.items())}


def _unread_row(u: UnreadFact, accession: str) -> dict[str, str]:
    return {"concept": u.concept, "reason": u.reason, "document": accession}


def _interim_summary(interim) -> dict[str, Any]:
    """What was kept apart from the annual series: the latest interim balance/period, by months."""
    if not interim:
        return {"figures": 0, "note": "no interim report after the last annual report"}
    latest = max(f.period_end for f in interim)
    months = sorted({f.detail["months"] for f in interim
                     if f.period_end == latest and "months" in f.detail})
    return {"figures": len(interim), "latest_period_end": latest, "months_to_date": months,
            "fiscal_year": max(f.fiscal_year for f in interim)}


def fetch_sec(
    store: Store, client: SecClient, fetcher: CachedFetcher, docs_dir, chart: Chart,
    mapping: Mapping, cik: str, *, years: int = 12,
) -> FetchReport:
    sub = client.submissions(cik)
    if is_financial_sic(sub.sic):
        raise OutOfScope(
            f"{sub.name} is a financial company (SIC {sub.sic}, {sub.sic_description}): "
            "banks, insurers, asset managers and REITs are out of scope in phase 1")
    _, raw, fetched_on = client.companyfacts(cik)
    standards = Counter(f.concept.split(":", 1)[0] for f in raw
                        if f.concept.startswith(("us-gaap:", "ifrs-full:")))
    if standards["us-gaap"] == 0:
        raise OutOfScope(f"{sub.name} reports under IFRS in its SEC filings; the IFRS mapping "
                         "arrives with the ESEF plan")

    labels = build_year_labels(raw)
    if not labels.own:
        raise NoAnnualReports(f"{sub.name} has no annual report (10-K, 20-F or 40-F) with "
                              "financial data yet; nothing to analyse")

    company_id = f"sec:{sub.cik}"
    docs_dir = Path(docs_dir)
    created: list[Path] = []  # what this run newly made under docs_dir, in creation order
    try:
        # One transaction for every write: a fetch that fails leaves the store exactly as it was
        # (the old company, figures, gaps and documents, or nothing at all for a new company).
        with store.atomic():
            store.upsert_company(Company(
                company_id, sub.name, ticker=(sub.tickers or (None,))[0], cik=sub.cik,
                sector_code=sub.sic, accounting_standard="us-gaap"))
            return _store_run(store, fetcher, docs_dir, chart, mapping, sub, raw, labels,
                              fetched_on, company_id, years, created)
    except BaseException:
        if not store.committed:  # a fetch that committed keeps its files, whatever comes after
            _remove_created(created)
        raise


def gate_unchecked_note(entries: list[dict[str, Any]]) -> str:
    """The figures whose minorities gate could not be looked up. An interim figure names its
    period (start..end and months): a quarter and the year to date end on the same day."""
    def one(g: dict[str, Any]) -> str:
        if not g.get("interim"):
            return f"{g['line_item']} {g['fiscal_year']}"
        months = f", {g['months']} months" if g.get("months") else ""
        return f"{g['line_item']} {g.get('period_start')}..{g['period_end']} (interim{months})"
    return ", ".join(one(g) for g in entries)


def _said(exc: Exception, fetcher: CachedFetcher) -> str:
    """An error's text as it may be stored and printed: no contact address in it."""
    return redact(str(exc), [fetcher.user_agent])


def _remove_created(created: list[Path]) -> None:
    """Undo the files and folders this run made, newest first (never anything it did not make)."""
    for path in reversed(created):
        try:
            path.rmdir() if path.is_dir() else path.unlink()
        except OSError:  # not empty (someone else put something in it) or already gone: leave it
            pass


def _store_run(
    store: Store, fetcher: CachedFetcher, docs_dir, chart: Chart, mapping: Mapping,
    sub: Submissions, raw: list[RawFact], labels: YearLabels, fetched_on: date, company_id: str,
    years: int, created: list[Path],
) -> FetchReport:
    window_ends = sorted(labels.own, reverse=True)[:years]
    scan: dict[str, str] = {}
    documents = 0
    extensions: list[RawFact] = []
    unread: list[dict[str, str]] = []
    refusal: str | None = None
    matched: set[date] = set()
    for filing in sub.annual_filings():
        if filing.report_date not in window_ends:
            continue
        assert filing.report_date is not None
        matched.add(filing.report_date)
        if refusal is not None:  # the source said stop: no further request, and it is said
            scan[filing.accession] = (f"source_unavailable:not requested after the source "
                                      f"refused an earlier document ({refusal})")
            continue
        url = document_url(sub.cik, filing)
        try:
            store_document(store, fetcher, docs_dir, company_id=company_id, kind="sec_filing",
                           url=url, accession=filing.accession, filed=filing.filed.isoformat(),
                           created=created)
            documents += 1
            html = fetcher.get(url, max_age_days=None).body
            scanned = scan_inline(html, accession=filing.accession, form=filing.form,
                                  filed=filing.filed)
        except SourceRefused as exc:
            refusal = _said(exc, fetcher)
            scan[filing.accession] = f"source_unavailable:{refusal}"
            continue
        except FetchError as exc:  # said in the report; no silent fallback
            scan[filing.accession] = f"source_unavailable:{_said(exc, fetcher)}"
            continue
        except UnscannableDocument as exc:  # inline XBRL we cannot read completely
            scan[filing.accession] = f"unscannable:{exc.reason}"
            continue
        except DocumentTooDeep as exc:  # before its parent: both are ValueErrors
            scan[filing.accession] = f"unscannable:too_deep:{_said(exc, fetcher)}"
            continue
        except DocumentTooLarge as exc:
            scan[filing.accession] = f"unscannable:too_large:{_said(exc, fetcher)}"
            continue
        except ValueError as exc:  # whatever else html_to_text refuses: never a guess
            scan[filing.accession] = f"unscannable:{type(exc).__name__}:{_said(exc, fetcher)}"
            continue
        scan[filing.accession] = "ok" if scanned.has_inline else "no_inline_xbrl"
        extensions.extend(scanned.facts)
        unread.extend(_unread_row(u, filing.accession) for u in scanned.unread)
    for end in sorted(set(window_ends) - matched):  # a year of the window with no document to read
        scan[f"period-end-{end.isoformat()}"] = (
            f"source_unavailable:no annual filing in the submissions lists the period ending "
            f"{end.isoformat()} (no reportDate, or its archive page is unreadable)")
    raw_all = raw + extensions

    overrides = overrides_for(store, company_id, include_removed=True)
    try:
        result = normalise(company_id, raw_all, chart, mapping, overrides=overrides, years=years,
                           source=Source.SEC_XBRL)
    except InterimFault as exc:  # interim.py cannot import NormaliseError (import cycle)
        raise NormaliseError(f"an invariant of the interim figures broke ({exc}): a fault of "
                             "the program, not of the data") from exc
    except ValueError as exc:  # e.g. a year out of range: the input, not the program
        raise NormaliseError(f"these facts cannot be normalised ({exc})") from exc
    facts, identity_results = check_integrity(result.facts, chart, mapping)
    gaps = extension_gaps(raw_all, overrides)

    fiscal_years = sorted({f.fiscal_year for f in facts})
    counts = Counter(str(f.status) for f in facts)
    restated = sorted({f.fiscal_year for f in facts if Flag.RESTATED in f.flags})
    inconsistent = sorted({f.fiscal_year for f in facts
                           if f.status == Status.OFFICIAL_INCONSISTENT})
    notes = []
    if result.dropped_other_currency:
        notes.append(f"{result.dropped_other_currency} facts in a currency other than "
                     f"{result.currency} were left out")
    notes.extend(sub.unavailable)  # archive pages of older filings that could not be read
    if result.currency_tie:
        notes.append(f"the reporting currency was a tie between {', '.join(result.currency_tie)}: "
                     f"{result.currency} (the alphabetically first) was used")
    for label, ends in sorted(result.label_collisions.items()):
        notes.append(f"fiscal-year label {label} is shared by the period ends "
                     f"{', '.join(e.isoformat() for e in ends)}: the latest stands in for it and "
                     "the others are not shown as years of their own")
    gate_unchecked = [{"line_item": f.line_item, "fiscal_year": f.fiscal_year,
                       "gates": list(f.detail["gate_unchecked"])}
                      for f in facts if f.detail.get("gate_unchecked")]
    gate_unchecked += [{"line_item": f.line_item, "fiscal_year": f.fiscal_year,
                        "period_start": f.period_start, "period_end": f.period_end,
                        "months": f.detail.get("months"), "interim": True,
                        "gates": list(f.detail["gate_unchecked"])}
                       for f in result.interim if f.detail.get("gate_unchecked")]
    if gate_unchecked:
        notes.append("minorities gate not checked (no balance sheet at that date to look in; the "
                     "figure is kept, but it may be the parent's share): "
                     + gate_unchecked_note(gate_unchecked))
    if refusal is not None:
        skipped = sum(v.startswith("source_unavailable:not requested") for v in scan.values())
        notes.append(f"the source refused a document request ({refusal}); {skipped} further "
                     "documents were not requested")
    unfetched = sorted(a for a, v in scan.items()
                       if v.startswith("source_unavailable:") and "not requested" not in v)
    if unfetched:
        notes.append(f"{len(unfetched)} filings could not be fetched or matched to a period: "
                     f"company-extension lines were not scanned for those years "
                     f"({', '.join(unfetched)})")
    unscannable = sorted(a for a, v in scan.items() if v.startswith("unscannable:"))
    if unscannable:
        notes.append(f"{len(unscannable)} filings could not be scanned for company-extension "
                     f"lines ({'; '.join(f'{a}: {scan[a]}' for a in unscannable)})")
    for u in unread[:10]:
        notes.append(f"inline fact {u['concept']} in {u['document']} could not be read: "
                     f"{u['reason']}")
    if len(unread) > 10:
        notes.append(f"and {len(unread) - 10} more inline facts could not be read (see gaps)")
    if result.cover_check == "jump":
        j = result.cover_jump
        assert j is not None
        notes.append(
            f"the share count on the cover of {j.latest.accession} ({j.latest.filed}) is "
            f"{j.ratio:.2f} times that of the last annual report: per-share lines are missing "
            "(split_adjustment_unknown) because a split after that report cannot be told apart "
            "from other changes")
    elif result.cover_check == "not_available":
        notes.append("no cover-page share count: a split after the last annual report cannot be "
                     "ruled out for the per-share lines")
    if any(v == "no_inline_xbrl" for v in scan.values()):
        notes.append("some filings have no inline XBRL: company-extension lines could not be "
                     "scanned for those years")

    effects = override_effects(overrides, [*facts, *result.interim])
    applied = [{"id": o.id, "key": o.key, "line_item": o.line_item, **effects[o.id]}
               for o in overrides if o.active]
    for row in applied:
        if row["effect"] != "applied":
            notes.append(f"override {row['id']} ({row['key']} -> {row['line_item']}) changed no "
                         f"figure: {row['why']}")

    summary = _interim_summary(result.interim)
    store.upsert_company(Company(
        company_id, sub.name, ticker=(sub.tickers or (None,))[0], cik=sub.cik,
        sector_code=sub.sic, accounting_standard="us-gaap", currency=result.currency,
        fetched_on=fetched_on.isoformat(),
        detail={
            "chart_version": chart.version, "mapping_version": mapping.version,
            "tickers": list(sub.tickers),
            "extension_scan": scan, "dropped_other_currency": result.dropped_other_currency,
            "share_count_check": result.cover_check, "interim": summary,
            "integrity": [r.as_dict() for r in identity_results
                          if r.outcome not in (PASS, SKIPPED)],
            "integrity_passed": _passed(identity_results),
            "submissions_fetched_on": sub.fetched_on.isoformat(),
            "unread_inline": unread, "gate_unchecked": gate_unchecked,
            "label_collisions": {str(k): [e.isoformat() for e in v]
                                 for k, v in sorted(result.label_collisions.items())},
            "currency_tie": list(result.currency_tie),
        }))
    store.replace_facts(company_id, Source.SEC_XBRL, [*facts, *result.interim])
    store.replace_gaps(company_id, gaps)
    return FetchReport(
        company_id=company_id, name=sub.name, currency=result.currency, fiscal_years=fiscal_years,
        facts=len(facts), counts=dict(counts), restated_years=restated,
        inconsistent_years=inconsistent,
        not_checked=sum(r.outcome == NOT_CHECKED for r in identity_results),
        extension_scan=scan, share_count_check=result.cover_check, interim=summary,
        overrides=applied,
        dropped_other_currency=result.dropped_other_currency,
        fetched_on=fetched_on.isoformat(), documents=documents, notes=notes,
    )
```

Fichero `src/valor/cli.py`:

```python
"""Command line: JSON on stdout (``--table`` for a human table), errors as JSON with an exit code.

Exit codes: 0 ok, 1 error, 2 ambiguous company, 3 out of scope.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import traceback
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from valor.chart import Chart, ChartError, load_us_gaap
from valor.chart import Mapping as ChartMapping
from valor.config import Config, ConfigError, load_config, require_user_agent
from valor.http import CachedFetcher, FetchError
from valor.marks import NO_VALUE, legend, mark
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Flag, Source
from valor.normalise import NormaliseError
from valor.overrides import (
    Override,
    OverrideError,
    add_override,
    override_effects,
    overrides_for,
    remove_override,
)
from valor.pipeline import NoAnnualReports, OutOfScope, fetch_sec
from valor.redact import redact
from valor.sec.client import CompanyMatch, SecClient, UnsupportedQuery, is_financial_sic
from valor.store import AmbiguousCompany, Company, Store, StoreError

EXIT_OK, EXIT_ERROR, EXIT_AMBIGUOUS, EXIT_OUT_OF_SCOPE = 0, 1, 2, 3
MAX_YEARS = 100


# The ``error`` field of the JSON line is one vocabulary: snake_case codes, never a class name (a
# renamed class must not break the contract of the skill that reads it). First match wins.
ERROR_CODES: dict[type[BaseException], str] = {
    ConfigError: "config", OverrideError: "override", UnsupportedQuery: "unsupported_query",
    FetchError: "fetch", NormaliseError: "normalise", StoreError: "store", ChartError: "chart",
    sqlite3.Error: "database", OSError: "io",
}
INTERNAL = "internal"


def error_code(exc: BaseException) -> str:
    return next((code for cls, code in ERROR_CODES.items() if isinstance(exc, cls)), INTERNAL)


class CliError(Exception):
    def __init__(self, code: str, message: str, exit_code: int = EXIT_ERROR, **extra: Any):
        super().__init__(message)
        self.code, self.exit_code, self.extra = code, exit_code, extra


@dataclass
class Context:
    config: Config
    store: Store
    fetcher: CachedFetcher
    client: SecClient
    chart: Chart
    mapping: ChartMapping


def build_context(config: Config) -> Context:
    ua = config.sec_user_agent if config.offline else require_user_agent(config)
    fetcher = CachedFetcher(config.cache_dir, user_agent=ua, offline=config.offline)
    chart, mapping = load_us_gaap()
    return Context(config, Store(config.db_path), fetcher, SecClient(fetcher), chart, mapping)


def _json_default(value: object) -> Any:
    if isinstance(value, Decimal):
        return format(value, "f")
    raise TypeError(f"not serialisable: {type(value)}")


def _emit(payload: object) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=_json_default))


# ---- helpers ---------------------------------------------------------------------------------


def _resolve_stored(ctx: Context, ref: str) -> Company:
    try:
        company = ctx.store.company(ref)
    except AmbiguousCompany as exc:
        raise CliError("ambiguous", f"{exc}", EXIT_AMBIGUOUS, candidates=[
            {"company_id": c.company_id, "name": c.name, "ticker": c.ticker}
            for c in exc.matches]) from exc
    if company is None:
        raise CliError("not_fetched", f"{ref!r} has not been fetched yet: run `valor fetch {ref}`")
    return company


def _resolve_remote(ctx: Context, ref: str) -> CompanyMatch:
    matches = ctx.client.candidates(ref)
    if not matches:
        raise CliError("not_found", f"no SEC registrant matches {ref!r}")
    if len(matches) > 1:
        raise CliError("ambiguous", f"{len(matches)} companies match {ref!r}; ask Josemi which",
                       EXIT_AMBIGUOUS,
                       candidates=[{"cik": c.cik, "name": c.name, "tickers": list(c.tickers)}
                                   for c in matches[:10]])
    return matches[0]


# ---- commands --------------------------------------------------------------------------------


def cmd_find(ctx: Context, args: argparse.Namespace) -> None:
    matches = ctx.client.candidates(args.query)
    rows = []
    for c in matches[:10]:
        row: dict[str, Any] = {"cik": c.cik, "name": c.name, "tickers": list(c.tickers)}
        if len(matches) <= 3:
            sub = ctx.client.submissions(c.cik)
            row.update(sic=sub.sic, sic_description=sub.sic_description,
                       in_scope=not is_financial_sic(sub.sic))
        rows.append(row)
    _emit({"query": args.query, "ambiguous": len(matches) > 1, "candidates": rows,
           "total": len(matches)})


def cmd_fetch(ctx: Context, args: argparse.Namespace) -> None:
    candidate = _resolve_remote(ctx, args.company)
    report = fetch_sec(ctx.store, ctx.client, ctx.fetcher, ctx.config.docs_dir, ctx.chart,
                       ctx.mapping, candidate.cik, years=args.years)
    _emit(report.as_dict())


def _accounts(ctx: Context, company: Company, years: int) -> dict[str, Any]:
    facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
    all_years = sorted({f.fiscal_year for f in facts})[-years:]
    by_line: dict[str, dict[int, Any]] = {}
    for f in facts:
        if f.fiscal_year not in all_years:
            continue
        by_line.setdefault(f.line_item, {})[f.fiscal_year] = {
            "value": f.value, "status": str(f.status), "mark": mark(f), "reason": f.reason,
            "concept": f.concept, "document": f.document, "period_end": f.period_end,
            "flags": [str(x) for x in f.flags], "detail": f.detail or None,
        }
    lines = []
    for line in ctx.chart.lines:
        if line.id in by_line:
            lines.append({"line_item": line.id, "label": line.label, "statement": line.statement,
                          "unit": line.unit, "values": {str(y): v for y, v in
                                                         sorted(by_line[line.id].items())}})
    with_report = sorted({f.fiscal_year for f in facts
                          if f.reason != NO_FILING_FOR_YEAR and f.fiscal_year in all_years})
    return {"company": company.name, "company_id": company.company_id, "ticker": company.ticker,
            "currency": company.currency, "fetched_on": company.fetched_on,
            "share_count_check": (company.detail or {}).get("share_count_check"),
            "fiscal_years": all_years, "lines": lines,
            # A short history is said, never padded (spin-offs, recent listings).
            "history": {"requested": years, "with_data": len(with_report),
                        "first": with_report[0] if with_report else None,
                        "short": len(with_report) < years}}


def _table(data: dict[str, Any]) -> str:
    years = data["fiscal_years"]
    out = [f"{data['company']} ({data['currency']}, millions unless per share)  "
           f"fetched {data['fetched_on']}",
           f"{'':34}" + "".join(f"{y:>14}" for y in years)]
    marks: list[str] = []
    for line in data["lines"]:
        cells = []
        for y in years:
            cell = line["values"].get(str(y))
            if not cell or cell["value"] is None:
                cells.append(f"{NO_VALUE:>14}")
                marks.append(NO_VALUE)
                continue
            marks.append(cell["mark"])
            v = Decimal(cell["value"])
            shown = f"{v:,.2f}" if line["unit"] == "per_share" else f"{v / Decimal(10**6):,.1f}"
            cells.append(f"{shown + ' ' + cell['mark']:>14}")
        out.append(f"{line['label'][:33]:34}" + "".join(cells))
    if data.get("share_count_check") != "ok":  # the ✓ of a per-share line would overstate it
        out.append(f"Per-share lines: split check {data.get('share_count_check')} (the cover-page "
                   "share count cannot rule out a split after the last annual report)")
    if marks:
        out.append(legend(marks))
    return "\n".join(out)


def cmd_accounts(ctx: Context, args: argparse.Namespace) -> None:
    data = _accounts(ctx, _resolve_stored(ctx, args.company), args.years)
    print(_table(data)) if args.table else _emit(data)


def cmd_gaps(ctx: Context, args: argparse.Namespace) -> None:
    company = _resolve_stored(ctx, args.company)
    facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
    interim = ctx.store.facts(company.company_id, source=Source.SEC_XBRL, interim=True)
    problems = [{"line_item": f.line_item, "fiscal_year": f.fiscal_year, "status": str(f.status),
                 "reason": f.reason, "detail": f.detail or None}
                for f in facts if f.value is None and f.reason != NOT_TAGGED]
    not_tagged: dict[str, list[int]] = {}
    for f in facts:
        if f.reason == NOT_TAGGED:
            not_tagged.setdefault(f.line_item, []).append(f.fiscal_year)
    inconsistent = sorted({(f.fiscal_year, tuple((f.detail or {}).get("failed_identities", ())))
                           for f in facts if str(f.status) == "official_inconsistent"})
    # Values the figure did not use: a higher-ranked concept won, or a condition left them out.
    shadowed = [{"line_item": f.line_item, "fiscal_year": f.fiscal_year, "concept": f.concept,
                 "value": f.value, "also_reported": f.detail["shadowed"]}
                for f in [*facts, *interim] if f.detail and f.detail.get("shadowed")]
    # Rule N: the value is kept as the older filing printed it, but the newest filing that presents
    # the year no longer reports the line (it may now sit inside another line).
    not_in_latest = [{"line_item": f.line_item, "fiscal_year": f.fiscal_year, "value": f.value,
                      "document": f.document,
                      "latest_presentation": f.detail["latest_presentation"],
                      "filed": f.detail["filed"]}
                     for f in facts if Flag.NOT_IN_LATEST_PRESENTATION in f.flags]
    effects = override_effects(overrides_for(ctx.store, company.company_id, include_removed=True),
                               [*facts, *interim])
    _emit({
        "company": company.name,
        "unavailable_or_disputed": problems,
        "interim_unavailable_or_disputed": [
            {"line_item": f.line_item, "period_start": f.period_start, "period_end": f.period_end,
             "status": str(f.status), "reason": f.reason, "detail": f.detail or None}
            for f in interim if f.value is None and f.reason != NOT_TAGGED],
        "also_reported_not_used": shadowed,
        "not_in_latest_presentation": not_in_latest,
        "not_tagged_by_line": not_tagged,
        "unmapped_extensions": ctx.store.gaps(company.company_id),
        "official_inconsistent": [{"fiscal_year": y, "failed_identities": list(i)}
                                  for y, i in inconsistent],
        "identities_not_checked_or_failed": (company.detail or {}).get("integrity", []),
        "identities_passed": (company.detail or {}).get("integrity_passed", {}),
        "extension_scan": (company.detail or {}).get("extension_scan", {}),
        "unread_inline_facts": (company.detail or {}).get("unread_inline", []),
        "gate_unchecked": (company.detail or {}).get("gate_unchecked", []),
        "label_collisions": (company.detail or {}).get("label_collisions", {}),
        "currency_tie": (company.detail or {}).get("currency_tie", []),
        "overrides": [_override_row(o, effects[o.id]) for o in overrides_for(
            ctx.store, company.company_id, include_removed=True)],
    })


def cmd_override(ctx: Context, args: argparse.Namespace) -> None:
    rest = args.rest
    if rest and rest[0] == "remove":
        if len(rest) != 2 or not (rest[1].isascii() and rest[1].isdecimal()
                                  and len(rest[1]) <= 18):
            raise CliError("usage", "usage: valor override remove <id>")
        removed = remove_override(ctx.store, int(rest[1]))
        company = ctx.store.company(removed.company_id)
        ref = company.ticker or company.company_id if company else removed.company_id
        _emit({**_override_row(removed),
               "next": f"removed; after `valor fetch {ref}` its figures revert to the mapped value, "
                       "or to missing:no_mapping if no mapped concept is reported"})
        return
    if len(rest) != 3 or not (args.from_period and args.to_period and args.reason):
        raise CliError("usage", "usage: valor override <company> <concept|label> <line_item> "
                       '--from <date> --to <date> --reason "<text>" [--semantic] [--sign 1|-1]; '
                       "or: valor override remove <id>")
    company = _resolve_stored(ctx, rest[0])
    # default_sign raises KeyError for a line outside the chart: add_override says it properly
    sign = args.sign if args.sign is not None else (
        ctx.mapping.default_sign(rest[2]) if rest[2] in ctx.chart.ids() else 1)
    created = add_override(ctx.store, ctx.chart, company_id=company.company_id, key=rest[1],
                           line_item=rest[2], from_period=args.from_period,
                           to_period=args.to_period, reason=args.reason, semantic=args.semantic,
                           sign=sign)
    ref = company.ticker or company.company_id
    if created.key_kind == "label":
        note = ("stored, but a printed-label key maps PDF figures (plan 6): it changes nothing in "
                "XBRL figures")
    else:
        note = (f"stored; it takes effect at the next `valor fetch {ref}`, whose report (and "
                f"`valor gaps {ref}`) says how many figures it changed, or why none; every figure "
                "using it carries J")
    _emit({**_override_row(created), "next": f"{note}; undo with `valor override remove "
                                              f"{created.id}`"})


def _override_row(o: Override, effect: dict[str, Any] | None = None) -> dict[str, Any]:
    row = dict(o.__dict__)
    row["from_period"], row["to_period"] = str(o.from_period), str(o.to_period)
    return {**row, **(effect or {})}


def cmd_status(ctx: Context, args: argparse.Namespace) -> None:
    rows = []
    for c in ctx.store.companies():
        # only the years some filing reports: `fetch --years 12` pads a short history with empty ones
        years = sorted({f.fiscal_year for f in ctx.store.facts(c.company_id)
                        if f.reason != NO_FILING_FOR_YEAR})
        rows.append({"company_id": c.company_id, "name": c.name, "ticker": c.ticker,
                     "currency": c.currency, "fiscal_years": years, "fetched_on": c.fetched_on})
    _emit({"companies": rows})


# ---- entry point -----------------------------------------------------------------------------


class _Parser(argparse.ArgumentParser):
    """A usage mistake is a JSON error with exit code 1, not argparse's text and code 2 (which
    this contract reserves for 'ambiguous company')."""

    def error(self, message: str):  # type: ignore[override]
        raise CliError("usage", message)


def _years(text: str) -> int:
    try:
        n = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number") from None
    if not 1 <= n <= MAX_YEARS:
        raise argparse.ArgumentTypeError(f"--years must be from 1 to {MAX_YEARS}")
    return n


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="valor", description="value-analyst engine")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("find", help="resolve a ticker or name to SEC registrants")
    s.add_argument("query")
    s.set_defaults(func=cmd_find)
    s = sub.add_parser("fetch", help="fetch, normalise, check and store a company")
    s.add_argument("company")
    s.add_argument("--years", type=_years, default=12)
    s.set_defaults(func=cmd_fetch)
    s = sub.add_parser("accounts", help="the stored chart of accounts, line items x years")
    s.add_argument("company")
    s.add_argument("--years", type=_years, default=10)
    s.add_argument("--table", action="store_true")
    s.set_defaults(func=cmd_accounts)
    s = sub.add_parser("gaps", help="what is missing, disputed or unmapped")
    s.add_argument("company")
    s.set_defaults(func=cmd_gaps)
    s = sub.add_parser("override", help="apply a mapping override, or `override remove <id>`")
    s.add_argument("rest", nargs="+")
    s.add_argument("--from", dest="from_period")
    s.add_argument("--to", dest="to_period")
    s.add_argument("--reason")
    s.add_argument("--semantic", action="store_true",
                   help="the override changes what the figure means, not just its name")
    s.add_argument("--sign", type=int, choices=(1, -1),
                   help="-1 when the concept is tagged positive but is an outflow; default: the "
                        "sign convention of the chart line")
    s.set_defaults(func=cmd_override)
    s = sub.add_parser("status", help="which companies and years are already fetched")
    s.set_defaults(func=cmd_status)
    return p


def _is_on(value: str | None) -> bool:
    return value is not None and value.strip().lower() in ("1", "true", "yes", "on")


def _fail(code: str, message: str, exit_code: int, secrets: Sequence[str | None],
          **extra: Any) -> int:
    _emit({"error": code, "message": redact(message, secrets), **extra})
    return exit_code


def main(argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None) -> int:
    environ = os.environ if env is None else env
    secrets: list[str | None] = [environ.get("VALOR_SEC_USER_AGENT")]
    try:
        args = build_parser().parse_args(argv)
        config = load_config(env)
        secrets.append(config.sec_user_agent)
        ctx = build_context(config)
        try:
            args.func(ctx, args)
        finally:
            ctx.store.close()
    except CliError as exc:
        return _fail(exc.code, str(exc), exc.exit_code, secrets, **exc.extra)
    except OutOfScope as exc:
        return _fail("out_of_scope", str(exc), EXIT_OUT_OF_SCOPE, secrets)
    except NoAnnualReports as exc:
        return _fail("no_annual_reports", str(exc), EXIT_ERROR, secrets)
    except tuple(ERROR_CODES) as exc:
        return _fail(error_code(exc), str(exc), EXIT_ERROR, secrets)
    except Exception as exc:  # a fault of the program: one redacted line, a traceback on request
        if _is_on(environ.get("VALOR_DEBUG")):  # the usual JSON line, and the traceback beside it
            print(redact(traceback.format_exc(), secrets), file=sys.stderr)
        return _fail(INTERNAL, str(exc), EXIT_ERROR, secrets)
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_pipeline_cli.py -q
.venv/bin/ruff check .
```

Esperado: `147 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/marks.py src/valor/pipeline.py src/valor/cli.py tests/test_pipeline_cli.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: fetch pipeline and command line"
```

- [ ] **Step 6: Probar a mano que el binario funciona**

```bash
export VALOR_DATA_DIR="$(mktemp -d)" VALOR_OFFLINE=1
.venv/bin/python - <<'EOF'
import os, sys; sys.path.insert(0, 'tests')
from pathlib import Path
from factories import seed_acme
seed_acme(Path(os.environ['VALOR_DATA_DIR']) / 'cache', interim=True)
EOF
.venv/bin/valor fetch ACME --years 5
.venv/bin/valor accounts ACME --years 3 --table
.venv/bin/valor override ACME acme:SubscriptionRevenue ebit --from 2021-01-01 --to 2021-12-31 \
    --reason "Extension of the filing (manual check)"
.venv/bin/valor fetch ACME --years 5 > /dev/null
.venv/bin/valor accounts ACME --years 1 --table | grep -i 'EBIT'
.venv/bin/valor override remove 1
.venv/bin/valor gaps ACME | grep -A 14 '"overrides"'
```

Esperado: `fetch` imprime un JSON con `fiscal_years` 2017–2021, `documents: 3` y un bloque `interim` con 8 cifras (periodos de 3 y de 9 meses hasta 2022-06-30); la tabla muestra `Revenue ... 120.0 ✓` en 2021; tras la override, el EBIT de 2021 sale con `✓J`; tras `remove`, `gaps` la lista con `removed_at` relleno. Es una comprobación visual: la cubren las pruebas, pero nadie debería dar por bueno un binario que no ha visto ejecutarse.

### Task 18: Datos reales congelados y pruebas doradas (Apple y Coca-Cola)

Hasta aquí todo se ha probado con empresas sintéticas. Esta tarea ata el motor a **cifras reales y publicadas**: Apple (split 4:1 de agosto de 2020, sin minoritarios, ejercicio de 52/53 semanas) y Coca-Cola (con minoritarios y reexpresiones). Los datos se capturan una vez con el User-Agent de la SEC y se congelan.

**El recorte es por taxonomía y por formulario, no por el mapeo** (taxonomías estándar y `dei`; todas las filas anuales desde el corte; las de 10-Q y 10-QT, con sus enmiendas pero no los 8-K ni otros formularios, desde el penúltimo informe anual de la instantánea). Recortar con la lista de conceptos del mapeo haría circular la regla de oro de abajo: un concepto que falta en el mapeo ya habría desaparecido de los datos congelados, y arreglar el mapeo obligaría a recapturar con red. Con el recorte actual, cada carpeta pesa 1–2 MB (el 2026-10-21: Apple 1,2 MB con un documento, Coca-Cola 1,5 MB). De Apple se guarda además **un documento principal real** (el 10-K de 2023, recortado a la cabecera y a los hechos): sin él, el lector de inline XBRL de la Task 16 y el rastreo de extensiones solo habrían visto HTML sintético. El resto de informes no se guardan y su exploración de extensiones queda `source_unavailable`, y se dice.

**Las tablas esperadas no pueden salir del motor, y esta tarea las ata a los informes.** `tests/golden_tables.py` guarda las cifras; `verify_golden_sources.py` descarga cada 10-K, busca el número impreso en el estado financiero (la fila con su etiqueta y la columna de ese año) y escribe `tests/golden/SOURCES.md` con el valor, el informe, el estado y la fila de cada celda; `test_golden_sources.py` falla si una celda no tiene su fila, si no se encontró en su 10-K, si sobra una fila **o si el valor de `SOURCES.md` ya no coincide con el de `golden_tables.py`** (cambiar solo la tabla para que el motor pase deja de ser posible sin releer el informe; hay una prueba que lo demuestra). **Hasta que `SOURCES.md` está completo, las pruebas doradas no cuentan.** Regla de oro al triagear un fallo: se corrige el mapeo o el motor, **nunca la tabla para que cuadre con la salida del motor**; una cifra de la tabla solo se cambia releyéndola en el propio 10-K y anotando en el commit la página. (El 2026-10-21 esta verificación cazó una cifra mal recordada: el beneficio neto de Coca-Cola de 2022 es 9.571, no 9.771.)

**Las reexpresiones tienen sus propias celdas.** Coca-Cola 2017 (siete líneas: coste de ventas, beneficio bruto, gastos generales, EBIT, flujo de operaciones, otros de inversión y flujo de inversión) y el `other_investing` de Apple 2021 fueron corregidos por **más de un informe posterior** (Apple: -608, -352 y -385). Con la regla vieja eran `conflict`; la prueba exige que sean `official`, con la marca `restated` y la cadena entera en `detail.history`, y que ninguna línea de las dos empresas esté en `conflict`. Su valor es el del último informe, que el verificador busca **solo dos años después** (la columna comparativa del 10-K que lo imprime; el original diría otra cifra). Limitación: el verificador compara el número impreso, no su signo.

**La captura es una instantánea con fecha (`--as-of`).** Los datos de la SEC siguen creciendo: Apple presenta su 10-K de 2026 hacia el 30 de octubre, y desde ese día «los 10-Q posteriores al último 10-K» (que usa una de las pruebas doradas) dejarían de existir en una captura nueva. `--as-of` descarta todo lo presentado después de esa fecha, así que capturar con `--as-of 2026-10-21` da los mismos datos cualquier día (el 2026-10-21, recapturado dos veces, los ficheros salen idénticos). El corte de historia (`MIN_YEAR = 2017`) es fijo por la misma razón.

**La captura no repara lo que el motor rechazaría.** Antes de recortar, `capture_golden` lee el documento entero con el mismo parseo estricto que `scan_inline` (sin recuperación, sin entidades, sin red): si el 10-K real no pasa, se imprime el hallazgo, no se congela nada y sale con 1 (el parseo es el de `valor.sec.instance.parse_inline_document`, la misma función que usa `scan_inline`) (un extracto re-serializado por lxml siempre sería XML bien formado y lo escondería); si pasa, `CAPTURED.txt` lo anota (`strict parse: ok`). Además sigue las páginas de archivo de `submissions` (`filings.files`) hasta `MIN_YEAR` y las congela: la ventana `recent` de la SEC se desplaza con cada 8-K nuevo y, sin las páginas, el contenido de `submissions` dependería del día de la captura. Calcula y comprueba todo (descargas, páginas, recortes, parseo) antes de borrar la captura anterior, que sobrevive a cualquier fallo; después borra la carpeta de salida y siembra, resuelve las rutas desde la raíz del repositorio (no desde donde se lance), valida `--as-of` y `--document` como `AAAA-MM-DD` (error de uso, código 2), y sin User-Agent da un error limpio y código 1. Las dos herramientas se prueban de punta a punta con una SEC de mentira (`tests/test_capture_golden.py`, `tests/test_verify_golden_sources.py`) y los instrumentos de las pruebas doradas, con datos malos (`tests/test_golden_instruments.py`); `test_golden_sources.py` comprueba además sin red que el 10-K de cada fila existe en los `submissions` congelados y es de un año que la celda admite (el suyo y los dos siguientes, porque una cifra comparativa sale de un informe posterior; solo dos años después si está reexpresada), que el estado es uno de los de su línea y que la fila es la que espera `ROW_LABELS`. Las cadenas de reexpresión de Coca-Cola se fijan enteras (`COCA_COLA_CHAINS`): el último valor está atado a `SOURCES.md`, los intermedios a `companyfacts`.

Si cambias el mapeo y falta un concepto que el recorte ya había dejado fuera por otra razón, o cambias el formato del recorte, **recaptura** (`capture_golden.py`) y lee el diff de las pruebas doradas.

**Files:**
- Create: `src/valor/fixtures.py`, `tools/capture_golden.py`, `tools/verify_golden_sources.py`, `tests/golden/AAPL/`, `tests/golden/KO/`, `tests/golden/SOURCES.md` (los tres últimos, generados por las herramientas)
- Test: `tests/test_fixtures.py`, `tests/golden_support.py` y `tests/golden_tables.py` (apoyo), `tests/test_golden_machinery.py`, `tests/test_golden_sources.py`, `tests/test_golden_tools.py`, `tests/test_capture_golden.py`, `tests/test_verify_golden_sources.py`, `tests/test_golden_instruments.py`, `tests/test_golden_real.py`

**Interfaces:**
- Consumes: `valor.cli.main` (Task 17), `load_us_gaap` (Task 9), `SecClient`, `document_url`, `URL_*` (Task 10), `scan_inline` (Task 16).
- Produces: `trim_companyfacts(body, *, min_end_year, filed_through=None)`, `trim_submissions(body, *, min_filed_year, filed_through=None)`, `trim_tickers(body, cik)`, `trim_submissions_page(body, *, min_filed_year, filed_through=None)`, `wanted_pages(body, *, min_filed_year, filed_through=None)`, `trim_inline_document(html)`, `seed_golden(cache_dir, *, cik, tickers, submissions, facts, fetched_on, documents=None, pages=None)`, `find_statement_row(document, printed, *, label=None, column=None) -> (estado financiero, fila) | None`; `python tools/capture_golden.py <TICKER> [--document AAAA-MM-DD] [--as-of AAAA-MM-DD]` escribe `tests/golden/<TICKER>/cache/`; `python tools/verify_golden_sources.py` escribe `tests/golden/SOURCES.md`; `golden_tables.APPLE`, `APPLE_EPS`, `COCA_COLA`, `APPLE_RESTATED`, `COCA_COLA_RESTATED`, `cells()`; `golden_support.fetch_and_read(capsys, tmp_path, cache, ticker) -> (report, accounts, lines)`, `assert_table(lines, expected, *, millions=True)`, `assert_restated(lines, expected, chains=None, *, year=None)`, `assert_no_conflict_and_no_inconsistency(lines, inconsistency_years)`, `load_tool(name)` y `assert_identities_passed(gaps, expected)`.

- [ ] **Step 1: Escribir las pruebas del recorte y del arnés, que fallan**

Fichero `tests/test_fixtures.py`:

```python
import json
from datetime import date

import pytest

from valor.fixtures import (
    seed_golden,
    trim_companyfacts,
    trim_inline_document,
    trim_submissions,
    trim_submissions_page,
    trim_tickers,
    wanted_pages,
)
from valor.http import CachedFetcher
from valor.sec.client import SecClient
from valor.sec.instance import scan_inline

from factories import (
    ACME_CIK,
    ACME_FILINGS,
    acme_html,
    acme_rows,
    facts_payload,
    submissions_payload,
    tickers_payload,
)


def quarterly(concept, filed, end, *, taxonomy="us-gaap", unit="USD", form="10-Q", val=1):
    return dict(taxonomy=taxonomy, concept=concept, unit=unit, end=end, val=val,
                accn=f"q-{filed}", fy=2021, fp="Q1", form=form, filed=filed)


def test_trim_companyfacts_keeps_every_concept_of_the_standard_taxonomies_not_just_mapped_ones():
    # Trimming by today's mapping would hide the very concept a golden failure says is missing.
    rows = acme_rows() + [
        dict(concept="SomethingNotMappedYet", unit="USD", start="2020-10-01", end="2021-09-30",
             val=1, accn="x", fy=2021, filed="2021-11-01"),
        dict(taxonomy="srt", concept="NotRead", unit="USD", start="2020-10-01",
             end="2021-09-30", val=1, accn="x", fy=2021, filed="2021-11-01")]
    trimmed = json.loads(trim_companyfacts(facts_payload(ACME_CIK, "Acme Corp", rows),
                                           min_end_year=2020))
    assert "SomethingNotMappedYet" in trimmed["facts"]["us-gaap"] and "Revenues" in trimmed[
        "facts"]["us-gaap"]
    assert "srt" not in trimmed["facts"]
    ends = {r["end"][:4] for r in trimmed["facts"]["us-gaap"]["Revenues"]["units"]["USD"]}
    assert ends == {"2020", "2021"} and trimmed["entityName"] == "Acme Corp"


def test_trim_companyfacts_keeps_quarterly_rows_since_the_second_latest_annual_report():
    # Annual reports were filed 2019-11-01, 2020-11-01 and 2021-11-01: the cut is 2020-11-01.
    rows = acme_rows() + [
        quarterly("Assets", "2019-08-01", "2019-06-30"),  # older than the cut: dropped
        quarterly("Assets", "2021-02-01", "2020-12-31"),  # kept
        quarterly("EntityCommonStockSharesOutstanding", "2022-05-01", "2022-04-20",
                  taxonomy="dei", unit="shares"),  # a later cover count: kept
    ]
    trimmed = json.loads(trim_companyfacts(facts_payload(ACME_CIK, "Acme Corp", rows),
                                           min_end_year=2019))
    q = [r for r in trimmed["facts"]["us-gaap"]["Assets"]["units"]["USD"] if r["form"] == "10-Q"]
    assert [r["filed"] for r in q] == ["2021-02-01"]
    [cover] = trimmed["facts"]["dei"]["EntityCommonStockSharesOutstanding"]["units"]["shares"]
    assert cover["filed"] == "2022-05-01"
    annual = {r["form"] for r in trimmed["facts"]["us-gaap"]["Revenues"]["units"]["USD"]}
    assert annual == {"10-K"}


def test_filed_through_freezes_the_data_as_of_a_day():
    # The FY2021 10-K (filed 2021-11-01) and a later 10-Q appear after the snapshot day.
    rows = acme_rows() + [quarterly("Assets", "2021-02-01", "2020-12-31"),
                          quarterly("Assets", "2022-02-01", "2021-12-31")]
    body = facts_payload(ACME_CIK, "Acme Corp", rows)
    snap = json.loads(trim_companyfacts(body, min_end_year=2019, filed_through="2021-06-30"))
    filed = {r["filed"] for u in snap["facts"]["us-gaap"]["Assets"]["units"].values() for r in u}
    assert max(filed) == "2021-02-01" and "2021-11-01" not in filed and "2022-02-01" not in filed
    subs = submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", ACME_FILINGS)
    recent = json.loads(trim_submissions(subs, min_filed_year=2019,
                                         filed_through="2021-06-30"))["filings"]["recent"]
    assert recent["filingDate"] == ["2019-11-01", "2020-11-01"]


def test_trim_inline_document_keeps_the_header_and_the_facts_and_drops_the_narrative():
    full = acme_html(2021)
    kept = trim_inline_document(full)
    assert b"Risk Factors" not in kept  # the narrative is gone
    args = dict(accession="a", form="10-K", filed=date(2021, 11, 1))
    assert scan_inline(kept, **args) == scan_inline(full, **args)
    [fact] = scan_inline(kept, **args).facts
    assert fact.concept == "acme:SubscriptionRevenue" and fact.value == 33_000_000


def test_trim_submissions_keeps_annual_filings_from_the_cutoff_and_drops_archive_pages():
    filings = ACME_FILINGS + [
        {"accessionNumber": "q", "filingDate": "2021-08-01", "reportDate": "2021-06-30",
         "form": "10-Q", "primaryDocument": "q.htm"}]
    body = submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", filings)
    data = json.loads(trim_submissions(body, min_filed_year=2020))
    recent = data["filings"]["recent"]
    assert recent["form"] == ["10-K", "10-K"] and recent["filingDate"] == ["2020-11-01", "2021-11-01"]
    assert data["filings"]["files"] == [] and data["sic"] == "3571"


def test_trim_tickers_keeps_every_class_of_one_company():
    body = json.dumps({"0": {"cik_str": 111, "ticker": "GOOGL", "title": "Alphabet"},
                       "1": {"cik_str": 111, "ticker": "GOOG", "title": "Alphabet"},
                       "2": {"cik_str": 2, "ticker": "X", "title": "Other"}}).encode()
    kept = json.loads(trim_tickers(body, 111))
    assert sorted(v["ticker"] for v in kept.values()) == ["GOOG", "GOOGL"]


def kept_filed(body, min_end_year=2019, **kw):
    """(form, filed) of every Assets row left after trimming."""
    trimmed = json.loads(trim_companyfacts(body, min_end_year=min_end_year, **kw))
    rows = trimmed["facts"]["us-gaap"]["Assets"]["units"]["USD"]
    return sorted({(r["form"], r["filed"]) for r in rows})


def test_a_10q_between_the_oldest_and_the_second_latest_annual_report_is_dropped():
    # 10-Ks filed 2019-11-01, 2020-11-01, 2021-11-01: the cut is 2020-11-01.
    body = facts_payload(ACME_CIK, "Acme Corp", acme_rows() + [
        quarterly("Assets", "2020-02-01", "2019-12-31"),  # between the oldest and the second latest
        quarterly("Assets", "2020-11-01", "2020-09-30"),  # filed exactly on the cut day
        quarterly("Assets", "2020-11-02", "2020-09-30", form="10-Q/A")])
    forms = kept_filed(body)
    assert ("10-Q", "2020-02-01") not in forms
    assert ("10-Q", "2020-11-01") in forms and ("10-Q/A", "2020-11-02") in forms


def test_only_annual_and_quarterly_forms_are_kept():
    body = facts_payload(ACME_CIK, "Acme Corp", acme_rows() + [
        quarterly("Assets", "2021-12-01", "2021-09-30", form="8-K"),
        quarterly("Assets", "2022-02-01", "2021-12-31", form="10-Q"),
        dict(concept="Assets", unit="USD", end="2020-09-30", val=1, accn="a", fy=2020,
             form="10-K/A", filed="2021-01-15")])
    forms = {form for form, _ in kept_filed(body)}
    assert forms == {"10-K", "10-K/A", "10-Q"}


def test_a_row_filed_exactly_on_the_snapshot_day_is_kept_and_the_next_day_is_not():
    body = facts_payload(ACME_CIK, "Acme Corp", acme_rows() + [
        quarterly("Assets", "2021-06-30", "2021-03-31"), quarterly("Assets", "2021-07-01", "2021-03-31")])
    filed = {f for _, f in kept_filed(body, filed_through="2021-06-30")}
    assert "2021-06-30" in filed and "2021-07-01" not in filed


def test_the_second_latest_annual_report_is_taken_as_of_the_snapshot_day():
    # As of 2021-06-30 the annual reports are 2019-11-01 and 2020-11-01, so the cut is 2019-11-01
    # and a 10-Q filed in 2020-02 belongs to the snapshot; the cut of today's data (2020-11-01)
    # would lose it.
    body = facts_payload(ACME_CIK, "Acme Corp", acme_rows() + [
        quarterly("Assets", "2020-02-01", "2019-12-31")])
    assert ("10-Q", "2020-02-01") in kept_filed(body, filed_through="2021-06-30")
    assert ("10-Q", "2020-02-01") not in kept_filed(body)


def inline_doc(namespace, body_extra="", header=True):
    head = ("<ix:header><ix:resources><xbrli:context id=\"FY\"><xbrli:entity><xbrli:identifier "
            "scheme=\"x\">1</xbrli:identifier></xbrli:entity><xbrli:period><xbrli:startDate>"
            "2020-10-01</xbrli:startDate><xbrli:endDate>2021-09-30</xbrli:endDate></xbrli:period>"
            "</xbrli:context><xbrli:unit id=\"usd\"><xbrli:measure>iso4217:USD</xbrli:measure>"
            "</xbrli:unit></ix:resources></ix:header>") if header else ""
    return (f'<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml" '
            f'xmlns:ix="{namespace}" xmlns:xbrli="http://www.xbrl.org/2003/instance" '
            f'xmlns:acme="http://acme.example/x"><body>{head}<h2>Risk Factors</h2>{body_extra}'
            "</body></html>").encode()


FACT = ('<p><ix:nonFraction name="acme:Thing" contextRef="FY" unitRef="usd" scale="6">33'
        "</ix:nonFraction> trailing prose</p>")
ARGS = dict(accession="a", form="10-K", filed=date(2021, 11, 1))


@pytest.mark.parametrize("namespace", ["http://www.xbrl.org/2008/inlineXBRL",
                                       "http://www.xbrl.org/2013/inlineXBRL"])
def test_trim_inline_document_knows_both_inline_xbrl_namespaces(namespace):
    full = inline_doc(namespace, FACT)
    kept = trim_inline_document(full)
    assert scan_inline(kept, **ARGS) == scan_inline(full, **ARGS)
    [fact] = scan_inline(kept, **ARGS).facts
    assert fact.value == 33_000_000


def test_trim_inline_document_keeps_a_nested_fact_once_and_drops_the_text_around_it():
    nested = ('<p><ix:nonFraction name="acme:Outer" contextRef="FY" unitRef="usd">'
              '<ix:nonFraction name="acme:Inner" contextRef="FY" unitRef="usd">5</ix:nonFraction>'
              "</ix:nonFraction> trailing prose</p>")
    kept = trim_inline_document(inline_doc("http://www.xbrl.org/2013/inlineXBRL", nested))
    assert kept.count(b"acme:Inner") == 1 and kept.count(b"acme:Outer") == 1
    assert b"trailing prose" not in kept


def test_trim_inline_document_refuses_what_the_strict_parse_would_refuse():
    # recover=True used to repair this, so a capture could never see that the real filing fails.
    broken = inline_doc("http://www.xbrl.org/2013/inlineXBRL", FACT + "<p>a&nbsp;b</p>")
    with pytest.raises(ValueError, match="xml_error"):
        trim_inline_document(broken)
    with pytest.raises(ValueError, match="xml_error"):
        trim_inline_document(inline_doc("http://www.xbrl.org/2013/inlineXBRL", FACT + "<p>"))


def test_trim_inline_document_with_no_inline_facts_is_an_error_not_an_empty_body():
    with pytest.raises(ValueError, match="no inline XBRL facts"):
        trim_inline_document(inline_doc("http://www.xbrl.org/2013/inlineXBRL", "<p>none</p>"))


def with_pages(body, pages):
    data = json.loads(body)
    data["filings"]["files"] = pages
    return json.dumps(data).encode()


PAGES = [{"name": "old.json", "filingFrom": "2001-01-01", "filingTo": "2016-12-31"},
         {"name": "mid.json", "filingFrom": "2017-01-01", "filingTo": "2019-12-31"},
         {"name": "future.json", "filingFrom": "2022-01-01", "filingTo": "2023-12-31"}]


def test_archive_pages_are_chosen_by_the_years_they_cover():
    body = with_pages(submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", ACME_FILINGS), PAGES)
    assert wanted_pages(body, min_filed_year=2017) == ["mid.json", "future.json"]
    assert wanted_pages(body, min_filed_year=2017, filed_through="2021-06-30") == ["mid.json"]
    kept = json.loads(trim_submissions(body, min_filed_year=2017, filed_through="2021-06-30"))
    assert [f["name"] for f in kept["filings"]["files"]] == ["mid.json"]


def test_trim_submissions_page_applies_the_same_cut_as_the_recent_block():
    page = json.dumps({
        "accessionNumber": ["a", "b", "c", "d"], "filingDate": ["2016-05-01", "2018-02-01",
                                                                 "2018-06-01", "2019-02-01"],
        "reportDate": ["2015-12-31", "2017-12-31", "2018-03-31", "2018-12-31"],
        "form": ["10-K", "10-K", "10-Q", "10-K"], "primaryDocument": ["a", "b", "c", "d"]}).encode()
    kept = json.loads(trim_submissions_page(page, min_filed_year=2017, filed_through="2018-12-31"))
    assert kept["accessionNumber"] == ["b"]


def test_seed_golden_writes_the_archive_pages_where_the_client_reads_them(tmp_path):
    page = json.dumps({"accessionNumber": ["old"], "filingDate": ["2018-02-01"],
                       "reportDate": ["2017-12-31"], "form": ["10-K"],
                       "primaryDocument": ["old.htm"]}).encode()
    subs = with_pages(submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", ACME_FILINGS),
                      [{"name": "mid.json", "filingFrom": "2017-01-01", "filingTo": "2019-12-31"}])
    seed_golden(tmp_path, cik=ACME_CIK, tickers=tickers_payload([(ACME_CIK, "ACME", "Acme Corp")]),
                submissions=subs, facts=facts_payload(ACME_CIK, "Acme Corp", acme_rows()),
                pages={"mid.json": page}, fetched_on="2026-10-21")
    sub = SecClient(CachedFetcher(tmp_path, offline=True)).submissions(str(ACME_CIK))
    assert "old" in {f.accession for f in sub.filings} and sub.unavailable == ()


def test_the_capture_and_the_engine_parse_an_inline_document_with_the_same_function():
    import valor.fixtures as fixtures
    import valor.sec.instance as instance

    assert fixtures.parse_inline_document is instance.parse_inline_document
    assert instance.INLINE_PARSER_OPTIONS == {"resolve_entities": False, "no_network": True}


def test_the_shared_parse_refuses_what_scan_inline_refuses_and_expands_nothing():
    from lxml import etree

    from valor.sec.instance import UnscannableDocument, parse_inline_document

    with pytest.raises(UnscannableDocument, match="xml_error"):
        parse_inline_document(b"<html><p>unclosed</html>")  # no recovery
    with pytest.raises(UnscannableDocument, match="unsupported_encoding"):
        parse_inline_document("﻿<html/>".encode("utf-16"))  # BOM the declaration cannot match
    bomb = b'<?xml version="1.0"?><!DOCTYPE h [<!ENTITY big "AAAA">]><h>&big;</h>'
    root = parse_inline_document(bomb)
    assert list(root)[0].tag is etree.Entity and "AAAA" not in "".join(root.itertext())


@pytest.mark.parametrize("entry, through, wanted", [
    ({"filingFrom": "2015-01-01", "filingTo": "2016-12-31"}, None, False),  # ends before the window
    ({"filingFrom": "2015-01-01", "filingTo": "2017-01-01"}, None, True),   # ends in its first year
    ({"filingFrom": "2021-06-30", "filingTo": "2021-12-31"}, "2021-06-30", True),   # starts that day
    ({"filingFrom": "2021-07-01", "filingTo": "2021-12-31"}, "2021-06-30", False),  # the next day
    ({"filingFrom": "2021-07-01", "filingTo": "2021-12-31"}, None, True),   # no snapshot: all
    ({}, "2021-06-30", True),                                               # undated: cannot tell
])
def test_an_archive_page_is_wanted_by_the_years_it_covers_to_the_day(entry, through, wanted):
    body = with_pages(submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", ACME_FILINGS),
                      [{"name": "p.json", **entry}])
    assert (wanted_pages(body, min_filed_year=2017, filed_through=through) == ["p.json"]) is wanted
```

Fichero `tests/golden_support.py`:

```python
"""Run `valor fetch` + `valor accounts` offline on a frozen cache and compare with a table."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from valor.cli import main

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = Path(__file__).parent / "golden"
M = Decimal(10**6)


def golden_cache(ticker: str) -> Path:
    cache = GOLDEN / ticker / "cache"
    if not cache.is_dir():
        message = (f"no frozen fixture for {ticker}: run `python tools/capture_golden.py {ticker}` "
                   "with VALOR_SEC_USER_AGENT set")
        if os.environ.get("VALOR_REQUIRE_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return cache


def run_offline(capsys, data_dir: Path, *argv: str) -> dict:
    code = main(list(argv), env={"VALOR_DATA_DIR": str(data_dir), "VALOR_OFFLINE": "1"})
    out = json.loads(capsys.readouterr().out)
    assert code == 0, out
    return out


def fetch_and_read(capsys, tmp_path: Path, cache: Path, ticker: str):
    shutil.copytree(cache, tmp_path / "cache")
    report = run_offline(capsys, tmp_path, "fetch", ticker, "--years", "12")
    accounts = run_offline(capsys, tmp_path, "accounts", ticker, "--years", "12")
    lines = {line["line_item"]: line["values"] for line in accounts["lines"]}
    return report, accounts, lines


def gaps_of(capsys, data_dir: Path, ticker: str) -> dict:
    return run_offline(capsys, data_dir, "gaps", ticker)


def stored_facts(data_dir: Path, company_id: str, *, interim: bool = False):
    from valor.cli import build_context
    from valor.config import load_config

    ctx = build_context(load_config({"VALOR_DATA_DIR": str(data_dir), "VALOR_OFFLINE": "1"}))
    try:
        return ctx.store.facts(company_id, interim=interim)
    finally:
        ctx.store.close()


def cached_body(cache: Path, url: str) -> bytes:
    from valor.http import CachedFetcher

    return CachedFetcher(cache, user_agent="golden", offline=True).get(url, max_age_days=None).body


def assert_identities_passed(gaps: dict, expected: dict[str, range]) -> None:
    """The identities that must have actually held, year by year: 'not reported failing' is not
    enough, because an identity whose input is missing is skipped, not passed."""
    passed = gaps["identities_passed"]
    for identity, years in expected.items():
        held = set(passed.get(identity, []))
        assert set(years) <= held, (identity, sorted(set(years) - held), gaps[
            "identities_not_checked_or_failed"])


def assert_table(lines, expected: dict[str, dict[int, str]], *, millions: bool = True) -> None:
    """expected: line_item -> fiscal year -> exact value (millions, or raw for per-share lines)."""
    for line, by_year in expected.items():
        for year, want in by_year.items():
            cell = lines[line][str(year)]
            assert cell["status"] == "official", (line, year, cell)
            got = Decimal(cell["value"])
            assert got == (Decimal(want) * M if millions else Decimal(want)), (line, year, got)


def assert_restated(lines, expected: dict[str, dict[int, str]],
                    chains: dict[str, list[str]] | None = None, *, year: int | None = None) -> None:
    """Figures a later report corrected: the latest value, official, flagged restated, with the
    whole chain of the earlier values kept (never a conflict, never silently the original).
    ``chains`` (line -> values in millions, oldest first) pins the chain exactly, for ``year``."""
    for line, by_year in expected.items():
        for fiscal_year, want in by_year.items():
            cell = lines[line][str(fiscal_year)]
            assert cell["status"] == "official", (line, fiscal_year, cell)
            assert Decimal(cell["value"]) == Decimal(want) * M, (line, fiscal_year, cell["value"])
            assert "restated" in cell["flags"], (line, fiscal_year, cell)
            assert "R" in cell["mark"], (line, fiscal_year, cell)  # the mark the reader sees
            history = cell["detail"]["history"]
            assert len(history) >= 3 and history[-1]["value"] == str(Decimal(want) * M), (
                line, fiscal_year, history)
            if chains is not None and fiscal_year == year:
                assert [h["value"] for h in history] == [str(Decimal(v) * M) for v in chains[line]], (
                    line, fiscal_year, history)


def assert_no_conflict_and_no_inconsistency(lines, inconsistency_years) -> None:
    """A conflict on ANY line is a failure (successive restatements are `restated`, so what is
    left in conflict would be a real disagreement between filings), and so is an inconsistent
    year among ``inconsistency_years``."""
    inconsistent = [(line, y) for line, by_year in lines.items() for y, cell in by_year.items()
                    if int(y) in inconsistency_years and cell["status"] == "official_inconsistent"]
    conflicts = [(line, y) for line, by_year in lines.items() for y, cell in by_year.items()
                 if cell["status"] == "conflict"]
    assert inconsistent == [] and conflicts == []


def load_tool(name: str):
    """Import ``tools/<name>.py`` (a script, not a package) so its ``main`` can be run in-process."""
    spec = importlib.util.spec_from_file_location(f"tool_{name}", ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ascii_locale(monkeypatch) -> None:
    """Make a file opened WITHOUT an explicit encoding use ASCII, as on a machine whose locale is
    not UTF-8 (Windows cp1252, a bare `C` locale with UTF-8 mode off). A tool that forgets
    ``encoding="utf-8"`` then fails on the first non-ASCII character it writes or reads."""
    real_open = io.open

    def locale_open(file, mode="r", buffering=-1, encoding=None, *args, **kwargs):
        if "b" not in mode and encoding in (None, "locale"):
            encoding = "ascii"
        return real_open(file, mode, buffering, encoding, *args, **kwargs)

    monkeypatch.setattr(io, "open", locale_open)
```

Fichero `tests/golden_tables.py`:

```python
"""The expected golden tables: figures as printed in each company's 10-K, never engine output.

If a golden test fails, the first suspect is the mapping or the engine; change a number here only
after re-reading it in the filing. ``tools/verify_golden_sources.py`` re-reads every cell in the
filing it came from and writes tests/golden/SOURCES.md.
"""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal

# USD millions, fiscal years ended late September. Apple Inc. Form 10-K.
APPLE = {
    "revenue": {2023: "383285", 2022: "394328", 2021: "365817", 2020: "274515", 2019: "260174"},
    "cost_of_sales": {2023: "214137", 2022: "223546", 2021: "212981", 2020: "169559", 2019: "161782"},
    "net_profit": {2023: "96995", 2022: "99803", 2021: "94680", 2020: "57411", 2019: "55256"},
    "total_assets": {2023: "352583", 2022: "352755", 2021: "351002", 2020: "323888", 2019: "338516"},
    "total_liabilities": {2023: "290437", 2022: "302083", 2021: "287912", 2020: "258549",
                          2019: "248028"},
    "equity_attrib": {2023: "62146", 2022: "50672", 2021: "63090", 2020: "65339", 2019: "90488"},
    "cfo": {2023: "110543", 2022: "122151", 2021: "104038", 2020: "80674", 2019: "69391"},
    "capex_ppe": {2023: "-10959", 2022: "-10708", 2021: "-11085", 2020: "-7309", 2019: "-10495"},
}
# Split-adjusted (4-for-1, August 2020): FY2019 is restated in the FY2020 10-K (11.89 before).
APPLE_EPS = {2023: "6.13", 2022: "6.11", 2021: "5.61", 2020: "3.28", 2019: "2.97"}

# USD millions, calendar years. The Coca-Cola Company Form 10-K.
COCA_COLA = {
    "revenue": {2023: "45754", 2022: "43004", 2021: "38655", 2020: "33014", 2019: "37266"},
    "net_profit": {2023: "10703", 2022: "9571", 2021: "9804", 2020: "7768", 2019: "8985"},
    "net_profit_attrib": {2023: "10714", 2022: "9542", 2021: "9771", 2020: "7747", 2019: "8920"},
    "total_assets": {2023: "97703", 2022: "92763", 2021: "94354", 2020: "87296", 2019: "86381"},
}

# Figures a later 10-K restated (or re-based). The engine keeps the latest report's value, flags
# the cell `restated` and keeps the whole chain in detail.history; the value below is the one of
# the latest report, read in the comparative column of the 10-K two years on.
# Coca-Cola 2017: restated by the FY2018 and FY2019 10-Ks (the 2017 cost of sales was 13,256,
# then 13,255, then 13,721).
COCA_COLA_RESTATED = {
    "cost_of_sales": {2017: "13721"},
    "gross_profit": {2017: "22491"},
    "sga": {2017: "12834"},
    "ebit": {2017: "7755"},
    "cfo": {2017: "7041"},
    "other_investing": {2017: "-80"},
    "cfi": {2017: "-2312"},
}
# The whole chain of each restated Coca-Cola figure, oldest report first (FY2017, FY2018, FY2019
# 10-K). The LAST value of each chain is the one tied to SOURCES.md (read in the comparative column
# of the FY2019 10-K); the earlier two come from the SEC company facts frozen in tests/golden/KO
# (the rows filed 2018-02-23 and 2019-02-21), and other_investing is the sign-flipped
# PaymentsForProceedsFromOtherInvestingActivities. Intermediate values are not in SOURCES.md.
COCA_COLA_CHAINS = {
    "cost_of_sales": ["13256", "13255", "13721"],
    "gross_profit": ["22154", "22155", "22491"],
    "sga": ["12496", "12654", "12834"],
    "ebit": ["7501", "7599", "7755"],
    "cfo": ["6995", "6930", "7041"],
    "other_investing": ["-126", "-93", "-80"],
    "cfi": ["-2385", "-2254", "-2312"],
}
# Apple 2021 other investing: -608 in the FY2021 10-K, -352 in the FY2022 one, -385 in FY2023.
APPLE_RESTATED = {"other_investing": {2021: "-385"}}

AAPL_CIK, KO_CIK = "320193", "21344"

# The row label each line carries in the statements, so a figure cannot be "found" in another
# row that happens to print the same number. (ticker, line) first, then the line alone.
ROW_LABELS = {
    ("KO", "net_profit"): r"^consolidated net income$",
    "revenue": r"^(total )?net (operating revenues|sales)$",
    "cost_of_sales": r"^total cost of sales$",
    "net_profit": r"^net income$",
    "net_profit_attrib": r"^net income attributable to shareowners",
    "total_assets": r"^total assets$",
    "total_liabilities": r"^total liabilities$",
    "equity_attrib": r"^total shareholders.? equity$",
    "cfo": r"^cash generated by operating activities$",
    "capex_ppe": r"^payments for acquisition of property, plant and equipment$",
    "eps_diluted": r"^diluted$",
    "gross_profit": r"^gross (margin|profit)$",
    "sga": r"^selling, general and administrative expenses$",
    "ebit": r"^operating income$",
    ("KO", "cost_of_sales"): r"^cost of goods sold$",
    ("KO", "cfo"): r"^net cash provided by operating activities$",
    ("KO", "other_investing"): r"^other investing activities$",
    ("KO", "cfi"): r"^net cash provided by \(used in\) investing activities$",
    ("AAPL", "other_investing"): r"^other$",
}

# The statement each line is read from, and the headings the verifier can find it under.
STATEMENT_KIND = {
    "revenue": "income", "cost_of_sales": "income", "gross_profit": "income", "sga": "income",
    "ebit": "income", "net_profit": "income", "net_profit_attrib": "income",
    "eps_diluted": "income",
    "total_assets": "balance", "total_liabilities": "balance", "equity_attrib": "balance",
    "cfo": "cash", "cfi": "cash", "capex_ppe": "cash", "other_investing": "cash",
}
STATEMENT_HEADINGS = {
    "income": r"^CONSOLIDATED STATEMENTS? OF (OPERATIONS|INCOME|EARNINGS)$",
    "balance": r"^CONSOLIDATED BALANCE SHEETS?$",
    "cash": r"^CONSOLIDATED STATEMENTS? OF CASH FLOWS$",
}


class Cell:
    def __init__(self, ticker: str, cik: str, line: str, year: int, value: str, per_share: bool,
                 restated: bool = False):
        self.ticker, self.cik, self.line, self.year = ticker, cik, line, year
        self.value, self.per_share, self.restated = value, per_share, restated

    @property
    def offsets(self) -> tuple[int, ...]:
        """Which 10-Ks to look in, as years after the fiscal year: a restated figure is only
        right in the latest report (two years on), never in the original."""
        return (2,) if self.restated else (0, 1, 2)

    @property
    def key(self) -> tuple[str, str, int]:
        return self.ticker, self.line, self.year

    @property
    def row_label(self) -> str:
        return ROW_LABELS.get((self.ticker, self.line)) or ROW_LABELS[self.line]

    @property
    def statement_heading(self) -> str:
        return STATEMENT_HEADINGS[STATEMENT_KIND[self.line]]

    def printed(self) -> str:
        """The figure as the statement prints it (no sign, thousands separators)."""
        number = Decimal(self.value.lstrip("-"))
        return str(number) if self.per_share else f"{int(number):,}"


def cells() -> Iterator[Cell]:
    for line, by_year in APPLE.items():
        for year, value in by_year.items():
            yield Cell("AAPL", AAPL_CIK, line, year, value, False)
    for year, value in APPLE_EPS.items():
        yield Cell("AAPL", AAPL_CIK, "eps_diluted", year, value, True)
    for line, by_year in COCA_COLA.items():
        for year, value in by_year.items():
            yield Cell("KO", KO_CIK, line, year, value, False)
    for line, by_year in COCA_COLA_RESTATED.items():
        for year, value in by_year.items():
            yield Cell("KO", KO_CIK, line, year, value, False, restated=True)
    for line, by_year in APPLE_RESTATED.items():
        for year, value in by_year.items():
            yield Cell("AAPL", AAPL_CIK, line, year, value, False, restated=True)
```

Fichero `tests/test_golden_machinery.py`:

```python
"""The golden harness itself, proven on a synthetic company (so it is exercised everywhere)."""

from golden_support import assert_table, fetch_and_read

from valor.fixtures import (
    seed_golden,
    trim_companyfacts,
    trim_inline_document,
    trim_submissions,
    trim_tickers,
)

from factories import (
    ACME_CIK,
    ACME_FILINGS,
    acme_document_url,
    acme_html,
    acme_rows,
    facts_payload,
    submissions_payload,
    tickers_payload,
)


def test_trimmed_fixture_round_trips_through_the_whole_offline_pipeline(capsys, tmp_path):
    cache = tmp_path / "frozen"
    seed_golden(
        cache, cik=ACME_CIK,
        tickers=trim_tickers(tickers_payload([(ACME_CIK, "ACME", "Acme Corp"), (7, "ZZ", "Z")]),
                             ACME_CIK),
        submissions=trim_submissions(
            submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", ACME_FILINGS),
            min_filed_year=2019),
        facts=trim_companyfacts(facts_payload(ACME_CIK, "Acme Corp", acme_rows()), min_end_year=2019),
        documents={acme_document_url(2021): trim_inline_document(acme_html(2021))},
        fetched_on="2026-10-21")
    report, accounts, lines = fetch_and_read(capsys, tmp_path / "run", cache, "ACME")
    # only the frozen filing is scanned; the others are said to be unavailable, never skipped
    scan = report["extension_scan"]
    assert sorted(scan.values(), key=str)[0] == "ok" and report["documents"] == 1
    assert [v.split(":")[0] for v in scan.values()].count("source_unavailable") == 2
    assert_table(lines, {"revenue": {2019: "100", 2020: "110", 2021: "120"},
                         "total_assets": {2021: "560"}, "cfo": {2020: "33"}})
```

Fichero `tests/test_golden_sources.py`:

```python
"""The golden tables must be traceable to the filings: one SOURCES.md row per cell."""

import os
import re

import pytest
from golden_support import GOLDEN, golden_cache
from golden_tables import cells

from valor.fixtures import find_statement_row
from valor.http import CachedFetcher
from valor.sec.client import SecClient

SOURCES = GOLDEN / "SOURCES.md"

FILING = b"""<html><body>
<p>The Company's net sales were 99,999 in a year.</p>
<p>CONSOLIDATED STATEMENTS OF OPERATIONS</p>
<table><tr><td>Total net sales</td><td>$</td><td>383,285</td><td>$</td><td>394,328</td></tr>
<tr><td>Diluted</td><td>$</td><td>6.13</td></tr></table>
<p>CONSOLIDATED STATEMENTS OF CASH FLOWS</p>
<table><tr><td>Payments for acquisition of PP&amp;E</td><td>(10,959</td><td>)</td></tr></table>
<p>Note 4 - Other</p>
<table><tr><td>Segment sales</td><td>77,777</td></tr></table>
</body></html>"""


def test_find_statement_row_reads_the_statement_tables_only():
    assert find_statement_row(FILING, "383,285") == (
        "CONSOLIDATED STATEMENTS OF OPERATIONS", "Total net sales")
    assert find_statement_row(FILING, "6.13") == (
        "CONSOLIDATED STATEMENTS OF OPERATIONS", "Diluted")
    assert find_statement_row(FILING, "10,959") == (
        "CONSOLIDATED STATEMENTS OF CASH FLOWS", "Payments for acquisition of PP&E")
    assert find_statement_row(FILING, "99,999") is None  # narrative, not a table
    assert find_statement_row(FILING, "77,777") is None  # a table in a note, after the statements
    assert find_statement_row(FILING, "1,234") is None


def test_find_statement_row_pins_the_row_label_and_the_year_column():
    # 394,328 is in the second column: the figure of the PREVIOUS year in this filing
    assert find_statement_row(FILING, "394,328", column=1) is not None
    assert find_statement_row(FILING, "394,328", column=0) is None
    assert find_statement_row(FILING, "383,285", label=r"^total net sales$", column=0) is not None
    assert find_statement_row(FILING, "383,285", label=r"^net income$", column=0) is None


def sources_rows():
    if not SOURCES.is_file():
        message = "no tests/golden/SOURCES.md: run `python tools/verify_golden_sources.py`"
        if os.environ.get("VALOR_REQUIRE_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return parse_sources(SOURCES.read_text(encoding="utf-8"))


def parse_sources(text):
    rows = {}
    for line in text.splitlines():
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) == 7 and parts[2].isdigit():
            rows[(parts[0], parts[1], int(parts[2]))] = parts
    return rows


def problems(rows, golden):
    """Everything wrong between SOURCES.md and the golden cells, as readable strings."""
    out = [f"no row for {c.key}" for c in golden if c.key not in rows]
    out += [f"{key} not found in its filing" for key, parts in rows.items()
            if parts[4] in ("NOT FOUND", "TODO", "")]
    out += [f"{c.key}: SOURCES.md has {rows[c.key][3]}, the table says {c.value}"
            for c in golden if c.key in rows and rows[c.key][3] != c.value]
    out += [f"row {key} is for a cell that is no longer golden"
            for key in set(rows) - {c.key for c in golden}]
    return out


def test_every_golden_cell_has_a_sources_row_that_names_a_filing_and_the_same_value():
    assert problems(sources_rows(), list(cells())) == []


def test_a_changed_golden_value_fails_against_sources_md():
    # SOURCES.md records the value the filing was checked against: editing only golden_tables.py
    # (to make a failing engine pass) leaves the two out of step, and this is what catches it.
    golden = list(cells())
    rows = sources_rows()
    changed = golden[0]
    changed.value = str(int(changed.value) + 1)
    assert problems(rows, golden) == [
        f"{changed.key}: SOURCES.md has {int(changed.value) - 1}, the table says {changed.value}"]


def test_a_row_missing_not_found_or_stale_in_sources_md_fails():
    golden = list(cells())
    rows = sources_rows()
    del rows[golden[0].key]
    rows[golden[1].key] = [*rows[golden[1].key][:4], "NOT FOUND", "", ""]
    rows[("ZZZ", "revenue", 1999)] = ["ZZZ", "revenue", "1999", "1", "x", "", ""]
    found = problems(rows, golden)
    assert len(found) == 3 and any("no row" in p for p in found)
    assert any("not found" in p for p in found) and any("no longer golden" in p for p in found)


def frozen_filings(golden):
    """ticker -> {(accession, period end)} of the 10-Ks in the frozen submissions (offline)."""
    out = {}
    for ticker, cik in sorted({(c.ticker, c.cik) for c in golden}):
        client = SecClient(CachedFetcher(golden_cache(ticker), offline=True))
        out[ticker] = {(f.accession, str(f.report_date)) for f in client.submissions(cik).annual_filings()}
    return out


def provenance_problems(rows, golden, filings):
    """What SOURCES.md claims about each cell that can be checked without the network: the 10-K
    it names exists in the frozen submissions and is one the verifier may use for that cell (the
    fiscal year's own, or a later one it allows: two years on for a restated figure), the
    statement is one the line is read from, and the row is the one the table expects."""
    by_key = {c.key: c for c in golden}
    out = []
    for key, parts in rows.items():
        cell = by_key.get(key)
        match = re.fullmatch(r"(\d{10}-\d{2}-\d{6}) \((\d{4}-\d{2}-\d{2})\)", parts[4])
        if not match or (match[1], match[2]) not in filings.get(key[0], set()):
            out.append(f"{key}: the 10-K {parts[4]!r} is not in the frozen submissions")
        elif cell and int(match[2][:4]) - cell.year not in cell.offsets:
            out.append(f"{key}: the 10-K of {match[2]} is not one allowed for fiscal year "
                       f"{cell.year} (years after: {cell.offsets})")
        if cell and not re.search(cell.statement_heading, parts[5]):
            out.append(f"{key}: the statement {parts[5]!r} is not one of {cell.statement_heading}")
        if cell and not re.search(cell.row_label, parts[6], re.I):
            out.append(f"{key}: the row {parts[6]!r} is not the expected {cell.row_label}")
    return out


def test_every_sources_row_names_a_10k_that_exists_and_the_row_the_table_expects():
    golden = list(cells())
    assert provenance_problems(sources_rows(), golden, frozen_filings(golden)) == []


def test_an_invented_filing_or_row_in_sources_md_is_caught():
    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    first, second, third = golden[0], golden[1], golden[2]
    rows[first.key] = [*rows[first.key][:4], "0000000000-00-000000 (2023-09-30)", *rows[first.key][5:]]
    rows[second.key] = [*rows[second.key][:6], "Some other row"]
    rows[third.key] = [*rows[third.key][:4], "", *rows[third.key][5:]]
    found = provenance_problems(rows, golden, filings)
    assert len(found) == 3
    assert any("not in the frozen submissions" in p and str(first.key) in p for p in found)
    assert any("not the expected" in p and str(second.key) in p for p in found)
    assert any(str(third.key) in p for p in found)


def test_a_real_10k_of_the_wrong_year_or_an_invented_statement_is_caught():
    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    newest, oldest = golden[0], golden[4]  # Apple revenue 2023 and 2019
    assert (newest.line, oldest.line, newest.ticker) == ("revenue", "revenue", "AAPL")
    rows[newest.key] = [*rows[newest.key][:4], rows[oldest.key][4], *rows[newest.key][5:]]
    rows[golden[1].key] = [*rows[golden[1].key][:5], "CONSOLIDATED BALANCE SHEETS",
                           rows[golden[1].key][6]]
    found = provenance_problems(rows, golden, filings)
    assert len(found) == 2
    assert any("not one allowed" in p and str(newest.key) in p for p in found)
    assert any("statement" in p and str(golden[1].key) in p for p in found)


def test_a_restated_figure_must_come_from_the_report_two_years_on():
    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    restated = next(c for c in golden if c.restated and c.ticker == "KO")
    accession, period = next(f for f in filings["KO"] if f[1].startswith(str(restated.year)))
    rows[restated.key] = [*rows[restated.key][:4], f"{accession} ({period})",
                          *rows[restated.key][5:]]
    assert any("not one allowed" in p for p in provenance_problems(rows, golden, filings))


STATEMENT_NAMES = {"income": "CONSOLIDATED STATEMENTS OF OPERATIONS",
                   "balance": "CONSOLIDATED BALANCE SHEETS",
                   "cash": "CONSOLIDATED STATEMENTS OF CASH FLOWS"}


@pytest.mark.parametrize("kind", sorted(STATEMENT_NAMES))
def test_each_kind_of_statement_rejects_the_heading_of_another_and_accepts_its_own(kind):
    from golden_tables import STATEMENT_KIND

    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    target = next(c for c in golden if STATEMENT_KIND[c.line] == kind and c.ticker == "AAPL")
    row = rows[target.key]
    assert not [p for p in provenance_problems({target.key: row}, golden, filings)]
    for other, heading in STATEMENT_NAMES.items():
        bad = {target.key: [*row[:5], heading, row[6]]}
        found = provenance_problems(bad, golden, filings)
        assert bool(found) is (other != kind), (kind, other, found)


def filing_of(filings, ticker, year):
    accession, period = next(f for f in sorted(filings[ticker]) if f[1].startswith(str(year)))
    return f"{accession} ({period})"


@pytest.mark.parametrize("offset, allowed", [(-1, False), (0, True), (1, True), (2, True),
                                             (3, False)])
def test_a_plain_cell_accepts_its_own_10k_and_the_next_two_and_nothing_else(offset, allowed):
    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    cell = next(c for c in golden if c.key == ("AAPL", "revenue", 2021))
    row = rows[cell.key]
    moved = {cell.key: [*row[:4], filing_of(filings, "AAPL", 2021 + offset), *row[5:]]}
    assert (provenance_problems(moved, golden, filings) == []) is allowed


@pytest.mark.parametrize("offset, allowed", [(0, False), (1, False), (2, True)])
def test_a_restated_cell_accepts_only_the_report_two_years_on(offset, allowed):
    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    cell = next(c for c in golden if c.restated and c.ticker == "KO" and c.line == "cfo")
    row = rows[cell.key]
    moved = {cell.key: [*row[:4], filing_of(filings, "KO", cell.year + offset), *row[5:]]}
    assert (provenance_problems(moved, golden, filings) == []) is allowed
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_fixtures.py tests/test_golden_machinery.py tests/test_golden_sources.py tests/test_golden_tools.py tests/test_capture_golden.py tests/test_verify_golden_sources.py tests/test_golden_instruments.py -q
```

Esperado: error de recolección, `ModuleNotFoundError: No module named 'valor.fixtures'`.

- [ ] **Step 3: Escribir el recorte de datos y las dos herramientas**

Fichero `src/valor/fixtures.py`:

```python
"""Frozen real-data fixtures: trim SEC payloads to what the engine reads, then seed a cache.

Used by ``tools/capture_golden.py`` (live network, once, by a person with a SEC User-Agent) and
by the golden tests (offline, forever after).
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from lxml import etree
from lxml import html as lxml_html

from valor.http import seed_cache
from valor.interim import INTERIM_FORMS
from valor.sec.client import (
    ANNUAL_FORMS,
    URL_FACTS,
    URL_SUBMISSIONS,
    URL_SUBMISSIONS_PAGE,
    URL_TICKERS,
    pad_cik,
)
from valor.sec.facts import TAXONOMIES
from valor.sec.instance import IX_NAMESPACES, parse_inline_document


def trim_companyfacts(body: bytes, *, min_end_year: int, filed_through: str | None = None) -> bytes:
    """Keep what the engine may read, NOT only what today's mapping reads.

    Trimming by the mapping would make the golden rule ("fix the mapping, never the table")
    circular: a concept the mapping lacks would already be gone from the frozen data. So the cut
    is by taxonomy (``us-gaap``, ``ifrs-full``, ``dei``, which carries the cover-page share
    count the split check reads) and by form: every annual-form row whose period ends in
    ``min_end_year`` or later, and the rows of the quarterly forms (10-Q, 10-QT and their
    amendments; not 8-K and the like) filed since the second most recent annual report. Those
    repeat year-end balances as comparatives and must not change a figure, so a golden test can
    prove it on real data.

    ``filed_through`` (an ISO date) drops every row filed after it, so that the frozen data is a
    snapshot as of that day: SEC data keeps growing, and a golden test that depends on "the 10-Qs
    after the last 10-K" must not change meaning when a new 10-K lands the day after a capture.
    """
    data = json.loads(body)
    annual_filed = sorted({r["filed"] for spec in _all_specs(data) for rows in
                           spec.get("units", {}).values() for r in rows
                           if _annual(r) and _through(r["filed"], filed_through)})
    cutoff = annual_filed[-2] if len(annual_filed) >= 2 else (annual_filed or ["0000"])[0]
    facts: dict[str, dict] = {}
    for taxonomy, concepts in data.get("facts", {}).items():
        if taxonomy not in TAXONOMIES:
            continue
        for name, spec in concepts.items():
            units = {}
            for unit, rows in spec.get("units", {}).items():
                kept = [r for r in rows if _through(r["filed"], filed_through)
                        and _keep(r, min_end_year, cutoff)]
                if kept:
                    units[unit] = kept
            if units:
                facts.setdefault(taxonomy, {})[name] = {**spec, "units": units}
    return json.dumps({"cik": data["cik"], "entityName": data["entityName"], "facts": facts},
                      separators=(",", ":")).encode()


def _all_specs(data: dict):
    for concepts in data.get("facts", {}).values():
        yield from concepts.values()


def _through(filed: str, filed_through: str | None) -> bool:
    return filed_through is None or filed <= filed_through


def _annual(row: dict) -> bool:
    return row["form"].removesuffix("/A") in ANNUAL_FORMS


def _keep(row: dict, min_end_year: int, cutoff: str) -> bool:
    if _annual(row):
        return int(row["end"][:4]) >= min_end_year
    return row["form"].removesuffix("/A") in INTERIM_FORMS and row["filed"] >= cutoff


def trim_submissions(body: bytes, *, min_filed_year: int, filed_through: str | None = None
                     ) -> bytes:
    """Keep the identity block and the annual filings filed in ``min_filed_year`` or later (and
    not after ``filed_through``, as in ``trim_companyfacts``).

    The archive pages (``filings.files``) that can hold such filings stay listed, and
    ``wanted_pages`` names them so the capture can freeze them too: the SEC's ``recent`` block
    only covers the latest ~1000 filings and moves with every new 8-K, so without the pages the
    window would depend on the day of the capture.
    """
    data = json.loads(body)
    keep = {k: data[k] for k in ("cik", "name", "tickers", "sic", "sicDescription") if k in data}
    files = [f for f in data["filings"].get("files", [])
             if _page_wanted(f, min_filed_year, filed_through)]
    return json.dumps({**keep, "filings": {
        "recent": _trim_columns(data["filings"]["recent"], min_filed_year, filed_through),
        "files": files}}, separators=(",", ":")).encode()


def trim_submissions_page(body: bytes, *, min_filed_year: int, filed_through: str | None = None
                          ) -> bytes:
    """One archive page of ``submissions``, cut like the ``recent`` block."""
    return json.dumps(_trim_columns(json.loads(body), min_filed_year, filed_through),
                      separators=(",", ":")).encode()


def wanted_pages(body: bytes, *, min_filed_year: int, filed_through: str | None = None
                 ) -> list[str]:
    """Names of the archive pages a capture must fetch and freeze."""
    files = json.loads(body)["filings"].get("files", [])
    return [f["name"] for f in files if _page_wanted(f, min_filed_year, filed_through)]


def _page_wanted(entry: dict, min_filed_year: int, filed_through: str | None) -> bool:
    last, first = entry.get("filingTo"), entry.get("filingFrom")
    if last and int(last[:4]) < min_filed_year:
        return False
    return not (first and filed_through and first > filed_through)


def _trim_columns(block: dict, min_filed_year: int, filed_through: str | None) -> dict:
    rows = [i for i, form in enumerate(block["form"])
            if form in ANNUAL_FORMS and int(block["filingDate"][i][:4]) >= min_filed_year
            and _through(block["filingDate"][i], filed_through)]
    return {k: [v[i] for i in rows] for k, v in block.items() if isinstance(v, list)}


def trim_tickers(body: bytes, cik: int) -> bytes:
    data = json.loads(body)
    kept = {k: v for k, v in data.items() if int(v["cik_str"]) == int(cik)}
    return json.dumps(kept, separators=(",", ":")).encode()


def trim_inline_document(html: bytes) -> bytes:
    """Keep only what the inline XBRL parser reads: the ``ix:header`` (contexts and units) and
    every outermost ``ix:nonFraction``, each in its own paragraph. A 1.5 MB annual report comes
    down to a few hundred KB; the narrative is dropped, so this is a parser fixture, not a copy
    of the report.

    The document is parsed by the very function ``scan_inline`` uses (no recovery, no entity
    expansion, no network): a filing the real parser would refuse is an error here, never a
    repaired extract that hides it (see ``parse_inline_document``)."""
    root = parse_inline_document(html)
    out = etree.Element(root.tag, nsmap=root.nsmap)
    body = etree.SubElement(out, "body")
    found = 0
    for ns in IX_NAMESPACES:
        for header in root.iter(f"{{{ns}}}header"):
            body.append(copy.deepcopy(header))
        for node in root.iter(f"{{{ns}}}nonFraction"):
            if node.getparent() is not None and node.getparent().tag == node.tag:
                continue  # a nested fact travels inside its parent
            item = copy.deepcopy(node)
            item.tail = None
            etree.SubElement(body, "p").append(item)
            found += 1
    if not found:
        raise ValueError("the document has no inline XBRL facts to keep")
    return etree.tostring(out, xml_declaration=True, encoding="utf-8")


def seed_golden(cache_dir: Path, *, cik: int, tickers: bytes, submissions: bytes,
                facts: bytes, fetched_on: str, documents: dict[str, bytes] | None = None,
                pages: dict[str, bytes] | None = None) -> None:
    """``documents`` maps a filing's URL to its (trimmed) body; ``pages`` maps the name of a
    ``submissions`` archive page to its (trimmed) body."""
    for url, body in (documents or {}).items():
        seed_cache(cache_dir, url, body, fetched_on)
    for name, body in (pages or {}).items():
        seed_cache(cache_dir, URL_SUBMISSIONS_PAGE.format(name=name), body, fetched_on)
    seed_cache(cache_dir, URL_TICKERS, tickers, fetched_on)
    seed_cache(cache_dir, URL_SUBMISSIONS.format(cik=pad_cik(cik)), submissions, fetched_on)
    seed_cache(cache_dir, URL_FACTS.format(cik=pad_cik(cik)), facts, fetched_on)


_STATEMENT = re.compile(r"CONSOLIDATED\s+(STATEMENTS?\s+OF\s+[A-Z ]+|BALANCE\s+SHEETS?)", re.I)


def find_statement_row(
    document: bytes, printed: str, *, label: str | None = None, column: int | None = None,
) -> tuple[str, str] | None:
    """Where a printed figure sits in a filing: (statement heading, row label), or None.

    Only the table right under a heading such as "CONSOLIDATED BALANCE SHEETS" counts, so a
    figure that merely appears in a note or in the narrative is not found. ``printed`` is the
    figure as the statement prints it, without sign: ``10,959`` or ``6.13``. ``label`` (a regex
    on the row's label) and ``column`` (0 is the latest year) pin it to the right row and year:
    without them a figure would be "found" in any row that prints the same number.
    """
    heading = ""
    for el in lxml_html.fromstring(document).iter():
        if not isinstance(el.tag, str):
            continue
        if el.tag == "table" and heading:
            statement, heading = heading, ""  # only the table right under the heading
            for tr in el.iter("tr"):
                cells = [re.sub(r"\s+", " ", "".join(td.itertext())).strip() for td in tr.iter("td")]
                cells = [c for c in cells if c and c not in ("$", ")", "%")]
                if len(cells) < 2 or (label and not re.search(label, cells[0], re.I)):
                    continue
                values = [c.strip("($)") for c in cells[1:]]
                if column is not None:
                    values = values[column:column + 1]
                if printed in values:
                    return statement, cells[0]
        elif el.tag in ("p", "div", "span") and el.text:
            text = el.text.strip()
            if len(text) < 90 and _STATEMENT.search(text):
                heading = re.sub(r"\s+", " ", text)
    return None
```

Fichero `tools/capture_golden.py`:

```python
"""Capture a frozen real-data fixture for the golden tests. Needs the network and a SEC User-Agent.

    VALOR_SEC_USER_AGENT="Your Name you@example.com" python tools/capture_golden.py AAPL
    ... python tools/capture_golden.py AAPL --document 2023-09-30 --as-of 2026-10-21

Writes tests/golden/<TICKER>/cache/ (trimmed ticker index, submissions, the archive pages of
submissions that can hold filings since MIN_YEAR, and company facts; with ``--document`` the trimmed
inline-XBRL annual report for that fiscal year-end) and tests/golden/<TICKER>/CAPTURED.txt (date,
size and the result of the strict parse). The paths hang from the repository, not from the
directory the tool is launched from. Everything is downloaded, trimmed and checked before the
previous capture of the ticker is deleted, so a failure leaves it as it was.

``--as-of`` (an ISO date) freezes the capture as of that day: nothing filed later is kept, so the
data is the same whenever you capture and a new 10-K the day after cannot change what the golden
tests mean (they use the 10-Qs filed after the last 10-K).

Trimming keeps every concept of the standard taxonomies (and the cover-page share counts), never
only the ones the mapping uses today: a capture that depended on the mapping would hide the very
concept a failing golden test says is missing. Recapture only when the fixture format changes,
and read the diff of the golden tests when you do.

The ``--document`` filing is first parsed whole, as strictly as the engine's inline reader parses
it. If it is refused, that is a finding: it is printed and nothing is frozen (the trimmed extract
would be well-formed XML whatever the original was).

Filings other than the ``--document`` one are not stored: the golden tests run without them, so
the extension scan reports ``source_unavailable`` for those years, said in the report.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
import tempfile
from collections.abc import Mapping
from datetime import date
from pathlib import Path

from valor.config import ConfigError, load_config, require_user_agent
from valor.fixtures import (
    seed_golden,
    trim_companyfacts,
    trim_inline_document,
    trim_submissions,
    trim_submissions_page,
    trim_tickers,
    wanted_pages,
)
from valor.http import CachedFetcher, FetchError, Transport, _httpx_transport
from valor.sec.client import (
    URL_FACTS,
    URL_SUBMISSIONS,
    URL_SUBMISSIONS_PAGE,
    URL_TICKERS,
    SecClient,
    document_url,
    pad_cik,
)

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_DIR = ROOT / "tests" / "golden"

# Fixed, not "today minus nine": a golden capture must not lose a year of history as time passes.
MIN_YEAR = 2017

_ISO_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def iso_day(text: str) -> str:
    """A calendar day as YYYY-MM-DD, nothing looser (2026-1-21 and 20261021 would silently match
    nothing in a string comparison)."""
    try:
        if not _ISO_DAY.fullmatch(text):
            raise ValueError(text)
        date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a day as YYYY-MM-DD") from None
    return text


def main(argv: list[str], *, env: Mapping[str, str] | None = None,
         transport: Transport = _httpx_transport, golden_dir: Path = GOLDEN_DIR,
         min_interval: float = 0.11) -> int:
    parser = argparse.ArgumentParser(prog="capture_golden")
    parser.add_argument("ticker")
    parser.add_argument("--document", metavar="REPORT_DATE", type=iso_day,
                        help="also keep the trimmed annual report with this period end (YYYY-MM-DD)")
    parser.add_argument("--as-of", metavar="DATE", default=None, type=iso_day,
                        help="keep only what was filed on or before this day (YYYY-MM-DD)")
    args = parser.parse_args(argv)
    ticker = args.ticker
    try:
        user_agent = require_user_agent(load_config(env))
    except ConfigError as exc:
        print(f"capture_golden: {exc}", file=sys.stderr)
        return 1
    # Everything is computed and checked BEFORE the previous capture is touched: a failed download,
    # a malformed payload or a refused filing must leave the files already frozen as they were.
    with tempfile.TemporaryDirectory() as tmp:
        fetcher = CachedFetcher(Path(tmp), user_agent=user_agent, transport=transport,
                                min_interval=min_interval)
        client = SecClient(fetcher)
        try:
            exact = [c for c in client.candidates(ticker) if ticker.upper() in c.tickers]
            if len(exact) != 1:
                print(f"{ticker!r} is not one exact SEC ticker", file=sys.stderr)
                return 1
            company = exact[0]
            cik = int(company.cik)
            tickers_body = fetcher.get(URL_TICKERS).body
            subs_body = fetcher.get(URL_SUBMISSIONS.format(cik=company.cik)).body
            pages = {name: trim_submissions_page(
                fetcher.get(URL_SUBMISSIONS_PAGE.format(name=name)).body,
                min_filed_year=MIN_YEAR, filed_through=args.as_of)
                for name in wanted_pages(subs_body, min_filed_year=MIN_YEAR,
                                         filed_through=args.as_of)}
            _, _, fetched_on = client.companyfacts(company.cik)
            facts_body = fetcher.get(URL_FACTS.format(cik=pad_cik(company.cik))).body
            documents: dict[str, bytes] = {}
            if args.document:
                wanted = date.fromisoformat(args.document)
                sub = client.submissions(company.cik)
                filing = next((f for f in sub.annual_filings() if f.report_date == wanted), None)
                if filing is None:
                    print(f"no annual report for the period ending {wanted}", file=sys.stderr)
                    return 1
                url = document_url(sub.cik, filing)
                try:  # the strict parse of the whole filing, the one scan_inline does
                    documents[url] = trim_inline_document(fetcher.get(url, max_age_days=None).body)
                except ValueError as exc:
                    print(f"FINDING: the engine's inline reader refuses {url}: {exc}\n"
                          "nothing was frozen", file=sys.stderr)
                    return 1
            tickers = trim_tickers(tickers_body, cik)
            submissions = trim_submissions(subs_body, min_filed_year=MIN_YEAR,
                                           filed_through=args.as_of)
            facts = trim_companyfacts(facts_body, min_end_year=MIN_YEAR, filed_through=args.as_of)
        except (FetchError, ValueError, KeyError, TypeError) as exc:
            print(f"capture_golden: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1

    out = golden_dir / ticker.upper() / "cache"
    if out.exists():
        shutil.rmtree(out)  # seed_golden only writes: an older capture must not survive
    seed_golden(out, cik=cik, tickers=tickers, submissions=submissions, facts=facts,
                documents=documents, pages=pages, fetched_on=fetched_on.isoformat())
    size = sum(p.stat().st_size for p in out.iterdir())
    (out.parent / "CAPTURED.txt").write_text(
        f"{company.name} (CIK {company.cik}) captured {fetched_on.isoformat()}, {size} bytes, "
        f"{len(documents)} document(s), {len(pages)} archive page(s), "
        f"as of {args.as_of or 'capture day'}"
        + (", strict parse: ok" if documents else "") + "\n", encoding="utf-8")
    print(f"captured {company.name}: {size} bytes in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
```

Fichero `tools/verify_golden_sources.py`:

```python
"""Re-read every golden cell in the filing it came from and write tests/golden/SOURCES.md.

    VALOR_SEC_USER_AGENT="Your Name you@example.com" python tools/verify_golden_sources.py

For each figure of tests/golden_tables.py it looks for the printed number in the statement tables
(balance sheet, income statement, cash flow) of the 10-K for that fiscal year, in the row with
the expected label and the column of that year, then of the two following 10-Ks (comparatives:
Apple's split-adjusted FY2019 EPS only exists from the FY2020 one).
A cell found nowhere is written as NOT FOUND and the exit status is 1: either the table or the
fixture is wrong. This checks the figure against the filing's HTML, not against the XBRL.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from golden_tables import cells  # noqa: E402

from valor.config import ConfigError, load_config, require_user_agent  # noqa: E402
from valor.fixtures import find_statement_row  # noqa: E402
from valor.http import CachedFetcher, Transport, _httpx_transport  # noqa: E402
from valor.sec.client import SecClient, document_url  # noqa: E402

OUT = ROOT / "tests" / "golden" / "SOURCES.md"
HEADER = """# Golden sources

Every figure of `tests/golden_tables.py`, with the 10-K it was read from. Generated by
`tools/verify_golden_sources.py`, which finds the printed number in the statement table of the
filing itself; do not edit by hand. "Fiscal-year 10-K" is the report for that year; a comparative
column of a later 10-K is used only when the original is not found there (restated or re-based);
a cell marked restated is looked up only two years on, where the latest report prints it.

| Ticker | Line | FY | Value | 10-K (accession, period end) | Statement | Row |
|---|---|---|---|---|---|---|
"""


def main(argv: list[str] | None = None, *, env: Mapping[str, str] | None = None,
         transport: Transport = _httpx_transport, out: Path = OUT, min_interval: float = 0.11
         ) -> int:
    argparse.ArgumentParser(
        prog="verify_golden_sources",
        description="Re-read every golden cell in its 10-K and write tests/golden/SOURCES.md "
                    "(live SEC requests; needs VALOR_SEC_USER_AGENT).").parse_args(argv)
    try:
        user_agent = require_user_agent(load_config(env))
    except ConfigError as exc:
        print(f"verify_golden_sources: {exc}", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        fetcher = CachedFetcher(Path(tmp), user_agent=user_agent, transport=transport,
                                min_interval=min_interval)
        client = SecClient(fetcher)
        subs: dict[str, object] = {}
        bodies: dict[str, bytes] = {}
        rows, missing = [], 0
        for cell in cells():
            sub = subs.setdefault(cell.cik, client.submissions(cell.cik))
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
            else:
                where, heading, label, missing = "NOT FOUND", "", "", missing + 1
            rows.append(f"| {cell.ticker} | {cell.line} | {cell.year} | {cell.value} | {where} | "
                        f"{heading} | {label} |")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(HEADER + "\n".join(rows) + "\n", encoding="utf-8")
    print(f"{len(rows)} cells, {missing} not found: {out}")
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Fichero `tests/test_golden_tools.py` (las herramientas se pueden sondear sin red: `--help` imprime el uso y no hace nada más):

```python
"""The golden tools must be safe to probe: --help prints usage and never touches the network."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_tool(name, tmp_path, *args):
    # A fake HOME and no User-Agent: if the tool ran for real it would fail on the missing
    # User-Agent (and could never reach the network).
    env = {k: v for k, v in os.environ.items() if not k.startswith("VALOR_")}
    env["HOME"] = str(tmp_path)
    return subprocess.run([sys.executable, str(ROOT / "tools" / name), *args], cwd=tmp_path,
                          env=env, capture_output=True, text=True, timeout=60)


def test_verify_golden_sources_help_prints_usage_and_does_nothing_else(tmp_path):
    done = run_tool("verify_golden_sources.py", tmp_path, "--help")
    assert done.returncode == 0 and "usage" in done.stdout.lower()
    assert not (tmp_path / "tests").exists()


def test_capture_golden_help_prints_usage(tmp_path):
    done = run_tool("capture_golden.py", tmp_path, "--help")
    assert done.returncode == 0 and "usage" in done.stdout.lower()


def test_verify_golden_sources_rejects_unknown_arguments(tmp_path):
    done = run_tool("verify_golden_sources.py", tmp_path, "--bogus")
    assert done.returncode == 2 and "unrecognized" in done.stderr
```

Fichero `tests/test_capture_golden.py` (`capture_golden.py` de punta a punta contra una SEC de mentira, sin red y con un HOME falso):

```python
"""tools/capture_golden.py run end to end against a fake SEC (no network, a fake HOME)."""

import json
from datetime import date

import pytest
from golden_support import ascii_locale, load_tool

from valor.http import CachedFetcher, OfflineMiss
from valor.sec.client import (
    URL_FACTS,
    URL_SUBMISSIONS,
    URL_SUBMISSIONS_PAGE,
    URL_TICKERS,
    SecClient,
    pad_cik,
)

from factories import (
    ACME_CIK,
    ACME_FILINGS,
    acme_document_url,
    acme_html,
    acme_rows,
    facts_payload,
    submissions_payload,
    tickers_payload,
)

UA = "Test Agent test@example.invalid"
PAGE_MID, PAGE_OLD = "mid.json", "old.json"
PAGE_EDGE, PAGE_CUT, PAGE_LATE = "edge.json", "cut.json", "late.json"


@pytest.fixture
def capture():
    return load_tool("capture_golden")


@pytest.fixture(autouse=True)
def fake_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))  # never the real ~/.config


class FakeSec:
    """The SEC of a synthetic company; records every URL asked for."""

    def __init__(self, *, document=None, replace=None, status=None, name="Acme Corp"):
        quarterly = [
            {"accessionNumber": "q1", "filingDate": "2021-02-01", "reportDate": "2020-12-31",
             "form": "10-Q", "primaryDocument": "q1.htm"}]
        subs = json.loads(submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571",
                                              ACME_FILINGS + quarterly))
        subs["filings"]["files"] = [
            {"name": PAGE_OLD, "filingFrom": "2001-01-01", "filingTo": "2016-12-31"},
            {"name": PAGE_MID, "filingFrom": "2017-01-01", "filingTo": "2018-12-31"},
            {"name": PAGE_EDGE, "filingFrom": "2015-01-01", "filingTo": "2017-03-31"},
            {"name": PAGE_CUT, "filingFrom": "2021-06-30", "filingTo": "2021-12-31"},
            {"name": PAGE_LATE, "filingFrom": "2021-07-01", "filingTo": "2022-12-31"}]
        # the middle page holds, besides the 10-K to keep, what the cut must drop
        page = {"accessionNumber": ["x17", "q18", "x16", "x22"],
                "filingDate": ["2018-02-01", "2018-05-01", "2016-02-01", "2022-02-01"],
                "reportDate": ["2017-09-30", "2018-03-31", "2015-09-30", "2021-09-30"],
                "form": ["10-K", "10-Q", "10-K", "10-K"],
                "primaryDocument": ["x17.htm", "q18.htm", "x16.htm", "x22.htm"]}
        edge = {"accessionNumber": ["e17"], "filingDate": ["2017-02-01"],
                "reportDate": ["2016-09-30"], "form": ["10-K"], "primaryDocument": ["e17.htm"]}
        late = {"accessionNumber": ["l22"], "filingDate": ["2022-02-01"],
                "reportDate": ["2021-09-30"], "form": ["10-K"], "primaryDocument": ["l22.htm"]}
        on_cut = {"accessionNumber": ["c21"], "filingDate": ["2021-06-30"],
                  "reportDate": ["2021-03-31"], "form": ["10-K"], "primaryDocument": ["c21.htm"]}
        rows = acme_rows() + [dict(concept="Assets", unit="USD", end="2018-09-30", val=1,
                                   accn="x", fy=2018, filed="2018-11-01"),
                                   *(dict(concept="Assets", unit="USD", end="2020-12-31", val=1,
                                          accn=f"q{day}", fy=2021, fp="Q1", form="10-Q", filed=day)
                                     for day in ("2021-02-01", "2021-07-01"))]
        self.urls: list[str] = []
        self.headers: list[dict[str, str]] = []
        self.bodies = {
            URL_TICKERS: tickers_payload([(ACME_CIK, "ACME", name), (7, "ZZ", "Z")]),
            URL_SUBMISSIONS.format(cik=pad_cik(ACME_CIK)): json.dumps(subs).encode(),
            URL_SUBMISSIONS_PAGE.format(name=PAGE_MID): json.dumps(page).encode(),
            URL_SUBMISSIONS_PAGE.format(name=PAGE_EDGE): json.dumps(edge).encode(),
            URL_SUBMISSIONS_PAGE.format(name=PAGE_CUT): json.dumps(on_cut).encode(),
            URL_SUBMISSIONS_PAGE.format(name=PAGE_LATE): json.dumps(late).encode(),
            URL_FACTS.format(cik=pad_cik(ACME_CIK)): facts_payload(ACME_CIK, "Acme Corp", rows),
            acme_document_url(2020): document or acme_html(2020)}
        self.bodies.update(replace or {})
        self.status = status or {}  # url -> HTTP status to answer instead of 200

    def __call__(self, url, headers):
        self.urls.append(url)
        self.headers.append(headers)
        if url in self.status:
            return self.status[url], b""
        if url in self.bodies:
            return 200, self.bodies[url]
        return 404, b""


def run(capture, tmp_path, sec, *argv, env=None):
    out = tmp_path / "golden"
    code = capture.main(list(argv), env={"VALOR_SEC_USER_AGENT": UA} if env is None else env,
                        transport=sec, golden_dir=out, min_interval=0)
    return code, out


def frozen(out):
    return SecClient(CachedFetcher(out / "ACME" / "cache", offline=True))


def test_capture_freezes_the_trimmed_data_as_of_the_day_and_the_pages_it_needs(
        capture, tmp_path):
    sec = FakeSec()
    code, out = run(capture, tmp_path, sec, "ACME", "--document", "2020-09-30",
                    "--as-of", "2021-06-30")
    assert code == 0
    client = frozen(out)
    sub = client.submissions(str(ACME_CIK))
    filed = {f.filed for f in sub.filings}
    # as of the day (T04): the FY2021 10-K (2021-11-01) is not there; the archive page is
    assert date(2021, 11, 1) not in filed
    assert "x17" in {f.accession for f in sub.filings} and sub.unavailable == ()
    # the page that ends before MIN_YEAR is not frozen (the client may ask for it, the SEC has it)
    cache = CachedFetcher(out / "ACME" / "cache", offline=True)
    with pytest.raises(OfflineMiss):
        cache.get(URL_SUBMISSIONS_PAGE.format(name=PAGE_OLD))
    _, facts, _ = client.companyfacts(str(ACME_CIK))
    assert max(f.filed for f in facts) == date(2021, 2, 1)  # the 10-Q of the snapshot, no later
    # the document is trimmed (T06) and the capture says its strict parse was fine
    doc = CachedFetcher(out / "ACME" / "cache", offline=True).get(
        acme_document_url(2020), max_age_days=None).body
    assert b"Risk Factors" not in doc
    note = (out / "ACME" / "CAPTURED.txt").read_text(encoding="utf-8")
    assert "strict parse: ok" in note and "1 document(s)" in note and "2021-06-30" in note


def test_capture_cuts_the_history_at_a_fixed_year(capture, tmp_path, monkeypatch):
    assert capture.MIN_YEAR == 2017
    monkeypatch.setattr(capture, "MIN_YEAR", 2020)
    code, out = run(capture, tmp_path, FakeSec(), "ACME")
    assert code == 0
    _, facts, _ = frozen(out).companyfacts(str(ACME_CIK))
    assert min(f.end.year for f in facts) == 2020
    years = {f.filed.year for f in frozen(out).submissions(str(ACME_CIK)).filings}
    assert 2019 not in years


def test_capture_deletes_an_older_capture_before_writing(capture, tmp_path):
    out = tmp_path / "golden"
    stale = out / "ACME" / "cache"
    stale.mkdir(parents=True)
    (stale / "stale-document.body").write_bytes(b"old")
    code, _ = run(capture, tmp_path, FakeSec(), "ACME")
    assert code == 0 and not (stale / "stale-document.body").exists()
    assert "0 document(s)" in (out / "ACME" / "CAPTURED.txt").read_text(encoding="utf-8")


def test_capture_refuses_a_document_the_strict_parse_refuses_and_freezes_nothing(
        capture, tmp_path, capsys):
    broken = acme_html(2020).replace(b"Risk Factors", b"Risk&nbsp;Factors")
    code, out = run(capture, tmp_path, FakeSec(document=broken), "ACME", "--document", "2020-09-30")
    assert code == 1 and not out.exists()
    err = capsys.readouterr().err
    assert "xml_error" in err and "nbsp" in err


def test_capture_without_a_user_agent_is_a_clean_error_and_asks_nothing(capture, tmp_path, capsys):
    sec = FakeSec()
    code, out = run(capture, tmp_path, sec, "ACME", env={})
    assert code == 1 and sec.urls == [] and not out.exists()
    err = capsys.readouterr().err
    assert "User-Agent" in err and "Traceback" not in err


def test_capture_sends_the_user_agent_but_never_writes_it(capture, tmp_path):
    sec = FakeSec()
    code, out = run(capture, tmp_path, sec, "ACME")
    assert code == 0 and all(h.get("User-Agent") == UA for h in sec.headers)
    for path in out.rglob("*"):
        if path.is_file():
            assert UA.encode() not in path.read_bytes() and b"example.invalid" not in path.read_bytes()


@pytest.mark.parametrize("bad", ["21/10/2026", "2026-1-21", "20261021", "2026-13-01", ""])
def test_capture_rejects_a_malformed_as_of_with_a_usage_error(capture, tmp_path, bad):
    with pytest.raises(SystemExit) as exit_:
        run(capture, tmp_path, FakeSec(), "ACME", "--as-of", bad)
    assert exit_.value.code == 2


def test_the_tools_write_where_the_repo_is_not_where_the_shell_is(capture):
    verify = load_tool("verify_golden_sources")
    root = capture.ROOT
    assert (root / "src" / "valor").is_dir()
    assert capture.GOLDEN_DIR == root / "tests" / "golden"
    assert verify.OUT == root / "tests" / "golden" / "SOURCES.md"


def test_verify_without_a_user_agent_is_a_clean_error(tmp_path, capsys):
    verify = load_tool("verify_golden_sources")
    assert verify.main([], env={}, out=tmp_path / "SOURCES.md") == 1
    err = capsys.readouterr().err
    assert "User-Agent" in err and "Traceback" not in err and not (tmp_path / "SOURCES.md").exists()


SUBS = URL_SUBMISSIONS.format(cik=pad_cik(ACME_CIK))


def previous_capture(tmp_path):
    cache = tmp_path / "golden" / "ACME" / "cache"
    cache.mkdir(parents=True)
    (cache / "previous.body").write_bytes(b"previous")
    (cache.parent / "CAPTURED.txt").write_text("previous\n", encoding="utf-8")
    return cache


def assert_previous_capture_intact(cache):
    assert (cache / "previous.body").read_bytes() == b"previous"
    assert (cache.parent / "CAPTURED.txt").read_text(encoding="utf-8") == "previous\n"


def test_archive_pages_are_followed_at_the_edges_and_cut_like_the_rest(capture, tmp_path):
    code, out = run(capture, tmp_path, FakeSec(), "ACME", "--as-of", "2021-06-30")
    assert code == 0
    cache = CachedFetcher(out / "ACME" / "cache", offline=True)

    def page(name):
        return json.loads(cache.get(URL_SUBMISSIONS_PAGE.format(name=name)).body)

    # a page ending in MIN_YEAR and one starting on the snapshot day are frozen...
    assert page(PAGE_EDGE)["accessionNumber"] == ["e17"]
    assert page(PAGE_CUT)["accessionNumber"] == ["c21"]
    # ...one starting the day after is not, nor one that ends before MIN_YEAR
    for name in (PAGE_LATE, PAGE_OLD):
        with pytest.raises(OfflineMiss):
            cache.get(URL_SUBMISSIONS_PAGE.format(name=name))
    # and the page that is frozen is cut: annual filings of the window and of the snapshot only
    assert page(PAGE_MID)["accessionNumber"] == ["x17"]
    listed = json.loads(cache.get(SUBS).body)["filings"]["files"]
    assert [f["name"] for f in listed] == [PAGE_MID, PAGE_EDGE, PAGE_CUT]


def test_capture_with_a_malformed_document_date_is_a_usage_error_before_any_download(
        capture, tmp_path):
    sec = FakeSec()
    with pytest.raises(SystemExit) as exit_:
        run(capture, tmp_path, sec, "ACME", "--document", "2020-9-30")
    assert exit_.value.code == 2 and sec.urls == []


@pytest.mark.parametrize("failing", [URL_FACTS.format(cik=pad_cik(ACME_CIK)),
                                     URL_SUBMISSIONS_PAGE.format(name=PAGE_MID), SUBS])
def test_a_failed_download_is_a_clean_error_and_leaves_the_previous_capture(
        capture, tmp_path, capsys, failing):
    cache = previous_capture(tmp_path)
    code, _ = run(capture, tmp_path, FakeSec(status={failing: 500}), "ACME")
    err = capsys.readouterr().err
    assert code == 1 and "HTTP 500" in err and "Traceback" not in err
    assert_previous_capture_intact(cache)


def test_a_malformed_submissions_row_is_a_clean_error_and_leaves_the_previous_capture(
        capture, tmp_path, capsys):
    cache = previous_capture(tmp_path)
    subs = json.loads(FakeSec().bodies[SUBS])
    del subs["filings"]["recent"]["filingDate"]
    code, _ = run(capture, tmp_path, FakeSec(replace={SUBS: json.dumps(subs).encode()}), "ACME")
    assert code == 1 and "Traceback" not in capsys.readouterr().err
    assert_previous_capture_intact(cache)


def test_a_document_without_inline_facts_is_refused_and_leaves_the_previous_capture(
        capture, tmp_path, capsys):
    cache = previous_capture(tmp_path)
    plain = b"<html><body><p>no facts</p></body></html>"
    code, _ = run(capture, tmp_path, FakeSec(document=plain), "ACME", "--document", "2020-09-30")
    err = capsys.readouterr().err
    assert code == 1 and "FINDING" in err and "no inline XBRL facts" in err
    assert_previous_capture_intact(cache)


def test_a_capture_without_a_document_does_not_claim_a_strict_parse(capture, tmp_path):
    code, out = run(capture, tmp_path, FakeSec(), "ACME")
    assert code == 0
    note = (out / "ACME" / "CAPTURED.txt").read_text(encoding="utf-8")
    assert "strict parse" not in note and "0 document(s)" in note


def test_the_capture_note_is_utf8_even_when_the_locale_is_not(capture, tmp_path, monkeypatch):
    ascii_locale(monkeypatch)
    code, out = run(capture, tmp_path, FakeSec(name="Acm\u00e9 Corp\u2019s"), "ACME")
    assert code == 0
    assert "Acm\u00e9 Corp\u2019s".encode("utf-8") in (out / "ACME" / "CAPTURED.txt").read_bytes()


def test_a_period_with_no_annual_report_is_an_error_and_leaves_the_previous_capture(
        capture, tmp_path, capsys):
    cache = previous_capture(tmp_path)
    code, _ = run(capture, tmp_path, FakeSec(), "ACME", "--document", "1999-09-30")
    assert code == 1 and "no annual report for the period ending 1999-09-30" in (
        capsys.readouterr().err)
    assert_previous_capture_intact(cache)
```


Fichero `tests/test_golden_instruments.py` (los instrumentos de las pruebas doradas, demostrados con datos malos):

```python
"""The golden instruments, shown to fail on bad data: an assertion that only ever saw good data
could be empty and nobody would know."""

import pytest
from golden_support import (
    GOLDEN,
    assert_identities_passed,
    assert_no_conflict_and_no_inconsistency,
    assert_restated,
    assert_table,
    golden_cache,
)

M = 10**6


def cell(value, status="official", **extra):
    return {"status": status, "value": str(value), **extra}


def test_assert_table_fails_on_a_wrong_value_a_wrong_status_and_a_missing_year():
    lines = {"revenue": {"2023": cell(5 * M)}}
    assert_table(lines, {"revenue": {2023: "5"}})
    with pytest.raises(AssertionError):
        assert_table(lines, {"revenue": {2023: "6"}})
    with pytest.raises(AssertionError):
        assert_table({"revenue": {"2023": cell(5 * M, "conflict")}}, {"revenue": {2023: "5"}})
    with pytest.raises(KeyError):
        assert_table(lines, {"revenue": {2022: "5"}})


def test_assert_table_per_share_lines_are_not_scaled():
    lines = {"eps": {"2023": cell("6.13")}}
    assert_table(lines, {"eps": {2023: "6.13"}}, millions=False)
    with pytest.raises(AssertionError):
        assert_table(lines, {"eps": {2023: "6.13"}})  # scaled by a million: must not match


def restated(value, history, flags=("restated",), status="official", mark="✓R"):
    return {"status": status, "value": str(value), "flags": list(flags), "mark": mark,
            "detail": {"history": [{"value": str(v)} for v in history]}}


GOOD = {"cfo": {"2017": restated(3 * M, [1 * M, 2 * M, 3 * M])}}


def test_assert_restated_accepts_the_whole_chain_and_pins_it():
    assert_restated(GOOD, {"cfo": {2017: "3"}})
    assert_restated(GOOD, {"cfo": {2017: "3"}}, {"cfo": ["1", "2", "3"]}, year=2017)


@pytest.mark.parametrize("bad", [
    restated(3 * M, [1 * M, 2 * M, 3 * M], flags=()),               # not flagged restated
    restated(3 * M, [1 * M, 2 * M, 3 * M], status="conflict"),      # a conflict
    restated(3 * M, [2 * M, 3 * M]),                                 # a chain cut short
    restated(3 * M, [1 * M, 2 * M, 4 * M]),                          # the last is not the value
    restated(2 * M, [1 * M, 2 * M, 3 * M]),                          # not the latest value
    restated(3 * M, [1 * M, 2 * M, 3 * M], mark="✓"),                # the reader sees no R
])
def test_assert_restated_fails_on_each_way_a_restatement_can_go_wrong(bad):
    with pytest.raises(AssertionError):
        assert_restated({"cfo": {"2017": bad}}, {"cfo": {2017: "3"}})


def test_assert_restated_fails_when_the_pinned_chain_differs():
    with pytest.raises(AssertionError):
        assert_restated(GOOD, {"cfo": {2017: "3"}}, {"cfo": ["9", "2", "3"]}, year=2017)


def test_assert_identities_passed_needs_every_year_to_have_held():
    gaps = {"identities_passed": {"bs_balance": [2019, 2020]},
            "identities_not_checked_or_failed": []}
    assert_identities_passed(gaps, {"bs_balance": range(2019, 2021)})
    with pytest.raises(AssertionError):
        assert_identities_passed(gaps, {"bs_balance": range(2019, 2022)})
    with pytest.raises(AssertionError):  # an identity that never ran is not a pass
        assert_identities_passed(gaps, {"cf_cash_roll": range(2019, 2020)})


def test_the_conflict_and_inconsistency_check_fails_on_either_and_ignores_other_years():
    ok = {"a": {"2023": cell(1)}}
    assert_no_conflict_and_no_inconsistency(ok, {2023})
    with pytest.raises(AssertionError):
        assert_no_conflict_and_no_inconsistency({"a": {"2017": cell(1, "conflict")}}, {2023})
    bad_year = {"a": {"2023": cell(1, "official_inconsistent")}}
    with pytest.raises(AssertionError):
        assert_no_conflict_and_no_inconsistency(bad_year, {2023})
    assert_no_conflict_and_no_inconsistency(bad_year, {2019})  # outside the years it bounds


def outcome_of_a_missing_fixture():
    """What golden_cache does for a ticker with no frozen data, as a plain word: a Skipped that
    escapes would end the test as 'skipped' and the run would still exit 0."""
    try:
        golden_cache("NOSUCHTICKER")
    except pytest.fail.Exception:
        return "fail"
    except pytest.skip.Exception:
        return "skip"
    return "returned"


def test_a_missing_fixture_fails_when_golden_is_required_and_skips_otherwise(monkeypatch):
    monkeypatch.setenv("VALOR_REQUIRE_GOLDEN", "1")
    assert outcome_of_a_missing_fixture() == "fail"
    monkeypatch.delenv("VALOR_REQUIRE_GOLDEN")
    assert outcome_of_a_missing_fixture() == "skip"
    monkeypatch.setenv("VALOR_REQUIRE_GOLDEN", "0")  # only "1" turns the gate on
    assert outcome_of_a_missing_fixture() == "skip"
    assert not (GOLDEN / "NOSUCHTICKER").exists()
```

Fichero `tests/test_verify_golden_sources.py` (`verify_golden_sources.py` de punta a punta contra una SEC de mentira, con unas celdas de mentira):

```python
"""tools/verify_golden_sources.py end to end against a fake SEC (no network, a fake HOME)."""

import pytest
from golden_support import ascii_locale, load_tool
from golden_tables import Cell

from valor.sec.client import URL_SUBMISSIONS, pad_cik

from factories import ACME_CIK, ACME_FILINGS, acme_document_url, submissions_payload

UA = "Test Agent test@example.invalid"
CIK = str(ACME_CIK)

OPS = "CONSOLIDATED STATEMENTS OF OPERATIONS"
CASH = "CONSOLIDATED STATEMENTS OF CASH FLOWS"


def filing(columns, capex="(8", eps="1.25"):
    """A 10-K reduced to its statements: revenue by year (latest first), capex, diluted EPS."""
    revenue = "".join(f"<td>$</td><td>{v}</td>" for v in columns)
    return (f"<html><head><meta charset=\"utf-8\"/></head><body>"
            f"<p>The company had sales of 120 in the narrative.</p><p>{OPS}</p>"
            f"<table><tr><td>Total net sales</td>{revenue}</tr>"
            f"<tr><td>Total cost of sales</td><td>70</td></tr>"
            f"<tr><td>Diluted</td><td>$</td><td>{eps}</td></tr></table><p>{CASH}</p>"
            f"<table><tr><td>Payments for acquisition of property, plant and equipment</td>"
            f"<td>{capex}</td><td>)</td></tr></table>"
            f"<p>CONSOLIDATED BALANCE SHEETS</p><table><tr><td>Total shareholders\u2019 equity</td>"
            f"<td>$</td><td>42</td></tr></table></body></html>").encode()


class FakeSec:
    def __init__(self):
        self.urls = []
        year = {2019: ("100",), 2020: ("110", "100"), 2021: ("120", "110", "100")}
        self.bodies = {URL_SUBMISSIONS.format(cik=pad_cik(ACME_CIK)): submissions_payload(
            ACME_CIK, "Acme Corp", "ACME", "3571", ACME_FILINGS)}
        for y, columns in year.items():
            self.bodies[acme_document_url(y)] = filing(columns)

    def __call__(self, url, headers):
        self.urls.append(url)
        return (200, self.bodies[url]) if url in self.bodies else (404, b"")


def cell(line, year, value, *, restated=False, per_share=False):
    return Cell("ACME", CIK, line, year, value, per_share, restated)


@pytest.fixture(autouse=True)
def fake_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


def verify(tmp_path, monkeypatch, golden):
    tool = load_tool("verify_golden_sources")
    monkeypatch.setattr(tool, "cells", lambda: iter(golden))
    out = tmp_path / "SOURCES.md"
    code = tool.main([], env={"VALOR_SEC_USER_AGENT": UA}, transport=FakeSec(), out=out,
                     min_interval=0)
    rows = {}
    for line in out.read_text(encoding="utf-8").splitlines():
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) == 7 and parts[2].isdigit():
            rows[(parts[1], int(parts[2]))] = parts
    return code, rows, out


def test_a_figure_is_found_in_its_own_10k_with_the_statement_and_row_it_sits_in(
        tmp_path, monkeypatch, capsys):
    code, rows, out = verify(tmp_path, monkeypatch, [cell("revenue", 2021, "120")])
    assert code == 0
    assert rows[("revenue", 2021)][4:] == [
        "0000999999-21-000001 (2021-09-30)", OPS, "Total net sales"]
    assert f"1 cells, 0 not found: {out}" in capsys.readouterr().out


def test_the_year_column_is_pinned_so_a_neighbouring_years_figure_is_not_accepted(
        tmp_path, monkeypatch):
    # 110 is printed in the FY2021 report, but in the PREVIOUS year's column
    code, rows, _ = verify(tmp_path, monkeypatch, [cell("revenue", 2021, "110")])
    assert code == 1 and rows[("revenue", 2021)][4] == "NOT FOUND"


def test_the_row_label_is_pinned_so_another_row_with_the_same_number_is_not_accepted(
        tmp_path, monkeypatch):
    # 70 is printed, but in "Total cost of sales": a revenue cell must not find it there
    code, rows, _ = verify(tmp_path, monkeypatch, [cell("revenue", 2021, "70")])
    assert code == 1 and rows[("revenue", 2021)][4] == "NOT FOUND"


def test_a_figure_found_nowhere_is_written_as_not_found_and_the_exit_status_is_1(
        tmp_path, monkeypatch, capsys):
    golden = [cell("revenue", 2021, "120"), cell("revenue", 2020, "999")]
    code, rows, _ = verify(tmp_path, monkeypatch, golden)
    assert code == 1
    assert rows[("revenue", 2021)][4] != "NOT FOUND" and rows[("revenue", 2020)][4] == "NOT FOUND"
    assert "2 cells, 1 not found" in capsys.readouterr().out


def test_a_restated_figure_is_looked_up_only_two_years_on_and_the_others_in_their_own_report(
        tmp_path, monkeypatch):
    # 100 is printed in the FY2019 report itself and, as a comparative, in the FY2021 one
    _, own, _ = verify(tmp_path, monkeypatch, [cell("revenue", 2019, "100")])
    _, restated, _ = verify(tmp_path, monkeypatch, [cell("revenue", 2019, "100", restated=True)])
    assert own[("revenue", 2019)][4] == "0000999999-19-000001 (2019-09-30)"
    assert restated[("revenue", 2019)][4] == "0000999999-21-000001 (2021-09-30)"


def test_the_printed_figure_has_no_sign_and_a_per_share_figure_keeps_its_decimals(
        tmp_path, monkeypatch):
    golden = [cell("capex_ppe", 2021, "-8"), cell("eps_diluted", 2021, "1.25", per_share=True)]
    code, rows, _ = verify(tmp_path, monkeypatch, golden)
    assert code == 0
    assert rows[("capex_ppe", 2021)][5] == CASH and rows[("eps_diluted", 2021)][6] == "Diluted"


def test_the_sources_file_is_utf8_even_when_the_locale_is_not(tmp_path, monkeypatch):
    # "Total shareholders' equity" is printed with a typographic apostrophe, as in the real 10-Ks
    ascii_locale(monkeypatch)
    code, rows, out = verify(tmp_path, monkeypatch, [cell("equity_attrib", 2021, "42")])
    assert code == 0
    assert "Total shareholders\u2019 equity".encode("utf-8") in out.read_bytes()
    text = out.read_text(encoding="utf-8")
    assert text.startswith("# Golden sources") and "| Ticker | Line | FY |" in text
```




- [ ] **Step 4: Ejecutar las pruebas del recorte y del arnés**

```bash
.venv/bin/python -m pytest tests/test_fixtures.py tests/test_golden_machinery.py tests/test_golden_sources.py tests/test_golden_tools.py tests/test_capture_golden.py tests/test_verify_golden_sources.py tests/test_golden_instruments.py -q
.venv/bin/ruff check .
```

Esperado: `74 passed, 18 skipped` (las dieciocho que se saltan son las que leen `SOURCES.md`, que aún no existe) y `All checks passed!`. El arnés ya queda probado de punta a punta sobre Acme recortado, así que si las pruebas reales fallan después, el arnés no es el sospechoso.

- [ ] **Step 5: Capturar los datos reales (requiere el User-Agent de Josemi)**

```bash
(test -n "$VALOR_SEC_USER_AGENT" || grep -q '^sec_user_agent' ~/.config/valor/config.toml) && echo "user agent set"   # no imprimir su valor
.venv/bin/python tools/capture_golden.py AAPL --document 2023-09-30 --as-of 2026-10-21
.venv/bin/python tools/capture_golden.py KO --as-of 2026-10-21
du -sh tests/golden/*
cat tests/golden/*/CAPTURED.txt
```

Esperado: dos líneas «captured …», cada carpeta de 1 a 2 MB y `CAPTURED.txt` de Apple con `strict parse: ok` (si en su lugar sale «FINDING: the strict XML parse refuses…», es un hallazgo del lector, no algo que arreglar en la captura) y con las páginas de archivo de `submissions` contadas. Si alguna pasa de 4 MB, el recorte no está haciendo su trabajo (revisar `trim_companyfacts`); no commitear. Si la SEC responde 403, el User-Agent no tiene el formato «Nombre correo@dominio»: pedírselo a Josemi, no inventarlo.

- [ ] **Step 6: Verificar las tablas esperadas contra los informes**

```bash
.venv/bin/python tools/verify_golden_sources.py
head -14 tests/golden/SOURCES.md
```

Esperado: `73 cells, 0 not found: tests/golden/SOURCES.md` y código de salida 0. Si alguna celda sale `NOT FOUND`, o la cifra de `golden_tables.py` está mal recordada o su etiqueta de fila (`ROW_LABELS`) no es la que imprime el estado: abrir el 10-K en sec.gov (la fila de `SOURCES.md` da el informe y el estado), releer **esa** cifra y corregir la tabla o la etiqueta; el motor no se consulta. Abrir además, al azar, tres filas ya encontradas (una por empresa y una de por acción) y comprobar a ojo que el informe y la fila que dice `SOURCES.md` son los que imprimen el número.

- [ ] **Step 7: Escribir las pruebas doradas reales**

Fichero `tests/test_golden_real.py`:

```python
"""Golden tests on real, frozen SEC data (captured once with tools/capture_golden.py).

The expected tables (tests/golden_tables.py) were written from each company's published 10-K
statements and are re-checked against the filings by tools/verify_golden_sources.py, never taken
from the engine's output. If a test fails, the first suspect is the mapping or the engine; change
a number only after re-reading it in the filing itself.
"""

import json
from datetime import date
from decimal import Decimal

from golden_support import (
    assert_identities_passed,
    assert_no_conflict_and_no_inconsistency,
    assert_restated,
    assert_table,
    cached_body,
    fetch_and_read,
    gaps_of,
    golden_cache,
    stored_facts,
)
from golden_tables import (
    APPLE,
    APPLE_EPS,
    APPLE_RESTATED,
    COCA_COLA,
    COCA_COLA_CHAINS,
    COCA_COLA_RESTATED,
)

from valor.http import CachedFetcher
from valor.sec.client import URL_FACTS, SecClient
from valor.sec.facts import is_standard_concept
from valor.sec.instance import UnreadFact, scan_inline

YEARS = range(2019, 2024)
APPLE_DOC = ("https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/"
             "aapl-20230930.htm")


def test_apple_five_years_match_the_filings(capsys, tmp_path):
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    assert_table(lines, APPLE)
    assert_table(lines, {"eps_diluted": APPLE_EPS}, millions=False)
    assert_no_conflict_and_no_inconsistency(lines, set(YEARS))
    assert report["currency"] == "USD" and report["share_count_check"] == "ok"
    # Identities that really ran and held (Apple has no FX line: cf_net_change takes it as zero).
    assert_identities_passed(gaps_of(capsys, tmp_path, "AAPL"), {
        "bs_balance": YEARS, "bs_liabilities_equity_no_minorities": YEARS,
        "is_gross_profit": YEARS, "cf_cash_roll": YEARS, "cf_net_change": YEARS})


def test_apple_net_profit_is_net_income_because_it_tags_no_minorities(capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, "sec:0000320193")}
    profit, attrib = facts[("net_profit", 2023)], facts[("net_profit_attrib", 2023)]
    assert profit.concept == "us-gaap:NetIncomeLoss" == attrib.concept
    assert profit.value == attrib.value == Decimal(96995) * 10**6
    assert profit.detail["none_tagged"]  # the gate that let NetIncomeLoss stand in is on record


def test_apple_four_for_one_split_is_found_and_nothing_is_wrongly_flagged_restated(
        capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    eps = {f.fiscal_year: f for f in stored_facts(tmp_path, "sec:0000320193")
           if f.line_item == "eps_diluted"}
    assert eps[2019].value == Decimal("2.97")
    assert "restated" not in {str(x) for x in eps[2019].flags}


def test_coca_cola_matches_the_filings_and_checks_the_minorities_identity(capsys, tmp_path):
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    assert_table(lines, COCA_COLA)
    assert_no_conflict_and_no_inconsistency(lines, set(YEARS))
    # bs_equity_split is the minorities identity: it must have held, not merely not failed.
    assert_identities_passed(gaps_of(capsys, tmp_path, "KO"), {
        "bs_balance": YEARS, "bs_equity_split": YEARS, "cf_net_change": YEARS,
        "cf_cash_roll": YEARS, "is_gross_profit": YEARS})


def test_coca_cola_net_profit_includes_minorities_and_the_attributable_line_does_not(
        capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, "sec:0000021344")}
    profit, attrib = facts[("net_profit", 2023)], facts[("net_profit_attrib", 2023)]
    assert profit.concept == "us-gaap:ProfitLoss" and attrib.concept == "us-gaap:NetIncomeLoss"
    assert (profit.value, attrib.value) == (Decimal(10703) * 10**6, Decimal(10714) * 10**6)


def test_the_frozen_company_facts_keep_the_quarterly_rows_and_the_cover_share_count():
    body = cached_body(golden_cache("AAPL"), URL_FACTS.format(cik="0000320193"))
    facts = json.loads(body)["facts"]
    forms = {r["form"] for u in facts["us-gaap"]["Assets"]["units"].values() for r in u}
    assert "10-Q" in forms and "10-K" in forms
    assert "EntityCommonStockSharesOutstanding" in facts["dei"]


def test_the_real_inline_document_agrees_with_company_facts_and_exposes_the_extensions(
        capsys, tmp_path):
    """Plan 1 reads inline XBRL only for company extensions, but it must read a REAL document:
    the synthetic one in the unit tests cannot tell us what Apple's markup looks like."""
    cache = golden_cache("AAPL")
    scan = scan_inline(
        cached_body(cache, APPLE_DOC), accession="0000320193-23-000106", form="10-K",
        filed=date(2023, 11, 3), include_standard=True)
    # The extract we keep reads without errors (capture_golden already parsed the whole filing
    # strictly before trimming it, or froze nothing). The one fact left unread is exact: the filing
    # spells out "three" with ixt-sec:numwordsen, and the spec keeps word formats unread.
    assert scan.has_inline
    assert scan.unread == [UnreadFact("aapl:PerformanceObligationsinArrangements", "words_format")]
    assert not any(is_standard_concept(u.concept) for u in scan.unread)
    found = scan.facts
    by_concept = {}
    for f in found:
        by_concept.setdefault((f.concept, f.end), set()).add(f.value)
    year_end = date(2023, 9, 30)
    assert by_concept[("us-gaap:NetIncomeLoss", year_end)] == {Decimal(96995) * 10**6}
    assert by_concept[("us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
                       year_end)] == {Decimal(383285) * 10**6}
    # companyfacts says the same about the same concepts
    report, _, lines = fetch_and_read(capsys, tmp_path, cache, "AAPL")
    assert Decimal(lines["revenue"]["2023"]["value"]) == Decimal(383285) * 10**6
    assert report["extension_scan"]["0000320193-23-000106"] == "ok"
    # and the company's own concepts reach `valor gaps` as unmapped extensions
    concepts = {g["concept"] for g in gaps_of(capsys, tmp_path, "AAPL")["unmapped_extensions"]}
    assert any(c.startswith("aapl:") for c in concepts), concepts


def test_apples_interim_reports_are_kept_apart_and_support_the_derived_quarter(capsys, tmp_path):
    """The 10-Qs after the last 10-K are stored as `interim`, outside the 10-year series, and a
    9-month figure minus the 6-month one equals the quarter Apple reports: the later `latest`
    command can derive a standalone quarter from what is stored, without fetching again."""
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    assert report["interim"]["figures"] > 0
    assert accounts["fiscal_years"][-1] == int(report["interim"]["fiscal_year"]) - 1  # no 10-Q year
    revenue = {(f.period_start, f.period_end): f
               for f in stored_facts(tmp_path, "sec:0000320193", interim=True)
               if f.line_item == "revenue" and f.fiscal_year == report["interim"]["fiscal_year"]}
    latest = max(end for _, end in revenue)
    nine = next(f for (s, e), f in revenue.items() if e == latest and f.detail["months"] == 9)
    quarter = next(f for (s, e), f in revenue.items() if e == latest and f.detail["months"] == 3)
    six = next(f for (s, e), f in revenue.items() if s == nine.period_start and
               f.detail["months"] == 6)
    assert nine.value - six.value == quarter.value


def test_restated_figures_are_restated_with_their_history_not_conflicts(capsys, tmp_path):
    """Coca-Cola's 2017 and Apple's 2021 other investing were corrected by more than one later
    report: each is the latest value, flagged restated, with the chain kept."""
    _, _, ko = fetch_and_read(capsys, tmp_path / "ko", golden_cache("KO"), "KO")
    assert_restated(ko, COCA_COLA_RESTATED, COCA_COLA_CHAINS, year=2017)
    _, _, aapl = fetch_and_read(capsys, tmp_path / "aapl", golden_cache("AAPL"), "AAPL")
    assert_restated(aapl, APPLE_RESTATED)
    assert [h["value"] for h in aapl["other_investing"]["2021"]["detail"]["history"]] == [
        "-608000000", "-352000000", "-385000000"]


def test_the_frozen_coca_cola_window_reaches_back_to_the_fy2017_annual_report():
    """The window is the `recent` block plus the archive pages the capture froze: without the page
    the FY2017 10-K (filed 2018-02-23) would be missing and `fetch` would say so."""
    client = SecClient(CachedFetcher(golden_cache("KO"), offline=True))
    sub = client.submissions("21344")
    assert sub.unavailable == ()
    assert "0000021344-18-000008" in {f.accession for f in sub.annual_filings()}


# Cells whose line the newest filing that presents their year no longer reports (rule N): the
# value is what the older filing printed, and a column that adds it to the rest may count it twice.
APPLE_NOT_RE_PRESENTED = {("goodwill", 2017): "0000320193-18-000145",
                          ("other_intangibles", 2017): "0000320193-18-000145",
                          ("acquisitions", 2021): "0000320193-23-000106",
                          ("acquisitions", 2022): "0000320193-24-000123"}
COCA_COLA_NOT_RE_PRESENTED = {("discontinued_ops", 2017): "0000021344-20-000006",
                              ("discontinued_ops", 2018): "0000021344-21-000008"}


def test_lines_a_later_filing_folded_into_another_line_carry_the_n_mark(capsys, tmp_path):
    for ticker, expected in (("AAPL", APPLE_NOT_RE_PRESENTED), ("KO", COCA_COLA_NOT_RE_PRESENTED)):
        _, accounts, lines = fetch_and_read(capsys, tmp_path / ticker, golden_cache(ticker), ticker)
        for (line, year), accession in expected.items():
            cell = lines[line][str(year)]
            assert cell["status"] == "official" and "N" in cell["mark"], (ticker, line, year, cell)
            assert cell["detail"]["latest_presentation"] == accession, (ticker, line, year, cell)
        last = str(accounts["fiscal_years"][-1])  # nothing is newer than the latest year
        assert [(name, y) for name, by_year in lines.items() for y, c in by_year.items()
                if y == last and "N" in c["mark"]] == []
        listed = {(g["line_item"], g["fiscal_year"]): g
                  for g in gaps_of(capsys, tmp_path / ticker, ticker)["not_in_latest_presentation"]}
        for (line, year), accession in expected.items():
            assert listed[(line, year)]["latest_presentation"] == accession
            assert listed[(line, year)]["document"] == lines[line][str(year)]["document"]
        counted = sum("N" in c["mark"] for by_year in lines.values() for c in by_year.values())
        assert 0 < counted < 30 and counted == len(listed), (ticker, counted)  # a few cells, never a column
```

- [ ] **Step 8: Ejecutarlas exigiendo que existan los datos**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest tests/test_golden_sources.py tests/test_golden_real.py -v
```

Esperado: `30 passed`. Sin `VALOR_REQUIRE_GOLDEN=1` una prueba sin datos se salta con aviso; con la variable, un dato ausente es un fallo (una puerta que se salta en silencio no vigila nada). Las pruebas dicen, además de las cifras, que las identidades `bs_balance`, `bs_equity_split` y `cf_net_change` **pasaron** en los cinco años (balance, ecuación del patrimonio, beneficio bruto, arrastre de caja y, en Coca-Cola, la variación de caja; la de la variación de caja no corre en Apple, que no etiqueta efecto de divisas, y la prueba lo dice) y no solo que «no fallaron»: una identidad con un dato ausente se omite. Dicen también que las siete celdas de Coca-Cola 2017 y la de Apple 2021 reexpresidas por varios informes salen `restated` con su historia y no `conflict`, que ninguna línea de las dos empresas está en conflicto, que Apple no tiene `restated` falsos por su split, que `net_profit` es lo que imprime cada 10-K con la regla de la decisión 16, que los hechos de 10-Q y la portada siguen en los datos congelados, que el lector de inline XBRL lee el documento real de Apple y coincide con `companyfacts` (con un único hecho sin leer, exacto: «three» con `ixt-sec:numwordsen`, porque la especificación deja los formatos de palabra sin leer; nunca uno estándar), y que el 9M − 6M de los 10-Q guardados da el trimestre que Apple imprime. Si falla alguna cifra, seguir la regla de oro de la introducción de esta tarea.

- [ ] **Step 9: Commit**

```bash
git add src/valor/fixtures.py tools tests/golden tests/test_fixtures.py tests/golden_support.py tests/golden_tables.py tests/test_golden_machinery.py tests/test_golden_sources.py tests/test_golden_tools.py tests/test_capture_golden.py tests/test_verify_golden_sources.py tests/test_golden_instruments.py tests/test_golden_real.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test: frozen real SEC data for Apple and Coca-Cola, with golden tables and sources"
```

### Task 19: Aceptación de la fase y mutaciones

Cierre. Comprueba la fase entera de una vez y deja constancia de que las pruebas matan cosas, que es lo único que demuestra que vigilan algo (una puerta que nunca ha visto fallar no vale). Las mutaciones de la tabla no son una muestra cómoda: las cuatro primeras son las del plan original, las siguientes salieron de una revisión independiente que encontró, mutando el código, ocho que sobrevivían a la suite (las pruebas de entonces no mordían), y las últimas dieciséis cubren lo que añadió la segunda revisión (rangos de candidatos, historia de reexpresiones, enmiendas, la mezzanine, la línea base de la portada, los límites de los intermedios, los tickers, el efecto de las overrides y el valor de `SOURCES.md`); aquí cada una ha sido vista fallar sobre el código de este plan. Al cerrar se añadieron las filas 40 a 47 y, tras la revisión final, las 48 a 56 (marca N y regla prudente del efecto de cambio; todas las filas 1 a 39 se repitieron entonces sin `-x`) (lectura de números del inline XBRL, deshacer de un `fetch` fallido, redacción del User-Agent, candado de escritura, marca R, exponente impreso de los decimales, identidades omitidas); la 42 sobrevivió a la suite (ninguna prueba ponía un fichero ajeno en la carpeta del documento, la que contiene los ficheros del propio `fetch`; `test_a_foreign_file_inside_the_folder_this_fetch_made_survives...` ya lo ponía en la carpeta de la compañía) y se cerró con `test_a_failed_fetch_keeps_a_foreign_file_written_in_a_folder_it_made`.

**Files:**
- Create: `README.md`
- Modify: `tests/test_pipeline_cli.py` (la prueba que mata la mutación 42)

**Interfaces:**
- Consumes: las tareas 1 a 18.
- Produces: el repositorio en estado «Plan 1 cerrado»: suite completa en verde con los datos reales exigidos, las mutaciones de la tabla vistas fallar, README de uso con lo que queda para los planes siguientes.

- [ ] **Step 1: Suite completa, exigiendo los datos reales y sin avisos**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q
.venv/bin/ruff check .
git status --short
```

Esperado: todas en verde (`passed`), ningún `skipped`, linter limpio y árbol de trabajo limpio.

- [ ] **Step 2: Ver fallar las mutaciones**

Para cada fila: borrar los `__pycache__` (un cambio que deja el fichero del mismo tamaño y en el mismo segundo puede servir un `.pyc` viejo), aplicar el cambio, ejecutar `VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q` **sin `-x`**, comprobar que **falla** y que **cada prueba de «Debe fallar» está entre los fallos** (con `-x` el primer fallo suele ser otra y no demuestra que las nombradas muerdan), y revertir con `git checkout <fichero>`. Si alguna pasa, o alguna nombrada no falla, la prueba que debía vigilarla no sirve: arreglarla antes de cerrar.

| # | Fichero | Cambio | Debe fallar | Visto fallar (una de las que fallan; todas las nombradas, sin `-x`) |
|---|---|---|---|---|
| 1 | `src/valor/select.py` | `latest, original = ordered[-1], ordered[0]` -> `ordered[0], ordered[-1]` | `test_normalise::test_each_period_gets_its_own_fiscal_year_and_the_latest_filing_provenance`, `test_normalise::test_restated_period_uses_the_later_filing_and_keeps_the_original` | `test_golden_real::test_apple_five_years_match_the_filings` |
| 2 | `src/valor/integrity.py` | `if abs(total) <= tolerance:` -> `if True:` | `test_integrity::test_a_filer_without_minorities_is_checked_against_attributable_equity`, `test_integrity::test_a_balance_sheet_that_does_not_balance_is_official_inconsistent_with_the_identity` | `test_integrity::test_a_filer_without_minorities_is_checked_against_attributable_equity` |
| 3 | `src/valor/periods.py` | `end = max(f.end for f in flows)` -> `end = min(...)` | `test_golden_machinery::test_trimmed_fixture_round_trips_through_the_whole_offline_pipeline`, `test_normalise::test_each_period_gets_its_own_fiscal_year_and_the_latest_filing_provenance` | `test_golden_machinery::test_trimmed_fixture_round_trips_through_the_whole_offline_pipeline` |
| 4 | `src/valor/model.py` | `if self.status in NULL_STATUSES and self.value is not None:` -> `if False:` | `test_model::test_a_metric_without_enough_years_is_missing_with_its_reason_and_no_value`, `test_model_numbers::test_fact_null_statuses_need_reason_and_no_value` | `test_model::test_a_metric_without_enough_years_is_missing_with_its_reason_and_no_value` |
| 5 | `src/valor/normalise.py` | `annual = [f for f in raw if is_annual_form(f.form)]` -> `annual = list(raw)` (la primera aparición, en `normalise()`; la de `_cover_check` también la matan 9 pruebas) | `test_interim::test_interim_balances_are_kept_but_the_year_end_balance_a_10q_repeats_is_not`, `test_normalise::test_a_10q_repeating_a_year_end_balance_changes_neither_value_nor_provenance` | `test_interim::test_interim_balances_are_kept_but_the_year_end_balance_a_10q_repeats_is_not` |
| 6 | `src/valor/periods.py` | `label = facts_of_filing[0].fy` -> `label = end.year` | `test_normalise::test_the_walmart_shape_holds_in_a_january_year_end_and_across_years`, `test_normalise::test_a_january_year_end_is_labelled_with_the_issuers_fy_not_the_calendar_year` | `test_normalise::test_a_missing_year_before_a_leap_day_end_is_shifted_to_a_real_date` |
| 7 | `src/valor/pipeline.py` | `if standards["us-gaap"] == 0:` -> `if False:` | `test_pipeline_cli::test_an_ifrs_registrant_is_out_of_scope_not_an_empty_company` | `test_pipeline_cli::test_an_ifrs_registrant_is_out_of_scope_not_an_empty_company` |
| 8 | `src/valor/sec/client.py` | `for i, extra in enumerate(pages):` -> `for i, extra in enumerate([]):` | `test_pipeline_cli::test_an_unreadable_archive_page_is_a_note_in_the_run_not_a_failure`, `test_sec_client::test_submissions_follow_the_archive_pages_to_older_annual_reports` | `test_capture_golden::test_capture_freezes_the_trimmed_data_as_of_the_day_and_the_pages_it_needs` |
| 9 | `src/valor/periods.py` | `ANNUAL_MIN_DAYS = 350` -> `300` | `test_periods::test_annual_duration_bounds_are_350_to_380_days_inclusive` | `test_periods::test_annual_duration_bounds_are_350_to_380_days_inclusive` |
| 10 | `src/valor/periods.py` | `ANNUAL_MAX_DAYS = 380` -> `400` | `test_periods::test_annual_duration_bounds_are_350_to_380_days_inclusive` | `test_periods::test_annual_duration_bounds_are_350_to_380_days_inclusive` |
| 11 | `src/valor/sec/client.py` | `if q.isdecimal() and q.isascii():` -> `if False:` | `test_pipeline_cli::test_a_company_can_be_fetched_and_read_by_its_cik`, `test_sec_client::test_a_cik_is_accepted_padded_or_not` | `test_pipeline_cli::test_a_company_can_be_fetched_and_read_by_its_cik` |
| 12 | `src/valor/normalise.py` | `Candidate(o.key, o.sign, judgement=True, rank=-1)` -> `Candidate(o.key, 1, judgement=True, rank=-1)` | `test_normalise::test_an_override_can_carry_the_sign_of_an_outflow` | `test_normalise::test_an_override_can_carry_the_sign_of_an_outflow` |
| 13 | `src/valor/normalise.py` | `if per_unit and cover_jump:` -> `if False:` | `test_normalise_splits::test_a_split_after_the_last_annual_report_leaves_per_share_lines_unknown`, `test_normalise_splits::test_a_reverse_split_after_the_last_annual_report_is_caught_too` | `test_normalise_splits::test_a_split_after_the_last_annual_report_leaves_per_share_lines_unknown` |
| 14 | `src/valor/interim.py` | `if per_unit and cover_jump:` -> `if False:` (en `interim.py`, `_figure`) | `test_interim::test_per_share_interim_figures_are_missing_when_the_cover_count_shows_a_split` | `test_interim::test_per_share_interim_figures_are_missing_when_the_cover_count_shows_a_split` |
| 15 | `src/valor/normalise.py` | `for o in removed:` -> `for o in []:` | `test_normalise::test_a_removed_override_puts_its_figure_back_to_missing_no_mapping`, `test_pipeline_cli::test_removing_an_override_puts_its_figures_back_to_missing_no_mapping` | `test_normalise::test_a_removed_override_puts_its_figure_back_to_missing_no_mapping` |
| 16 | `src/valor/select.py` | `gate = next((g for g in cand.unless_tagged if tagged_in(g, newest)), None)` -> `... if False), None)` | `test_interim::test_interim_net_profit_is_not_the_parents_share_when_minorities_are_tagged`, `test_normalise::test_net_income_never_stands_in_for_profit_when_minorities_exist_but_profit_loss_is_absent` | `test_interim::test_interim_net_profit_is_not_the_parents_share_when_minorities_are_tagged` |
| 17 | `src/valor/interim.py` | `... and f.filed > last_filed}` -> `}` | `test_interim::test_a_10q_filed_before_the_last_annual_report_is_not_kept` | `test_interim::test_a_10q_filed_before_the_last_annual_report_is_not_kept` |
| 18 | `src/valor/interim.py` | `(f.start is None and f.end > last_end)  # a balance at an interim date` -> `(f.start is None)  # ...` (en `_scope`) | `test_interim::test_interim_balances_are_kept_but_the_year_end_balance_a_10q_repeats_is_not` | `test_interim::test_interim_balances_are_kept_but_the_year_end_balance_a_10q_repeats_is_not` |
| 19 | `src/valor/store.py` | `COALESCE(period_start, ''), period_end` -> `period_end` (en el índice `fact_key`) | `test_pipeline_cli::test_interim_reports_are_kept_beside_the_ten_years_never_inside_them`, `test_store::test_interim_figures_are_stored_apart_and_the_quarter_and_the_nine_months_both_fit` | `test_golden_real::test_apple_five_years_match_the_filings (IntegrityError on the unique index)` |
| 20 | `src/valor/store.py` | `AND interim = ?` -> `AND interim >= ?` (en `Store.facts`) | `test_pipeline_cli::test_interim_reports_are_kept_beside_the_ten_years_never_inside_them`, `test_store::test_interim_figures_are_stored_apart_and_the_quarter_and_the_nine_months_both_fit` | `test_golden_real::test_apples_interim_reports_are_kept_apart_and_support_the_derived_quarter` |
| 21 | `src/valor/tickers.py` | `return re.sub(r"[.\s/_-]+", "-", text.strip().upper())` -> `return text.strip().upper()` | `test_pipeline_cli::test_a_dotted_ticker_works_in_every_command_after_the_fetch`, `test_sec_client::test_share_class_tickers_resolve_whatever_way_the_class_is_written` | `test_pipeline_cli::test_a_dotted_ticker_works_in_every_command_after_the_fetch[BRK.B]` |
| 22 | `src/valor/fixtures.py` | `return row["form"].removesuffix("/A") in INTERIM_FORMS and row["filed"] >= cutoff` -> `return False` | `test_fixtures::test_trim_companyfacts_keeps_quarterly_rows_since_the_second_latest_annual_report`, `test_fixtures::test_filed_through_freezes_the_data_as_of_a_day` | `test_capture_golden::test_capture_freezes_the_trimmed_data_as_of_the_day_and_the_pages_it_needs` |
| 23 | `spikes/weasy_probe.py` | `KEEP_TABLES_WHOLE = "table { break-inside: avoid; } ..."` -> `""` | `test_weasy_probe::test_the_break_inside_avoid_rule_is_what_keeps_a_straddling_table_whole` | `test_weasy_probe::test_the_break_inside_avoid_rule_is_what_keeps_a_straddling_table_whole` |
| 24 | `src/valor/select.py` | `top = [... if c.rank == best]` -> `top = list(current)` (todos los candidatos compiten) | `test_interim::test_a_wider_concept_in_a_10q_is_listed_under_the_better_ranked_one_not_a_conflict`, `test_normalise::test_a_higher_ranked_revenue_concept_wins_and_the_wider_one_is_listed_not_a_conflict` | `test_golden_real::test_apple_five_years_match_the_filings` |
| 25 | `src/valor/select.py` | `... for _, r, _ in rivals if not same_value(...)]` -> `if False]` (el valor de rango menor se calla) | `test_interim::test_a_wider_concept_in_a_10q_is_listed_under_the_better_ranked_one_not_a_conflict`, `test_normalise::test_a_higher_ranked_revenue_concept_wins_and_the_wider_one_is_listed_not_a_conflict` | `test_integrity::test_a_mezzanine_in_two_parts_is_not_checked_with_the_names_the_normaliser_writes` |
| 26 | `src/valor/select.py` | `left_out.append(_entry(...))` -> `pass` (la puerta tira el valor sin dejar rastro) | `test_interim::test_interim_net_profit_is_not_the_parents_share_when_minorities_are_tagged`, `test_normalise::test_a_value_left_out_by_a_condition_is_listed_in_the_shadowed_trace` | `test_interim::test_interim_net_profit_is_not_the_parents_share_when_minorities_are_tagged` |
| 27 | `src/valor/select.py` | `if _standing(o) == _standing(latest)` -> `if True` (tres valores sucesivos son un `conflict`) | `test_normalise::test_restated_period_uses_the_later_filing_and_keeps_the_original`, `test_normalise::test_successive_restatements_stay_restated_and_keep_the_whole_chain` | `test_golden_real::test_apple_five_years_match_the_filings` |
| 28 | `src/valor/normalise.py` | `f.form.endswith("/A"))` -> `False)` (la segunda aparición, en `_observations`) (un 10-K/A no sustituye al original) | `test_normalise::test_a_10k_a_supersedes_the_original_filed_the_same_day` | `test_normalise::test_a_10k_a_supersedes_the_original_filed_the_same_day` |
| 29 | `src/valor/normalise.py` | `rank=-1` -> `rank=0` en la override (compite con el mapeo en vez de ganarle) | `test_normalise::test_an_override_outranks_a_standard_concept_and_always_carries_the_judgement_mark`, `test_normalise::test_an_override_resolves_a_line_that_was_in_conflict` | `test_normalise::test_an_override_outranks_a_standard_concept_and_always_carries_the_judgement_mark` |
| 30 | `src/valor/splits.py` | `COVER_JUMP = Decimal("1.4")` -> `Decimal("2")` | `test_normalise_splits::test_the_cover_check_threshold_catches_three_for_two_and_ignores_five_for_four` | `test_normalise_splits::test_the_cover_check_threshold_catches_three_for_two_and_ignores_five_for_four` |
| 31 | `src/valor/normalise.py` | `... for o in covers if o.accession == last.accession` -> `... for o in covers` (la base de la portada deja de ser la del último informe anual) | `test_interim::test_per_share_interim_figures_are_missing_when_the_cover_count_shows_a_split`, `test_normalise_splits::test_a_split_after_the_last_annual_report_leaves_per_share_lines_unknown` | `test_golden_real::test_apple_five_years_match_the_filings` |
| 32 | `src/valor/integrity.py` | `(-1, "temporary_equity", 0)` -> `(0, ...)` en `bs_liabilities_equity` (la identidad ignora el patrimonio temporal) | `test_integrity::test_a_sheet_that_balances_only_with_temporary_equity_passes_with_it_and_fails_without` | `test_integrity::test_a_sheet_that_balances_only_with_temporary_equity_passes_with_it_and_fails_without` |
| 33 | `src/valor/integrity.py` | en `_other_values`, quitar `if e.get("why") == LOWER_RANK` (un rastro de `older_filing`, `overridden` o `gate:` pasa a contar como otra parte y tapa un fallo real) | `test_integrity::test_shadowed_values_that_are_not_other_parts_do_not_hide_a_real_failure` | `test_integrity::test_shadowed_values_that_are_not_other_parts_do_not_hide_a_real_failure` |
| 34 | `src/valor/interim.py` | `return bool(index.get((gate, None, end)))` -> `return any(f.accession == accession for f in index.get((gate, start, end), []))` (en `_tagged_in`: la puerta de un saldo ya no mira la fecha sin inicio) (la puerta no ve un saldo `MinorityInterest`) | `test_interim::test_interim_net_profit_is_not_the_parents_share_when_minorities_are_tagged` | `test_interim::test_interim_net_profit_is_not_the_parents_share_when_minorities_are_tagged` |
| 35 | `src/valor/interim.py` | `INTERIM_MIN_DAYS <= (end - start).days` -> `<` | `test_interim::test_the_length_bounds_of_an_interim_period_are_exact` | `test_interim::test_the_length_bounds_of_an_interim_period_are_exact[55-True]` |
| 36 | `src/valor/store.py` | `wanted = ticker_key(ref)` -> `ref.upper()` (el almacén compara tickers sin `ticker_key`) | `test_pipeline_cli::test_a_dotted_ticker_works_in_every_command_after_the_fetch`, `test_store::test_company_lookup_compares_tickers_the_way_the_sec_adapter_does` | `test_pipeline_cli::test_a_dotted_ticker_works_in_every_command_after_the_fetch[BRK.B]` |
| 37 | `src/valor/overrides.py` | `elif figures:` -> `elif True:` (una override que no cambia nada dice `applied`) | `test_pipeline_cli::test_an_override_that_changes_nothing_says_why_instead_of_claiming_it_applied` | `test_overrides::test_effects_count_figures_and_say_why_when_there_are_none` |
| 38 | `src/valor/cli.py` | `raise CliError("usage", message)` -> `raise SystemExit(2)` (un error de uso sale con el código 2 de «ambigua») | `test_pipeline_cli::test_the_approval_step_no_longer_exists` | `test_pipeline_cli::test_the_approval_step_no_longer_exists` |
| 39 | `tests/golden_tables.py` | una cifra de `golden_tables.py` cambiada a mano (`110543` -> `110544`) sin releerla en el 10-K | `test_golden_sources::test_every_golden_cell_has_a_sources_row_that_names_a_filing_and_the_same_value`, `test_golden_sources::test_a_changed_golden_value_fails_against_sources_md` | `test_golden_real::test_apple_five_years_match_the_filings` |
| 40 | `src/valor/sec/instance.py` | en `_LAX["num-dot-decimal"]`, quitar `\u00a0` de la primera clase: `"[, \u00a00-9]*(?:` -> `"[, 0-9]*(?:` (un NBSP como separador de grupo deja de leerse) | `test_instance::test_registry_4_formats_drop_their_separators` | `test_instance::test_registry_4_formats_drop_their_separators[ixt:num-dot-decimal-1\xa0234.5-1234.5]` |
| 41 | `src/valor/sec/instance.py` | `if key in _WORD_FORMATS:` -> `if False:` (un número escrito con palabras se lee como si lo fuera) | `test_instance::test_words_formats_are_unread`, `test_golden_real::test_the_real_inline_document_agrees_with_company_facts_and_exposes_the_extensions` | `test_golden_real::test_the_real_inline_document_agrees_with_company_facts_and_exposes_the_extensions` |
| 42 | `src/valor/pipeline.py` | en `_remove_created`: `path.rmdir() if path.is_dir() else path.unlink()` -> `shutil.rmtree(path.parent, ignore_errors=True) if path.is_file() else path.rmdir()` (el deshacer borra toda la carpeta, no solo lo creado; necesita `import shutil` en `pipeline.py`: sin él, un `NameError` mata 11 pruebas por accidente y oculta que el mutante bien formado sobrevivía) | `test_pipeline_cli::test_a_failed_fetch_keeps_a_foreign_file_written_in_a_folder_it_made` (la única que la mata) | `test_pipeline_cli::test_a_failed_fetch_keeps_a_foreign_file_written_in_a_folder_it_made (new test: the mutant SURVIVED the suite before it)` |
| 43 | `src/valor/redact.py` | `redact` devuelve `text` sin tocarlo (`return text` al empezar) | `test_http::test_a_transport_error_never_carries_the_user_agent_out_of_the_fetcher`, `test_pipeline_cli::test_any_email_looking_token_in_an_error_is_redacted` | `test_http::test_a_transport_error_never_carries_the_user_agent_out_of_the_fetcher` |
| 44 | `src/valor/store.py` | `self.conn.execute("BEGIN IMMEDIATE")` -> `"BEGIN"` (el candado de escritura llega tarde) | `test_store::test_a_second_writer_fails_fast_with_a_clear_message` | `test_store::test_a_second_writer_fails_fast_with_a_clear_message` |
| 45 | `src/valor/marks.py` | `suffix += "R"` -> `pass` (la marca R no se añade nunca) | `test_golden_real::test_restated_figures_are_restated_with_their_history_not_conflicts` (la marca R de las celdas reexpresadas reales de Apple y Coca-Cola), `test_pipeline_cli::test_a_mark_shows_every_caveat_a_figure_carries[restated]` | `test_pipeline_cli::test_a_mark_shows_every_caveat_a_figure_carries[restated]` |
| 46 | `src/valor/numbers.py` | en `unit_of`: `return Decimal(1).scaleb(exponent)` -> `return Decimal(1)` (el exponente impreso de un decimal se ignora: 2.00 y 2.40 pasan por iguales) | `test_model_numbers::test_unit_of_integers_and_decimals` | `test_model_numbers::test_unit_of_integers_and_decimals` |
| 47 | `src/valor/pipeline.py` | `if r.outcome not in (PASS, SKIPPED)]` -> `(PASS,)]` (una identidad omitida se cuenta como no superada) | `test_pipeline_cli::test_a_year_no_filing_reports_is_not_an_identity_failure_in_gaps` | `test_pipeline_cli::test_a_year_no_filing_reports_is_not_an_identity_failure_in_gaps` |
| 48 | `src/valor/normalise.py` | en `_flag_withdrawn`: `if latest is None or own is None or own >= latest:` -> `if True:` (la marca N no se produce nunca) | `test_normalise::test_a_line_the_newer_filing_of_the_same_year_no_longer_reports_carries_n`, `test_golden_real::test_lines_a_later_filing_folded_into_another_line_carry_the_n_mark` | `test_normalise::test_a_line_the_newer_filing_of_the_same_year_no_longer_reports_carries_n` |
| 49 | `src/valor/normalise.py` | `ANCHOR_LINES`: `"cf": "cfo"` -> `"cf": "cash_cf"` (el efectivo de apertura de un 10-K posterior vuelve a contar como «presentar» el año) | `test_normalise::test_a_later_filing_that_only_repeats_opening_balances_does_not_present_the_old_year` | `test_normalise::test_a_later_filing_that_only_repeats_opening_balances_does_not_present_the_old_year` |
| 50 | `src/valor/normalise.py` | `_unmapped_fx_effects` devuelve `{}` al empezar (un efecto de cambio etiquetado con un concepto sin mapear no deja rastro en la línea) | `test_normalise::test_an_exchange_rate_effect_under_an_unmapped_concept_is_traced_on_the_missing_line` | `test_normalise::test_an_exchange_rate_effect_under_an_unmapped_concept_is_traced_on_the_missing_line` |
| 51 | `src/valor/integrity.py` | `if hidden:` -> `if False:` (con un efecto de cambio sin mapear la identidad se comprueba como si fuera cero) | `test_integrity::test_an_exchange_rate_effect_tagged_but_not_mapped_is_not_checked_never_a_failure` | `test_integrity::test_an_exchange_rate_effect_tagged_but_not_mapped_is_not_checked_never_a_failure` |
| 52 | `src/valor/integrity.py` | `optional=("fx_effect",)` -> `optional=()` (un emisor sin línea de efecto de cambio, como Apple, deja `cf_net_change` sin comprobar) | `test_integrity::test_a_filer_with_no_fx_line_is_checked_without_it`, `test_golden_real::test_apple_five_years_match_the_filings` | `test_integrity::test_a_filer_with_no_fx_line_is_checked_without_it` |
| 53 | `src/valor/integrity.py` | `elif assumed:` -> `elif False:` (un fx_effect supuesto cero puede acusar al estado de flujos de una inconsistencia) | `test_integrity::test_a_filer_with_no_fx_line_is_checked_without_it`, `test_normalise::test_an_fx_effect_under_an_unrecognised_extension_name_is_never_a_failure_of_the_statement` | `test_integrity::test_a_filer_with_no_fx_line_is_checked_without_it` |
| 54 | `src/valor/normalise.py` | `PRESENTED_DATES = {"bs": 2,` -> `{"bs": 9,` (un ancla en una nota para una fecha antigua hace que el informe «presente» ese año) | `test_normalise::test_an_anchor_tagged_in_a_note_for_an_old_date_does_not_make_a_filing_present_that_year` | `test_normalise::test_an_anchor_tagged_in_a_note_for_an_old_date_does_not_make_a_filing_present_that_year` |
| 55 | `src/valor/normalise.py` | en `_flag_withdrawn`: `concepts = {c.concept for c in mapping.for_line(line.id)}` -> `concepts = {fact.concept}` (solo se mira el concepto de la propia cifra) | `test_normalise::test_another_candidate_of_the_line_in_the_newer_filing_is_still_the_line` | `test_normalise::test_another_candidate_of_the_line_in_the_newer_filing_is_still_the_line` |
| 56 | `src/valor/normalise.py` | en `_flag_withdrawn`: `if latest is None or own is None or own >= latest:` -> `if latest is None or own is None:` (una cifra de un informe más nuevo que la última presentación también se marca) | `test_normalise::test_a_figure_from_a_filing_newer_than_the_last_presentation_is_never_marked` | `test_normalise::test_a_figure_from_a_filing_newer_than_the_last_presentation_is_never_marked` |

- [ ] **Step 3: Escribir el README**

Fichero `README.md`:

```markdown
# value-analyst

Deterministic engine behind a value-investing analysis agent. Phase 1, plan 1: SEC companies
(US GAAP). Every figure comes from an official filing with its provenance; a gap is `missing`
with a reason, never an estimate. The engine gives no price target and no verdict.

## Setup

    python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
    export VALOR_SEC_USER_AGENT="Your Name you@example.com"   # SEC requires a contact; never commit it

Local data (cache, SQLite, filings) lives in `~/.local/share/valor` (`VALOR_DATA_DIR` to change).

## Use

    valor find AAPL
    valor fetch AAPL --years 12
    valor accounts AAPL --years 10 --table
    valor gaps AAPL
    valor override AAPL <concept> <line_item> --from 2019-01-01 --to 2021-12-31 --reason "..." [--semantic] [--sign -1]
    valor override remove <id>
    valor status

JSON on stdout. Exit codes: 0 ok, 1 error, 2 ambiguous company, 3 out of scope. `--years` takes
1 to 100. `VALOR_DEBUG=1` also prints a redacted traceback on stderr for an unexpected failure
(a bug; the expected errors print only their JSON line, and the JSON line stays on stdout). A
second command that writes while another one is writing gets "another valor command is writing;
try again in a moment" (exit 1): run it again.

Marks, as printed beside each figure (`--table` prints a legend of the ones it used):
`✓` official XBRL, `✓!` official but its statement fails an accounting identity, `E` estimate
(reserved for later plans: nothing in plan 1 sets it),
`J` judgement (an override, or a judged mapping), `R` restated by a later filing, `G` minorities
gate not checked for the year, `S` per-share basis of a restatement unknown, `N` not re-reported
by the latest filing that presents this year (the line may now be included in another line of that
filing, so a column that adds it to the rest can count it twice, or be tagged under another
concept; the value is kept as the older filing printed it, and `valor gaps` names the filing), `—` no value (the reason is in `valor gaps`).

An override is applied by the skill with no approval step: it is active from the next `fetch`, it
outranks the standard mapping, every figure that uses it carries J, the `fetch` report and `valor
gaps` say how many figures each one changed (or why none: a typo in the concept, a range with no
report), `valor gaps` lists each with its justification and `semantic` flag, and `valor override
remove <id>` undoes it (its figures revert to the mapped value, or to `missing:no_mapping` if no
mapped concept is reported).
`fetch` also keeps the figures of 10-Q reports filed after the last annual report, flagged
`interim`, apart from the ten years; nothing is derived or annualised from them yet.

## Tests

    .venv/bin/python -m pytest -q
    VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q    # golden tests on frozen real data must run

Tests never use the network. Frozen real data: `python tools/capture_golden.py AAPL --document
2023-09-30`; every golden figure is traced to its 10-K in `tests/golden/SOURCES.md`
(`python tools/verify_golden_sources.py`).

## Not yet (next plans)

Plan 2: metrics (`missing:insufficient_history`), `valor latest` with LTM and the derived quarter,
quotes and FX, Graham, `compare`, `report-tables` (still SEC only); the quote sources are chosen in
`docs/decisions/0001-quote-sources.md`. Plan 3: `render-note`, `check-note`, web snapshots, the PDF
report. Plan 4: the skill, qualitative research, the interrogation of every override, and the first
real US analysis (reviewed with expert-witness). Plan 5: ESEF/UKSEF, the IFRS mapping, GLEIF/ISIN,
source precedence, non-SEC financial detection. Plan 6: PDF import (including carve-out years) and
EU interim reports. Plan 7: the read-only MCP server, Pluxee as the final test, the blind comparison.
The full list is the roadmap table of `docs/superpowers/plans/2026-10-21-value-analyst-phase1.md`.

Known limits of plan 1: the `N` mark also appears when a filer only changes the concept of a line
and keeps the same value (Coca-Cola's `lt_debt` 2023), and it misses a reclassification when the
newer filing still tags the absorbed concept in a note (the company data do not say which statement
a fact belongs to); a filing presents a year only within its own primary window (two balance dates,
three annual periods), so an anchor tagged in a note for an older date does not count; the split check on cover pages does not see multi-class issuers (GOOGL: two
different counts on one cover is `not_available`) or splits below 3-for-2, and a large buyback or
acquisition can look like a split (the per-share lines then say so instead of guessing); where a
filer reports a wider measure beside the one chosen (Walmart's `Revenues`) the other value is listed
under `also_reported_not_used`, not merged; a mezzanine reported in several parts is modelled by its
first part and the balance identity says `not_checked` instead of failing; operating leases are not
charted; interim figures are stored, not analysed; spelled-out numbers in inline XBRL
(`ixt-sec:numwordsen` and the like) are left unread and listed, never guessed (Apple's 2023 10-K has
one, on an extension concept). `valor gaps` also prints `also_reported_not_used`;
Walmart's measured residuals (lease conflict FY2019, cash-roll gap FY2021–22, no `Liabilities`, no
consolidated net profit) are reported as such and left to Plan 2.

## Decisions and plans

`docs/decisions/` (spike results), `docs/superpowers/specs/` (design), `docs/superpowers/plans/`.
```

- [ ] **Step 4: Commit**

```bash
git add README.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "docs: README and phase 1 plan 1 acceptance"
```
