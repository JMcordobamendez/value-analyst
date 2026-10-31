# Plan 5 (ESEF/UKSEF e IFRS) — informe del planificador

Plan: `docs/superpowers/plans/2026-10-31-value-analyst-plan5-esef.md` (rama `feat/plan5-plan`, base `2713d3c`).
21 tareas: 20 sin red, verificadas, y la 21 **[red]**.

## Tareas (una línea cada una)

1. Mapeo IFRS (`data/mapping_ifrs.toml`, `load_ifrs`, `load_for`, `note_only_lines`) sobre el mismo plan de cuentas.
2. Normalizador: forma `ESEF`, motivos `note_only` y `other_currency:<u>`, efecto de tipo de cambio IFRS sin mapear.
3. Lector de xBRL-JSON (`esef/report.py`): hechos planos, fin exclusivo, nulos, repetidos, prefijos por espacio de nombres, fin y etiqueta del ejercicio, consolidado/matriz/sin etiquetar.
4. Cliente de filings.xbrl.org (`esef/client.py`) y `identifiers.py` (LEI/ISIN con control); un informe por ejercicio, gemelos comparados.
5. Paquete del informe (`esef/package.py`): etiquetas, definiciones y anclas `wider-narrower`, con límites.
6. GLEIF (`gleif.py`): ISIN→LEI, registro, ISIN de un LEI.
7. Financieras fuera de la SEC por sus propios estados (`esef/scope.py`, `data/financial_concepts.toml`); un emisor de vales no lo es.
8. NIIF 16 desde las etiquetas (`basis.py`, evento por norma).
9. NIIF 15 y 9 como lecturas citadas (`readings.py`) y las notas de base de un emisor IFRS (`report.basis_extra`).
10. Almacén, migración 4: `gap.detail` y búsqueda por LEI/ISIN.
11. `fetch_esef` (`esef/pipeline.py`): el pipeline entero en una transacción, conflictos de gemelos, huecos con su prueba, XHTML guardado.
12. Emisores IFRS de la SEC (20-F) dentro de alcance; `Context.mapping_for`.
13. Precedencia entre dos fuentes (`precedence.py`): año entero de una fuente, contraste línea a línea, conflicto con los dos valores, nunca entre monedas.
14. CLI: `find` por ISIN/LEI/nombre, `fetch` por LEI/ISIN con `--sec`, `--primary`, `--isin`, `--ticker`; lecturas sobre las cifras primarias; User-Agent propio.
15. Métricas NIIF 16: sin principal etiquetado, FCF desconocido; capex ancho IFRS.
16. Tabla del motor `identity` en la Ficha (norma, LEI, ISIN, CIK, fuentes) y textos nuevos de «Lo que no sé».
17. Recorte de datos congelados (`esef/fixtures.py`) y `tools/capture_esef.py`.
18. Pruebas doradas ESEF (`tests/test_esef_golden.py`, `tests/golden/esef/SOURCES.md`): se saltan sin datos; `VALOR_REQUIRE_ESEF_GOLDEN=1` las exige.
19. La skill: `SKILL.md`, `contract.toml` (probado también sobre una empresa ESEF) y la guía de investigación europea.
20. Decisión `0010-esef-ifrs.md` y README.
21. **[red]** Captura de Inditex, Diageo y Unilever (ESEF) y de los 20-F DEO y UL; comprobación a mano de las cifras; pruebas doradas con las dos puertas; filas `p5-21`.

## Mapa de paralelismo (comprobado contra ficheros y anclas)

1 → 2 → 3 → 4; después, a la vez: 5, 6, 7, 10, 8 → 9, 13, 15. La 11 tras 5, 7, 8 y 10 (y 1–4). La 12 tras 9. **9 → 12 → 14 → 16 es una cadena por `cli.py`** (cada una ancla en lo que deja la anterior). La 14 tras 11, 12, 13 y 6. La 16 tras 14; 17 y 18 tras 14; 19 tras 16; 20 al final de las offline; 21 la última. Ficheros compartidos que se unen a mano (solo añaden): `tools/mutations.toml` y `tests/esef_support.py`; además `tests/test_chart_closure.py` (1 → 8 → 9), `contract.toml` (9 → 14 → 19), `tests/test_pipeline_cli.py` (12 → 14), `esef/client.py` (4 → 14), `report.py` (9 → 16).

## La captura (Task 21, [red])

- Qué: ESEF de Inditex (`549300TTCXZOGZM2EY83`), Diageo (`213800ZVIELEA55JMJ32`) y Unilever (`549300MKFYEKVRWML317`) con `tools/capture_esef.py <NOMBRE> <LEI> --as-of <día> --terms "<términos leídos ese día>"`; 20-F de Diageo (`DEO`) y Unilever (`UL`) con `tools/capture_golden.py`. Nada de Pluxee ni Sodexo.
- Endpoints: `https://filings.xbrl.org/api/entities/<LEI>/filings` (todas las páginas), cada `json_url`, `package_url` y el `report_url` del informe más reciente; `https://api.gleif.org/api/v1/lei-records/<LEI>` y `/isins`; la SEC como en el Plan 1.
- Presupuesto: 3 MB por empresa ESEF (la herramienta rechaza más), < 12 MB en total. Recorte: todos los hechos numéricos (también dimensionales), sin hechos de texto; taxonomía del paquete sin informe ni imágenes; texto del informe más reciente.
- Licencia: términos de filings.xbrl.org y GLEIF leídos el día y escritos en cada `CAPTURED.txt` (opción obligatoria); si no permiten guardar extractos en un repositorio privado, se para y se avisa a Josemi.
- Necesita: red, User-Agent de la SEC (solo para los 20-F), los PDF publicados para comprobar a mano ≥ 8 cifras por empresa en `SOURCES.md`.

## Decisiones tomadas

Empresas de prueba (Inditex, Diageo, Unilever + 20-F DEO/UL: el año de adopción de NIIF 16 solo se ve en un 20-F, 2019 de Unilever); un informe ESEF se ordena por su fin de ejercicio, no por su día de subida; lista `note_only` en la tabla IFRS y solo para ESEF; `other_currency` en vez de `not_tagged`; empresa en dos fuentes = dos filas enlazadas, primaria por omisión ESEF; financieras por elementos de sus estados; NIIF 16 por etiquetas, NIIF 15/9 por lecturas; tabla `identity` en toda corrida; puerta aparte `VALOR_REQUIRE_ESEF_GOLDEN`; User-Agent propio para filings.xbrl.org y GLEIF; el rastreo de instancias pre-iXBRL de la SEC y el segundo adaptador de cotizaciones no entran (en «Lo que este plan deja fuera»). Decisión nueva `0010` (la `0009` queda para el Plan 4, Task 18).

## Qué está probado sin red

Las Tasks 1–20 se escribieron en una copia de trabajo y se reejecutaron tal como están escritas, con un aplicador estricto, sobre una copia limpia de `2713d3c`: en cada tarea las pruebas nuevas fallaron antes del código y pasaron después (salvo la 18, que se salta sin datos), `ruff` limpio, y las 94 filas de mutación `p5-1`…`p5-19` mueren todas; el árbol final es idéntico al de redacción y la suite entera pasa con `VALOR_REQUIRE_GOLDEN=1` (5256 pruebas recogidas frente a 5060 de base; las doradas ESEF, saltadas). Todo con datos inventados en los formatos publicados. **No probado**: que los nombres IFRS de la tabla sean los que usan las empresas reales y que la API real tenga hoy la forma de la decisión 0002: es la Task 21.

## Enmiendas tras revisión

Revisiones A y B (las dos «APROBADO CON CAMBIOS», 0 bloqueantes) y el fallo `ruling-reviews.md`. Mismo método: cada enmienda se implementó en la copia de trabajo (prueba en rojo primero, luego verde, `ruff`, mutaciones), se regeneraron los pasos y el plan entero se volvió a aplicar con el aplicador estricto sobre una copia limpia de `2713d3c`. Números de línea del plan: `docs/superpowers/plans/2026-10-31-value-analyst-plan5-esef.md` tras `4bea693`.

| Punto | Qué cambia | Líneas del plan |
|---|---|---|
| A1 | Task 3: el fin del ejercicio solo lee duraciones de 300 a 400 días (`ANNUAL_CEIL_DAYS = 400`); prueba `test_the_fiscal_end_ignores_periods_of_several_years`; fila de mutación | 1138, 1304, 1473 |
| A2 | Task 2: `test_a_year_without_its_own_report_is_no_filing_for_year_never_note_only_or_another_currency`; dos filas (guardia `own` de `note_only` y de `_other_units`), las dos KILLED | 739-741, 860 |
| A3 | Task 4: el desempate por `date_added` probado con fechas al revés del orden de la lista; fila que quita el desempate, KILLED | 1757, prueba de gemelos de jurisdicción en Task 4 |
| A4 | Task 3: eje y miembro separados leídos por espacio de nombres (`test_the_separate_member_is_read_by_namespace_whatever_the_prefix`); límite de la heurística en Task 3, Review Focus 5, decisión 0010 (Task 20) y «deja fuera»; la Task 21 comprueba el informe del grupo en los tres reales | 73, 1137-1140, 1399, 9031 y siguientes (0010), 9109, 9162, 9185 |
| B1 | Paralelismo: la 11 necesita la 6; «5, 6, 7 y 10 necesitan 1-4 ya aplicadas; entre sí son independientes»; «**11** tras A, B, C, D y E» | 115 |
| B2 | Task 11: el segundo `fetch` conserva nombre, ticker, ISIN y `detail.sources` (`test_a_second_fetch_keeps_the_name_ticker_isin_and_link_to_the_20f_it_is_not_given`). Task 14: `fetch <ticker guardado>` de una empresa ESEF; el enlace al 20-F se conserva y el resumen se vuelve a comparar, con nota (`test_an_esef_company_is_fetched_again_by_its_ticker...`, `test_a_second_fetch_keeps_the_link_to_the_20f_and_compares_again`). Task 19: la frase de `SKILL.md` y `test_the_skill_says_how_an_esef_company_is_fetched_again` | 4915, 6062-6090, 6324, 6336, 8606 |
| B3 | Task 21 paso 3: `rm -rf` + `mkdir -p` + `cp -r …/cache /tmp/esef-check/cache`, con `HOME=$(mktemp -d)` | 9116-9118 |
| B4 | Task 18: `MEASURED`/`measured` y `test_the_metrics_a_note_only_line_leaves_unknown_are_measured` (imprime la tabla) + `test_the_measure_names_the_note_only_line...`; Task 21 paso 2 la corre con `-s` y el paso 6 la copia a la sección «What the note-only lines leave unknown» de 0010; fila en «deja fuera» (Plan 6) | 8244, 8468-8516, 9031, 9107, 9162, 9174 |
| Menor: marzo | Task 13: años emparejados por cierre (`_relabel`), `test_the_years_are_paired_by_their_period_end_not_by_their_label` | 5739, 5843 |
| Menor: IFRS_MODIFIED | Más formas («were not restated», «prior periods were not restated», «elected not to restate», «cumulative catch-up»…); 7 casos verdaderos y 2 falsos nuevos; 3 filas | 3781 y siguientes, 4014, 4316 |
| Menor: IFRS_READ | Los textos de método modificado y completo se prueban en `test_a_reading_adds_what_was_read...` | 4135-4155 (código), prueba en Task 9 |
| Menor: J | Ingresos NIIF 15, dividendos, recompras y flujos de deuda no corriente con `judgement = true`; prueba línea a línea; fila | 126, 672, 708 |
| Menor: búsqueda | Todas las palabras en cualquier orden, `%` y `_` escapados; dos pruebas, dos filas | 1756, 1917, 1929 |
| Menor: `--terms` | Vacío o con `<`/`>` se rechaza antes de preguntar (`test_terms_left_empty_or_as_the_placeholder_are_refused`, 3 casos) | 7846 |
| Menor: contacto SEC | `build_context(config, sec=...)` y `_sec_ready`: un `fetch` ESEF sin `--sec` no lo pide (`test_an_esef_fetch_without_a_20f_does_not_need_the_sec_contact`); dos filas | 6075, 6358, 6477-6489 |
| Menor: Task 18 | NIIF 16 `in` en vez de `==`; `SOURCES.md` con comas de miles y una fila ilegible es error (`checked(text)`) | 8234-8236, 8436 |
| Menor: Task 21 sin 20-F | Se para si no hay 20-F de UL o DEO desde 2019 | 9071 |
| Menor: captura | Escrita en un temporal junto a la anterior y se intercambia; dos pruebas (fallo al escribir, fallo al intercambiar) y 4 filas | 7854, 7873 |
| Menor: ruta fija | Task 21 paso 1 sin `cd ~/Software/Repos/value-analyst` | 9087 |
| Menor: Pluxee/Sodexo | Quitados de los comentarios del código (`mapping_ifrs.toml`, `financial_concepts.toml`, `test_chart_closure.py`) y de la decisión 0010; quedan solo la prohibición del plan y citas de la spec/planes anteriores | 48, Tasks 1, 7, 20 |
| No enmendado: `error_count` | Documentado como informativo (Task 4, decisión 0010, «deja fuera») | 1757, 9187 |
| No enmendado: falso positivo financiero | Comprobado: no hay mecanismo que lo cubra (`fetch_esef` lanza `OutOfScope` antes de guardar; las overrides solo cambian el mapeo de una línea). Fila en «deja fuera» | 9183 |
| No enmendado: SEC con us-gaap + ifrs-full | Límite en «deja fuera» y 0010 | 9184 |
| Resumen obsoleto | Arreglo trivial hecho: un `fetch` ESEF sin `--sec` recalcula el resumen con el 20-F guardado (probado con un resumen corrompido; fila KILLED). Lo que queda (un `fetch` solo del 20-F no lo recalcula) está en «deja fuera» | 6336, 9186 |

**Cifras de la puerta** (copia limpia de `2713d3c`, plan aplicado entero):
- Rojo antes / verde después en las 19 tareas con pruebas; la 18 es un fichero nuevo de pruebas que se saltan sin datos (`3 passed, 34 skipped`); sus dos pruebas nuevas sin datos se comprobaron en rojo contra los ayudantes de la versión revisada (`2 failed, 1 passed, 34 skipped`). Pruebas nuevas en la copia de trabajo, en rojo antes de su arreglo: T1 1 failed; T2 la nueva cae con cada mutante; T3 2 failed; T4 2 failed; T9 5 failed (y 2 más con «prior periods»); T11 1; T13 1; T14 3; T17 4; T19 1.
- Mutación: **121 filas `p5-*`, todas KILLED**, cada `old` encontrado una sola vez en el árbol final (antes 94). Por tarea: 1:6, 2:7, 3:10, 4:11, 5:5, 6:5, 7:3, 8:4, 9:10, 10:4, 11:9, 12:5, 13:6, 14:14, 15:4, 16:5, 17:8, 19:5.
- `ruff` limpio en cada tarea y al final.
- Árbol final idéntico, fichero a fichero, al de redacción.
- Suite entera con `VALOR_REQUIRE_GOLDEN=1`: **5251 passed, 34 skipped, 0 failed** (5285 recogidas; antes 5256; base 5060). Las 34 saltadas son las doradas ESEF sin datos de la Task 21.
