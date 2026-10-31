# value-analyst — Plan 5: ESEF/UKSEF e IFRS

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que el motor analice empresas que no presentan en la SEC con el mismo rigor que las de EE. UU.: los informes ESEF/UKSEF de filings.xbrl.org en xBRL-JSON, un informe consolidado por ejercicio (gemelos comparados, informes de la matriz fuera), el mapeo IFRS sobre el mismo plan de cuentas (también para los emisores de la SEC que presentan un 20-F en IFRS), las líneas que solo están en las notas como `note_only` y no como cero, las extensiones con su etiqueta, su definición y su ancla IFRS como prueba de una override, GLEIF para ISIN y LEI, la precedencia entre un informe ESEF y un 20-F de la misma empresa (primaria, contraste, conflicto con los dos valores), los cambios de base de IFRS (NIIF 16 desde las etiquetas; NIIF 15 y 9 como lecturas citadas), la detección de financieras fuera de la SEC sin excluir a un emisor de vales, las diferencias de las métricas de un arrendatario NIIF 16, la Ficha del motor con su norma, su LEI, su ISIN y sus fuentes, y la skill que sabe recorrer todo eso. Los datos reales congelados (Inditex, Diageo, Unilever y los 20-F de Diageo y Unilever) se capturan una vez con red en la Task 21; todo lo demás corre sin red.

**Architecture:** Sobre el paquete `valor` de los Planes 1 a 4, sin cambiar su forma. Un subpaquete nuevo, `valor.esef` (`report.py` el lector de xBRL-JSON, `client.py` el registro y la elección de un informe por año, `package.py` el paquete del informe, `scope.py` la detección de financieras, `pipeline.py` el `fetch`, `fixtures.py` el recorte de los datos congelados), y tres módulos: `identifiers.py` (LEI e ISIN con sus dígitos de control), `gleif.py` y `precedence.py`. El plan de cuentas (`chart.toml`, `2026.3`) y la tabla de US GAAP no cambian; la tabla IFRS es `data/mapping_ifrs.toml` (`2026.5`). El almacén gana la migración 4 (la prueba de cada hueco). La CLI (`find`, `fetch` con `--sec`, `--primary`, `--isin`, `--ticker`) lee cada empresa con su tabla y, para una empresa en dos fuentes, sus cifras primarias con su contraste. La corrida gana la tabla del motor `identity` de la Ficha.

**Tech Stack:** el de los Planes 1 a 4 (Python >= 3.11, `httpx`, `lxml`, SQLite, `markdown-it-py`, WeasyPrint, PyMuPDF, `pytest`, `ruff`). Ninguna dependencia nueva: el paquete del informe es un zip (`zipfile`), sus linkbases XML (`lxml`, con entidades y red apagadas).

**Spec:** `docs/superpowers/specs/2026-10-21-value-analyst-design.md`: «Sources» 2 (ESEF/UKSEF) y 3 (GLEIF), «Precedence when a company is in two sources», «Normaliser» (candidatos US GAAP e IFRS por año de taxonomía; el ancla ESEF como prueba de una override), «Accounting-basis events», «Provenance» (`esef_xbrl`), «Metric definitions» (FCF, EBIT sin arrendamientos y ROIC de un emisor NIIF 16), «Scope» (financieras; Suiza), «Testing» (datos reales congelados, el año de adopción de NIIF 16) y «Open points» (forma y cobertura de filings.xbrl.org, código sectorial fuera de la SEC, líneas solo en notas). **Base:** rama `feat/plan5-plan` en `2713d3c` (Planes 1 a 4 fusionados en `main`, `e384b71`): **5060 pruebas** recogidas (`.venv/bin/python -m pytest -q -p no:cacheprovider --collect-only`).

**Lo que este plan no hace.** No importa PDF (Plan 6: también la comprobación 3 de solapamiento con ESEF contra los años en PDF, y las líneas `note_only` leídas de las notas en papel). No hace el servidor MCP ni Pluxee (Plan 7): **Pluxee y Sodexo no se usan en ninguna prueba ni en ningún dato congelado de este plan**, porque son la prueba ciega del Plan 7; el camino ESEF que Pluxee necesitará es el de este plan, y su captura será del Plan 7. No lee ni busca el análisis de Pluxee de Josemi. «Lo que este plan deja fuera, y quién lo recoge» está al final.

**Cómo se ha comprobado este plan.** El código de las Tasks 1 a 20 se escribió y se probó sobre una copia de trabajo de `2713d3c`, una confirmación por tarea, y después cada tarea se **reejecutó tal como está escrita** sobre otra copia limpia de `2713d3c`, en orden, con un programa que aplica los pasos «Fichero…», «En…, sustituye… por…» y «Añade al final…» (un ancla que no aparece exactamente una vez es un error; el texto de un bloque es exactamente lo que hay entre sus vallas, que terminan en salto de línea; «añade al final» deja una línea en blanco antes de lo añadido): en cada tarea las pruebas nuevas fallaron antes del código (el «Esperado» de su paso 2 es lo que salió, con la ruta de la copia sustituida por `<árbol>`), pasaron después (el de su paso 4) y `ruff` salió limpio; sus filas de mutación (`p5-1` a `p5-19`) se corrieron con `tools/mutate.py` y todas mueren. Tras las revisiones A y B (las dos «APROBADO CON CAMBIOS») y el fallo del controlador, el plan se enmendó y se volvió a comprobar entero de la misma forma, desde una copia limpia de `2713d3c`. El árbol final es idéntico, fichero a fichero, al de redacción, y la suite completa pasa en él con `VALOR_REQUIRE_GOLDEN=1`: **5285 pruebas** (ninguna `failed`; las doradas ESEF se saltan hasta la Task 21). Lo que no se pudo comprobar aquí, porque necesita red, está marcado **[red]** y es la Task 21: la captura de los datos reales, la comprobación a mano de sus cifras contra los informes publicados y la ejecución de las pruebas doradas ESEF sobre ellos. Quien obtenga otra cifra no la da por buena ni toca el código para que coincida: lee el hallazgo.

**Cómo se cuentan las pruebas.** La base es **5060**; al final de la Task 20, **5285**. Los pasos que corren la suite entera dicen «ningún `failed`» y no una cifra; cada tarea dice cuántas funciones de prueba añade.

**Qué se prueba sin red y qué no.** Sin red (`tests/conftest.py` la bloquea y se queda así): el lector de xBRL-JSON, el cliente del registro, la elección de informes y la comparación de gemelos, el paquete y sus anclas, GLEIF, la detección de financieras, el mapeo IFRS, `note_only` y otra moneda, NIIF 16 desde las etiquetas, las lecturas de NIIF 15 y 9 y sus notas, la migración 4, el pipeline ESEF entero, los 20-F en IFRS, la precedencia, la CLI, las métricas NIIF 16, la tabla `identity`, el recorte y la herramienta de captura, y la skill con su contrato: todo con extractos hechos a mano que siguen los formatos publicados (xBRL-JSON OIM, JSON:API de filings.xbrl.org y de GLEIF, linkbases XBRL 2.1 con el arco `wider-narrower` de ESMA) para una empresa inventada con un LEI y un ISIN válidos inventados (`tests/esef_support.py`). Eso prueba que **ninguna cifra se inventa ni se convierte en cero**: un hueco de notas, una moneda distinta, unos gemelos que discrepan, dos fuentes que discrepan o un arrendatario sin su principal salen sin valor con su motivo. **No prueba** que los nombres de los conceptos IFRS de la tabla sean los que usan de verdad Inditex, Diageo y Unilever, ni que la API real tenga la forma que la decisión 0002 midió hoy: eso lo mide la Task 21 sobre los datos congelados.

**Pasos solo del controlador.** La Task 21 entera es **[red]**: la corre el controlador con red o Josemi en su máquina, y su resultado (los datos congelados, `SOURCES.md` rellenado y la decisión 0010 completada) se confirma en el repositorio.

> **Paralelismo.** Cada tarea dice al principio de sus «Files» qué ficheros toca. Las que no comparten ficheros pueden ir en árboles de trabajo separados; **todas añaden filas al final de `tools/mutations.toml`** (etiquetas `p5-N`), que se une a mano (solo se añade) y se vuelve a validar tras unir. El mapa está en «File Structure».

## Prerrequisitos (los pone una persona, no el plan)

1. **Planes 1 a 4 fusionados** (`main` en `e384b71`), con las decisiones `0001` a `0008` escritas. La `0009` queda para el primer análisis real de EE. UU. (Task 18 del Plan 4); la de este plan es la `0010` (Task 20).
2. El paquete instalado: `.venv/bin/pip install -q -e ".[dev]"`. Ninguna tarea cambia `pyproject.toml`: los ficheros de datos nuevos (`data/mapping_ifrs.toml`, `data/financial_concepts.toml`) los cubre `data/*.toml` de `package-data`, y `valor.esef` lo encuentra `packages.find`.
3. **Solo para la Task 21, con red:**
   - acceso a `filings.xbrl.org` y a `api.gleif.org` (sin clave);
   - el **User-Agent de la SEC** con su contacto en la configuración local (`VALOR_SEC_USER_AGENT="Nombre correo@…"`), solo para `tools/capture_golden.py` de los 20-F, nunca en el repositorio;
   - leer, ese mismo día, los términos de uso de filings.xbrl.org y de GLEIF, y copiarlos en `--terms`;
   - los informes anuales publicados (PDF) de Inditex, Diageo y Unilever de los años que se comprueben a mano.
4. **Ninguna tarea de la 1 a la 20 abre `~/.config/valor/config.toml` ni usa la red.** Las pruebas siembran la caché con `seed_cache` y usan los datos de `tests/esef_support.py` y de `tests/golden/`.

## Global Constraints

Todas las tareas las cumplen implícitamente; las de los Planes 1 a 4 siguen vigentes (procedencia en cada cifra, `Decimal` siempre, nada rellena un hueco con una estimación, modo `offline`, pruebas sin red, JSON por stdout con códigos de salida 0, 1, 2 y 3, una `override` sin aprobación y visible, la clave de cotizaciones y el User-Agent de la SEC no salen en ningún mensaje, el informe no da precio objetivo ni veredicto, commits con la dirección noreply de GitHub y los trailers del encargo, nunca `git push` ni abrir PR). Los `git commit` de las tareas llevan `-m "$TRAILERS"`: cada sesión define antes `TRAILERS` con las dos líneas de su encargo (`Co-Authored-By: …` y `Claude-Session: …`, separadas por un salto de línea). Este plan añade, con las palabras de la spec:

- **«I don't know» antes que una cifra inventada, también en Europa.** Una línea que el informe ESEF da solo en sus notas es `note_only`, nunca `not_tagged` (que algunas métricas leen como cero); un año presentado en otra moneda es `other_currency:<unidades>` y nunca se convierte; un arrendatario NIIF 16 que no etiqueta su principal tiene un FCF desconocido, no uno sin alquiler.
- **Solo el informe consolidado** («Only the consolidated report is used; where an issuer also files a parent-only ESEF report, it is ignored»): uno por ejercicio; el de la matriz sola, el sin etiquetar y el de otra entidad se dejan fuera y se dice.
- **Gemelos y fuentes que discrepan son un conflicto con los dos valores**, nunca la cifra de uno: dos versiones del mismo informe («two filings of the same standing») y un ESEF frente a su 20-F («a disagreement beyond rounding gives status `conflict` with both values»).
- **El registro no está completo**: una empresa que filings.xbrl.org no lista es `source_unavailable:not_indexed` («not "company not covered"»), y la skill va al mecanismo oficial nacional, explícitamente.
- **El ancla ESEF es prueba, nunca regla**: se enseña junto al hueco, la override la propone la skill y la ataca el interrogatorio; el motor nunca la aplica.
- **Las cifras IFRS van a las mismas líneas del plan** con sus marcas (J donde el concepto es más ancho que la línea); la Ficha dice la norma, la fuente y su contraste en una tabla del motor (`identity`): un LEI o un CIK nunca se teclean en la prosa.
- **Las comprobaciones de los Planes 3 y 4 no se debilitan**: `check-note`, `check-pdf`, `check-delivery` y el interrogatorio siguen iguales; `identity` es una tabla más que `check-note` compara byte a byte y `check-delivery` exige; la lectura de NIIF 15 y 9 pasa por la misma comprobación de citas que ASC 606.
- **Ningún contacto viaja a otro servidor**: filings.xbrl.org y GLEIF se piden con su propio User-Agent.
- **Pluxee y Sodexo no aparecen en ningún dato de este plan**.

## Decisiones fuera de la spec (o que la precisan)

Cada tarea detalla las suyas en su cabecera; estas son las que cambian algo que el lector podría dar por hecho.

1. **Las empresas de prueba son Inditex, Diageo y Unilever, más los 20-F de Diageo (DEO) y Unilever (UL)** (Tasks 18 y 21). Son las que la decisión 0002 ya midió en el registro (con su LEI), no financieras y conocidas, y entre las tres ejercitan cada caso de la spec: Inditex (España, ESEF, ejercicio a 31 de enero con la etiqueta del año anterior, gemelos de idioma `-0`/`-1`), Diageo (Reino Unido, UKSEF, ejercicio a 30 de junio, presenta en dólares, extensiones ancladas como sus ventas netas de impuestos especiales, y un 20-F en la SEC) y Unilever (Reino Unido y Países Bajos, gemelos de jurisdicción, un `period_end` de la API que es una fecha de presentación, y un 20-F en la SEC con años anteriores a ESEF donde se ve **el año de adopción de NIIF 16, 2019**: ningún informe ESEF puede verlo, porque ESEF empieza en 2020 o 2021 con comparativos ya en NIIF 16). Pluxee y Sodexo quedan fuera (Plan 7).
2. **Un informe ESEF se ordena por su fin de ejercicio, no por el día de subida** (Task 3). Las versiones en español de Inditex se subieron todas el mismo día de 2026 (decisión 0002): ordenadas por fecha, el informe de 2021 habría reexpresado los comparativos del de 2025. El día real (`published`, o `date_added` si falta) va en el documento guardado.
3. **`note_only` es una lista de la tabla IFRS** (Task 1) y vale solo para fuentes ESEF (Task 2): depreciación del PP&E y de derechos de uso, amortización, PP&E bruto, I+D, pagos con acciones, intereses de la deuda y de arrendamientos, dividendo por acción, acciones emitidas y propias. La spec manda que el plan diga cuáles son: son esas. La importación de PDF (Plan 6) podrá leerlas de las notas, con su comprobación cruzada.
4. **Una empresa en dos fuentes son dos empresas enlazadas** (Task 14): `lei:<LEI>` con su `fetch` ESEF y `sec:<CIK>` con su `fetch` de la SEC, cada una con sus overrides, sus documentos y sus comprobaciones; el enlace (`--sec`) y la fuente primaria (`--primary`, por omisión ESEF, la de la cotización de origen) van en la empresa ESEF. Un año se toma entero de una fuente (Task 13). La alternativa, una sola empresa con dos fuentes en sus cifras, mezclaba en `company.detail` lo que escribe cada `fetch`.
5. **Financieras fuera de la SEC por sus propios estados** (Task 7): ni ESEF ni GLEIF dan un código sectorial, y la spec deja la fuente al plan. Los elementos que solo un banco, una aseguradora o una patrimonial ponen en la cara de sus estados; nunca los fondos de clientes ni los vales.
6. **NIIF 16 desde las etiquetas; NIIF 15 y 9 como lecturas** (Tasks 8 y 9), como pidió la decisión 0008. Un emisor IFRS no lee ASC 606 y sus tablas no llevan su nota.
7. **La Ficha gana una tabla del motor, `identity`** (Task 16), porque un LEI, un ISIN o un CIK tienen cifras que `check-note` rechazaría en la prosa. Toda corrida la lleva, también la de una empresa de EE. UU.
8. **Los datos congelados se recortan por clase y caben en 3 MB por empresa** (Task 17): todos los hechos numéricos, la taxonomía del paquete y el texto del informe más reciente; nada de las notas en bloque ni de las imágenes. Licencia: los informes son información regulada que los emisores publican por la Directiva de Transparencia y filings.xbrl.org redistribuye; el repositorio es privado; los términos de uso de filings.xbrl.org y de GLEIF se leen el día de la captura y quedan escritos en cada `CAPTURED.txt` (`--terms`, obligatorio). Si los términos no permiten guardar extractos para pruebas, la Task 21 se para y lo dice a Josemi.
9. **Las pruebas doradas ESEF tienen su propia puerta**, `VALOR_REQUIRE_ESEF_GOLDEN=1` (Task 18), para que la puerta de siempre siga verde hasta la captura.
10. **El rastreo de la instancia XBRL de los informes de la SEC anteriores a inline XBRL** (en la hoja de ruta del Plan 1 para este plan) **no entra**: es de la SEC, no de ESEF, y su prueba real necesita capturar con red un índice de un 10-K anterior a 2019. Los años sin inline XBRL siguen diciendo `no_inline_xbrl`. Lo recoge «Lo que este plan deja fuera».

## Review Focus

Ocho entradas que la spec implica, que ninguna tarea de «camino feliz» ejercita y que es más probable que le estallen a Josemi; cada una tiene su prueba en la tarea que posee el código.

1. **Un hueco de notas nunca es un cero.** Si la depreciación de los derechos de uso o los intereses de arrendamiento salieran `not_tagged`, el suelo del capex de mantenimiento y el EBIT sin arrendamientos se calcularían como si no existieran (Task 2: `test_a_note_only_line_the_report_does_not_tag_is_note_only_never_not_tagged`; Task 11: `test_a_line_the_esef_report_gives_only_in_a_note_is_note_only`).
2. **Las versiones de idioma no reexpresan nada.** Un informe ordenado por su día de subida haría de un comparativo de 2021 la «reexpresión» de uno de 2025 (Task 3: `test_the_plain_numeric_facts_become_raw_facts_of_one_annual_report`, que fija `filed` al fin del ejercicio; Task 4: `test_one_report_per_fiscal_year_the_highest_variant_wins_and_twins_are_compared`).
3. **Gemelos y fuentes que discrepan no eligen ganador.** (Task 11: `test_twins_that_disagree_make_that_figure_a_conflict_with_both_values`; Task 13: `test_a_disagreement_beyond_rounding_is_a_conflict_with_both_values`; Task 14: `test_a_disagreement_between_the_two_sources_is_a_conflict_with_both_values`.)
4. **Nada se convierte ni se mezcla entre monedas.** Diageo pasó a presentar en dólares (Task 2: `test_a_year_presented_in_another_currency_says_so_instead_of_not_tagged`; Task 13: `test_the_cross_check_in_another_currency_is_never_mixed_in`).
5. **El informe de la matriz nunca pasa por el del grupo.** (Task 3: `test_a_report_without_a_tagged_balance_sheet_is_parent_only_or_untagged` y `test_the_separate_member_is_read_by_namespace_whatever_the_prefix`; Task 11: `test_one_report_per_year_and_the_parent_only_one_left_out`.) Es una heurística con un límite declarado (decisión 0010): un informe solo de la matriz con balance y sin el eje separado se leería como del grupo; la Task 21 lo comprueba en los tres informes reales.
6. **Un emisor de vales no es un banco.** (Task 7: `test_a_voucher_issuer_with_client_funds_is_not_a_financial_company`.)
7. **El FCF de un arrendatario NIIF 16 nunca ignora el alquiler.** (Task 15: `test_an_ifrs_16_lessee_without_the_principal_tagged_has_an_unknown_fcf_not_a_rent_free_one`.)
8. **El contacto de la SEC no viaja a filings.xbrl.org ni a GLEIF.** (Task 14: `test_the_register_and_gleif_are_never_sent_the_sec_contact`; Task 17: la captura comprueba cada User-Agent que envía.)

## Estado tras el Plan 4

El Plan 4 está fusionado (`e384b71`) y este plan se escribió contra su código real (`src/valor` tal como está en `2713d3c`). Lo que los planes anteriores dejaron a este, uno a uno, con su tarea:

1. **Plan 1**: «Solo se mapea `us-gaap`; un 20-F IFRS se rechaza hasta el Plan 5» (Task 12); «las reglas de suma … el Plan 5 —las que el mapeo IFRS necesita—» (Task 1: la deuda a corto se suma con la regla de `derive.py` desde `ShorttermBorrowings` y `CurrentPortionOfLongtermBorrowings`); «"Empresa financiera" = SIC 6000–6799 … el Plan 5 comprobará que Pluxee no se excluye por esto» (Task 7, con un balance inventado de esa forma); «el rastreo de la instancia XBRL anterior a iXBRL se deja al Plan 5» (no entra: decisión 10); «`basis_break` … IFRS en el Plan 5, con el año de adopción de la NIIF 16 como prueba» (Tasks 8 y 21); la regla de etiqueta del año fiscal ESEF (Task 3).
2. **Decisión 0002**: el `fiscal_period_end` de los hechos (Task 3), `Decimal` entre gemelos (Tasks 3 y 4), el nulo como hueco (Task 3), `published` ausente como normal (Task 4, `FilingRow.day`), varios informes por periodo (Task 4), la moneda de los hechos (Task 2).
3. **Plan 2**: las cuatro líneas sin candidato US GAAP (`amort_other`, `other_finance_costs`, `provisions`, `client_funds_obligations`): las dos primeras y `provisions` las cubre o explica la tabla IFRS (Task 1); `client_funds_obligations` sigue siendo una extensión (Plan 7). La cobertura de intereses sobre los gastos financieros totales de IFRS (Task 1, `FinanceCosts` con J; Task 15). El segundo adaptador de cotizaciones («is ignored until Plan 5 brings a second adapter», `quote.py`): **no entra**; las cotizaciones europeas se dan a mano (Task 19, y «Lo que este plan deja fuera»).
4. **Plan 3**: «la moneda que no es USD en el informe» (Tasks 2, 13 y 16: los importes se imprimen en la moneda de presentación, que las tablas ya ponían en el título); «`snapshot` guarda la URL pedida … el plan que toque `http.py` (Plan 5)»: este plan **no toca `http.py`** (su cliente usa `CachedFetcher` tal cual), así que sigue fuera.
5. **Plan 4 / decisión 0008**: «Fields of the Ficha the engine does not supply (ISIN, LEI) | Plan 5» (Task 16); «Plan 5 (IFRS) adds its basis events (IFRS 16, 15, 9) through `valor basis-reading` where the tags do not show them» (Tasks 8 y 9); la guía de investigación, «Sources for companies outside the US … come with Plan 5» (Task 19); el contrato de la skill (Tasks 9, 14 y 19).

## File Structure

| Fichero | Responsabilidad | Tarea |
|---|---|---|
| `data/mapping_ifrs.toml`, `chart.py` (`MAPPING_FILES`, `load_ifrs`, `load_for`, `note_only_lines`), `tests/test_chart_closure.py` | el mapeo IFRS | 1 |
| `periods.py` (`ESEF_FORM`), `model.py` (`NOTE_ONLY`, `OTHER_CURRENCY`), `normalise.py` (`note_only`, `_other_units`) | ESEF en el normalizador | 2 |
| `esef/__init__.py`, `esef/report.py`, `tests/esef_support.py` | el lector de xBRL-JSON | 3 |
| `identifiers.py`, `esef/client.py` | el registro y un informe por año | 4 |
| `esef/package.py` | etiquetas, definiciones y anclas | 5 |
| `gleif.py` | GLEIF | 6 |
| `data/financial_concepts.toml`, `esef/scope.py` | financieras fuera de la SEC | 7 |
| `basis.py`, `tests/test_chart_closure.py` | NIIF 16 desde las etiquetas | 8 |
| `readings.py`, `report.py` (`ifrs_extra`, `basis_extra`), `cli.py` (`cmd_basis_reading`, `cmd_report_tables`), `contract.toml`, `tests/test_chart_closure.py` | NIIF 15 y 9, notas de base | 9 |
| `store.py` (`SCHEMA_V4`, `company`), `tests/test_store.py` | migración 4 | 10 |
| `esef/pipeline.py`, `tests/esef_support.py` | `fetch_esef` | 11 |
| `pipeline.py` (`fetch_sec`), `cli.py` (`Context`, `_analysable`, `cmd_fetch`…), `tests/test_pipeline_cli.py` | 20-F en IFRS | 12 |
| `precedence.py` | dos fuentes | 13 |
| `cli.py` (`find`, `fetch`, `_facts`…), `esef/client.py` (`USER_AGENT`), `contract.toml`, `tests/esef_support.py`, `tests/test_pipeline_cli.py` | la CLI ESEF | 14 |
| `metrics/capex.py` | métricas NIIF 16 | 15 |
| `report.py` (`identity_tables`, `RUN_ORDER`, `GAP_TEXT`, `SOURCE_KIND`), `cli.py` (`_identity`), `templates/note.md`, `tests/delivery_support.py`, `tests/test_report_cli.py`, `tests/test_golden_peers.py` | la tabla `identity` | 16 |
| `esef/fixtures.py`, `tools/capture_esef.py` | recorte y captura | 17 |
| `tests/test_esef_golden.py`, `tests/golden/esef/SOURCES.md` | pruebas doradas ESEF | 18 |
| `SKILL.md`, `contract.toml`, `references/research.md`, `tests/test_skill_contract.py`, `tests/test_skill_template.py` | la skill | 19 |
| `docs/decisions/0010-esef-ifrs.md`, `README.md` | documentación | 20 |
| `tests/golden/esef/*/`, `tests/golden/DEO/`, `tests/golden/UL/`, `tests/golden/esef/SOURCES.md`, `tools/mutations.toml`, `docs/decisions/0010-esef-ifrs.md` | **[red]** la captura | 21 |
| `tools/mutations.toml` | filas `p5-1` a `p5-19` (y `p5-21`), solo se añade | todas menos 18 y 20 |

**Orden y paralelismo** (comprobado contra los ficheros que toca cada tarea y contra las anclas de cada «sustituye»). Ficheros compartidos: `cli.py` lo tocan 9, 12, 14 y 16; `report.py`, 9 y 16; `tests/esef_support.py`, 3, 4, 6, 11 y 14 (cada una añade al final); `tests/test_chart_closure.py`, 1, 8 y 9; `contract.toml`, 9, 14 y 19; `tests/test_pipeline_cli.py`, 12 y 14; `esef/client.py`, 4 y 14; `SKILL.md`, 19; `tests/test_report_cli.py`, solo 16. Cadenas por dependencia de código: 1 → 2; 2 → 3 → 4 (4 usa `EsefReport`) → 11; 5, 6, 7 y 10 necesitan 1-4 ya aplicadas; entre sí son independientes; 8 → 9 por `test_chart_closure.py` (y 8 necesita la 2 por `ESEF_FORM` en su prueba); 11 necesita 1, 3, 4, 5, 6, 7, 8 y 10 (de la 6, lo que añade al final de `tests/esef_support.py`, donde ancla la 11); 12 necesita 1 y 8; **9 → 12 → 14 → 16 es una cadena** por `cli.py` (cada una ancla en lo que deja la anterior: la 14 en `_analysable` y `cmd_fetch` de la 12, la 16 en `_documents` de la 14); 13 es pura y va cuando quiera, pero la 14 la importa; 15 es independiente (solo `metrics/capex.py`); 17 necesita 4, 6 y 14 (`USER_AGENT`) y 11 (su prueba hace `fetch_esef`); 18 necesita 11, 12 y 13; 19 necesita 9, 14 y 16 (contrato y plantilla); 20, todas. Mapa: **1 → 2 → 3 → 4**; después, a la vez, **A = 5**, **B = 6**, **C = 7**, **D = 10**, **E = 8 → 9**, **F = 13**, **G = 15**; **11** tras A, B, C, D y E; **12** tras 9; **14** tras 11, 12, 13 y B; **16** tras 14; **17** tras 14; **18** tras 14; **19** tras 16; **20**; **21 [red]** la última. La 15 y la 13 pueden ir en cualquier momento tras la 4. Las tareas que van a la vez en árboles separados se unen a mano en `tools/mutations.toml` (solo añaden filas) y en `tests/esef_support.py` (solo añaden al final); se vuelve a validar que cada fila de mutación encuentra su `old` una sola vez.

---

### Task 1: El mapeo IFRS: una segunda tabla sobre el mismo plan de cuentas

La spec pide «a versioned mapping table with, for each chart line, an ordered list of candidate concepts (US GAAP and IFRS, by taxonomy year)». Hoy solo existe `mapping_us_gaap.toml` y la CLI carga solo esa. Esta tarea añade `data/mapping_ifrs.toml` (taxonomía `ifrs-full`, versión `2026.5`) con los candidatos de cada una de las 89 líneas, con rango, signo, juicio y conceptos ambiguos como la tabla de US GAAP, y la lista `note_only` de las líneas que un informe IFRS da en sus notas. El plan de cuentas (`chart.toml`, `2026.3`) y la tabla US GAAP no cambian: ninguna empresa de EE. UU. tiene que volver a bajarse.

Decisiones fuera de la spec:

1. **Primero la partida de la cara del estado, después el desglose.** `Revenue` (NIC 1) antes que `RevenueFromContractsWithCustomers` (NIIF 15, una parte si hay otros ingresos, y por eso un juicio, J); `ProfitLossFromOperatingActivities` es el EBIT.
2. **Lo más ancho es un juicio (J) y va por debajo**: `InterestExpense` (con NIIF 16 incluye los intereses de arrendamiento) y `FinanceCosts` (todos los gastos financieros) son candidatos de `interest_expense_debt` con `judgement = true`; también `TradeAndOtherCurrentReceivables`, `TradeAndOtherCurrentPayables`, `PropertyPlantAndEquipmentIncludingRightofuseAssets`, `LongtermBorrowings`, `NoncurrentProvisions`, `CurrentInvestments`. Y lo más estrecho que sustituye a la partida entera también: los dividendos a los accionistas de la matriz, la compra de acciones propias y la emisión y el reembolso de deuda no corriente (una parte por el todo, J; la prueba lo fija línea a línea).
3. **Por año de taxonomía**: el nombre que la Fundación IFRS sustituyó se queda como candidato de rango menor con el año en un comentario (`PaymentsOfFinanceLeaseLiabilitiesClassifiedAsFinancingActivities`, NIC 17, antes de 2019).
4. **Una línea sin elemento IFRS dice por qué** en un comentario (`candidates = []`): doce líneas (amortización de intangibles adquiridos, otros gastos financieros, fondos de clientes y sus obligaciones, valores negociables, PP&E bruto, papel comercial, otros préstamos a corto, patrimonio temporal, acciones propias, efectivo de un grupo enajenable). Nunca se rellenan adivinando: una extensión del emisor es un hueco que mapea una override, con el ancla ESEF como prueba.
5. **`DepreciationExpense` es ambiguo para `dep_ppe`**: en un emisor NIIF 16 que presenta por naturaleza incluye los derechos de uso; un año que solo etiqueta ese concepto es `ambiguous_concept`, nunca la depreciación del PP&E.
6. **`note_only` es una opción de la tabla**, validada (`chart.note_only_lines`): solo líneas del plan, cada una una vez. La aplica el normalizador a las fuentes ESEF (Task 2), no a un 20-F de la SEC, que etiqueta sus notas en detalle.
7. **La prueba de cierre de `test_chart_closure.py` cambia su texto** para las cuatro líneas sin candidato US GAAP: dos las rellena ahora la tabla IFRS (`amort_other`, `provisions`) y la prueba lo comprueba; las otras dos no tienen elemento en ninguna de las dos normas.

**Files:**
- Create: `src/valor/data/mapping_ifrs.toml`, `tests/test_mapping_ifrs.py`
- Modify: `src/valor/chart.py`, `tests/test_chart_closure.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `chart.load_mapping`, `Chart`, `Mapping`, `ChartError` (Plan 1).
- Produces: `data/mapping_ifrs.toml`; `chart.MAPPING_FILES`, `load_ifrs(chart=None) -> (Chart, Mapping)`, `load_for(standard, chart=None)`, `note_only_lines(mapping, chart) -> frozenset[str]`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (10 funciones de prueba nuevas)

En `tests/test_chart_closure.py`, sustituye:

````python
from valor.chart import load_us_gaap
````

por:

````python
from valor.chart import load_ifrs, load_us_gaap
````

En `tests/test_chart_closure.py`, sustituye:

````python
# Lines without a US GAAP candidate, and the plan that fills each one. (The US GAAP totals of
# interest are candidates of ``interest_expense_debt``, not of ``other_finance_costs``.)
NO_US_CANDIDATE = {
    "amort_other": "plan 5: IFRS mapping",
    "other_finance_costs": "plan 5: IFRS mapping (total finance costs)",
    "provisions": "plan 5: IFRS mapping",
    "client_funds_obligations": "plan 5: IFRS mapping, proved with Pluxee in plan 7",
````

por:

````python
# Lines without a US GAAP candidate, and what fills each one. (The totals of interest and of finance
# costs are candidates of ``interest_expense_debt`` in both tables, never of ``other_finance_costs``.)
NO_US_CANDIDATE = {
    "amort_other": "ifrs: AmortisationExpense (J), mapping_ifrs.toml",
    "other_finance_costs": "no element in either standard",
    "provisions": "ifrs: Provisions, mapping_ifrs.toml",
    "client_funds_obligations": "an extension in both standards: an override (plan 7)",
````

En `tests/test_chart_closure.py`, sustituye:

````python
    assert empty == set(NO_US_CANDIDATE)
````

por:

````python
    assert empty == set(NO_US_CANDIDATE)
    _, ifrs = load_ifrs()
    filled = {line for line, why in NO_US_CANDIDATE.items() if why.startswith("ifrs:")}
    assert filled == {line for line in NO_US_CANDIDATE if ifrs.for_line(line)}
````

Fichero `tests/test_mapping_ifrs.py`:

````python
"""The IFRS mapping (ifrs-full): every chart line has candidates or says why it has none, cash
payments are stored negative, the wider concepts are judgements and the note-only lines are named."""

import tomllib
from importlib import resources

import pytest

from valor.chart import MAPPING_FILES, ChartError, load_for, load_ifrs, load_us_gaap, note_only_lines


def _raw():
    return tomllib.loads(resources.files("valor.data").joinpath("mapping_ifrs.toml")
                        .read_text(encoding="utf-8"))


def test_the_ifrs_table_maps_onto_the_same_chart_with_qualified_concepts():
    chart, mapping = load_ifrs()
    assert mapping.taxonomy == "ifrs-full" and mapping.version == "2026.5"
    assert set(mapping.candidates) == set(chart.ids())
    assert mapping.for_line("revenue")[0].concept == "ifrs-full:Revenue"
    assert mapping.for_line("ebit")[0].concept == "ifrs-full:ProfitLossFromOperatingActivities"
    assert mapping.options["net_change_cash_includes_fx"] is True
    assert load_us_gaap()[0] == chart  # one chart for both standards


def test_every_line_is_written_in_the_table_and_an_empty_one_says_why():
    chart, _ = load_ifrs()
    raw = _raw()
    assert set(raw["line"]) == set(chart.ids())
    text = resources.files("valor.data").joinpath("mapping_ifrs.toml").read_text(encoding="utf-8")
    blocks = text.split("[line.")[1:]
    empty = [b.split("]")[0] for b in blocks if "candidates = []" in b]
    assert empty and all(b.splitlines()[1].startswith("#") for b in blocks
                         if b.split("]")[0] in empty), "an empty IFRS line needs its reason first"


def test_cash_payments_are_stored_negative_and_receipts_positive():
    _, mapping = load_ifrs()
    for line in ("capex_ppe", "capex_intangibles", "acquisitions", "dividends_paid", "buybacks",
                 "debt_repaid", "lease_principal_paid", "interest_paid"):
        assert {c.sign for c in mapping.for_line(line)} == {-1}, line
    for line in ("cfo", "cfi", "cff", "disposals", "share_issuance", "debt_issued", "revenue"):
        assert {c.sign for c in mapping.for_line(line)} == {1}, line


def test_the_wider_concepts_are_judgements_and_rank_below_the_exact_ones():
    _, mapping = load_ifrs()
    interest = [(c.concept, c.judgement) for c in mapping.for_line("interest_expense_debt")]
    assert interest == [("ifrs-full:InterestExpenseOnBorrowings", False),
                        ("ifrs-full:InterestExpense", True), ("ifrs-full:FinanceCosts", True)]
    for line in ("trade_receivables", "trade_payables", "ppe_net", "lt_debt", "provisions"):
        first, *rest = mapping.for_line(line)
        assert not first.judgement and rest and all(c.judgement for c in rest), line
    assert [c.judgement for c in mapping.for_line("liquid_investments")] == [False, True]
    # a narrower fallback is a judgement too: a part of the line stands for all of it
    for line in ("revenue", "dividends_paid", "buybacks", "debt_issued", "debt_repaid"):
        assert [c.judgement for c in mapping.for_line(line)] == [False, True], line


def test_the_ifrs_16_lines_are_the_lease_elements_and_the_ias_17_name_is_the_fallback():
    _, mapping = load_ifrs()
    assert [c.concept for c in mapping.for_line("lease_principal_paid")] == [
        "ifrs-full:PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities",
        "ifrs-full:PaymentsOfFinanceLeaseLiabilitiesClassifiedAsFinancingActivities"]
    assert mapping.for_line("lease_current")[0].concept == "ifrs-full:CurrentLeaseLiabilities"
    assert mapping.for_line("rou_assets")[0].concept == "ifrs-full:RightofuseAssets"
    assert mapping.for_line("lease_interest")[0].concept == "ifrs-full:InterestExpenseOnLeaseLiabilities"


def test_the_lines_without_an_ifrs_element_are_these_and_nothing_else():
    chart, mapping = load_ifrs()
    empty = {line.id for line in chart.lines if not mapping.for_line(line.id)}
    assert empty == {"amort_acquired_intangibles", "other_finance_costs", "client_funds_assets",
                     "client_funds_obligations", "marketable_current", "marketable_noncurrent",
                     "ppe_gross", "commercial_paper", "st_borrowings_other", "temporary_equity",
                     "treasury_shares", "cash_disposal_group"}


def test_the_depreciation_by_nature_is_ambiguous_and_never_a_figure_of_its_own():
    _, mapping = load_ifrs()
    assert mapping.ambiguous_for("dep_ppe") == ("ifrs-full:DepreciationExpense",)
    assert all(c.concept != "ifrs-full:DepreciationExpense" for line in mapping.candidates
               for c in mapping.for_line(line))


def test_the_note_only_lines_are_chart_lines_and_us_gaap_has_none():
    chart, mapping = load_ifrs()
    assert note_only_lines(mapping, chart) == frozenset(
        {"dep_ppe", "dep_rou", "amort_other", "ppe_gross", "rnd", "sbc", "interest_expense_debt",
         "lease_interest", "dps", "shares_issued", "treasury_shares"})
    assert note_only_lines(load_us_gaap()[1], chart) == frozenset()


@pytest.mark.parametrize("value", [["no_such_line"], "dps", ["dps", "dps"]])
def test_a_note_only_list_that_is_not_a_list_of_chart_lines_is_an_error(value):
    chart, mapping = load_ifrs()
    broken = type(mapping)(mapping.version, mapping.taxonomy, {**mapping.options, "note_only": value},
                           mapping.candidates, mapping.ambiguous)
    with pytest.raises(ChartError, match="note_only"):
        note_only_lines(broken, chart)


def test_the_mapping_of_a_standard_is_chosen_by_name_and_an_unknown_one_is_refused():
    assert set(MAPPING_FILES) == {"us-gaap", "ifrs-full"}
    assert load_for("ifrs-full")[1].taxonomy == "ifrs-full"
    assert load_for("us-gaap")[1].taxonomy == "us-gaap"
    with pytest.raises(ChartError, match="no mapping for the accounting standard"):
        load_for("hgb")
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_chart_closure.py tests/test_mapping_ifrs.py
```

Esperado: `2 errors`; el primer error: `ImportError: cannot import name 'load_ifrs' from 'valor.chart' (<árbol>/src/valor/chart.py)`.

- [ ] **Step 3: Implementar**

En `src/valor/chart.py`, sustituye:

````python
    return chart, load_mapping("mapping_us_gaap.toml", chart)
````

por:

````python
    return chart, load_mapping("mapping_us_gaap.toml", chart)


# The accounting standard of a company (``Company.accounting_standard``) -> its mapping table.
MAPPING_FILES = {"us-gaap": "mapping_us_gaap.toml", "ifrs-full": "mapping_ifrs.toml"}


def load_ifrs(chart: Chart | None = None) -> tuple[Chart, Mapping]:
    chart = chart or load_chart()
    return chart, load_mapping("mapping_ifrs.toml", chart)


def load_for(standard: str, chart: Chart | None = None) -> tuple[Chart, Mapping]:
    """The chart and the mapping of an accounting standard; an unknown one is an error, never the
    US GAAP table by default."""
    if standard not in MAPPING_FILES:
        raise ChartError(f"no mapping for the accounting standard {standard!r}: one of "
                         f"{', '.join(MAPPING_FILES)}")
    chart = chart or load_chart()
    return chart, load_mapping(MAPPING_FILES[standard], chart)


def note_only_lines(mapping: Mapping, chart: Chart) -> frozenset[str]:
    """The lines the mapping says a report gives only in its notes (``note_only``): chart lines, each
    once. A table without the option has none."""
    names = mapping.options.get("note_only", [])
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise ChartError(f"{mapping.taxonomy}: note_only must be a list of chart line ids")
    unknown = sorted(set(names) - set(chart.ids()))
    if unknown or len(names) != len(set(names)):
        raise ChartError(f"{mapping.taxonomy}: note_only names unknown or repeated lines {unknown}")
    return frozenset(names)
````

Fichero `src/valor/data/mapping_ifrs.toml`:

````toml
# IFRS candidate concepts per chart line (taxonomy ifrs-full), ranked like mapping_us_gaap.toml: the
# first listed is the most preferred, `tied = true` shares the rank of the previous one, `judgement =
# true` marks a concept whose use as the line is itself a judgement (J), `sign = -1` stores a cash
# payment (tagged positive) as negative, `ambiguous` names concepts that are never a figure by
# themselves. Used for ESEF/UKSEF reports (filings.xbrl.org) and for SEC filers that report under
# IFRS (20-F): companyfacts and the reports carry the same ifrs-full names.
#
# By taxonomy year: a concept the IFRS Foundation replaced keeps its place as a lower-ranked
# candidate of the line, with the year in a comment (IAS 17 finance leases before IFRS 16, 2019).
# A chart line with no IFRS element (`candidates = []`) says why in a comment: it is never filled by
# a guess; an extension the filer uses for it is a gap that an override maps, with the ESEF anchor as
# evidence.
#
# note_only: the lines an IFRS report gives in its notes, not on the face of the primary statements.
# ESEF requires only block tags for the notes, so in an ESEF year such a line the filer does not tag
# is missing with the reason note_only, never "not tagged" (which some metrics read as zero): it is
# in the report, as text. Only for the source esef_xbrl; a 20-F at the SEC tags its notes in detail.

version = "2026.5"
taxonomy = "ifrs-full"
net_change_cash_includes_fx = true
note_only = ["dep_ppe", "dep_rou", "amort_other", "ppe_gross", "rnd", "sbc", "interest_expense_debt",
             "lease_interest", "dps", "shares_issued", "treasury_shares"]

[line.revenue]
# The IAS 1 face line first; the IFRS 15 disaggregation total (a part when the filer has other
# revenue) is the fallback: a judgement (J), a part standing for the whole.
candidates = [{ concept = "Revenue" }, { concept = "RevenueFromContractsWithCustomers", judgement = true }]
[line.cost_of_sales]
candidates = [{ concept = "CostOfSales" }]
[line.gross_profit]
candidates = [{ concept = "GrossProfit" }]
[line.sga]
# Distribution costs and administrative expense are two lines of the IFRS face; they are not added
# up here (no sum rule): the line is the combined element or nothing.
candidates = [{ concept = "SellingGeneralAndAdministrativeExpense" }]
[line.rnd]
candidates = [{ concept = "ResearchAndDevelopmentExpense" }]
[line.dep_ppe]
candidates = [{ concept = "DepreciationPropertyPlantAndEquipment" }]
# The depreciation of an IFRS 16 filer presented by nature holds the right-of-use assets too: it is
# this line, the next one or their sum, by filer.
ambiguous = ["DepreciationExpense"]
[line.dep_rou]
candidates = [{ concept = "DepreciationRightofuseAssets" }]
[line.amort_acquired_intangibles]
# IFRS has no element for the amortisation of acquired intangibles: the total amortisation is
# amort_other (J), so nothing is subtracted twice.
candidates = []
[line.amort_other]
# All the amortisation of intangibles, the acquired ones included: a judgement (J).
candidates = [{ concept = "AmortisationExpense", judgement = true }]
[line.da_total]
# The third also holds impairment losses: a judgement (J).
candidates = [{ concept = "DepreciationAndAmortisationExpense" },
              { concept = "AdjustmentsForDepreciationAndAmortisationExpense" },
              { concept = "DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss", judgement = true }]
[line.other_operating]
candidates = [{ concept = "OtherOperatingIncomeExpense" }]
[line.ebit]
candidates = [{ concept = "ProfitLossFromOperatingActivities" }]
[line.interest_expense_debt]
# InterestExpense of an IFRS 16 filer holds the lease interest; FinanceCosts is every finance cost:
# both judgements (J), and the cover of interest is then computed on a wider figure and says so.
candidates = [{ concept = "InterestExpenseOnBorrowings" },
              { concept = "InterestExpense", judgement = true },
              { concept = "FinanceCosts", judgement = true }]
[line.lease_interest]
candidates = [{ concept = "InterestExpenseOnLeaseLiabilities" }]
[line.other_finance_costs]
# No IFRS element for "the finance costs other than interest": the total of finance costs is a
# judgement candidate of interest_expense_debt, never this line.
candidates = []
[line.finance_income]
candidates = [{ concept = "FinanceIncome" }]
[line.associates_share]
candidates = [{ concept = "ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod" }]
[line.pretax_profit]
candidates = [{ concept = "ProfitLossBeforeTax" }]
[line.income_tax]
candidates = [{ concept = "IncomeTaxExpenseContinuingOperations" }]
[line.discontinued_ops]
candidates = [{ concept = "ProfitLossFromDiscontinuedOperations" }]
[line.net_profit]
# IFRS names the consolidated profit and the parent's share apart: no condition is needed.
candidates = [{ concept = "ProfitLoss" }]
[line.minorities_pl]
candidates = [{ concept = "ProfitLossAttributableToNoncontrollingInterests" }]
[line.net_profit_attrib]
candidates = [{ concept = "ProfitLossAttributableToOwnersOfParent" }]
[line.eps_basic]
candidates = [{ concept = "BasicEarningsLossPerShare" }, { concept = "BasicAndDilutedEarningsLossPerShare" }]
[line.eps_diluted]
candidates = [{ concept = "DilutedEarningsLossPerShare" }, { concept = "BasicAndDilutedEarningsLossPerShare" }]
[line.shares_basic]
candidates = [{ concept = "WeightedAverageShares" }]
[line.shares_diluted]
candidates = [{ concept = "AdjustedWeightedAverageShares" }]
[line.dps]
# The dividends recognised in the year, per share; the one proposed for the year (approved after the
# year end) is another measure: a judgement (J).
candidates = [{ concept = "DividendsRecognisedAsDistributionsToOwnersOfParentPerShare" },
              { concept = "DividendsProposedOrDeclaredBeforeFinancialStatementsAuthorisedForIssueButNotRecognisedAsDistributionToOwnersPerShare", judgement = true }]

[line.cash]
candidates = [{ concept = "CashAndCashEquivalents" }]
[line.restricted_cash]
# Never part of `cash`. The current part alone is a judgement (J).
candidates = [{ concept = "RestrictedCashAndCashEquivalents" },
              { concept = "CurrentRestrictedCashAndCashEquivalents", judgement = true }]
[line.client_funds_assets]
# No IFRS element for funds held for clients: an extension, mapped with an override.
candidates = []
[line.client_funds_obligations]
# No IFRS element for vouchers in circulation or client fund obligations: an extension, mapped with
# an override (Plan 7).
candidates = []
[line.liquid_investments]
# Current investments are a broad label: a judgement (J), as the spec asks of a broad label used as
# highly liquid.
candidates = [{ concept = "ShorttermDepositsNotClassifiedAsCashEquivalents" },
              { concept = "CurrentInvestments", judgement = true }]
[line.marketable_current]
# Other current financial assets hold derivatives and loans as often as securities: never taken as
# highly liquid. A filer that tags its securities with an extension maps them with an override.
candidates = []
[line.marketable_noncurrent]
# Non-current investments are as broad: an extension or an override, never a guess.
candidates = []
[line.trade_receivables]
# Trade and other receivables is wider than the trade receivables: a judgement (J).
candidates = [{ concept = "CurrentTradeReceivables" },
              { concept = "TradeAndOtherCurrentReceivables", judgement = true }]
[line.inventories]
candidates = [{ concept = "Inventories" }]
[line.other_current_assets]
candidates = [{ concept = "OtherCurrentAssets" }]
[line.total_current_assets]
candidates = [{ concept = "CurrentAssets" }]
[line.ppe_net]
# The second one holds the right-of-use assets: a judgement (J).
candidates = [{ concept = "PropertyPlantAndEquipment" },
              { concept = "PropertyPlantAndEquipmentIncludingRightofuseAssets", judgement = true }]
[line.ppe_gross]
# IFRS tags the gross carrying amount on a dimension (GrossCarryingAmountMember): never a plain fact.
candidates = []
[line.rou_assets]
candidates = [{ concept = "RightofuseAssets" }]
[line.goodwill]
candidates = [{ concept = "Goodwill" }]
[line.other_intangibles]
candidates = [{ concept = "IntangibleAssetsOtherThanGoodwill" }]
[line.associates_investments]
# The associates alone leave the joint ventures out: a judgement (J).
candidates = [{ concept = "InvestmentsAccountedForUsingEquityMethod" },
              { concept = "InvestmentsInAssociatesAccountedForUsingEquityMethod", judgement = true }]
[line.other_noncurrent_assets]
candidates = [{ concept = "OtherNoncurrentAssets" }]
[line.total_assets]
candidates = [{ concept = "Assets" }]
[line.trade_payables]
# Trade and other payables is wider than the trade payables: a judgement (J).
candidates = [{ concept = "TradeAndOtherCurrentPayablesToTradeSuppliers" },
              { concept = "TradeAndOtherCurrentPayables", judgement = true }]
[line.st_debt]
# The current borrowings in one line. A filer that prints the short-term borrowings and the current
# portion of the long-term ones apart gets their sum from derive.py (the same rule as US GAAP).
candidates = [{ concept = "CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings" }]
[line.commercial_paper]
# No IFRS element for commercial paper: it is inside the short-term borrowings.
candidates = []
[line.st_borrowings_total]
candidates = [{ concept = "ShorttermBorrowings" }]
[line.st_borrowings_other]
# No IFRS element: the short-term borrowings are one line.
candidates = []
[line.lt_debt_current]
candidates = [{ concept = "CurrentPortionOfLongtermBorrowings" }]
[line.lease_current]
candidates = [{ concept = "CurrentLeaseLiabilities" }]
[line.other_current_liabilities]
candidates = [{ concept = "OtherCurrentLiabilities" }]
[line.total_current_liabilities]
candidates = [{ concept = "CurrentLiabilities" }]
[line.lt_debt]
# Long-term borrowings may hold the current portion too: a judgement (J), below the non-current one.
candidates = [{ concept = "NoncurrentPortionOfNoncurrentBorrowings" },
              { concept = "LongtermBorrowings", judgement = true }]
[line.lease_noncurrent]
candidates = [{ concept = "NoncurrentLeaseLiabilities" }]
[line.pension_deficit]
# The provision for employee benefits holds other benefits too: a judgement (J).
candidates = [{ concept = "NetDefinedBenefitLiability" },
              { concept = "NoncurrentProvisionsForEmployeeBenefits", judgement = true }]
[line.provisions]
# The non-current part alone is a judgement (J).
candidates = [{ concept = "Provisions" }, { concept = "NoncurrentProvisions", judgement = true }]
[line.other_noncurrent_liabilities]
candidates = [{ concept = "OtherNoncurrentLiabilities" }]
[line.total_liabilities]
candidates = [{ concept = "Liabilities" }]
[line.temporary_equity]
# IFRS has no mezzanine: a puttable instrument is a liability or equity.
candidates = []
[line.equity_attrib]
candidates = [{ concept = "EquityAttributableToOwnersOfParent" }]
[line.minorities_bs]
candidates = [{ concept = "NoncontrollingInterests" }]
[line.total_equity]
candidates = [{ concept = "Equity" }]
[line.total_liabilities_and_equity]
candidates = [{ concept = "EquityAndLiabilities" }]
[line.shares_issued]
candidates = [{ concept = "NumberOfSharesIssued" }]
[line.treasury_shares]
# The count of treasury shares has no element of its own in ifrs-full (TreasuryShares is an amount).
candidates = []

[line.cfo]
candidates = [{ concept = "CashFlowsFromUsedInOperatingActivities" }]
[line.sbc]
# The expense of the remuneration note stands in for the cash-flow add-back: a judgement (J).
candidates = [{ concept = "AdjustmentsForSharebasedPayments" },
              { concept = "ExpenseFromSharebasedPaymentTransactionsWithEmployees", judgement = true }]
[line.capex_ppe]
# The second one covers PP&E, intangibles, investment property and other non-current assets: a
# judgement (J), and the capex of the intangibles is not added to it again (metrics/capex.py,
# BROAD_CAPEX).
candidates = [{ concept = "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities", sign = -1 },
              { concept = "PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets", sign = -1, judgement = true }]
[line.capex_intangibles]
candidates = [{ concept = "PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities", sign = -1 }]
[line.acquisitions]
candidates = [{ concept = "CashFlowsUsedInObtainingControlOfSubsidiariesOrOtherBusinessesClassifiedAsInvestingActivities", sign = -1 }]
[line.disposals]
candidates = [{ concept = "ProceedsFromSalesOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities" }]
[line.other_investing]
candidates = [{ concept = "OtherInflowsOutflowsOfCashClassifiedAsInvestingActivities" }]
[line.cfi]
candidates = [{ concept = "CashFlowsFromUsedInInvestingActivities" }]
[line.dividends_paid]
# Those paid to the parent's shareholders alone leave out the minorities' dividends: the fallback,
# a judgement (J).
candidates = [{ concept = "DividendsPaidClassifiedAsFinancingActivities", sign = -1 },
              { concept = "DividendsPaidToEquityHoldersOfParentClassifiedAsFinancingActivities", sign = -1, judgement = true }]
[line.buybacks]
# The treasury shares bought leave out the shares redeemed: a judgement (J).
candidates = [{ concept = "PaymentsToAcquireOrRedeemEntitysShares", sign = -1 },
              { concept = "PurchaseOfTreasuryShares", sign = -1, judgement = true }]
[line.share_issuance]
candidates = [{ concept = "ProceedsFromIssuingShares" }]
[line.debt_issued]
# The non-current borrowings alone leave out the short-term ones: a judgement (J), as below.
candidates = [{ concept = "ProceedsFromBorrowingsClassifiedAsFinancingActivities" },
              { concept = "ProceedsFromNoncurrentBorrowings", judgement = true }]
[line.debt_repaid]
candidates = [{ concept = "RepaymentsOfBorrowingsClassifiedAsFinancingActivities", sign = -1 },
              { concept = "RepaymentsOfNoncurrentBorrowings", sign = -1, judgement = true }]
[line.lease_principal_paid]
# The second is the IAS 17 name (taxonomies before 2019): the finance leases only, before IFRS 16 put
# every lease on the balance sheet (the adoption is an event of the basis register, basis.py).
candidates = [{ concept = "PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities", sign = -1 },
              { concept = "PaymentsOfFinanceLeaseLiabilitiesClassifiedAsFinancingActivities", sign = -1 }]
[line.interest_paid]
# Where it is classified is the concept the figure carries (Fact.concept).
candidates = [{ concept = "InterestPaidClassifiedAsOperatingActivities", sign = -1 },
              { concept = "InterestPaidClassifiedAsFinancingActivities", sign = -1 }]
[line.cff]
candidates = [{ concept = "CashFlowsFromUsedInFinancingActivities" }]
[line.fx_effect]
candidates = [{ concept = "EffectOfExchangeRateChangesOnCashAndCashEquivalents" }]
[line.net_change_cash]
# After the exchange-rate effect (net_change_cash_includes_fx above). The change before it is not a
# candidate: it would fail that identity every year.
candidates = [{ concept = "IncreaseDecreaseInCashAndCashEquivalents" }]
[line.cash_cf]
# IFRS closes the cash-flow statement on the same element as the balance sheet.
candidates = [{ concept = "CashAndCashEquivalents" }]
[line.cash_disposal_group]
# No IFRS element: cash of a disposal group is inside the assets held for sale.
candidates = []
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_chart_closure.py tests/test_mapping_ifrs.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `18 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-1`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-1"
file = "src/valor/data/mapping_ifrs.toml"
old = 'candidates = [{ concept = "PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities", sign = -1 },'
new = 'candidates = [{ concept = "PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities" },'
tests = ["tests/test_mapping_ifrs.py"]
note = "the lease principal paid is stored positive, so the FCF adds the rent instead of charging it"

[[mutation]]
task = "p5-1"
file = "src/valor/data/mapping_ifrs.toml"
old = '              { concept = "FinanceCosts", judgement = true }]'
new = '              { concept = "FinanceCosts" }]'
tests = ["tests/test_mapping_ifrs.py"]
note = "the total of finance costs stands for the interest on debt without the judgement mark"

[[mutation]]
task = "p5-1"
file = "src/valor/data/mapping_ifrs.toml"
old = 'ambiguous = ["DepreciationExpense"]'
new = 'ambiguous = []'
tests = ["tests/test_mapping_ifrs.py"]
note = "a depreciation that holds the right-of-use assets reads as no depreciation of PP&E at all"

[[mutation]]
task = "p5-1"
file = "src/valor/chart.py"
old = '    if unknown or len(names) != len(set(names)):'
new = '    if unknown:'
tests = ["tests/test_mapping_ifrs.py"]
note = "a line listed twice as note-only passes"

[[mutation]]
task = "p5-1"
file = "src/valor/chart.py"
old = '''    if standard not in MAPPING_FILES:
        raise ChartError('''
new = '''    if standard not in MAPPING_FILES:
        return load_us_gaap(chart)
        raise ChartError('''
tests = ["tests/test_mapping_ifrs.py"]
note = "an unknown standard falls back to the US GAAP table"


[[mutation]]
task = "p5-1"
file = "src/valor/data/mapping_ifrs.toml"
old = 'candidates = [{ concept = "Revenue" }, { concept = "RevenueFromContractsWithCustomers", judgement = true }]'
new = 'candidates = [{ concept = "Revenue" }, { concept = "RevenueFromContractsWithCustomers" }]'
tests = ["tests/test_mapping_ifrs.py"]
note = "the IFRS 15 revenue of a filer with other revenue stands for all of it without the judgement mark"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-1
```

Esperado: 6 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 6, by error 0, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/chart.py src/valor/data/mapping_ifrs.toml tests/test_chart_closure.py tests/test_mapping_ifrs.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(chart): the IFRS mapping on the same chart, with its note-only lines" -m "$TRAILERS"
```

### Task 2: El normalizador lee informes ESEF: `note_only`, otra moneda y el efecto del tipo de cambio IFRS

Un informe ESEF es un informe anual como un 10-K, pero no tiene formulario de la SEC. `periods.is_annual_form` y `build_year_labels` solo conocen `10-K`, `20-F`… Esta tarea añade la forma `ESEF` y dos motivos nuevos para una línea sin valor: `note_only` (un año ESEF que no etiqueta una línea que el informe da solo en una nota) y `other_currency:<unidades>` (el emisor la etiqueta, pero en otra moneda: un cambio de moneda de presentación, como el de Diageo a dólares). Hasta hoy ambos casos salían `not_tagged`, y algunas métricas leen `not_tagged` como cero («tratada como 0»).

Decisiones fuera de la spec:

1. **`note_only` solo para las líneas de la lista y solo si el llamador la pasa** (`normalise(..., note_only=...)`): el pipeline ESEF la pasa, el de la SEC no. Una línea de la lista que el informe sí etiqueta es una cifra.
2. **Solo un año con informe propio** es `note_only` u `other_currency`: un año que solo aparece como comparativo de un informe posterior es `no_filing_for_year`, aunque el comparativo esté en otra moneda (una prueba lo fija y dos mutaciones lo vigilan).
3. **`other_currency` antes que `note_only`**: si el emisor etiquetó la línea, aunque sea en otra moneda, no es un hueco de notas. El detalle dice la moneda de presentación (`reporting_currency`). Nunca se convierte.
4. **Vale también para la SEC**: un emisor de EE. UU. que cambie de moneda de presentación deja de ver «no etiquetada» donde sí lo estaba (las pruebas doradas de Apple, Coca-Cola, Walmart y Micron siguen iguales: se comprobó).
5. **`EffectOfExchangeRate…` de `ifrs-full` sin mapear se nombra** en la línea `fx_effect` como ya se hacía con `us-gaap`.

**Files:**
- Create: `tests/test_normalise_ifrs.py`
- Modify: `src/valor/model.py`, `src/valor/normalise.py`, `src/valor/periods.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `normalise.normalise`, `_figure`, `_matches`, `CURRENCY_UNIT` (`interim.py`); `load_ifrs`, `note_only_lines` (Task 1).
- Produces: `periods.ESEF_FORM = "ESEF"`, `ANNUAL_REPORT_FORMS`; `model.NOTE_ONLY`, `model.OTHER_CURRENCY`; el parámetro `note_only` de `normalise`; `normalise._other_units`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (8 funciones de prueba nuevas)

Fichero `tests/test_normalise_ifrs.py`:

````python
"""Normalising IFRS facts: ESEF reports are annual reports, a line the report gives only in a note is
`note_only` (never a zero), and a year presented in another currency says so."""

from datetime import date
from decimal import Decimal

from valor.chart import load_ifrs, note_only_lines
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, NOTE_ONLY, Flag, Source, Status
from valor.normalise import normalise
from valor.periods import ESEF_FORM, build_year_labels, is_annual_form
from valor.sec.facts import RawFact

CHART, MAPPING = load_ifrs()
NOTE_ONLY_LINES = note_only_lines(MAPPING, CHART)


def fact(concept, value, end, *, start=None, unit="EUR", report="R2025", fy=2025, filed=None):
    """One fact of an ESEF report: ``report`` is its filing id, ranked by its fiscal end."""
    return RawFact(concept=f"ifrs-full:{concept}", unit=unit, start=start, end=end,
                   value=Decimal(value), accession=report, form=ESEF_FORM,
                   filed=filed or date(fy, 12, 31), fy=fy, fp="FY")


Y25, Y24 = (date(2025, 1, 1), date(2025, 12, 31)), (date(2024, 1, 1), date(2024, 12, 31))


def flow(concept, value, period, **kw):
    return fact(concept, value, period[1], start=period[0], **kw)


def two_reports():
    """The 2025 report (with 2024 as comparative) and the 2024 report."""
    return [
        flow("Revenue", "1000", Y25), flow("Revenue", "900", Y24),
        flow("ProfitLossFromOperatingActivities", "120", Y25),
        fact("Assets", "5000", Y25[1]), fact("Assets", "4800", Y24[1]),
        flow("DepreciationRightofuseAssets", "30", Y25),
        flow("Revenue", "880", Y24, report="R2024", fy=2024),
        fact("Assets", "4800", Y24[1], report="R2024", fy=2024),
    ]


def by_line(result, year):
    return {f.line_item: f for f in result.facts if f.fiscal_year == year}


def test_an_esef_report_is_an_annual_report_and_labels_its_own_year():
    assert is_annual_form(ESEF_FORM) and not is_annual_form("ESEF-1")
    labels = build_year_labels(two_reports())
    assert labels.own == {date(2025, 12, 31): 2025, date(2024, 12, 31): 2024}


def test_ifrs_facts_normalise_onto_the_chart_with_the_esef_source():
    result = normalise("lei:X", two_reports(), CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y25 = by_line(result, 2025)
    assert result.currency == "EUR"
    assert (y25["revenue"].value, y25["revenue"].concept) == (Decimal("1000"), "ifrs-full:Revenue")
    assert y25["revenue"].source == Source.ESEF_XBRL and y25["revenue"].document == "R2025"
    assert y25["ebit"].value == Decimal("120") and y25["total_assets"].status == Status.OFFICIAL


def test_a_comparative_the_later_report_changed_is_restated_with_both_reports():
    result = normalise("lei:X", two_reports(), CHART, MAPPING, years=2, source=Source.ESEF_XBRL)
    revenue = by_line(result, 2024)["revenue"]
    assert revenue.value == Decimal("900") and Flag.RESTATED in revenue.flags
    assert (revenue.detail["original_document"], revenue.detail["restated_in"]) == ("R2024", "R2025")


def test_a_note_only_line_the_report_does_not_tag_is_note_only_never_not_tagged():
    result = normalise("lei:X", two_reports(), CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y25 = by_line(result, 2025)
    assert (y25["lease_interest"].status, y25["lease_interest"].reason) == (Status.MISSING, NOTE_ONLY)
    assert y25["dep_rou"].value == Decimal("30")  # a note-only line the report does tag is a figure
    assert y25["cash"].reason == NOT_TAGGED  # a face line stays "not tagged"


def test_without_the_note_only_list_an_untagged_line_is_not_tagged():
    """A 20-F at the SEC tags its notes in detail: the list is passed only for ESEF reports."""
    result = normalise("lei:X", two_reports(), CHART, MAPPING, years=2, source=Source.SEC_XBRL)
    assert by_line(result, 2025)["lease_interest"].reason == NOT_TAGGED


def test_a_year_presented_in_another_currency_says_so_instead_of_not_tagged():
    raw = [flow("Revenue", "1000", Y25, unit="USD"), fact("Assets", "5000", Y25[1], unit="USD"),
           flow("ProfitLossFromOperatingActivities", "100", Y25, unit="USD"),
           flow("Revenue", "800", Y24, unit="GBP", report="R2024", fy=2024),
           fact("Assets", "4000", Y24[1], unit="GBP", report="R2024", fy=2024),
           flow("BasicEarningsLossPerShare", "0.5", Y24, unit="GBP/shares", report="R2024", fy=2024)]
    result = normalise("lei:X", raw, CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y24 = by_line(result, 2024)
    assert result.currency == "USD"
    assert y24["revenue"].reason == "other_currency:GBP" and y24["revenue"].value is None
    assert y24["revenue"].detail == {"reporting_currency": "USD"}
    assert y24["eps_basic"].reason == "other_currency:GBP/shares"
    assert y24["cash"].reason == NOT_TAGGED  # not tagged in any currency


def test_an_unmapped_ifrs_exchange_rate_effect_is_named_on_the_missing_fx_line():
    raw = [*two_reports(), flow("EffectOfExchangeRateChangesOnCashAndCashEquivalentsHeldAbroad", "5", Y25)]
    result = normalise("lei:X", raw, CHART, MAPPING, years=2, source=Source.ESEF_XBRL)
    fx = by_line(result, 2025)["fx_effect"]
    assert fx.detail["unmapped_fx_concepts"] == [
        "ifrs-full:EffectOfExchangeRateChangesOnCashAndCashEquivalentsHeldAbroad"]


def test_a_year_without_its_own_report_is_no_filing_for_year_never_note_only_or_another_currency():
    """A line without a report is not a line of the notes: the year before the first report says it
    has none, even when a later report gives it as a comparative in another currency."""
    y23 = (date(2023, 1, 1), date(2023, 12, 31))
    raw = [*two_reports(), flow("Revenue", "700", y23, unit="GBP", report="R2024", fy=2024)]
    result = normalise("lei:X", raw, CHART, MAPPING, years=3, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y23_lines = by_line(result, 2023)
    assert y23_lines["lease_interest"].reason == NO_FILING_FOR_YEAR
    assert y23_lines["revenue"].reason == NO_FILING_FOR_YEAR and y23_lines["revenue"].value is None
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_normalise_ifrs.py
```

Esperado: `1 error`; el primer error: `ImportError: cannot import name 'NOTE_ONLY' from 'valor.model' (<árbol>/src/valor/model.py)`.

- [ ] **Step 3: Implementar**

En `src/valor/model.py`, sustituye:

````python
INSUFFICIENT_HISTORY = "insufficient_history"
````

por:

````python
INSUFFICIENT_HISTORY = "insufficient_history"
# An ESEF year whose report gives the line only in a note (block-tagged text, no figure): the line is
# in the report, so it is not "not tagged", which a metric may read as zero (Plan 5).
NOTE_ONLY = "note_only"
# The filer tags the line for the year, but in a currency other than the reporting one (a change of
# presentation currency): ``other_currency:<units>``, never "not tagged" (Plan 5).
OTHER_CURRENCY = "other_currency"
````

En `src/valor/normalise.py`, sustituye:

````python
    NOT_TAGGED,
````

por:

````python
    NOT_TAGGED,
    NOTE_ONLY,
    OTHER_CURRENCY,
````

En `src/valor/normalise.py`, sustituye:

````python
) -> NormaliseResult:
````

por:

````python
    note_only: frozenset[str] = frozenset(),
) -> NormaliseResult:
    """``note_only``: the lines a report gives only in its notes (ESEF: block-tagged text); an own year
    that does not tag one of them is missing with the reason ``note_only``, not ``not_tagged``."""
````

En `src/valor/normalise.py`, sustituye:

````python
                cover_jump, cover_check, instant_gates, balance_ends,
````

por:

````python
                cover_jump, cover_check, instant_gates, balance_ends, note_only,
````

En `src/valor/normalise.py`, sustituye:

````python
        if (prefix == "us-gaap" and local.startswith("EffectOfExchangeRate")) or (
````

por:

````python
        if (prefix in ("us-gaap", "ifrs-full") and local.startswith("EffectOfExchangeRate")) or (
````

En `src/valor/normalise.py`, sustituye:

````python

def _observations(index: dict[tuple[str, date], list[RawFact]], cand: Candidate, end: date,
````

por:

````python

def _other_units(index: dict[tuple[str, date], list[RawFact]], candidates: list[Candidate],
                 end: date, line: ChartLine, unit: str) -> list[str]:
    """The other currencies (or per-share units) a candidate of a money line is tagged in for the
    period, with the right kind of period: what makes an untagged-looking line a currency change."""
    if line.unit == "shares":
        return []
    found = {f.unit for c in candidates for f in index.get((c.concept, end), [])
             if f.unit != unit and _matches(f, line, f.unit)
             and (CURRENCY_UNIT.match(f.unit) or f.unit.endswith("/shares"))}
    return sorted(found)


def _observations(index: dict[tuple[str, date], list[RawFact]], cand: Candidate, end: date,
````

En `src/valor/normalise.py`, sustituye:

````python
    instant_gates: frozenset[str] = frozenset(), balance_ends: frozenset[date] = frozenset(),
````

por:

````python
    instant_gates: frozenset[str] = frozenset(), balance_ends: frozenset[date] = frozenset(),
    note_only: frozenset[str] = frozenset(),
````

En `src/valor/normalise.py`, sustituye:

````python
            return Fact(**base, status=Status.MISSING, reason=gap[0], detail=gap[1])
````

por:

````python
            return Fact(**base, status=Status.MISSING, reason=gap[0], detail=gap[1])
        others = _other_units(index, candidates, end, line, unit) if own else []
        if others:  # tagged, in another currency: a change of presentation currency, never a zero
            return Fact(**base, status=Status.MISSING,
                        reason=f"{OTHER_CURRENCY}:{','.join(others)}",
                        detail={"reporting_currency": currency})
        if own and line.id in note_only:
            return Fact(**base, status=Status.MISSING, reason=NOTE_ONLY,
                        detail={"shadowed": left_out} if left_out else {})
````

En `src/valor/periods.py`, sustituye:

````python


def is_annual_form(form: str) -> bool:
    return form.removesuffix("/A") in ANNUAL_FORMS
````

por:

````python
# The form of a fact read from an ESEF/UKSEF annual financial report (filings.xbrl.org): it has no SEC
# form, and it is an annual report like a 10-K.
ESEF_FORM = "ESEF"
ANNUAL_REPORT_FORMS = (*ANNUAL_FORMS, ESEF_FORM)


def is_annual_form(form: str) -> bool:
    return form.removesuffix("/A") in ANNUAL_REPORT_FORMS
````

En `src/valor/periods.py`, sustituye:

````python
        if f.form in ANNUAL_FORMS and f.fy is not None:  # originals only, not amendments
````

por:

````python
        if f.form in ANNUAL_REPORT_FORMS and f.fy is not None:  # originals only, not amendments
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_normalise_ifrs.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `8 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-2`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-2"
file = "src/valor/normalise.py"
old = '        if own and line.id in note_only:'
new = '        if False and line.id in note_only:'
tests = ["tests/test_normalise_ifrs.py"]
note = "an ESEF line given only in a note reads as not tagged, which the metrics may take as zero"

[[mutation]]
task = "p5-2"
file = "src/valor/normalise.py"
old = '        others = _other_units(index, candidates, end, line, unit) if own else []'
new = '        others = []'
tests = ["tests/test_normalise_ifrs.py"]
note = "a year presented in another currency reads as not tagged"

[[mutation]]
task = "p5-2"
file = "src/valor/normalise.py"
old = '             and (CURRENCY_UNIT.match(f.unit) or f.unit.endswith("/shares"))}'
new = '             and CURRENCY_UNIT.match(f.unit)}'
tests = ["tests/test_normalise_ifrs.py"]
note = "an EPS presented in another currency reads as not tagged"

[[mutation]]
task = "p5-2"
file = "src/valor/periods.py"
old = 'ANNUAL_REPORT_FORMS = (*ANNUAL_FORMS, ESEF_FORM)'
new = 'ANNUAL_REPORT_FORMS = ANNUAL_FORMS'
tests = ["tests/test_normalise_ifrs.py"]
note = "an ESEF report is not an annual report: no year at all"

[[mutation]]
task = "p5-2"
file = "src/valor/normalise.py"
old = '        if (prefix in ("us-gaap", "ifrs-full") and local.startswith("EffectOfExchangeRate")) or ('
new = '        if (prefix == "us-gaap" and local.startswith("EffectOfExchangeRate")) or ('
tests = ["tests/test_normalise_ifrs.py"]
note = "an IFRS exchange-rate effect nobody maps leaves the FX line silently empty"

[[mutation]]
task = "p5-2"
file = "src/valor/normalise.py"
old = "        if own and line.id in note_only:"
new = "        if line.id in note_only:"
tests = ["tests/test_normalise_ifrs.py"]
note = "a year before the first report says its note-only lines are in its notes"

[[mutation]]
task = "p5-2"
file = "src/valor/normalise.py"
old = "        others = _other_units(index, candidates, end, line, unit) if own else []"
new = "        others = _other_units(index, candidates, end, line, unit)"
tests = ["tests/test_normalise_ifrs.py"]
note = "a year without its own report takes a later comparative's currency as its own"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-2
```

Esperado: 7 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 6, by error 1, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/model.py src/valor/normalise.py src/valor/periods.py tests/test_normalise_ifrs.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(normalise): ESEF reports, note-only lines and a year in another currency" -m "$TRAILERS"
```

### Task 3: El lector de xBRL-JSON: un informe ESEF como hechos de un informe anual

filings.xbrl.org publica cada informe en xBRL-JSON (OIM): `documentInfo` con sus espacios de nombres y `facts` con `value`, `decimals` y `dimensions` (`concept`, `entity`, `period` con fin exclusivo, `unit`). La decisión 0002 midió la forma real y dejó cinco encargos a este plan: fin de periodo leído de los hechos (no del `period_end` de la API), comparar como `Decimal`, un valor nulo es un hueco, tolerar gemelos, no asumir la moneda. Esta tarea es el lector puro (`valor.esef.report.read_report`), probado con extractos hechos a mano que siguen el formato publicado (`tests/esef_support.py`), sin ningún dato de una empresa real.

Decisiones fuera de la spec:

1. **Solo hechos numéricos sin dimensión de la entidad del informe** (la que más hechos tiene por LEI): los estados primarios. Los dimensionales se cuentan, nunca son una línea.
2. **Los prefijos se leen por su espacio de nombres**: la taxonomía IFRS es `ifrs-full` la llame como la llame el documento; una extensión que liga un prefijo estándar (`dei`) a su propio espacio de nombres no se lee como estándar (se anota en `unreadable`).
3. **El fin del ejercicio** es el último fin entre periodos de 300 a 400 días de cualquier hecho numérico (también dimensional: un informe solo de la matriz lo tiene así), y su etiqueta el año de ese fin, menos uno si cae en enero, febrero o marzo (decisión 0002). Un periodo acumulado de varios años no es anual y no mueve el fin. Sin un periodo así, `no_annual_period`.
4. **Repetidos iguales se funden** (como `Decimal`: «1.20» es «1.2»); **repetidos distintos se guardan los dos**, y el normalizador los ve como un conflicto de un mismo informe.
5. **Consolidado, solo matriz o sin etiquetar**: un informe que no etiqueta `ifrs-full:Assets` sin dimensión no es el consolidado; es `parent_only` si sus cifras llevan el miembro separado de `ConsolidatedAndSeparateFinancialStatementsAxis` (eje y miembro leídos por su espacio de nombres `ifrs-full`, con el prefijo que el informe les dé), `untagged` si no. Ninguno de los dos se usa (Task 4). **Es una heurística, con un límite declarado** (decisión 0010): un informe solo de la matriz que etiqueta un balance sin ese eje se lee como consolidado; la Task 21 comprueba en los tres informes reales que el elegido cada año es el del grupo.
6. **Un informe se ordena por su fin de ejercicio** (`RawFact.filed` = `fiscal_end`), no por el día en que se subió: las versiones en español de Inditex se añadieron todas el 2026-10-20 (decisión 0002) y no deben pasar por delante de los comparativos de informes posteriores. El día real va en el documento (Task 11).

**Files:**
- Create: `src/valor/esef/__init__.py`, `src/valor/esef/report.py`, `tests/esef_support.py`, `tests/test_esef_report.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `RawFact`, `STANDARD_PREFIXES`, `STANDARD_NAMESPACE_ROOTS` (`sec/facts.py`); `periods.ESEF_FORM` (Task 2).
- Produces: `valor/esef/__init__.py`; `esef.report.read_report(body, *, filing_id) -> EsefReport`, `EsefReport(filing_id, lei, fiscal_end, fiscal_year, kind, facts, null_facts, conflicting, dimensional, unreadable, prefixes)`, `ReportError(code, message)`, `fiscal_year_label(end)`, `CONSOLIDATED`, `PARENT_ONLY`, `UNTAGGED`; `tests/esef_support.py` (`LEI`, `NAMESPACES`, `fact`, `period`, `year`, `xbrl_json`, `statements`).

- [ ] **Step 1: Escribir las pruebas, que fallan** (14 funciones de prueba nuevas)

Fichero `tests/esef_support.py`:

````python
"""Hand-made ESEF data in the published formats, for the offline tests of Plan 5.

``xbrl_json`` writes an xBRL-JSON report (OIM, the form filings.xbrl.org serves at ``json_url``):
``documentInfo`` with its namespaces and ``facts`` keyed by id, each with ``value``, ``decimals`` and
``dimensions`` (``concept``, ``entity``, ``period`` with an exclusive end, ``unit``). Nothing here comes
from a real filing: the company is invented, with a valid LEI of its own.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

LEI = "529900EJEMPLOIND0044"  # an invented LEI with a valid check (ISO 17442)
IFRS_NS = "https://xbrl.ifrs.org/taxonomy/2022-03-24/ifrs-full"
NAMESPACES = {
    "ifrs-full": IFRS_NS,
    "iso4217": "http://www.xbrl.org/2003/iso4217",
    "xbrli": "http://www.xbrl.org/2003/instance",
    "lei": "http://standards.iso.org/iso/17442",
    "ejm": "http://www.ejemplo-industrial.example/xbrl/2025-12-31",
}


def _end(day: date) -> str:
    return f"{(day + timedelta(days=1)).isoformat()}T00:00:00"


def period(start: date | None, end: date) -> str:
    """The OIM period of an inclusive last day: ``start/end`` or an instant, the end exclusive."""
    return _end(end) if start is None else f"{start.isoformat()}T00:00:00/{_end(end)}"


def fact(concept: str, value, end: date, *, start: date | None = None, unit: str | None = "iso4217:EUR",
         decimals: int | None = -6, lei: str = LEI, **dims) -> dict:
    dimensions = {"concept": concept, "entity": f"lei:{lei}", "period": period(start, end)}
    if unit is not None:
        dimensions["unit"] = unit
    dimensions.update(dims)
    out = {"value": None if value is None else str(value), "dimensions": dimensions}
    if decimals is not None:
        out["decimals"] = decimals
    return out


def year(y: int, month: int = 12, day: int = 31) -> tuple[date, date]:
    """(start, end) of a fiscal year ending on ``y``-``month``-``day``."""
    end = date(y, month, day)
    return date(y - 1, month, day) + timedelta(days=1), end


def xbrl_json(facts: list[dict], namespaces: dict[str, str] | None = None) -> bytes:
    return json.dumps({
        "documentInfo": {"documentType": "https://xbrl.org/2021/xbrl-json",
                         "namespaces": namespaces or NAMESPACES},
        "facts": {f"f-{i}": f for i, f in enumerate(facts, start=1)}}).encode()


def statements(fy: int, *, revenue: int, assets: int, month: int = 12, day: int = 31,
               comparative: dict | None = None, extra: list[dict] | None = None) -> list[dict]:
    """A small consolidated report for fiscal year ``fy`` (millions), with one comparative year: the
    face lines an ESEF report always tags, and the balance identity holding."""
    out: list[dict] = []
    for y, figures in ((fy, {"revenue": revenue, "assets": assets}), (fy - 1, comparative)):
        if figures is None:
            continue
        start, end = year(y, month, day)
        rev, total = figures["revenue"] * 10**6, figures["assets"] * 10**6
        out += [
            fact("ifrs-full:Revenue", rev, end, start=start),
            fact("ifrs-full:ProfitLossFromOperatingActivities", rev // 10, end, start=start),
            fact("ifrs-full:ProfitLoss", rev // 20, end, start=start),
            fact("ifrs-full:ProfitLossAttributableToOwnersOfParent", rev // 20, end, start=start),
            fact("ifrs-full:CashFlowsFromUsedInOperatingActivities", rev // 8, end, start=start),
            fact("ifrs-full:Assets", total, end),
            fact("ifrs-full:EquityAndLiabilities", total, end),
            fact("ifrs-full:Equity", total // 2, end),
            fact("ifrs-full:EquityAttributableToOwnersOfParent", total // 2, end),
            fact("ifrs-full:Liabilities", total - total // 2, end),
            fact("ifrs-full:CashAndCashEquivalents", total // 10, end),
        ]
    return out + (extra or [])
````

Fichero `tests/test_esef_report.py`:

````python
"""Reading an xBRL-JSON report: plain numeric facts of the reporting entity, inclusive period ends,
nulls left out, repeats collapsed or kept as a conflict, the true fiscal end and its label, and the
parent-only or untagged report told apart from the consolidated one."""

from datetime import date
from decimal import Decimal

import pytest
from esef_support import LEI, NAMESPACES, fact, statements, xbrl_json, year

from valor.esef.report import (
    CONSOLIDATED,
    PARENT_ONLY,
    UNTAGGED,
    ReportError,
    fiscal_year_label,
    read_report,
)
from valor.periods import ESEF_FORM


def test_the_plain_numeric_facts_become_raw_facts_of_one_annual_report():
    body = xbrl_json(statements(2025, revenue=1000, assets=5000, comparative={"revenue": 900,
                                                                             "assets": 4800}))
    report = read_report(body, filing_id="529900EJEMPLOIND0044-2025-12-31-ESEF-ES-0")
    assert (report.lei, report.kind, report.fiscal_end, report.fiscal_year) == (
        LEI, CONSOLIDATED, date(2025, 12, 31), 2025)
    revenue = {f.end: f for f in report.facts if f.concept == "ifrs-full:Revenue"}
    latest = revenue[date(2025, 12, 31)]
    assert (latest.start, latest.value, latest.unit) == (date(2025, 1, 1), Decimal("1000000000"), "EUR")
    assert (latest.form, latest.fy, latest.accession) == (ESEF_FORM, 2025, report.filing_id)
    assert {f.filed for f in report.facts} == {date(2025, 12, 31)}  # ranked by the report's year end
    assert revenue[date(2024, 12, 31)].value == Decimal("900000000")


def test_an_instant_and_a_year_ending_in_january_are_read_with_inclusive_ends():
    start, end = year(2025, 1, 31)
    body = xbrl_json([fact("ifrs-full:Revenue", 39864, end, start=start),
                      fact("ifrs-full:Assets", 5, end)])
    report = read_report(body, filing_id="x")
    assert report.fiscal_end == date(2025, 1, 31) and report.fiscal_year == 2024
    assets = next(f for f in report.facts if f.concept == "ifrs-full:Assets")
    assert (assets.start, assets.end) == (None, date(2025, 1, 31))
    assert '"2025-02-01T00:00:00"' in body.decode()  # the file itself holds the exclusive end


@pytest.mark.parametrize(("end", "label"), [(date(2025, 1, 31), 2024), (date(2025, 3, 31), 2024),
                                            (date(2025, 4, 30), 2025), (date(2025, 6, 30), 2025),
                                            (date(2025, 8, 31), 2025), (date(2025, 12, 31), 2025)])
def test_the_fiscal_year_label_is_the_year_of_the_end_minus_one_in_its_first_quarter(end, label):
    assert fiscal_year_label(end) == label


def test_the_fiscal_end_ignores_short_contexts_ending_later_than_the_year():
    start, end = year(2025)
    dividend_day = date(2026, 2, 12)  # Unilever: a one-day context on the date the API calls the end
    body = xbrl_json([fact("ifrs-full:Revenue", 1, end, start=start), fact("ifrs-full:Assets", 1, end),
                      fact("ifrs-full:DividendsPaid", 1, dividend_day, start=dividend_day)])
    assert read_report(body, filing_id="x").fiscal_end == end


def test_the_fiscal_end_ignores_periods_of_several_years():
    """A three-year vesting period of a share plan (a dimensional fact) is not the report's year."""
    start, end = year(2025)
    body = xbrl_json([fact("ifrs-full:Revenue", 1, end, start=start), fact("ifrs-full:Assets", 1, end),
                      fact("ifrs-full:NumberOfInstrumentsGranted", 5, date(2027, 12, 31),
                           start=date(2025, 1, 1), unit="xbrli:shares",
                           **{"ifrs-full:ClassesOfSharebasedPaymentArrangementsAxis": "ejm:PlanMember"})])
    report = read_report(body, filing_id="x")
    assert (report.fiscal_end, report.fiscal_year) == (end, 2025)


def test_a_report_with_no_annual_period_is_refused():
    body = xbrl_json([fact("ifrs-full:Assets", 1, date(2025, 12, 31))])
    with pytest.raises(ReportError, match="not an annual report") as caught:
        read_report(body, filing_id="x")
    assert caught.value.code == "no_annual_period"


def test_nulls_are_counted_never_read_and_text_facts_are_left_out():
    start, end = year(2025)
    body = xbrl_json([fact("ifrs-full:Revenue", 10, end, start=start), fact("ifrs-full:Assets", 1, end),
                      fact("ifrs-full:CostOfSales", None, end, start=start),
                      fact("ifrs-full:DescriptionOfAccountingPolicyForLeasesExplanatory", "<p>text</p>",
                           end, start=start, unit=None, decimals=None)])
    report = read_report(body, filing_id="x")
    assert report.null_facts == 1
    assert {f.concept for f in report.facts} == {"ifrs-full:Revenue", "ifrs-full:Assets"}


def test_repeated_facts_collapse_as_decimals_and_two_values_are_both_kept():
    start, end = year(2025)
    body = xbrl_json([fact("ifrs-full:Revenue", "1.20", end, start=start),
                      fact("ifrs-full:Revenue", "1.2", end, start=start),
                      fact("ifrs-full:Assets", "7", end), fact("ifrs-full:Assets", "8", end)])
    report = read_report(body, filing_id="x")
    assert [f.value for f in report.facts if f.concept == "ifrs-full:Revenue"] == [Decimal("1.2")]
    assert sorted(f.value for f in report.facts if f.concept == "ifrs-full:Assets") == [7, 8]
    assert report.conflicting == 1


def test_dimensional_facts_and_other_entities_are_never_lines():
    start, end = year(2025)
    body = xbrl_json([fact("ifrs-full:Revenue", 10, end, start=start), fact("ifrs-full:Assets", 1, end),
                      fact("ifrs-full:Revenue", 4, end, start=start,
                           **{"ifrs-full:SegmentsAxis": "ejm:RetailMember"}),
                      fact("ifrs-full:Revenue", 99, end, start=start, lei="529900OTRAENTIDAD094")])
    report = read_report(body, filing_id="x")
    assert [f.value for f in report.facts if f.concept == "ifrs-full:Revenue"] == [Decimal("10")]
    assert report.dimensional == 1


def test_units_and_prefixes_are_read_by_namespace_not_by_name():
    start, end = year(2025)
    namespaces = {**NAMESPACES, "ifrs": NAMESPACES["ifrs-full"], "cur": NAMESPACES["iso4217"]}
    del namespaces["ifrs-full"]
    body = xbrl_json([fact("ifrs:Revenue", 10, end, start=start, unit="cur:EUR"),
                      fact("ifrs:Assets", 1, end, unit="cur:EUR"),
                      fact("ifrs:BasicEarningsLossPerShare", "0.5", end, start=start,
                           unit="cur:EUR/xbrli:shares"),
                      fact("ejm:NetSales", 9, end, start=start, unit="cur:EUR")], namespaces)
    report = read_report(body, filing_id="x")
    assert {(f.concept, f.unit) for f in report.facts} == {
        ("ifrs-full:Revenue", "EUR"), ("ifrs-full:Assets", "EUR"),
        ("ifrs-full:BasicEarningsLossPerShare", "EUR/shares"), ("ejm:NetSales", "EUR")}
    assert report.prefixes == {"ejm": NAMESPACES["ejm"]}


def test_a_company_namespace_under_a_standard_prefix_is_never_read_as_standard():
    start, end = year(2025)
    namespaces = {**NAMESPACES, "dei": "http://www.ejemplo-industrial.example/dei"}
    body = xbrl_json([fact("ifrs-full:Revenue", 10, end, start=start), fact("ifrs-full:Assets", 1, end),
                      fact("dei:Revenue", 99, end, start=start)], namespaces)
    report = read_report(body, filing_id="x")
    assert all(not f.concept.startswith("dei:") for f in report.facts)
    assert report.unreadable and report.unreadable[0].startswith("dei:Revenue")


def test_a_report_without_a_tagged_balance_sheet_is_parent_only_or_untagged():
    start, end = year(2025)
    separate = {"ifrs-full:ConsolidatedAndSeparateFinancialStatementsAxis": "ifrs-full:SeparateMember"}
    parent = xbrl_json([fact("ifrs-full:Revenue", 10, end, start=start, **separate),
                        fact("ifrs-full:Assets", 5, end, **separate),
                        fact("ifrs-full:DividendsPaid", 1, end, start=start)])
    assert read_report(parent, filing_id="x").kind == PARENT_ONLY
    bare = xbrl_json([fact("ifrs-full:Revenue", 10, end, start=start)])
    assert read_report(bare, filing_id="x").kind == UNTAGGED


@pytest.mark.parametrize("body", [b"not json", b"{}", b'{"documentInfo": {"namespaces": {}}, "facts": []}'])
def test_a_body_that_is_not_xbrl_json_is_a_report_error(body):
    with pytest.raises(ReportError) as caught:
        read_report(body, filing_id="x")
    assert caught.value.code in ("not_xbrl_json", "no_lei")


def test_the_separate_member_is_read_by_namespace_whatever_the_prefix():
    start, end = year(2025)
    namespaces = {**NAMESPACES, "ifrs": NAMESPACES["ifrs-full"]}
    del namespaces["ifrs-full"]
    separate = {"ifrs:ConsolidatedAndSeparateFinancialStatementsAxis": "ifrs:SeparateMember"}
    body = xbrl_json([fact("ifrs:Revenue", 10, end, start=start, **separate),
                      fact("ifrs:Assets", 5, end, **separate)], namespaces)
    assert read_report(body, filing_id="x").kind == PARENT_ONLY
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_report.py
```

Esperado: `1 error`; el primer error: `ModuleNotFoundError: No module named 'valor.esef'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/esef/__init__.py`:

````python
"""ESEF/UKSEF annual financial reports from filings.xbrl.org (Plan 5)."""
````

Fichero `src/valor/esef/report.py`:

````python
"""Read one ESEF/UKSEF report in xBRL-JSON (the OIM form filings.xbrl.org publishes) into raw facts.

No interpretation beyond what the format itself fixes:

* only numeric facts of the reporting entity, with no dimension beyond concept, entity, period, unit
  (and language): the primary statements. Dimensional facts are counted, never read as a line;
* a period is ``start/end`` or an instant with an EXCLUSIVE end (a year ending 31 January 2025 is
  written ``.../2025-02-01T00:00:00``): stored inclusive, as the SEC data is;
* a null value is missing, never the text "None"; the same fact repeated with the same value
  (presentation contexts) is one fact, compared as ``Decimal`` ("1.20" is "1.2"); repeated with
  another value, both are kept, so the normaliser sees a conflict;
* prefixes are read by namespace, never trusted by name: the IFRS taxonomy is ``ifrs-full`` whatever
  the document calls it, and an extension that binds a standard prefix to its own namespace is not
  read;
* the report's own fiscal year end is the latest end among durations of one year, 300 to 400 days
  (not the API ``period_end``, which for Unilever is a filing date; a vesting period of several years
  is not a year), and its label is that year, minus one when it ends in January, February or March
  (decision 0002: Inditex's year to 31-01-2025 is 2024);
* a report that tags no balance sheet (``ifrs-full:Assets`` as a plain instant) is not a
  consolidated report: ``parent_only`` when its figures carry the separate member of
  ``ConsolidatedAndSeparateFinancialStatementsAxis`` (axis and member read by namespace, as the
  concepts), ``untagged`` otherwise. Neither is used. This is a heuristic with a known hole: a
  parent-only report of a company with no consolidated statements may tag ``Assets`` with no
  dimension, and is then read as consolidated; only the entity (the LEI) and the axis say which, as
  the register gives no report type (decision 0010; Task 21 checks the reports chosen on real data).
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from valor.periods import ESEF_FORM
from valor.sec.facts import STANDARD_NAMESPACE_ROOTS, STANDARD_PREFIXES, RawFact

PLAIN_DIMENSIONS = frozenset({"concept", "entity", "period", "unit", "language"})
LEI_SCHEME = "http://standards.iso.org/iso/17442"
UNIT_NAMESPACES = ("http://www.xbrl.org/2003/iso4217", "http://www.xbrl.org/2003/instance")
ESMA_ROOT = "http://www.esma.europa.eu/taxonomy/"
SEPARATE_AXIS = "ifrs-full:ConsolidatedAndSeparateFinancialStatementsAxis"
SEPARATE_MEMBER = "ifrs-full:SeparateMember"
ANNUAL_FLOOR_DAYS = 300  # decision 0002: drops the 1-day dividend contexts Unilever ends on the API date
ANNUAL_CEIL_DAYS = 400  # a year of 52 or 53 weeks, or a long one after a change of year end; never more
CONSOLIDATED, PARENT_ONLY, UNTAGGED = "consolidated", "parent_only", "untagged"


class ReportError(ValueError):
    """The report cannot be read as an annual report; ``code`` says why (the vocabulary of the run)."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class EsefReport:
    filing_id: str  # the fxo_id of filings.xbrl.org, the document id of every figure
    lei: str
    fiscal_end: date
    fiscal_year: int
    kind: str  # consolidated | parent_only | untagged
    facts: list[RawFact]
    null_facts: int = 0  # facts with a null value: missing, not read
    conflicting: int = 0  # (concept, period, unit) keys reported with two values
    dimensional: int = 0  # numeric facts on a dimension: notes and breakdowns, never a line
    unreadable: list[str] = field(default_factory=list)  # "concept: why", never guessed
    prefixes: dict[str, str] = field(default_factory=dict)  # extension prefix -> namespace


def fiscal_year_label(end: date) -> int:
    """Decision 0002: the year of the period end, minus one when it ends in January to March."""
    return end.year - 1 if end.month <= 3 else end.year


def _day(text: str) -> date:
    return datetime.fromisoformat(text).date()


def _period(text: str) -> tuple[date | None, date]:
    """(start, inclusive end): the file's end is exclusive, one day after the last day."""
    if "/" in text:
        start, end = text.split("/")
        return _day(start), _day(end) - timedelta(days=1)
    return None, _day(text) - timedelta(days=1)


def _prefix_map(namespaces: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    """(document prefix -> engine prefix, extension prefix -> namespace). The IFRS taxonomy is
    ``ifrs-full`` and the ESMA one ``esef_cor`` whatever the document calls them; an extension keeps
    its prefix unless it is a standard one (then it maps to nothing and its facts are unreadable)."""
    names: dict[str, str] = {}
    extensions: dict[str, str] = {}
    for prefix, uri in namespaces.items():
        if uri.rstrip("/").endswith("/ifrs-full") and uri.startswith(
                ("http://xbrl.ifrs.org/taxonomy/", "https://xbrl.ifrs.org/taxonomy/")):
            names[prefix] = "ifrs-full"
        elif uri.startswith(ESMA_ROOT):
            names[prefix] = "esef_cor"
        elif uri.startswith(STANDARD_NAMESPACE_ROOTS) or uri in UNIT_NAMESPACES or uri == LEI_SCHEME:
            names[prefix] = prefix
        elif prefix in STANDARD_PREFIXES or prefix == "esef_cor":
            names[prefix] = ""  # a company namespace under a standard name: never read as standard
        else:
            names[prefix] = prefix
            extensions[prefix] = uri
    return names, extensions


def _concept(qname: str, names: dict[str, str]) -> str | None:
    prefix, _, local = qname.partition(":")
    engine = names.get(prefix)
    return f"{engine}:{local}" if engine and local else None


def _unit(text: str, namespaces: dict[str, str]) -> str:
    """``iso4217:EUR/xbrli:shares`` -> ``EUR/shares``; an unknown measure keeps its qname."""
    parts = []
    for measure in text.split("/"):
        prefix, _, local = measure.partition(":")
        parts.append(local if namespaces.get(prefix) in UNIT_NAMESPACES else measure)
    return "/".join(parts)


def _entity(text: str, namespaces: dict[str, str]) -> str | None:
    prefix, _, ident = text.partition(":")
    return ident if namespaces.get(prefix) == LEI_SCHEME and ident else None


def read_report(body: bytes, *, filing_id: str) -> EsefReport:
    """The plain numeric facts of the report's entity, as raw facts of one annual report. Every fact
    is ranked by the report's fiscal end (``filed``): a later year's report supersedes the
    comparatives of an earlier one, whatever day each was uploaded."""
    try:
        data = json.loads(body)
        namespaces = dict(data["documentInfo"]["namespaces"])
        items = list(data["facts"].values())
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ReportError("not_xbrl_json", f"{filing_id}: not an xBRL-JSON report ({exc})") from exc
    names, extensions = _prefix_map(namespaces)
    entities = Counter(e for item in items if isinstance(item, dict)
                       for e in [_entity(str(item.get("dimensions", {}).get("entity", "")), namespaces)]
                       if e)
    if not entities:
        raise ReportError("no_lei", f"{filing_id}: no fact is reported for an entity identified by LEI")
    lei = entities.most_common(1)[0][0]

    plain: dict[tuple[str, date | None, date, str], set[Decimal]] = {}
    nulls = dimensional = separate = 0
    unreadable: list[str] = []
    durations: list[date] = []  # the ends of the one-year periods of any numeric fact
    for item in items:
        dims = item.get("dimensions", {}) if isinstance(item, dict) else {}
        if "unit" not in dims or _entity(str(dims.get("entity", "")), namespaces) != lei:
            continue  # text facts and other entities
        qname = str(dims.get("concept", ""))
        try:
            start, end = _period(str(dims.get("period", "")))
            if start is not None and ANNUAL_FLOOR_DAYS <= (end - start).days + 1 <= ANNUAL_CEIL_DAYS:
                durations.append(end)
        except ValueError:
            pass  # said below, if it is a fact that would have been read
        if set(dims) - PLAIN_DIMENSIONS:
            dimensional += 1
            if any(_concept(axis, names) == SEPARATE_AXIS
                   and _concept(str(member), names) == SEPARATE_MEMBER for axis, member in dims.items()):
                separate += 1
            continue
        if item.get("value") is None:
            nulls += 1
            continue
        concept = _concept(qname, names)
        try:
            if concept is None:
                raise ValueError("its prefix binds a standard name to a company namespace")
            start, end = _period(str(dims["period"]))
            value = Decimal(str(item["value"]))
            if not value.is_finite():
                raise ValueError("not a finite number")
        except (ValueError, KeyError, InvalidOperation) as exc:
            unreadable.append(f"{qname}: {type(exc).__name__}: {exc}"[:200])
            continue
        plain.setdefault((concept, start, end, _unit(str(dims["unit"]), namespaces)), set()).add(value)

    if not durations:
        raise ReportError("no_annual_period", f"{filing_id}: no period of {ANNUAL_FLOOR_DAYS} to "
                                              f"{ANNUAL_CEIL_DAYS} days: not an annual report")
    fiscal_end = max(durations)
    label = fiscal_year_label(fiscal_end)
    has_balance = any(concept == "ifrs-full:Assets" and start is None
                      for concept, start, _, _ in plain)
    kind = CONSOLIDATED if has_balance else PARENT_ONLY if separate else UNTAGGED
    facts = [RawFact(concept=concept, unit=unit, start=start, end=end, value=value,
                     accession=filing_id, form=ESEF_FORM, filed=fiscal_end, fy=label, fp="FY")
             for (concept, start, end, unit), values in sorted(plain.items(), key=lambda kv: str(kv[0]))
             for value in sorted(values)]
    return EsefReport(filing_id=filing_id, lei=lei, fiscal_end=fiscal_end, fiscal_year=label, kind=kind,
                      facts=facts, null_facts=nulls,
                      conflicting=sum(1 for values in plain.values() if len(values) > 1),
                      dimensional=dimensional, unreadable=unreadable, prefixes=extensions)
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_report.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `21 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-3`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-3"
file = "src/valor/esef/report.py"
old = '        return _day(start), _day(end) - timedelta(days=1)'
new = '        return _day(start), _day(end)'
tests = ["tests/test_esef_report.py"]
note = "the exclusive end of a duration is taken as its last day: every flow ends a day late"

[[mutation]]
task = "p5-3"
file = "src/valor/esef/report.py"
old = '    return end.year - 1 if end.month <= 3 else end.year'
new = '    return end.year'
tests = ["tests/test_esef_report.py"]
note = "Inditex's year to 31 January 2025 is labelled 2025, not 2024"

[[mutation]]
task = "p5-3"
file = "src/valor/esef/report.py"
old = 'ANNUAL_FLOOR_DAYS = 300'
new = 'ANNUAL_FLOOR_DAYS = 1'
tests = ["tests/test_esef_report.py"]
note = "a one-day dividend context sets the fiscal year end (Unilever)"

[[mutation]]
task = "p5-3"
file = "src/valor/esef/report.py"
old = '''        if item.get("value") is None:
            nulls += 1
            continue
'''
new = ''
tests = ["tests/test_esef_report.py"]
note = "a null fact is read as the text None"

[[mutation]]
task = "p5-3"
file = "src/valor/esef/report.py"
old = '        if set(dims) - PLAIN_DIMENSIONS:'
new = '        if set(dims) - PLAIN_DIMENSIONS - {"ifrs-full:SegmentsAxis"}:'
tests = ["tests/test_esef_report.py"]
note = "a segment's revenue is read as the group's"

[[mutation]]
task = "p5-3"
file = "src/valor/esef/report.py"
old = '    kind = CONSOLIDATED if has_balance else PARENT_ONLY if separate else UNTAGGED'
new = '    kind = CONSOLIDATED'
tests = ["tests/test_esef_report.py"]
note = "a parent-only report is read as the group's"

[[mutation]]
task = "p5-3"
file = "src/valor/esef/report.py"
old = '''        elif prefix in STANDARD_PREFIXES or prefix == "esef_cor":
            names[prefix] = ""'''
new = '''        elif prefix in STANDARD_PREFIXES or prefix == "esef_cor":
            names[prefix] = prefix'''
tests = ["tests/test_esef_report.py"]
note = "a company namespace bound to a standard prefix is read as standard"

[[mutation]]
task = "p5-3"
file = "src/valor/esef/report.py"
old = '        parts.append(local if namespaces.get(prefix) in UNIT_NAMESPACES else measure)'
new = '        parts.append(local if prefix in ("iso4217", "xbrli") else measure)'
tests = ["tests/test_esef_report.py"]
note = "a unit is read by its prefix, not by its namespace"

[[mutation]]
task = "p5-3"
file = "src/valor/esef/report.py"
old = "            if start is not None and ANNUAL_FLOOR_DAYS <= (end - start).days + 1 <= ANNUAL_CEIL_DAYS:"
new = "            if start is not None and ANNUAL_FLOOR_DAYS <= (end - start).days + 1:"
tests = ["tests/test_esef_report.py"]
note = "a vesting period of three years moves the report's fiscal year two years on"

[[mutation]]
task = "p5-3"
file = "src/valor/esef/report.py"
old = "            if any(_concept(axis, names) == SEPARATE_AXIS"
new = "            if any(axis == SEPARATE_AXIS"
tests = ["tests/test_esef_report.py"]
note = "a parent-only report whose document calls the IFRS taxonomy by another prefix is not told apart"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-3
```

Esperado: 10 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 10, by error 0, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/esef/__init__.py src/valor/esef/report.py tests/esef_support.py tests/test_esef_report.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(esef): read an xBRL-JSON report into the raw facts of one annual report" -m "$TRAILERS"
```

### Task 4: filings.xbrl.org: entidades, informes y un informe por ejercicio

La API de filings.xbrl.org es JSON:API (decisión 0002): `/api/entities?filter=…` busca por nombre, `/api/entities/<LEI>/filings` lista los informes de un LEI con `fxo_id`, `period_end`, `date_added`, `published` (en dos tercios falta), `json_url`, `report_url`, `package_url` y `error_count`. Esta tarea es el cliente (con su caché: la lista se refresca a los siete días, un informe nunca caduca) y la regla de elección de un informe por ejercicio, más la validación de LEI e ISIN por sus dígitos de control.

Decisiones fuera de la spec:

1. **El ejercicio es el del informe** (`EsefReport.fiscal_end`), nunca el `period_end` de la API (el de Unilever es una fecha de presentación).
2. **Por ejercicio gana el mayor número de reenvío y después la subida más reciente** (decisión 0002); los demás son gemelos (otra lengua, otra jurisdicción) y se comparan con él cifra a cifra en `ifrs-full`, como `Decimal`; cada discrepancia se lista. Las extensiones nunca se comparan entre gemelos (las de Inditex en inglés y en español no comparten nombres).
3. **Fuera, con su motivo**: el informe de otra entidad (`other_entity:<LEI>`), el de la matriz sola y el sin etiquetar.
4. **Un LEI que el registro no conoce no tiene informes** (lista vacía, también ante un 404); el llamador lo dice como `source_unavailable:not_indexed` (spec). Un LEI mal escrito se rechaza antes de preguntar.
5. **Solo ficheros de filings.xbrl.org** (`absolute`): una ruta de otro servidor es `esef_foreign_url`.
6. **La búsqueda por nombre manda en minúsculas la palabra más larga** (con `%` y `_` escapados: un comodín tecleado es un carácter) y se queda con las entidades cuyo nombre lleva todas las palabras, en cualquier orden: un nombre es una petición y una entrada de caché.
7. **`error_count` del registro se guarda solo como información**: no interviene en la elección. El desempate por la subida más reciente se prueba con las fechas al revés del orden de la lista.

**Files:**
- Create: `src/valor/esef/client.py`, `src/valor/identifiers.py`, `tests/test_esef_client.py`
- Modify: `tests/esef_support.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `CachedFetcher`, `FetchError` (`http.py`); `EsefReport`, `CONSOLIDATED` (Task 3).
- Produces: `identifiers.is_lei`, `is_isin`; `esef.client.BASE`, `URL_FILINGS`, `URL_SEARCH`, `NOT_INDEXED`, `EsefClient(fetcher)` con `search(name) -> list[EsefEntity]` y `filings(lei) -> list[FilingRow]`, `FilingRow` (con `day`), `YearChoice`, `ClientError(code, message)`, `absolute(path)`, `standard_values(report)`, `choose_reports(read, lei) -> (dict[date, YearChoice], list[dict])`; en `tests/esef_support.py`: `filing_id`, `filing_item`, `page`, `entity_item`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (14 funciones de prueba nuevas)

En `tests/esef_support.py`, sustituye:

````python
    return out + (extra or [])
````

por:

````python
    return out + (extra or [])


def filing_id(fiscal_end: date, country: str = "ES", variant: int = 0, lei: str = LEI) -> str:
    return f"{lei}-{fiscal_end.isoformat()}-ESEF-{country}-{variant}"


def filing_item(fiscal_end: date, *, country: str = "ES", variant: int = 0, lei: str = LEI,
                api_period_end: date | None = None, date_added: str | None = None,
                published: str | None = None, package: bool = True) -> dict:
    """One filing of ``/api/entities/<LEI>/filings`` (JSON:API), with relative file paths."""
    fxo = filing_id(fiscal_end, country, variant, lei)
    folder = f"/{lei}/{fiscal_end.isoformat()}/ESEF/{country}/{variant}"
    attributes = {
        "fxo_id": fxo, "period_end": (api_period_end or fiscal_end).isoformat(), "country": country,
        "date_added": date_added or f"{fiscal_end.year + (fiscal_end.month > 9)}-04-0{variant + 1} 10:00:00",
        "json_url": f"{folder}/{fxo}.json", "report_url": f"{folder}/reports/ejm-{fiscal_end}.xhtml",
        "package_url": f"{folder}/ejm-{fiscal_end}.zip" if package else None,
        "error_count": 0, "warning_count": 1, "inconsistency_count": 0}
    if published:
        attributes["published"] = published
    return {"type": "filing", "id": str(abs(hash(fxo)) % 10**6), "attributes": attributes}


def page(items: list[dict], next_url: str | None = None) -> bytes:
    links = {"self": "x"} | ({"next": next_url} if next_url else {})
    return json.dumps({"data": items, "links": links, "meta": {"count": len(items)}}).encode()


def entity_item(lei: str, name: str) -> dict:
    return {"type": "entity", "id": "17", "attributes": {"identifier": lei, "name": name}}
````

Fichero `tests/test_esef_client.py`:

````python
"""filings.xbrl.org: entities by name, filings by LEI (every page, refreshed after a week), and one
consolidated report per fiscal year, its twins compared figure by figure."""

import json
from datetime import date
from decimal import Decimal

import pytest
from esef_support import LEI, entity_item, fact, filing_item, page, statements, xbrl_json, year

from valor.esef.client import (
    BASE,
    URL_FILINGS,
    ClientError,
    EsefClient,
    EsefEntity,
    absolute,
    choose_reports,
)
from valor.esef.report import read_report
from valor.http import CachedFetcher
from valor.identifiers import is_isin, is_lei

OTHER_LEI = "529900OTRAENTIDAD094"


@pytest.mark.parametrize("lei", ["549300TTCXZOGZM2EY83", "213800ZVIELEA55JMJ32", "529900EJEMPLOIND0044"])
def test_real_and_invented_leis_with_their_check_digits_are_valid(lei):
    assert is_lei(lei)


@pytest.mark.parametrize("text", ["549300TTCXZOGZM2EY84", "549300TTCXZOGZM2EY8", "549300ttcxzogzm2ey83",
                                  "ES0148396007", ""])
def test_a_mistyped_lei_is_refused(text):
    assert not is_lei(text)


@pytest.mark.parametrize(("isin", "ok"), [("ES0148396007", True), ("GB0002374006", True),
                                          ("US0378331005", True), ("ES0148396008", False),
                                          ("E50148396007", False), ("ES014839600", False)])
def test_an_isin_is_checked_by_its_luhn_digit(isin, ok):
    assert is_isin(isin) is ok


class Site:
    """A fake filings.xbrl.org: URL -> body, and the URLs asked for, in order."""

    def __init__(self, pages: dict[str, bytes]):
        self.pages, self.asked = pages, []

    def __call__(self, url, headers):
        self.asked.append(url)
        return (200, self.pages[url]) if url in self.pages else (404, b"")


def client(tmp_path, site, today=date(2026, 10, 31)):
    return EsefClient(CachedFetcher(tmp_path, transport=site, min_interval=0, today=lambda: today))


def test_the_filings_of_an_lei_are_read_from_every_page(tmp_path):
    first, second = URL_FILINGS.format(lei=LEI), BASE + "/api/entities/x/filings?page=2"
    site = Site({first: page([filing_item(date(2025, 12, 31))], "/api/entities/x/filings?page=2"),
                 second: page([filing_item(date(2024, 12, 31), published="2025-03-01")])})
    rows = client(tmp_path, site).filings(LEI)
    assert [r.filing_id[-20:] for r in rows] == ["2025-12-31-ESEF-ES-0", "2024-12-31-ESEF-ES-0"]
    assert rows[1].day == "2025-03-01" and rows[0].day == rows[0].date_added[:10]
    assert rows[0].json_url.startswith(f"/{LEI}/2025-12-31/") and site.asked == [first, second]


def test_the_list_is_asked_again_after_a_week_but_a_report_never(tmp_path):
    url = URL_FILINGS.format(lei=LEI)
    site = Site({url: page([filing_item(date(2025, 12, 31))]), BASE + "/r.json": b"{}"})
    client(tmp_path, site, today=date(2026, 10, 1)).filings(LEI)
    client(tmp_path, site, today=date(2026, 10, 7)).filings(LEI)
    assert site.asked.count(url) == 1
    client(tmp_path, site, today=date(2026, 10, 9)).filings(LEI)
    assert site.asked.count(url) == 2
    fetcher = CachedFetcher(tmp_path, transport=site, min_interval=0, today=lambda: date(2026, 10, 1))
    fetcher.get(BASE + "/r.json", max_age_days=None)
    CachedFetcher(tmp_path, transport=site, min_interval=0, today=lambda: date(2030, 1, 1)).get(
        BASE + "/r.json", max_age_days=None)
    assert site.asked.count(BASE + "/r.json") == 1


def test_an_entity_the_register_does_not_know_has_no_filings_and_a_bad_lei_is_refused(tmp_path):
    assert client(tmp_path, Site({})).filings(LEI) == []
    with pytest.raises(ClientError, match="not a valid LEI"):
        client(tmp_path, Site({})).filings("549300TTCXZOGZM2EY84")


def test_a_page_that_is_not_a_json_api_list_is_an_error_that_names_it(tmp_path):
    url = URL_FILINGS.format(lei=LEI)
    with pytest.raises(ClientError, match="not a JSON:API list") as caught:
        client(tmp_path, Site({url: b'{"errors": []}'})).filings(LEI)
    assert caught.value.code == "esef_unreadable"


def search_url(val: str) -> str:
    from urllib.parse import quote
    flt = json.dumps([{"name": "name", "op": "ilike", "val": val}], separators=(",", ":"))
    return BASE + f"/api/entities?filter={quote(flt)}&page%5Bsize%5D=20"


def test_entities_are_searched_by_every_word_of_the_name_in_any_order(tmp_path):
    """One request, by the longest word; every word must then be in the name, in any order."""
    site = Site({search_url("%industrial%"): page([entity_item(LEI, "EJEMPLO INDUSTRIAL SA"),
                                                   entity_item("not-a-lei", "BROKEN"),
                                                   entity_item(LEI, "EJEMPLO INDUSTRIAL SA"),
                                                   entity_item(OTHER_LEI, "OTRA INDUSTRIAL SA")])})
    expected = [EsefEntity(LEI, "EJEMPLO INDUSTRIAL SA")]
    assert client(tmp_path, site).search("Ejemplo  INDUSTRIAL") == expected
    assert client(tmp_path, site).search("industrial ejemplo") == expected
    assert client(tmp_path, site).search("  ") == []


def test_a_wildcard_typed_in_the_name_is_a_character_not_a_wildcard(tmp_path):
    site = Site({search_url("%100\\%\\_ejemplo%"): page([entity_item(LEI, "100%_EJEMPLO SA"),
                                                         entity_item(OTHER_LEI, "100X EJEMPLO SA")])})
    assert client(tmp_path, site).search("100%_ejemplo") == [EsefEntity(LEI, "100%_EJEMPLO SA")]


def test_only_files_of_the_register_are_fetched():
    assert absolute("/a/b.json") == BASE + "/a/b.json"
    assert absolute(BASE + "/a/b.json") == BASE + "/a/b.json"
    with pytest.raises(ClientError, match="not a file of filings.xbrl.org"):
        absolute("https://example.com/a.json")


def _read(item, facts):
    from valor.esef.client import _row
    row = _row(item)
    return row, read_report(xbrl_json(facts), filing_id=row.filing_id)


def test_one_report_per_fiscal_year_the_highest_variant_wins_and_twins_are_compared():
    end = date(2025, 12, 31)
    english = _read(filing_item(end, variant=0, date_added="2026-04-02 10:00:00"),
                    statements(2025, revenue=1000, assets=5000))
    spanish = _read(filing_item(end, variant=1, date_added="2026-04-01 10:00:00"),  # added earlier
                    statements(2025, revenue=1000, assets=5000))
    chosen, ignored = choose_reports([spanish, english], LEI)
    assert list(chosen) == [end] and ignored == []
    assert chosen[end].row.variant == 1 and chosen[end].twins == [english[0].filing_id]
    assert chosen[end].disagreements == []


def test_jurisdiction_twins_with_a_wrong_api_date_are_one_year_and_a_disagreement_is_listed():
    """Of two filings with the same re-submission number the latest upload wins (here GB, which its
    filing id would put first)."""
    end = date(2025, 12, 31)
    gb = _read(filing_item(end, country="GB", api_period_end=date(2026, 2, 12),
                           date_added="2026-03-02 10:00:00"), statements(2025, revenue=1000, assets=5000))
    start, _ = year(2025)
    nl = _read(filing_item(end, country="NL", api_period_end=date(2026, 2, 12),
                           date_added="2026-03-01 10:00:00"),
               [f for f in statements(2025, revenue=1000, assets=5000)
                if f["dimensions"]["concept"] != "ifrs-full:Revenue"]
               + [fact("ifrs-full:Revenue", 1001 * 10**6, end, start=start)])
    chosen, _ = choose_reports([gb, nl], LEI)
    [choice] = chosen.values()
    assert choice.row.country == "GB" and choice.twins == [nl[0].filing_id]
    assert len(choice.disagreements) == 1
    diff = choice.disagreements[0]
    assert (diff["concept"], diff["end"]) == ("ifrs-full:Revenue", "2025-12-31")
    assert diff["values"] == {gb[0].filing_id: ["1000000000"], nl[0].filing_id: ["1001000000"]}


def test_textual_differences_of_one_number_are_no_disagreement():
    end = date(2025, 12, 31)
    start, _ = year(2025)
    base = [f for f in statements(2025, revenue=1000, assets=5000)]
    a = _read(filing_item(end, variant=0), [*base, fact("ifrs-full:BasicEarningsLossPerShare", "1.20", end,
                                                       start=start, unit="iso4217:EUR/xbrli:shares")])
    b = _read(filing_item(end, variant=1), [*base, fact("ifrs-full:BasicEarningsLossPerShare", "1.2", end,
                                                       start=start, unit="iso4217:EUR/xbrli:shares")])
    chosen, _ = choose_reports([a, b], LEI)
    assert chosen[end].disagreements == []
    assert {f.value for f in b[1].facts if "Basic" in f.concept} == {Decimal("1.2")}


def test_parent_only_untagged_and_other_entity_reports_are_left_out_with_why():
    end = date(2025, 12, 31)
    start, _ = year(2025)
    separate = {"ifrs-full:ConsolidatedAndSeparateFinancialStatementsAxis": "ifrs-full:SeparateMember"}
    parent = _read(filing_item(end, variant=2), [fact("ifrs-full:Revenue", 5, end, start=start, **separate),
                                                 fact("ifrs-full:Assets", 5, end, **separate)])
    group = _read(filing_item(end, variant=0), statements(2025, revenue=1000, assets=5000))
    stranger = _read(filing_item(end, variant=3),
                     statements(2025, revenue=1, assets=1, extra=[]))
    stranger = (stranger[0], type(stranger[1])(**{**stranger[1].__dict__, "lei": "529900OTRAENTIDAD094"}))
    chosen, ignored = choose_reports([parent, group, stranger], LEI)
    assert chosen[end].row.variant == 0 and chosen[end].twins == []
    assert ignored == [{"filing": parent[0].filing_id, "why": "parent_only"},
                       {"filing": stranger[0].filing_id, "why": "other_entity:529900OTRAENTIDAD094"}]
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_client.py
```

Esperado: `1 error`; el primer error: `ModuleNotFoundError: No module named 'valor.esef.client'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/esef/client.py`:

````python
"""filings.xbrl.org: the companies it indexes, their filings and the choice of one report per year.

The API is JSON:API (decision 0002): ``/api/entities?filter=...`` finds an entity by name,
``/api/entities/<LEI>/filings`` lists its filings, each with ``fxo_id``, ``period_end``, ``date_added``,
``published`` (absent on most), ``json_url`` (the xBRL-JSON), ``report_url`` (the XHTML report),
``package_url`` (the report package) and ``error_count``. Everything goes through the cache: the
lists are refreshed after 7 days (a new filing must not be missed), a filing's files never go stale.

The register is best-effort and not complete: a year with no filing there is
``source_unavailable:not_indexed`` for the caller to say, never "the company does not report it".

One report per fiscal year. The API ``period_end`` is not the fiscal end (for Unilever it is a filing
date): the year is the report's own (``EsefReport.fiscal_end``). Of the consolidated reports of one
year, the highest re-submission number wins, then the latest upload (decision 0002; the register's
``error_count`` is kept on the row for information and plays no part in the choice); the others are
its twins (a language version, a second jurisdiction), compared with it figure by figure on the
standard taxonomy: they must agree, and a disagreement is listed so the figures it touches can be a
conflict. Extension concepts are never compared across twins (Inditex's English and Spanish versions
share none of their names).
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from typing import Any
from urllib.parse import quote

from valor.esef.report import CONSOLIDATED, EsefReport
from valor.http import CachedFetcher, FetchError
from valor.identifiers import is_lei

BASE = "https://filings.xbrl.org"
URL_FILINGS = BASE + "/api/entities/{lei}/filings?sort=-period_end&page%5Bsize%5D=100"
URL_SEARCH = BASE + "/api/entities?filter={filter}&page%5Bsize%5D=20"
MAX_PAGES = 20
NOT_INDEXED = "source_unavailable:not_indexed"


@dataclass(frozen=True)
class EsefEntity:
    lei: str
    name: str


@dataclass(frozen=True)
class FilingRow:
    filing_id: str  # fxo_id: "<LEI>-<period end>-ESEF-<country>-<n>"
    api_period_end: date | None  # what the API calls the period end; only to order and to find
    variant: int  # the trailing <n>: a re-submission of the same period
    country: str | None
    date_added: str
    published: str | None
    json_url: str | None
    report_url: str | None
    package_url: str | None
    error_count: int = 0

    @property
    def day(self) -> str:
        """The day the report was made public, as the register knows it: ``published`` when it says,
        else the day it was added."""
        return (self.published or self.date_added)[:10]


@dataclass
class YearChoice:
    """The report used for one fiscal year and the twins it was checked against."""

    row: FilingRow
    report: EsefReport
    twins: list[str] = field(default_factory=list)  # filing ids
    # (concept, start, end, unit) the twins report with another value: {key..., "values": {id: [..]}}
    disagreements: list[dict[str, Any]] = field(default_factory=list)


class ClientError(ValueError):
    """The answer of the register cannot be read; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def absolute(path: str) -> str:
    """A file of the register as a full URL; anything that is not on filings.xbrl.org is refused."""
    if path.startswith("/"):
        return BASE + path
    if path.startswith(BASE + "/"):
        return path
    raise ClientError("esef_foreign_url", f"{path!r} is not a file of filings.xbrl.org")


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _row(item: dict[str, Any]) -> FilingRow:
    a = item["attributes"]
    fxo = a["fxo_id"]
    if not isinstance(fxo, str) or not fxo:
        raise TypeError("a filing without its fxo_id")
    tail = fxo.rsplit("-", 1)[-1]
    period = _text(a.get("period_end"))
    errors = a.get("error_count") or 0
    return FilingRow(
        filing_id=fxo, api_period_end=date.fromisoformat(period[:10]) if period else None,
        variant=int(tail) if tail.isdecimal() else 0, country=_text(a.get("country")),
        date_added=str(a["date_added"]), published=_text(a.get("published")),
        json_url=_text(a.get("json_url")), report_url=_text(a.get("report_url")),
        package_url=_text(a.get("package_url")),
        error_count=errors if isinstance(errors, int) else 0)


def _entity(item: dict[str, Any]) -> EsefEntity | None:
    a = item.get("attributes", {})
    lei = next((x for x in (a.get("identifier"), a.get("lei"), item.get("id"))
                if isinstance(x, str) and is_lei(x)), None)
    name = a.get("name")
    return EsefEntity(lei, name) if lei and isinstance(name, str) else None


class EsefClient:
    def __init__(self, fetcher: CachedFetcher):
        self.fetcher = fetcher

    def _pages(self, url: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for _ in range(MAX_PAGES):
            got = self.fetcher.get(url)  # a list goes stale after 7 days
            try:
                data = json.loads(got.body)
                page = data["data"]
                if not isinstance(page, list):
                    raise TypeError("data is not a list")
            except (ValueError, KeyError, TypeError) as exc:
                raise ClientError("esef_unreadable", f"{url}: not a JSON:API list ({exc})") from exc
            items.extend(page)
            following = (data.get("links") or {}).get("next")
            if not following:
                return items
            url = absolute(following)
        raise ClientError("esef_unreadable", f"more than {MAX_PAGES} pages of filings")

    def search(self, name: str) -> list[EsefEntity]:
        """The entities whose name contains every word of ``name``, in any order and any case. One
        request, by the longest word (folded, so the same words are one cache entry), with ``%`` and
        ``_`` sent as characters, never as wildcards; the other words are checked here."""
        words = name.casefold().split()
        if not words:
            return []
        longest = max(words, key=lambda w: (len(w), w))
        pattern = longest.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        flt = json.dumps([{"name": "name", "op": "ilike", "val": f"%{pattern}%"}], separators=(",", ":"))
        found = [_entity(item) for item in self._pages(URL_SEARCH.format(filter=quote(flt)))]
        return sorted({e for e in found if e is not None and all(w in e.name.casefold() for w in words)},
                      key=lambda e: (e.name, e.lei))

    def filings(self, lei: str) -> list[FilingRow]:
        if not is_lei(lei):
            raise ClientError("usage", f"{lei!r} is not a valid LEI")
        try:
            items = self._pages(URL_FILINGS.format(lei=lei))
        except FetchError as exc:
            if "HTTP 404" in str(exc):  # the register does not know the entity: nothing indexed
                return []
            raise
        try:
            return [_row(item) for item in items]
        except (KeyError, TypeError, ValueError) as exc:
            raise ClientError("esef_unreadable", f"a filing of {lei} cannot be read ({exc})") from exc


def standard_values(report: EsefReport) -> dict[tuple[str, date | None, date, str], set]:
    out: dict[tuple[str, date | None, date, str], set] = {}
    for f in report.facts:
        if f.concept.startswith("ifrs-full:"):
            out.setdefault((f.concept, f.start, f.end, f.unit), set()).add(f.value)
    return out


def choose_reports(read: Iterable[tuple[FilingRow, EsefReport]], lei: str
                   ) -> tuple[dict[date, YearChoice], list[dict[str, str]]]:
    """(fiscal end -> the report used and its twins, the filings left out with why)."""
    ignored: list[dict[str, str]] = []
    years: dict[date, list[tuple[FilingRow, EsefReport]]] = {}
    for row, report in read:
        if report.lei != lei:
            ignored.append({"filing": row.filing_id, "why": f"other_entity:{report.lei}"})
        elif report.kind != CONSOLIDATED:
            ignored.append({"filing": row.filing_id, "why": report.kind})
        else:
            years.setdefault(report.fiscal_end, []).append((row, report))
    chosen: dict[date, YearChoice] = {}
    for end, group in sorted(years.items()):
        group.sort(key=lambda pair: (pair[0].variant, pair[0].date_added, pair[0].filing_id))
        row, report = group[-1]
        choice = YearChoice(row, report)
        mine = standard_values(report)
        for twin_row, twin in group[:-1]:
            choice.twins.append(twin_row.filing_id)
            theirs = standard_values(twin)
            for key in sorted(set(mine) & set(theirs), key=str):
                if mine[key] != theirs[key]:
                    concept, start, stop, unit = key
                    choice.disagreements.append({
                        "concept": concept, "start": start.isoformat() if start else None,
                        "end": stop.isoformat(), "unit": unit,
                        "values": {row.filing_id: sorted(str(v) for v in mine[key]),
                                   twin_row.filing_id: sorted(str(v) for v in theirs[key])}})
        chosen[end] = choice
    return chosen, ignored
````

Fichero `src/valor/identifiers.py`:

````python
"""The identifiers a company is found by outside the SEC: the LEI (ISO 17442) and the ISIN (ISO 6166),
each with its check digits, so that a mistyped one is refused instead of looked up."""

from __future__ import annotations

import re

_LEI = re.compile(r"[A-Z0-9]{18}[0-9]{2}")
_ISIN = re.compile(r"[A-Z]{2}[A-Z0-9]{9}[0-9]")


def _digits(text: str) -> str:
    return "".join(str(int(c, 36)) for c in text)


def is_lei(text: str) -> bool:
    """Twenty characters whose number (A = 10 ... Z = 35) is 1 modulo 97 (ISO 7064 MOD 97-10)."""
    return bool(_LEI.fullmatch(text)) and int(_digits(text)) % 97 == 1


def is_isin(text: str) -> bool:
    """Two letters of a country, nine characters and a Luhn check digit over the letters as numbers."""
    if not _ISIN.fullmatch(text):
        return False
    total = 0
    for i, ch in enumerate(reversed(_digits(text[:-1]))):
        n = int(ch) * (2 if i % 2 == 0 else 1)
        total += n // 10 + n % 10
    return (10 - total % 10) % 10 == int(text[-1])
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_client.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `25 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-4`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-4"
file = "src/valor/esef/client.py"
old = '        group.sort(key=lambda pair: (pair[0].variant, pair[0].date_added, pair[0].filing_id))'
new = '        group.sort(key=lambda pair: (pair[0].date_added, pair[0].filing_id))'
tests = ["tests/test_esef_client.py"]
note = "the latest upload wins over a higher re-submission number"

[[mutation]]
task = "p5-4"
file = "src/valor/esef/client.py"
old = '                if mine[key] != theirs[key]:'
new = '                if False:'
tests = ["tests/test_esef_client.py"]
note = "twins that disagree on a figure pass as agreeing"

[[mutation]]
task = "p5-4"
file = "src/valor/esef/client.py"
old = '        elif report.kind != CONSOLIDATED:'
new = '        elif False:'
tests = ["tests/test_esef_client.py"]
note = "a parent-only report can be the year's report"

[[mutation]]
task = "p5-4"
file = "src/valor/esef/client.py"
old = '        if report.lei != lei:'
new = '        if False:'
tests = ["tests/test_esef_client.py"]
note = "another entity's report is taken as the company's"

[[mutation]]
task = "p5-4"
file = "src/valor/esef/client.py"
old = '    if path.startswith(BASE + "/"):'
new = '    if path.startswith("https://"):'
tests = ["tests/test_esef_client.py"]
note = "a file on another host is fetched as if it were the register's"

[[mutation]]
task = "p5-4"
file = "src/valor/esef/client.py"
old = '            following = (data.get("links") or {}).get("next")'
new = '            following = None'
tests = ["tests/test_esef_client.py"]
note = "only the first page of filings is read"

[[mutation]]
task = "p5-4"
file = "src/valor/identifiers.py"
old = '    return bool(_LEI.fullmatch(text)) and int(_digits(text)) % 97 == 1'
new = '    return bool(_LEI.fullmatch(text))'
tests = ["tests/test_esef_client.py"]
note = "a mistyped LEI passes"

[[mutation]]
task = "p5-4"
file = "src/valor/identifiers.py"
old = '    return (10 - total % 10) % 10 == int(text[-1])'
new = '    return True'
tests = ["tests/test_esef_client.py"]
note = "a mistyped ISIN passes"

[[mutation]]
task = "p5-4"
file = "src/valor/esef/client.py"
old = "        group.sort(key=lambda pair: (pair[0].variant, pair[0].date_added, pair[0].filing_id))"
new = "        group.sort(key=lambda pair: (pair[0].variant, pair[0].filing_id))"
tests = ["tests/test_esef_client.py"]
note = "of two filings with the same re-submission number the earlier upload can win"

[[mutation]]
task = "p5-4"
file = "src/valor/esef/client.py"
old = "        return sorted({e for e in found if e is not None and all(w in e.name.casefold() for w in words)},"
new = "        return sorted({e for e in found if e is not None},"
tests = ["tests/test_esef_client.py"]
note = "a name search lists entities that have only the longest word of the name"

[[mutation]]
task = "p5-4"
file = "src/valor/esef/client.py"
old = "        pattern = longest.replace("
new = "        pattern = longest or longest.replace("
tests = ["tests/test_esef_client.py"]
note = "a % or _ typed in a name is sent as a wildcard"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-4
```

Esperado: 11 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 10, by error 1, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/esef/client.py src/valor/identifiers.py tests/esef_support.py tests/test_esef_client.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(esef): the filings.xbrl.org client and one report per fiscal year" -m "$TRAILERS"
```

### Task 5: El paquete del informe: etiquetas, definiciones y anclas de las extensiones

La spec: «ESEF requires each extension to be anchored to a wider/narrower IFRS concept. The anchor is shown as evidence when proposing an override; it is never applied automatically», y la override lleva «the filing's own label and definition». El xBRL-JSON no trae ni etiquetas ni anclas: están en la taxonomía de extensión del paquete del informe (un zip), en el linkbase de definición (arco `wider-narrower` de ESMA) y en el de etiquetas. Esta tarea lee ese zip, dentro de unos límites.

Decisiones fuera de la spec:

1. **Solo se leen `.xsd` y `.xml`**, con las entidades y la red apagadas; un paquete que se descomprimiría por encima de los límites (300 MB, 50 MB por fichero, 5.000 entradas) se rechaza entero, nunca se lee a medias.
2. **Un ancla es un arco `wider-narrower` entre una extensión y un elemento `ifrs-full`**, con su relación (`narrower_than`: la extensión es una parte del elemento IFRS; `wider_than`: lo contiene). Cualquier otro arco no ancla nada.
3. **La etiqueta es la estándar, en inglés si la hay**, con los espacios plegados; la definición, el rol `documentation`.

**Files:**
- Create: `src/valor/esef/package.py`, `tests/test_esef_package.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `lxml.etree`.
- Produces: `esef.package.read_package(body, extensions) -> PackageInfo(labels, definitions, anchors, reports)`, `PackageInfo.evidence(concept)`, `PackageError(code, message)`, `WIDER_NARROWER`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (6 funciones de prueba nuevas)

Fichero `tests/test_esef_package.py`:

````python
"""The extension taxonomy of a report package: labels, definitions and the IFRS anchor of each
extension (evidence for an override, never applied), read from a zip within limits."""

import io
import zipfile

import pytest

from valor.esef import package
from valor.esef.package import PackageError, read_package

EXT = {"ejm": "http://www.ejemplo-industrial.example/xbrl/2025-12-31"}
XSD = """<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" targetNamespace="{ns}">
  <xs:element id="ejm_NetSales" name="NetSales"/>
  <xs:element id="ejm_TotalSales" name="TotalSales"/>
  <xs:element id="ejm_Orphan" name="Orphan"/>
</xs:schema>"""
IFRS = "https://xbrl.ifrs.org/taxonomy/2022-03-24/full_ifrs/full_ifrs-cor_2022-03-24.xsd"
DEF = f"""<?xml version="1.0"?>
<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">
 <link:definitionLink
     xlink:type="extended"
     xlink:role="http://www.esma.europa.eu/xbrl/esef/role/esef_role-999999">
  <link:loc xlink:type="locator" xlink:href="{IFRS}#ifrs-full_Revenue" xlink:label="rev"/>
  <link:loc xlink:type="locator" xlink:href="ejm-2025-12-31.xsd#ejm_NetSales" xlink:label="net"/>
  <link:loc xlink:type="locator" xlink:href="ejm-2025-12-31.xsd#ejm_TotalSales" xlink:label="tot"/>
  <link:loc xlink:type="locator" xlink:href="{IFRS}#ifrs-full_RevenueFromSaleOfGoods" xlink:label="goods"/>
  <link:definitionArc
      xlink:type="arc"
      xlink:arcrole="http://www.esma.europa.eu/xbrl/esef/arcrole/wider-narrower"
      xlink:from="rev"
      xlink:to="net"/>
  <link:definitionArc
      xlink:type="arc"
      xlink:arcrole="http://www.esma.europa.eu/xbrl/esef/arcrole/wider-narrower"
      xlink:from="tot"
      xlink:to="goods"/>
  <link:definitionArc
      xlink:type="arc"
      xlink:arcrole="http://xbrl.org/int/dim/arcrole/domain-member"
      xlink:from="rev"
      xlink:to="tot"/>
 </link:definitionLink>
</link:linkbase>"""
LAB = """<?xml version="1.0"?>
<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">
 <link:labelLink xlink:type="extended">
  <link:loc xlink:type="locator" xlink:href="ejm-2025-12-31.xsd#ejm_NetSales" xlink:label="net"/>
  <link:label
      xlink:type="resource"
      xlink:label="l_es"
      xlink:role="http://www.xbrl.org/2003/role/label"
      xml:lang="es">Importe neto de ventas</link:label>
  <link:label
      xlink:type="resource"
      xlink:label="l_en"
      xlink:role="http://www.xbrl.org/2003/role/label"
      xml:lang="en">Net  sales</link:label>
  <link:label
      xlink:type="resource"
      xlink:label="l_doc"
      xlink:role="http://www.xbrl.org/2003/role/documentation"
      xml:lang="en">Sales net of excise duties</link:label>
  <link:labelArc
      xlink:type="arc"
      xlink:arcrole="http://www.xbrl.org/2003/arcrole/concept-label"
      xlink:from="net"
      xlink:to="l_es"/>
  <link:labelArc
      xlink:type="arc"
      xlink:arcrole="http://www.xbrl.org/2003/arcrole/concept-label"
      xlink:from="net"
      xlink:to="l_en"/>
  <link:labelArc
      xlink:type="arc"
      xlink:arcrole="http://www.xbrl.org/2003/arcrole/concept-label"
      xlink:from="net"
      xlink:to="l_doc"/>
 </link:labelLink>
</link:linkbase>"""


def zipped(files: dict[str, str | bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()


def a_package(**extra) -> bytes:
    root = "ejm-2025-12-31/"
    return zipped({root + "META-INF/taxonomyPackage.xml": "<taxonomyPackage/>",
                   root + "www.ejemplo-industrial.example/xbrl/ejm-2025-12-31.xsd": XSD.format(ns=EXT["ejm"]),
                   root + "www.ejemplo-industrial.example/xbrl/ejm-2025-12-31_def.xml": DEF,
                   root + "www.ejemplo-industrial.example/xbrl/ejm-2025-12-31_lab-en.xml": LAB,
                   root + "reports/ejm-2025-12-31-es.xhtml": "<html/>", **extra})


def test_each_extension_has_its_anchor_label_and_definition():
    info = read_package(a_package(), EXT)
    assert info.anchors == {
        "ejm:NetSales": [{"concept": "ifrs-full:Revenue", "relation": "narrower_than"}],
        "ejm:TotalSales": [{"concept": "ifrs-full:RevenueFromSaleOfGoods", "relation": "wider_than"}]}
    assert info.labels == {"ejm:NetSales": "Net sales"}  # English first, spaces folded
    assert info.definitions == {"ejm:NetSales": "Sales net of excise duties"}
    assert info.reports == ["ejm-2025-12-31/reports/ejm-2025-12-31-es.xhtml"]
    assert info.evidence("ejm:Orphan") == {"label": None, "definition": None, "anchors": []}


def test_only_the_wider_narrower_arcs_anchor_and_only_to_ifrs_elements():
    info = read_package(a_package(), EXT)
    assert all(a["concept"].startswith("ifrs-full:") for found in info.anchors.values() for a in found)
    assert "ifrs-full:Revenue" not in info.anchors  # the domain-member arc anchors nothing


def test_a_schema_of_another_namespace_names_no_extension():
    info = read_package(a_package(), {"other": "http://other.example/x"})
    assert info.anchors == {} and info.labels == {}


def test_a_package_that_is_not_a_zip_or_holds_broken_xml_is_refused():
    with pytest.raises(PackageError, match="not a zip archive"):
        read_package(b"PK-not-really", EXT)
    with pytest.raises(PackageError, match="not well-formed XML") as caught:
        read_package(a_package(**{"ejm-2025-12-31/broken_lab.xml": "<link:linkbase"}), EXT)
    assert caught.value.code == "package_unreadable"


def test_an_entity_in_a_linkbase_is_never_expanded():
    bomb = ('<?xml version="1.0"?><!DOCTYPE l [<!ENTITY e "boom">]>'
            '<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" '
            'xmlns:xlink="http://www.w3.org/1999/xlink"><link:labelLink xlink:type="extended">'
            '<link:loc xlink:href="ejm-2025-12-31.xsd#ejm_Orphan" xlink:label="o"/>'
            '<link:label xlink:label="t" xlink:role="http://www.xbrl.org/2003/role/label">&e;</link:label>'
            '<link:labelArc xlink:from="o" xlink:to="t"/></link:labelLink></link:linkbase>')
    info = read_package(a_package(**{"ejm-2025-12-31/x_lab.xml": bomb}), EXT)
    assert "boom" not in info.labels.get("ejm:Orphan", "")
    assert info.labels["ejm:NetSales"] == "Net sales"


def test_a_package_beyond_the_limits_is_refused_whole(monkeypatch):
    monkeypatch.setattr(package, "MAX_UNPACKED", 1000)
    with pytest.raises(PackageError, match="beyond the limits") as caught:
        read_package(a_package(), EXT)
    assert caught.value.code == "package_too_large"
    monkeypatch.setattr(package, "MAX_UNPACKED", 300_000_000)
    monkeypatch.setattr(package, "MAX_ENTRIES", 3)
    with pytest.raises(PackageError, match="files in the package"):
        read_package(a_package(), EXT)
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_package.py
```

Esperado: `1 error`; el primer error: `ImportError: cannot import name 'package' from 'valor.esef' (<árbol>/src/valor/esef/__init__.py)`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/esef/package.py`:

````python
"""The extension taxonomy of an ESEF report package: each extension's own label and definition, and
the IFRS element it is anchored to.

ESEF requires every extension of the primary statements to be anchored to a wider or narrower element
of the IFRS taxonomy (arcrole ``wider-narrower`` in the definition linkbase). The anchor is EVIDENCE
for an override the skill may propose, shown beside the gap; it is never applied by the engine. The
package is a zip: only its schemas (``.xsd``) and linkbases (``.xml``) are read, with entities and the
network off, and a package that would unpack beyond the limits is refused, never read in part.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from posixpath import basename

from lxml import etree

WIDER_NARROWER = "http://www.esma.europa.eu/xbrl/esef/arcrole/wider-narrower"
LABEL_ROLE = "http://www.xbrl.org/2003/role/label"
DOCUMENTATION_ROLE = "http://www.xbrl.org/2003/role/documentation"
XLINK = "http://www.w3.org/1999/xlink"
LINK = "http://www.xbrl.org/2003/linkbase"
XSD = "http://www.w3.org/2001/XMLSchema"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
MAX_ENTRIES = 5000
MAX_UNPACKED = 300_000_000  # bytes, all the files read together
MAX_FILE = 50_000_000


class PackageError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass
class PackageInfo:
    labels: dict[str, str] = field(default_factory=dict)  # concept -> its standard label (English first)
    definitions: dict[str, str] = field(default_factory=dict)  # concept -> its documentation
    # extension concept -> [{"concept": the IFRS element, "relation": "narrower_than" | "wider_than"}]
    anchors: dict[str, list[dict[str, str]]] = field(default_factory=dict)
    reports: list[str] = field(default_factory=list)  # the XHTML files under reports/

    def evidence(self, concept: str) -> dict[str, object]:
        """What the gap of an unmapped extension shows: its label, its definition and its anchors."""
        return {"label": self.labels.get(concept), "definition": self.definitions.get(concept),
                "anchors": self.anchors.get(concept, [])}


def _x(name: str) -> str:
    return f"{{{XLINK}}}{name}"


def _parse(data: bytes, name: str) -> etree._Element:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    try:
        return etree.fromstring(data, parser=parser)
    except etree.XMLSyntaxError as exc:
        raise PackageError("package_unreadable", f"{name}: not well-formed XML ({exc})") from exc


def _files(body: bytes) -> tuple[dict[str, bytes], list[str]]:
    try:
        archive = zipfile.ZipFile(io.BytesIO(body))
        entries = archive.infolist()
    except (zipfile.BadZipFile, OSError) as exc:
        raise PackageError("package_unreadable", f"not a zip archive ({exc})") from exc
    if len(entries) > MAX_ENTRIES:
        raise PackageError("package_too_large", f"{len(entries)} files in the package")
    wanted = [e for e in entries if e.filename.lower().endswith((".xsd", ".xml"))]
    if sum(e.file_size for e in wanted) > MAX_UNPACKED or any(e.file_size > MAX_FILE for e in wanted):
        raise PackageError("package_too_large", "its taxonomy would unpack beyond the limits")
    files: dict[str, bytes] = {}
    for entry in wanted:
        with archive.open(entry) as handle:
            data = handle.read(MAX_FILE + 1)
        if len(data) > MAX_FILE or len(data) != entry.file_size:
            raise PackageError("package_too_large", f"{entry.filename}: not the size it declares")
        files[entry.filename] = data
    reports = sorted(e.filename for e in entries if "/reports/" in f"/{e.filename}"
                     and e.filename.lower().endswith((".xhtml", ".html", ".htm")))
    return files, reports


def read_package(body: bytes, extensions: dict[str, str]) -> PackageInfo:
    """``extensions``: prefix -> namespace of the report's own taxonomy (``EsefReport.prefixes``)."""
    files, reports = _files(body)
    prefix_of = {uri: prefix for prefix, uri in extensions.items()}
    ids: dict[str, str] = {}  # "<schema file>#<id>" and "#<id>" -> concept
    trees = {name: _parse(data, name) for name, data in files.items()}
    for name, root in trees.items():
        if root.tag != f"{{{XSD}}}schema":
            continue
        prefix = prefix_of.get(root.get("targetNamespace", ""))
        if prefix is None:
            continue
        for el in root.iter(f"{{{XSD}}}element"):
            if el.get("id") and el.get("name"):
                ids[f"{basename(name)}#{el.get('id')}"] = f"{prefix}:{el.get('name')}"

    def concept(href: str) -> str | None:
        target, _, fragment = href.partition("#")
        if fragment.startswith("ifrs-full_"):
            return "ifrs-full:" + fragment.removeprefix("ifrs-full_")
        return ids.get(f"{basename(target)}#{fragment}")

    info = PackageInfo(reports=reports)
    labels: dict[str, list[tuple[int, str]]] = {}
    for root in trees.values():
        if root.tag != f"{{{LINK}}}linkbase":
            continue
        for link in root:
            if not isinstance(link.tag, str):
                continue
            locs = {loc.get(_x("label")): concept(loc.get(_x("href"), ""))
                    for loc in link.iter(f"{{{LINK}}}loc")}
            if link.tag == f"{{{LINK}}}definitionLink":
                for arc in link.iter(f"{{{LINK}}}definitionArc"):
                    if arc.get(_x("arcrole")) != WIDER_NARROWER:
                        continue
                    wide, narrow = locs.get(arc.get(_x("from"))), locs.get(arc.get(_x("to")))
                    if not wide or not narrow:
                        continue
                    if narrow.split(":")[0] in extensions and wide.startswith("ifrs-full:"):
                        info.anchors.setdefault(narrow, []).append(
                            {"concept": wide, "relation": "narrower_than"})
                    elif wide.split(":")[0] in extensions and narrow.startswith("ifrs-full:"):
                        info.anchors.setdefault(wide, []).append(
                            {"concept": narrow, "relation": "wider_than"})
            elif link.tag == f"{{{LINK}}}labelLink":
                resources = {lab.get(_x("label")): lab for lab in link.iter(f"{{{LINK}}}label")}
                for arc in link.iter(f"{{{LINK}}}labelArc"):
                    owner, lab = locs.get(arc.get(_x("from"))), resources.get(arc.get(_x("to")))
                    if owner is None or lab is None:
                        continue
                    text = " ".join("".join(lab.itertext()).split())
                    role = lab.get(_x("role"))
                    if role == DOCUMENTATION_ROLE:
                        info.definitions.setdefault(owner, text)
                    elif role == LABEL_ROLE:
                        rank = 0 if (lab.get(XML_LANG) or "").lower().startswith("en") else 1
                        labels.setdefault(owner, []).append((rank, text))
    info.labels = {c: min(found)[1] for c, found in labels.items()}
    for found in info.anchors.values():
        found.sort(key=lambda a: (a["relation"], a["concept"]))
    return info
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_package.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `6 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-5`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-5"
file = "src/valor/esef/package.py"
old = '                    if arc.get(_x("arcrole")) != WIDER_NARROWER:'
new = '                    if False:'
tests = ["tests/test_esef_package.py"]
note = "any definition arc is taken as an ESEF anchor"

[[mutation]]
task = "p5-5"
file = "src/valor/esef/package.py"
old = '                            {"concept": wide, "relation": "narrower_than"})'
new = '                            {"concept": wide, "relation": "wider_than"})'
tests = ["tests/test_esef_package.py"]
note = "an extension narrower than its anchor is said to be wider"

[[mutation]]
task = "p5-5"
file = "src/valor/esef/package.py"
old = '                        rank = 0 if (lab.get(XML_LANG) or "").lower().startswith("en") else 1'
new = '                        rank = 0'
tests = ["tests/test_esef_package.py"]
note = "the label shown is any language's, not the English one"

[[mutation]]
task = "p5-5"
file = "src/valor/esef/package.py"
old = '    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)'
new = '    parser = etree.XMLParser(resolve_entities=True, no_network=True, load_dtd=False)'
tests = ["tests/test_esef_package.py"]
note = "entities declared in a linkbase are expanded"

[[mutation]]
task = "p5-5"
file = "src/valor/esef/package.py"
old = '    if sum(e.file_size for e in wanted) > MAX_UNPACKED or any(e.file_size > MAX_FILE for e in wanted):'
new = '    if False:'
tests = ["tests/test_esef_package.py"]
note = "a package that unpacks beyond the limits is read"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-5
```

Esperado: 5 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 5, by error 0, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/esef/package.py tests/test_esef_package.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(esef): read labels, definitions and IFRS anchors from the report package" -m "$TRAILERS"
```

### Task 6: GLEIF: de un ISIN a su LEI, el nombre de un LEI y sus ISIN

La spec: «Entity resolution … the GLEIF API (name/LEI ↔ ISIN). Tickers are accepted only for SEC registrants; otherwise name or ISIN. Ambiguity is shown to Josemi, never resolved by the model.» La decisión 0008 dejó al Plan 5 el ISIN y el LEI de la Ficha. Esta tarea es el cliente de la API de GLEIF (JSON:API en api.gleif.org).

Decisiones fuera de la spec:

1. **Un ISIN lleva a los LEI que GLEIF le asocia; un nombre, a candidatos**, nunca a uno elegido.
2. **Los ISIN de un LEI son todos** (acciones, bonos, pagarés): cuál es el de la acción no se adivina aquí. La CLI (Task 14) solo acepta un `--isin` que GLEIF liga a ese LEI.
3. **Un registro cuyo LEI no pasa su control es ilegible**, no un candidato; una página siguiente fuera de la API de GLEIF no se sigue.

**Files:**
- Create: `src/valor/gleif.py`, `tests/test_gleif.py`
- Modify: `tests/esef_support.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `CachedFetcher`, `FetchError`; `is_isin`, `is_lei` (Task 4).
- Produces: `gleif.API`, `URL_BY_ISIN`, `URL_SEARCH`, `URL_RECORD`, `URL_ISINS`, `GleifClient(fetcher)` con `by_isin`, `search`, `record`, `isins`; `LeiRecord(lei, name, country, status)`, `GleifError(code, message)`; en `tests/esef_support.py`: `lei_record`, `isin_items`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (7 funciones de prueba nuevas)

En `tests/esef_support.py`, sustituye:

````python
    return {"type": "entity", "id": "17", "attributes": {"identifier": lei, "name": name}}
````

por:

````python
    return {"type": "entity", "id": "17", "attributes": {"identifier": lei, "name": name}}


def lei_record(lei: str = LEI, name: str = "EJEMPLO INDUSTRIAL, S.A.", country: str = "ES") -> dict:
    """One record of the GLEIF API (``/lei-records``), as JSON:API."""
    return {"type": "lei-records", "id": lei, "attributes": {
        "lei": lei, "entity": {"legalName": {"name": name, "language": "es"},
                               "legalAddress": {"country": country, "city": "Madrid"},
                               "status": "ACTIVE", "category": "GENERAL"},
        "registration": {"status": "ISSUED"}}}


def isin_items(*isins: str) -> list[dict]:
    return [{"type": "isins", "attributes": {"lei": LEI, "isin": isin}} for isin in isins]
````

Fichero `tests/test_gleif.py`:

````python
"""GLEIF: an ISIN leads to its LEI, a name to candidates (never one picked), an LEI to its record and
to every ISIN linked to it."""

import json

import pytest
from esef_support import LEI, isin_items, lei_record

from valor.gleif import (
    API,
    URL_BY_ISIN,
    URL_ISINS,
    URL_RECORD,
    URL_SEARCH,
    GleifClient,
    GleifError,
    LeiRecord,
)
from valor.http import CachedFetcher

ISIN = "ES0000EJEMP5"  # invented, with a valid check digit


class Site:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def __call__(self, url, headers):
        self.asked.append(url)
        return (200, self.pages[url]) if url in self.pages else (404, b"")


def gleif(tmp_path, pages):
    return GleifClient(CachedFetcher(tmp_path, transport=Site(pages), min_interval=0))


def body(data, next_url=None):
    return json.dumps({"data": data, "links": {"next": next_url} if next_url else {}}).encode()


def test_an_isin_leads_to_the_record_of_its_lei(tmp_path):
    client = gleif(tmp_path, {URL_BY_ISIN.format(isin=ISIN): body([lei_record()])})
    assert client.by_isin(ISIN) == [LeiRecord(LEI, "EJEMPLO INDUSTRIAL, S.A.", "ES", "ACTIVE")]


def test_a_mistyped_isin_or_lei_is_refused_before_asking(tmp_path):
    client = gleif(tmp_path, {})
    with pytest.raises(GleifError, match="not a valid ISIN"):
        client.by_isin("ES0000EJEMP4")
    with pytest.raises(GleifError, match="not a valid LEI"):
        client.record("529900EJEMPLOIND0045")


def test_a_name_gives_every_candidate_and_none_is_picked(tmp_path):
    other = "529900OTRAENTIDAD094"
    url = URL_SEARCH.format(name="ejemplo%20industrial")
    client = gleif(tmp_path, {url: body([lei_record(), lei_record(other, "EJEMPLO INDUSTRIAL HOLDING")])})
    assert [r.lei for r in client.search("  ejemplo   industrial ")] == [LEI, other]
    assert client.search(" ") == []


def test_an_lei_gives_its_record_or_none_when_gleif_does_not_know_it(tmp_path):
    client = gleif(tmp_path, {URL_RECORD.format(lei=LEI): body(lei_record())})
    assert client.record(LEI).name == "EJEMPLO INDUSTRIAL, S.A."
    assert client.record("529900OTRAENTIDAD094") is None


def test_every_isin_of_an_lei_is_read_from_every_page_and_only_valid_ones(tmp_path):
    second = API + f"/lei-records/{LEI}/isins?page%5Bnumber%5D=2"
    client = gleif(tmp_path, {URL_ISINS.format(lei=LEI): body(isin_items(ISIN, "XS-NOT-AN-ISIN"), second),
                              second: body(isin_items("ES0148396007", ISIN))})
    assert client.isins(LEI) == ["ES0000EJEMP5", "ES0148396007"]


def test_a_next_page_off_the_api_or_a_broken_answer_is_an_error(tmp_path):
    client = gleif(tmp_path, {URL_ISINS.format(lei=LEI): body([], "https://example.com/next"),
                              URL_BY_ISIN.format(isin=ISIN): b"<html>maintenance</html>"})
    with pytest.raises(GleifError, match="off the GLEIF API"):
        client.isins(LEI)
    with pytest.raises(GleifError, match="not a GLEIF answer") as caught:
        client.by_isin(ISIN)
    assert caught.value.code == "gleif_unreadable"


def test_a_record_whose_lei_fails_its_check_is_unreadable_not_a_candidate(tmp_path):
    client = gleif(tmp_path, {URL_BY_ISIN.format(isin=ISIN): body([lei_record("549300TTCXZOGZM2EY84")])})
    with pytest.raises(GleifError, match="a record cannot be read"):
        client.by_isin(ISIN)
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_gleif.py
```

Esperado: `1 error`; el primer error: `ModuleNotFoundError: No module named 'valor.gleif'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/gleif.py`:

````python
"""GLEIF, the register of LEIs: who an LEI is, which LEI an ISIN belongs to, and which ISINs an LEI
has (shares and bonds alike: which one is the share is never guessed here).

The spec: "the GLEIF API (name/LEI <-> ISIN)". JSON:API at api.gleif.org, read through the cache (a
record is refreshed after 7 days). An ambiguous name is shown, never resolved.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

from valor.http import CachedFetcher, FetchError
from valor.identifiers import is_isin, is_lei

API = "https://api.gleif.org/api/v1"
URL_BY_ISIN = API + "/lei-records?filter%5Bisin%5D={isin}"
URL_SEARCH = API + "/lei-records?filter%5Bfulltext%5D={name}&page%5Bsize%5D=20"
URL_RECORD = API + "/lei-records/{lei}"
URL_ISINS = API + "/lei-records/{lei}/isins?page%5Bsize%5D=200"
MAX_PAGES = 10


class GleifError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class LeiRecord:
    lei: str
    name: str
    country: str | None  # of the legal address
    status: str | None  # ACTIVE, INACTIVE...


def _record(item: dict[str, Any]) -> LeiRecord:
    a = item["attributes"]
    entity = a["entity"]
    lei = a.get("lei") or item.get("id")
    if not isinstance(lei, str) or not is_lei(lei):
        raise TypeError(f"{lei!r} is not an LEI")
    name = entity["legalName"]["name"]
    if not isinstance(name, str):
        raise TypeError("the legal name is not text")
    return LeiRecord(lei, name, (entity.get("legalAddress") or {}).get("country"), entity.get("status"))


class GleifClient:
    def __init__(self, fetcher: CachedFetcher):
        self.fetcher = fetcher

    def _read(self, url: str) -> dict[str, Any]:
        got = self.fetcher.get(url)
        try:
            data = json.loads(got.body)
            if not isinstance(data, dict) or "data" not in data:
                raise TypeError("no data")
            return data
        except (ValueError, TypeError) as exc:
            raise GleifError("gleif_unreadable", f"{url}: not a GLEIF answer ({exc})") from exc

    def _records(self, url: str) -> list[LeiRecord]:
        data = self._read(url)
        try:
            return [_record(item) for item in data["data"]]
        except (KeyError, TypeError) as exc:
            raise GleifError("gleif_unreadable", f"{url}: a record cannot be read ({exc})") from exc

    def by_isin(self, isin: str) -> list[LeiRecord]:
        if not is_isin(isin):
            raise GleifError("usage", f"{isin!r} is not a valid ISIN")
        return self._records(URL_BY_ISIN.format(isin=isin))

    def search(self, name: str) -> list[LeiRecord]:
        if not name.strip():
            return []
        return self._records(URL_SEARCH.format(name=quote(" ".join(name.split()))))

    def record(self, lei: str) -> LeiRecord | None:
        if not is_lei(lei):
            raise GleifError("usage", f"{lei!r} is not a valid LEI")
        try:
            data = self._read(URL_RECORD.format(lei=lei))
        except FetchError as exc:
            if "HTTP 404" in str(exc):
                return None
            raise
        try:
            return _record(data["data"])
        except (KeyError, TypeError) as exc:
            raise GleifError("gleif_unreadable", f"{lei}: the record cannot be read ({exc})") from exc

    def isins(self, lei: str) -> list[str]:
        """Every ISIN GLEIF links to the LEI, sorted: shares, bonds and notes together."""
        if not is_lei(lei):
            raise GleifError("usage", f"{lei!r} is not a valid LEI")
        url, found = URL_ISINS.format(lei=lei), set()
        for _ in range(MAX_PAGES):
            data = self._read(url)
            for item in data["data"]:
                isin = (item.get("attributes") or {}).get("isin") if isinstance(item, dict) else None
                if isinstance(isin, str) and is_isin(isin):
                    found.add(isin)
            following = (data.get("links") or {}).get("next")
            if not following:
                return sorted(found)
            if not following.startswith(API + "/"):
                raise GleifError("gleif_unreadable", f"a next page off the GLEIF API: {following!r}")
            url = following
        raise GleifError("gleif_unreadable", f"more than {MAX_PAGES} pages of ISINs for {lei}")
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_gleif.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `7 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-6`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-6"
file = "src/valor/gleif.py"
old = '''        if not is_isin(isin):
            raise GleifError("usage", f"{isin!r} is not a valid ISIN")'''
new = '''        if False:
            raise GleifError("usage", f"{isin!r} is not a valid ISIN")'''
tests = ["tests/test_gleif.py"]
note = "a mistyped ISIN is looked up"

[[mutation]]
task = "p5-6"
file = "src/valor/gleif.py"
old = '                if isinstance(isin, str) and is_isin(isin):'
new = '                if isinstance(isin, str):'
tests = ["tests/test_gleif.py"]
note = "a broken ISIN of the register is listed"

[[mutation]]
task = "p5-6"
file = "src/valor/gleif.py"
old = '''            following = (data.get("links") or {}).get("next")
            if not following:
                return sorted(found)'''
new = '''            following = None
            if not following:
                return sorted(found)'''
tests = ["tests/test_gleif.py"]
note = "only the first page of ISINs is read"

[[mutation]]
task = "p5-6"
file = "src/valor/gleif.py"
old = '            if not following.startswith(API + "/"):'
new = '            if False:'
tests = ["tests/test_gleif.py"]
note = "a next page on another host is followed"

[[mutation]]
task = "p5-6"
file = "src/valor/gleif.py"
old = '''    if not isinstance(lei, str) or not is_lei(lei):
        raise TypeError'''
new = '''    if not isinstance(lei, str):
        raise TypeError'''
tests = ["tests/test_gleif.py"]
note = "a record whose LEI fails its check is read"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-6
```

Esperado: 5 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 3, by error 2, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/gleif.py tests/esef_support.py tests/test_gleif.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(gleif): ISIN to LEI, the record of an LEI and its ISINs" -m "$TRAILERS"
```

### Task 7: ¿Financiera? Lo dicen sus propios estados: la detección fuera de la SEC

La spec deja «Sector-code source for non-SEC companies to detect financials» al plan, y el Plan 1 (decisión 5) le encarga a este «que Pluxee no se excluya por sus fondos de clientes». Ni ESEF ni GLEIF dan un código sectorial. Lo que un banco, una aseguradora o una inmobiliaria patrimonial no puede esconder está en la cara de sus estados: los elementos IFRS de `data/financial_concepts.toml`.

Decisiones fuera de la spec:

1. **Banco**: depósitos de clientes o de bancos, préstamos y anticipos a clientes o a bancos, efectivo en bancos centrales. **Aseguradora**: contratos de seguro emitidos (NIIF 17 y NIIF 4), ingresos y resultado del servicio de seguro. **Inmobiliaria patrimonial** (SOCIMI, REIT): inversiones inmobiliarias de al menos la mitad del activo total en la misma fecha.
2. **Un cero no es prueba, ni una extensión con el mismo nombre**: solo hechos `ifrs-full` sin dimensión y distintos de cero.
3. **Efectivo restringido, fondos de clientes y vales en circulación no están en la lista**: un emisor de vales no es financiero para este motor (se prueba con un balance inventado de esa forma; la empresa real es del Plan 7).
4. **Un falso positivo para el análisis y dice el concepto**; un falso negativo (un banco que solo etiqueta extensiones) lo ve la skill al leer el negocio: es el límite declarado.

**Files:**
- Create: `src/valor/data/financial_concepts.toml`, `src/valor/esef/scope.py`, `tests/test_esef_scope.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `RawFact`.
- Produces: `data/financial_concepts.toml`; `esef.scope.financial_kind(facts) -> (kind, evidence) | None`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (4 funciones de prueba nuevas)

Fichero `tests/test_esef_scope.py`:

````python
"""A company outside the SEC is financial when its own consolidated statements say so: a bank's
deposits, an insurer's contracts, a property company's investment property. Client funds and
vouchers never make a company financial."""

from datetime import date
from decimal import Decimal

import pytest

from valor.esef.scope import financial_kind
from valor.periods import ESEF_FORM
from valor.sec.facts import RawFact

END = date(2025, 12, 31)


def f(concept, value, *, start=None, end=END):
    return RawFact(concept, "EUR", start, end, Decimal(value), "r", ESEF_FORM, END, 2025, "FY")


BASE = [f("ifrs-full:Assets", 1000), f("ifrs-full:Revenue", 300, start=date(2025, 1, 1))]


@pytest.mark.parametrize(("concept", "kind"), [
    ("ifrs-full:DepositsFromCustomers", "bank"), ("ifrs-full:LoansAndAdvancesToCustomers", "bank"),
    ("ifrs-full:InsuranceContractsIssuedThatAreLiabilities", "insurer"),
    ("ifrs-full:InsuranceRevenue", "insurer")])
def test_a_bank_or_an_insurer_is_told_by_the_elements_on_its_face(concept, kind):
    found = financial_kind([*BASE, f(concept, 500)])
    assert found == (kind, f"{concept} tagged at 2025-12-31")


def test_a_property_company_is_told_by_the_share_of_its_investment_property():
    assert financial_kind([*BASE, f("ifrs-full:InvestmentProperty", 500)]) == (
        "real_estate", "ifrs-full:InvestmentProperty is 50% of total assets at 2025-12-31")
    assert financial_kind([*BASE, f("ifrs-full:InvestmentProperty", 499)]) is None


def test_a_voucher_issuer_with_client_funds_is_not_a_financial_company():
    vouchers = [*BASE, f("ifrs-full:RestrictedCashAndCashEquivalents", 600),
                f("ejm:VouchersInCirculation", 700), f("ifrs-full:CashAndCashEquivalents", 200)]
    assert financial_kind(vouchers) is None


def test_a_zero_or_an_extension_named_like_a_bank_line_is_no_evidence():
    assert financial_kind([*BASE, f("ifrs-full:DepositsFromCustomers", 0),
                           f("ejm:DepositsFromCustomers", 9)]) is None
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_scope.py
```

Esperado: `1 error`; el primer error: `ModuleNotFoundError: No module named 'valor.esef.scope'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/data/financial_concepts.toml`:

````toml
# Financial companies outside the SEC (no SIC code): the IFRS elements that only a bank, an insurer or a
# real-estate investment company reports on the face of its consolidated statements (Plan 5; the spec
# leaves the source of the sector code for non-SEC companies to the plan). A report that tags one of
# them with a value other than zero is a financial company, out of scope in phase 1.
# Restricted cash, funds held for clients and vouchers in circulation are NOT here (Plan 1, decision
# 20): a voucher issuer is not a financial company for this engine.

version = "2026.5"

[bank]
concepts = ["DepositsFromCustomers", "DepositsFromBanks", "LoansAndAdvancesToCustomers",
            "LoansAndAdvancesToBanks", "CashAndBankBalancesAtCentralBanks"]

[insurer]
concepts = ["InsuranceContractsIssuedThatAreLiabilities", "InsuranceRevenue", "InsuranceServiceResult",
            "LiabilitiesUnderInsuranceContractsAndReinsuranceContractsIssued"]

[real_estate]
# A property company (a REIT, a SOCIMI): investment property is at least this share of total assets
# at the same balance sheet date.
concept = "InvestmentProperty"
min_share_of_assets = "0.5"
````

Fichero `src/valor/esef/scope.py`:

````python
"""Is a company outside the SEC a financial company? Read from its own consolidated statements.

The SEC gives a SIC code; ESEF and GLEIF give none. What a bank, an insurer or a property company is
cannot hide is on the face of its statements: the IFRS elements of ``data/financial_concepts.toml``.
A false positive stops the analysis with the concept that caused it (said, never silent); a false
negative (a bank tagging only extensions) is what the skill's first look at the business catches.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable
from decimal import Decimal
from importlib import resources

from valor.sec.facts import RawFact


def _table() -> dict:
    return tomllib.loads(resources.files("valor.data").joinpath("financial_concepts.toml")
                         .read_text(encoding="utf-8"))


def financial_kind(facts: Iterable[RawFact]) -> tuple[str, str] | None:
    """``(kind, evidence)`` when the facts are those of a financial company (bank, insurer,
    real_estate), else None. Only plain facts of the standard taxonomy count; a zero is no evidence."""
    table = _table()
    facts = [f for f in facts if f.concept.startswith("ifrs-full:")]
    for kind in ("bank", "insurer"):
        names = {f"ifrs-full:{c}" for c in table[kind]["concepts"]}
        found = sorted({(f.concept, f.end) for f in facts if f.concept in names and f.value != 0})
        if found:
            concept, end = found[-1]
            return kind, f"{concept} tagged at {end.isoformat()}"
    rule = table["real_estate"]
    share = Decimal(rule["min_share_of_assets"])
    assets = {f.end: f.value for f in facts if f.concept == "ifrs-full:Assets" and f.start is None}
    for f in sorted(facts, key=lambda f: f.end, reverse=True):
        if (f.concept == f"ifrs-full:{rule['concept']}" and f.start is None
                and assets.get(f.end, 0) > 0 and f.value / assets[f.end] >= share):
            return "real_estate", (f"{f.concept} is {f.value / assets[f.end]:.0%} of total assets at "
                                   f"{f.end.isoformat()}")
    return None
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_scope.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `7 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-7`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-7"
file = "src/valor/esef/scope.py"
old = '        found = sorted({(f.concept, f.end) for f in facts if f.concept in names and f.value != 0})'
new = '        found = sorted({(f.concept, f.end) for f in facts if f.concept in names})'
tests = ["tests/test_esef_scope.py"]
note = "a bank line tagged at zero makes an industrial a bank"

[[mutation]]
task = "p5-7"
file = "src/valor/esef/scope.py"
old = '    share = Decimal(rule["min_share_of_assets"])'
new = '    share = Decimal("0.4")'
tests = ["tests/test_esef_scope.py"]
note = "a company with some investment property is taken for a property company"

[[mutation]]
task = "p5-7"
file = "src/valor/data/financial_concepts.toml"
old = 'concepts = ["InsuranceContractsIssuedThatAreLiabilities", "InsuranceRevenue", "InsuranceServiceResult",'
new = 'concepts = ["InsuranceContractsIssuedThatAreLiabilities", "InsuranceServiceResult",'
tests = ["tests/test_esef_scope.py"]
note = "an insurer that reports insurance revenue passes as an industrial"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-7
```

Esperado: 3 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 3, by error 0, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/data/financial_concepts.toml src/valor/esef/scope.py tests/test_esef_scope.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(esef): a financial company outside the SEC is told by its own statements" -m "$TRAILERS"
```

### Task 8: NIIF 16 desde las etiquetas: el registro de cambios de base para IFRS

La spec: «Accounting-basis events (IFRS 16 / ASC 842, IFRS 15, IFRS 9…) are recorded per company and year; any ratio or average that spans one is flagged», y en «Testing»: «a company's IFRS 16 adoption year». El Plan 2 detecta ASC 842 por los conceptos de arrendamiento operativo de US GAAP. NIIF 16 se ve igual en las etiquetas: el primer balance con un derecho de uso o un pasivo por arrendamiento de NIIF 16 (elementos que no existían con la NIC 17) cuando hay un balance anterior con el que comparar.

Decisiones fuera de la spec:

1. **Cada norma busca su evento** (`STANDARD_EVENTS`): US GAAP, `asc842`; IFRS, `ifrs16`. La cobertura que se guarda dice cuál se buscó; la de una empresa de EE. UU. no cambia.
2. **Las líneas del evento NIIF 16** son las del balance que entran con los arrendamientos (activo, PP&E, derechos de uso, pasivos corrientes, arrendamientos, pasivo total) y el patrimonio, que la transición puede ajustar: una media de ROE a caballo lleva M.
3. **Un ESEF que empieza después de la adopción no tiene evento** (no cruza nada): el año de adopción solo se ve en un 20-F con años anteriores (Unilever, Task 21) o en el PDF (Plan 6).
4. **`rou_assets` pasa a «support»** en la tabla de cierre (`basis.py` la nombra).

**Files:**
- Create: `tests/test_basis_ifrs.py`
- Modify: `src/valor/basis.py`, `tests/test_chart_closure.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `detect_basis_events`, `basis_coverage`, `BASIS_LINES` (Plan 2); `Grid.average` (`calc.py`).
- Produces: `basis.IFRS16_CONCEPTS`, `EVENT_CONCEPTS`, `STANDARD_EVENTS`, `BASIS_LINES["ifrs16"]`; el parámetro `standard` de `detect_basis_events` y `basis_coverage`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (6 funciones de prueba nuevas)

Fichero `tests/test_basis_ifrs.py`:

````python
"""IFRS 16 from the tags: the first balance sheet with a right-of-use asset or a lease liability of
IFRS 16, when an earlier balance sheet exists, is the adoption year; an average across it carries M."""

from datetime import date
from decimal import Decimal

import pytest

from valor.basis import BASIS_LINES, STANDARD_EVENTS, basis_coverage, detect_basis_events
from valor.calc import Grid
from valor.chart import load_ifrs
from valor.model import Source
from valor.normalise import normalise
from valor.periods import ESEF_FORM
from valor.sec.facts import RawFact

CHART, MAPPING = load_ifrs()


def inst(concept, y, value, *, report=None):
    end = date(y, 12, 31)
    return RawFact(f"ifrs-full:{concept}", "EUR", None, end, Decimal(value), report or f"R{y}",
                   "20-F", end, y, "FY")


def flow(concept, y, value):
    return RawFact(f"ifrs-full:{concept}", "EUR", date(y, 1, 1), date(y, 12, 31), Decimal(value),
                   f"R{y}", "20-F", date(y, 12, 31), y, "FY")


def world(years=(2017, 2018, 2019, 2020), leases=((2019, 40), (2020, 45))):
    raw = []
    for y in years:
        raw += [flow("Revenue", y, 100), inst("Assets", y, 500 + 10 * y % 7), inst("Equity", y, 200)]
    raw += [inst("RightofuseAssets", y, v) for y, v in leases]
    result = normalise("sec:1", raw, CHART, MAPPING, years=4, source=Source.SEC_XBRL)
    return raw, result


def test_the_first_balance_sheet_with_a_right_of_use_asset_is_the_ifrs_16_year():
    raw, result = world()
    [event] = detect_basis_events(raw, result.labels, result.facts, "ifrs-full")
    assert (event["id"], event["first_fiscal_year"], event["period_end"]) == ("ifrs16", 2019, "2019-12-31")
    assert event["lines"] == list(BASIS_LINES["ifrs16"])
    # the leases come onto the balance sheet, and the transition may adjust the equity (ROE carries M)
    assert {"total_assets", "lease_current", "lease_noncurrent", "rou_assets", "equity_attrib",
            "total_equity"} <= set(event["lines"])
    assert event["evidence"] == "ifrs-full:RightofuseAssets first tagged at 2019-12-31 in R2019"


def test_us_gaap_and_ifrs_each_look_for_their_own_event_only():
    raw, result = world()
    assert detect_basis_events(raw, result.labels, result.facts) == []  # us-gaap: ASC 842 only
    assert STANDARD_EVENTS == {"us-gaap": ("asc842",), "ifrs-full": ("ifrs16",)}
    assert basis_coverage(result.facts, "ifrs-full") == {"checked": ["ifrs16"], "years": [2017, 2020]}
    assert basis_coverage(result.facts)["checked"] == ["asc842"]


def test_a_history_that_starts_after_the_adoption_has_no_event_to_flag():
    raw, result = world(years=(2019, 2020))
    assert detect_basis_events(raw, result.labels, result.facts, "ifrs-full") == []


@pytest.mark.parametrize("concept", ["LeaseLiabilities", "CurrentLeaseLiabilities",
                                     "NoncurrentLeaseLiabilities"])
def test_a_lease_liability_of_ifrs_16_marks_the_year_too_and_a_zero_does_not(concept):
    raw, result = world(leases=())
    raw += [inst(concept, 2018, 0), inst(concept, 2020, 7)]
    found = detect_basis_events(raw, result.labels, result.facts, "ifrs-full")
    assert [e["first_fiscal_year"] for e in found] == [2020]


def test_the_average_of_total_assets_across_the_adoption_carries_m():
    raw, result = world()
    events = detect_basis_events(raw, result.labels, result.facts, "ifrs-full")
    g = Grid(result.facts, events, CHART)
    across = g.average("avg_assets", 2019, lambda y: g.v("total_assets", y), ("total_assets",))
    after = g.average("avg_assets", 2020, lambda y: g.v("total_assets", y), ("total_assets",))
    assert across.notes == ("basis_break:ifrs16@2019",) and "M" in across.mark
    assert after.notes == ()


def test_the_esef_form_counts_as_an_annual_report_for_the_register():
    raw, result = world()
    esef = [RawFact(f.concept, f.unit, f.start, f.end, f.value, f.accession, ESEF_FORM, f.filed, f.fy, f.fp)
            for f in raw]
    [event] = detect_basis_events(esef, result.labels, result.facts, "ifrs-full")
    assert event["first_fiscal_year"] == 2019
````

En `tests/test_chart_closure.py`, sustituye:

````python
    "rou_assets": ("display", ()),
````

por:

````python
    "rou_assets": ("support", ()),  # the IFRS 16 event of basis.py names it
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_basis_ifrs.py tests/test_chart_closure.py
```

Esperado: `1 error`; el primer error: `ImportError: cannot import name 'STANDARD_EVENTS' from 'valor.basis' (<árbol>/src/valor/basis.py)`.

- [ ] **Step 3: Implementar**

En `src/valor/basis.py`, sustituye:

````python
Only what the tags show reliably is detected here: the adoption of ASC 842 (operating leases on
the balance sheet), whose first balance sheet is the first one with an operating-lease asset or
liability. The comparatives are not restated (modified retrospective), so the year before has
the old basis and the average of the two straddles the change. Other changes (ASC 606, IFRS 16,
IFRS 15) are not tagged as such and are registered by later plans.
````

por:

````python
Only what the tags show reliably is detected here, for each standard its lease event: the adoption of
ASC 842 (US GAAP: operating leases on the balance sheet) and of IFRS 16 (every lease on the balance
sheet, from 2019). The first balance sheet with a right-of-use asset or a lease liability of the new
standard is the first on the new basis, so the average of it and the year before straddles the
change. IFRS 16 moves more than the balance sheet (EBIT, finance costs and the cash flows too): the
report says so in a note on the tables whose years cross it (``report.basis_notes``). Other changes
(ASC 606, IFRS 15, IFRS 9) are not tagged as such: they are readings of the skill (``readings.py``).
````

En `src/valor/basis.py`, sustituye:

````python

# The balance lines that start to include operating leases (an asset and a liability each).
````

por:

````python
# The IFRS 16 elements (taxonomy 2017 on): they did not exist under IAS 17.
IFRS16_CONCEPTS = (
    "ifrs-full:RightofuseAssets",
    "ifrs-full:LeaseLiabilities",
    "ifrs-full:CurrentLeaseLiabilities",
    "ifrs-full:NoncurrentLeaseLiabilities",
)
EVENT_CONCEPTS = {"asc842": ASC842_CONCEPTS, "ifrs16": IFRS16_CONCEPTS}
# The events the tags can show, by accounting standard.
STANDARD_EVENTS = {"us-gaap": ("asc842",), "ifrs-full": ("ifrs16",)}

# The balance lines that start to include the leases (an asset and a liability each). IFRS 16 also
# brings the lease lines and, by the transition method, the equity.
````

En `src/valor/basis.py`, sustituye:

````python
}


def detect_basis_events(raw: list[RawFact], labels: YearLabels,
                        facts: list[Fact]) -> list[dict[str, Any]]:
    """The events found in the annual reports, only when an earlier year with a balance sheet
    exists to be compared with."""
    # a tag at zero is no lease on the balance sheet (Micron tags zeros a year early)
    tagged = [f for f in raw if f.concept in ASC842_CONCEPTS and f.start is None and f.value != 0
              and is_annual_form(f.form) and f.end in labels.annual_ends]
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


def basis_coverage(facts: list[Fact]) -> dict[str, Any]:
````

por:

````python
    "ifrs16": ("total_assets", "ppe_net", "rou_assets", "other_noncurrent_assets",
               "total_current_liabilities", "lease_current", "lease_noncurrent", "total_liabilities",
               "total_liabilities_and_equity", "equity_attrib", "total_equity"),
}


def detect_basis_events(raw: list[RawFact], labels: YearLabels, facts: list[Fact],
                        standard: str = "us-gaap") -> list[dict[str, Any]]:
    """The events found in the annual reports, only when an earlier year with a balance sheet
    exists to be compared with."""
    events = []
    for event in STANDARD_EVENTS.get(standard, ()):
        # a tag at zero is no lease on the balance sheet (Micron tags zeros a year early)
        tagged = [f for f in raw if f.concept in EVENT_CONCEPTS[event] and f.start is None
                  and f.value != 0 and is_annual_form(f.form) and f.end in labels.annual_ends]
        if not tagged:
            continue
        first = min(tagged, key=lambda f: (f.end, f.filed, f.concept))
        year = labels.label(first.end)[0]
        earlier = [f for f in facts if f.line_item == "total_assets" and f.fiscal_year < year
                   and f.value is not None]
        if not earlier:
            continue
        events.append({"id": event, "first_fiscal_year": year, "period_end": first.end.isoformat(),
                       "lines": list(BASIS_LINES[event]),
                       "evidence": f"{first.concept} first tagged at {first.end.isoformat()} in "
                                   f"{first.accession}"})
    return events


def basis_coverage(facts: list[Fact], standard: str = "us-gaap") -> dict[str, Any]:
````

En `src/valor/basis.py`, sustituye:

````python
    return {"checked": list(BASIS_LINES), "years": [years[0], years[-1]] if years else None}
````

por:

````python
    return {"checked": list(STANDARD_EVENTS.get(standard, ())),
            "years": [years[0], years[-1]] if years else None}
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_basis_ifrs.py tests/test_chart_closure.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `14 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-8`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-8"
file = "src/valor/basis.py"
old = 'STANDARD_EVENTS = {"us-gaap": ("asc842",), "ifrs-full": ("ifrs16",)}'
new = 'STANDARD_EVENTS = {"us-gaap": ("asc842",), "ifrs-full": ()}'
tests = ["tests/test_basis_ifrs.py"]
note = "the adoption of IFRS 16 is never registered: no M on an average across it"

[[mutation]]
task = "p5-8"
file = "src/valor/basis.py"
old = '''    "ifrs-full:LeaseLiabilities",
    "ifrs-full:CurrentLeaseLiabilities",'''
new = '    "ifrs-full:LeaseLiabilities",'
tests = ["tests/test_basis_ifrs.py"]
note = "a filer that tags only its current lease liability has no IFRS 16 year"

[[mutation]]
task = "p5-8"
file = "src/valor/basis.py"
old = '''        if not earlier:
            continue'''
new = '''        if False:
            continue'''
tests = ["tests/test_basis_ifrs.py"]
note = "a history that starts on the new basis gets an event it never crosses"

[[mutation]]
task = "p5-8"
file = "src/valor/basis.py"
old = '               "total_liabilities_and_equity", "equity_attrib", "total_equity"),'
new = '               "total_liabilities_and_equity"),'
tests = ["tests/test_basis_ifrs.py"]
note = "the equity an IFRS 16 transition adjusts is left out of the event"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-8
```

Esperado: 4 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 4, by error 0, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/basis.py tests/test_basis_ifrs.py tests/test_chart_closure.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(basis): the IFRS 16 adoption from the tags" -m "$TRAILERS"
```

### Task 9: NIIF 15 y NIIF 9 como lecturas citadas, y las notas de base de un emisor IFRS

La decisión 0008: «Plan 5 (IFRS) adds its basis events (IFRS 16, 15, 9) through `valor basis-reading` where the tags do not show them». NIIF 15 y NIIF 9 (2018) no se ven en las etiquetas, como ASC 606: la skill lee la política contable, la cita y el motor comprueba la cita. Además, hoy toda tabla cuyos años cruzan 2018 lleva la nota de ASC 606, también la de un emisor IFRS; esta tarea le da a un emisor IFRS sus propias notas (NIIF 15 y 9, y NIIF 16 desde el registro de la Task 8).

Decisiones fuera de la spec:

1. **`ifrs15` e `ifrs9` son eventos de lectura** (`EVENTS`), con su propio patrón de norma (`IFRS 15`, `NIIF 15`, «revenue from contracts with customers»; `IFRS 9`, `NIIF 9`, «financial instruments») y las palabras con que un emisor IFRS dice el método modificado («cumulative effect», «cumulative catch-up», «comparative information/figures/amounts were not restated», «prior period figures have not been restated», «prior periods were not restated», «not to restate», «without restating comparative…»), que no amplían lo que acepta una cita de ASC 606.
2. **Cada norma lee lo suyo** (`STANDARD_READINGS`): un emisor IFRS no lee ASC 606 ni uno de US GAAP NIIF 15 (`reading_wrong_standard`). La CLI pasa la norma de la empresa guardada.
3. **Las notas de base de las tablas dependen de la norma** (`report.basis_extra`): US GAAP, las de ASC 606 como hasta hoy (los bytes de las tablas de Apple no cambian); IFRS, la de NIIF 15 y 9 si los años cruzan 2018, lo que la skill leyó de cada una (los textos de método modificado y completo se prueban), y la de NIIF 16 si cruzan su año del registro. `report-tables` pone `basis` (norma, eventos, lecturas) en `analysis` y en `accounts`.
4. **NIIF 9 ajusta las cuentas a cobrar y el patrimonio** (`EVENT_LINES`); `trade_receivables` pasa a «support» en la tabla de cierre.
5. **El contrato de la skill gana el código** `reading_wrong_standard` (`contract.toml`), porque la prueba del contrato exige que toda orden liste los códigos que puede dar.

**Files:**
- Create: `tests/test_basis_reading_ifrs.py`
- Modify: `plugin/skills/value-analyst/contract.toml`, `src/valor/cli.py`, `src/valor/readings.py`, `src/valor/report.py`, `tests/test_chart_closure.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `readings.add_reading`, `names_method`, `basis_events_of`, `EVENTS` (Plan 4); `report.asc606_extra`, `crosses_asc606`; `cli.cmd_basis_reading`, `cmd_report_tables`.
- Produces: `readings.STANDARD_READINGS`, `STANDARDS`, `STANDARD_NAMES`, `IFRS_MODIFIED`, `EVENT_LINES`; los parámetros `event` de `names_method` y `standard` de `add_reading`; `report.IFRS_2018_NOTE`, `IFRS16_NOTE`, `IFRS_READ`, `ifrs_extra(years, basis)`, `basis_extra(years, data)`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (9 funciones de prueba nuevas)

Fichero `tests/test_basis_reading_ifrs.py`:

````python
"""IFRS 15 and IFRS 9 are readings of the skill, like ASC 606: the quotation names the standard and the
method (in an IFRS filer's words) and is in the cited filing; an IFRS filer reads no ASC 606 and a US
filer no IFRS; the tables of an IFRS filer say IFRS 15, IFRS 9 and IFRS 16 where their years cross them."""

import hashlib

import pytest

from valor.citations import Source
from valor.readings import (
    EVENT_LINES,
    STANDARD_READINGS,
    ReadingError,
    add_reading,
    basis_events_of,
    names_method,
    readings_for,
)
from valor.report import IFRS16_NOTE, IFRS_2018_NOTE, asc606_extra, basis_extra, ifrs_extra
from valor.store import Company, Store

POLICY = """Notes to the consolidated financial statements
Note 2 - Changes in accounting policies
IFRS 15 Revenue from Contracts with Customers was adopted on 1 January 2018 using the cumulative effect
method, and comparative information has not been restated.
IFRS 9 Financial Instruments was applied retrospectively; the comparative information has not been restated.
IFRS 16 Leases will be adopted in 2019 using the modified retrospective approach.
Note 3 - Revenue
"""
IFRS15 = ("IFRS 15 Revenue from Contracts with Customers was adopted on 1 January 2018 using the cumulative "
          "effect method, and comparative information has not been restated")
DOC = "529900EJEMPLOIND0044-2018-12-31-ESEF-ES-0"


@pytest.fixture
def setting(tmp_path):
    text = tmp_path / "report.txt"
    text.write_text(POLICY, encoding="utf-8")
    source = Source(DOC, "esef_report", str(text), hashlib.sha256(text.read_bytes()).hexdigest())
    store = Store(tmp_path / "valor.sqlite")
    store.upsert_company(Company("lei:X", "Ejemplo", accounting_standard="ifrs-full"))
    yield store, {DOC: source}
    store.close()


def read(store, sources, event="ifrs15", quote=IFRS15, method="modified_retrospective", **kw):
    args = dict(company_id="lei:X", event=event, first_fiscal_year=2018, method=method, document=DOC,
                section="Note 2", quote=quote, reason="read in the policy note", filed="2019-02-28",
                standard="ifrs-full")
    return add_reading(store, sources, **{**args, **kw})


def test_an_ifrs_15_reading_is_recorded_and_its_event_adjusts_the_balances(setting):
    store, sources = setting
    reading = read(store, sources)
    assert (reading.event, reading.method) == ("ifrs15", "modified_retrospective")
    [event] = basis_events_of(readings_for(store, "lei:X"))
    assert event["id"] == "ifrs15" and event["lines"] == list(EVENT_LINES["ifrs15"])
    assert "equity_attrib" in EVENT_LINES["ifrs9"] and "trade_receivables" in EVENT_LINES["ifrs9"]


def test_an_ifrs_9_reading_needs_the_name_of_its_own_standard(setting):
    store, sources = setting
    with pytest.raises(ReadingError) as caught:
        read(store, sources, event="ifrs9")  # the IFRS 15 sentence names no IFRS 9
    assert caught.value.code == "reading_quote_standard" and "IFRS 9" in str(caught.value)
    quote = ("IFRS 9 Financial Instruments was applied retrospectively; the comparative information has "
             "not been restated")
    assert read(store, sources, event="ifrs9", quote=quote).event == "ifrs9"


@pytest.mark.parametrize(("quote", "says"), [
    ("adopted using the cumulative effect method", True),
    ("applied with a cumulative catch-up adjustment", True),
    ("the comparative information has not been restated", True),
    ("without restating comparative figures", True),
    ("the modified retrospective approach was used", True),
    ("comparative information was not restated", True),
    ("The Group elected not to restate comparative information", True),
    ("Comparatives have not been restated", True),
    ("comparative amounts were not restated", True),
    ("Prior period figures have not been restated", True),
    ("Prior periods were not restated", True),
    ("prior years have not been restated", True),
    ("if the comparative information has not been restated", False),
    ("the Group did not use the cumulative effect method", False),
    ("comparative information has been restated", False),
    ("the Group did not elect not to restate comparatives", False),
])
def test_an_ifrs_filer_says_the_modified_method_in_its_own_words(quote, says):
    assert names_method(quote, "modified_retrospective", "ifrs15") is says


def test_the_ifrs_words_do_not_widen_what_an_asc_606_quotation_may_say():
    assert not names_method("the comparative information has not been restated", "modified_retrospective")


def test_an_ifrs_filer_reads_no_asc_606_and_a_us_filer_no_ifrs(setting):
    store, sources = setting
    assert STANDARD_READINGS == {"us-gaap": ("asc606",), "ifrs-full": ("ifrs15", "ifrs9")}
    with pytest.raises(ReadingError) as caught:
        read(store, sources, event="asc606")
    assert caught.value.code == "reading_wrong_standard"
    with pytest.raises(ReadingError):
        read(store, sources, standard="us-gaap")


BASIS = {"standard": "ifrs-full", "readings": {},
         "events": [{"id": "ifrs16", "first_fiscal_year": 2019,
                     "evidence": "ifrs-full:RightofuseAssets first tagged at 2019-12-31 in R2019"}]}


def test_the_tables_of_an_ifrs_filer_say_ifrs_15_9_and_16_where_their_years_cross_them():
    assert ifrs_extra([2017, 2018, 2019, 2020], BASIS) == [IFRS_2018_NOTE, IFRS16_NOTE.format(
        year=2019, evidence="ifrs-full:RightofuseAssets first tagged at 2019-12-31 in R2019")]
    assert ifrs_extra([2019, 2020], BASIS) == []  # all on the new basis
    assert ifrs_extra([2018, 2019], BASIS) == [IFRS16_NOTE.format(
        year=2019, evidence="ifrs-full:RightofuseAssets first tagged at 2019-12-31 in R2019")]


def test_a_reading_adds_what_was_read_and_never_silences_the_generic_note():
    reading = {"first_fiscal_year": 2018, "method": "not_material", "document": DOC, "section": "Note 2"}
    lines = ifrs_extra([2017, 2018], {**BASIS, "readings": {"ifrs9": reading}})
    assert lines[0] == IFRS_2018_NOTE
    assert lines[1] == (f"NIIF 9 (instrumentos financieros) adoptada en FY2018; según el informe de adopción "
                        f"({DOC}, Note 2) su efecto no fue material")
    modified = {**reading, "method": "modified_retrospective"}
    assert ifrs_extra([2017, 2018], {**BASIS, "readings": {"ifrs15": modified}})[1] == (
        f"NIIF 15 (ingresos de contratos con clientes) adoptada en FY2018 sin reexpresar los años "
        f"comparativos ({DOC}, Note 2): el efecto acumulado fue al patrimonio de apertura, así que las "
        "cifras anteriores no son comparables con las posteriores")
    full = {**reading, "method": "full_retrospective"}
    assert ifrs_extra([2017, 2018], {**BASIS, "readings": {"ifrs15": full}})[1] == (
        f"NIIF 15 (ingresos de contratos con clientes) adoptada en FY2018 por el método retrospectivo "
        f"completo ({DOC}, Note 2): el informe de adopción reexpresó sus años comparativos (R donde "
        "cambiaron); los anteriores a ellos siguen en la base antigua")


def test_a_us_gaap_filer_keeps_its_asc_606_note_and_never_an_ifrs_one():
    assert basis_extra([2017, 2018], {}) == asc606_extra([2017, 2018])
    assert basis_extra([2017, 2018], {"basis": {"standard": "us-gaap", "events": BASIS["events"]}}) == \
        asc606_extra([2017, 2018])
    assert basis_extra([2017, 2018, 2019], {"basis": BASIS})[0] == IFRS_2018_NOTE
    assert all("ASC 606" not in line for line in basis_extra([2017, 2018, 2019], {"basis": BASIS}))


def test_the_command_reads_the_standard_of_the_stored_company(tmp_path, capsys):
    import json

    from valor.cli import main
    from valor.store import Document
    text = tmp_path / "report.txt"
    text.write_text(POLICY, encoding="utf-8")
    store = Store(tmp_path / "valor.sqlite")
    store.upsert_company(Company("lei:X", "Ejemplo", accounting_standard="ifrs-full"))
    store.upsert_document(Document(url="https://filings.xbrl.org/x/report.xhtml", company_id="lei:X",
                                   kind="esef_report", raw_path=str(text), text_path=str(text),
                                   sha256=hashlib.sha256(text.read_bytes()).hexdigest(),
                                   fetched_on="2026-10-31", accession=DOC, filed="2019-02-28"))
    store.close()
    env = {"VALOR_DATA_DIR": str(tmp_path), "VALOR_OFFLINE": "1"}
    base = ["basis-reading", "lei:X", "--first-year", "2018", "--method", "modified_retrospective",
            "--document", DOC, "--section", "Note 2", "--quote", IFRS15, "--reason", "policy note"]
    assert main([*base[:2], "asc606", *base[2:]], env=env) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "reading_wrong_standard"
    assert main([*base[:2], "ifrs15", *base[2:]], env=env) == 0
    assert json.loads(capsys.readouterr().out)["event"] == "ifrs15"
````

En `tests/test_chart_closure.py`, sustituye:

````python
    "trade_receivables": ("display", ()),
````

por:

````python
    "trade_receivables": ("support", ()),  # the IFRS 9 event of readings.py names it
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_basis_reading_ifrs.py tests/test_chart_closure.py
```

Esperado: `1 error`; el primer error: `ImportError: cannot import name 'EVENT_LINES' from 'valor.readings' (<árbol>/src/valor/readings.py)`.

- [ ] **Step 3: Implementar**

En `plugin/skills/value-analyst/contract.toml`, sustituye:

````toml
errors = ["reading_unknown_document", "reading_exists", "reading_not_found", "reading_quote_standard", "reading_quote_method", "reading_filing_year", "citation_quote_not_found", "citation_quote_elsewhere", "citation_quote_too_short", "usage", "ambiguous", "not_fetched"]
````

por:

````toml
errors = ["reading_unknown_document", "reading_exists", "reading_not_found", "reading_quote_standard", "reading_quote_method", "reading_filing_year", "reading_wrong_standard", "citation_quote_not_found", "citation_quote_elsewhere", "citation_quote_too_short", "usage", "ambiguous", "not_fetched"]
````

En `src/valor/cli.py`, sustituye:

````python
BASIS_READING_USAGE = ('usage: valor basis-reading <company> asc606 --first-year <FY> --method '
````

por:

````python
BASIS_READING_USAGE = ('usage: valor basis-reading <company> asc606|ifrs15|ifrs9 --first-year <FY> --method '
````

En `src/valor/cli.py`, sustituye:

````python
                              reason=args.reason, filed=filed)
````

por:

````python
                              reason=args.reason, filed=filed,
                              standard=company.accounting_standard or "us-gaap")
````

En `src/valor/cli.py`, sustituye:

````python
        analysis["asc606"] = accounts["asc606"] = asc606
````

por:

````python
        analysis["asc606"] = accounts["asc606"] = asc606
    # which basis notes the tables carry: the standard's, with the register and the readings (Plan 5)
    analysis["basis"] = accounts["basis"] = {
        "standard": company.accounting_standard or "us-gaap",
        "events": list((company.detail or {}).get("basis_events", ())),
        "readings": {r["event"]: r for r in readings}}
````

En `src/valor/cli.py`, sustituye:

````python
                                             "(ASC 606), or `basis-reading remove <id>`")
````

por:

````python
                                             "(ASC 606, IFRS 15, IFRS 9), or `basis-reading remove <id>`")
````

En `src/valor/readings.py`, sustituye:

````python
EVENTS = {"asc606": (2017, 2019)}  # the fiscal years an adoption can fall in (early adoption: 2017)
````

por:

````python
# The fiscal years an adoption can fall in (early adoption: 2017; a year that starts in 2018 and ends in
# 2019, such as Diageo's to June, is 2019).
EVENTS = {"asc606": (2017, 2019), "ifrs15": (2017, 2019), "ifrs9": (2017, 2019)}
# Which events a company may read, by its accounting standard: an IFRS filer has no ASC 606 to read.
STANDARD_READINGS = {"us-gaap": ("asc606",), "ifrs-full": ("ifrs15", "ifrs9")}
````

En `src/valor/readings.py`, sustituye:

````python
                      r"|\brevenue\s+(?:recognition\s+)?(?:standard|guidance)\b", re.I)
````

por:

````python
                      r"|\brevenue\s+(?:recognition\s+)?(?:standard|guidance)\b", re.I)
# The words that name each standard in an IFRS filer's policy note (English or Spanish).
STANDARDS = {
    "asc606": STANDARD,
    "ifrs15": re.compile(r"\b(?:IFRS|NIIF)\s*15\b|revenue\s+from\s+contracts?\s+with\s+customers"
                         r"|ingresos\s+(?:ordinarios\s+)?procedentes\s+de\s+contratos", re.I),
    "ifrs9": re.compile(r"\b(?:IFRS|NIIF)\s*9\b|\bfinancial\s+instruments\b|instrumentos\s+financieros",
                        re.I),
}
STANDARD_NAMES = {"asc606": "the revenue standard (ASC 606, Topic 606, revenue from contracts with "
                            "customers)",
                  "ifrs15": "IFRS 15 (revenue from contracts with customers)",
                  "ifrs9": "IFRS 9 (financial instruments)"}
````

En `src/valor/readings.py`, sustituye:

````python
}
NOT_MATERIAL = re.compile(
````

por:

````python
}
# IFRS filers say the modified method in other words too: the cumulative effect at the date of initial
# application, comparatives (or prior-period figures) not restated, an election not to restate.
IFRS_MODIFIED = re.compile(
    r"\bmodified[\s-]+retrospective|\bcumulative[\s-]+(?:catch[\s-]*up|effect)\b"
    r"|\b(?:comparative\s+(?:information|figures|amounts|periods?)|comparatives"
    r"|prior[\s-]+(?:periods?|years?)(?:\s+(?:information|figures|amounts))?)"
    r"\s+(?:was|were|has|have)\s+not\s+(?:been\s+)?restated"
    r"|\bnot\s+to\s+restate\b|\bwithout\s+restating\s+(?:the\s+)?comparative", re.I)
NOT_MATERIAL = re.compile(
````

En `src/valor/readings.py`, sustituye:

````python
def names_method(quote: str, method: str) -> bool:
````

por:

````python
def names_method(quote: str, method: str, event: str = "asc606") -> bool:
````

En `src/valor/readings.py`, sustituye:

````python
    for found in METHOD_WORDS[method].finditer(quote):
````

por:

````python
    words = IFRS_MODIFIED if (event != "asc606" and method == "modified_retrospective") \
        else METHOD_WORDS[method]
    for found in words.finditer(quote):
````

En `src/valor/readings.py`, sustituye:

````python
                "total_equity")
````

por:

````python
                "total_equity")
# IFRS 15 adjusts the same balances; IFRS 9 the receivables (expected credit losses) and the equity.
EVENT_LINES = {"asc606": ASC606_LINES, "ifrs15": ASC606_LINES,
               "ifrs9": ("total_assets", "trade_receivables", "total_current_assets", "equity_attrib",
                         "total_equity")}
````

En `src/valor/readings.py`, sustituye:

````python
                reason: str, filed: str | None = None, now: datetime | None = None) -> BasisReading:
    """Record a reading after checking its quotation against the stored filing it cites."""
    if event not in EVENTS:
        raise ReadingError("usage", f"unknown event {event!r}: one of {', '.join(EVENTS)}")
````

por:

````python
                reason: str, filed: str | None = None, now: datetime | None = None,
                standard: str = "us-gaap") -> BasisReading:
    """Record a reading after checking its quotation against the stored filing it cites."""
    if event not in EVENTS:
        raise ReadingError("usage", f"unknown event {event!r}: one of {', '.join(EVENTS)}")
    if event not in STANDARD_READINGS.get(standard, ()):
        raise ReadingError("reading_wrong_standard", f"{event} is not a change of {standard}: read one of "
                           f"{', '.join(STANDARD_READINGS.get(standard, ())) or 'none'}")
````

En `src/valor/readings.py`, sustituye:

````python
    if not STANDARD.search(quote):
        raise ReadingError("reading_quote_standard", "the quotation does not name the revenue standard "
                           "(ASC 606, Topic 606, revenue from contracts with customers): quote the "
                           "sentence that says which standard it is about")
    if not names_method(quote, method):
````

por:

````python
    if not STANDARDS[event].search(quote):
        raise ReadingError("reading_quote_standard", f"the quotation does not name {STANDARD_NAMES[event]}: "
                           "quote the sentence that says which standard it is about")
    if not names_method(quote, method, event):
````

En `src/valor/readings.py`, sustituye:

````python
    return [{"id": r.event, "first_fiscal_year": r.first_fiscal_year, "lines": list(ASC606_LINES),
````

por:

````python
    return [{"id": r.event, "first_fiscal_year": r.first_fiscal_year, "lines": list(EVENT_LINES[r.event]),
````

En `src/valor/report.py`, sustituye:

````python
    return [ASC606_NOTE, read]
````

por:

````python
    return [ASC606_NOTE, read]


# The basis notes of an IFRS filer (Plan 5): IFRS 15 and IFRS 9 came in 2018, IFRS 16 when the tags
# show it (``basis.py``).
IFRS_2018_NOTE = ("NIIF 15 (ingresos de contratos con clientes) y NIIF 9 (instrumentos financieros), 2018: "
                  "los años cruzan esas adopciones; los ingresos, las cuentas a cobrar y el patrimonio, y lo "
                  "que se calcula con ellos, pueden no ser comparables entre antes y después")
IFRS16_NOTE = ("NIIF 16 (arrendamientos) desde FY{year} ({evidence}): los años cruzan esa adopción; el EBIT, "
               "los gastos financieros, los flujos de explotación y de financiación y la deuda con "
               "arrendamientos no son comparables entre antes y después")
IFRS_NAMES = {"ifrs15": "NIIF 15 (ingresos de contratos con clientes)",
              "ifrs9": "NIIF 9 (instrumentos financieros)"}
IFRS_READ = {
    "modified_retrospective": ("{name} adoptada en FY{year} sin reexpresar los años comparativos "
                               "({document}, {section}): el efecto acumulado fue al patrimonio de apertura, "
                               "así que las cifras anteriores no son comparables con las posteriores"),
    "full_retrospective": ("{name} adoptada en FY{year} por el método retrospectivo completo ({document}, "
                           "{section}): el informe de adopción reexpresó sus años comparativos (R donde "
                           "cambiaron); los anteriores a ellos siguen en la base antigua"),
    "not_material": ("{name} adoptada en FY{year}; según el informe de adopción ({document}, {section}) su "
                     "efecto no fue material"),
}


def ifrs_extra(years: Iterable[int], basis: dict[str, Any]) -> list[str]:
    """The basis lines of an IFRS filer's table whose years cross a change: IFRS 15 and IFRS 9 (2018,
    and what the skill read of each), and IFRS 16 from the register."""
    found = list(years)
    out = [IFRS_2018_NOTE] if crosses_asc606(found) else []
    for event in ("ifrs15", "ifrs9"):
        reading = (basis.get("readings") or {}).get(event)
        if reading is not None and crosses_asc606(found, int(reading["first_fiscal_year"])):
            out.append(IFRS_READ[reading["method"]].format(
                name=IFRS_NAMES[event], year=reading["first_fiscal_year"],
                document=clean(reading["document"]), section=clean(reading["section"])))
    for event in basis.get("events") or ():
        if event.get("id") == "ifrs16" and crosses_asc606(found, int(event["first_fiscal_year"])):
            out.append(IFRS16_NOTE.format(year=event["first_fiscal_year"],
                                          evidence=clean(event.get("evidence", ""))))
    return out


def basis_extra(years: Iterable[int], data: dict[str, Any]) -> list[str]:
    """The basis lines of a table: a US GAAP filer's are the ASC 606 ones (unchanged), an IFRS filer's
    are ``ifrs_extra``. ``data`` is ``analysis`` or ``accounts``, with ``basis`` set by report-tables."""
    basis = data.get("basis") or {}
    if basis.get("standard", "us-gaap") == "us-gaap":
        return asc606_extra(years, data.get("asc606"))
    return ifrs_extra(years, basis)
````

En `src/valor/report.py`, sustituye:

````python
             *_balance_lines(ev_based), *asc606_extra(years, analysis.get("asc606"))]
````

por:

````python
             *_balance_lines(ev_based), *basis_extra(years, analysis)]
````

En `src/valor/report.py`, sustituye:

````python
            extra += asc606_extra((int(y) for y in years), accounts.get("asc606"))
````

por:

````python
            extra += basis_extra((int(y) for y in years), accounts)
````

En `src/valor/report.py`, sustituye:

````python
            extra += asc606_extra((int(y) for y in years), analysis.get("asc606"))
````

por:

````python
            extra += basis_extra((int(y) for y in years), analysis)
````

En `src/valor/report.py`, sustituye:

````python
                 [STDEV_NOTE, *asc606_extra(years, analysis.get("asc606"))])
````

por:

````python
                 [STDEV_NOTE, *basis_extra(years, analysis)])
````

En `src/valor/report.py`, sustituye:

````python
             *asc606_extra(years, analysis.get("asc606"))]
````

por:

````python
             *basis_extra(years, analysis)]
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_basis_reading_ifrs.py tests/test_chart_closure.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `30 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-9`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-9"
file = "src/valor/readings.py"
old = '    r"|prior[\s-]+(?:periods?|years?)(?:\s+(?:information|figures|amounts))?)"'
new = '    r"|prior[\s-]+(?:period|year)\s+(?:information|figures|amounts))"'
tests = ["tests/test_basis_reading_ifrs.py"]
note = "an IFRS filer that says its prior periods were not restated is not read as modified"

[[mutation]]
task = "p5-9"
file = "src/valor/readings.py"
old = '    if event not in STANDARD_READINGS.get(standard, ()):'
new = '    if False:'
tests = ["tests/test_basis_reading_ifrs.py"]
note = "an IFRS filer records a reading of ASC 606"

[[mutation]]
task = "p5-9"
file = "src/valor/readings.py"
old = '    if not STANDARDS[event].search(quote):'
new = '    if not STANDARD.search(quote):'
tests = ["tests/test_basis_reading_ifrs.py"]
note = "an IFRS 9 reading backed by a sentence about IFRS 15"

[[mutation]]
task = "p5-9"
file = "src/valor/readings.py"
old = '''    words = IFRS_MODIFIED if (event != "asc606" and method == "modified_retrospective") \
        else METHOD_WORDS[method]'''
new = '    words = METHOD_WORDS[method]'
tests = ["tests/test_basis_reading_ifrs.py"]
note = "an IFRS filer's own words for the modified method are refused"

[[mutation]]
task = "p5-9"
file = "src/valor/readings.py"
old = '    words = IFRS_MODIFIED if (event != "asc606" and method == "modified_retrospective") \'
new = '    words = IFRS_MODIFIED if (method == "modified_retrospective") \'
tests = ["tests/test_basis_reading_ifrs.py"]
note = "the IFRS words widen what an ASC 606 quotation may say"

[[mutation]]
task = "p5-9"
file = "src/valor/report.py"
old = '    if basis.get("standard", "us-gaap") == "us-gaap":'
new = '    if True:'
tests = ["tests/test_basis_reading_ifrs.py"]
note = "an IFRS filer's tables carry the ASC 606 note"

[[mutation]]
task = "p5-9"
file = "src/valor/report.py"
old = '        if event.get("id") == "ifrs16" and crosses_asc606(found, int(event["first_fiscal_year"])):'
new = '        if event.get("id") == "ifrs16":'
tests = ["tests/test_basis_reading_ifrs.py"]
note = "the IFRS 16 note on a table whose years are all on the new basis"

[[mutation]]
task = "p5-9"
file = "src/valor/cli.py"
old = '                              standard=company.accounting_standard or "us-gaap")'
new = '                              standard="us-gaap")'
tests = ["tests/test_basis_reading_ifrs.py"]
note = "the command reads every company as a US GAAP filer"

[[mutation]]
task = "p5-9"
file = "src/valor/readings.py"
old = '    r"|\bnot\s+to\s+restate\b|\bwithout'
new = '    r"|\bwithout'
tests = ["tests/test_basis_reading_ifrs.py"]
note = "an IFRS filer that elected not to restate is refused the modified method"

[[mutation]]
task = "p5-9"
file = "src/valor/report.py"
old = '    "modified_retrospective": ("{name} adoptada en FY{year} sin reexpresar los años comparativos "'
new = '    "modified_retrospective": ("{name} adoptada en FY{year} reexpresando los años comparativos "'
tests = ["tests/test_basis_reading_ifrs.py"]
note = "the note of a modified IFRS 15 adoption says the comparatives were restated"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-9
```

Esperado: 10 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 10, by error 0, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add plugin/skills/value-analyst/contract.toml src/valor/cli.py src/valor/readings.py src/valor/report.py tests/test_basis_reading_ifrs.py tests/test_chart_closure.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(readings): IFRS 15 and IFRS 9 readings, and the basis notes of an IFRS filer" -m "$TRAILERS"
```

### Task 10: El almacén: la prueba de cada hueco y la búsqueda por LEI o ISIN (migración 4)

Una extensión ESEF sin mapear tiene que llegar a `valor gaps` con su etiqueta, su definición y su ancla (Task 5), y la tabla `gap` no tiene dónde guardarlas. Esta tarea añade la columna `detail` con la migración 4 (las migraciones solo se añaden, nunca se editan) y deja buscar una empresa por su LEI o su ISIN, como ya se busca por CIK o ticker.

Decisiones fuera de la spec:

1. **`gap.detail`** es JSON, `{}` para los huecos de la SEC (sus extensiones no dicen nada de sí mismas aquí); una base del Plan 4 se actualiza con sus huecos intactos.
2. **LEI e ISIN se comparan en mayúsculas y sin espacios**; el `company_id` exacto gana si coincide.
3. **Las pruebas de versión de esquema suben un número** (`tests/test_store.py`: 3 → 4, y la migración de prueba 4 → 5).

**Files:**
- Create: `tests/test_store_esef.py`
- Modify: `src/valor/store.py`, `tests/test_store.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Store`, `MIGRATIONS`, `replace_gaps`, `gaps`, `company` (Plan 1).
- Produces: `store.SCHEMA_V4`; `replace_gaps` guarda `detail`; `gaps` lo devuelve como objeto; `company(ref)` busca también por `lei` e `isin`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (3 funciones de prueba nuevas)

En `tests/test_store.py`, sustituye:

````python
    assert s.schema_version == len(store_module.MIGRATIONS) == 3
````

por:

````python
    assert s.schema_version == len(store_module.MIGRATIONS) == 4
````

En `tests/test_store.py`, sustituye:

````python
    assert upgraded.schema_version == 4
````

por:

````python
    assert upgraded.schema_version == 5
````

En `tests/test_store.py`, sustituye:

````python
    assert Store(path).schema_version == 4  # and a second open does not migrate again
````

por:

````python
    assert Store(path).schema_version == 5  # and a second open does not migrate again
````

En `tests/test_store.py`, sustituye:

````python
    assert reopened.schema_version == 4
````

por:

````python
    assert reopened.schema_version == 5
````

Fichero `tests/test_store_esef.py`:

````python
"""The store of Plan 5: a gap keeps what an ESEF extension says of itself, a database of Plan 4 is
upgraded with its gaps intact, and a company is found by its LEI or its ISIN."""

import sqlite3

from valor import store as store_module
from valor.store import Company, Store

GAP = {"concept": "ejm:NetSales", "period_end": "2025-12-31", "period_start": "2025-01-01",
       "value": "9", "unit": "EUR", "document": "R2025", "reason": "no_mapping"}


def test_a_gap_keeps_the_label_definition_and_anchor_of_its_extension(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company("lei:X", "Ejemplo"))
    evidence = {"label": "Net sales", "definition": None,
                "anchors": [{"concept": "ifrs-full:Revenue", "relation": "narrower_than"}]}
    s.replace_gaps("lei:X", [{**GAP, "detail": evidence}, {**GAP, "concept": "ejm:Other"}])
    found = {g["concept"]: g["detail"] for g in s.gaps("lei:X")}
    assert found == {"ejm:NetSales": evidence, "ejm:Other": {}}
    s.close()


def test_a_database_of_plan_4_is_upgraded_and_its_gaps_get_an_empty_detail(tmp_path, monkeypatch):
    path = tmp_path / "plan4.sqlite"
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:3])
    old = Store(path)
    old.upsert_company(Company("sec:1", "Old Co", cik="1"))
    old.conn.execute("INSERT INTO gap VALUES ('sec:1','acme:X','2024-12-31',NULL,'1','USD','a','no_mapping')")
    old.conn.commit()
    old.close()
    monkeypatch.undo()
    new = Store(path)
    assert new.schema_version == 4
    assert [g["detail"] for g in new.gaps("sec:1")] == [{}]
    new.close()
    assert sqlite3.connect(path).execute("PRAGMA user_version").fetchone()[0] == 4


def test_a_company_is_found_by_its_lei_or_its_isin_in_any_case(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company("lei:529900EJEMPLOIND0044", "Ejemplo", lei="529900EJEMPLOIND0044",
                             isin="ES0000EJEMP5"))
    s.upsert_company(Company("sec:1", "Other", cik="1", ticker="OTH"))
    for ref in ("529900EJEMPLOIND0044", "529900ejemploind0044", "ES0000EJEMP5", " es0000ejemp5 ",
                "lei:529900EJEMPLOIND0044"):
        assert s.company(ref).name == "Ejemplo", ref
    assert s.company("OTH").name == "Other" and s.company("ES0000EJEMP4") is None
    s.close()
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_store.py tests/test_store_esef.py
```

Esperado: `6 failed, 33 passed`; el primer error: `AssertionError: assert 3 == 4`.

- [ ] **Step 3: Implementar**

En `src/valor/store.py`, sustituye:

````python
MIGRATIONS: list[str] = [SCHEMA_V1, SCHEMA_V2, SCHEMA_V3]
````

por:

````python
# Plan 5: what an unmapped extension of an ESEF report says of itself (its label, its definition and
# the IFRS element it is anchored to), kept with its gap as the evidence of an override.
SCHEMA_V4 = """
ALTER TABLE gap ADD COLUMN detail TEXT NOT NULL DEFAULT '{}';
"""

MIGRATIONS: list[str] = [SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4]
````

En `src/valor/store.py`, sustituye:

````python
        it) or ticker. A ticker is compared the
        way the SEC adapter compares it (``BRK.B``, ``brk b`` and ``BRK-B`` are one), against every
        ticker the company has, so a name that fetched a company also finds it afterwards."""
        cik = ref.zfill(10) if ref.isdigit() else ref
        row = self.conn.execute("SELECT * FROM company WHERE company_id = ? OR cik = ?",
                                (ref, cik)).fetchone()
````

por:

````python
        it), LEI or ISIN (Plan 5) or ticker. A ticker is compared the
        way the SEC adapter compares it (``BRK.B``, ``brk b`` and ``BRK-B`` are one), against every
        ticker the company has, so a name that fetched a company also finds it afterwards."""
        cik = ref.zfill(10) if ref.isdigit() else ref
        code = ref.strip().upper()
        row = self.conn.execute(
            "SELECT * FROM company WHERE company_id = ? OR cik = ? OR lei = ? OR isin = ? "
            "ORDER BY company_id = ? DESC LIMIT 1", (ref, cik, code, code, ref)).fetchone()
````

En `src/valor/store.py`, sustituye:

````python
                 format(Decimal(g["value"]), "f"), g.get("unit"), g["document"], g["reason"]) for g in gaps]
````

por:

````python
                 format(Decimal(g["value"]), "f"), g.get("unit"), g["document"], g["reason"],
                 json.dumps(g.get("detail") or {}, sort_keys=True)) for g in gaps]
````

En `src/valor/store.py`, sustituye:

````python
                       value, unit, document, reason) VALUES (?,?,?,?,?,?,?,?)""",
````

por:

````python
                       value, unit, document, reason, detail) VALUES (?,?,?,?,?,?,?,?,?)""",
````

En `src/valor/store.py`, sustituye:

````python
        rows = self.conn.execute(
            "SELECT * FROM gap WHERE company_id = ? ORDER BY concept, period_end", (company_id,)
        ).fetchall()
        return [dict(r) for r in rows]
````

por:

````python
        """The unmapped extensions, each with its ``detail`` (an ESEF extension's label, definition
        and anchors; empty for a SEC filing, whose extensions say nothing of themselves here)."""
        rows = self.conn.execute(
            "SELECT * FROM gap WHERE company_id = ? ORDER BY concept, period_end", (company_id,)
        ).fetchall()
        return [{**dict(r), "detail": json.loads(r["detail"])} for r in rows]
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_store.py tests/test_store_esef.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `39 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-10`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-10"
file = "src/valor/store.py"
old = '        return [{**dict(r), "detail": json.loads(r["detail"])} for r in rows]'
new = '        return [dict(r) for r in rows]'
tests = ["tests/test_store_esef.py"]
note = "the evidence of a gap is returned as a JSON string"

[[mutation]]
task = "p5-10"
file = "src/valor/store.py"
old = '                 json.dumps(g.get("detail") or {}, sort_keys=True)) for g in gaps]'
new = '                 json.dumps({}, sort_keys=True)) for g in gaps]'
tests = ["tests/test_store_esef.py"]
note = "the anchor of an extension is lost when its gap is stored"

[[mutation]]
task = "p5-10"
file = "src/valor/store.py"
old = '            "SELECT * FROM company WHERE company_id = ? OR cik = ? OR lei = ? OR isin = ? "'
new = '            "SELECT * FROM company WHERE company_id = ? OR cik = ? OR lei = ? OR name = ? "'
tests = ["tests/test_store_esef.py"]
note = "a company is not found by its ISIN"

[[mutation]]
task = "p5-10"
file = "src/valor/store.py"
old = '        code = ref.strip().upper()'
new = '        code = ref'
tests = ["tests/test_store_esef.py"]
note = "an LEI typed in lower case finds nothing"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-10
```

Esperado: 4 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 2, by error 2, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/store.py tests/test_store.py tests/test_store_esef.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(store): the evidence of a gap and the lookup by LEI or ISIN (migration 4)" -m "$TRAILERS"
```

### Task 11: `fetch_esef`: el pipeline de una empresa ESEF

Esta tarea une las anteriores: lee todos los informes del registro, elige uno por ejercicio, comprueba que no es financiera, normaliza con el mapeo IFRS (con `note_only`), marca como conflicto lo que los gemelos dan distinto, pasa las identidades contables, deriva lo derivable, guarda los huecos con su prueba del paquete y el XHTML del informe para las citas, todo en una transacción: un `fetch` que falla deja el almacén y los documentos como estaban. Se prueba sobre un registro congelado inventado (`seed_esef_world`): tres ejercicios, dos gemelos que discrepan en un ingreso financiero, una reexpresión y un informe solo de la matriz.

Decisiones fuera de la spec:

1. **La empresa ESEF es `lei:<LEI>`**, con `accounting_standard = "ifrs-full"`, `lei`, `isin` y `ticker` (el de la bolsa, que solo nombra la nota) y `detail.source = "esef_xbrl"`; sus cifras se guardan con la fuente `esef_xbrl`.
2. **Un segundo `fetch` conserva lo que el primero recibió**: el nombre, el ticker, el ISIN y el enlace al 20-F (`detail.sources`) que no se le vuelvan a dar.
3. **Un LEI que el registro no lista es `NotIndexed`** («source_unavailable:not_indexed»: la skill va al OAM nacional, spec), y uno sin ningún consolidado legible es `NoAnnualReports`.
4. **Gemelos que discrepan**: la cifra del informe ganador cuyo concepto y periodo el gemelo da con otro valor es `conflict:twins` con los dos valores y sus informes; el resto del informe sigue oficial.
5. **Lo que no se pudo leer se dice** en `extension_scan` (el nombre del informe de la SEC, por simetría): cada informe, su paquete (`<id>:package`) y su XHTML (`<id>:report`), `ok` o el motivo.
6. **Sin recuento de portada**: un informe ESEF no tiene `dei:EntityCommonStockSharesOutstanding`; `cover_count` es `not_available` y la capitalización bursátil sale sin valor hasta que haya otra fuente (Plan 7).

**Files:**
- Create: `src/valor/esef/pipeline.py`, `tests/test_esef_pipeline.py`
- Modify: `tests/esef_support.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `EsefClient`, `choose_reports`, `absolute`, `NOT_INDEXED` (Task 4); `read_report` (Task 3); `read_package` (Task 5); el final de `tests/esef_support.py` que deja la Task 6; `financial_kind` (Task 7); `note_only_lines` (Task 1); `normalise`, `check_integrity`, `derive`, `extension_gaps`, `store_document`, `overrides_for`, `override_effects`; `detect_basis_events`, `basis_coverage` (Task 8); `pipeline._passed`, `_remove_created`, `OutOfScope`, `NoAnnualReports`; `Store.replace_gaps` con `detail` (Task 10).
- Produces: `esef.pipeline.fetch_esef(store, client, fetcher, docs_dir, chart, mapping, lei, *, name, isin, ticker, years, fetched_on) -> EsefFetchReport`, `NotIndexed`, `TWIN_CONFLICT`; en `tests/esef_support.py`: `SEPARATE`, `REPORT_TEXT`, `leases`, `package_zip`, `seed_esef_world`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (13 funciones de prueba nuevas)

En `tests/esef_support.py`, sustituye:

````python
    return [{"type": "isins", "attributes": {"lei": LEI, "isin": isin}} for isin in isins]
````

por:

````python
    return [{"type": "isins", "attributes": {"lei": LEI, "isin": isin}} for isin in isins]


SEPARATE = {"ifrs-full:ConsolidatedAndSeparateFinancialStatementsAxis": "ifrs-full:SeparateMember"}
REPORT_TEXT = """<html><body>
<h1>Informe anual 2025</h1>
<h2>Note 2 - Accounting policies</h2>
<p>IFRS 16 Leases has been applied since 1 January 2019 using the modified retrospective approach.</p>
<h2>Note 9 - Net sales</h2>
<p>Net sales are presented net of sales taxes and excise duties.</p>
</body></html>"""


def leases(fy: int) -> list[dict]:
    """IFRS 16 lines and the costs of a lessee for fiscal year ``fy`` (millions)."""
    start, end = year(fy)
    m = 10**6
    return [fact("ifrs-full:CurrentLeaseLiabilities", 50 * m, end),
            fact("ifrs-full:NoncurrentLeaseLiabilities", 200 * m, end),
            fact("ifrs-full:RightofuseAssets", 240 * m, end),
            fact("ifrs-full:PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities", 45 * m, end,
                 start=start),
            fact("ifrs-full:FinanceCosts", 30 * m, end, start=start),
            fact("ifrs-full:PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities", 60 * m, end,
                 start=start),
            fact("ifrs-full:PropertyPlantAndEquipment", 700 * m, end),
            fact("ejm:NetSales", 950 * m, end, start=start)]


def package_zip(fy: int) -> bytes:
    """The report package of fiscal year ``fy``: its extension schema, labels and anchors."""
    import io
    import zipfile
    ns = NAMESPACES["ejm"]
    xsd = (f'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" targetNamespace="{ns}">'
           '<xs:element id="ejm_NetSales" name="NetSales"/></xs:schema>')
    ifrs = "https://xbrl.ifrs.org/taxonomy/2022-03-24/full_ifrs/full_ifrs-cor_2022-03-24.xsd"
    link = ('<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" '
            'xmlns:xlink="http://www.w3.org/1999/xlink">{}</link:linkbase>')
    definition = link.format(
        '<link:definitionLink xlink:type="extended">'
        f'<link:loc xlink:href="{ifrs}#ifrs-full_Revenue" xlink:label="a"/>'
        f'<link:loc xlink:href="ejm-{fy}-12-31.xsd#ejm_NetSales" xlink:label="b"/>'
        '<link:definitionArc xlink:arcrole="http://www.esma.europa.eu/xbrl/esef/arcrole/wider-narrower" '
        'xlink:from="a" xlink:to="b"/></link:definitionLink>')
    labels = link.format(
        '<link:labelLink xlink:type="extended">'
        f'<link:loc xlink:href="ejm-{fy}-12-31.xsd#ejm_NetSales" xlink:label="b"/>'
        '<link:label xlink:label="l" xlink:role="http://www.xbrl.org/2003/role/label" '
        'xml:lang="en">Net sales</link:label><link:labelArc xlink:from="b" xlink:to="l"/>'
        '</link:labelLink>')
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        root = f"ejm-{fy}-12-31/www.ejemplo-industrial.example/"
        archive.writestr(root + f"ejm-{fy}-12-31.xsd", xsd)
        archive.writestr(root + f"ejm-{fy}-12-31_def.xml", definition)
        archive.writestr(root + f"ejm-{fy}-12-31_lab-en.xml", labels)
        archive.writestr(f"ejm-{fy}-12-31/reports/ejm-{fy}-12-31.xhtml", REPORT_TEXT)
    return out.getvalue()


def seed_esef_world(cache_dir, fetched_on: str = "2026-10-31") -> dict:
    """A frozen register for the invented company: FY2023, FY2024 and FY2025 (an English original and
    its Spanish twin, which disagrees on the finance income), and a parent-only report of FY2025 that
    must be left out. FY2025 restates the revenue of FY2024 (880 -> 900). Returns the filing ids."""
    from valor.esef.client import BASE, URL_FILINGS
    from valor.http import seed_cache
    m = 10**6
    items, ids = [], {}
    start25, end25 = year(2025)
    income = lambda v: fact("ifrs-full:FinanceIncome", v * m, end25, start=start25)  # noqa: E731
    reports = {
        (2023, 0, "ES"): statements(2023, revenue=800, assets=4600, comparative={"revenue": 700,
                                                                                 "assets": 4400}),
        (2024, 0, "ES"): statements(2024, revenue=880, assets=4800, comparative={"revenue": 800,
                                                                                 "assets": 4600},
                                    extra=leases(2024)),
        (2025, 0, "ES"): statements(2025, revenue=1000, assets=5000, comparative={"revenue": 900,
                                                                                  "assets": 4800},
                                    extra=[*leases(2025), income(12)]),
        (2025, 1, "ES"): statements(2025, revenue=1000, assets=5000, comparative={"revenue": 900,
                                                                                  "assets": 4800},
                                    extra=[*leases(2025), income(13)]),
        (2025, 2, "ES"): [fact("ifrs-full:Revenue", 10 * m, end25, start=start25, **SEPARATE),
                          fact("ifrs-full:Assets", 90 * m, end25, **SEPARATE)],
    }
    for (fy, variant, country), facts in reports.items():
        item = filing_item(date(fy, 12, 31), country=country, variant=variant,
                           date_added=f"{fy + 1}-03-1{variant} 09:00:00")
        items.append(item)
        a = item["attributes"]
        ids[(fy, variant)] = a["fxo_id"]
        seed_cache(cache_dir, BASE + a["json_url"], xbrl_json(facts), fetched_on)
        seed_cache(cache_dir, BASE + a["report_url"], REPORT_TEXT.encode(), fetched_on)
        seed_cache(cache_dir, BASE + a["package_url"], package_zip(fy), fetched_on)
    seed_cache(cache_dir, URL_FILINGS.format(lei=LEI), page(items), fetched_on)
    return ids
````

Fichero `tests/test_esef_pipeline.py`:

````python
"""``fetch_esef`` on a frozen register: one consolidated report per year, the twins compared (a
disagreement is a conflict with both values), the parent-only report left out, the IFRS figures
stored with their report and concept, the note-only lines named, the extensions listed with their
anchors, the XHTML report stored for citations, and a failed fetch leaving the store as it was."""

from datetime import date
from decimal import Decimal

import pytest
from esef_support import LEI, fact, filing_item, page, seed_esef_world, statements, xbrl_json, year

from valor.chart import load_ifrs
from valor.esef.client import BASE, URL_FILINGS, EsefClient
from valor.esef.pipeline import TWIN_CONFLICT, NotIndexed, fetch_esef
from valor.http import CachedFetcher, seed_cache
from valor.model import NOTE_ONLY, Flag, Source, Status
from valor.pipeline import NoAnnualReports, OutOfScope
from valor.store import Store

CHART, MAPPING = load_ifrs()
M = Decimal(10**6)


def run(tmp_path, **kw):
    cache = tmp_path / "cache"
    ids = seed_esef_world(cache)
    fetcher = CachedFetcher(cache, offline=True)
    store = Store(tmp_path / "valor.sqlite")
    report = fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "documents", CHART, MAPPING, LEI,
                        name="EJEMPLO INDUSTRIAL, S.A.", fetched_on=date(2026, 10, 31), **kw)
    return store, report, ids


def cells(store):
    return {(f.line_item, f.fiscal_year): f for f in store.facts(f"lei:{LEI}")}


def test_one_report_per_year_and_the_parent_only_one_left_out(tmp_path):
    store, report, ids = run(tmp_path)
    assert report.fiscal_years[-3:] == [2023, 2024, 2025] and report.source == "esef_xbrl"
    assert report.reports["2025"]["filing"] == ids[(2025, 1)]
    assert report.reports["2025"]["twins"] == [ids[(2025, 0)]]
    assert report.ignored == [{"filing": ids[(2025, 2)], "why": "parent_only"}]
    assert any(n == f"filing {ids[(2025, 2)]} left out: parent_only" for n in report.notes)


def test_the_figures_are_ifrs_ones_with_their_report_and_concept(tmp_path):
    store, report, ids = run(tmp_path)
    c = cells(store)
    revenue = c[("revenue", 2025)]
    assert (revenue.value, revenue.status, revenue.source) == (1000 * M, Status.OFFICIAL, Source.ESEF_XBRL)
    assert (revenue.document, revenue.concept) == (ids[(2025, 1)], "ifrs-full:Revenue")
    assert c[("lease_principal_paid", 2025)].value == -45 * M  # a payment, stored negative
    assert c[("interest_expense_debt", 2025)].concept == "ifrs-full:FinanceCosts"
    assert Flag.JUDGEMENT in c[("interest_expense_debt", 2025)].flags


def test_a_comparative_restated_by_the_next_report_is_restated(tmp_path):
    store, _, ids = run(tmp_path)
    revenue = cells(store)[("revenue", 2024)]
    assert revenue.value == 900 * M and Flag.RESTATED in revenue.flags
    assert revenue.detail["original_document"] == ids[(2024, 0)]


def test_twins_that_disagree_make_that_figure_a_conflict_with_both_values(tmp_path):
    store, report, ids = run(tmp_path)
    income = cells(store)[("finance_income", 2025)]
    assert (income.status, income.reason, income.value) == (Status.CONFLICT, TWIN_CONFLICT, None)
    assert {a["document"]: a["value"] for a in income.detail["alternatives"]} == {
        ids[(2025, 0)]: "12000000", ids[(2025, 1)]: "13000000"}
    assert report.reports["2025"]["disagreements"] == 1
    assert cells(store)[("revenue", 2025)].status == Status.OFFICIAL  # the rest of the twin agrees


def test_a_line_the_esef_report_gives_only_in_a_note_is_note_only(tmp_path):
    store, _, _ = run(tmp_path)
    c = cells(store)
    assert (c[("lease_interest", 2025)].status, c[("lease_interest", 2025)].reason) == (
        Status.MISSING, NOTE_ONLY)
    assert c[("goodwill", 2025)].reason == "not_tagged"


def test_the_balance_identity_is_checked_on_esef_figures(tmp_path):
    store, report, _ = run(tmp_path)
    company = store.company(LEI)
    assert set(range(2023, 2026)) <= set(company.detail["integrity_passed"]["bs_balance"])
    assert report.inconsistent_years == []


def test_an_unmapped_extension_is_a_gap_with_its_label_and_ifrs_anchor(tmp_path):
    store, _, ids = run(tmp_path)
    gaps = [g for g in store.gaps(f"lei:{LEI}") if g["document"] == ids[(2025, 1)]]
    assert [g["concept"] for g in gaps] == ["ejm:NetSales"]
    assert gaps[0]["detail"] == {"label": "Net sales", "definition": None,
                                 "anchors": [{"concept": "ifrs-full:Revenue", "relation": "narrower_than"}]}


def test_the_company_is_an_ifrs_filer_found_by_its_lei_with_its_reports_stored(tmp_path):
    store, report, ids = run(tmp_path, isin="ES0000EJEMP5", ticker="EJM")
    company = store.company("ES0000EJEMP5")
    assert (company.company_id, company.lei, company.accounting_standard, company.currency) == (
        f"lei:{LEI}", LEI, "ifrs-full", "EUR")
    assert company.detail["mapping_version"] == MAPPING.version
    assert company.detail["esef"]["reports"]["2025"]["filing"] == ids[(2025, 1)]
    docs = store.documents(f"lei:{LEI}", kind="esef_report")
    assert [d.accession for d in docs][-1] == ids[(2025, 1)] and report.documents == 3
    assert "Net sales are presented net of sales taxes" in open(docs[-1].text_path, encoding="utf-8").read()


def test_a_company_the_register_does_not_list_is_not_indexed_never_empty(tmp_path):
    cache = tmp_path / "cache"
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page([]), "2026-10-31")
    fetcher = CachedFetcher(cache, offline=True)
    with pytest.raises(NotIndexed, match="not_indexed"):
        fetch_esef(Store(tmp_path / "v.sqlite"), EsefClient(fetcher), fetcher, tmp_path / "d", CHART, MAPPING,
                   LEI)


def _register(tmp_path, facts):
    cache = tmp_path / "cache"
    item = filing_item(date(2025, 12, 31))
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page([item]), "2026-10-31")
    seed_cache(cache, BASE + item["attributes"]["json_url"], xbrl_json(facts), "2026-10-31")
    fetcher = CachedFetcher(cache, offline=True)
    return fetcher


def test_a_bank_is_out_of_scope_and_the_store_stays_empty(tmp_path):
    _, end = year(2025)
    fetcher = _register(tmp_path, statements(2025, revenue=1, assets=10,
                                             extra=[fact("ifrs-full:DepositsFromCustomers", 5, end)]))
    store = Store(tmp_path / "v.sqlite")
    with pytest.raises(OutOfScope, match="financial company"):
        fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "d", CHART, MAPPING, LEI)
    assert store.companies() == []


def test_a_register_with_only_unreadable_reports_has_no_annual_report(tmp_path):
    fetcher = _register(tmp_path, [fact("ifrs-full:Assets", 1, date(2025, 12, 31))])
    with pytest.raises(NoAnnualReports, match="no_annual_period"):
        fetch_esef(Store(tmp_path / "v.sqlite"), EsefClient(fetcher), fetcher, tmp_path / "d", CHART,
                   MAPPING, LEI)


def test_a_fetch_that_fails_half_way_leaves_the_store_and_the_documents_as_they_were(tmp_path, monkeypatch):
    store, _, _ = run(tmp_path)
    before = (store.facts(f"lei:{LEI}"), store.gaps(f"lei:{LEI}"))
    files = sorted(p for p in (tmp_path / "documents").rglob("*"))

    def broken(*args, **kwargs):
        raise RuntimeError("disk full")
    monkeypatch.setattr("valor.esef.pipeline.check_integrity", broken)
    fetcher = CachedFetcher(tmp_path / "cache", offline=True)
    with pytest.raises(RuntimeError):
        fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "documents", CHART, MAPPING, LEI)
    assert (store.facts(f"lei:{LEI}"), store.gaps(f"lei:{LEI}")) == before
    assert sorted(p for p in (tmp_path / "documents").rglob("*")) == files


def test_a_second_fetch_keeps_the_name_ticker_isin_and_link_to_the_20f_it_is_not_given(tmp_path):
    from dataclasses import replace
    store, _, _ = run(tmp_path, ticker="EJM", isin="ES0000EJEMP5")
    company = store.company(f"lei:{LEI}")
    link = {"primary": "esef_xbrl", "cross_check": {"source": "sec_xbrl", "company_id": "sec:0000888888"}}
    store.upsert_company(replace(company, detail={**company.detail, "sources": link}))
    fetcher = CachedFetcher(tmp_path / "cache", offline=True)
    fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "documents", CHART, MAPPING, LEI,
               fetched_on=date(2026, 10, 31))  # no name (GLEIF not reached), ticker or ISIN
    again = store.company(f"lei:{LEI}")
    assert (again.name, again.ticker, again.isin) == ("EJEMPLO INDUSTRIAL, S.A.", "EJM", "ES0000EJEMP5")
    assert again.detail["sources"] == link and again.detail["tickers"] == ["EJM"]
    fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "documents", CHART, MAPPING, LEI,
               ticker="EJM2", fetched_on=date(2026, 10, 31))
    assert store.company(f"lei:{LEI}").ticker == "EJM2"  # what is given replaces what was kept
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_pipeline.py
```

Esperado: `1 error`; el primer error: `ModuleNotFoundError: No module named 'valor.esef.pipeline'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/esef/pipeline.py`:

````python
"""Fetch pipeline for ESEF/UKSEF companies: the reports of filings.xbrl.org, one per fiscal year,
normalised on the IFRS mapping, checked, and stored with their XHTML report for citations.

The same guarantees as the SEC pipeline: one transaction for every write (a failed fetch leaves the
store as it was), every figure keeps its report (the ``fxo_id``) and concept, nothing fills a gap. What
is particular to ESEF:

* the register is best-effort: a company it does not list is ``source_unavailable:not_indexed``, and
  the skill goes to the national officially appointed mechanism (spec), never another source silently;
* one consolidated report per year (``choose_reports``); a parent-only or untagged report is left out
  and said; twins that disagree on a figure make that figure a conflict with both values;
* a line given only in the notes is ``note_only`` in the years of an ESEF report (mapping_ifrs.toml);
* an unmapped extension is a gap with the evidence of the package: its label, its definition and the
  IFRS element it is anchored to (never applied: the skill proposes an override, the interrogation
  attacks it);
* a financial company is told by its own statements (``scope.py``), not by a sector code;
* a second fetch keeps what the first one was told and this one is not (the name, the exchange
  ticker, the ISIN and the link to the 20-F of the cross-check): fetching again after an override never
  loses them.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from valor.basis import basis_coverage, detect_basis_events
from valor.chart import Chart, Mapping, note_only_lines
from valor.derive import derive
from valor.documents import DocumentTooLarge, store_document
from valor.esef.client import NOT_INDEXED, ClientError, EsefClient, YearChoice, absolute, choose_reports
from valor.esef.package import PackageError, read_package
from valor.esef.report import ReportError, read_report
from valor.esef.scope import financial_kind
from valor.http import CachedFetcher, FetchError, SourceRefused
from valor.integrity import NOT_CHECKED, PASS, SKIPPED, check_integrity
from valor.model import Fact, Flag, Source, Status
from valor.normalise import NormaliseError, extension_gaps, normalise
from valor.overrides import override_effects, overrides_for
from valor.pipeline import NoAnnualReports, OutOfScope, _passed, _remove_created
from valor.store import Company, Store

TWIN_CONFLICT = "conflict:twins"


class NotIndexed(Exception):
    """filings.xbrl.org lists no consolidated report of the company (``source_unavailable:not_indexed``)."""


@dataclass
class EsefFetchReport:
    company_id: str
    name: str
    currency: str
    fiscal_years: list[int]
    facts: int
    counts: dict[str, int]
    restated_years: list[int]
    inconsistent_years: list[int]
    not_checked: int
    reports: dict[str, dict[str, Any]]  # fiscal year -> the report used, its day and its twins
    ignored: list[dict[str, str]]  # filings left out (parent-only, untagged, another entity)
    extension_scan: dict[str, str]  # filing or file -> ok, or why it could not be read (as the SEC report)
    overrides: list[dict[str, Any]]
    dropped_other_currency: int
    fetched_on: str
    documents: int
    source: str = Source.ESEF_XBRL.value
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def _read_all(client: EsefClient, fetcher: CachedFetcher, lei: str, scan: dict[str, str]):
    """Every filing of the register read as a report; what cannot be read is said in ``scan``."""
    read = []
    rows = client.filings(lei)
    if not rows:
        raise NotIndexed(f"filings.xbrl.org lists no filing for the LEI {lei} ({NOT_INDEXED}): get the "
                         "annual reports from the national officially appointed mechanism")
    for row in sorted(rows, key=lambda r: r.filing_id):
        if row.json_url is None:
            scan[row.filing_id] = "source_unavailable:no xBRL-JSON in the register"
            continue
        try:
            body = fetcher.get(absolute(row.json_url), max_age_days=None).body
            read.append((row, read_report(body, filing_id=row.filing_id)))
            scan[row.filing_id] = "ok"
        except SourceRefused:
            raise  # the source said stop: no further request
        except FetchError as exc:
            scan[row.filing_id] = f"source_unavailable:{exc}"
        except (ReportError, ClientError) as exc:
            scan[row.filing_id] = f"unreadable:{exc.code}:{exc}"
    return read


def _twin_conflicts(facts: list[Fact], chosen: dict[date, YearChoice]) -> list[Fact]:
    """A figure whose concept and period its report's twin gives with another value is a conflict
    with both values (two filings of the same standing disagreeing), never the winner's alone."""
    disagree = {(c.row.filing_id, d["concept"], d["start"], d["end"]): d
                for c in chosen.values() for d in c.disagreements}
    out = []
    for f in facts:
        found = disagree.get((f.document, f.concept, f.period_start, f.period_end))
        if f.value is None or found is None:
            out.append(f)
            continue
        alternatives = [{"document": doc, "value": value, "concept": f.concept}
                        for doc, values in sorted(found["values"].items()) for value in values]
        out.append(Fact(f.company_id, f.line_item, f.fiscal_year, f.period_end, f.source,
                        Status.CONFLICT, period_start=f.period_start, document=f.document,
                        concept=f.concept, reason=TWIN_CONFLICT,
                        detail={"alternatives": alternatives}))
    return out


def fetch_esef(store: Store, client: EsefClient, fetcher: CachedFetcher, docs_dir, chart: Chart,
               mapping: Mapping, lei: str, *, name: str | None = None, isin: str | None = None,
               ticker: str | None = None, years: int = 12, fetched_on: date | None = None
               ) -> EsefFetchReport:
    scan: dict[str, str] = {}
    chosen, ignored = choose_reports(_read_all(client, fetcher, lei, scan), lei)
    if not chosen:
        raise NoAnnualReports(f"filings.xbrl.org holds no consolidated report of {lei} that can be "
                              f"read ({', '.join(sorted(set(scan.values()))) or 'none'})")
    window = sorted(chosen)[-years:]
    kind = financial_kind(chosen[window[-1]].report.facts)
    if kind is not None:
        raise OutOfScope(f"{name or lei} is a financial company ({kind[0]}: {kind[1]}): banks, "
                         "insurers and property companies are out of scope in phase 1")
    company_id = f"lei:{lei}"
    before = store.company(company_id)
    kept = before.detail.get("sources") if before is not None and before.detail else None
    if before is not None:  # what this fetch is not told, the last one was
        name = name or (before.name if before.name != lei else None)
        ticker = ticker or before.ticker
        isin = isin or before.isin
    docs_dir = Path(docs_dir)
    created: list[Path] = []
    try:
        with store.atomic():
            store.upsert_company(Company(company_id, name or lei, ticker=ticker, lei=lei, isin=isin,
                                         accounting_standard="ifrs-full"))
            return _store_run(store, fetcher, docs_dir, chart, mapping, chosen, window, ignored, scan,
                              company_id, name or lei, isin, ticker, lei, years, created,
                              fetched_on or date.today(), kept)
    except BaseException:
        if not store.committed:
            _remove_created(created)
        raise


def _store_run(store, fetcher, docs_dir, chart, mapping, chosen, window, ignored, scan, company_id,
               name, isin, ticker, lei, years, created, fetched_on, kept=None) -> EsefFetchReport:
    raw = [f for end in window for f in chosen[end].report.facts]
    evidence: dict[str, dict[str, Any]] = {}
    documents = 0
    for end in window:  # oldest first: the newest report's evidence is the one kept
        choice = chosen[end]
        row = choice.row
        if row.package_url:
            try:
                body = fetcher.get(absolute(row.package_url), max_age_days=None).body
                info = read_package(body, choice.report.prefixes)
                evidence.update({c: info.evidence(c) for c in
                                 {*info.anchors, *info.labels, *info.definitions}})
                scan[f"{row.filing_id}:package"] = "ok"
            except (FetchError, ClientError, PackageError) as exc:
                scan[f"{row.filing_id}:package"] = f"source_unavailable:{exc}"
        else:
            scan[f"{row.filing_id}:package"] = "source_unavailable:no package in the register"
        if row.report_url:
            try:
                store_document(store, fetcher, docs_dir, company_id=company_id, kind="esef_report",
                               url=absolute(row.report_url), accession=row.filing_id, filed=row.day,
                               created=created)
                documents += 1
                scan[f"{row.filing_id}:report"] = "ok"
            except (FetchError, ClientError) as exc:
                scan[f"{row.filing_id}:report"] = f"source_unavailable:{exc}"
            except (DocumentTooLarge, ValueError) as exc:  # DocumentTooDeep is a DocumentTooLarge
                scan[f"{row.filing_id}:report"] = f"unscannable:{type(exc).__name__}:{exc}"

    overrides = overrides_for(store, company_id, include_removed=True)
    try:
        result = normalise(company_id, raw, chart, mapping, overrides=overrides, years=years,
                           source=Source.ESEF_XBRL, note_only=note_only_lines(mapping, chart))
    except ValueError as exc:
        raise NormaliseError(f"these facts cannot be normalised ({exc})") from exc
    facts = _twin_conflicts(result.facts, chosen)
    facts, identity_results = check_integrity(facts, chart, mapping)
    facts = derive(facts)
    gaps = [{**g, "detail": evidence.get(g["concept"], {"label": None, "definition": None,
                                                        "anchors": []})}
            for g in extension_gaps(raw, overrides)]

    counts = Counter(str(f.status) for f in facts)
    notes = [f"filing {i['filing']} left out: {i['why']}" for i in ignored]
    for end in window:
        c = chosen[end]
        if c.disagreements:
            notes.append(f"{c.row.filing_id} and its twin(s) {', '.join(c.twins)} disagree on "
                         f"{len(c.disagreements)} figure(s): those figures are conflicts")
    if result.dropped_other_currency:
        notes.append(f"{result.dropped_other_currency} facts in a currency other than {result.currency} "
                     "were left out")
    unread = sorted(k for k, v in scan.items() if v != "ok")
    if unread:
        notes.append(f"{len(unread)} files could not be read: {'; '.join(f'{k}: {scan[k]}' for k in unread)}")
    effects = override_effects(overrides, facts)
    applied = [{"id": o.id, "key": o.key, "line_item": o.line_item, **effects[o.id]}
               for o in overrides if o.active]
    reports = {str(chosen[end].report.fiscal_year): {
        "filing": chosen[end].row.filing_id, "period_end": end.isoformat(), "day": chosen[end].row.day,
        "country": chosen[end].row.country, "twins": chosen[end].twins,
        "disagreements": len(chosen[end].disagreements)} for end in window}
    newest = chosen[window[-1]]
    store.upsert_company(Company(
        company_id, name, ticker=ticker, lei=lei, isin=isin, accounting_standard="ifrs-full",
        currency=result.currency, fetched_on=fetched_on.isoformat(),
        detail={
            "chart_version": chart.version, "mapping_version": mapping.version,
            "tickers": [ticker] if ticker else [], "source": Source.ESEF_XBRL.value,
            "extension_scan": scan, "dropped_other_currency": result.dropped_other_currency,
            "share_count_check": result.cover_check, "interim": {"figures": 0, "note": "ESEF: annual only"},
            "integrity": [r.as_dict() for r in identity_results if r.outcome not in (PASS, SKIPPED)],
            "integrity_passed": _passed(identity_results), "gate_unchecked": [],
            "label_collisions": {str(k): [e.isoformat() for e in v]
                                 for k, v in sorted(result.label_collisions.items())},
            "currency_tie": list(result.currency_tie), "cover_count": {"status": "not_available"},
            "last_annual": {"accession": newest.row.filing_id, "form": "ESEF", "filed": newest.row.day,
                            "period_end": window[-1].isoformat()},
            "basis_events": detect_basis_events(raw, result.labels, facts, "ifrs-full"),
            "basis_coverage": basis_coverage(facts, "ifrs-full"), "xbrl_lag": None,
            "esef": {"register": "filings.xbrl.org", "reports": reports, "ignored": ignored},
            "sector": {"source": "the IFRS elements of the statements (data/financial_concepts.toml)",
                       "financial": False},
            **({"sources": kept} if kept else {}),
        }))
    store.replace_facts(company_id, Source.ESEF_XBRL, facts)
    store.replace_gaps(company_id, gaps)
    return EsefFetchReport(
        company_id=company_id, name=name, currency=result.currency,
        fiscal_years=sorted({f.fiscal_year for f in facts}), facts=len(facts), counts=dict(counts),
        restated_years=sorted({f.fiscal_year for f in facts if Flag.RESTATED in f.flags}),
        inconsistent_years=sorted({f.fiscal_year for f in facts
                                   if f.status == Status.OFFICIAL_INCONSISTENT}),
        not_checked=sum(r.outcome == NOT_CHECKED for r in identity_results),
        reports=reports, ignored=ignored, extension_scan=scan, overrides=applied,
        dropped_other_currency=result.dropped_other_currency, fetched_on=fetched_on.isoformat(),
        documents=documents, notes=notes)

````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_pipeline.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `13 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-11`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-11"
file = "src/valor/esef/pipeline.py"
old = '        found = disagree.get((f.document, f.concept, f.period_start, f.period_end))'
new = '        found = None'
tests = ["tests/test_esef_pipeline.py"]
note = "twins that disagree leave the winner's figure as official"

[[mutation]]
task = "p5-11"
file = "src/valor/esef/pipeline.py"
old = '                           source=Source.ESEF_XBRL, note_only=note_only_lines(mapping, chart))'
new = '                           source=Source.ESEF_XBRL, note_only=frozenset())'
tests = ["tests/test_esef_pipeline.py"]
note = "an ESEF line given only in a note is stored as not tagged"

[[mutation]]
task = "p5-11"
file = "src/valor/esef/pipeline.py"
old = '''    if kind is not None:
        raise OutOfScope('''
new = '''    if False:
        raise OutOfScope('''
tests = ["tests/test_esef_pipeline.py"]
note = "a bank outside the SEC is analysed"

[[mutation]]
task = "p5-11"
file = "src/valor/esef/pipeline.py"
old = '                evidence.update({c: info.evidence(c) for c in'
new = '                evidence.update({c: {} for c in'
tests = ["tests/test_esef_pipeline.py"]
note = "an unmapped extension is listed without its anchor"

[[mutation]]
task = "p5-11"
file = "src/valor/esef/pipeline.py"
old = '''    if not rows:
        raise NotIndexed('''
new = '''    if False:
        raise NotIndexed('''
tests = ["tests/test_esef_pipeline.py"]
note = "a company the register does not list reads as having no annual report"

[[mutation]]
task = "p5-11"
file = "src/valor/esef/pipeline.py"
old = '''    facts = _twin_conflicts(result.facts, chosen)
    facts, identity_results = check_integrity(facts, chart, mapping)'''
new = '''    facts = _twin_conflicts(result.facts, chosen)
    identity_results = []'''
tests = ["tests/test_esef_pipeline.py"]
note = "ESEF figures are stored without the accounting identities"

[[mutation]]
task = "p5-11"
file = "src/valor/esef/pipeline.py"
old = "        ticker = ticker or before.ticker"
new = "        ticker = ticker"
tests = ["tests/test_esef_pipeline.py"]
note = "fetching an ESEF company again by its LEI loses the exchange ticker it was fetched with"

[[mutation]]
task = "p5-11"
file = "src/valor/esef/pipeline.py"
old = '            **({"sources": kept} if kept else {}),'
new = '            **({}),'
tests = ["tests/test_esef_pipeline.py"]
note = "fetching an ESEF company again loses its link to the 20-F of the cross-check"

[[mutation]]
task = "p5-11"
file = "src/valor/esef/pipeline.py"
old = "        isin = isin or before.isin"
new = "        isin = isin"
tests = ["tests/test_esef_pipeline.py"]
note = "fetching an ESEF company again loses the ISIN of its share"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-11
```

Esperado: 9 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 7, by error 2, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/esef/pipeline.py tests/esef_support.py tests/test_esef_pipeline.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(esef): fetch an ESEF company: one report a year, checked, stored with its evidence" -m "$TRAILERS"
```

### Task 12: Los emisores IFRS de la SEC (20-F) dejan de estar fuera de alcance

El Plan 1 (decisión 2) rechazaba como `out_of_scope` un emisor de la SEC que reporta en `ifrs-full` «hasta el Plan 5». `companyfacts` trae los mismos nombres `ifrs-full` que ESEF, así que basta con normalizar con la tabla IFRS. Esto es lo que da a Unilever y a Diageo sus años anteriores a ESEF y el año de adopción de NIIF 16 (Task 21). La CLI carga las dos tablas y lee cada empresa con la suya.

Decisiones fuera de la spec:

1. **`fetch_sec(..., ifrs_mapping=...)`**: sin él, un emisor IFRS sigue fuera de alcance (compatibilidad); la CLI lo pasa. Un emisor sin US GAAP ni IFRS es `out_of_scope` con su motivo (la prueba antigua del rechazo IFRS pasa a ser esa).
2. **`Context.mapping_for(company)`** por `accounting_standard`: `stale_data`, `latest`, la versión del motor en la corrida y el signo por omisión de una override usan la tabla de la empresa (en IFRS «otros flujos de inversión» es neto, signo 1; en US GAAP un pago, -1).

**Files:**
- Create: `tests/test_sec_ifrs.py`
- Modify: `src/valor/cli.py`, `src/valor/pipeline.py`, `tests/test_pipeline_cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `pipeline.fetch_sec`, `_store_run`; `cli.Context`, `build_context`, `_analysable`, `cmd_fetch`, `cmd_override`, `cmd_latest`, `cmd_report_tables`; `load_ifrs` (Task 1); `detect_basis_events(..., standard)` (Task 8); `tests/factories.py`.
- Produces: el parámetro `ifrs_mapping` de `fetch_sec`; `Context.ifrs`, `Context.mapping_for(company)`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (3 funciones de prueba nuevas)

En `tests/test_pipeline_cli.py`, sustituye:

````python
def test_an_ifrs_registrant_is_out_of_scope_not_an_empty_company(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "FORE", "Foreign Plc")])
    rows = [dict(taxonomy="ifrs-full", concept="Revenue", unit="EUR", start="2020-01-01",
````

por:

````python
def test_a_registrant_of_neither_us_gaap_nor_ifrs_is_out_of_scope_not_an_empty_company(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "FORE", "Foreign Plc")])
    rows = [dict(taxonomy="dei", concept="EntityCommonStockSharesOutstanding", unit="shares",
````

Fichero `tests/test_sec_ifrs.py`:

````python
"""A SEC registrant that reports under IFRS (a 20-F) is fetched with the IFRS mapping (Plan 5): its
figures are ifrs-full ones, its standard is said, its data are read against the IFRS table, and the
adoption of IFRS 16 that its 20-Fs show is an event of the basis register."""

import json

from valor.chart import load_ifrs
from valor.cli import main

from factories import ACME_CIK, facts_payload, seed_sec, seed_tickers

M = 1_000_000


def rows_for(year, *, rou=None):
    accn, filed = f"0000999999-{year - 1999:02d}-000009", f"{year + 1}-03-01"
    flow = dict(taxonomy="ifrs-full", unit="EUR", start=f"{year}-01-01", end=f"{year}-12-31",
                accn=accn, fy=year, form="20-F", filed=filed)
    inst = {k: v for k, v in flow.items() if k != "start"}
    out = [dict(flow, concept="Revenue", val=100 * M * (year - 2015)),
           dict(flow, concept="ProfitLoss", val=10 * M),
           dict(inst, concept="Assets", val=500 * M), dict(inst, concept="EquityAndLiabilities", val=500 * M)]
    if rou is not None:
        out.append(dict(inst, concept="RightofuseAssets", val=rou * M))
    return out


def seed(tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "FORE", "Foreign Plc")])
    rows = [*rows_for(2017), *rows_for(2018), *rows_for(2019, rou=40), *rows_for(2020, rou=45)]
    seed_sec(cache, cik=ACME_CIK, name="Foreign Plc", ticker="FORE", sic="2080",
             facts=facts_payload(ACME_CIK, "Foreign Plc", rows), filings=[])
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def test_an_ifrs_registrant_is_fetched_with_the_ifrs_mapping(capsys, tmp_path):
    env = seed(tmp_path)
    code, report = run(capsys, env, "fetch", "FORE", "--years", "4")
    assert code == 0 and report["fiscal_years"] == [2017, 2018, 2019, 2020] and report["currency"] == "EUR"
    code, accounts = run(capsys, env, "accounts", "FORE", "--years", "4")
    assert code == 0  # read against the IFRS table it was stored with: not stale
    revenue = next(line for line in accounts["lines"] if line["line_item"] == "revenue")["values"]
    assert (revenue["2020"]["value"], revenue["2020"]["concept"]) == (str(500 * M), "ifrs-full:Revenue")


def test_the_standard_and_the_ifrs_16_event_of_a_20_f_filer_are_stored(capsys, tmp_path):
    from valor.store import Store
    env = seed(tmp_path)
    assert run(capsys, env, "fetch", "FORE")[0] == 0
    store = Store(tmp_path / "data" / "valor.sqlite")
    company = store.company("FORE")
    store.close()
    assert company.accounting_standard == "ifrs-full"
    assert company.detail["mapping_version"] == load_ifrs()[1].version
    assert [(e["id"], e["first_fiscal_year"]) for e in company.detail["basis_events"]] == [("ifrs16", 2019)]
    assert company.detail["basis_coverage"]["checked"] == ["ifrs16"]


def test_an_override_of_an_ifrs_filer_takes_the_sign_of_the_ifrs_line(capsys, tmp_path):
    """Other investing flows are a net figure in IFRS (sign 1), a payment in the US GAAP table (-1)."""
    env = seed(tmp_path)
    run(capsys, env, "fetch", "FORE")
    code, created = run(capsys, env, "override", "FORE", "fore:OtherInvesting", "other_investing", "--from",
                        "2017-12-31", "--to", "2020-12-31", "--reason", "the filer's own name for the line")
    assert code == 0 and created["sign"] == 1
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pipeline_cli.py tests/test_sec_ifrs.py
```

Esperado: `3 failed, 181 passed`; el primer error: `assert (3 == 0)`.

- [ ] **Step 3: Implementar**

En `src/valor/cli.py`, sustituye:

````python
from valor.chart import Chart, ChartError, load_us_gaap
````

por:

````python
from valor.chart import Chart, ChartError, load_ifrs, load_us_gaap
````

En `src/valor/cli.py`, sustituye:

````python
    mapping: ChartMapping
````

por:

````python
    mapping: ChartMapping  # US GAAP
    ifrs: ChartMapping | None = None  # IFRS (Plan 5): ESEF reports and SEC 20-F filers

    def mapping_for(self, company: Company) -> ChartMapping:
        """The mapping a company's figures were stored with, by its accounting standard."""
        if company.accounting_standard == "ifrs-full":
            if self.ifrs is None:
                raise CliError("chart", "no IFRS mapping loaded")
            return self.ifrs
        return self.mapping
````

En `src/valor/cli.py`, sustituye:

````python
    return Context(config, Store(config.db_path), fetcher, SecClient(fetcher), chart, mapping)
````

por:

````python
    return Context(config, Store(config.db_path), fetcher, SecClient(fetcher), chart, mapping,
                   load_ifrs(chart)[1])
````

En `src/valor/cli.py`, sustituye:

````python
    if stored != (ctx.chart.version, ctx.mapping.version):
        raise CliError("stale_data", f"run valor fetch {ref} again (data stored by chart {stored[0]} "
                                     f"/ mapping {stored[1]}; running chart {ctx.chart.version} "
                                     f"/ mapping {ctx.mapping.version})")
````

por:

````python
    mapping = ctx.mapping_for(company)
    if stored != (ctx.chart.version, mapping.version):
        raise CliError("stale_data", f"run valor fetch {ref} again (data stored by chart {stored[0]} "
                                     f"/ mapping {stored[1]}; running chart {ctx.chart.version} "
                                     f"/ mapping {mapping.version})")
````

En `src/valor/cli.py`, sustituye:

````python
                       ctx.mapping, candidate.cik, years=args.years)
````

por:

````python
                       ctx.mapping, candidate.cik, years=args.years, ifrs_mapping=ctx.ifrs)
````

En `src/valor/cli.py`, sustituye:

````python
        ctx.mapping.default_sign(rest[2]) if rest[2] in ctx.chart.ids() else 1)
````

por:

````python
        ctx.mapping_for(company).default_sign(rest[2]) if rest[2] in ctx.chart.ids() else 1)
````

En `src/valor/cli.py`, sustituye:

````python
                     ctx.mapping, today=market.now().astimezone(market.EXCHANGE_TZ).date()))
````

por:

````python
                     ctx.mapping_for(company), today=market.now().astimezone(market.EXCHANGE_TZ).date()))
````

En `src/valor/cli.py`, sustituye:

````python
                        ctx.chart, ctx.mapping, today=today)
````

por:

````python
                        ctx.chart, ctx.mapping_for(company), today=today)
````

En `src/valor/cli.py`, sustituye:

````python
                engine=f"valor {__version__}; chart {ctx.chart.version}; mapping {ctx.mapping.version}",
````

por:

````python
                engine=f"valor {__version__}; chart {ctx.chart.version}; "
                       f"mapping {ctx.mapping_for(company).version}",
````

En `src/valor/pipeline.py`, sustituye:

````python
    """The company is outside phase 1 (financial company, IFRS filer before the ESEF plan)."""
````

por:

````python
    """The company is outside phase 1 (a financial company, a filer of neither US GAAP nor IFRS)."""
````

En `src/valor/pipeline.py`, sustituye:

````python
    mapping: Mapping, cik: str, *, years: int = 12,
) -> FetchReport:
````

por:

````python
    mapping: Mapping, cik: str, *, years: int = 12, ifrs_mapping: Mapping | None = None,
) -> FetchReport:
    """``mapping`` is the US GAAP table; ``ifrs_mapping`` the IFRS one, for a registrant that reports
    under IFRS (a 20-F, Plan 5). Without it such a registrant is out of scope, as before Plan 5."""
````

En `src/valor/pipeline.py`, sustituye:

````python
    if standards["us-gaap"] == 0:
        raise OutOfScope(f"{sub.name} reports under IFRS in its SEC filings; the IFRS mapping "
                         "arrives with the ESEF plan")
````

por:

````python
    standard = "us-gaap"
    if standards["us-gaap"] == 0:
        if standards["ifrs-full"] == 0 or ifrs_mapping is None:
            raise OutOfScope(f"{sub.name} reports neither under US GAAP nor under IFRS that this engine "
                             "maps (IFRS needs the IFRS mapping)" if standards["ifrs-full"] == 0 else
                             f"{sub.name} reports under IFRS in its SEC filings and no IFRS mapping was "
                             "given")
        standard, mapping = "ifrs-full", ifrs_mapping
````

En `src/valor/pipeline.py`, sustituye:

````python
                sector_code=sub.sic, accounting_standard="us-gaap"))
            return _store_run(store, fetcher, docs_dir, chart, mapping, sub, raw, labels,
                              fetched_on, company_id, years, created)
````

por:

````python
                sector_code=sub.sic, accounting_standard=standard))
            return _store_run(store, fetcher, docs_dir, chart, mapping, sub, raw, labels,
                              fetched_on, company_id, years, created, standard)
````

En `src/valor/pipeline.py`, sustituye:

````python
    years: int, created: list[Path],
````

por:

````python
    years: int, created: list[Path], standard: str = "us-gaap",
````

En `src/valor/pipeline.py`, sustituye:

````python
        sector_code=sub.sic, accounting_standard="us-gaap", currency=result.currency,
````

por:

````python
        sector_code=sub.sic, accounting_standard=standard, currency=result.currency,
````

En `src/valor/pipeline.py`, sustituye:

````python
            "basis_events": detect_basis_events(raw_all, result.labels, facts),
            "basis_coverage": basis_coverage(facts), "xbrl_lag": xbrl_lag(sub.filings, raw),
````

por:

````python
            "basis_events": detect_basis_events(raw_all, result.labels, facts, standard),
            "basis_coverage": basis_coverage(facts, standard), "xbrl_lag": xbrl_lag(sub.filings, raw),
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pipeline_cli.py tests/test_sec_ifrs.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `184 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-12`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-12"
file = "src/valor/pipeline.py"
old = '        standard, mapping = "ifrs-full", ifrs_mapping'
new = '        standard, mapping = "us-gaap", ifrs_mapping'
tests = ["tests/test_sec_ifrs.py"]
note = "a 20-F filer is stored as a US GAAP company"

[[mutation]]
task = "p5-12"
file = "src/valor/cli.py"
old = '                       ctx.mapping, candidate.cik, years=args.years, ifrs_mapping=ctx.ifrs)'
new = '                       ctx.mapping, candidate.cik, years=args.years)'
tests = ["tests/test_sec_ifrs.py"]
note = "the CLI still refuses every IFRS registrant of the SEC"

[[mutation]]
task = "p5-12"
file = "src/valor/cli.py"
old = '    mapping = ctx.mapping_for(company)'
new = '    mapping = ctx.mapping'
tests = ["tests/test_sec_ifrs.py"]
note = "an IFRS company is read against the US GAAP table and called stale"

[[mutation]]
task = "p5-12"
file = "src/valor/pipeline.py"
old = '            "basis_events": detect_basis_events(raw_all, result.labels, facts, standard),'
new = '            "basis_events": detect_basis_events(raw_all, result.labels, facts),'
tests = ["tests/test_sec_ifrs.py"]
note = "the IFRS 16 adoption a 20-F shows is not registered"

[[mutation]]
task = "p5-12"
file = "src/valor/cli.py"
old = '        ctx.mapping_for(company).default_sign(rest[2]) if rest[2] in ctx.chart.ids() else 1)'
new = '        ctx.mapping.default_sign(rest[2]) if rest[2] in ctx.chart.ids() else 1)'
tests = ["tests/test_sec_ifrs.py"]
note = "an override of an IFRS filer takes the sign of the US GAAP line"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-12
```

Esperado: 5 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 5, by error 0, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/cli.py src/valor/pipeline.py tests/test_pipeline_cli.py tests/test_sec_ifrs.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(sec): SEC filers that report under IFRS, read with the IFRS mapping" -m "$TRAILERS"
```

### Task 13: Dos fuentes para una empresa: primaria, contraste y conflicto

La spec: «Precedence when a company is in two sources (e.g. SAP, Unilever, Shell in both SEC 20-F and ESEF): the primary source is the one of the primary listing, configurable per company; the other is a cross-check, and a disagreement beyond rounding gives status `conflict` with both values.» Esta tarea es la regla, pura: lee las dos series guardadas (cada una normalizada y comprobada por su cuenta) y las junta.

Decisiones fuera de la spec:

1. **Un año entero viene de una fuente**, nunca un balance medio de cada una: el de la primaria si lo reporta; si solo lo reporta el contraste (un 20-F anterior al primer ESEF), el del contraste con su propia fuente en cada cifra.
2. **Cada cifra de un año de las dos se compara** (mismo año y mismo cierre): igual con el redondeo (`same_value`) se queda con `detail.cross_check`; distinta, `conflict:sources` con los dos valores y sus documentos. Un hueco de la primaria nunca se rellena con el contraste.
3. **Otra moneda no se compara ni se mezcla**: los años del contraste en otra moneda se dejan fuera y se dice; un año con la misma etiqueta y otro cierre tampoco se compara, y se dice.
4. **Los años se emparejan por su cierre, no por su etiqueta**: si una fuente etiqueta un cierre de marzo un año después que la otra, los años del contraste se reetiquetan con los de la primaria (el original queda en `detail.fiscal_year_in_source`).

**Files:**
- Create: `src/valor/precedence.py`, `tests/test_precedence.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `Fact`, `Status`, `NO_FILING_FOR_YEAR`, `numbers.same_value`.
- Produces: `precedence.merge(primary, secondary) -> (facts, summary)` con `primary_years`, `cross_check_years`, `compared_years`, `not_compared`, `agreed`, `conflicts`; `SOURCES_CONFLICT`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (8 funciones de prueba nuevas)

Fichero `tests/test_precedence.py`:

````python
"""Two sources for one company: the primary's years with every figure cross-checked (a disagreement
beyond rounding is a conflict with both values), the cross-check's own years when they are in the
same currency, never a year made of both."""

from decimal import Decimal

from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Fact, Source, Status
from valor.precedence import SOURCES_CONFLICT, merge


def fig(line, year, value, source=Source.ESEF_XBRL, *, end=None, currency="EUR", reason=None):
    status = Status.OFFICIAL if value is not None else Status.MISSING
    return Fact("lei:X" if source == Source.ESEF_XBRL else "sec:1", line, year, end or f"{year}-12-31",
                source, status, value=None if value is None else Decimal(value), unit=currency,
                currency=currency, document=f"{source}-{year}", concept=f"ifrs-full:{line}",
                reason=reason or (None if value is not None else NOT_TAGGED))


def pad(line, year, source=Source.ESEF_XBRL):
    return fig(line, year, None, source, reason=NO_FILING_FOR_YEAR)


ESEF = [pad("revenue", 2019), fig("revenue", 2020, "1000"), fig("revenue", 2021, "1100"),
        pad("total_assets", 2019), fig("total_assets", 2020, "5000"), fig("total_assets", 2021, "5100")]
SEC = [fig("revenue", 2019, "900", Source.SEC_XBRL), fig("revenue", 2020, "1000.4", Source.SEC_XBRL),
       fig("revenue", 2021, "1150", Source.SEC_XBRL), fig("total_assets", 2019, "4900", Source.SEC_XBRL),
       fig("total_assets", 2020, "5000", Source.SEC_XBRL), fig("total_assets", 2021, "5100", Source.SEC_XBRL)]


def by(facts):
    return {(f.line_item, f.fiscal_year): f for f in facts}


def test_the_primary_years_are_cross_checked_line_by_line():
    merged, summary = merge(ESEF, SEC)
    m = by(merged)
    assert m[("revenue", 2020)].source == Source.ESEF_XBRL and m[("revenue", 2020)].value == 1000
    assert m[("revenue", 2020)].detail["cross_check"] == {"source": "sec_xbrl", "document": "sec_xbrl-2020",
                                                          "agrees": True}  # 1000.4 rounds to 1000
    assert summary["compared_years"] == [2020, 2021] and summary["agreed"] == 3


def test_a_disagreement_beyond_rounding_is_a_conflict_with_both_values():
    merged, summary = merge(ESEF, SEC)
    revenue = by(merged)[("revenue", 2021)]
    assert (revenue.status, revenue.value, revenue.reason) == (Status.CONFLICT, None, SOURCES_CONFLICT)
    assert [(a["source"], a["value"]) for a in revenue.detail["alternatives"]] == [
        ("esef_xbrl", "1100"), ("sec_xbrl", "1150")]
    assert summary["conflicts"] == [{"line_item": "revenue", "fiscal_year": 2021,
                                     "values": revenue.detail["alternatives"]}]


def test_a_year_only_the_cross_check_reports_is_taken_whole_with_its_own_source():
    merged, summary = merge(ESEF, SEC)
    m = by(merged)
    assert m[("revenue", 2019)].source == Source.SEC_XBRL and m[("revenue", 2019)].value == 900
    assert m[("total_assets", 2019)].value == 4900
    assert summary["cross_check_years"] == [2019] and summary["primary_years"] == [2020, 2021]


def test_the_cross_check_in_another_currency_is_never_mixed_in():
    gbp = [fig(f.line_item, f.fiscal_year, f.value, Source.SEC_XBRL, currency="GBP") for f in SEC]
    merged, summary = merge(ESEF, gbp)
    m = by(merged)
    assert m[("revenue", 2019)].reason == NO_FILING_FOR_YEAR  # left out, not converted
    assert m[("revenue", 2021)].status == Status.OFFICIAL  # not compared across currencies
    assert {e["why"] for e in summary["not_compared"]} >= {"another currency"}


def test_a_year_with_another_period_end_in_each_source_is_not_compared():
    shifted = [fig(f.line_item, f.fiscal_year, f.value, Source.SEC_XBRL, end=f"{f.fiscal_year}-12-28")
               for f in SEC]
    merged, summary = merge(ESEF, shifted)
    assert by(merged)[("revenue", 2021)].status == Status.OFFICIAL
    assert {"fiscal_year": 2021, "why": "another period end"} in summary["not_compared"]


def test_a_gap_of_the_primary_is_kept_never_filled_from_the_cross_check():
    esef = [*ESEF, fig("goodwill", 2020, None)]
    sec = [*SEC, fig("goodwill", 2020, "70", Source.SEC_XBRL)]
    merged, _ = merge(esef, sec)
    assert by(merged)[("goodwill", 2020)].reason == NOT_TAGGED


def test_without_a_cross_check_the_primary_is_read_as_it_is():
    merged, summary = merge(ESEF, [])
    assert merged == ESEF and summary["compared_years"] == [] and summary["cross_check_years"] == []


def test_the_years_are_paired_by_their_period_end_not_by_their_label():
    """A year to March is 2024 in an ESEF report (decision 0002) and may be 2025 at the SEC: the same
    period is the same year, and a year only the 20-F has takes the primary's label."""
    esef = [pad("revenue", 2022), fig("revenue", 2023, "1000", end="2024-03-31"),
            fig("revenue", 2024, "1100", end="2025-03-31")]
    sec = [fig("revenue", 2023, "900", Source.SEC_XBRL, end="2023-03-31"),
           fig("revenue", 2024, "1000", Source.SEC_XBRL, end="2024-03-31"),
           fig("revenue", 2025, "1100", Source.SEC_XBRL, end="2025-03-31")]
    merged, summary = merge(esef, sec)
    assert summary["compared_years"] == [2023, 2024] and summary["agreed"] == 2
    assert summary["not_compared"] == [] and summary["conflicts"] == []
    early = by(merged)[("revenue", 2022)]
    assert (early.source, early.value, early.period_end) == (Source.SEC_XBRL, 900, "2023-03-31")
    assert early.detail["fiscal_year_in_source"] == 2023 and summary["cross_check_years"] == [2022]
    assert len(merged) == len(esef)
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_precedence.py
```

Esperado: `1 error`; el primer error: `ModuleNotFoundError: No module named 'valor.precedence'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/precedence.py`:

````python
"""A company in two sources (an ESEF report and a SEC 20-F): which figures the analysis reads.

The spec: "the primary source is the one of the primary listing, configurable per company; the other
is a cross-check, and a disagreement beyond rounding gives status conflict with both values". Each
source is normalised and checked on its own (its own identities, restatements and overrides); this
module only reads the two stored series and puts them together, year by year, never line by line
across sources within one year (a balance sheet is never half from each):

* a year the primary source reports is the primary's; each of its figures is compared with the
  cross-check's figure of the same line, year and period end: the same value within rounding is kept
  (``detail.cross_check`` says so), another value is a conflict with both values and both documents;
* a year only the cross-check reports (a 20-F before the first ESEF report) is the cross-check's, with
  its own source on every figure, when it is in the same currency; in another currency it is left out
  and said, never converted;
* the years are paired by their period end, not by their label: a year to March is 2024 in an ESEF
  report (decision 0002) and may be 2025 at the SEC; a year only the cross-check has takes the label
  the primary gives its neighbours (``detail.fiscal_year_in_source`` keeps its own);
* a year with the same label but another period end in each source is not compared, and said.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from typing import Any

from valor.model import NO_FILING_FOR_YEAR, Fact, Status
from valor.numbers import same_value

SOURCES_CONFLICT = "conflict:sources"


def _reported(facts: Iterable[Fact]) -> dict[int, set[str]]:
    """fiscal year -> its period ends, for the years some figure of the source reports."""
    out: dict[int, set[str]] = {}
    for f in facts:
        if f.reason != NO_FILING_FOR_YEAR:
            out.setdefault(f.fiscal_year, set()).add(f.period_end)
    return out


def _currency(facts: Iterable[Fact]) -> str | None:
    found = {f.currency for f in facts if f.value is not None and f.currency}
    return found.pop() if len(found) == 1 else None


def _relabel(mine: dict[int, set[str]], theirs: dict[int, set[str]]) -> dict[int, int]:
    """The cross-check's fiscal years in the primary's labels: by the period end both give; a year
    whose end the primary does not have moves by the shift the shared ends show (none: no shift)."""
    label_of = {end: year for year, ends in mine.items() for end in ends}
    paired = {year: label_of[end] for year, ends in theirs.items() for end in sorted(ends) if end in label_of}
    shift = Counter(m - t for t, m in paired.items()).most_common(1)
    return {year: paired.get(year, year + (shift[0][0] if shift else 0)) for year in theirs}


def merge(primary: list[Fact], secondary: list[Fact]) -> tuple[list[Fact], dict[str, Any]]:
    """(the facts the analysis reads, what was compared and with what result)."""
    mine, theirs = _reported(primary), _reported(secondary)
    label = _relabel(mine, theirs)
    theirs = {label[year]: ends for year, ends in theirs.items()}
    other = {(f.line_item, label.get(f.fiscal_year, f.fiscal_year)): f for f in secondary}
    same_currency = _currency(primary) == _currency(secondary) or not secondary or not primary
    summary: dict[str, Any] = {"primary_years": sorted(mine), "cross_check_years": [], "compared_years": [],
                               "not_compared": [], "agreed": 0, "conflicts": []}
    out: list[Fact] = []
    taken: set[int] = set()
    for f in primary:
        year = f.fiscal_year
        if year not in mine:  # padding: a year only the other source may have
            if year in theirs and same_currency and (f.line_item, year) in other:
                taken_fact = other[(f.line_item, year)]
                if taken_fact.fiscal_year != year:
                    taken_fact = Fact(**{**taken_fact.__dict__, "fiscal_year": year, "detail": {
                        **taken_fact.detail, "fiscal_year_in_source": taken_fact.fiscal_year}})
                out.append(taken_fact)
                taken.add(year)
            else:
                out.append(f)
            continue
        twin = other.get((f.line_item, year))
        if year not in theirs or twin is None or twin.reason == NO_FILING_FOR_YEAR:
            out.append(f)
            continue
        if theirs[year] != mine[year] or not same_currency:
            why = "another period end" if same_currency else "another currency"
            entry = {"fiscal_year": year, "why": why}
            if entry not in summary["not_compared"]:
                summary["not_compared"].append(entry)
            out.append(f)
            continue
        if year not in summary["compared_years"]:
            summary["compared_years"].append(year)
        if f.value is None or twin.value is None:
            out.append(f)
        elif same_value(f.value, twin.value):
            summary["agreed"] += 1
            out.append(Fact(**{**f.__dict__, "detail": {**f.detail, "cross_check": {
                "source": str(twin.source), "document": twin.document, "agrees": True}}}))
        else:
            alternatives = [{"source": str(x.source), "document": x.document, "concept": x.concept,
                             "value": format(x.value, "f")} for x in (f, twin)]
            summary["conflicts"].append({"line_item": f.line_item, "fiscal_year": year,
                                         "values": alternatives})
            out.append(Fact(f.company_id, f.line_item, year, f.period_end, f.source, Status.CONFLICT,
                            period_start=f.period_start, document=f.document, concept=f.concept,
                            reason=SOURCES_CONFLICT, detail={"alternatives": alternatives}))
    summary["cross_check_years"] = sorted(taken)
    if not same_currency and any(y not in mine for y in theirs):
        summary["not_compared"].append({"fiscal_year": None, "why": "the cross-check is in another "
                                        "currency: its own years are left out, never converted"})
    return out, summary
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_precedence.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `8 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-13`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-13"
file = "src/valor/precedence.py"
old = '        elif same_value(f.value, twin.value):'
new = '        elif True:'
tests = ["tests/test_precedence.py"]
note = "the primary source wins a disagreement silently"

[[mutation]]
task = "p5-13"
file = "src/valor/precedence.py"
old = '    same_currency = _currency(primary) == _currency(secondary) or not secondary or not primary'
new = '    same_currency = True'
tests = ["tests/test_precedence.py"]
note = "a cross-check in another currency is mixed into the series"

[[mutation]]
task = "p5-13"
file = "src/valor/precedence.py"
old = '            if year in theirs and same_currency and (f.line_item, year) in other:'
new = '            if False:'
tests = ["tests/test_precedence.py"]
note = "the years only the 20-F reports are dropped"

[[mutation]]
task = "p5-13"
file = "src/valor/precedence.py"
old = '        if theirs[year] != mine[year] or not same_currency:'
new = '        if not same_currency:'
tests = ["tests/test_precedence.py"]
note = "two different periods with one label are compared"

[[mutation]]
task = "p5-13"
file = "src/valor/precedence.py"
old = "    label = _relabel(mine, theirs)"
new = "    label = {year: year for year in theirs}"
tests = ["tests/test_precedence.py"]
note = "a year to March is paired by its label: the same period is never compared and a 20-F year is taken twice"

[[mutation]]
task = "p5-13"
file = "src/valor/precedence.py"
old = "    return {year: paired.get(year, year + (shift[0][0] if shift else 0)) for year in theirs}"
new = "    return {year: paired.get(year, year) for year in theirs}"
tests = ["tests/test_precedence.py"]
note = "a year only the 20-F has keeps the SEC's label, one year off the primary's"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-13
```

Esperado: 6 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 6, by error 0, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/precedence.py tests/test_precedence.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(precedence): the primary source, its cross-check and their conflicts" -m "$TRAILERS"
```

### Task 14: La línea de órdenes: `find` y `fetch` de empresas ESEF, `--sec` y las cifras de la fuente primaria

Esta tarea pone todo en la CLI. `valor find` acepta un ISIN o un LEI (GLEIF y el registro) y busca un nombre en la SEC y en el registro a la vez; `valor fetch` acepta un LEI o un ISIN (la primera vez nunca un ticker: spec; después, también el `--ticker` con que se guardó), con `--ticker` (el de la bolsa, para el nombre de la nota), `--isin`, y `--sec <ticker|CIK>` para usar el 20-F de la misma empresa como contraste (`--primary esef|sec`). Toda orden de lectura (`accounts`, `metrics`, `latest`, `graham`, `compare`, `report-tables`, `basis-reading`) lee las cifras de la fuente primaria con su contraste; `gaps` dice las de su propia fuente.

Decisiones fuera de la spec:

1. **filings.xbrl.org y GLEIF reciben su propio User-Agent**, nunca el de la SEC con la dirección de contacto (`_open_fetcher`).
2. **Una empresa en dos fuentes son dos filas enlazadas**: `lei:<LEI>` (ESEF) y `sec:<CIK>` (20-F), cada una con su `fetch`, sus overrides y sus documentos; el enlace va en `detail.sources` de la empresa ESEF (`primary`, `cross_check`, `summary`, `chosen_by`). Por omisión la primaria es el ESEF de la cotización de origen; `--primary sec` la cambia y la Ficha debe decir por qué.
3. **Los eventos de base del 20-F llegan al análisis** (la adopción de NIIF 16 antes del primer ESEF): de cada evento, el primer año que muestra cualquiera de las dos.
4. **Un contraste guardado con otra versión del mapeo** hace la empresa `stale_data`, como la suya propia.
5. **`find` por nombre dice si no pudo preguntar al registro** (`esef_search: source_unavailable:…`), sin fallar: la parte de la SEC sigue siendo la respuesta. Por LEI con GLEIF caído, `gleif`. Por ISIN, GLEIF es el camino: si no responde es un error.
6. **Las opciones ESEF con una empresa de la SEC son un error de uso**; un ISIN que GLEIF no liga al LEI, `isin_not_of_lei`; un LEI que el registro no lista, `not_indexed` con `reason`. Los errores de filings.xbrl.org y GLEIF salen con su código.
7. **Un segundo `fetch` de una empresa ESEF** se hace por su LEI o por el `--ticker` guardado (un ticker que no es de ninguna empresa ESEF guardada sigue siendo de la SEC), conserva el ticker, el ISIN y el enlace al 20-F, vuelve a comparar las dos fuentes con el 20-F tal como está guardado y lo dice en `notes` (`--sec` vuelve a bajar el 20-F).
8. **Un `fetch` ESEF sin `--sec` no necesita el contacto de la SEC**: se pide solo cuando se pregunta a la SEC (`_sec_ready`).
9. **`accounts` dice la fuente de cada cifra** (`source`) solo para una empresa con dos fuentes: la salida de una empresa de EE. UU. no cambia.
10. **El contrato de la skill gana los códigos de `fetch`** (`not_indexed`, `isin_not_of_lei`, `usage`); la prueba antigua de `find` con un ISIN (`unsupported_query`) pasa a esperar el error de red de GLEIF sin conexión.

**Files:**
- Create: `tests/test_esef_cli.py`
- Modify: `plugin/skills/value-analyst/contract.toml`, `src/valor/cli.py`, `src/valor/esef/client.py`, `tests/esef_support.py`, `tests/test_pipeline_cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `EsefClient`, `NOT_INDEXED`, `ClientError` (Task 4); `GleifClient`, `GleifError` (Task 6); `is_isin`, `is_lei`; `fetch_esef`, `NotIndexed` (Task 11); `fetch_sec(..., ifrs_mapping)`, `Context.mapping_for` (Task 12); `precedence.merge` (Task 13); `Store.company` por LEI e ISIN (Task 10).
- Produces: en `cli.py`: `_open_fetcher`, `_source_of`, `_own_facts`, `_linked`, `_facts`, `_documents`, `_esef_row`, `_find_identifier`, `_fetch_esef`, `_sec_ready`, `ESEF_ONLY`, `Context.sec_contact`, `build_context(config, *, sec=True)`; las opciones `--sec`, `--primary`, `--isin`, `--ticker` de `fetch`; `esef.client.USER_AGENT`; en `tests/esef_support.py`: `ISIN`, `SEC_CIK`, `seed_gleif`, `sec_20f_rows`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (18 funciones de prueba nuevas)

En `tests/esef_support.py`, sustituye:

````python
    return ids
````

por:

````python
    return ids


ISIN = "ES0000EJEMP5"  # invented, with a valid check digit
SEC_CIK = 888888


def seed_gleif(cache_dir, fetched_on: str = "2026-10-31") -> None:
    """GLEIF's answers for the invented company: its record, its ISIN, and the ISINs of its LEI."""
    from valor.gleif import URL_BY_ISIN, URL_ISINS, URL_RECORD
    from valor.http import seed_cache
    record = lei_record()
    seed_cache(cache_dir, URL_RECORD.format(lei=LEI), json.dumps({"data": record}).encode(), fetched_on)
    seed_cache(cache_dir, URL_BY_ISIN.format(isin=ISIN), json.dumps({"data": [record]}).encode(), fetched_on)
    seed_cache(cache_dir, URL_ISINS.format(lei=LEI),
               json.dumps({"data": isin_items(ISIN, "XS0000EJEMP7")}).encode(), fetched_on)


def sec_20f_rows(*, revenue_2025: int = 1000) -> list[dict]:
    """The same company's 20-F at the SEC, in IFRS: 2020 to 2025 (millions). It agrees with the ESEF
    reports except, if asked, on the revenue of 2025."""
    m = 10**6
    figures = {2020: (600, 4000), 2021: (650, 4200), 2022: (700, 4400), 2023: (800, 4600),
               2024: (900, 4800), 2025: (revenue_2025, 5000)}
    rows = []
    for y, (revenue, assets) in figures.items():
        base = dict(taxonomy="ifrs-full", unit="EUR", accn=f"0000888888-{y - 1999:02d}-000001", fy=y,
                    form="20-F", filed=f"{y + 1}-04-01", end=f"{y}-12-31")
        rows += [dict(base, concept="Revenue", start=f"{y}-01-01", val=revenue * m),
                 dict(base, concept="Assets", val=assets * m),
                 dict(base, concept="EquityAndLiabilities", val=assets * m)]
    return rows
````

Fichero `tests/test_esef_cli.py`:

````python
"""The command line for ESEF companies: `find` by ISIN, LEI or name (SEC and ESEF side by side, an
answer or why there is none), `fetch` by LEI or ISIN (never by ticker), the 20-F of the same company
as the cross-check with `--sec`, and every reading command on the figures of the primary source."""

import json

import pytest
from esef_support import ISIN, LEI, SEC_CIK, sec_20f_rows, seed_esef_world, seed_gleif

from valor.cli import main
from valor.esef.client import URL_FILINGS
from valor.http import seed_cache

from factories import facts_payload, seed_sec, seed_tickers


@pytest.fixture
def env(tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_esef_world(cache)
    seed_gleif(cache)
    seed_tickers(cache, [(SEC_CIK, "EJM", "Ejemplo Industrial SA")])
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def test_find_by_isin_goes_through_gleif_to_the_register(capsys, env):
    code, out = run(capsys, env, "find", ISIN.lower())
    assert code == 0 and out["ambiguous"] is False
    assert out["candidates"] == [{"lei": LEI, "name": "EJEMPLO INDUSTRIAL, S.A.", "source": "esef",
                                  "country": "ES", "isin": ISIN, "esef_filings": 5, "reason": None}]


def test_find_by_lei_names_the_company_and_counts_its_filings(capsys, env):
    code, out = run(capsys, env, "find", LEI)
    assert code == 0 and out["candidates"][0]["name"] == "EJEMPLO INDUSTRIAL, S.A."


def test_an_lei_the_register_does_not_list_is_not_indexed(capsys, env, tmp_path):
    other = "529900OTRAENTIDAD094"
    seed_cache(tmp_path / "data" / "cache", URL_FILINGS.format(lei=other), b'{"data": []}', "2026-10-31")
    code, out = run(capsys, env, "find", other)
    assert code == 0 and out["gleif"].startswith("source_unavailable:")
    assert out["candidates"][0]["reason"] == "source_unavailable:not_indexed"
    code, err = run(capsys, env, "fetch", other)
    assert code == 1 and err["error"] == "not_indexed" and err["reason"] == "source_unavailable:not_indexed"


def test_find_by_name_says_when_the_register_could_not_be_asked(capsys, env, tmp_path):
    seed_20f(tmp_path)
    code, out = run(capsys, env, "find", "EJM")
    assert code == 0 and [c["source"] for c in out["candidates"]] == ["sec"]
    assert out["esef_search"].startswith("source_unavailable:")


def test_fetch_by_isin_stores_the_esef_company_with_its_identifiers(capsys, env):
    code, report = run(capsys, env, "fetch", ISIN, "--ticker", "EJM")
    assert code == 0 and report["source"] == "esef_xbrl" and report["company_id"] == f"lei:{LEI}"
    code, accounts = run(capsys, env, "accounts", ISIN, "--years", "3")
    assert code == 0 and accounts["fiscal_years"] == [2023, 2024, 2025]
    revenue = next(line for line in accounts["lines"] if line["line_item"] == "revenue")["values"]
    assert revenue["2025"]["concept"] == "ifrs-full:Revenue" and "source" not in revenue["2025"]
    code, status = run(capsys, env, "status")
    assert [(c["company_id"], c["ticker"]) for c in status["companies"]] == [(f"lei:{LEI}", "EJM")]


def test_the_reading_commands_work_on_an_esef_company(capsys, env):
    run(capsys, env, "fetch", LEI)
    for argv in (("metrics", LEI, "--years", "3"), ("graham", LEI), ("latest", LEI), ("gaps", LEI)):
        code, out = run(capsys, env, *argv)
        assert code == 0, (argv, out)
    gaps = run(capsys, env, "gaps", LEI)[1]
    assert gaps["source"] == "esef_xbrl" and gaps["cross_check"] is None
    assert gaps["unmapped_extensions"][0]["detail"]["anchors"] == [
        {"concept": "ifrs-full:Revenue", "relation": "narrower_than"}]


def test_an_isin_that_gleif_does_not_link_to_the_lei_is_refused(capsys, env):
    code, err = run(capsys, env, "fetch", LEI, "--isin", "ES0148396007")
    assert code == 1 and err["error"] == "isin_not_of_lei"


def test_the_esef_options_go_only_with_an_esef_company(capsys, env):
    code, err = run(capsys, env, "fetch", "EJM", "--sec", "EJM")
    assert code == 1 and err["error"] == "usage" and "--sec" in err["message"]


def seed_20f(tmp_path, **kw):
    seed_sec(tmp_path / "data" / "cache", cik=SEC_CIK, name="Ejemplo Industrial SA", ticker="EJM",
             sic="2300", facts=facts_payload(SEC_CIK, "Ejemplo Industrial SA", sec_20f_rows(**kw)),
             filings=[])


def test_the_20f_is_the_cross_check_and_gives_the_years_before_esef(capsys, env, tmp_path):
    seed_20f(tmp_path)
    code, report = run(capsys, env, "fetch", LEI, "--sec", "EJM")
    assert code == 0
    link = report["cross_check"]
    assert (link["primary"], link["cross_check"]["company_id"]) == ("esef_xbrl", f"sec:{SEC_CIK:010d}")
    assert link["summary"]["cross_check_years"] == [2020, 2021]
    assert link["summary"]["conflicts"] == [] and link["summary"]["agreed"] > 0
    code, accounts = run(capsys, env, "accounts", LEI, "--years", "6")
    revenue = next(line for line in accounts["lines"] if line["line_item"] == "revenue")["values"]
    assert (revenue["2021"]["source"], revenue["2025"]["source"]) == ("sec_xbrl", "esef_xbrl")
    assert revenue["2025"]["detail"]["cross_check"]["agrees"] is True


def test_a_disagreement_between_the_two_sources_is_a_conflict_with_both_values(capsys, env, tmp_path):
    seed_20f(tmp_path, revenue_2025=1010)
    code, report = run(capsys, env, "fetch", LEI, "--sec", "EJM")
    assert code == 0 and [c["fiscal_year"] for c in report["cross_check"]["summary"]["conflicts"]] == [2025]
    code, accounts = run(capsys, env, "accounts", LEI, "--years", "1")
    revenue = next(line for line in accounts["lines"] if line["line_item"] == "revenue")["values"]["2025"]
    assert revenue["status"] == "conflict" and revenue["reason"] == "conflict:sources"
    assert {a["value"] for a in revenue["detail"]["alternatives"]} == {"1000000000", "1010000000"}


def test_the_primary_source_can_be_the_sec_one(capsys, env, tmp_path):
    seed_20f(tmp_path)
    code, report = run(capsys, env, "fetch", LEI, "--sec", "EJM", "--primary", "sec")
    assert code == 0 and report["cross_check"]["primary"] == "sec_xbrl"
    revenue = next(line for line in run(capsys, env, "accounts", LEI, "--years", "6")[1]["lines"]
                   if line["line_item"] == "revenue")["values"]
    assert revenue["2025"]["source"] == "sec_xbrl"


def test_the_register_and_gleif_are_never_sent_the_sec_contact(tmp_path):
    from valor.cli import _open_fetcher, build_context
    from valor.config import load_config
    ctx = build_context(load_config({"VALOR_DATA_DIR": str(tmp_path), "VALOR_OFFLINE": "1",
                                     "VALOR_SEC_USER_AGENT": "Jane Doe jane@example.com"}))
    try:
        assert ctx.fetcher.user_agent == "Jane Doe jane@example.com"
        assert "@" not in _open_fetcher(ctx).user_agent
    finally:
        ctx.store.close()


def test_a_stale_cross_check_makes_the_company_stale(capsys, env, tmp_path):
    from dataclasses import replace

    from valor.store import Store
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM")
    store = Store(tmp_path / "data" / "valor.sqlite")
    sec = store.company(f"sec:{SEC_CIK:010d}")
    store.upsert_company(replace(sec, detail={**sec.detail, "mapping_version": "2020.1"}))
    store.close()
    code, err = run(capsys, env, "accounts", LEI)
    assert code == 1 and err["error"] == "stale_data"


def test_a_name_in_both_registers_is_ambiguous_and_none_is_picked(capsys, env, tmp_path):
    from urllib.parse import quote

    from esef_support import entity_item, page

    from valor.esef.client import URL_SEARCH
    seed_20f(tmp_path)
    flt = json.dumps([{"name": "name", "op": "ilike", "val": "%ejemplo%"}], separators=(",", ":"))
    seed_cache(tmp_path / "data" / "cache", URL_SEARCH.format(filter=quote(flt)),
               page([entity_item(LEI, "EJEMPLO INDUSTRIAL SA")]), "2026-10-31")
    code, out = run(capsys, env, "find", "Ejemplo")
    assert code == 0 and out["ambiguous"] is True and out["total"] == 2
    assert [(c["source"], c.get("cik") or c.get("lei")) for c in out["candidates"]] == [
        ("sec", f"{SEC_CIK:010d}"), ("esef", LEI)]
    assert "esef_search" not in out


def test_the_basis_events_of_the_cross_check_years_reach_the_analysis(capsys, env, tmp_path):
    from dataclasses import replace

    from valor.store import Store
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM")
    store = Store(tmp_path / "data" / "valor.sqlite")
    sec = store.company(f"sec:{SEC_CIK:010d}")
    event = {"id": "ifrs16", "first_fiscal_year": 2021, "lines": ["total_assets"], "evidence": "20-F"}
    store.upsert_company(replace(sec, detail={**sec.detail, "basis_events": [event]}))
    store.close()
    code, out = run(capsys, env, "report-tables", LEI, "--years", "6")
    assert code == 0
    assert "NIIF 16 (arrendamientos) desde FY2021 (20-F)" in out["tables"]["accounts_is"]


def test_an_esef_company_is_fetched_again_by_its_ticker_and_keeps_what_it_was_given(capsys, env):
    run(capsys, env, "fetch", ISIN, "--ticker", "EJM")
    code, report = run(capsys, env, "fetch", "ejm")  # the ticker of the stored ESEF company, not the SEC
    assert code == 0 and report["company_id"] == f"lei:{LEI}" and report["source"] == "esef_xbrl"
    code, again = run(capsys, env, "fetch", LEI)
    assert code == 0
    code, status = run(capsys, env, "status")
    assert [(c["company_id"], c["ticker"]) for c in status["companies"]] == [(f"lei:{LEI}", "EJM")]
    code, accounts = run(capsys, env, "accounts", "EJM")
    assert code == 0 and accounts["ticker"] == "EJM"


def test_a_second_fetch_keeps_the_link_to_the_20f_and_compares_again(capsys, env, tmp_path):
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM", "--primary", "sec")
    from dataclasses import replace

    from valor.store import Store
    store = Store(tmp_path / "data" / "valor.sqlite")  # a summary that is not the comparison's
    company = store.company(LEI)
    link = {**company.detail["sources"], "summary": {"compared_years": []}}
    store.upsert_company(replace(company, detail={**company.detail, "sources": link}))
    store.close()
    code, report = run(capsys, env, "fetch", LEI)
    assert code == 0
    link = report["cross_check"]
    assert (link["primary"], link["cross_check"]["company_id"]) == ("sec_xbrl", f"sec:{SEC_CIK:010d}")
    assert link["summary"]["compared_years"] and "fetch" not in link
    assert any(f"sec:{SEC_CIK:010d}" in note and "--sec" in note for note in report["notes"])
    revenue = next(line for line in run(capsys, env, "accounts", LEI, "--years", "6")[1]["lines"]
                   if line["line_item"] == "revenue")["values"]
    assert revenue["2025"]["source"] == "sec_xbrl"


def test_an_esef_fetch_without_a_20f_does_not_need_the_sec_contact(capsys, tmp_path):
    from datetime import date
    cache = tmp_path / "data" / "cache"
    seed_esef_world(cache, fetched_on=date.today().isoformat())  # fresh: nothing is asked
    seed_gleif(cache, fetched_on=date.today().isoformat())
    online = {"VALOR_DATA_DIR": str(tmp_path / "data")}  # no VALOR_OFFLINE, no VALOR_SEC_USER_AGENT
    code, report = run(capsys, online, "fetch", LEI)
    assert code == 0 and report["company_id"] == f"lei:{LEI}"
    code, err = run(capsys, online, "fetch", LEI, "--sec", "EJM")
    assert code == 1 and err["error"] == "config" and "User-Agent" in err["message"]
````

En `tests/test_pipeline_cli.py`, sustituye:

````python
    code, err = run(capsys, env, "find", "ES0148396007")
    assert code == 1 and err["error"] == "unsupported_query"
````

por:

````python
    code, err = run(capsys, env, "find", "ES0148396007")  # an ISIN is asked of GLEIF (Plan 5)
    assert code == 1 and err["error"] == "fetch" and "ES0148396007" in err["message"]
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_cli.py tests/test_pipeline_cli.py
```

Esperado: `18 failed, 181 passed`; el primer error: `assert (1 == 0)`.

- [ ] **Step 3: Implementar**

En `plugin/skills/value-analyst/contract.toml`, sustituye:

````toml
errors = ["not_found", "ambiguous", "out_of_scope", "no_annual_reports", "fetch"]
````

por:

````toml
errors = ["not_found", "ambiguous", "out_of_scope", "no_annual_reports", "fetch", "not_indexed", "isin_not_of_lei", "usage"]
````

En `src/valor/cli.py`, sustituye:

````python
from valor.http import CachedFetcher, FetchError, SourceRefused, guarding
````

por:

````python
from valor.esef.client import NOT_INDEXED, ClientError, EsefClient
from valor.esef.client import USER_AGENT as ESEF_USER_AGENT
from valor.esef.pipeline import NotIndexed, fetch_esef
from valor.gleif import GleifClient, GleifError
from valor.http import CachedFetcher, FetchError, SourceRefused, guarding
from valor.identifiers import is_isin, is_lei
````

En `src/valor/cli.py`, sustituye:

````python
from valor.pipeline import NoAnnualReports, OutOfScope, fetch_sec
````

por:

````python
from valor.pipeline import NoAnnualReports, OutOfScope, fetch_sec
from valor.precedence import merge
````

En `src/valor/cli.py`, sustituye:

````python
from valor.store import AmbiguousCompany, Company, QuoteRow, Store, StoreError
````

por:

````python
from valor.store import AmbiguousCompany, Company, QuoteRow, Store, StoreError
from valor.tickers import ticker_key
````

En `src/valor/cli.py`, sustituye:

````python
    ifrs: ChartMapping | None = None  # IFRS (Plan 5): ESEF reports and SEC 20-F filers
````

por:

````python
    ifrs: ChartMapping | None = None  # IFRS (Plan 5): ESEF reports and SEC 20-F filers
    sec_contact: bool = True  # False: the SEC fetcher reads only its cache (an ESEF-only fetch)
````

En `src/valor/cli.py`, sustituye:

````python
def build_context(config: Config) -> Context:
    ua = config.sec_user_agent if config.offline else require_user_agent(config)
    fetcher = CachedFetcher(config.cache_dir, user_agent=ua, offline=config.offline)
    chart, mapping = load_us_gaap()
    return Context(config, Store(config.db_path), fetcher, SecClient(fetcher), chart, mapping,
                   load_ifrs(chart)[1])
````

por:

````python
def build_context(config: Config, *, sec: bool = True) -> Context:
    """``sec=False`` (``fetch``): the SEC contact is asked for only when the SEC is (``_sec_ready``),
    so an ESEF company without a 20-F is fetched without it."""
    chart, mapping = load_us_gaap()
    if config.offline or sec:
        ua = config.sec_user_agent if config.offline else require_user_agent(config)
        fetcher = CachedFetcher(config.cache_dir, user_agent=ua, offline=config.offline)
    else:
        fetcher = CachedFetcher(config.cache_dir, user_agent=config.sec_user_agent, offline=True)
    return Context(config, Store(config.db_path), fetcher, SecClient(fetcher), chart, mapping,
                   load_ifrs(chart)[1], sec_contact=config.offline or sec)


def _sec_ready(ctx: Context) -> None:
    """Before the SEC is asked: its fetcher with the contact the SEC requires."""
    if not ctx.sec_contact:
        ctx.fetcher = CachedFetcher(ctx.config.cache_dir, user_agent=require_user_agent(ctx.config),
                                    offline=ctx.config.offline)
        ctx.client, ctx.sec_contact = SecClient(ctx.fetcher), True
````

En `src/valor/cli.py`, sustituye:

````python
# ---- helpers ---------------------------------------------------------------------------------
````

por:

````python
# ---- helpers ---------------------------------------------------------------------------------


def _open_fetcher(ctx: Context) -> CachedFetcher:
    """filings.xbrl.org and GLEIF are asked with their own User-Agent, never the SEC's contact."""
    return CachedFetcher(ctx.config.cache_dir, user_agent=ESEF_USER_AGENT, offline=ctx.config.offline,
                         min_interval=0.5)


def _source_of(company: Company) -> Source:
    return Source((company.detail or {}).get("source", Source.SEC_XBRL.value))


def _own_facts(ctx: Context, company: Company, *, interim: bool = False) -> list[Fact]:
    """The figures of the company's own source, as its fetch stored them."""
    return ctx.store.facts(company.company_id, source=_source_of(company), interim=interim)


def _linked(ctx: Context, company: Company) -> Company | None:
    """The company of the cross-check source (a 20-F for an ESEF filer), when one is linked."""
    link = (company.detail or {}).get("sources")
    if not link:
        return None
    other = ctx.store.company(link["cross_check"]["company_id"])
    if other is None:
        raise CliError("not_fetched", f"the cross-check {link['cross_check']['company_id']} of "
                                      f"{company.name} is not stored: fetch the company again")
    return other


def _facts(ctx: Context, company: Company, *, interim: bool = False) -> list[Fact]:
    """The figures the analysis reads: the company's own, or, for a company in two sources, the
    primary source's years cross-checked against the other's (``precedence.merge``)."""
    own = _own_facts(ctx, company, interim=interim)
    other = None if interim else _linked(ctx, company)
    if other is None:
        return own
    theirs = _own_facts(ctx, other)
    if company.detail["sources"]["primary"] == _source_of(company).value:
        return merge(own, theirs)[0]
    return merge(theirs, own)[0]


def _documents(ctx: Context, company: Company):
    """The stored documents of the company and of its cross-check, which a figure may come from."""
    other = _linked(ctx, company)
    return [*ctx.store.documents(company.company_id),
            *(ctx.store.documents(other.company_id) if other is not None else [])]
````

En `src/valor/cli.py`, sustituye:

````python
    if stored != (ctx.chart.version, mapping.version):
        raise CliError("stale_data", f"run valor fetch {ref} again (data stored by chart {stored[0]} "
                                     f"/ mapping {stored[1]}; running chart {ctx.chart.version} "
                                     f"/ mapping {mapping.version})")
````

por:

````python
    other = _linked(ctx, company)
    others = (other.detail or {}) if other is not None else None
    if stored != (ctx.chart.version, mapping.version) or (others is not None and (
            others.get("chart_version"), others.get("mapping_version")) != stored):
        raise CliError("stale_data", f"run valor fetch {ref} again (data stored by chart {stored[0]} "
                                     f"/ mapping {stored[1]}; running chart {ctx.chart.version} "
                                     f"/ mapping {mapping.version})")
    if other is not None:  # the 20-F's years carry their own basis events (IFRS 16 before ESEF began)
        detail = company.detail or {}
        first: dict[str, dict[str, Any]] = {}
        for event in [*detail.get("basis_events", ()), *others.get("basis_events", ())]:
            known = first.get(event["id"])
            if known is None or event["first_fiscal_year"] < known["first_fiscal_year"]:
                first[event["id"]] = event  # the adoption is the first year either source shows it
        company = replace(company, detail={**detail, "basis_events": list(first.values())})
````

En `src/valor/cli.py`, sustituye:

````python
def cmd_find(ctx: Context, args: argparse.Namespace) -> None:
    matches = ctx.client.candidates(args.query)
    rows = []
    for c in matches[:10]:
        row: dict[str, Any] = {"cik": c.cik, "name": c.name, "tickers": list(c.tickers)}
````

por:

````python
def _esef_row(ctx: Context, lei: str, name: str | None, **extra: Any) -> dict[str, Any]:
    """A candidate of the ESEF register: how many filings it lists (none: not indexed, said)."""
    filings = EsefClient(_open_fetcher(ctx)).filings(lei)
    return {"lei": lei, "name": name, "source": "esef", **extra, "esef_filings": len(filings),
            "reason": None if filings else NOT_INDEXED}


def _find_identifier(ctx: Context, code: str) -> dict[str, Any]:
    """An ISIN leads to its LEI through GLEIF; an LEI is looked up in GLEIF and in the register."""
    gleif = GleifClient(_open_fetcher(ctx))
    if is_isin(code):
        records = gleif.by_isin(code)
        rows = [_esef_row(ctx, r.lei, r.name, country=r.country, isin=code) for r in records[:10]]
        return {"query": code, "ambiguous": len(records) > 1, "candidates": rows, "total": len(records)}
    out: dict[str, Any] = {"query": code, "ambiguous": False}
    try:
        record = gleif.record(code)
    except FetchError as exc:  # GLEIF down: the register can still be asked, and it is said
        record, out["gleif"] = None, f"source_unavailable:{exc}"
    row = _esef_row(ctx, code, record.name if record else None,
                    country=record.country if record else None)
    return {**out, "candidates": [row], "total": 1}


def cmd_find(ctx: Context, args: argparse.Namespace) -> None:
    code = args.query.strip().upper()
    if is_isin(code) or is_lei(code):
        _emit(_find_identifier(ctx, code))
        return
    matches = ctx.client.candidates(args.query)
    rows = []
    for c in matches[:10]:
        row: dict[str, Any] = {"cik": c.cik, "name": c.name, "tickers": list(c.tickers), "source": "sec"}
````

En `src/valor/cli.py`, sustituye:

````python
    _emit({"query": args.query, "ambiguous": len(matches) > 1, "candidates": rows,
           "total": len(matches)})


def cmd_fetch(ctx: Context, args: argparse.Namespace) -> None:
````

por:

````python
    out: dict[str, Any] = {}
    try:  # the ESEF register by name: its answer, or why there is none, never a silent gap
        found = EsefClient(_open_fetcher(ctx)).search(args.query)
    except (FetchError, ClientError) as exc:
        found, out["esef_search"] = [], f"source_unavailable:{exc}"
    rows += [{"lei": e.lei, "name": e.name, "source": "esef"} for e in found[:10]]
    total = len(matches) + len(found)
    _emit({"query": args.query, "ambiguous": total > 1, "candidates": rows, "total": total, **out})


ESEF_ONLY = ("--sec", "--primary", "--isin", "--ticker")


def _fetch_esef(ctx: Context, args: argparse.Namespace, code: str) -> dict[str, Any]:
    """An ESEF company, by its LEI or an ISIN of it; with ``--sec`` its 20-F as the cross-check."""
    gleif, name = GleifClient(_open_fetcher(ctx)), None
    isin = code if is_isin(code) else (args.isin.strip().upper() if args.isin else None)
    if is_isin(code):
        records = gleif.by_isin(code)
        if not records:
            raise CliError("not_found", f"GLEIF links no LEI to the ISIN {code}")
        if len(records) > 1:
            raise CliError("ambiguous", f"{len(records)} LEIs for the ISIN {code}; ask Josemi which",
                           EXIT_AMBIGUOUS, candidates=[{"lei": r.lei, "name": r.name} for r in records])
        lei, name = records[0].lei, records[0].name
    else:
        lei = code
        try:
            record = gleif.record(lei)
        except FetchError:  # the name is only a label: without GLEIF the company is its LEI
            record = None
        name = record.name if record else None
        if isin is not None and isin not in gleif.isins(lei):
            raise CliError("isin_not_of_lei", f"GLEIF does not link the ISIN {isin} to the LEI {lei}")
    fetcher = _open_fetcher(ctx)
    try:
        report = fetch_esef(ctx.store, EsefClient(fetcher), fetcher, ctx.config.docs_dir, ctx.chart,
                            ctx.ifrs, lei, name=name, isin=isin, ticker=args.ticker, years=args.years)
    except NotIndexed as exc:
        raise CliError("not_indexed", str(exc), reason=NOT_INDEXED) from exc
    out = report.as_dict()
    stored = ctx.store.company(report.company_id)
    kept = (stored.detail or {}).get("sources") if stored and not args.sec else None
    if kept:  # the link of an earlier fetch: compared again with the 20-F as stored
        other = ctx.store.company(kept["cross_check"]["company_id"])
        if other is not None:
            own, theirs = _own_facts(ctx, stored), ctx.store.facts(other.company_id,
                                                                   source=Source.SEC_XBRL)
            _, summary = (merge(own, theirs) if kept["primary"] == Source.ESEF_XBRL.value
                          else merge(theirs, own))
            kept = {**kept, "summary": summary}
            ctx.store.upsert_company(replace(stored, detail={**(stored.detail or {}), "sources": kept}))
        out["cross_check"] = kept
        out["notes"] = [*out.get("notes", []),
                        f"the cross-check {kept['cross_check']['company_id']} of the last fetch is "
                        "kept as it was stored: `--sec` fetches its 20-F again"]
    if args.sec:
        _sec_ready(ctx)
        candidate = _resolve_remote(ctx, args.sec)
        sec = fetch_sec(ctx.store, ctx.client, ctx.fetcher, ctx.config.docs_dir, ctx.chart, ctx.mapping,
                        candidate.cik, years=args.years, ifrs_mapping=ctx.ifrs)
        company = ctx.store.company(report.company_id)
        assert company is not None
        primary = Source.SEC_XBRL if args.primary == "sec" else Source.ESEF_XBRL
        own, theirs = _own_facts(ctx, company), ctx.store.facts(sec.company_id, source=Source.SEC_XBRL)
        _, summary = merge(own, theirs) if primary == Source.ESEF_XBRL else merge(theirs, own)
        link = {"primary": primary.value, "chosen_by": "the option --primary" if args.primary
                else "default: the ESEF report of the home listing",
                "cross_check": {"source": Source.SEC_XBRL.value, "company_id": sec.company_id},
                "summary": summary}
        ctx.store.upsert_company(replace(company, detail={**(company.detail or {}), "sources": link}))
        out["cross_check"] = {**link, "fetch": {"company_id": sec.company_id,
                                                "fiscal_years": sec.fiscal_years, "notes": sec.notes}}
    return out


def cmd_fetch(ctx: Context, args: argparse.Namespace) -> None:
    code = args.company.strip().upper()
    if is_isin(code) or is_lei(code):
        _emit(_fetch_esef(ctx, args, code))
        return
    wanted = ticker_key(args.company)  # an ESEF company is fetched again by the ticker it was given
    esef = [c for c in ctx.store.companies() if c.lei and c.ticker and ticker_key(c.ticker) == wanted
            and _source_of(c) == Source.ESEF_XBRL]
    if len(esef) == 1:
        _emit(_fetch_esef(ctx, args, esef[0].lei))
        return
    given = [flag for flag in ESEF_ONLY if getattr(args, flag[2:]) is not None]
    if given:
        raise CliError("usage", f"{', '.join(given)} go with an ESEF company: fetch it by its LEI or ISIN "
                                "(`valor find <name>` lists them)")
    _sec_ready(ctx)
````

En `src/valor/cli.py`, sustituye:

````python
def _accounts(ctx: Context, company: Company, years: int) -> dict[str, Any]:
    facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
````

por:

````python
def _accounts(ctx: Context, company: Company, years: int) -> dict[str, Any]:
    facts = _facts(ctx, company)
    two_sources = _linked(ctx, company) is not None
````

En `src/valor/cli.py`, sustituye:

````python
            "flags": [str(x) for x in f.flags], "detail": f.detail or None,
````

por:

````python
            "flags": [str(x) for x in f.flags], "detail": f.detail or None,
            **({"source": str(f.source)} if two_sources else {}),
````

En `src/valor/cli.py`, sustituye:

````python
    facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
    interim = ctx.store.facts(company.company_id, source=Source.SEC_XBRL, interim=True)
````

por:

````python
    facts = _own_facts(ctx, company)
    interim = _own_facts(ctx, company, interim=True)
````

En `src/valor/cli.py`, sustituye:

````python
                                                                 include_removed=True)],
````

por:

````python
                                                                 include_removed=True)],
        "source": _source_of(company).value,
        "cross_check": (company.detail or {}).get("sources"),
````

En `src/valor/cli.py`, sustituye:

````python
        stored = ctx.store.documents(company.company_id)
````

por:

````python
        stored = _documents(ctx, company)
````

En `src/valor/cli.py`, sustituye:

````python
    company = _analysable(ctx, args.company)
    facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
````

por:

````python
    company = _analysable(ctx, args.company)
    facts = _facts(ctx, company)
````

En `src/valor/cli.py`, sustituye:

````python
    annual = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
    interim = ctx.store.facts(company.company_id, source=Source.SEC_XBRL, interim=True)
````

por:

````python
    annual = _facts(ctx, company)
    interim = _facts(ctx, company, interim=True)
````

En `src/valor/cli.py`, sustituye:

````python
    return Entry(company, ctx.store.facts(company.company_id, source=Source.SEC_XBRL), quote,
````

por:

````python
    return Entry(company, _facts(ctx, company), quote,
````

En `src/valor/cli.py`, sustituye:

````python
    facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
````

por:

````python
    facts = _facts(ctx, company)
````

En `src/valor/cli.py`, sustituye:

````python
    interim = ctx.store.facts(company.company_id, source=Source.SEC_XBRL, interim=True)
````

por:

````python
    interim = _facts(ctx, company, interim=True)
````

En `src/valor/cli.py`, sustituye:

````python
    documents = document_entries(ctx.store.documents(company.company_id))
````

por:

````python
    documents = document_entries(_documents(ctx, company))
````

En `src/valor/cli.py`, sustituye:

````python
    s = sub.add_parser("find", help="resolve a ticker or name to SEC registrants")
    s.add_argument("query")
    s.set_defaults(func=cmd_find)
    s = sub.add_parser("fetch", help="fetch, normalise, check and store a company")
    s.add_argument("company")
    s.add_argument("--years", type=_years, default=12)
````

por:

````python
    s = sub.add_parser("find", help="resolve a ticker, a name, an ISIN or an LEI to SEC registrants "
                                    "and ESEF filers")
    s.add_argument("query")
    s.set_defaults(func=cmd_find)
    s = sub.add_parser("fetch", help="fetch, normalise, check and store a company (an ESEF one by "
                                     "its LEI or ISIN)")
    s.add_argument("company")
    s.add_argument("--years", type=_years, default=12)
    s.add_argument("--sec", help="ESEF only: the SEC registrant (ticker or CIK) of the same company, "
                                 "whose 20-F is the cross-check")
    s.add_argument("--primary", choices=("esef", "sec"),
                   help="ESEF only, with --sec: the source of the primary listing (default esef)")
    s.add_argument("--isin", help="ESEF only, fetched by LEI: the ISIN of its share (checked in GLEIF)")
    s.add_argument("--ticker", help="ESEF only: the exchange ticker of its share, a name for the report")
````

En `src/valor/cli.py`, sustituye:

````python
            ctx = build_context(config)
````

por:

````python
            ctx = build_context(config, sec=args.func is not cmd_fetch)
````

En `src/valor/cli.py`, sustituye:

````python
        return _fail("no_annual_reports", str(exc), EXIT_ERROR, secrets, tokens)
````

por:

````python
        return _fail("no_annual_reports", str(exc), EXIT_ERROR, secrets, tokens)
    except (ClientError, GleifError) as exc:  # the answer of filings.xbrl.org or GLEIF, by its code
        return _fail(exc.code, str(exc), EXIT_ERROR, secrets, tokens)
````

En `src/valor/esef/client.py`, sustituye:

````python
BASE = "https://filings.xbrl.org"
````

por:

````python
BASE = "https://filings.xbrl.org"
# Its own User-Agent: the SEC contact address is never sent to another host.
USER_AGENT = "valor/0.1 (personal research; ESEF reports)"
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_cli.py tests/test_pipeline_cli.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `199 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-14`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '''    if company.detail["sources"]["primary"] == _source_of(company).value:
        return merge(own, theirs)[0]'''
new = '''    if company.detail["sources"]["primary"] == _source_of(company).value:
        return own'''
tests = ["tests/test_esef_cli.py"]
note = "the 20-F of a company in two sources is never read: no cross-check, no early years"

[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '    if company.detail["sources"]["primary"] == _source_of(company).value:'
new = '    if True:'
tests = ["tests/test_esef_cli.py"]
note = "the primary source chosen with --primary is ignored"

[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '    return CachedFetcher(ctx.config.cache_dir, user_agent=ESEF_USER_AGENT, offline=ctx.config.offline,'
new = '    return CachedFetcher(ctx.config.cache_dir, user_agent=ctx.fetcher.user_agent, offline=ctx.config.offline,'
tests = ["tests/test_esef_cli.py"]
note = "the SEC contact address is sent to filings.xbrl.org and GLEIF"

[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '''    given = [flag for flag in ESEF_ONLY if getattr(args, flag[2:]) is not None]
    if given:'''
new = '''    given = [flag for flag in ESEF_ONLY if getattr(args, flag[2:]) is not None]
    if False:'''
tests = ["tests/test_esef_cli.py"]
note = "--sec on a SEC company is silently ignored"

[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '        if isin is not None and isin not in gleif.isins(lei):'
new = '        if False:'
tests = ["tests/test_esef_cli.py"]
note = "an ISIN of another company is stored as the share's"

[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '    if stored != (ctx.chart.version, mapping.version) or (others is not None and ('
new = '    if stored != (ctx.chart.version, mapping.version) or (False and ('
tests = ["tests/test_esef_cli.py"]
note = "a cross-check stored by another mapping is read as current"

[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '    rows += [{"lei": e.lei, "name": e.name, "source": "esef"} for e in found[:10]]'
new = ''
tests = ["tests/test_esef_cli.py"]
note = "a name search shows no ESEF filer"

[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '        for event in [*detail.get("basis_events", ()), *others.get("basis_events", ())]:'
new = '        for event in detail.get("basis_events", ()):'
tests = ["tests/test_esef_cli.py"]
note = "the IFRS 16 adoption a 20-F shows before the ESEF years is lost in the analysis"

[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '    if len(esef) == 1:'
new = '    if False:'
tests = ["tests/test_esef_cli.py"]
note = "an ESEF company is not fetched again by the ticker it was given"

[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '    kept = (stored.detail or {}).get("sources") if stored and not args.sec else None'
new = '    kept = None'
tests = ["tests/test_esef_cli.py"]
note = "a second fetch without --sec says nothing of the 20-F it keeps"

[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '            kept = {**kept, "summary": summary}'
new = '            kept = {**kept}'
tests = ["tests/test_esef_cli.py"]
note = "the summary of the kept 20-F is not compared again"

[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '            ctx = build_context(config, sec=args.func is not cmd_fetch)'
new = '            ctx = build_context(config)'
tests = ["tests/test_esef_cli.py"]
note = "an ESEF fetch without a 20-F asks for the SEC contact"

[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '''    if args.sec:
        _sec_ready(ctx)'''
new = '''    if args.sec:
        pass'''
tests = ["tests/test_esef_cli.py"]
note = "the 20-F is asked for without the SEC contact"

[[mutation]]
task = "p5-14"
file = "src/valor/cli.py"
old = '''    _sec_ready(ctx)
    candidate = _resolve_remote(ctx, args.company)'''
new = '''    candidate = _resolve_remote(ctx, args.company)'''
tests = ["tests/test_pipeline_cli.py"]
note = "a SEC fetch goes out without the contact the SEC requires"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-14
```

Esperado: 14 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 13, by error 1, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add plugin/skills/value-analyst/contract.toml src/valor/cli.py src/valor/esef/client.py tests/esef_support.py tests/test_esef_cli.py tests/test_pipeline_cli.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(cli): find and fetch ESEF companies, with a 20-F as their cross-check" -m "$TRAILERS"
```

### Task 15: Las métricas de un arrendatario NIIF 16

La spec define el FCF como «cash from operations − lease principal paid − maintenance capex … This keeps IFRS 16 companies from showing a cash flow that ignores their rent», y la decisión 0006 tomó como cero (J) el principal no etiquetado de un arrendatario financiero de US GAAP. Bajo NIIF 16 el principal de **todos** los arrendamientos es un pago de financiación: si hay pasivos por arrendamiento NIIF 16 y el principal no está etiquetado, no se sabe, y el FCF tampoco. El resto de las diferencias de la spec (EBIT sin arrendamientos, la cobertura sobre los gastos financieros totales con J, el ROIC con arrendamientos) ya son genéricas desde el Plan 2: aquí se prueban con cifras IFRS. También el elemento IFRS ancho de capex (PP&E, intangibles, inversiones inmobiliarias) entra en `BROAD_CAPEX`.

Decisiones fuera de la spec:

1. **El arrendatario NIIF 16 se reconoce por el concepto de su pasivo por arrendamiento** (`ifrs-full:`), con un valor positivo: el `Grid` no sabe la norma, la cifra sí. Un emisor IFRS sin arrendamientos no debe principal (cero).
2. **El arrendatario financiero de US GAAP sigue con su cero juzgado** (decisión 0006).

**Files:**
- Create: `tests/test_metrics_ifrs.py`
- Modify: `src/valor/metrics/capex.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `metrics.capex.lease_principal`, `fcf`, `total_capex`, `double_counts`, `BROAD_CAPEX`; `ratios.ebit_without_leases`, `interest_cover`; `tests/metric_support.py`.
- Produces: `capex.IFRS16_PRINCIPAL_UNKNOWN`, `_ifrs16_leases`; `BROAD_CAPEX` con el elemento IFRS.

- [ ] **Step 1: Escribir las pruebas, que fallan** (7 funciones de prueba nuevas)

Fichero `tests/test_metrics_ifrs.py`:

````python
"""The metrics of an IFRS 16 filer (spec, «Metric definitions»): the FCF charges the lease principal,
and a lessee that does not tag it has an unknown FCF, never one that ignores its rent; EBIT without
leases is EBIT minus the lease interest; the cover of interest on a total of finance costs is a
judgement; the broad IFRS capex element is not added to the intangibles twice."""

from decimal import Decimal

from metric_support import C, grid

from valor.metrics.capex import CAPEX_DOUBLE_COUNT, fcf, lease_principal, total_capex
from valor.metrics.ratios import ebit_without_leases, interest_cover

D = Decimal
Y = [2024, 2025]
IFRS = "ifrs-full:"


def lessee(**extra):
    """An IFRS 16 retailer: CFO 400, capex 100 (PP&E stable), depreciation 50, leases 250."""
    lines = {"revenue": [1000, 1000], "ppe_net": [500, 500], "cfo": [380, 400],
             "capex_ppe": [-100, -100], "dep_ppe": [50, 50],
             "lease_current": [C(50, concept=IFRS + "CurrentLeaseLiabilities")] * 2,
             "lease_noncurrent": [C(200, concept=IFRS + "NoncurrentLeaseLiabilities")] * 2}
    lines.update(extra)
    return grid(lines, years=Y)


def test_the_fcf_of_an_ifrs_16_lessee_charges_the_lease_principal():
    g = lessee(lease_principal_paid=[-40, -45])
    assert lease_principal(g, 2025).value == D("45")
    assert fcf(g, 2025).value == D("255")  # 400 - 45 - maintenance 100


def test_an_ifrs_16_lessee_without_the_principal_tagged_has_an_unknown_fcf_not_a_rent_free_one():
    g = lessee()
    principal = lease_principal(g, 2025)
    assert principal.value is None
    assert principal.reason == ("missing_input:lease_principal_paid@2025"
                                "(not_tagged_but_ifrs16_lease_liabilities_reported)")
    assert fcf(g, 2025).value is None


def test_a_us_gaap_finance_lessee_keeps_its_judged_zero_decision_0006():
    g = grid({"lease_current": [10, 10], "lease_noncurrent": [40, 40], "cfo": [100, 100]}, years=Y)
    principal = lease_principal(g, 2025)
    assert principal.value == 0 and "lease_principal_not_tagged" in principal.notes


def test_an_ifrs_filer_with_no_leases_owes_no_principal():
    g = grid({"cfo": [100, 100], "lease_current": [C(0, concept=IFRS + "CurrentLeaseLiabilities")] * 2},
             years=Y)
    assert lease_principal(g, 2025).value == 0


def test_ebit_without_leases_takes_the_lease_interest_off_an_ifrs_16_ebit():
    interest = C(12, concept=IFRS + "InterestExpenseOnLeaseLiabilities")
    g = grid({"ebit": [200, 220], "lease_interest": [interest, interest]}, years=Y)
    assert ebit_without_leases(g, 2025).value == D("208")


def test_the_cover_on_a_total_of_finance_costs_is_a_judgement():
    g = grid({"ebit": [200, 220], "interest_expense_debt": [C(20, concept=IFRS + "FinanceCosts",
                                                              flags=("judgement",))] * 2}, years=Y)
    cover = interest_cover(g, 2025)
    assert cover.value == D("11") and "J" in cover.mark


def test_the_broad_ifrs_capex_element_is_not_added_to_the_intangibles_twice():
    broad = IFRS + ("PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentProperty"
                    "AndOtherNoncurrentAssets")
    g = grid({"capex_ppe": [C(-120, concept=broad)] * 2, "capex_intangibles": [-20, -20]}, years=Y)
    assert total_capex(g, 2025).reason == CAPEX_DOUBLE_COUNT
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_metrics_ifrs.py
```

Esperado: `2 failed, 5 passed`; el primer error: `AssertionError: assert Decimal('0') is None`.

- [ ] **Step 3: Implementar**

En `src/valor/metrics/capex.py`, sustituye:

````python
BROAD_CAPEX = frozenset({"us-gaap:PaymentsToAcquireProductiveAssets"})
````

por:

````python
BROAD_CAPEX = frozenset({
    "us-gaap:PaymentsToAcquireProductiveAssets",
    "ifrs-full:PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets",
})
````

En `src/valor/metrics/capex.py`, sustituye:

````python
_FINANCE_LEASE_LINES = ("lease_current", "lease_noncurrent")
````

por:

````python
_FINANCE_LEASE_LINES = ("lease_current", "lease_noncurrent")
# An IFRS 16 lessee pays the principal of ALL its leases in financing activities: a principal it does
# not tag is unknown, never zero (the FCF would ignore the rent).
IFRS16_PRINCIPAL_UNKNOWN = "not_tagged_but_ifrs16_lease_liabilities_reported"


def _ifrs16_leases(g: Grid, y: int) -> bool:
    """The year's balance sheet shows IFRS 16 lease liabilities (read from an ifrs-full concept)."""
    return any((value := g.v(line, y).value) is not None and value > 0
               and (g.concept(line, y) or "").startswith("ifrs-full:") for line in _FINANCE_LEASE_LINES)
````

En `src/valor/metrics/capex.py`, sustituye:

````python
    (decisions/0006)."""
````

por:

````python
    (decisions/0006). An IFRS 16 lessee is not that case: under IFRS 16 every lease's principal is
    a financing payment, so with lease liabilities and no principal tagged the figure is a gap."""
    if g.v("lease_principal_paid", y).reason == NOT_TAGGED and _ifrs16_leases(g, y):
        return missing(f"lease_principal@{y}", f"missing_input:lease_principal_paid@{y}"
                                               f"({IFRS16_PRINCIPAL_UNKNOWN})")
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_metrics_ifrs.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `7 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-15`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-15"
file = "src/valor/metrics/capex.py"
old = '    if g.v("lease_principal_paid", y).reason == NOT_TAGGED and _ifrs16_leases(g, y):'
new = '    if False:'
tests = ["tests/test_metrics_ifrs.py"]
note = "an IFRS 16 lessee that does not tag its lease principal gets a rent-free FCF"

[[mutation]]
task = "p5-15"
file = "src/valor/metrics/capex.py"
old = '               and (g.concept(line, y) or "").startswith("ifrs-full:") for line in _FINANCE_LEASE_LINES)'
new = '               for line in _FINANCE_LEASE_LINES)'
tests = ["tests/test_metrics_ifrs.py"]
note = "a US GAAP finance lessee loses its judged zero (decision 0006)"

[[mutation]]
task = "p5-15"
file = "src/valor/metrics/capex.py"
old = '    return any((value := g.v(line, y).value) is not None and value > 0'
new = '    return any((value := g.v(line, y).value) is not None and value >= 0'
tests = ["tests/test_metrics_ifrs.py"]
note = "an IFRS filer with no leases has an unknown FCF"

[[mutation]]
task = "p5-15"
file = "src/valor/metrics/capex.py"
old = '''    "ifrs-full:PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets",
'''
new = ''
tests = ["tests/test_metrics_ifrs.py"]
note = "the broad IFRS capex element is added to the intangibles again"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-15
```

Esperado: 4 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 4, by error 0, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/metrics/capex.py tests/test_metrics_ifrs.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(metrics): an IFRS 16 lessee without its lease principal has an unknown FCF" -m "$TRAILERS"
```

### Task 16: La Ficha del motor: la tabla `identity` (norma, LEI, ISIN, CIK y fuentes)

La decisión 0008 dejó al Plan 5 los campos de la Ficha que el motor no daba (ISIN, LEI), y la plantilla manda «Todo con referencias del motor; nada tecleado». Un LEI o un CIK tienen cifras, y `check-note` rechaza cualquier número de la prosa que no sea del motor: van en una tabla del motor, que `check-note` compara byte a byte. Esta tarea la añade a toda corrida (`identity`, tras el resumen y los overrides, que abren la Ficha), con la norma contable, los identificadores, la fuente primaria, el contraste y lo que dio, y los años de cada fuente; y las palabras de «Lo que no sé» y de la tabla de fuentes para lo nuevo del plan.

Decisiones fuera de la spec:

1. **`identity` es una tabla de la corrida, no de `report_tables`** (como `sources`): `RUN_ORDER` la pone tras `summary_figures` y `overrides`; `TABLE_ORDER` no cambia. Las pruebas que fijan el orden de las tablas (`tests/test_report_cli.py`, `tests/test_golden_peers.py`) la apartan como apartan `sources`.
2. **Toda corrida la lleva**, también la de Apple; la plantilla de la nota la pega en la Ficha (`templates/note.md`) y `check-delivery` la exige como a cualquier tabla de la corrida; `tests/delivery_support.py` la coloca donde la plantilla.
3. **Los años por fuente son los de las tablas** (`analysis.fiscal_years`).
4. **Motivos nuevos con su texto** en «Lo que no sé» (`note_only`, `other_currency:`, `conflict:sources`, `conflict:twins`) y el tipo `esef_report` en la tabla de fuentes («informe ESEF»).

**Files:**
- Create: `tests/test_identity_table.py`
- Modify: `plugin/skills/value-analyst/templates/note.md`, `src/valor/cli.py`, `src/valor/report.py`, `tests/delivery_support.py`, `tests/test_golden_peers.py`, `tests/test_report_cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `report.table`, `Notes`, `cell_text`, `year_ranges`, `RUN_ORDER`, `with_sources`, `GAP_TEXT`, `SOURCE_KIND`; `cli.cmd_report_tables`, `_facts`, `_linked`, `_own_facts`, `_source_of` (Task 14); `merge` (Task 13).
- Produces: `report.identity_tables(identity)`, `STANDARD_NAME`, `SOURCE_NAME`; `RUN_ORDER` con `identity`; `cli._identity(ctx, company, years)`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (4 funciones de prueba nuevas)

En `tests/delivery_support.py`, sustituye:

````python
PLACES = {"1": ("overrides",), "3": ("accounts_is", "accounts_bs", "accounts_cf", "restatements"),
````

por:

````python
PLACES = {"1": ("identity", "overrides"), "3": ("accounts_is", "accounts_bs", "accounts_cf", "restatements"),
````

En `tests/test_golden_peers.py`, sustituye:

````python
    assert [n for n in got["order"] if table_base(n) not in ("unknowns", "sources")] == TABLE_NAMES
````

por:

````python
    run_only = ("unknowns", "sources", "identity")
    assert [n for n in got["order"] if table_base(n) not in run_only] == TABLE_NAMES
    assert got["order"][1] == "identity"  # the Ficha's table (Plan 5), after the summary
````

Fichero `tests/test_identity_table.py`:

````python
"""The Ficha's engine table (Plan 5; decision 0008 left ISIN and LEI to it): the standard, the
identifiers, the primary source and the cross-check, and the source of every year shown; and the
words of «Lo que no sé» and of the sources for what is new in Plan 5."""

import json

import pytest
from esef_support import ISIN, LEI, SEC_CIK, sec_20f_rows, seed_esef_world, seed_gleif

from valor.cli import main
from valor.report import GAP_TEXT, RUN_ORDER, SOURCE_KIND, identity_tables

from factories import facts_payload, seed_sec, seed_tickers

US = {"standard": "us-gaap", "lei": None, "isin": None, "cik": "0000320193", "source": "sec_xbrl",
      "cross_check": None, "years": {"sec_xbrl": [2019, 2020, 2021]}}


def test_a_us_filer_shows_its_cik_and_one_source():
    text = identity_tables(US)["identity"]
    assert text.startswith("<!-- valor-table:identity -->\n**Identificación y fuentes de las cifras**")
    assert "| Norma contable | US GAAP |" in text and "| CIK | 0000320193 |" in text
    assert "| LEI | — |" in text and "| Fuente de contraste | — |" in text
    assert "| Años por fuente | SEC (XBRL de los informes anuales): 2019-2021 |" in text


def test_an_esef_filer_with_a_20f_shows_both_sources_and_their_comparison():
    identity = {"standard": "ifrs-full", "lei": LEI, "isin": ISIN, "cik": None, "source": "esef_xbrl",
                "cross_check": {"source": "sec_xbrl", "company_id": "sec:0000888888",
                                "summary": {"compared_years": [2022, 2023], "agreed": 9,
                                            "conflicts": [{"line_item": "revenue"}]}},
                "years": {"esef_xbrl": [2022, 2023, 2024, 2025], "sec_xbrl": [2020, 2021]}}
    text = identity_tables(identity)["identity"]
    assert f"| LEI | {LEI} |" in text and f"| ISIN | {ISIN} |" in text
    assert "| Norma contable | NIIF (IFRS) |" in text
    assert "| Fuente de contraste | SEC (XBRL de los informes anuales), sec:0000888888 |" in text
    assert "| Contraste | 2 años comparados, 9 cifras iguales, 1 en conflicto |" in text
    assert ("| Años por fuente | ESEF/UKSEF (filings.xbrl.org): 2022-2025; SEC (XBRL de los informes "
            "anuales): 2020-2021 |") in text


def test_the_table_comes_right_after_the_summary_and_the_new_reasons_have_their_words():
    assert RUN_ORDER[:3] == ("summary_figures", "overrides", "identity")
    texts = dict(GAP_TEXT)
    assert {"note_only", "other_currency:", "conflict:sources", "conflict:twins"} <= set(texts)
    assert SOURCE_KIND["esef_report"] == "informe ESEF"


@pytest.fixture
def env(tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_esef_world(cache)
    seed_gleif(cache)
    seed_tickers(cache, [(SEC_CIK, "EJM", "Ejemplo Industrial SA")])
    seed_sec(cache, cik=SEC_CIK, name="Ejemplo Industrial SA", ticker="EJM", sic="2300",
             facts=facts_payload(SEC_CIK, "Ejemplo Industrial SA", sec_20f_rows()), filings=[])
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def test_the_run_of_an_esef_company_carries_its_identity_and_its_reports_as_sources(capsys, env, tmp_path):
    assert run(capsys, env, "fetch", ISIN, "--sec", "EJM")[0] == 0
    path = tmp_path / "run.json"
    code, out = run(capsys, env, "report-tables", LEI, "--run", str(path))
    assert code == 0 and out["order"][:2] == ["summary_figures", "identity"]
    identity = out["tables"]["identity"]
    assert f"| LEI | {LEI} |" in identity and f"| ISIN | {ISIN} |" in identity
    assert "SEC (XBRL de los informes anuales): 2020-2021" in identity
    assert "informe ESEF" in out["tables"]["sources"]  # its stored reports are citable sources
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert "identity" in saved["tables"] and saved["company_id"] == f"lei:{LEI}"
````

En `tests/test_report_cli.py`, sustituye:

````python
    assert [n for n in bases if n not in ("restatements", "sources")] == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements", "overrides")]
````

por:

````python
    assert [n for n in bases if n not in ("restatements", "sources", "identity")] == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements", "overrides")]
    assert bases[1] == "identity"  # the Ficha's table (Plan 5): after the summary and the overrides
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_golden_peers.py tests/test_identity_table.py tests/test_report_cli.py
```

Esperado: `1 error`; el primer error: `ImportError: cannot import name 'identity_tables' from 'valor.report' (<árbol>/src/valor/report.py)`.

- [ ] **Step 3: Implementar**

En `plugin/skills/value-analyst/templates/note.md`, sustituye:

````markdown
<<Empresa, ticker, CIK, código sectorial, norma contable, moneda y unidades, cierres de ejercicio, cotización (precio, moneda, bolsa, fuentes, fecha) y fecha del recuento de acciones, fechas de descarga, cobertura por año, reexpresiones y cambios de base (con la cita del informe que reexpresa), cambios de concepto, la interpretación del VE y qué líneas se restaron. Todo con referencias del motor; nada tecleado.>>
````

por:

````markdown
{{valor-table:identity}}

<<Empresa, ticker, CIK o LEI e ISIN (los da la tabla identity), código sectorial, norma contable, moneda y unidades, cierres de ejercicio, cotización (precio, moneda, bolsa, fuentes, fecha) y fecha del recuento de acciones, fechas de descarga, cobertura por año, reexpresiones y cambios de base (con la cita del informe que reexpresa), cambios de concepto, la interpretación del VE y qué líneas se restaron. Todo con referencias del motor; nada tecleado.>>
````

En `src/valor/cli.py`, sustituye:

````python
from valor.report import in_spanish, label_es, report_tables, restrict_years, with_sources
````

por:

````python
from valor.report import identity_tables, in_spanish, label_es, report_tables, restrict_years, with_sources
````

En `src/valor/cli.py`, sustituye:

````python
    return merge(theirs, own)[0]
````

por:

````python
    return merge(theirs, own)[0]


def _identity(ctx: Context, company: Company, years: Sequence[int]) -> dict[str, Any]:
    """Who the company is and where the figures of ``years`` come from: the Ficha's table."""
    by_source: dict[str, set[int]] = {}
    for f in _facts(ctx, company):
        if f.reason != NO_FILING_FOR_YEAR and f.fiscal_year in years:
            by_source.setdefault(str(f.source), set()).add(f.fiscal_year)
    link, own = (company.detail or {}).get("sources"), _source_of(company).value
    check = None
    if link:
        other = _linked(ctx, company)
        assert other is not None
        mine, theirs = _own_facts(ctx, company), _own_facts(ctx, other)
        if link["primary"] == own:
            check = {**link["cross_check"], "summary": merge(mine, theirs)[1]}
        else:
            check = {"source": own, "company_id": company.company_id, "summary": merge(theirs, mine)[1]}
    return {"standard": company.accounting_standard or "us-gaap", "lei": company.lei,
            "isin": company.isin, "cik": company.cik, "source": link["primary"] if link else own,
            "cross_check": check, "years": {s: sorted(y) for s, y in by_source.items()}}
````

En `src/valor/cli.py`, sustituye:

````python
    made = report_tables(analysis, accounts, defensive, recent, comparison, in_force)
````

por:

````python
    made = report_tables(analysis, accounts, defensive, recent, comparison, in_force)
    made.update(identity_tables(_identity(ctx, company, analysis["fiscal_years"])))
````

En `src/valor/report.py`, sustituye:

````python
# The tables of the run file that ``report_tables`` does not make: the sources the note may cite (the
# run knows its snapshots, the report does not) and the interrogation (``valor interrogation``).
RUN_ORDER = (*TABLE_ORDER, "interrogation", "sources")
````

por:

````python
# The tables of the run file that ``report_tables`` does not make: who the company is and where its
# figures come from (Plan 5, the Ficha, after the overrides that open it), the sources the note may cite
# (the run knows its snapshots, the report does not) and the interrogation (``valor interrogation``).
RUN_ORDER = (*TABLE_ORDER[:2], "identity", *TABLE_ORDER[2:], "interrogation", "sources")
````

En `src/valor/report.py`, sustituye:

````python
SOURCE_KIND = {"sec_filing": "informe SEC", "html": "web", "pdf": "PDF web"}
````

por:

````python
SOURCE_KIND = {"sec_filing": "informe SEC", "esef_report": "informe ESEF", "html": "web", "pdf": "PDF web"}
````

En `src/valor/report.py`, sustituye:

````python

def with_sources(tables: dict[str, str], documents: Sequence[dict[str, Any]],
````

por:

````python

# ---- who the company is and where its figures come from: the Ficha (Plan 5) -----------------------

STANDARD_NAME = {"us-gaap": "US GAAP", "ifrs-full": "NIIF (IFRS)"}
SOURCE_NAME = {"sec_xbrl": "SEC (XBRL de los informes anuales)",
               "esef_xbrl": "ESEF/UKSEF (filings.xbrl.org)"}


def identity_tables(identity: dict[str, Any]) -> dict[str, str]:
    """The identifiers of the company (decision 0008 left ISIN and LEI to Plan 5) and the source of
    every year: the primary one, the cross-check and what their comparison gave. Digits here are the
    engine's, in a table ``check-note`` compares byte for byte, never typed in the prose."""
    def code(key: str) -> str:
        return cell_text(identity.get(key) or NO_VALUE)

    years = identity.get("years") or {}
    by_source = "; ".join(f"{SOURCE_NAME.get(source, source)}: {year_ranges(found)}"
                          for source, found in sorted(years.items()) if found) or NO_VALUE
    rows = [["Norma contable", STANDARD_NAME.get(identity.get("standard") or "", NO_VALUE)],
            ["LEI", code("lei")], ["ISIN", code("isin")], ["CIK", code("cik")],
            ["Fuente principal", SOURCE_NAME.get(identity.get("source") or "", NO_VALUE)]]
    check = identity.get("cross_check")
    if check:
        summary = check.get("summary") or {}
        rows += [["Fuente de contraste", f"{SOURCE_NAME.get(check['source'], check['source'])}, "
                                         f"{cell_text(check['company_id'])}"],
                 ["Contraste", f"{len(summary.get('compared_years', []))} años comparados, "
                               f"{summary.get('agreed', 0)} cifras iguales, "
                               f"{len(summary.get('conflicts', []))} en conflicto"]]
    else:
        rows.append(["Fuente de contraste", NO_VALUE])
    rows.append(["Años por fuente", by_source])
    extra = (["Una cifra en conflicto entre las dos fuentes sale «—» con sus dos valores en su nota"]
             if check else [])
    return {"identity": table("identity", "Identificación y fuentes de las cifras", ["Dato", "Valor"], rows,
                              Notes(), extra, text_columns=(1,))}


def with_sources(tables: dict[str, str], documents: Sequence[dict[str, Any]],
````

En `src/valor/report.py`, sustituye:

````python
    ("cagr_", "un extremo del crecimiento compuesto no es positivo: no significativo"),
````

por:

````python
    ("cagr_", "un extremo del crecimiento compuesto no es positivo: no significativo"),
    ("note_only", "solo en las notas del informe ESEF: texto sin cifra etiquetada"),
    ("other_currency:", "el informe la presenta en otra moneda: no se convierte"),
    ("conflict:sources", "el informe ESEF y el 20-F de la SEC dan valores distintos"),
    ("conflict:twins", "dos versiones del mismo informe ESEF dan valores distintos"),
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_golden_peers.py tests/test_identity_table.py tests/test_report_cli.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `26 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-16`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-16"
file = "src/valor/report.py"
old = 'RUN_ORDER = (*TABLE_ORDER[:2], "identity", *TABLE_ORDER[2:], "interrogation", "sources")'
new = 'RUN_ORDER = (*TABLE_ORDER, "interrogation", "sources")'
tests = ["tests/test_identity_table.py"]
note = "the Ficha's table falls to the end of the run, off its place in the template"

[[mutation]]
task = "p5-16"
file = "src/valor/cli.py"
old = '''    made.update(identity_tables(_identity(ctx, company, analysis["fiscal_years"])))
'''
new = ''
tests = ["tests/test_identity_table.py"]
note = "the run carries no ISIN, LEI or source of its figures"

[[mutation]]
task = "p5-16"
file = "src/valor/report.py"
old = '            ["LEI", code("lei")], ["ISIN", code("isin")], ["CIK", code("cik")],'
new = '            ["LEI", code("lei")], ["ISIN", code("isin")], ["CIK", code("lei")],'
tests = ["tests/test_identity_table.py"]
note = "the CIK row prints the LEI"

[[mutation]]
task = "p5-16"
file = "src/valor/report.py"
old = '''                               f"{len(summary.get('conflicts', []))} en conflicto"]]'''
new = '                               f"0 en conflicto"]]'
tests = ["tests/test_identity_table.py"]
note = "the Ficha hides the conflicts between the two sources"

[[mutation]]
task = "p5-16"
file = "src/valor/report.py"
old = '''    ("note_only", "solo en las notas del informe ESEF: texto sin cifra etiquetada"),
'''
new = ''
tests = ["tests/test_identity_table.py"]
note = "«Lo que no sé» says «sin valor» for a line given only in the notes"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-16
```

Esperado: 5 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 5, by error 0, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add plugin/skills/value-analyst/templates/note.md src/valor/cli.py src/valor/report.py tests/delivery_support.py tests/test_golden_peers.py tests/test_identity_table.py tests/test_report_cli.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): the identity table of the Ficha (standard, LEI, ISIN, CIK, sources)" -m "$TRAILERS"
```

### Task 17: Los datos congelados: el recorte y la herramienta de captura

Las pruebas no usan la red (`tests/conftest.py` la bloquea) y la spec pide «Raw SEC and ESEF responses for 4–5 known companies … as fixtures». Esta tarea deja lo necesario para congelarlos una vez con red (Task 21): el recorte (`valor.esef.fixtures`) y `tools/capture_esef.py`, probados aquí sin red contra un filings.xbrl.org y un GLEIF falsos.

Decisiones fuera de la spec:

1. **El recorte es por clase, no por el mapeo de hoy** (como el de la SEC): todos los hechos numéricos (también los dimensionales), ninguno de texto (las notas en bloque son casi todo el peso); el paquete conserva su taxonomía y pierde el informe y las imágenes, en un zip reproducible; el informe conserva su texto, el mismo que guardaría `store_document`.
2. **`--terms` vacío o con el marcador del ejemplo (`<` o `>`) se rechaza** antes de preguntar nada; **la captura se escribe entera en un directorio temporal junto a la anterior y después se intercambia**: un fallo al escribir o al intercambiar deja la anterior como estaba y ningún resto.
3. **Nada añadido después de `--as-of`**; **presupuesto de 3 MB por empresa** (`--max-mb`), por encima no se escribe nada; **los términos de uso, tal como se leen ese día**, son obligatorios y quedan en `CAPTURED.txt`, con la SHA-256 de cada xBRL-JSON original.
4. **Cada informe recortado se vuelve a leer con el lector del motor** y debe dar lo mismo que el original (clase, fin, número de hechos); si no, es un hallazgo y no se congela nada.
5. **Sin contacto en el User-Agent** (`esef.client.USER_AGENT`).

**Files:**
- Create: `src/valor/esef/fixtures.py`, `tests/test_capture_esef.py`, `tools/capture_esef.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `EsefClient`, `URL_FILINGS`, `choose_reports`, `absolute`, `USER_AGENT` (Tasks 4 y 14); `read_report`; `URL_RECORD`, `URL_ISINS` (Task 6); `seed_cache`, `CachedFetcher`; `documents.html_to_text`; `golden_support.load_tool`.
- Produces: `esef.fixtures.trim_xbrl_json`, `trim_package`, `trim_report`, `trim_filings`; `tools/capture_esef.py`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (10 funciones de prueba nuevas)

Fichero `tests/test_capture_esef.py`:

````python
"""tools/capture_esef.py against a fake filings.xbrl.org and GLEIF (no network): what it keeps, what it
trims, what it refuses, and that the engine fetches the frozen world offline."""

import io
import json
import zipfile
from datetime import date

import pytest
from esef_support import (
    LEI,
    REPORT_TEXT,
    filing_item,
    isin_items,
    lei_record,
    package_zip,
    page,
    statements,
    xbrl_json,
)
from golden_support import load_tool

from valor.chart import load_ifrs
from valor.esef.client import BASE, URL_FILINGS, EsefClient
from valor.esef.fixtures import trim_package, trim_report, trim_xbrl_json
from valor.esef.pipeline import fetch_esef
from valor.gleif import URL_ISINS, URL_RECORD
from valor.http import CachedFetcher
from valor.store import Store

TERMS = "terms read on the day of the capture"


@pytest.fixture
def capture():
    return load_tool("capture_esef")


def big_report(fy):
    """A report with a block-tagged note (text) beside its figures."""
    start = date(fy, 1, 1)
    note = {"value": "<div>" + "texto de la nota " * 2000 + "</div>",
            "dimensions": {"concept": "ifrs-full:DisclosureOfLeasesExplanatory", "entity": f"lei:{LEI}",
                           "period": f"{start}T00:00:00/{date(fy + 1, 1, 1)}T00:00:00", "language": "es"}}
    return xbrl_json([*statements(fy, revenue=100 * fy % 7 + 100, assets=1000), note])


def site(late=False):
    items = [filing_item(date(2024, 12, 31), date_added="2025-03-01 10:00:00"),
             filing_item(date(2025, 12, 31), date_added="2026-03-01 10:00:00")]
    if late:
        items.append(filing_item(date(2026, 12, 31), date_added="2027-03-01 10:00:00"))
    pages = {URL_FILINGS.format(lei=LEI): page(items[:1], "/api/next"),
             BASE + "/api/next": page(items[1:]),
             URL_RECORD.format(lei=LEI): json.dumps({"data": lei_record()}).encode(),
             URL_ISINS.format(lei=LEI): json.dumps({"data": isin_items("ES0000EJEMP5")}).encode()}
    for item in items:
        a, fy = item["attributes"], int(item["attributes"]["period_end"][:4])
        pages[BASE + a["json_url"]] = big_report(fy)
        pages[BASE + a["package_url"]] = package_zip(fy)
        pages[BASE + a["report_url"]] = ("<html><body><img src='data:image/png;base64," + "A" * 50000
                                         + "'/>" + REPORT_TEXT[12:]).encode()
    asked = []

    def transport(url, headers):
        asked.append((url, headers.get("User-Agent")))
        return (200, pages[url]) if url in pages else (404, b"")
    transport.asked = asked
    return transport


def test_the_capture_freezes_a_world_the_engine_fetches_offline(capture, tmp_path):
    transport = site()
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=transport,
                        golden_dir=tmp_path, min_interval=0) == 0
    cache = tmp_path / "EJEMPLO" / "cache"
    fetcher = CachedFetcher(cache, offline=True)
    store = Store(tmp_path / "v.sqlite")
    report = fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "docs", *load_ifrs(), LEI)
    assert report.fiscal_years[-2:] == [2024, 2025] and report.documents == 1
    captured = (tmp_path / "EJEMPLO" / "CAPTURED.txt").read_text(encoding="utf-8")
    assert "as of 2026-10-31" in captured and f"terms as read: {TERMS}" in captured
    assert captured.count("sha256 ") == 2
    assert all("@" not in (ua or "") for _, ua in transport.asked)  # never a contact address


def test_nothing_added_after_the_as_of_day_is_kept(capture, tmp_path):
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS],
                        transport=site(late=True), golden_dir=tmp_path, min_interval=0) == 0
    fetcher = CachedFetcher(tmp_path / "EJEMPLO" / "cache", offline=True)
    rows = EsefClient(fetcher).filings(LEI)
    assert [r.filing_id[21:31] for r in rows] == ["2024-12-31", "2025-12-31"]


def test_a_capture_over_the_budget_writes_nothing_and_keeps_the_previous_one(capture, tmp_path):
    old = tmp_path / "EJEMPLO" / "cache"
    old.mkdir(parents=True)
    (old / "keep.txt").write_text("previous capture", encoding="utf-8")
    code = capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS, "--max-mb", "0.001"],
                        transport=site(), golden_dir=tmp_path, min_interval=0)
    assert code == 1 and (old / "keep.txt").exists()


def test_the_terms_and_the_as_of_day_are_required(capture, tmp_path):
    with pytest.raises(SystemExit):
        capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31"], transport=site(), golden_dir=tmp_path)
    assert capture.main(["EJEMPLO", LEI, "--as-of", "31-10-2026", "--terms", TERMS], transport=site(),
                        golden_dir=tmp_path) == 1


@pytest.mark.parametrize("terms", ["", "   ", "<what the terms of filings.xbrl.org and GLEIF say>"])
def test_terms_left_empty_or_as_the_placeholder_are_refused(capture, tmp_path, capsys, terms):
    transport = site()
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", terms], transport=transport,
                        golden_dir=tmp_path, min_interval=0) == 1
    assert "--terms" in capsys.readouterr().err
    assert transport.asked == [] and not (tmp_path / "EJEMPLO").exists()


def test_a_capture_that_fails_while_writing_keeps_the_previous_one_whole(capture, tmp_path, monkeypatch):
    old = tmp_path / "EJEMPLO" / "cache"
    old.mkdir(parents=True)
    (old / "keep.txt").write_text("previous capture", encoding="utf-8")
    written = []

    def failing(cache, url, body, fetched_on):
        if written:
            raise OSError("disk full")
        written.append(url)
        capture_seed(cache, url, body, fetched_on)
    capture_seed = capture.seed_cache
    monkeypatch.setattr(capture, "seed_cache", failing)
    code = capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=site(),
                        golden_dir=tmp_path, min_interval=0)
    assert code == 1 and [p.name for p in old.iterdir()] == ["keep.txt"]
    assert sorted(p.name for p in (tmp_path / "EJEMPLO").iterdir()) == ["cache"]  # no half capture


def test_a_capture_that_fails_while_swapping_puts_the_previous_one_back(capture, tmp_path, monkeypatch):
    from pathlib import Path
    old = tmp_path / "EJEMPLO" / "cache"
    old.mkdir(parents=True)
    (old / "keep.txt").write_text("previous capture", encoding="utf-8")
    rename = Path.rename

    def failing(self, target):
        if self.name == "cache" and Path(target) == old:  # the new capture into the place of the old
            raise OSError("device busy")
        return rename(self, target)
    monkeypatch.setattr(Path, "rename", failing)
    code = capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=site(),
                        golden_dir=tmp_path, min_interval=0)
    assert code == 1 and [p.name for p in old.iterdir()] == ["keep.txt"]


def test_trimming_keeps_every_numeric_fact_and_drops_the_text():
    body = big_report(2025)
    trimmed = trim_xbrl_json(body)
    assert len(trimmed) < len(body) / 5
    kept = json.loads(trimmed)["facts"].values()
    assert all("unit" in f["dimensions"] for f in kept) and len(kept) == len(statements(
        2025, revenue=1, assets=1))


def test_the_package_keeps_its_taxonomy_and_loses_its_report_and_is_the_same_bytes_twice():
    trimmed = trim_package(package_zip(2025))
    names = zipfile.ZipFile(io.BytesIO(trimmed)).namelist()
    assert names and all(n.endswith((".xsd", ".xml")) for n in names)
    assert trim_package(package_zip(2025)) == trimmed


def test_the_report_keeps_the_text_the_engine_stores():
    from valor.documents import html_to_text
    original = ("<html><body><img src='data:,x'/>" + REPORT_TEXT[12:]).encode()
    assert html_to_text(trim_report(original)) == html_to_text(original)
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_capture_esef.py
```

Esperado: `1 error`; el primer error: `ModuleNotFoundError: No module named 'valor.esef.fixtures'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/esef/fixtures.py`:

````python
"""Frozen ESEF fixtures: trim what filings.xbrl.org and GLEIF serve to what the engine may read.

Used by ``tools/capture_esef.py`` (live network, once, by a person) and by the golden tests (offline,
forever after). As for the SEC (``valor.fixtures``), the cut is by kind, never by today's mapping: every
numeric fact stays (dimensional ones too: they tell a parent-only report and the fiscal year), only the
text facts go (the block-tagged notes are most of the bytes); the package keeps its taxonomy (the
labels, definitions and anchors) and loses its report and images; the report keeps its text, the very
text ``store_document`` would keep, and nothing else.
"""

from __future__ import annotations

import io
import json
import zipfile
from html import escape

from valor.documents import html_to_text

FIXED_TIME = (1980, 1, 1, 0, 0, 0)  # a zip of the same files is the same bytes on every capture


def trim_xbrl_json(body: bytes) -> bytes:
    data = json.loads(body)
    info = data["documentInfo"]
    kept = {k: info[k] for k in ("documentType", "namespaces", "taxonomy") if k in info}
    facts = {k: v for k, v in data["facts"].items()
             if isinstance(v, dict) and "unit" in v.get("dimensions", {})}
    return json.dumps({"documentInfo": kept, "facts": facts}, separators=(",", ":"), sort_keys=True,
                      ensure_ascii=False).encode("utf-8")


def trim_package(body: bytes) -> bytes:
    """The schemas and linkbases of the package, re-zipped in a fixed order with a fixed date."""
    source = zipfile.ZipFile(io.BytesIO(body))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for name in sorted(source.namelist()):
            if name.lower().endswith((".xsd", ".xml")) and "/reports/" not in f"/{name}":
                target.writestr(zipfile.ZipInfo(name, FIXED_TIME), source.read(name),
                                zipfile.ZIP_DEFLATED)
    return out.getvalue()


def trim_report(body: bytes) -> bytes:
    """The report as one paragraph per line of the text the engine stores: the same text, a few
    hundred KB instead of tens of MB of layout and embedded images."""
    lines = html_to_text(body).splitlines()
    return ("<html><body>\n" + "".join(f"<p>{escape(line)}</p>\n" for line in lines)
            + "</body></html>\n").encode("utf-8")


def trim_filings(items: list[dict], as_of: str) -> bytes:
    """The filings of the company added on or before ``as_of`` (a later one must not change what the
    golden tests mean), as one JSON:API page without a next link."""
    kept = [i for i in items if str(i["attributes"]["date_added"])[:10] <= as_of]
    return json.dumps({"data": kept, "links": {}, "meta": {"count": len(kept)}}, separators=(",", ":"),
                      sort_keys=True, ensure_ascii=False).encode("utf-8")
````

Fichero `tools/capture_esef.py`:

````python
"""Capture a frozen ESEF fixture for the golden tests. Needs the network (filings.xbrl.org and GLEIF).

    python tools/capture_esef.py INDITEX 549300TTCXZOGZM2EY83 --as-of 2026-10-31 \\
        --terms "<what the terms of filings.xbrl.org and GLEIF say, as read today>"

Writes tests/golden/esef/<NAME>/cache/ (the filings list of the LEI as one page, every report's
xBRL-JSON without its text facts, every package's taxonomy without its report and images, the text of
the newest consolidated report, and GLEIF's record and ISINs of the LEI) and
tests/golden/esef/<NAME>/CAPTURED.txt (date, as-of, what was kept and left out, sizes, the terms as
read, and the SHA-256 of each original xBRL-JSON). Everything is downloaded, trimmed and read back
by the engine's own reader, and written whole beside the previous capture before it is swapped in:
a failure leaves it as it was. ``--terms`` left empty or as the placeholder is refused.
Nothing filed (added to the register) after ``--as-of`` is kept. A capture over ``--max-mb`` is
refused: trim more, or capture fewer years, never commit a large fixture by accident.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

from valor.esef.client import URL_FILINGS, USER_AGENT, ClientError, EsefClient, absolute, choose_reports
from valor.esef.fixtures import trim_filings, trim_package, trim_report, trim_xbrl_json
from valor.esef.report import ReportError, read_report
from valor.gleif import URL_ISINS, URL_RECORD
from valor.http import CachedFetcher, FetchError, Transport, _httpx_transport, seed_cache
from valor.identifiers import is_lei

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_DIR = ROOT / "tests" / "golden" / "esef"
_NAME = re.compile(r"[A-Z][A-Z0-9_]{1,30}")


def main(argv: list[str], *, transport: Transport = _httpx_transport, golden_dir: Path = GOLDEN_DIR,
         min_interval: float = 1.0) -> int:
    parser = argparse.ArgumentParser(prog="capture_esef")
    parser.add_argument("name", help="the folder name, in capitals (INDITEX)")
    parser.add_argument("lei")
    parser.add_argument("--as-of", required=True, help="keep only what was added on or before this day")
    parser.add_argument("--terms", required=True, help="the terms of use of the sources, as read today")
    parser.add_argument("--max-mb", type=float, default=3.0)
    args = parser.parse_args(argv)
    if not _NAME.fullmatch(args.name) or not is_lei(args.lei):
        print("capture_esef: NAME is capitals and digits, LEI a valid LEI", file=sys.stderr)
        return 1
    if not args.terms.strip() or "<" in args.terms or ">" in args.terms:
        print("capture_esef: --terms is what the terms of use say as read today, not left empty "
              "or as the placeholder", file=sys.stderr)
        return 1
    try:
        date.fromisoformat(args.as_of)
    except ValueError:
        print(f"capture_esef: {args.as_of!r} is not a day as YYYY-MM-DD", file=sys.stderr)
        return 1
    bodies: dict[str, bytes] = {}
    hashes: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        fetcher = CachedFetcher(Path(tmp), user_agent=USER_AGENT, transport=transport,
                                min_interval=min_interval)
        try:
            client = EsefClient(fetcher)
            items = []
            url = URL_FILINGS.format(lei=args.lei)
            while url:  # every page, as the client reads them
                page = json.loads(fetcher.get(url).body)
                items += page["data"]
                url = absolute(page["links"]["next"]) if (page.get("links") or {}).get("next") else ""
            bodies[URL_FILINGS.format(lei=args.lei)] = trim_filings(items, args.as_of)
            rows = [r for r in client.filings(args.lei) if r.date_added[:10] <= args.as_of]
            read = []
            for row in rows:
                if row.json_url:
                    original = fetcher.get(absolute(row.json_url), max_age_days=None).body
                    hashes.append(f"{row.filing_id} {hashlib.sha256(original).hexdigest()}")
                    trimmed = trim_xbrl_json(original)
                    before = read_report(original, filing_id=row.filing_id)
                    after = read_report(trimmed, filing_id=row.filing_id)
                    if (before.kind, before.fiscal_end, len(before.facts)) != (
                            after.kind, after.fiscal_end, len(after.facts)):
                        print(f"FINDING: trimming changes what the engine reads of {row.filing_id}",
                              file=sys.stderr)
                        return 1
                    bodies[absolute(row.json_url)] = trimmed
                    read.append((row, after))
                if row.package_url:
                    bodies[absolute(row.package_url)] = trim_package(
                        fetcher.get(absolute(row.package_url), max_age_days=None).body)
            chosen, ignored = choose_reports(read, args.lei)
            if not chosen:
                print("capture_esef: no consolidated report to freeze", file=sys.stderr)
                return 1
            newest = chosen[max(chosen)].row
            if newest.report_url:
                bodies[absolute(newest.report_url)] = trim_report(
                    fetcher.get(absolute(newest.report_url), max_age_days=None).body)
            for gleif in (URL_RECORD.format(lei=args.lei), URL_ISINS.format(lei=args.lei)):
                bodies[gleif] = fetcher.get(gleif).body
        except (FetchError, ClientError, ReportError, ValueError, KeyError, TypeError) as exc:
            print(f"capture_esef: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
    size = sum(len(b) for b in bodies.values())
    if size > args.max_mb * 1_000_000:
        print(f"capture_esef: {size} bytes is over the budget of {args.max_mb} MB: nothing was written",
              file=sys.stderr)
        return 1
    out = golden_dir / args.name / "cache"
    years = sorted(str(chosen[end].report.fiscal_year) for end in chosen)
    out.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".capture-", dir=out.parent))  # beside it: one rename away
    try:  # written whole beside the previous capture, then swapped in: a failure leaves it as it was
        for url, body in sorted(bodies.items()):
            seed_cache(stage / "cache", url, body, args.as_of)
        (stage / "CAPTURED.txt").write_text(
            f"{args.name} (LEI {args.lei}) captured {date.today().isoformat()} as of {args.as_of}: "
            f"{size} bytes, {len(rows)} filing(s), fiscal years {', '.join(years)}, newest report text "
            f"{newest.filing_id}, left out: {json.dumps(ignored, ensure_ascii=False)}\n"
            f"terms as read: {args.terms}\n" + "".join(f"sha256 {h}\n" for h in hashes),
            encoding="utf-8")
        if out.exists():
            out.rename(stage / "previous")
        (stage / "cache").rename(out)
        (stage / "CAPTURED.txt").replace(out.parent / "CAPTURED.txt")
    except OSError as exc:
        if (stage / "previous").exists() and not out.exists():
            (stage / "previous").rename(out)
        print(f"capture_esef: {exc}: the previous capture is kept", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    print(f"captured {args.name}: {size} bytes in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_capture_esef.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `12 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-17`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-17"
file = "src/valor/esef/fixtures.py"
old = '             if isinstance(v, dict) and "unit" in v.get("dimensions", {})}'
new = '             if isinstance(v, dict)}'
tests = ["tests/test_capture_esef.py"]
note = "the block-tagged notes are frozen: fixtures many times larger"

[[mutation]]
task = "p5-17"
file = "src/valor/esef/fixtures.py"
old = '    kept = [i for i in items if str(i["attributes"]["date_added"])[:10] <= as_of]'
new = '    kept = list(items)'
tests = ["tests/test_capture_esef.py"]
note = "a filing added after the capture day changes what the golden tests mean"

[[mutation]]
task = "p5-17"
file = "tools/capture_esef.py"
old = '    if size > args.max_mb * 1_000_000:'
new = '    if False:'
tests = ["tests/test_capture_esef.py"]
note = "a capture over the budget is written"

[[mutation]]
task = "p5-17"
file = "src/valor/esef/fixtures.py"
old = '    lines = html_to_text(body).splitlines()'
new = '    lines = html_to_text(body).splitlines()[:3]'
tests = ["tests/test_capture_esef.py"]
note = "the frozen report loses part of the text a citation is checked against"

[[mutation]]
task = "p5-17"
file = "tools/capture_esef.py"
old = '    if not args.terms.strip() or "<" in args.terms or ">" in args.terms:'
new = '    if not args.terms:'
tests = ["tests/test_capture_esef.py"]
note = "terms left blank or as the placeholder are written as read"

[[mutation]]
task = "p5-17"
file = "tools/capture_esef.py"
old = '''        if (stage / "previous").exists() and not out.exists():
            (stage / "previous").rename(out)'''
new = '''        pass'''
tests = ["tests/test_capture_esef.py"]
note = "a capture that fails after moving the previous one aside loses it"

[[mutation]]
task = "p5-17"
file = "tools/capture_esef.py"
old = '''            seed_cache(stage / "cache", url, body, args.as_of)'''
new = '''            seed_cache(out, url, body, args.as_of)'''
tests = ["tests/test_capture_esef.py"]
note = "a capture is written over the previous one, which a failure leaves half replaced"

[[mutation]]
task = "p5-17"
file = "tools/capture_esef.py"
old = '''        shutil.rmtree(stage, ignore_errors=True)'''
new = '''        pass'''
tests = ["tests/test_capture_esef.py"]
note = "a failed capture leaves its half-written copy beside the fixture"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-17
```

Esperado: 8 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 7, by error 1, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/esef/fixtures.py tests/test_capture_esef.py tools/capture_esef.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(tools): trim and capture frozen ESEF fixtures" -m "$TRAILERS"
```

### Task 18: Las pruebas doradas ESEF (se saltan hasta la captura)

Las pruebas del motor sobre datos reales congelados de Inditex, Diageo y Unilever (y los 20-F de Diageo y Unilever). Se escriben ahora, sin red, y se saltan mientras no estén los datos de la Task 21; con `VALOR_REQUIRE_ESEF_GOLDEN=1` un dato que falta falla. Afirman lo que la decisión 0002 vio en vivo (años, cierres verdaderos, moneda, cuatro ingresos) y lo que debe valer para cualquier empresa (un informe por año, la identidad del balance, las anclas, nada comparado entre monedas), más las cifras comprobadas a mano en `tests/golden/esef/SOURCES.md`, que rellena quien capture.

Decisiones fuera de la spec:

1. **Una variable aparte, `VALOR_REQUIRE_ESEF_GOLDEN`**, para que la puerta de siempre (`VALOR_REQUIRE_GOLDEN=1`) no falle antes de la captura; tras la Task 21 la puerta usa las dos.
2. **Ninguna cifra escrita de memoria**: los ingresos son los que la decisión 0002 midió en los propios informes (Inditex 38.632 y 39.864 M EUR, Diageo 27.762 M USD, Unilever 52.479 y 50.503 M EUR); el resto lo comprueba una persona contra el informe publicado, con su página y su fila, y una diferencia es un hallazgo (la regla 15 del Plan 1).
3. **Lo que la decisión 0002 no estableció no se afirma**: si el registro no da paquetes, las anclas solo tienen que decir por qué; si el 20-F de Diageo está en otra moneda, el contraste solo tiene que decirlo.
4. **`SOURCES.md` acepta comas de miles** (`27,762`) y una fila de una empresa conocida que no se lee es un error, nunca se salta (`checked(text)`).
5. **Se mide qué métricas deja sin valor una línea `note_only`** (`measured`: el capex de mantenimiento, el FCF, el EBIT sin arrendamientos, el ROIC con arrendamientos y la cobertura de intereses, en los dos últimos años): con datos, la prueba imprime la tabla que la Task 21 copia a la decisión 0010; leer esas líneas de las notas es del Plan 6.
6. **La adopción de NIIF 16 de Unilever se exige presente** (`("ifrs16", 2019) in ...`), no como único evento: el 20-F puede mostrar otros.
7. **Sin filas de mutación aquí**: estas pruebas se saltan sin datos; las suyas llegan con la Task 21.

**Files:**
- Create: `tests/golden/esef/SOURCES.md`, `tests/test_esef_golden.py`

**Interfaces:**
- Consumes: `fetch_esef` (Task 11), `fetch_sec(..., ifrs_mapping)` (Task 12), `merge` (Task 13), `load_ifrs`, `load_us_gaap`, `SecClient`, `Store`.
- Produces: `tests/test_esef_golden.py` (`COMPANIES`, `MIN_CHECKED`, `checked(text=None)`, `MEASURED`, `measured(g, years)`), `tests/golden/esef/SOURCES.md`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (15 funciones de prueba nuevas)

Fichero `tests/golden/esef/SOURCES.md`:

````markdown
# ESEF golden sources

Every figure the ESEF golden tests assert (`tests/test_esef_golden.py`), checked by hand once against
the company's published annual report (the PDF on its investor-relations site or the national
officially appointed mechanism), with the page and the printed row it was read in. Filled in by the
person who ran the capture (Plan 5, Task 21); a row is never edited to make the engine pass: a
difference is a finding. Values in millions of the reporting currency, as printed (a cost or an
outflow with its sign as the engine stores it: negative for a payment), with a point for decimals and,
if wanted, commas between thousands (`27,762`); a row of a known company that does not read fails the
tests, it is never skipped.

| Company | Line | FY | Value | Report | Page | Printed row |
|---|---|---|---|---|---|---|
````

Fichero `tests/test_esef_golden.py`:

````python
"""The engine on frozen real ESEF data (spec, «Testing»: «Raw SEC and ESEF responses for 4-5 known
companies ... normalised lines asserted against their published statements, checked by hand once and
recorded in the test»). Inditex (Spain, ESEF, year to 31 January, language twins), Diageo (UK, UKSEF,
year to 30 June, reports in USD, a 20-F at the SEC) and Unilever (UK and Netherlands, jurisdiction
twins, an API period end that is a filing date, a 20-F at the SEC that shows the IFRS 16 adoption).

The fixtures are captured once with the network (Plan 5, Task 21, `tools/capture_esef.py` and
`tools/capture_golden.py`); without them every test here is skipped, and with
``VALOR_REQUIRE_ESEF_GOLDEN=1`` a missing fixture fails. What is asserted: what decision 0002 saw live
(the years, the true period ends, the currency, four revenues) and what must hold for any company (one
report a year, the balance identity, the anchors of the extensions, no comparison across currencies);
the hand-checked figures of ``tests/golden/esef/SOURCES.md``.
"""

from __future__ import annotations

import os
import re
import shutil
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from valor.analysis import YEARLY
from valor.calc import Grid
from valor.chart import load_ifrs, load_us_gaap
from valor.esef.client import EsefClient
from valor.esef.pipeline import fetch_esef
from valor.http import CachedFetcher
from valor.model import Source, Status
from valor.pipeline import fetch_sec
from valor.precedence import merge
from valor.sec.client import SecClient
from valor.store import Store

GOLDEN = Path(__file__).parent / "golden"
SOURCES = GOLDEN / "esef" / "SOURCES.md"
M = Decimal(10**6)
MIN_CHECKED = 8  # hand-checked figures per company once the fixtures are there
# What decision 0002 observed on filings.xbrl.org (2026-10-21): fiscal year -> true period end, and
# the revenue the reports tag (millions).
COMPANIES = {
    "INDITEX": {"lei": "549300TTCXZOGZM2EY83", "currency": "EUR", "sec": None,
                "ends": {y: f"{y + 1}-01-31" for y in range(2020, 2026)},
                "revenue": {2024: "38632", 2025: "39864"}},
    "DIAGEO": {"lei": "213800ZVIELEA55JMJ32", "currency": "USD", "sec": "DEO",
               "ends": {y: f"{y}-06-30" for y in range(2022, 2027)}, "revenue": {2026: "27762"}},
    "UNILEVER": {"lei": "549300MKFYEKVRWML317", "currency": "EUR", "sec": "UL",
                 "ends": {y: f"{y}-12-31" for y in range(2021, 2026)},
                 "revenue": {2024: "52479", 2025: "50503"}},
}


def _cache(name: str) -> Path:
    cache = GOLDEN / "esef" / name / "cache"
    if not cache.is_dir():
        message = f"no frozen ESEF fixture for {name}: Plan 5, Task 21 (tools/capture_esef.py)"
        if os.environ.get("VALOR_REQUIRE_ESEF_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return cache


class World:
    def __init__(self, name: str, root: Path):
        self.spec = COMPANIES[name]
        shutil.copytree(_cache(name), root / "cache")
        if self.spec["sec"] and (GOLDEN / self.spec["sec"] / "cache").is_dir():
            shutil.copytree(GOLDEN / self.spec["sec"] / "cache", root / "cache", dirs_exist_ok=True)
        self.fetcher = CachedFetcher(root / "cache", offline=True)
        self.store = Store(root / "valor.sqlite")
        self.chart, self.ifrs = load_ifrs()
        self.report = fetch_esef(self.store, EsefClient(self.fetcher), self.fetcher, root / "docs",
                                 self.chart, self.ifrs, self.spec["lei"], name=name,
                                 fetched_on=date(2026, 10, 31))
        self.company = self.store.company(self.spec["lei"])
        self.facts = {(f.line_item, f.fiscal_year): f for f in self.store.facts(self.company.company_id)}


@pytest.fixture(scope="module", params=sorted(COMPANIES))
def world(request, tmp_path_factory):
    return World(request.param, tmp_path_factory.mktemp(request.param.lower()))


def test_the_years_are_labelled_from_the_true_period_end(world):
    for year, end in world.spec["ends"].items():
        assert world.report.reports[str(year)]["period_end"] == end, (year, world.report.reports)


def test_the_reporting_currency_is_read_from_the_facts(world):
    assert world.company.currency == world.spec["currency"]


def test_the_revenue_decision_0002_saw_is_the_engines(world):
    for year, millions in world.spec["revenue"].items():
        revenue = world.facts[("revenue", year)]
        assert (revenue.status, revenue.value) == (Status.OFFICIAL, Decimal(millions) * M), (year, revenue)
        assert revenue.source == Source.ESEF_XBRL and revenue.concept == "ifrs-full:Revenue"


def test_every_year_has_its_revenue_and_assets_or_says_why(world):
    for year in world.spec["ends"]:
        for line in ("revenue", "total_assets"):
            f = world.facts[(line, year)]
            assert f.value is not None or (f.reason or "").startswith("other_currency:"), (line, year, f)


def test_the_balance_identity_holds_in_every_year_with_a_balance_sheet(world):
    passed = set(world.company.detail["integrity_passed"].get("bs_balance", []))
    with_balance = {y for y in world.spec["ends"] if world.facts[("total_assets", y)].value is not None}
    failed = [r for r in world.company.detail["integrity"] if r["identity"] == "bs_balance"]
    assert with_balance <= passed, failed


def test_one_report_a_year_and_the_twins_agree_or_are_conflicts(world):
    conflicts = sum(1 for f in world.facts.values() if f.reason == "conflict:twins")
    disagreements = sum(r["disagreements"] for r in world.report.reports.values())
    assert (conflicts == 0) == (disagreements == 0)
    assert all(not i["why"].startswith("other_entity") for i in world.report.ignored)


def test_every_unmapped_extension_carries_its_evidence_and_the_anchors_are_read(world):
    gaps = world.store.gaps(world.company.company_id)
    assert gaps and all(set(g["detail"]) == {"label", "definition", "anchors"} for g in gaps)
    packages = {k: v for k, v in world.report.extension_scan.items() if k.endswith(":package")}
    if any(v == "ok" for v in packages.values()):  # a register without packages says so, per report
        assert any(g["detail"]["anchors"] for g in gaps)
        assert all(a["concept"].startswith("ifrs-full:") for g in gaps for a in g["detail"]["anchors"])
    else:
        assert all(v.startswith("source_unavailable:") for v in packages.values())


def test_the_newest_report_is_stored_for_citations(world):
    docs = world.store.documents(world.company.company_id, kind="esef_report")
    newest = world.report.reports[str(max(world.spec["ends"]))]["filing"]
    assert newest in {d.accession for d in docs}


def test_the_20f_cross_check_compares_only_in_one_currency(world, tmp_path):
    ticker = world.spec["sec"]
    if ticker is None or not (GOLDEN / ticker / "cache").is_dir():
        pytest.skip("no SEC fixture for this company")
    chart, us = load_us_gaap()
    sec = fetch_sec(world.store, SecClient(world.fetcher), world.fetcher, tmp_path / "docs", chart, us,
                    _cik(world.fetcher, ticker), ifrs_mapping=world.ifrs)
    theirs = world.store.facts(sec.company_id, source=Source.SEC_XBRL)
    mine = world.store.facts(world.company.company_id, source=Source.ESEF_XBRL)
    _, summary = merge(mine, theirs)
    if summary["compared_years"]:
        assert [c for c in summary["conflicts"] if c["line_item"] in ("revenue", "total_assets")] == []
    else:
        assert any(e["why"] == "another currency" for e in summary["not_compared"])


def test_unilevers_20f_shows_the_ifrs_16_adoption_in_2019(tmp_path):
    if not (GOLDEN / "UL" / "cache").is_dir():
        pytest.skip("no SEC fixture for Unilever")
    shutil.copytree(GOLDEN / "UL" / "cache", tmp_path / "cache")
    fetcher = CachedFetcher(tmp_path / "cache", offline=True)
    store = Store(tmp_path / "v.sqlite")
    chart, us = load_us_gaap()
    fetch_sec(store, SecClient(fetcher), fetcher, tmp_path / "docs", chart, us, _cik(fetcher, "UL"),
              ifrs_mapping=load_ifrs()[1])
    company = store.company("UL")
    assert company.accounting_standard == "ifrs-full"
    assert ("ifrs16", 2019) in [(e["id"], e["first_fiscal_year"]) for e in company.detail["basis_events"]]


def _cik(fetcher: CachedFetcher, ticker: str) -> str:
    [match] = [c for c in SecClient(fetcher).candidates(ticker) if ticker in c.tickers]
    return match.cik


# A value as printed: digits, a point for decimals and, optionally, commas between thousands.
ROW = re.compile(r"^\| (?P<company>[A-Z]+) \| (?P<line>[a-z_]+) \| (?P<fy>\d{4}) \| "
                 r"(?P<value>-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?) \|")


def checked(text: str | None = None) -> dict[str, list[tuple[str, int, Decimal]]]:
    """The hand-checked rows; a row of a known company that does not read is an error, never skipped."""
    out: dict[str, list[tuple[str, int, Decimal]]] = {}
    for line in (SOURCES.read_text(encoding="utf-8") if text is None else text).splitlines():
        m = ROW.match(line)
        if m:
            value = Decimal(m["value"].replace(",", ""))
            out.setdefault(m["company"], []).append((m["line"], int(m["fy"]), value))
        elif any(line.startswith(f"| {name} |") for name in COMPANIES):
            raise ValueError(f"a row of SOURCES.md that does not read: {line!r}")
    return out


# The metrics a line given only in the notes (note_only) can leave unknown (Plan 5, Task 21 records
# what these measure in decision 0010; reading the notes is Plan 6).
MEASURED = [("cash", "maintenance_capex"), ("cash", "fcf"), ("solidity", "ebit_without_leases"),
            ("returns", "roic_with_leases"), ("solidity", "interest_cover")]


def measured(g: Grid, years: list[int]) -> list[tuple[str, int, str]]:
    """Each measured metric of each year: its value, or why it is unknown."""
    rows = []
    for group, name in MEASURED:
        for y in years:
            val = YEARLY[group][name](g, y)
            rows.append((name, y, str(val.value) if val.value is not None else f"unknown: {val.reason}"))
    return rows


def test_the_hand_checked_figures_are_the_engines(world):
    name = next(k for k, v in COMPANIES.items() if v is world.spec)
    rows = checked().get(name, [])
    if os.environ.get("VALOR_REQUIRE_ESEF_GOLDEN") == "1":
        assert len(rows) >= MIN_CHECKED, f"{name}: fill tests/golden/esef/SOURCES.md (Plan 5, Task 21)"
    for line, year, millions in rows:
        f = world.facts[(line, year)]
        assert f.value == millions * M, (line, year, f.value, f.reason)


def test_the_sources_file_reads_its_rows():
    text = "| INDITEX | revenue | 2025 | 39864 | x | 12 | Ventas |\n| a | b |\n"
    assert [ROW.match(t) is not None for t in text.splitlines()] == [True, False]


def test_the_sources_file_reads_thousands_and_refuses_a_row_it_cannot_read():
    text = ("| DIAGEO | revenue | 2026 | 27,762 | x | 3 | Net sales |\n"
            "| DIAGEO | cfo | 2026 | -1,234.5 | x | 9 | |\n")
    assert checked(text) == {"DIAGEO": [("revenue", 2026, Decimal("27762")),
                                        ("cfo", 2026, Decimal("-1234.5"))]}
    with pytest.raises(ValueError, match="does not read"):
        checked("| INDITEX | revenue | 2025 | 39.864,0 | x | 12 | Ventas |\n")


def test_the_measure_names_the_note_only_line_that_leaves_a_metric_unknown():
    from metric_support import C, grid
    g = grid({"revenue": [1000, 1000], "cfo": [400, 400], "capex_ppe": [-100, -100],
              "ppe_net": [500, 500], "dep_ppe": [C(None, reason="note_only")] * 2,
              "ebit": [100, 100], "interest_expense_debt": [C(None, reason="note_only")] * 2},
             years=[2024, 2025])
    rows = {(name, y): text for name, y, text in measured(g, [2024, 2025])}
    assert len(rows) == 2 * len(MEASURED)
    assert rows[("fcf", 2025)] == "unknown: missing_input:dep_ppe@2025(note_only)"
    assert rows[("interest_cover", 2025)] == "unknown: missing_input:interest_expense_debt@2025(note_only)"


def test_the_metrics_a_note_only_line_leaves_unknown_are_measured(world):
    g = Grid(world.facts.values(), world.company.detail.get("basis_events", ()))
    rows = measured(g, g.years[-2:])
    name = next(k for k, v in COMPANIES.items() if v is world.spec)
    print("\n".join(f"| {name} | {metric} | {y} | {text} |" for metric, y, text in rows))  # for 0010
    assert "unknown: None" not in [text for *_, text in rows]  # an unknown always says why
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_golden.py
```

Esperado: `3 passed, 34 skipped`: sin los datos de la Task 21 las pruebas doradas se saltan; pasan las tres que no los necesitan (el formato de `SOURCES.md`, sus comas de miles y la medida de las métricas). Esas dos últimas se comprobaron en rojo contra los ayudantes de la versión revisada del plan (`checked()` sin texto y sin `measured`): `2 failed, 1 passed, 34 skipped`. Con `VALOR_REQUIRE_ESEF_GOLDEN=1`, fallan las de los datos.

- [ ] **Step 3: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_golden.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `3 passed, 34 skipped`; `ruff` sin salida.

- [ ] **Step 4: Commit**

```bash
git add tests/golden/esef/SOURCES.md tests/test_esef_golden.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test(esef): golden tests on frozen ESEF data, skipped until the capture" -m "$TRAILERS"
```

### Task 19: La skill aprende las empresas ESEF: `SKILL.md`, el contrato y la guía de investigación

La skill solo nombra lo que `contract.toml` lista, y una prueba compara el contrato con la CLI real. Esta tarea enseña a la skill el camino europeo: `find` por ISIN o LEI, `fetch` por LEI con `--ticker`, `--isin`, `--sec` y `--primary`, los campos nuevos (`reports`, `ignored`, `cross_check`), el hueco `note_only`, las anclas como prueba de una override, las lecturas `ifrs15`/`ifrs9`, la cotización a mano de una acción europea y el OAM nacional cuando el registro no tiene a la empresa; y la guía de investigación sustituye «come with Plan 5» por las fuentes europeas (informe financiero anual, gobierno corporativo y retribuciones, operaciones de directivos del artículo 19 del MAR, participaciones significativas).

Decisiones fuera de la spec:

1. **Volver a bajar una empresa ESEF**: la skill dice que se hace por su LEI o por el `--ticker` con que se bajó, y que el motor conserva el ticker, el ISIN y el enlace al 20-F (una prueba fija la frase y una mutación la vigila).
2. **El contrato se prueba también sobre una empresa ESEF**: la prueba del contrato corre `find`, `fetch --sec` y `gaps` sobre el mundo inventado de las Tasks 11 y 14, para que cada campo que la skill lee exista en una respuesta real.
3. **La versión del contrato pasa a `2026.5`.**
4. **La plantilla ya pega `identity`** (Task 16); aquí no cambia.

**Files:**
- Modify: `plugin/skills/value-analyst/SKILL.md`, `plugin/skills/value-analyst/contract.toml`, `plugin/skills/value-analyst/references/research.md`, `tests/test_skill_contract.py`, `tests/test_skill_template.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `plugin/skills/value-analyst/SKILL.md`, `contract.toml`, `references/research.md`; `tests/test_skill_contract.py` (`answers`, `ask`), `tests/test_skill_template.py`; el mundo de `tests/esef_support.py`.
- Produces: la skill y su contrato para ESEF.

- [ ] **Step 1: Escribir las pruebas, que fallan** (1 funciones de prueba nuevas)

En `tests/test_skill_contract.py`, sustituye:

````python
        assert code == 0, (name, got[name])
    text = data / "documents" / "policy.txt"
````

por:

````python
        assert code == 0, (name, got[name])
    # an ESEF company with its 20-F (Plan 5), invented and frozen offline: the fields of its answers
    from esef_support import LEI, SEC_CIK, sec_20f_rows, seed_esef_world, seed_gleif

    from factories import facts_payload, seed_sec, seed_tickers
    seed_esef_world(data / "cache")
    seed_gleif(data / "cache")
    seed_tickers(data / "cache", [(SEC_CIK, "EJM", "Ejemplo Industrial SA")])
    seed_sec(data / "cache", cik=SEC_CIK, name="Ejemplo Industrial SA", ticker="EJM", sic="2300",
             facts=facts_payload(SEC_CIK, "Ejemplo Industrial SA", sec_20f_rows()), filings=[])
    for name, argv in {"find (esef)": ("find", LEI),
                       "fetch (esef)": ("fetch", LEI, "--sec", "EJM", "--ticker", "EJM"),
                       "gaps (esef)": ("gaps", LEI)}.items():
        code, got[name] = ask(data, *argv)
        assert code == 0, (name, got[name])
    text = data / "documents" / "policy.txt"
````

En `tests/test_skill_contract.py`, sustituye:

````python
    assert FILING  # the frozen filing the delivered note cites
````

por:

````python
    assert FILING  # the frozen filing the delivered note cites


def test_the_skill_says_how_an_esef_company_is_fetched_again():
    """By its LEI or the ``--ticker`` it was first given (Plan 5): the engine keeps what it was given."""
    prose = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
    assert "never by a ticker" not in prose
    assert ("fetch it again by its LEI or by the `--ticker` it was first given: the ticker, the ISIN and "
            "the link to the 20-F are kept") in prose
    assert prose.count("(an ESEF filer: its LEI or that ticker)") == 2
````

En `tests/test_skill_template.py`, sustituye:

````python
        "US filers", "DEF 14A", "Form 4", "come with Plan 5",
````

por:

````python
        "US filers", "DEF 14A", "Form 4", "officially appointed mechanism", "article 19",
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_skill_contract.py tests/test_skill_template.py
```

Esperado: `2 failed, 23 passed`; el primer error: `AssertionError: assert 'fetch it again by its LEI or by the `--ticker` it was first given: the ticker, the ISIN and the link to the 20-F are kept' in '--- name: value-analyst description: Analyse a listed non-financial company with value-investing criteria (Lynch, Gra...r skip a step of the full workflow to save time, and never shorten the report: only the summary is bound to two pages.'`.

- [ ] **Step 3: Implementar**

En `plugin/skills/value-analyst/SKILL.md`, sustituye:

````markdown
1. **Resolve the company.** `valor find <name|ticker>` answers with exit code 0 whatever it finds. Read
   `total`, `ambiguous` and `candidates`.
   - If `total` is 0, nothing matched: tell Josemi and ask for another name or the ticker. Never guess.
   - If `ambiguous` is true, show Josemi the `candidates[].name` and `candidates[].tickers` and ask. Never
     choose. (`fetch` of an ambiguous name answers the error `ambiguous` (exit code 2).)
   - Once Josemi has chosen, run `valor find <TICKER>` of the chosen one: with three candidates or fewer,
     `candidates[].in_scope` comes. If it is false, or `fetch` answers `out_of_scope` (exit code 3), stop
     and say why: financial companies are out of phase 1.
2. **Fetch twelve years.** `valor fetch <TICKER> --years 12`. Read these fields of its answer, and do
   with each what is said:
````

por:

````markdown
1. **Resolve the company.** `valor find <name|ticker|ISIN|LEI>` looks in the SEC and in the ESEF register
   (filings.xbrl.org; an ISIN through GLEIF) and answers with exit code 0 whatever it finds (a register
   that cannot be asked is said, never skipped). Read `total`, `ambiguous` and `candidates`; each candidate says
   its `candidates[].source`: an SEC registrant has `candidates[].cik`, an ESEF filer `candidates[].lei` and
   `candidates[].esef_filings`.
   - If `total` is 0, nothing matched: tell Josemi and ask for another name, the ticker or the ISIN. Never
     guess. If the answer has `esef_search` or `gleif`, that register could not be asked: say so.
   - An ESEF candidate whose `candidates[].reason` is `source_unavailable:not_indexed` has no report in the
     register: the annual reports are at the national officially appointed mechanism (CNMV, AMF, the FCA's
     National Storage Mechanism, AFM, Consob, the Unternehmensregister); importing them as PDF is a later
     plan: tell Josemi and stop.
   - If `ambiguous` is true, show Josemi the `candidates[].name` with their `candidates[].tickers` or their
     LEI and ask. Never choose. (`fetch` of an ambiguous name answers the error `ambiguous` (exit code 2).)
     A European company with a 20-F is often both: an SEC candidate and an ESEF one with the same name.
   - Once Josemi has chosen an SEC registrant, run `valor find <TICKER>` of the chosen one: with three
     candidates or fewer, `candidates[].in_scope` comes. If it is false, or `fetch` answers
     `out_of_scope` (exit code 3), stop and say why: financial companies are out of phase 1 (for an ESEF
     filer `fetch` says it from the bank, insurer or property elements of its own statements).
2. **Fetch twelve years.** `valor fetch <TICKER> --years 12` for an SEC registrant. For an ESEF filer
   `valor fetch <LEI> --years 12 --ticker <exchange ticker>` the first time (by its LEI or one of its
   ISINs; `--ticker` names the note, `--isin` records the ISIN of the share and GLEIF must link it to the
   LEI, else `isin_not_of_lei`); after that, fetch it again by its LEI or by the `--ticker` it was first
   given: the ticker, the ISIN and the link to the 20-F are kept (`--sec` fetches the 20-F again). If the
   same company files a 20-F, add `--sec <TICKER>`: the 20-F is the cross-check of the ESEF years and gives
   the years before them; the primary source is the ESEF report of the home listing unless the primary
   listing is in the US (`--primary sec`, and the Ficha says why). An
   ESEF answer also has `reports` (the report used for each fiscal year, its twins and how many figures
   they disagree on: each such figure is a conflict), `ignored` (parent-only or untagged reports, never
   used) and, with `--sec`, `cross_check`: `cross_check.summary.conflicts` are figures the two sources give
   differently (each is «—» in the tables with both values: say it in «Lo que no sé»),
   `cross_check.summary.cross_check_years` the years only the 20-F gives, and
   `cross_check.summary.not_compared` what could not be compared (another currency is never converted).
   `not_indexed` is the register without the company: as in step 1. Read these fields of either answer,
   and do with each what is said:
````

En `plugin/skills/value-analyst/SKILL.md`, sustituye:

````markdown
   - If the evidence says the concept *is* a chart line on the same basis, apply `valor override <TICKER>
     <concept> <line_item> --from <date> --to <date> --reason "<label, definition, evidence>"` (with
     `--semantic` when it changes what the figure means, `--sign -1` for an outflow tagged positive), then
     `valor fetch <TICKER>` again. If the evidence is not enough, leave the gap: it is «no lo sé».
````

por:

````markdown
     An ESEF extension brings them in `unmapped_extensions[].detail.label` and
     `unmapped_extensions[].detail.definition`, with its `unmapped_extensions[].detail.anchors` (each an IFRS
     element in `unmapped_extensions[].detail.anchors[].concept` and its `unmapped_extensions[].detail.anchors[].relation`,
     `narrower_than` when the extension is a part of it): the anchor is evidence for the override, never the
     reason alone; the label and the definition must say it is the line on the same basis (a «net sales»
     narrower than `ifrs-full:Revenue` is revenue on another basis: `valor override ... --semantic`).
   - In ESEF years a line the report gives only in its notes is `note_only` (the notes are text, not
     figures): it is not a gap you can close with an override; say in «Lo que no sé» which lines and why.
   - If the evidence says the concept *is* a chart line on the same basis, apply `valor override <TICKER>
     <concept> <line_item> --from <date> --to <date> --reason "<label, definition, evidence>"` (with
     `--semantic` when it changes what the figure means, `--sign -1` for an outflow tagged positive), then
     `valor fetch <TICKER>` again (an ESEF filer: its LEI or that ticker). If the evidence is not enough,
     leave the gap: it is «no lo sé».
````

En `plugin/skills/value-analyst/SKILL.md`, sustituye:

````markdown
     say the method; the filing must be the one of the adoption year or the next. A refusal is one of
     `reading_quote_standard`, `reading_quote_method`, `reading_filing_year`, `reading_unknown_document`,
     `reading_exists`, `citation_quote_not_found`, `citation_quote_elsewhere` or `citation_quote_too_short`:
     fix what it says, never loosen the quotation to make it pass.
   - Every override and every reading will be a mandatory question of the interrogation. To take one back:
     `valor override remove <id>` or `valor basis-reading remove <id>`, then `valor fetch <TICKER>` again.
````

por:

````markdown
     say the method; the filing must be the one of the adoption year or the next. An IFRS filer reads IFRS 15
     and IFRS 9 instead, the same way, with ifrs15 or ifrs9 in place of asc606 (the quotation names IFRS 15
     or IFRS 9 and the method in the filer's words; IFRS 16 needs no reading: the tags show it). A
     refusal is one of `reading_quote_standard`, `reading_quote_method`, `reading_filing_year`,
     `reading_unknown_document`, `reading_exists`, `reading_wrong_standard` (the event is not of the
     company's standard), `citation_quote_not_found`, `citation_quote_elsewhere` or
     `citation_quote_too_short`: fix what it says, never loosen the quotation to make it pass.
   - Every override and every reading will be a mandatory question of the interrogation. To take one back:
     `valor override remove <id>` or `valor basis-reading remove <id>`, then `valor fetch <TICKER>` again
     (an ESEF filer: its LEI or that ticker).
````

En `plugin/skills/value-analyst/SKILL.md`, sustituye:

````markdown
   - Any other value: stop and tell Josemi.
````

por:

````markdown
   - Any other value: stop and tell Josemi.

   Alpha Vantage gives only US symbols: for an ESEF filer expect `single_source` or `unavailable` and give
   the close of its home exchange as above, in its currency (`--currency EUR`, `GBP`; never pence).
````

En `plugin/skills/value-analyst/contract.toml`, sustituye:

````toml
version = "2026.2"

[commands.find]
reads = ["ambiguous", "total", "candidates", "candidates.cik", "candidates.name", "candidates.tickers", "candidates.in_scope"]
errors = []  # find never fails: no match is `total` 0

[commands.fetch]
reads = ["fiscal_years", "restated_years", "inconsistent_years", "extension_scan", "overrides", "notes"]
````

por:

````toml
version = "2026.5"

[commands.find]
reads = ["ambiguous", "total", "candidates", "candidates.cik", "candidates.name", "candidates.tickers", "candidates.in_scope", "candidates.source", "candidates.lei", "candidates.esef_filings", "candidates.reason"]
optional_reads = ["esef_search", "gleif"]  # a register that could not be asked
errors = []  # no match is `total` 0; a register that cannot be read is the generic `fetch` of main

[commands.fetch]
reads = ["fiscal_years", "restated_years", "inconsistent_years", "extension_scan", "overrides", "notes", "reports", "ignored", "cross_check", "cross_check.summary.conflicts", "cross_check.summary.cross_check_years", "cross_check.summary.not_compared"]
````

En `plugin/skills/value-analyst/contract.toml`, sustituye:

````toml
reads = ["unavailable_or_disputed", "unavailable_or_disputed.line_item", "unavailable_or_disputed.fiscal_year", "unavailable_or_disputed.reason", "unmapped_extensions", "overrides", "basis_readings", "also_reported_not_used", "not_in_latest_presentation", "official_inconsistent"]
````

por:

````toml
reads = ["unavailable_or_disputed", "unavailable_or_disputed.line_item", "unavailable_or_disputed.fiscal_year", "unavailable_or_disputed.reason", "unmapped_extensions", "overrides", "basis_readings", "also_reported_not_used", "not_in_latest_presentation", "official_inconsistent", "unmapped_extensions.detail.label", "unmapped_extensions.detail.definition", "unmapped_extensions.detail.anchors", "unmapped_extensions.detail.anchors.concept", "unmapped_extensions.detail.anchors.relation"]
````

En `plugin/skills/value-analyst/contract.toml`, sustituye:

````toml
engine = ["no_mapping", "source_unavailable", "unscannable", "company", "message", "error", "code", "where"]
````

por:

````toml
engine = ["no_mapping", "source_unavailable", "unscannable", "company", "message", "error", "code", "where", "note_only", "narrower_than"]
````

En `plugin/skills/value-analyst/references/research.md`, sustituye:

````markdown
This plan analyses US filers (SEC). Their sources are the 10-K (Items 1, 1A, 7 and the segment note), the
auditor's report, the proxy statement (DEF 14A) for pay, ownership and related parties, and Form 4 for
insider trades. Sources for companies outside the US (annual reports of a national register, the
remuneration report, national registers of managers' transactions) come with Plan 5.
````

por:

````markdown
For US filers (SEC) the sources are the 10-K (Items 1, 1A, 7 and the segment note), the auditor's report,
the proxy statement (DEF 14A) for pay, ownership and related parties, and Form 4 for insider trades.

For a company outside the US (ESEF/UKSEF) the stored ESEF report is the annual financial report itself:
the management report, the consolidated statements with their notes and the auditor's report. Cite it by
its filing id and the heading: `«...» [cita: <filing id>, Note 2 - Accounting policies]`. Beside it read
the corporate governance and remuneration reports (often separate documents at the national officially
appointed mechanism: CNMV, AMF, the FCA's National Storage Mechanism, AFM, Consob, the
Unternehmensregister), the notifications of managers' transactions (Market Abuse Regulation, article 19:
CNMV «operaciones de directivos», AMF BDIF, FCA RNS) and of major holdings, all tier A once stored with
`valor snapshot`. A 20-F at the SEC, when the company files one, is a filing too.
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_skill_contract.py tests/test_skill_template.py
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: `25 passed`; `ruff` sin salida.

- [ ] **Step 5: Filas de mutación** (`p5-19`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-19"
file = "plugin/skills/value-analyst/contract.toml"
old = '"candidates.source", "candidates.lei", '
new = '"candidates.source", '
tests = ["tests/test_skill_contract.py"]
note = "the skill reads the LEI of a candidate the contract does not list"

[[mutation]]
task = "p5-19"
file = "plugin/skills/value-analyst/SKILL.md"
old = 'same company files a 20-F, add `--sec <TICKER>`:'
new = 'same company files a 20-F, add `--cross-check <TICKER>`:'
tests = ["tests/test_skill_contract.py"]
note = "the skill passes an option fetch does not have"

[[mutation]]
task = "p5-19"
file = "plugin/skills/value-analyst/contract.toml"
old = '"cross_check", "cross_check.summary.conflicts",'
new = '"cross_check", "cross_check.summary.conflictos",'
tests = ["tests/test_skill_contract.py"]
note = "the contract reads a field of the cross-check that fetch does not give"

[[mutation]]
task = "p5-19"
file = "plugin/skills/value-analyst/references/research.md"
old = '''Beside it read
the corporate governance and remuneration reports (often separate documents at the national officially
appointed mechanism:'''
new = '''Beside it read
the corporate governance and remuneration reports (often separate documents at the national
register:'''
tests = ["tests/test_skill_template.py"]
note = "the research guide no longer sends the skill to the officially appointed mechanism"

[[mutation]]
task = "p5-19"
file = "plugin/skills/value-analyst/SKILL.md"
old = '''   LEI, else `isin_not_of_lei`); after that, fetch it again by its LEI or by the `--ticker` it was first
   given: the ticker, the ISIN and the link to the 20-F are kept'''
new = '''   LEI, else `isin_not_of_lei`); never fetch it by a ticker'''
tests = ["tests/test_skill_contract.py"]
note = "the skill tells Claude an ESEF company is never fetched again by its ticker"
````

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-19
```

Esperado: 5 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; al final `KILLS by assertion 5, by error 0, unknown 0`.

- [ ] **Step 6: Commit**

```bash
git add plugin/skills/value-analyst/SKILL.md plugin/skills/value-analyst/contract.toml plugin/skills/value-analyst/references/research.md tests/test_skill_contract.py tests/test_skill_template.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(skill): ESEF companies in the workflow, the contract and the research guide" -m "$TRAILERS"
```

### Task 20: Documentación: la decisión 0010 y el README

La decisión que el plan toma, escrita donde la busca quien venga después (el número 0009 queda para el primer análisis real de EE. UU., Task 18 del Plan 4), y el README al día: qué hace el Plan 5, cómo se capturan los datos ESEF y sus límites conocidos.

**Files:**
- Create: `docs/decisions/0010-esef-ifrs.md`
- Modify: `README.md`

**Interfaces:**
- Consumes: todo el plan.
- Produces: `docs/decisions/0010-esef-ifrs.md`; `README.md`.

- [ ] **Step 1: Implementar**

En `README.md`, sustituye:

````markdown
(`python tools/verify_golden_sources.py`).
````

por:

````markdown
(`python tools/verify_golden_sources.py`). ESEF: `python tools/capture_esef.py INDITEX <LEI> --as-of
<day> --terms "<terms as read>"`; the ESEF golden tests skip without their fixtures, and
`VALOR_REQUIRE_ESEF_GOLDEN=1` makes a missing one fail; their hand-checked figures are in
`tests/golden/esef/SOURCES.md`.

Known limits of plan 5: a line given only in the notes of an ESEF report is `note_only` (the PDF import of
plan 6 may read it); an ESEF company has no cover share count, so its market capitalisation is missing
until plan 7; quotes of European shares are given by hand; standard IFRS concepts that no line maps are
not listed as gaps (only extensions are); the IFRS candidate names were written from the IFRS taxonomy and
are proved on the frozen data of Task 21.
````

En `README.md`, sustituye:

````markdown
and the network. Plan 5: ESEF/UKSEF, the IFRS mapping, GLEIF/ISIN,
source precedence, non-SEC financial detection. Plan 6: PDF import (including carve-out years) and
````

por:

````markdown
and the network. Plan 5 is done (engine and skill): ESEF/UKSEF from filings.xbrl.org (`valor find`
and `valor fetch` by LEI or ISIN, again also by the `--ticker` it was given), the IFRS mapping (also for SEC 20-F filers), GLEIF, a 20-F as the
cross-check of an ESEF company (`--sec`, `--primary`), IFRS 16 from the tags and IFRS 15/9 as readings,
financial companies told by their own statements, and the Ficha's `identity` table; see
`docs/decisions/0010-esef-ifrs.md`. Its frozen real data are its Task 21, on a machine with the
network. Plan 6: PDF import (including carve-out years) and
````

Fichero `docs/decisions/0010-esef-ifrs.md`:

````markdown
# 0010 — ESEF/UKSEF and IFRS: the register, the mapping, two sources, the frozen data

Date: 2026-10-31 (Plan 5). Number 0009 is kept for the first real US analysis (Plan 4, Task 18).

## Question

How does the engine read companies outside the SEC (spec: «ESEF / UKSEF. The filings.xbrl.org API,
reports in xBRL-JSON») and SEC filers that report under IFRS, with the same guarantees as for US GAAP:
every figure traceable to its fact and document, missing rather than invented?

## Decision

- **One report per fiscal year** from filings.xbrl.org (`valor.esef`): the year is the report's own
  (the latest end among durations of 300 to 400 days, decision 0002: a cumulative period of several
  years is not an annual one), labelled minus one when it ends in January to March; the highest
  re-submission number wins, then the latest upload; the other filings of the year are twins compared on
  every `ifrs-full` figure (as `Decimal`), and a disagreement is a conflict with both values. A report
  that tags no balance sheet is untagged, and one whose figures carry the separate member of the
  consolidated-and-separate axis (`ifrs-full`, whatever prefix the report gives the namespace) is
  parent-only: both are left out, said. **Limit**: this is a heuristic. A parent-only report that tags a
  balance sheet without that axis is read as consolidated; Task 21 checks, on the three real filings,
  that the report chosen each year is the group's (its revenue is the next report's comparative). The
  register's `error_count` is kept for information only: it plays no part in the choice.
  An ESEF report ranks by its fiscal end (`RawFact.filed`), never by its upload day: a language version
  added years later must not supersede the comparatives of later reports.
- **The IFRS mapping is a second table on the same chart** (`mapping_ifrs.toml`, version 2026.5), used
  for ESEF and for SEC 20-F filers (no longer out of scope). The chart (2026.3) and the US GAAP table do
  not change: no US company needs fetching again.
- **Lines given only in the notes are `note_only` in ESEF years**, never `not_tagged`: some metrics read
  an untagged line as zero, and a depreciation or a lease interest in a note is not zero.
- **A year presented in another currency is `other_currency:<units>`**, never `not_tagged`, and is never
  converted.
- **Extensions keep their evidence**: label, definition and the IFRS anchor of the report package
  (`wider-narrower` arcs), stored with the gap (store migration 4). The anchor is never applied.
- **Two sources** (an ESEF report and a 20-F): the primary is the ESEF report of the home listing unless
  `--primary sec`; a year is taken whole from one source; the primary's years are cross-checked line by
  line (beyond rounding a conflict with both values); the years only the 20-F has are taken in the same
  currency only. The 20-F's basis events reach the analysis.
- **IFRS 16 from the tags** (the first balance sheet with a right-of-use asset or an IFRS 16 lease
  liability after one without); **IFRS 15 and IFRS 9 are readings** (`valor basis-reading ifrs15|ifrs9`);
  an IFRS filer reads no ASC 606. The tables of an IFRS filer carry the IFRS notes, never the ASC 606 one.
- **An IFRS 16 lessee that does not tag its lease principal has an unknown FCF**, not a rent-free one.
- **Financial companies outside the SEC** are told by the bank, insurer and property elements of their
  own statements (`data/financial_concepts.toml`); vouchers and client funds are not among them.
- **GLEIF** resolves an ISIN to its LEI and names an LEI; an ISIN given for an LEI must be one GLEIF links
  to it. The Ficha's engine table `identity` gives the standard, LEI, ISIN, CIK, the sources and their
  comparison.
- **filings.xbrl.org and GLEIF get their own User-Agent**, never the SEC contact address; an ESEF fetch
  without `--sec` does not need the SEC contact at all.
- **A second fetch keeps what the first was given**: an ESEF company is fetched again by its LEI or by the
  `--ticker` it was given, and keeps its ticker, ISIN and link to the 20-F, compared again with the 20-F
  as stored (`--sec` fetches the 20-F again). The two sources' years are paired by their period end,
  never by their label (a March year end that one source labels one year later).
- **Limits kept as they are** (Plan 5, «Lo que este plan deja fuera»): a non-SEC company read as
  financial by its elements has no override (Josemi decides); an SEC filer that tags both `us-gaap` and
  `ifrs-full` is read as US GAAP; the summary of a two-source company is computed again by an ESEF fetch,
  not by a fetch of its 20-F alone.

## Frozen data

`tools/capture_esef.py` freezes, once and with the network (Plan 5, Task 21), Inditex, Diageo and
Unilever from filings.xbrl.org and GLEIF, and `tools/capture_golden.py` the 20-Fs of Diageo (DEO) and
Unilever (UL) from the SEC. The text facts of the xBRL-JSON, the reports inside the packages and the
layout of the XHTML are dropped; the budget is 3 MB a company. The terms of use of each source, as read on
the day, are written in each `CAPTURED.txt`. The figures the golden tests assert are checked by hand
against the published annual reports in `tests/golden/esef/SOURCES.md`.

## What the note-only lines leave unknown

A depreciation of PP&E (`dep_ppe`) or a lease interest given only in the notes is `note_only`, and the
metrics that need it are unknown in those years, said with that reason, never computed without it: the
maintenance capex and so the FCF, the EBIT without leases, the ROIC with leases and the interest cover.
Task 21 records here, for Inditex, Diageo and Unilever and their two latest years, which of them are
known and which unknown and why (the table `test_the_metrics_a_note_only_line_leaves_unknown_are_measured`
prints). Reading those lines from the notes is Plan 6.

## Changes in later plans

- Plan 6 (PDF): the note-only lines of ESEF years and the years before ESEF come from the PDF annual
  report through its checks; check 3 (ESEF overlap) reads the comparative of the first ESEF report.
- Plan 7: the first real European analysis by this path (its fixtures are captured there, never here); the
  shares outstanding and the quote of a European share (no cover count in ESEF; Alpha Vantage gives US
  symbols only).
- The scan of the XBRL instance of SEC filings before inline XBRL stays a gap (`no_inline_xbrl`).
````

- [ ] **Step 2: Comprobar**

```bash
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: sin salida.

- [ ] **Step 3: Commit**

```bash
git add README.md docs/decisions/0010-esef-ifrs.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "docs: decision 0010 (ESEF/UKSEF and IFRS) and the README" -m "$TRAILERS"
```

### Task 21: [red] La captura de los datos reales, su comprobación a mano y las pruebas doradas ESEF

**Toda esta tarea necesita red** (filings.xbrl.org, api.gleif.org y la SEC) y la corre una vez el controlador o Josemi en su máquina; su resultado se confirma en el repositorio y, desde entonces, todo corre sin red sobre él. Ningún paso corre en la suite sin red.

Decisiones fuera de la spec:

1. **Qué se congela**: Inditex (`549300TTCXZOGZM2EY83`), Diageo (`213800ZVIELEA55JMJ32`) y Unilever (`549300MKFYEKVRWML317`) del registro, con `--as-of` el día de la captura; los 20-F de Diageo (`DEO`) y Unilever (`UL`) con `tools/capture_golden.py` (desde 2017, el `MIN_YEAR` de esa herramienta). Si la SEC no da un 20-F de Unilever o de Diageo con años desde 2019 en `companyfacts`, se para aquí y se le dice a Josemi: sin él no hay año de adopción de NIIF 16 que probar, y la prueba de la Task 18 no se rebaja.
2. **Presupuesto**: 3 MB por empresa ESEF (la herramienta lo rechaza por encima) y los del Plan 1 para las de la SEC (~1,2 MB cada una). En total, menos de 12 MB nuevos en `tests/golden/`.
3. **Licencia**: los términos de filings.xbrl.org y de GLEIF se leen ese día y se copian en `--terms`; quedan en cada `CAPTURED.txt` y en la decisión 0010. Si no permiten guardar extractos para pruebas en un repositorio privado, se para aquí y se le dice a Josemi.
4. **Una prueba dorada que falla es un hallazgo**: se lee qué dice, se arregla el motor o el mapeo con una prueba nueva (sembrada, sin red) que reproduzca el caso, o, si la prueba suponía algo que la decisión 0002 no estableció, se corrige la prueba y se escribe por qué en la decisión 0010. Nunca se cambia una cifra de `SOURCES.md` para que el motor pase.

**Files:**
- Create: `tests/golden/esef/INDITEX/`, `tests/golden/esef/DIAGEO/`, `tests/golden/esef/UNILEVER/` (cada una con `cache/` y `CAPTURED.txt`), `tests/golden/DEO/`, `tests/golden/UL/`
- Modify: `tests/golden/esef/SOURCES.md` (las filas comprobadas), `docs/decisions/0010-esef-ifrs.md` (sección «Frozen data»: lo que salió), `tools/mutations.toml` (filas `p5-21`)

**Interfaces:**
- Consumes: `tools/capture_esef.py` (Task 17), `tools/capture_golden.py` (Plan 1), `tests/test_esef_golden.py` (Task 18).
- Produces: los datos congelados y las cifras comprobadas.

- [ ] **Step 1: Capturar**

```bash
git pull && .venv/bin/pip install -q -e ".[dev]"
DAY=$(date +%F)
TERMS="filings.xbrl.org: <lo que dicen sus términos hoy>; GLEIF: <lo que dicen hoy>"  # sustitúyelo entero
.venv/bin/python tools/capture_esef.py INDITEX 549300TTCXZOGZM2EY83 --as-of $DAY --terms "$TERMS"
.venv/bin/python tools/capture_esef.py DIAGEO 213800ZVIELEA55JMJ32 --as-of $DAY --terms "$TERMS"
.venv/bin/python tools/capture_esef.py UNILEVER 549300MKFYEKVRWML317 --as-of $DAY --terms "$TERMS"
VALOR_SEC_USER_AGENT="Nombre correo@…" .venv/bin/python tools/capture_golden.py DEO --as-of $DAY
VALOR_SEC_USER_AGENT="Nombre correo@…" .venv/bin/python tools/capture_golden.py UL --as-of $DAY
du -sh tests/golden/esef/* tests/golden/DEO tests/golden/UL
```

(Desde la raíz del repositorio, ya actualizado. `TERMS` se sustituye entero por lo leído: la herramienta rechaza un `--terms` vacío o que conserve `<` o `>` del ejemplo.) Esperado: `captured INDITEX: <n> bytes …` para cada una, ninguna por encima de 3 MB; cada `CAPTURED.txt` con los años fiscales (Inditex 2020 a 2025, Diageo 2022 a 2026, Unilever 2021 a 2025, como en la decisión 0002, o más si el registro ha crecido), lo dejado fuera y los términos. Si una línea dice `FINDING:` (el recorte cambia lo que el motor lee) o la herramienta no encuentra un consolidado, no se sigue: es un hallazgo del lector o del recorte, con su prueba sembrada.

- [ ] **Step 2: Correr las pruebas doradas ESEF sobre los datos**

```bash
VALOR_REQUIRE_ESEF_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_golden.py
VALOR_REQUIRE_ESEF_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider -s tests/test_esef_golden.py -k measured
```

Esperado: pasan todas salvo `test_the_hand_checked_figures_are_the_engines` (pide al menos 8 filas por empresa en `SOURCES.md`, que aún está vacío). Cada otro fallo es un hallazgo (decisión 4): por ejemplo, un concepto IFRS de la tabla que la empresa no usa (se ve en `valor gaps` y en `extension_scan`), un año de Diageo en libras (debe decir `other_currency:GBP`, nunca `not_tagged`), un registro sin `package_url` (las anclas dicen `source_unavailable`), o un 20-F de Unilever con otro año de NIIF 16. La segunda orden imprime, por empresa y para sus dos últimos años, el capex de mantenimiento, el FCF, el EBIT sin arrendamientos, el ROIC con arrendamientos y la cobertura de intereses: su valor o por qué no lo tienen (`missing_input:dep_ppe@…(note_only)`, por ejemplo); esa tabla va a la decisión 0010 (paso 6), sección «What the note-only lines leave unknown».

Además, el informe elegido cada año tiene que ser el del grupo (el límite de la heurística de la Task 3): en la respuesta de `fetch` (paso 3), `reports` da el informe de cada año; ningún `revenue` de `valor accounts` de los años con informe puede salir `restated` con una diferencia que no sea una reexpresión publicada, porque un informe solo de la matriz daría unos ingresos muy distintos del comparativo del informe siguiente. Uno así es un hallazgo (decisión 4).

- [ ] **Step 3: Comprobar a mano las cifras contra los informes publicados**

Para cada empresa, en los dos ejercicios más recientes, estas ocho líneas como mínimo: `revenue`, `ebit`, `net_profit_attrib`, `total_assets`, `total_equity`, `cfo`, `capex_ppe` y `lease_principal_paid` (o, si la empresa no la etiqueta, `cash`). El valor del motor sale de:

```bash
rm -rf /tmp/esef-check && mkdir -p /tmp/esef-check && cp -r tests/golden/esef/INDITEX/cache /tmp/esef-check/cache
export HOME=$(mktemp -d) VALOR_DATA_DIR=/tmp/esef-check VALOR_OFFLINE=1  # sin configuración real
.venv/bin/valor fetch 549300TTCXZOGZM2EY83 && .venv/bin/valor accounts 549300TTCXZOGZM2EY83 --years 2 --table
```

(lo mismo para las otras dos en una terminal nueva, con su carpeta en lugar de `INDITEX`; para Diageo y Unilever se copian también, con `cp -r tests/golden/DEO/cache/. /tmp/esef-check/cache/`, los datos de su 20-F). El `HOME` vacío asegura que no se lee ninguna configuración local. Cada cifra se busca en el estado consolidado del informe anual publicado (el PDF), se anota la página y la fila impresa, y se escribe una fila de `tests/golden/esef/SOURCES.md`: `| INDITEX | revenue | 2025 | 39864 | <fxo_id> | <página> | <fila impresa> |` (millones, con el signo con que el motor guarda un pago: negativo). Si el motor y el informe difieren, no se escribe la fila con el valor del motor: es un hallazgo (decisión 4).

- [ ] **Step 4: La suite entera, con las dos puertas**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: ningún `failed`; `ruff` sin salida.

- [ ] **Step 5: Las filas de mutación de los datos reales** (`p5-21`)

Añade al final de `tools/mutations.toml` (tras una línea en blanco):

````toml
[[mutation]]
task = "p5-21"
file = "src/valor/data/mapping_ifrs.toml"
old = 'candidates = [{ concept = "Revenue" }, { concept = "RevenueFromContractsWithCustomers", judgement = true }]'
new = 'candidates = [{ concept = "RevenueFromContractsWithCustomers", judgement = true }]'
tests = ["tests/test_esef_golden.py"]
note = "the revenue of the real ESEF reports is read from the IFRS 15 breakdown, not the face line"

[[mutation]]
task = "p5-21"
file = "src/valor/esef/report.py"
old = "    return end.year - 1 if end.month <= 3 else end.year"
new = "    return end.year"
tests = ["tests/test_esef_golden.py"]
note = "Inditex's real years are labelled one year late"
````

```bash
VALOR_REQUIRE_ESEF_GOLDEN=1 PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-21
```

Esperado: 2 líneas `KILLED`. (La segunda fila repite un `old` de `p5-3` con otras pruebas: `mutate.py` las trata como filas distintas.)

- [ ] **Step 6: La decisión 0010 y commit**

En `docs/decisions/0010-esef-ifrs.md`, sección «Frozen data», escribe el día de la captura, los términos tal como se leyeron, el tamaño de cada empresa, los años que dio cada una y cada hallazgo con la prueba que lo fija; en «What the note-only lines leave unknown», la tabla que imprimió el paso 2 (qué métricas tienen valor y cuáles no, con su motivo, para Inditex, Diageo y Unilever), y que el informe elegido cada año es el del grupo.

```bash
git add tests/golden/esef tests/golden/DEO tests/golden/UL docs/decisions/0010-esef-ifrs.md tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test(golden): frozen ESEF data of Inditex, Diageo and Unilever, hand-checked" -m "$TRAILERS"
```

## Lo que este plan deja fuera, y quién lo recoge

| Pendiente | Quién lo recoge |
|---|---|
| Que los nombres IFRS de la tabla sean los que usan de verdad las empresas, y las cifras de los datos reales comprobadas a mano. | Task 21 **[red]** |
| Las líneas `note_only` de los años ESEF (depreciaciones, intereses de arrendamiento, dividendo por acción, acciones emitidas…): siguen sin valor. La consecuencia: con `dep_ppe` y los intereses de arrendamiento `note_only`, el capex de mantenimiento, el FCF, el EBIT sin arrendamientos, el ROIC con arrendamientos y la cobertura de intereses pueden quedar sin valor en esos años (la Task 18 lo mide y la Task 21 lo escribe, por empresa, en la decisión 0010). Leerlas de las notas, o tomar el suelo de la amortización total, lo decide Josemi con el Plan 6. | Plan 6 (importación de PDF, con su comprobación cruzada) |
| La comprobación 3 (solapamiento ESEF) contra los años en PDF; los años anteriores a ESEF de una empresa sin 20-F. | Plan 6 |
| Las acciones en circulación y la capitalización de una empresa ESEF (no hay recuento de portada en ESEF) y la cotización de una acción europea por una segunda fuente (Alpha Vantage solo da símbolos de EE. UU.; hoy se dan a mano). | Plan 7 (Pluxee las necesita) |
| Pluxee por el camino ESEF: su captura, sus fondos de clientes con override, su ejercicio a agosto. | Plan 7 |
| Los conceptos estándar `ifrs-full` que ninguna línea mapea no salen como huecos (solo las extensiones): un desglose de la deuda por instrumento en la cara del balance, por ejemplo, no se ve en `gaps`. | Un plan que liste los conceptos estándar sin mapear (la Task 21 los ve en los datos reales) |
| El rastreo de la instancia XBRL de los 10-K anteriores a inline XBRL (`no_inline_xbrl`). | Un plan de la SEC con una captura de su índice |
| `snapshot` guarda la URL pedida y no pone tope al tamaño (Plan 3); este plan no toca `http.py`. | El plan que toque `http.py` |
| Una empresa suiza sin 20-F (solo PDF, `pdf_checked_partial`). | Plan 6 |
| Un banco que solo etiqueta extensiones no se reconoce como financiero (falso negativo de la Task 7). | La skill, al leer el negocio (paso 1), y la fase 3 |
| Un falso positivo de la Task 7 (una empresa no financiera con un elemento de banco o de aseguradora distinto de cero) no tiene override (incluida una industrial con financiera cautiva que etiquete elementos de banco, p. ej. `LoansAndAdvancesToCustomers`; la spec pide seguir con marca de juicio, y hoy se para): `fetch_esef` la rechaza antes de guardar nada, y las overrides solo cambian el mapeo de una línea. | Josemi decide si hace falta y en qué plan |
| Un emisor de la SEC que etiqueta `us-gaap` e `ifrs-full` a la vez se lee como US GAAP (Task 12). | Un plan que lo encuentre en una empresa real |
| La heurística de solo-matriz (Task 3): un informe de la matriz que etiqueta un balance sin el eje separado se leería como del grupo; la Task 21 lo comprueba en los tres reales. | Task 21 **[red]**; un plan con otra señal si un caso real lo pide |
| El resumen del contraste se recalcula en cada `fetch` ESEF (Task 14), no en un `fetch` solo del 20-F: hasta el siguiente `fetch` ESEF, el resumen guardado es el anterior. | El plan que vuelva a tocar `fetch` |
| Tras `fetch <LEI> --sec <TICKER>` el ticker lo comparten la empresa `lei:` y la `sec:`, así que `metrics <TICKER>` o `accounts <TICKER>` dicen `ambiguous` (rc 2, mensaje limpio): se piden por el LEI o por `sec:<CIK>`. | Un plan que resuelva un ticker compartido a la fuente primaria |
| `error_count` del registro solo se guarda como información (Task 4): un informe con errores de validación no se aparta por eso. | Josemi, si un caso real lo pide |
| Un precio objetivo, un veredicto, un margen de seguridad. | Nadie: fuera de la fase 1 por decisión de Josemi |

## Autorrevisión

**1. Cobertura de la spec.** Cada requisito de las secciones que este plan implementa tiene tarea:

| Spec | Tarea |
|---|---|
| ESEF/UKSEF por la API de filings.xbrl.org en xBRL-JSON | 3, 4, 11 |
| Años obligatorios desde 2020/2021, cuántos por empresa | 18, 21 (y la decisión 0002) |
| El registro es incompleto: `source_unavailable:not_indexed`, y el OAM nacional | 4, 11, 14, 19 |
| Las notas solo en bloque: qué líneas no tienen cifra | 1, 2, 11 |
| Solo el consolidado; el informe de la matriz se ignora | 3, 4, 11 |
| El XHTML del informe guardado con su texto, para las citas | 11, 17 |
| El ancla ESEF como prueba de una override, nunca aplicada | 5, 10, 11, 19 |
| GLEIF (nombre/LEI ↔ ISIN); tickers solo para la SEC; la ambigüedad se enseña | 6, 14, 19 |
| Precedencia entre SEC 20-F y ESEF: primaria configurable, contraste, conflicto con los dos valores | 13, 14, 16 |
| El mapeo con candidatos US GAAP e IFRS por año de taxonomía | 1 |
| Cambios de base IFRS 16 / 15 / 9 registrados por empresa y año; medias marcadas | 8, 9, 14 |
| La fuente `esef_xbrl` | 2, 11 |
| Las métricas de un emisor NIIF 16 (FCF con el principal, EBIT sin arrendamientos, ROIC con arrendamientos, cobertura sobre gastos financieros totales) | 1, 15 |
| Financieras fuera de la SEC (fuente del código sectorial: el plan la fija) | 7 |
| Pruebas sobre datos reales congelados, con el año de adopción de NIIF 16 | 17, 18, 21 |
| La Ficha: ISIN, LEI/CIK, norma contable, fuentes | 16 |
| La skill para empresas ESEF | 19 |

**2. Lo que los planes anteriores dejaron a este**, uno a uno, en «Estado tras el Plan 4» con su tarea, y los dos que no entran (el rastreo anterior a iXBRL y el segundo adaptador de cotizaciones) en «Lo que este plan deja fuera».

**3. Búsqueda de huecos.** Ningún paso dice «escribe las pruebas» sin el código, ni «igual que la tarea N». Cada bloque de las Tasks 1 a 20 se aplicó con un programa estricto (un ancla que no aparece exactamente una vez es un error) sobre el árbol que dejan las anteriores, partiendo de `2713d3c`; en cada tarea las pruebas nuevas fallaron antes del código (salvo las doradas de la Task 18, que se saltan sin datos, como dice su paso 2) y pasaron después, con `ruff` limpio; el árbol final se comparó fichero a fichero con el que se usó para redactar y es idéntico; la suite entera pasa en él. Las filas de mutación de cada tarea se corrieron con `tools/mutate.py`: ninguna sobrevive, y todas encuentran su `old` una sola vez en el árbol final.

**4. Coherencia de nombres entre tareas.** Lo que una tarea consume lo define una anterior: `load_ifrs`, `load_for`, `note_only_lines`, `MAPPING_FILES` (1) → 2, 8, 11, 12, 18; `ESEF_FORM`, `NOTE_ONLY`, `OTHER_CURRENCY`, el parámetro `note_only` (2) → 3, 8, 11, 16; `read_report`, `EsefReport`, `ReportError`, `CONSOLIDATED` (3) → 4, 11, 17; `is_lei`, `is_isin` (4) → 6, 14, 17; `EsefClient`, `choose_reports`, `absolute`, `NOT_INDEXED`, `URL_FILINGS`, `ClientError` (4) → 11, 14, 17; `read_package`, `PackageError` (5) → 11; `GleifClient`, `GleifError`, `URL_RECORD`, `URL_ISINS` (6) → 14, 17; `financial_kind` (7) → 11; `STANDARD_EVENTS`, `detect_basis_events(..., standard)` (8) → 11, 12; `basis_extra`, `STANDARD_READINGS` (9) → 16; `SCHEMA_V4`, `company` por LEI/ISIN (10) → 11, 14; `fetch_esef`, `NotIndexed`, `TWIN_CONFLICT`, `seed_esef_world` (11) → 14, 16, 17, 18, 19; `ifrs_mapping`, `mapping_for` (12) → 14, 18; `merge`, `SOURCES_CONFLICT` (13) → 14, 16, 18; `_facts`, `_linked`, `_own_facts`, `_source_of`, `USER_AGENT`, `seed_gleif`, `sec_20f_rows` (14) → 16, 17, 19; `identity_tables` (16) → 19. Como cada tarea se reejecutó sobre el código de las anteriores, un nombre mal escrito habría roto una importación.

**5. Review Focus.** Las ocho entradas tienen su prueba con el nombre exacto en la tarea que posee el código, y cada una tiene además una fila de mutación que la hace morir: la 1, «an ESEF line given only in a note reads as not tagged» (2) y «an ESEF line given only in a note is stored as not tagged» (11); la 2, la de la Task 3 sobre el orden por fin de ejercicio y «the latest upload wins over a higher re-submission number» (4); la 3, «twins that disagree leave the winner's figure as official» (11), «the primary source wins a disagreement silently» (13) y «the 20-F of a company in two sources is never read» (14); la 4, «a year presented in another currency reads as not tagged» (2) y «a cross-check in another currency is mixed into the series» (13); la 5, «a parent-only report is read as the group's» (3) y «a parent-only report can be the year's report» (4); la 6, el umbral de la patrimonial y el cero de un banco (7); la 7, «an IFRS 16 lessee that does not tag its lease principal gets a rent-free FCF» (15); la 8, «the SEC contact address is sent to filings.xbrl.org and GLEIF» (14).
