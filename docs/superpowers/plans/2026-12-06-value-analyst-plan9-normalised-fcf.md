# value-analyst — Plan 9: «FCF normalizado», una cifra por ejercicio construida desde el beneficio

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que la cifra de caja titular de cada tabla, cifra clave, rentabilidad y comparación sea una cifra anual llamada «FCF normalizado», construida desde el beneficio neto consolidado y deshaciendo solo lo que las cuentas marcan como no caja o ajeno al negocio. El FCF de hoy pasa a llamarse «FCF de caja» y queda al lado como contraste. La media de cinco años pierde el nombre y se llama `fcf_cash_means`.

**Architecture:** Cinco piezas.
1. **El gráfico** (`chart.toml`, los dos mapeos, `labels_es.toml`): siete líneas nuevas, de 89 a 96, versión `2026.3` a `2026.4`.
2. **La cifra** (módulo nuevo `src/valor/metrics/normalised.py`, más `capex.py` y `calc.py`): los términos de la fórmula, las cuatro cifras anuales, el puente y la regla de arrendamientos que carga el principal exactamente una vez en cada régimen contable.
3. **Lo que el motor da** (`analysis.py`, `metrics/market.py`, módulo nuevo `src/valor/metrics/contrast.py`): las series, el crecimiento sobre la cifra nueva, las rentabilidades del último ejercicio con su rango, el contraste con el FCF de caja y la renombrada `fcf_cash_means`.
4. **Lo que los informes enseñan** (`reports`: `report.py`, `keyfigures.py`, `compare.py`, `reasons.py`): etiquetas, cadenas de la primera página, tablas, puente del anexo y comparación.
5. **El entorno** (`labels_pdf.toml`, la skill, la plantilla, el contrato `2026.8`): lo que lee una empresa leída de PDF y lo que le dicen los agentes.

**Tech Stack:** el de los Planes 1 a 8 (Python >= 3.11, SQLite, PyMuPDF, WeasyPrint, `pytest`, `ruff`). **Ninguna dependencia nueva.**

**Spec:** `docs/superpowers/specs/2026-12-06-value-analyst-plan9-normalised-fcf-design.md` entera (Partes A a D, «Errors», «Testing», «Deployment», «Acceptance»), sobre la spec madre `docs/superpowers/specs/2026-10-21-value-analyst-design.md`.

**Lo que este plan no hace.** No fusiona, no hace `push`, no abre PR. No despliega nada: la medida de aceptación, la fusión local y el cierre son las Tasks 18 a 20, marcadas **[controlador]**. No toca los entregables congelados. No lee la carpeta de datos real: la medida corre sobre copias.

**Pasos que necesita el controlador.**
- **[controlador]** Task 18 (medida de aceptación sobre copias de la carpeta de datos), Task 19 (copia de seguridad, fusión local, `valor fetch` de cada empresa guardada) y Task 20 (decisión 0015, `docs/PENDIENTES.md`, README).
- Las Tasks 1 a 17 no usan red, ni la carpeta de datos real, ni la configuración real, ni ningún documento fuera de `tests/golden/`.

## Prerrequisitos (los pone una persona, no el plan)

1. **El Plan 8 entero fusionado en la rama que se parte, con sus Tasks 1 a 16 hechas.** Este plan se escribió contra el código tal como lo deja el Plan 8. Donde un ancla cae en una región que las Tasks 13 a 16 del Plan 8 reescriben (leyenda en `marks.py`, `runfile.py`, `pdfreport.py`, `pdfcheck.py`; skill, plantilla y contrato `2026.7`; `tools/count_note.py`; pins de `tests/note_support.py`, `test_pluxee_note.py`, `test_sec_note_figures.py`, `test_no_raw_codes.py`), la tarea lo dice con «tras el Plan 8, Task N» y el implementador la busca por el texto que la tarea cita, no por número de línea. Los anclajes de las Tasks 13 a 16 del Plan 8 se contrastaron con su resultado (`HEAD 5c547e5` de `feat/plan8-note`, el del arreglo final del Plan 8; `cb1b72f` añadió el guardia de celdas y el de la base de la caja, `5c547e5` filtró la caja propia por fondos de clientes): los nombres de función, de prueba, de constante y de importación que cita este plan existen tal como se citan; si una ronda posterior de arreglos de esos ficheros mueve alguno, se busca por el nombre.
2. El `.venv` del worktree apunta al `src` del árbol principal. Todo proceso hijo que importe `valor` lleva `PYTHONPATH=<worktree>/src`. Nadie ejecuta `pip`.
3. Las Tasks 1 a 17 corren bajo el aislamiento de `tests/conftest.py` (sin red, `HOME` y `VALOR_DATA_DIR` temporales).
4. Para las Tasks 18 a 20: el controlador tiene la carpeta de datos real. Ni el planificador ni los implementadores de las Tasks 1 a 17 la leen.

## Global Constraints

Las de los Planes 1 a 8 siguen vigentes: procedencia en cada cifra y `Decimal` siempre; **nada rellena un hueco con una estimación**; modo `offline` y pruebas sin red; JSON por stdout con salidas 0, 1, 2 y 3; el contacto de la SEC no sale en ningún mensaje. Además:

- **Una clave nunca cambia de significado.** Una cifra que se calcula distinto tiene clave nueva. Una clave que se queda conserva su fórmula. Las únicas excepciones son las celdas de arrendamientos de la Task 2, que pasan de cero a hueco, y la clave `normalised_fcf`, que se renombra a `fcf_cash_means` con el mismo contenido (Task 8).
- **La etiqueta es «FCF normalizado» en todas partes.** Ninguna etiqueta ni frase llama «normalizado» a una media.
- **Todo texto nuevo que el lector ve es castellano llano, sin jerga del motor.** Cada texto fijo está en una constante con nombre y una prueba que lo fija literalmente.
- **El principal de arrendamientos se carga exactamente una vez en cada régimen contable.** La tarea 6 lo fija con una prueba de aceptación sobre un negocio escrito dos veces. La única excepción declarada es la nota `floor_includes_rou`.
- **Cada tarea cierra con la suite entera y `ruff`**, y deja la suite en verde:
  - `VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q` (unos 14 minutos);
  - `.venv/bin/ruff check .`
  `ruff` (línea de 110, reglas `E F I B UP`) manda sobre la forma del código de este plan: una línea que pase de 110 columnas, un `import` fuera de orden o uno que sobre se arreglan al escribirlo, sin cambiar el sentido ni la prueba.
  Una prueba antigua que fijaba una etiqueta, un recuento o una versión que este plan cambia a propósito **se actualiza en la misma tarea** y se nombra en el informe de la tarea: es el efecto buscado, no una regresión.
- **Mutaciones**: `tools/mutations.toml` **solo se añade**: ninguna tarea edita ni borra una fila que ya está (la regla de Josemi: un fichero de historia). Cada tarea añade sus filas `p9-<N>`. Una fila de un plan anterior cuyo `old` una tarea mueve o reescribe **queda `BROKEN` por diseño** y la tarea añade, con su propio `p9-<N>`, una fila nueva que cubre lo mismo sobre el código nuevo; las dieciséis filas que se rompen así, y la que sustituye a cada una, están en la tabla del pre-flight del final. Cada fila nueva tiene `old` presente **exactamente una vez** en su fichero y una lista `tests` de ficheros enteros. Se corren con `.venv/bin/python tools/mutate.py --task p9-<N>` y toda fila de `p9-<N>` debe dar KILLED con una aserción, no solo con un error. `tools/mutate.py` sale con 1 si alguna fila sale `BROKEN`: con el árbol de partida (`5c547e5`) ya salen 122 (de planes anteriores) y este plan deja 16 más (138); ninguna es de este plan y ninguna se arregla.
- **Commits**: `git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "<asunto>" -m "$TRAILERS"`, con `TRAILERS` definido al empezar la sesión con las dos líneas `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` y `Claude-Session: https://claude.ai/code/session_018sEc4ryqriprzoMZEF8pvu`. Nunca `push`, nunca PR, nunca fusionar.
- **Nunca leer** (ni el implementador ni sus subagentes): `~/.local/share/valor/`, `~/.config/valor/`, `~/.claude/projects/`, `~/bench-expected.json`, `/tmp/bench`, `/home/josemi/valor-barreras/`, `/home/josemi/valor-entregas/`, nada bajo `/mnt/c`, ninguna bóveda, y el análisis de Pluxee de Josemi. Los ficheros de `.superpowers/` no son parte del plan.
- **Las cuentas de Pluxee de la medida son las congeladas** de `tests/golden/`. El PDF de Pluxee no se abre más allá de lo que los tests ya leen.

## Decisiones fuera de la spec (o que la precisan)

La spec deja estas cosas al plan. Cada una está justificada y es la que usan las tareas.

1. **Cómo sabe el motor que una empresa informa con NIIF.** `Grid` gana un argumento solo por nombre, `standard: str | None = None`, y `analysis.py` y `compare.py` le pasan `company.accounting_standard` (`"ifrs-full"` o `"us-gaap"`). Los otros sitios que construyen una `Grid` (`cli.py`, `latest.py`, `owncash.py`, `metrics/graham.py`) no calculan ninguna cifra de este plan y no cambian. La regla de arrendamientos es `g.standard == "ifrs-full"` y `g.period_end(y) >= "2019-12-31"` (comparación de cadenas ISO). Se descarta el hecho de la empresa (`standard`) combinado con el concepto de una línea, que es lo que la spec prohíbe, y se descarta el evento `ifrs16` del registro de base: un evento solo existe si los datos muestran el cambio, y falta justo en la empresa que no etiqueta nada. La fecha es la de la norma, no la de la empresa.
2. **Motivos del principal de arrendamientos.** Donde hoy se dispara `not_tagged_but_ifrs16_lease_liabilities_reported`, se conserva (ninguna celda fijada cambia de motivo). El motivo nuevo `not_tagged_ifrs_filer` llega solo donde antes había un cero supuesto. La rama nueva va después de la vieja.
3. **Años de PDF.** Un año leído de PDF no tiene concepto. Se aplica la misma regla con el estándar de la empresa. Un año de PDF donde la partida no se etiqueta (ninguna fila impresa la nombra) es hoy un cero supuesto con estado débil. Desde esta tarea es un hueco, como en los años de XBRL. Se anota como dictamen en la Task 2.
4. **Nombres de las notas con parámetros.** El registro de motivos tiene frases estáticas (`cell_text` solo admite `{years}`). Por eso las frases de familia no llevan `{year}` ni `{n}`: la tabla `unknowns` ya tiene la columna de años. `impairments_recur` dice «tres o más de los últimos 5 ejercicios». La nota `possible_untagged_adjustment:<concepto>` se explica con una función nueva `reasons.judgement_sentence(code)` que sustituye `{concept}` por el concepto del código, y `report.py` la usa para las notas de juicio.
5. **La nota de la línea ancha de los deterioros se llama `impairments_wide_line_only`.** La spec llama `impairments_mixed_signs` a la vez a la nota y al motivo del hueco, y el registro resuelve por prefijo: un código no puede ser a la vez un hueco y una nota. El motivo del hueco conserva el nombre de la spec.
6. **El primer carácter de las frases del registro va en minúscula**, como el resto del registro, aunque la spec las dé como oraciones. El texto es el de la spec.
7. **La regla de «ajuste posible sin etiquetar»** (A1) necesita un dato que el almacén no guarda: la tabla `gap` solo contiene conceptos de extensión de la empresa (`normalise.extension_gaps` salta los estándar), y un concepto estándar que ninguna línea lee no se guarda en ninguna parte. La spec dice que «si no se alcanza sin una lectura nueva del almacén, la regla se corta». Este plan toma la alternativa que cabe: la Task 7 añade una exploración en `fetch` (`normalise.possible_adjustments`) que guarda `company.detail["possible_adjustments"]`, y `analyse` la pasa a la `Grid`. La Task 7 es **separable**: sin ella Pluxee 2024 queda en 105 sin J, como dice la spec.
8. **Pares y claves de las rentabilidades nuevas** (C3): ver la tabla de la Task 9. Las gemelas de caja propia terminan en `_own_cash`, salvo las simples del último año, que terminan en `_own_cash_year`. El rango de cada rentabilidad se guarda en dos claves hermanas de `market.yields` terminadas en `_range_low` y `_range_high`.
9. **El contraste** (C4) vive en un módulo nuevo, `metrics/contrast.py`, de funciones puras sobre series de `Val`. `analysis.py` solo lo llama.
10. **La etiqueta nueva de la comparación** del texto fijo de `compare` se corrige para decir que solo el ROIC medio es de ventana (D5).
11. **PDF** (Task 15): se dan etiquetas solo donde un estado impreso de las cuatro empresas con PDF las nombra con un texto cuyo alcance es inequívoco: «Impairment» de Nestlé, «Net result on disposal of businesses» de Nestlé y las dos de Inditex por puesta en equivalencia. Se deja fuera «Dividends and interest from associates and joint ventures» de Nestlé, que mezcla intereses. El alcance de «Impairment» de Nestlé no se puede comprobar sin el informe: queda en el hueco por el rango del motor, que lo trata como una cifra de PDF no verificada si no pasa el control.
12. **Versiones**: gráfico `2026.4`, mapeo US GAAP `2026.4`, mapeo NIIF `2026.7`, tabla de etiquetas PDF `2026.4`, contrato de la skill `2026.8` (el Plan 8 lo deja en `2026.7`). Cada empresa guardada pasa a `stale_data` hasta `valor fetch`.
13. **Dónde se bloquea cada nombre**: toda cifra nueva que el motor nombra entra en `DERIVED_NAMES_ES` y toda nota o motivo nuevo entra en `FAMILIES` **en la misma tarea que lo introduce**, porque `test_reasons.py` cierra ambos listados.
14. **Los pins del Plan 8, Task 16** (`tests/test_pluxee_note.py`, `tests/test_sec_note_figures.py`, `tests/test_report_cli.py`) fijan cadenas de la primera página que este plan cambia (el nombre y la cifra de la rentabilidad, la nota al pie). Se corrigen en la Task 13, donde cambia lo que leen, y no en la 17; el plan las nombra con «tras el Plan 8, Task 16». Qué tarea de este plan rompe qué prueba nueva del Plan 8, para que cada una deje la suite en verde: la 11 rompe `tests/test_unknowns.py` (etiqueta de la rentabilidad de caja en la tabla de incógnitas); la 12 rompe los cuatro pins del orden de las tablas y la nota de prueba de `tests/delivery_support.py` (el puente es una tabla más); la 13 rompe los pins de la primera página de Pluxee y de los cuatro de la SEC; la 16 rompe la prueba de la versión del contrato de `tests/test_skill_pdf.py`. No rompen nada `tests/note_support.py`, `tests/test_no_raw_codes.py`, `tests/test_skill_own_cash.py` ni `tools/count_note.py` (se comprobó contra `5c547e5`).

## Para Josemi (abierto; este plan no lo decide)

Las 21 decisiones abiertas de la spec se toman como están escritas. Este plan no añade ninguna a esa lista, pero tres cosas de la ejecución le tocan:

- Si se corta la Task 7 (la regla de «ajuste posible sin etiquetar»), Pluxee 2024 sale en 105 sin marca J.
- El rango de la rentabilidad usa cinco ejercicios, o los `N` de `--fcf-window`.
- Los textos nuevos del registro empiezan en minúscula (decisión 6).

## Review Focus

Un revisor que lea esto debe comprobar, en este orden, lo que más daño haría si estuviera mal. Cada punto nombra la prueba que lo guarda.

1. **El principal de arrendamientos se carga una sola vez en cada régimen**: `tests/test_fcf_normalised_bar.py::test_the_two_worlds_have_the_same_figure_in_each_contract_year_though_the_profit_differs` y `test_the_rent_is_in_the_figure_exactly_once_in_each_regime`. Es la prueba de aceptación de A5, con once años y los dos mundos.
2. **Una celda que hoy es un cero supuesto de arrendamientos y pasa a hueco**: `tests/test_capex.py::test_an_ifrs_filer_that_does_not_tag_its_principal_has_a_gap` y los pins de Unilever y Diageo de la Task 2.
3. **Los deterioros no se cuentan dos veces**: `tests/test_fcf_normalised_impairments.py` (la más grande de varias, la línea ancha con signos mezclados, el hueco sin línea ancha, `impairments_inside_da`).
4. **La rebaja de existencias no se suma de vuelta**: `tests/test_adjustments.py::test_the_scan_lists_what_no_line_reads_by_year_term_and_name` (el `ImpairmentOfInventory` no sale en la lista) y, sobre Micron 2023, `tests/test_fcf_normalised_golden.py::test_micron_adds_back_only_the_tagged_impairment_and_charges_no_principal_inside_its_debt`.
5. **Un año con operaciones interrumpidas no cuenta dos veces**: `tests/test_fcf_normalised.py::test_a_discontinued_year_takes_its_result_out_reads_no_investment_gain_and_is_judged`. El resultado interrumpido sale de la cifra y el puente lo enseña: `tests/test_discontinued.py::test_the_discontinued_result_leaves_the_normalised_figure_and_the_bridge_shows_it` (Task 8).
6. **Las asociadas, primera regla que aplica**: `tests/test_fcf_normalised_associates.py`.
7. **El FCF titular de un año `leases_inside_debt` no resta el principal** (Micron): `tests/test_fcf_normalised.py::test_a_year_whose_debt_holds_the_leases_does_not_charge_the_principal_again`.
8. **La cascada de la primera página pasa de un capex de mantenimiento no significativo al gemelo con todo el capex, y no pasa de un denominador no significativo**: `tests/test_keyfigures.py::test_a_maintenance_capex_that_is_not_meaningful_falls_through` y `test_a_denominator_that_is_not_meaningful_does_not_fall_through`.
9. **El contraste mira dos ventanas** (Coca-Cola aparte solo por `last3`; Apple y Micron no): `tests/test_fcf_contrast.py`.
10. **El puente imprime «no etiquetado» en un cero supuesto**: `tests/test_report_bridge.py::test_the_bridge_prints_not_tagged_for_an_assumed_zero` (Task 12).
11. **Las celdas congeladas** (Apple, Coca-Cola, Walmart, Micron, Pluxee, Inditex), tecleadas desde los estados impresos con la aritmética a la vista y no desde la salida del motor: `tests/test_fcf_normalised_golden.py` (Task 17).
12. **Ninguna clave que se queda cambia**: `tests/test_fcf_keys_unchanged.py` sobre Apple y una empresa NIIF.
13. **Ninguna etiqueta «FCF» sola en ninguna tabla de ninguna empresa congelada, y ninguna media se llama «normalizado»**: `tests/test_fcf_labels.py` (Task 11).
14. **Las empresas guardadas quedan `stale_data` hasta `valor fetch`**: `tests/test_pipeline_cli.py::test_data_stored_by_another_chart_or_mapping_is_refused_with_the_cure` con la versión `2026.3` (Task 1).
15. **La nota de deterioros habituales** (A3) va solo en el último ejercicio guardado y solo con deterioros en tres o más de los últimos cinco: `tests/test_fcf_normalised.py::test_impairments_in_three_of_the_last_five_years_put_the_note_on_the_figures_of_the_last_year_only` y `test_two_years_with_impairments_in_five_do_not_recur_and_a_year_with_none_has_no_note` (Task 5) y, sobre los datos congelados, `tests/test_fcf_normalised_golden.py::test_the_note_of_habitual_impairments_is_on_the_last_year_of_the_companies_that_have_them` (Task 17: Coca-Cola, Micron e Inditex la llevan; Apple, Walmart y Pluxee no).
16. **`tools/mutations.toml` solo se añade**: `git diff` del fichero, en cada tarea, no tiene ninguna línea quitada (`-`); las dieciséis filas viejas que este plan deja `BROKEN` por diseño están en la tabla del pre-flight, cada una con la fila que la sustituye, y `tools/mutate.py --task p9-<N>` da KILLED en cada fila de `p9-<N>`.

## Estado tras el Plan 8

- Gráfico `2026.3` (89 líneas), mapeo US GAAP `2026.3`, mapeo NIIF `2026.6`, tabla de etiquetas PDF `2026.3`, contrato `2026.7`.
- `capex.py` tiene `fcf`, `fcf_before_leases`, `fcf_simple`, `fcf_simple_before_leases`, `fcf_simple_flow`, `fcf_minus_sbc`, `lease_principal` con su regla `_ifrs16_leases`.
- `analysis.py`: `GROWTH_SERIES` con `"fcf"`, `YEARLY["cash"]`, el bloque `norm` y `simple`, `_own_cash_market`, la clave `normalised_fcf`, y en `analyse` la caja propia `own` ya filtrada por `blocks.has_client_funds_in(g, año)` (solo cuenta un año con fondos de clientes).
- `keyfigures.py`: `Measure`, `Choice`, `choose`, `key_rows` con ocho filas fijas y las gemelas de caja propia.
- `reasons.py`: registro de familias, `explain`, `cell_text`, `DERIVED_NAMES_ES`, `name_es`, `RAW_CODE`.
- `report.py`: `METRIC_GROUPS`, `metrics_tables`, `market_table`, `summary_figures`, `unknowns_tables`, el anexo con `unknowns` y `sources`, `SIMPLE_YIELDS`, `drawn_simple`, `note_yields` (`simple_yields` ya no existe) y `COMPARE_FUNDS_LINE` con el ROIC.
- Guardias de la Task 16 del Plan 8 que leen el texto de las tablas: `tests/test_no_raw_codes.py` (ninguna celda ni pie con una palabra con guion bajo, un id `línea@año` o un concepto con prefijo de taxonomía, salvo la columna «Código» de `unknowns` y los conceptos de `identity` y `overrides`) y `tests/test_pluxee_note.py::test_every_cash_row_of_the_market_and_solidity_tables_names_its_basis` (toda fila de la tabla de mercado o de solidez que depende de la caja termina en «(toda la caja)» o «(solo caja propia)», o está en `NO_BASIS`).

## File Structure

| Fichero | Responsabilidad | Tarea |
|---|---|---|
| `src/valor/data/chart.toml`, `mapping_us_gaap.toml`, `mapping_ifrs.toml`, `labels_es.toml` | siete líneas nuevas y versiones | 1 |
| `src/valor/calc.py`, `src/valor/metrics/capex.py`, `src/valor/reasons.py` | `Grid(standard=)` y la regla de arrendamientos de NIIF | 2 |
| `src/valor/metrics/normalised.py` (nuevo) | deterioros, asociadas, plusvalías, interrumpidas, las cuatro cifras, el puente | 3 a 7 |
| `src/valor/metrics/capex.py` | la nota `floor_includes_rou` | 6 |
| `src/valor/adjustments.py` (nuevo), `pipeline.py`, `esef/pipeline.py` | exploración de ajustes posibles | 7 |
| `src/valor/analysis.py` | series, crecimiento, `fcf_cash_means`, rentabilidades, contraste | 8 a 10 |
| `src/valor/metrics/market.py` | `year_yield`, `yield_range` | 9 |
| `src/valor/metrics/contrast.py` (nuevo) | el contraste | 10 |
| `src/valor/report.py`, `reasons.py` | etiquetas de rentabilidad y rango (9), tablas, la frase de un posible ajuste, línea de contraste (11), puente (12) | 9, 11 y 12 |
| `tests/delivery_support.py`, `tests/test_skill_template.py`, `tests/test_report_golden.py`, `tests/test_golden_peers.py`, `tests/test_report_cli.py` | el puente en la nota de prueba, la plantilla y los pins del orden de las tablas | 12 |
| `src/valor/keyfigures.py`, `tests/test_pluxee_note.py`, `tests/test_sec_note_figures.py`, `tests/test_report_cli.py` | las cadenas de la primera página y el aviso; los pins que el Plan 8 fija sobre ellas | 13 |
| `src/valor/compare.py` | las cuatro filas nuevas | 14 |
| `src/valor/data/labels_pdf.toml` | etiquetas de PDF | 15 |
| `plugin/skills/value-analyst/…` | skill, plantilla, contrato, referencias | 16 |
| `tests/test_fcf_normalised_golden.py`, `tests/test_fcf_keys_unchanged.py` | las cifras congeladas y las claves que no cambian | 17 |
| `tests/…` | un fichero por comportamiento nuevo | todas |
| `tools/mutations.toml` | filas `p9-1` … `p9-17` | todas |
| `docs/decisions/0015-…`, `docs/PENDIENTES.md`, `README.md` | cierre | 20 |

## Orden y paralelismo

Secuencial, una tarea tras otra: casi todas tocan `analysis.py`, `report.py` o `normalised.py`.

- **1** (gráfico) → **2** (norma y arrendamientos) → **3** a **7** (la cifra, término a término) → **8** a **10** (lo que el motor da): la Parte A y la C.
- **11** (tablas) → **12** (puente) → **13** (primera página) → **14** (comparación) → **15** (PDF) → **16** (skill): la Parte D.
- **17** (datos congelados): aceptación automática.
- **18** a **20**: **[controlador]**, solo tras 1 a 17 en verde y revisadas.

La **7** se puede cortar sin tocar el resto (decisión 7). La **15** se puede hacer en cualquier punto tras la 1.

---

## Task 1: Las siete líneas del gráfico y sus versiones

**Files:**
- Modify: `src/valor/data/chart.toml`, `src/valor/data/mapping_us_gaap.toml`, `src/valor/data/mapping_ifrs.toml`, `src/valor/data/labels_es.toml`
- Modify (tests que fijan el recuento o la versión): `tests/test_chart.py` (línea 113, las líneas 189-190 y la 332), `tests/test_chart_closure.py` (`ROLES` y la línea 202), `tests/test_mapping_ifrs.py` (línea 19), `tests/test_compare_cli.py` (línea 96), `tests/test_share_count_cli.py` (líneas 26-27), `tests/test_peer_share_count.py` (líneas 22-23), `tests/test_pipeline_cli.py` (línea 72 y la parametrización de la línea ~1672)
- Create: `tests/test_fcf_chart.py`
- Modify: `tools/mutations.toml` (filas `p9-1`)

**Interfaces:**
- Consumes: `load_us_gaap() -> tuple[Chart, Mapping]`, `load_ifrs()`, `Chart.line(id)`, `Mapping.for_line(id) -> list[Candidate]` (`concept`, `sign`, `judgement`).
- Produces: las líneas `impairments`, `impairment_goodwill`, `impairment_intangibles`, `disposal_gains_assets`, `disposal_gains_investments`, `associates_dividends`, `associates_undistributed` (todas `statement = "cf"`, `kind = "flow"`, `unit = "currency"`); `chart.version == us_mapping.version == "2026.4"`; `ifrs_mapping.version == "2026.7"`.

**Decisiones de la tarea:**
- Los candidatos son los de la tabla de la Parte B de la spec. **Un nombre de esa tabla no prueba que el concepto exista**: el paso 2 comprueba cada uno contra las fixtures congeladas y, donde el repo lee la taxonomía, contra sus ficheros. Un concepto de signo o alcance dudoso se queda fuera.
- Los siete roles de `ROLES` empiezan en `"display"`: nada del motor los lee todavía. Cada tarea que empiece a leer una línea la pasa a `"metric"` en la misma tarea.
- Las líneas van justo después de `sbc`, en la sección del flujo de caja.
- `labels_es.toml` no cambia de versión: la tabla de etiquetas del motor no es la de PDF.

- [ ] **Step 1: Escribir las pruebas que fallan**

Crear `tests/test_fcf_chart.py`:

```python
"""The seven lines of Plan 9: what each one is and which concepts feed it."""

import pytest

from valor.chart import load_ifrs, load_us_gaap

NEW = ("impairments", "impairment_goodwill", "impairment_intangibles", "disposal_gains_assets",
       "disposal_gains_investments", "associates_dividends", "associates_undistributed")

US = {
    "impairments": [("us-gaap:AssetImpairmentCharges", 1, True),
                    ("us-gaap:OtherAssetImpairmentCharges", 1, True)],
    "impairment_goodwill": [("us-gaap:GoodwillImpairmentLoss", 1, False)],
    "impairment_intangibles": [("us-gaap:ImpairmentOfIntangibleAssetsExcludingGoodwill", 1, False)],
    "disposal_gains_assets": [("us-gaap:GainLossOnDispositionOfAssets", 1, False),
                              ("us-gaap:GainLossOnSaleOfPropertyPlantEquipment", 1, False),
                              ("us-gaap:GainLossOnSaleOfOtherAssets", 1, False)],
    "disposal_gains_investments": [("us-gaap:GainLossOnSaleOfBusiness", 1, True),
                                   ("us-gaap:GainLossOnSaleOfEquityInvestments", 1, True)],
    "associates_dividends": [
        ("us-gaap:ProceedsFromEquityMethodInvestmentDividendsOrDistributions", 1, False)],
    "associates_undistributed": [
        ("us-gaap:IncomeLossFromEquityMethodInvestmentsNetOfDividendsOrDistributions", 1, False)],
}
# the IFRS concepts a frozen fixture carries: each one is read there, with the sign and the scope below
IFRS_SEEN = {
    "impairments": [
        ("ifrs-full:AdjustmentsForImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss", 1, True),
        ("ifrs-full:ImpairmentLoss", 1, True)],
    "impairment_goodwill": [("ifrs-full:ImpairmentLossRecognisedInProfitOrLossGoodwill", 1, False)],
    "disposal_gains_assets": [("ifrs-full:AdjustmentsForLossesGainsOnDisposalOfNoncurrentAssets", -1, False)],
    "associates_undistributed": [
        ("ifrs-full:AdjustmentsForUndistributedProfitsOfInvestmentsAccountedForUsingEquityMethod", 1, False)],
}
# the IFRS concepts of the mapping that NO frozen fixture carries: written from the taxonomy and from memory,
# unverified. Step 2 moves one to IFRS_SEEN when a fixture proves it, and the rest go to docs/PENDIENTES.md.
IFRS_UNSEEN = {
    "impairment_intangibles": [
        ("ifrs-full:ImpairmentLossRecognisedInProfitOrLossIntangibleAssetsOtherThanGoodwill", 1, False)],
}


def test_the_chart_has_96_lines_at_version_2026_4():
    chart, us = load_us_gaap()
    _, ifrs = load_ifrs()
    assert len(chart.lines) == 96
    assert chart.version == us.version == "2026.4"
    assert ifrs.version == "2026.7"


@pytest.mark.parametrize("line", NEW)
def test_each_new_line_is_a_currency_flow_of_the_cash_flow(line):
    got = load_us_gaap()[0].line(line)
    assert (got.statement, got.kind, got.unit) == ("cf", "flow", "currency")


def test_the_us_candidates_of_the_new_lines_in_order():
    _, us = load_us_gaap()
    seen = {line: [(c.concept, c.sign, c.judgement) for c in us.for_line(line)] for line in NEW}
    assert seen == US


def test_the_ifrs_candidates_a_fixture_carries_are_there_with_their_sign_and_scope():
    _, ifrs = load_ifrs()
    for line, wanted in IFRS_SEEN.items():
        got = [(c.concept, c.sign, c.judgement) for c in ifrs.for_line(line)]
        assert all(w in got for w in wanted), (line, got)


def test_every_ifrs_candidate_of_the_new_lines_is_either_seen_in_a_fixture_or_listed_as_unverified():
    _, ifrs = load_ifrs()
    known = {(line, *w) for table in (IFRS_SEEN, IFRS_UNSEEN)
             for line, wanted in table.items() for w in wanted}
    got = {(line, c.concept, c.sign, c.judgement) for line in NEW for c in ifrs.for_line(line)}
    assert got == known, sorted(got ^ known)  # a name nobody listed is a name nobody checked


def test_the_ifrs_line_of_investments_has_no_candidate_and_says_why():
    _, ifrs = load_ifrs()
    assert ifrs.for_line("disposal_gains_investments") == ()  # Pluxee's 66 millions are not a gain


def test_a_concept_belongs_to_one_line_only():
    for load in (load_us_gaap, load_ifrs):
        chart, mapping = load()
        owners: dict[str, set[str]] = {}
        for line in chart.lines:
            for c in mapping.for_line(line.id):
                owners.setdefault(c.concept, set()).add(line.id)
        for line in NEW:
            for c in mapping.for_line(line):
                assert owners[c.concept] == {line}, c.concept


def test_no_candidate_of_the_new_lines_is_one_the_spec_forbids():
    never = ("RestructuringCostsAndAssetImpairmentCharges", "RestructuringSettlementAndImpairmentProvisions",
             "EquityMethodInvestmentOtherThanTemporaryImpairment", "InventoryWriteDown",
             "GainLossOnSaleOfAccountsReceivable", "ProceedsFromDividendsReceived",
             "AdjustmentsForDepreciationAndAmortisationExpenseAndImpairmentLoss"
             "ReversalOfImpairmentLossRecognisedInProfitOrLoss")
    for load in (load_us_gaap, load_ifrs):
        _, mapping = load()
        found = {c.concept.split(":")[1] for line in NEW for c in mapping.for_line(line)}
        assert not found & set(never)
```

- [ ] **Step 2: Comprobar cada concepto**

Para cada concepto IFRS de la tabla de la Parte B que no esté en `IFRS_SEEN`, buscarlo en los ficheros congelados. Si un fixture lo trae, pasa de `IFRS_UNSEEN` a `IFRS_SEEN`; si no, se queda en `IFRS_UNSEEN` (sin verificar) y la Task 20 lo apunta en `docs/PENDIENTES.md`. Un candidato que se añade al mapeo se añade a una de las dos listas, o la prueba nueva falla:

```bash
cd <worktree> && grep -rl "ImpairmentLossRecognisedInProfitOrLossIntangibleAssetsOtherThanGoodwill" tests/golden src/valor 2>/dev/null | head
```

Repetir con `ImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss`, `GainsLossesOnDisposalsOfNoncurrentAssets`, `GainsLossesOnDisposalsOfPropertyPlantAndEquipment` y los cuatro conceptos de dividendos de participadas. Si el repo lee ficheros de taxonomía (`valor.esef.package`), comprobar también en ellos el tipo de periodo (duración) y el signo. Un concepto que no aparece en ninguna parte entra en el mapeo NIIF solo con `judgement = true` y un comentario que diga «no visto en las fixtures congeladas», y solo si su significado es inequívoco; si no, se queda fuera y se anota en el informe de la tarea. Ampliar `IFRS_SEEN` solo con los que una fixture lleve.

- [ ] **Step 3: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_fcf_chart.py -q 2>&1 | tail -8
```
Esperado: fallan todas (96 líneas, `KeyError` de la línea).

- [ ] **Step 4: El gráfico**

En `src/valor/data/chart.toml`, cambiar `version = "2026.3"` por `version = "2026.4"` y añadir, justo después de la línea de `sbc`:

```toml
  { id = "impairments", statement = "cf", kind = "flow", unit = "currency", label = "Impairments of non-current assets (wide figure)" },
  { id = "impairment_goodwill", statement = "cf", kind = "flow", unit = "currency", label = "Impairment of goodwill" },
  { id = "impairment_intangibles", statement = "cf", kind = "flow", unit = "currency", label = "Impairment of intangibles other than goodwill" },
  { id = "disposal_gains_assets", statement = "cf", kind = "flow", unit = "currency", label = "Gains on disposals of assets" },
  { id = "disposal_gains_investments", statement = "cf", kind = "flow", unit = "currency", label = "Gains on disposals of businesses and investments" },
  { id = "associates_dividends", statement = "cf", kind = "flow", unit = "currency", label = "Dividends received from associates" },
  { id = "associates_undistributed", statement = "cf", kind = "flow", unit = "currency", label = "Equity-method result above the dividends received" },
```

- [ ] **Step 5: Los mapeos**

En `src/valor/data/mapping_us_gaap.toml` cambiar `version = "2026.3"` por `version = "2026.4"` y, justo antes de `[line.capex_ppe]`, añadir:

```toml
[line.impairments]
# The wide figure of the cash-flow adjustment. AssetImpairmentCharges «includes, but is not limited to,
# losses from tangible assets, intangible assets and goodwill» and Micron's OtherAssetImpairmentCharges
# states no narrower scope: both are judgements (J). A write-down of inventories is never a candidate.
candidates = [{ concept = "AssetImpairmentCharges", judgement = true },
              { concept = "OtherAssetImpairmentCharges", judgement = true }]
[line.impairment_goodwill]
candidates = [{ concept = "GoodwillImpairmentLoss" }]
[line.impairment_intangibles]
candidates = [{ concept = "ImpairmentOfIntangibleAssetsExcludingGoodwill" }]
[line.disposal_gains_assets]
# Positive is a gain, as the income-statement elements are (Micron's note prints «(Gain) loss … (59)»
# for fiscal 2024 and the fixture holds 59).
candidates = [{ concept = "GainLossOnDispositionOfAssets" }, { concept = "GainLossOnSaleOfPropertyPlantEquipment" },
              { concept = "GainLossOnSaleOfOtherAssets" }]
[line.disposal_gains_investments]
# What a filer calls a business or an investment may be one it sold once, or the securities of its
# float: a judgement (J).
candidates = [{ concept = "GainLossOnSaleOfBusiness", judgement = true },
              { concept = "GainLossOnSaleOfEquityInvestments", judgement = true }]
[line.associates_dividends]
candidates = [{ concept = "ProceedsFromEquityMethodInvestmentDividendsOrDistributions" }]
[line.associates_undistributed]
# The equity-method result net of the dividends received: positive when the result is above them.
candidates = [{ concept = "IncomeLossFromEquityMethodInvestmentsNetOfDividendsOrDistributions" }]
```

En `src/valor/data/mapping_ifrs.toml` cambiar `version = "2026.6"` por `version = "2026.7"` y, justo antes de `[line.capex_ppe]`, añadir las líneas con los candidatos que dejó el paso 2. Como mínimo:

```toml
[line.impairments]
# The wide IFRS elements hold every impairment loss in profit or loss, inventories and receivables
# among them: judgements (J).
candidates = [{ concept = "AdjustmentsForImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss", judgement = true },
              { concept = "ImpairmentLoss", judgement = true }]
[line.impairment_goodwill]
candidates = [{ concept = "ImpairmentLossRecognisedInProfitOrLossGoodwill" }]
[line.impairment_intangibles]
candidates = [{ concept = "ImpairmentLossRecognisedInProfitOrLossIntangibleAssetsOtherThanGoodwill" }]
[line.disposal_gains_assets]
# The cash-flow adjustment is «losses (gains)»: positive for a loss, so its sign is -1.
candidates = [{ concept = "AdjustmentsForLossesGainsOnDisposalOfNoncurrentAssets", sign = -1 }]
[line.disposal_gains_investments]
# GainsLossesOnDisposalsOfInvestments is not read: Pluxee 2024 tags with it the 66 millions it received
# for a stake, an investing inflow and not a gain of the profit (read in its annual report on 2026-12-06).
candidates = []
[line.associates_dividends]
# The names of the dividends received from associates are those of the taxonomy that the step 2 found.
candidates = []
[line.associates_undistributed]
candidates = [{ concept = "AdjustmentsForUndistributedProfitsOfInvestmentsAccountedForUsingEquityMethod" }]
```

El bloque NIIF de arriba es la lista de partida: el paso 2 quita o marca con `judgement = true` cada concepto que no pueda confirmar. Una línea NIIF vacía necesita su razón en el comentario que sigue a la cabecera (lo exige `test_every_line_is_written_in_the_table_and_an_empty_one_says_why`). Si el paso 2 encontró los conceptos de dividendos de participadas, sustituir el `candidates = []` de `associates_dividends` por ellos y su comentario. Si no, la razón del comentario es «no hay concepto estándar comprobado: un override lo asigna» y la línea queda vacía.

En `src/valor/data/labels_es.toml`, antes de la línea `lease_principal_paid = "Principal de arrendamientos pagado"`, añadir:

```toml
impairments = "Deterioros de activos no corrientes (cifra amplia)"
impairment_goodwill = "Deterioro del fondo de comercio"
impairment_intangibles = "Deterioro de intangibles distintos del fondo de comercio"
disposal_gains_assets = "Plusvalías por ventas de activos"
disposal_gains_investments = "Plusvalías por ventas de negocios e inversiones"
associates_dividends = "Dividendos cobrados de participadas"
associates_undistributed = "Resultado de participadas por encima de los dividendos"
```

- [ ] **Step 6: Actualizar las pruebas que fijaban el recuento y las versiones**

- `tests/test_chart.py`: `len(chart.lines) == 89` pasa a `96` (y el comentario que cuenta las 84 líneas más las cinco de antes dice «más las siete de FCF normalizado»); `len(cf) == 21` pasa a `28`; la lista parametrizada de líneas de flujo de caja de la línea ~175 gana los siete ids; `test_the_chart_is_closed_for_the_metrics_at_version_2026_3` se renombra `..._at_version_2026_4` y fija `"2026.4"`.
- `tests/test_chart_closure.py`: `test_the_table_names_exactly_the_89_lines_of_the_chart` se renombra `..._96_lines_...` y fija `96`; `ROLES` gana, justo después de `"sbc": ("metric", ()),`, las siete líneas con `("display", ())`.
- `tests/test_mapping_ifrs.py:19`: `mapping.version == "2026.7"`.
- Las cuatro pruebas con `"2026.3"` literal en el `detail` de una empresa guardada (`test_compare_cli.py:96`, `test_share_count_cli.py:26-27`, `test_peer_share_count.py:22-23`) dejan de escribir el literal: importan `from valor.chart import load_us_gaap` y escriben `load_us_gaap()[0].version` para `chart_version` y `load_us_gaap()[1].version` para `mapping_version`; la IFRS de la ESEF, `load_ifrs()[1].version`. `tests/test_pipeline_cli.py:72` compara con `load_us_gaap()[0].version` en vez de `"2026.3"`.
- `tests/test_pipeline_cli.py`: la parametrización de `test_data_stored_by_another_chart_or_mapping_is_refused_with_the_cure` gana `{"chart_version": "2026.3"}` y `{"mapping_version": "2026.3"}`.
- `tools/mutations.toml` no se edita en este paso: la fila antigua `task = 20` (`file = "src/valor/data/chart.toml"`, `old = 'version = "2026.3"'`, nota «the chart goes back to the old version») queda `BROKEN` por diseño, porque con el gráfico en `2026.4` su `old` ya no aparece; la sustituye la cuarta fila `p9-1` del paso 7. El fichero solo se añade.

Un golden de PDF puede moverse: cada línea nueva del flujo de caja añade un hueco `not_read_in_pdf` en un año solo de PDF con una fila sin mapear. Si un recuento de `tests/test_pdf_import_golden.py` o de otro golden cambia, se actualiza y el informe de la tarea dice cuál y por qué.

- [ ] **Step 7: Filas de mutación**

Añadir a `tools/mutations.toml`:

```toml
[[mutation]]
task = "p9-1"
file = "src/valor/data/mapping_us_gaap.toml"
old = '''candidates = [{ concept = "GainLossOnSaleOfBusiness", judgement = true },
              { concept = "GainLossOnSaleOfEquityInvestments", judgement = true }]'''
new = '''candidates = [{ concept = "GainLossOnSaleOfBusiness" },
              { concept = "GainLossOnSaleOfEquityInvestments", judgement = true }]'''
tests = ["tests/test_fcf_chart.py"]
note = "a business sold once enters the disposal gains as a plain figure"

[[mutation]]
task = "p9-1"
file = "src/valor/data/mapping_ifrs.toml"
old = '''candidates = [{ concept = "AdjustmentsForLossesGainsOnDisposalOfNoncurrentAssets", sign = -1 }]'''
new = '''candidates = [{ concept = "AdjustmentsForLossesGainsOnDisposalOfNoncurrentAssets", sign = 1 }]'''
tests = ["tests/test_fcf_chart.py"]
note = "the IFRS adjustment for losses (gains) is read with the wrong sign"

[[mutation]]
task = "p9-1"
file = "src/valor/data/chart.toml"
old = '''  { id = "associates_undistributed", statement = "cf", kind = "flow"'''
new = '''  { id = "associates_undistributed", statement = "is", kind = "flow"'''
tests = ["tests/test_fcf_chart.py"]
note = "the undistributed result of the associates moves to the income statement"

[[mutation]]
task = "p9-1"
file = "src/valor/data/chart.toml"
old = '''version = "2026.4"'''
new = '''version = "2026.3"'''
tests = ["tests/test_chart.py"]
note = "the chart goes back to the old version"
```

La cuarta fila sustituye a la antigua `task = 20` (que queda `BROKEN` por diseño, ver la tabla del pre-flight) y cae por `tests/test_chart.py`, que fija `"2026.4"`.

- [ ] **Step 8: Suite y mutaciones**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-1
```
Esperado: suite en verde, `ruff` limpio, cuatro filas KILLED con aserción. `tools/mutate.py --task 20` sacará `BROKEN` en esa fila: es lo previsto.

- [ ] **Step 9: Commit**

```bash
git add src/valor/data tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(chart): seven lines for the normalised FCF, chart 2026.4" -m "$TRAILERS"
```

---

## Task 2: La norma de la empresa y el principal de arrendamientos de NIIF

**Files:**
- Modify: `src/valor/calc.py` (`Grid.__init__`), `src/valor/metrics/capex.py` (`lease_principal`), `src/valor/reasons.py`, `src/valor/analysis.py`, `src/valor/compare.py`
- Modify: `tests/metric_support.py`, `tests/test_capex.py`, `tests/test_reasons.py` (`FAMILY_SENTENCES`) y los golden que la suite señale
- Create: `tests/test_fcf_lease_gap.py`
- Modify: `tools/mutations.toml` (filas `p9-2`)

**Interfaces:**
- Consumes: `Grid(facts, basis_events=(), chart=None)`, `Grid.period_end(y) -> str | None`, `capex.lease_principal(g, y) -> Val`, `NOT_TAGGED`, `missing(name, reason)`.
- Produces: `Grid(facts, basis_events=(), chart=None, *, standard: str | None = None)` con el atributo `g.standard`; `capex.IFRS_FILER_PRINCIPAL_UNKNOWN = "not_tagged_ifrs_filer"`; `capex.IFRS16_FROM = "2019-12-31"`; `capex._ifrs_filer(g, y) -> bool`; `tests/metric_support.grid(..., standard=None)`; el motivo `missing_input:lease_principal_paid@{y}(not_tagged_ifrs_filer)`.

**Decisiones de la tarea:** las 1, 2 y 3 del plan.

**Celdas de hoy que cambian de cero supuesto a hueco** (medidas sobre las fixtures el 2026-12-06; el implementador las encuentra por las pruebas que fallen, probablemente `tests/test_esef_golden.py` y `tests/test_metrics_ifrs.py`):
- Unilever ESEF 2021 a 2025: el principal de arrendamientos y el FCF simple, de 0 a hueco.
- Diageo ESEF 2022 a 2026: el principal, de 0 a hueco.
- Diageo 20-F (empresa `DEO`), ejercicios de cierre 2024-06-30, 2025-06-30 y 2026-06-30: el principal, de 0 a hueco.
- No cambian: DEO con cierre 2019-06-30 (anterior a la fecha, sigue siendo un cero supuesto), DEO 2020 (74 millones etiquetados), Unilever SEC (ya era hueco), Inditex (ya era hueco), Pluxee (etiquetado).

- [ ] **Step 1: Las pruebas que fallan**

En `tests/metric_support.py`, `grid` gana el argumento solo por nombre `standard: str | None = None` y lo pasa: `Grid(facts_of(...), events, standard=standard)`. (La función `grid` construye hoy `Grid(facts_of(lines, years=years, first=first), events)`.)

Crear `tests/test_fcf_lease_gap.py`:

```python
"""A lease principal an IFRS filer does not tag is a gap from 2019-12-31 on, never a zero."""

from decimal import Decimal

from metric_support import C, grid

from valor.metrics.capex import fcf_simple, lease_principal

D = Decimal
YEARS = [2018, 2019, 2020]
BASE = {"revenue": [1, 1, 1], "cfo": [100, 100, 100], "capex_ppe": [-10, -10, -10],
        "lease_principal_paid": [None, None, -50]}


def test_an_ifrs_filer_that_does_not_tag_its_principal_has_a_gap():
    g = grid(BASE, years=YEARS, standard="ifrs-full")
    before = lease_principal(g, 2018)  # the year ends before IFRS 16 was mandatory
    assert before.value == D(0) and "assumed_zero:lease_principal_paid@2018" in before.notes
    out = lease_principal(g, 2019)
    assert out.value is None
    assert out.reason == "missing_input:lease_principal_paid@2019(not_tagged_ifrs_filer)"
    assert lease_principal(g, 2020).value == D(50)


def test_the_simple_fcf_of_that_year_is_a_gap_too():
    g = grid(BASE, years=YEARS, standard="ifrs-full")
    assert fcf_simple(g, 2019).value is None
    assert fcf_simple(g, 2020).value == D(40)


def test_a_us_filer_and_a_grid_without_a_standard_keep_the_assumed_zero():
    for standard in (None, "us-gaap"):
        g = grid(BASE, years=YEARS, standard=standard)
        assert lease_principal(g, 2019).value == D(0)


def test_the_old_reason_wins_where_the_balance_sheet_shows_ifrs16_liabilities():
    cells = {**BASE, "lease_noncurrent": [C(100, concept="ifrs-full:NoncurrentLeaseLiabilities")] * 3}
    g = grid(cells, years=YEARS, standard="ifrs-full")
    assert lease_principal(g, 2019).reason == (
        "missing_input:lease_principal_paid@2019(not_tagged_but_ifrs16_lease_liabilities_reported)")


def test_the_date_is_the_end_of_the_period_not_the_label():
    g = grid({"revenue": [1], "lease_principal_paid": [None]}, years=[2019], standard="ifrs-full")
    assert lease_principal(g, 2019).value is None  # 2019-12-31 is the first date inside the rule
```

Y en `tests/test_reasons.py`, en el diccionario `FAMILY_SENTENCES` (línea ~288, donde está `'not_tagged_but_ifrs16_lease_liabilities_reported'`), añadir justo después de esa entrada la de `'not_tagged_ifrs_filer'` con la frase de familia del paso 3, en la misma forma que sus vecinas.

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_fcf_lease_gap.py -q 2>&1 | tail -8
```
Esperado: fallan por `TypeError: grid() got an unexpected keyword argument 'standard'` hasta el paso 1 y por los motivos después.

- [ ] **Step 3: La implementación**

En `src/valor/calc.py`, cambiar la firma de `Grid.__init__`:

```python
    def __init__(self, facts: Iterable[Fact], basis_events: Sequence[Mapping[str, Any]] = (),
                 chart: Chart | None = None, *, standard: str | None = None):
```
y, justo después de `self._chart = chart`, la línea `self.standard = standard  # "ifrs-full", "us-gaap" or None: the company's, not a line's`. El ancla es el par de líneas `self._chart = chart` y el comentario `# a year only a PDF reports: the weakest state of its figures, which an assumed zero takes`.

En `src/valor/metrics/capex.py`, tras la constante `IFRS16_PRINCIPAL_UNKNOWN`, añadir:

```python
# An IFRS filer's lease principal that is not tagged is a gap from the date IFRS 16 became mandatory
# (periods ending on or after 2019-12-31 are all after the first mandatory year), whether or not the
# tagged balance sheet shows lease liabilities: a filer that tags neither with a standard concept
# (Unilever in ESEF) would otherwise lose its whole rent from every FCF.
IFRS_FILER_PRINCIPAL_UNKNOWN = "not_tagged_ifrs_filer"
IFRS16_FROM = "2019-12-31"


def _ifrs_filer(g: Grid, y: int) -> bool:
    """The company reports under IFRS and the year ends on or after the date IFRS 16 is in force. A fact
    of the company, not of a line: a year whose profit has no concept (Diageo's 20-F) is no exception."""
    return g.standard == "ifrs-full" and (g.period_end(y) or "") >= IFRS16_FROM
```

y en `lease_principal`, justo después del bloque `if g.v("lease_principal_paid", y).reason == NOT_TAGGED and _ifrs16_leases(g, y):` (la rama vieja, que no se toca), añadir:

```python
    if g.v("lease_principal_paid", y).reason == NOT_TAGGED and _ifrs_filer(g, y):
        return missing(f"lease_principal@{y}", f"missing_input:lease_principal_paid@{y}"
                                               f"({IFRS_FILER_PRINCIPAL_UNKNOWN})")
```

En `src/valor/reasons.py`, justo después de la familia `not_tagged_but_ifrs16_lease_liabilities_reported` (debe ir **antes** de `_gap("not_tagged", …)`, porque el registro resuelve por prefijo):

```python
    _gap("not_tagged_ifrs_filer",
         "la empresa presenta sus cuentas con NIIF y no etiqueta el principal pagado de sus arrendamientos",
         "la empresa presenta sus cuentas con NIIF y no etiqueta el principal pagado de sus arrendamientos: "
         "no se supone cero. Si lo etiqueta con un concepto propio, `valor override` lo asigna a la "
         "partida; si no lo etiqueta de ninguna forma, el hueco se queda"),
```

En `src/valor/analysis.py` y `src/valor/compare.py`, la construcción de la `Grid` pasa el estándar:
- `analysis.py`: `g = Grid(facts, (company.detail or {}).get("basis_events", ()))` pasa a `g = Grid(facts, (company.detail or {}).get("basis_events", ()), standard=company.accounting_standard)`.
- `compare.py`: `g = Grid(entry.facts, (entry.company.detail or {}).get("basis_events", ()))` pasa a `g = Grid(entry.facts, (entry.company.detail or {}).get("basis_events", ()), standard=entry.company.accounting_standard)`.

- [ ] **Step 4: Las celdas que cambian**

Correr la suite entera. Las pruebas que fallen son las celdas de la lista de la tarea. Cada una se vuelve a fijar como hueco con el motivo `missing_input:lease_principal_paid@{y}(not_tagged_ifrs_filer)` y el cambio se nombra en el informe. Las dos que la lista no nombra y que fallen se ponen en el informe con su celda, y el controlador decide si se admiten.

- [ ] **Step 5: Filas de mutación**

```toml
[[mutation]]
task = "p9-2"
file = "src/valor/metrics/capex.py"
old = '''    return g.standard == "ifrs-full" and (g.period_end(y) or "") >= IFRS16_FROM'''
new = '''    return g.standard == "ifrs-full"'''
tests = ["tests/test_fcf_lease_gap.py"]
note = "the lease principal of an IFRS filer is a gap before IFRS 16 was mandatory too"

[[mutation]]
task = "p9-2"
file = "src/valor/metrics/capex.py"
old = '''    return g.standard == "ifrs-full" and (g.period_end(y) or "") >= IFRS16_FROM'''
new = '''    return g.standard is not None and (g.period_end(y) or "") >= IFRS16_FROM'''
tests = ["tests/test_fcf_lease_gap.py"]
note = "a US filer's untagged lease principal becomes a gap"

[[mutation]]
task = "p9-2"
file = "src/valor/metrics/capex.py"
old = '''IFRS16_FROM = "2019-12-31"'''
new = '''IFRS16_FROM = "2020-01-01"'''
tests = ["tests/test_fcf_lease_gap.py"]
note = "a year that ends on 2019-12-31 is left outside the rule"
```
Las dos primeras filas comparten `old` y se distinguen por su `new`: cada una se corre sola y el fichero se restaura entre una y otra.

- [ ] **Step 6: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-2
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(leases): an IFRS filer's untagged lease principal is a gap from 2019-12-31" -m "$TRAILERS"
```

## Task 3: El módulo de la cifra y los deterioros

**Files:**
- Create: `src/valor/metrics/normalised.py`
- Modify: `src/valor/reasons.py` (`FAMILIES`, `DERIVED_NAMES_ES`), `tests/test_chart_closure.py` (`ROLES`)
- Create: `tests/test_fcf_normalised_impairments.py`
- Modify: `tools/mutations.toml` (filas `p9-3`)

**Interfaces:**
- Consumes: `Grid.opt(line, y) -> Val`, `Grid.concept(line, y) -> str | None`, `Grid.years: list[int]`, `calc(name, fn, *inputs, flags=(), notes=()) -> Val`, `missing(name, reason) -> Val`, `Flag.JUDGEMENT`.
- Produces: `normalised.DA_WITH_IMPAIRMENTS: str`, `normalised.IMPAIRMENT_LINES: tuple[str, str, str]`, `normalised.impairments(g: Grid, y: int) -> Val` (nombre `impairments_added_back@{y}`), `normalised.recurs(g: Grid, y: int) -> bool`, `normalised.RECUR_YEARS = 5`, `normalised.RECUR_MIN = 3`. Las notas `impairments_inside_da`, `impairments_largest_of_several`, `impairments_wide_line_only`, `impairments_recur` y el motivo de hueco `impairments_mixed_signs`.

**Decisiones de la tarea:** las 5 y 6 del plan. Los deterioros son de activos no corrientes y no financieros (A3, «Scope»): una rebaja de existencias nunca llega a esta función porque ninguna línea de este plan la recibe.

- [ ] **Step 1: Las pruebas que fallan**

Crear `tests/test_fcf_normalised_impairments.py`:

```python
"""A3: impairments added back without counting one twice. Every figure is computed by hand."""

from decimal import Decimal

from metric_support import C, grid

from valor.metrics.normalised import DA_WITH_IMPAIRMENTS, IMPAIRMENT_LINES, impairments, recurs
from valor.model import Flag

D = Decimal
Y = [2022, 2023]


def world(**lines):
    return grid({"da_total": [100, 100], **lines}, years=Y)


def test_nothing_tagged_adds_nothing_and_says_it_was_assumed():
    out = impairments(world(), 2023)
    assert out.value == D(0)
    assert {f"assumed_zero:{line}@2023" for line in IMPAIRMENT_LINES} <= set(out.notes)


def test_one_tagged_line_is_added_back_whole_and_plain():
    out = impairments(world(impairment_goodwill=[0, 40]), 2023)
    assert out.value == D(40) and Flag.JUDGEMENT not in out.flags
    assert not [n for n in out.notes if n.startswith("impairments_")]


def test_a_net_reversal_alone_lowers_the_figure():
    out = impairments(world(impairments=[0, -223]), 2023)
    assert out.value == D(-223)


def test_several_positive_lines_give_the_largest_judged_and_noted():
    # Coca-Cola 2024: 63, 886 and 6, nothing says whether one holds another
    out = impairments(world(impairments=[0, 63], impairment_intangibles=[0, 886],
                            impairment_goodwill=[0, 6]), 2023)
    assert out.value == D(886)
    assert Flag.JUDGEMENT in out.flags and "impairments_largest_of_several" in out.notes


def test_a_reversal_among_several_takes_the_wide_line_alone():
    out = impairments(world(impairments=[0, 100], impairment_goodwill=[0, -30]), 2023)
    assert out.value == D(100)
    assert Flag.JUDGEMENT in out.flags and "impairments_wide_line_only" in out.notes


def test_a_reversal_among_several_without_the_wide_line_is_a_gap():
    out = impairments(world(impairment_goodwill=[0, 50], impairment_intangibles=[0, -20]), 2023)
    assert out.value is None and out.reason == "impairments_mixed_signs"


def test_a_da_that_already_holds_the_impairments_adds_nothing_whatever_else_is_tagged():
    g = grid({"da_total": [C(100, concept=DA_WITH_IMPAIRMENTS)] * 2, "impairments": [0, 500]}, years=Y)
    out = impairments(g, 2023)
    assert out.value == D(0) and "impairments_inside_da" in out.notes


def test_a_line_that_is_a_gap_makes_the_whole_term_a_gap():
    out = impairments(world(impairments=[0, C(None, reason="conflict")]), 2023)
    assert out.value is None


def amounts(*values):
    years = list(range(2019, 2019 + len(values)))
    return grid({"da_total": [1] * len(values), "impairment_goodwill": list(values)}, years=years)


def test_three_of_the_last_five_years_recur():
    assert recurs(amounts(10, 0, 5, 0, 7), 2023) is True


def test_two_of_the_last_five_years_do_not_recur():
    assert recurs(amounts(10, 0, 0, 0, 7), 2023) is False


def test_only_the_last_five_years_count():
    assert recurs(amounts(5, 5, 5, 0, 0, 0, 0), 2025) is False
```

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_fcf_normalised_impairments.py -q 2>&1 | tail -5
```
Esperado: `ModuleNotFoundError: valor.metrics.normalised`.

- [ ] **Step 3: La implementación**

Crear `src/valor/metrics/normalised.py`:

```python
"""FCF normalizado (Plan 9): net profit with only the items the accounts mark as not cash or not the
business undone, per fiscal year.

    net profit + D&A + impairments - gains on disposals - result of discontinued operations
    + dividends from associates - their equity-method result - lease principal - maintenance capex

Every term is built with ``calc``, so a missing input empties the result and names itself. Share-based
pay, the change in working capital, deferred taxes, provisions and restructuring stay as the profit
holds them."""

from __future__ import annotations

from decimal import Decimal

from valor.calc import Grid, Val, calc, missing
from valor.model import Flag

# IFRS D&A concept that already holds the impairment losses (a judgement candidate of ``da_total``)
DA_WITH_IMPAIRMENTS = (
    "ifrs-full:DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss")
IMPAIRMENT_LINES = ("impairments", "impairment_goodwill", "impairment_intangibles")
RECUR_YEARS, RECUR_MIN = 5, 3  # impairments in three of the last five stored years recur


def _sum(*values: Decimal) -> Decimal:
    return sum(values, Decimal(0))


def _largest(*values: Decimal) -> Decimal:
    return max(values)


def _wide(wide: Decimal, *_: Decimal) -> Decimal:
    return wide


def _zero(*_: Decimal) -> Decimal:
    return Decimal(0)


def impairments(g: Grid, y: int) -> Val:
    """The impairments added back in year ``y``, without counting one twice (A3). The three lines are
    tagged side by side and nothing in the data says whether one holds another, so with several
    positive amounts the largest is taken: what it leaves out stays in the profit as a cost."""
    name = f"impairments_added_back@{y}"
    if g.concept("da_total", y) == DA_WITH_IMPAIRMENTS:  # the D&A already holds them
        return calc(name, _zero, notes=["impairments_inside_da"])
    parts = [g.opt(line, y) for line in IMPAIRMENT_LINES]
    shown = [p for p in parts if p.value is not None and p.value != 0]
    if any(p.value is None for p in parts) or len(shown) < 2:
        return calc(name, _sum, *parts)  # a gap names itself; none or one amount is its own sum
    if all(p.value > 0 for p in shown if p.value is not None):
        return calc(name, _largest, *parts, flags=[Flag.JUDGEMENT],
                    notes=["impairments_largest_of_several"])
    if parts[0].value:  # a reversal among them: the wide line alone, the only one that nets them
        return calc(name, _wide, *parts, flags=[Flag.JUDGEMENT], notes=["impairments_wide_line_only"])
    return missing(name, "impairments_mixed_signs")


def recurs(g: Grid, y: int) -> bool:
    """Impairments above zero in three or more of the last five stored years up to ``y``."""
    last = [year for year in g.years if year <= y][-RECUR_YEARS:]
    return sum(1 for year in last if (v := impairments(g, year).value) is not None and v > 0) >= RECUR_MIN
```

En `src/valor/reasons.py`, justo después de la línea `_note("leases_inside_debt", "los arrendamientos van dentro de la deuda de la empresa"),`, añadir:

```python
    _note("impairments_inside_da", "la amortización que se suma ya incluye los deterioros: no se suman "
                                   "otra vez"),
    _note("impairments_largest_of_several", "la empresa etiqueta varios deterioros y no se sabe si uno "
                                            "contiene a otro: se suma el mayor"),
    _note("impairments_wide_line_only", "los deterioros etiquetados tienen signos distintos: se suma "
                                        "solo la cifra amplia"),
    _note("impairments_recur", "hay deterioros en tres o más de los últimos 5 ejercicios: sumarlos de "
                               "vuelta, como hace el FCF normalizado, favorece a una empresa que compra "
                               "caro de forma habitual"),
    _gap("impairments_mixed_signs", "los deterioros etiquetados tienen signos distintos y falta la cifra "
                                    "amplia: no se pueden netear"),
```

En `DERIVED_NAMES_ES`, justo antes de la línea `    "own_cash": "Caja propia",`, añadir `"impairments_added_back": "Deterioros sumados de vuelta",`.

En `tests/test_chart_closure.py`, `ROLES`: `impairments`, `impairment_goodwill` e `impairment_intangibles` pasan a `("metric", ())`.

- [ ] **Step 4: Filas de mutación**

```toml
[[mutation]]
task = "p9-3"
file = "src/valor/metrics/normalised.py"
old = '''    if g.concept("da_total", y) == DA_WITH_IMPAIRMENTS:  # the D&A already holds them'''
new = '''    if False:  # the D&A already holds them'''
tests = ["tests/test_fcf_normalised_impairments.py"]
note = "impairments are added back on top of a D&A that already holds them"

[[mutation]]
task = "p9-3"
file = "src/valor/metrics/normalised.py"
old = '''    if all(p.value > 0 for p in shown if p.value is not None):'''
new = '''    if True:'''
tests = ["tests/test_fcf_normalised_impairments.py"]
note = "a reversal among several impairments is dropped by the largest-of-several rule"

[[mutation]]
task = "p9-3"
file = "src/valor/metrics/normalised.py"
old = '''    if any(p.value is None for p in parts) or len(shown) < 2:'''
new = '''    if any(p.value is None for p in parts) or len(shown) < 1:'''
tests = ["tests/test_fcf_normalised_impairments.py"]
note = "a single amount is judged as if it were the largest of several"

[[mutation]]
task = "p9-3"
file = "src/valor/metrics/normalised.py"
old = '''(v := impairments(g, year).value) is not None and v > 0) >= RECUR_MIN'''
new = '''(v := impairments(g, year).value) is not None and v > 0) > RECUR_MIN'''
tests = ["tests/test_fcf_normalised_impairments.py"]
note = "impairments recur only from four years of five"
```

- [ ] **Step 5: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-3
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(fcf): impairments added back without counting one twice" -m "$TRAILERS"
```

---

## Task 4: Las asociadas, lo cobrado y no lo contabilizado

**Files:**
- Modify: `src/valor/metrics/normalised.py`, `src/valor/reasons.py`, `tests/test_chart_closure.py` (`ROLES`)
- Create: `tests/test_fcf_normalised_associates.py`
- Modify: `tools/mutations.toml` (filas `p9-4`)

**Interfaces:**
- Consumes: `Grid.v(line, y)`, `valor.model.NOT_TAGGED`.
- Produces: `normalised.associates(g: Grid, y: int) -> Val` (nombre `associates_adjustment@{y}`), el término que se **suma** a la fórmula: `dividendos − resultado`. Notas `associates_dividends_not_tagged` y `associates_share_not_tagged`.

**Decisiones de la tarea:** «sin etiquetar» es el caso de `g.opt` (`reason == NOT_TAGGED`). Cualquier otra ausencia de una línea que la regla lee es un hueco de la cifra. El signo de `associates_undistributed` es el de la spec: positivo cuando el resultado supera a los dividendos, así que el término es su opuesto.

- [ ] **Step 1: Las pruebas que fallan**

Crear `tests/test_fcf_normalised_associates.py`:

```python
"""A4: what the associates paid, not what they were accounted for. Figures by hand."""

from decimal import Decimal

from metric_support import C, grid

from valor.metrics.normalised import associates
from valor.model import Flag

D = Decimal
Y = [2022, 2023]


def world(**lines):
    return grid({"revenue": [1, 1], **lines}, years=Y)


def test_rule_1_the_undistributed_result_is_the_whole_adjustment_and_the_others_are_not_read():
    g = world(associates_undistributed=[0, 800], associates_share=[0, 999], associates_dividends=[0, 1])
    out = associates(g, 2023)
    assert out.value == D(-800) and Flag.JUDGEMENT not in out.flags


def test_rule_2_dividends_less_result_when_both_are_tagged():
    out = associates(world(associates_share=[0, 300], associates_dividends=[0, 120]), 2023)
    assert out.value == D(-180)


def test_rule_2_with_a_zero_result_and_a_dividend_adds_the_dividend():
    out = associates(world(associates_share=[0, 0], associates_dividends=[0, 50]), 2023)
    assert out.value == D(50)


def test_rule_3_a_result_without_dividends_takes_the_whole_result_out_judged():
    out = associates(world(associates_share=[0, 300]), 2023)
    assert out.value == D(-300)
    assert Flag.JUDGEMENT in out.flags and "associates_dividends_not_tagged" in out.notes


def test_rule_4_dividends_without_the_result_adjust_nothing_judged():
    out = associates(world(associates_dividends=[0, 50]), 2023)
    assert out.value == D(0)
    assert Flag.JUDGEMENT in out.flags and "associates_share_not_tagged" in out.notes


def test_rule_5_nothing_tagged_is_a_plain_assumed_zero():
    out = associates(world(), 2023)
    assert out.value == D(0) and Flag.JUDGEMENT not in out.flags
    assert {"assumed_zero:associates_share@2023", "assumed_zero:associates_dividends@2023"} <= set(out.notes)


def test_rule_5_a_tagged_zero_result_without_dividends_is_not_judged():
    out = associates(world(associates_share=[0, 0]), 2023)
    assert out.value == D(0) and Flag.JUDGEMENT not in out.flags


def test_a_line_that_is_a_gap_other_than_not_tagged_is_a_gap_of_the_term():
    for cells in ({"associates_undistributed": [0, C(None, reason="conflict")]},
                  {"associates_share": [0, C(None, reason="conflict")], "associates_dividends": [0, 5]},
                  {"associates_share": [0, 5], "associates_dividends": [0, C(None, reason="conflict")]}):
        assert associates(world(**cells), 2023).value is None
```

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_fcf_normalised_associates.py -q 2>&1 | tail -5
```
Esperado: `ImportError: cannot import name 'associates'`.

- [ ] **Step 3: La implementación**

En `src/valor/metrics/normalised.py`, cambiar el import de `valor.model` a `from valor.model import NOT_TAGGED, Flag` y añadir al final del fichero:

```python
def _gap_other_than_untagged(val: Val) -> bool:
    return val.value is None and val.reason != NOT_TAGGED


def associates(g: Grid, y: int) -> Val:
    """The term added in year ``y``: what the associates paid less what the profit holds of them (A4).
    The first rule that applies. A concept for all the dividends received is never read: the dividends
    of plain financial investments are already income in the profit."""
    name = f"associates_adjustment@{y}"
    undistributed = g.v("associates_undistributed", y)
    if undistributed.value is not None or _gap_other_than_untagged(undistributed):
        return calc(name, lambda result: Decimal(0) - result, undistributed)  # rule 1
    share, dividends = g.v("associates_share", y), g.v("associates_dividends", y)
    if _gap_other_than_untagged(share) or _gap_other_than_untagged(dividends):
        return calc(name, _zero, share, dividends)  # the gap names itself
    if share.value is not None and dividends.value is not None:  # rule 2
        return calc(name, lambda result, paid: paid - result, share, dividends)
    if share.value and dividends.value is None:  # rule 3
        return calc(name, lambda result: Decimal(0) - result, share, flags=[Flag.JUDGEMENT],
                    notes=["associates_dividends_not_tagged"])
    if dividends.value and share.value is None:  # rule 4
        return calc(name, _zero, dividends, flags=[Flag.JUDGEMENT], notes=["associates_share_not_tagged"])
    return calc(name, _zero, g.opt("associates_share", y), g.opt("associates_dividends", y))  # rule 5
```

En `src/valor/reasons.py`, tras las cuatro notas `impairments_*` de la Task 3:

```python
    _note("associates_dividends_not_tagged", "la empresa no etiqueta los dividendos cobrados de sus "
                                             "participadas: el FCF normalizado quita su resultado por "
                                             "puesta en equivalencia y no suma ninguno"),
    _note("associates_share_not_tagged", "la empresa etiqueta dividendos cobrados de participadas pero no "
                                         "su resultado por puesta en equivalencia: el FCF normalizado no "
                                         "ajusta ninguno de los dos"),
```
y en `DERIVED_NAMES_ES`, antes de `"own_cash": "Caja propia",`: `"associates_adjustment": "Ajuste por participadas",`.

En `ROLES`: `associates_share` pasa de `"display"` a `"metric"`; `associates_dividends` y `associates_undistributed`, a `("metric", ())`.

- [ ] **Step 4: Filas de mutación**

```toml
[[mutation]]
task = "p9-4"
file = "src/valor/metrics/normalised.py"
old = '''    if undistributed.value is not None or _gap_other_than_untagged(undistributed):'''
new = '''    if False:'''
tests = ["tests/test_fcf_normalised_associates.py"]
note = "the undistributed result is not the first rule"

[[mutation]]
task = "p9-4"
file = "src/valor/metrics/normalised.py"
old = '''lambda result, paid: paid - result, share, dividends)'''
new = '''lambda result, paid: result - paid, share, dividends)'''
tests = ["tests/test_fcf_normalised_associates.py"]
note = "the dividends and the result enter the sum with the wrong sign"

[[mutation]]
task = "p9-4"
file = "src/valor/metrics/normalised.py"
old = '''                    notes=["associates_dividends_not_tagged"])'''
new = '''                    notes=[])'''
tests = ["tests/test_fcf_normalised_associates.py"]
note = "a result taken out without dividends is not said"

[[mutation]]
task = "p9-4"
file = "src/valor/metrics/normalised.py"
old = '''    if dividends.value and share.value is None:  # rule 4'''
new = '''    if dividends.value is not None and share.value is None:  # rule 4'''
tests = ["tests/test_fcf_normalised_associates.py"]
note = "a tagged zero dividend is judged as if it hid a result"
```
La cuarta fila queda viva si ninguna prueba fija un dividendo etiquetado en cero sin resultado. Se añade a `test_fcf_normalised_associates.py`:

```python
def test_a_tagged_zero_dividend_without_a_result_is_a_plain_zero():
    out = associates(world(associates_dividends=[0, 0]), 2023)
    assert out.value == D(0) and Flag.JUDGEMENT not in out.flags
```

- [ ] **Step 5: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-4
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(fcf): associates, what was received and not what was accounted" -m "$TRAILERS"
```

---

## Task 5: Las cuatro cifras, el puente, las plusvalías y las operaciones interrumpidas

**Files:**
- Modify: `src/valor/metrics/normalised.py`, `src/valor/reasons.py` (`FAMILIES`, `DERIVED_NAMES_ES`), `tests/test_chart_closure.py` (`ROLES`)
- Create: `tests/test_fcf_normalised.py`
- Modify: `tools/mutations.toml` (filas `p9-5`)

**Interfaces:**
- Consumes: `capex.total_capex`, `capex.maintenance_capex`, `capex.lease_principal`, `blocks.leases_inside_debt(g, y) -> bool`, `normalised.impairments` (Task 3) y `normalised.associates` (Task 4).
- Produces, todos en `valor.metrics.normalised`:
  - `fcf_normalised(g, y)`, `fcf_normalised_before_leases(g, y)`, `fcf_normalised_total_capex(g, y)`, `fcf_normalised_total_capex_before_leases(g, y)`, cada una `(Grid, int) -> Val`.
  - `VARIANTS: dict[str, tuple[bool, bool]]`, de nombre a `(whole_capex, charge_lease)`, en el orden de la spec.
  - `BRIDGE_ROWS: tuple[str, ...]`, `bridge(g, y) -> dict[str, Val]` con las filas de `BRIDGE_ROWS` más `result`, y `bridge_row(g, y, row) -> Val`.
  - `discontinued_year(g, y) -> bool`.
  - Nota `discontinued_ops_year` en el registro, y `IMPAIRMENTS_RECUR = "impairments_recur"`.

**Decisiones de la tarea:**
- Cada término es un `Val` con el signo con el que entra en la suma. Así la cifra y el puente salen de las mismas filas y no pueden separarse.
- Un término que no se lee es un `Val` con valor 0 y sin entradas (`calc` con cero entradas): no arrastra notas ni huecos. Es lo que hace `fcf_before_leases` con el principal.
- El resultado del puente es la primera variante de `VARIANTS` que tiene valor, y si ninguna lo tiene, la primera. La fila `result` dice cuál en `detail.which`.
- En un año con operaciones interrumpidas las cuatro cifras llevan J y la nota `discontinued_ops_year`: la lleva la fila `discontinued_ops` y `calc` la une.
- **La nota `impairments_recur`** (spec A3, registrada en la Task 3, que dejó `recurs` sin llamar) la ponen las cuatro cifras del último ejercicio guardado cuando `recurs(g, y)` es cierto, y solo ellas: ni los años anteriores, ni la fila `impairments` del puente. El puente la hereda en la fila `result`, que es una de las cuatro cifras.
- `disposal_gains_investments` no se lee en ese año, ni siquiera como cero supuesto.

- [ ] **Step 1: Las pruebas que fallan**

Crear `tests/test_fcf_normalised.py`. Las celdas están calculadas a mano en el mundo de abajo. Capex de mantenimiento de 2023: crecimiento `(280 / 800 + 360 / 1000) / 2 x (1000 - 800) = 71`, capex 100, resta 29, suelo 25, así que 29.

```python
"""FCF normalizado: the four figures and the bridge. Every cell is computed by hand."""

from decimal import Decimal

from metric_support import C, grid

from valor.metrics.normalised import (
    BRIDGE_ROWS, VARIANTS, bridge, bridge_row, discontinued_year, fcf_normalised,
    fcf_normalised_before_leases, fcf_normalised_total_capex, fcf_normalised_total_capex_before_leases)
from valor.model import Flag, Status

D = Decimal
Y = [2022, 2023]
FOUR = (fcf_normalised, fcf_normalised_before_leases, fcf_normalised_total_capex,
        fcf_normalised_total_capex_before_leases)


def world(**lines):
    base = {"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
            "dep_ppe": [45, 50], "net_profit": [90, 100], "da_total": [48, 50],
            "lease_principal_paid": [-10, -12]}
    return grid({**base, **lines}, years=Y)


def four(g):
    return [f(g, 2023).value for f in FOUR]


def test_the_four_figures_of_a_plain_world():
    # profit 100 + D&A 50 = 150; minus principal 12 and maintenance capex 29 = 109
    g = world()
    assert four(g) == [D(109), D(121), D(38), D(50)]
    assert fcf_normalised(g, 2023).mark == "✓E" and fcf_normalised_before_leases(g, 2023).mark == "✓E"
    assert fcf_normalised_total_capex(g, 2023).mark == "✓"  # nothing estimated


def test_the_adjustments_enter_with_their_sign():
    g = world(impairment_goodwill=[0, 10], disposal_gains_assets=[0, 5])
    assert four(g) == [D(114), D(126), D(43), D(55)]  # + 10 impairment - 5 gain
    assert four(world(impairments=[0, -20])) == [D(89), D(101), D(18), D(30)]  # a reversal lowers it
    assert four(world(disposal_gains_assets=[0, -7]))[0] == D(116)  # a loss on a disposal is added back
    assert four(world(associates_undistributed=[0, 25]))[0] == D(84)


def test_a_gain_on_a_sold_business_comes_out():
    assert four(world(disposal_gains_investments=[0, 30]))[0] == D(79)  # 109 - 30


def test_a_discontinued_year_takes_its_result_out_reads_no_investment_gain_and_is_judged():
    g = world(discontinued_ops=[0, -40], disposal_gains_investments=[0, 30])
    out = fcf_normalised(g, 2023)
    assert discontinued_year(g, 2023) is True
    assert out.value == D(149)  # 109 + 40; the 30 of the sold business is inside the discontinued result
    assert Flag.JUDGEMENT in out.flags and "discontinued_ops_year" in out.notes
    for fn in FOUR:
        assert Flag.JUDGEMENT in fn(g, 2023).flags and "discontinued_ops_year" in fn(g, 2023).notes
    plain = fcf_normalised(world(), 2023)
    assert "discontinued_ops_year" not in plain.notes and discontinued_year(world(), 2023) is False


INSIDE = {"lease_current": [5, 6],
          "lt_debt": [60, C(70, concept="us-gaap:LongTermDebtAndCapitalLeaseObligations")]}


def test_a_year_whose_debt_holds_the_leases_does_not_charge_the_principal_again():
    stale = {"lease_principal_paid": [-10, C(None, Status.CONFLICT, reason="conflict:filings")]}
    g = world(**INSIDE, **stale)
    out = fcf_normalised(g, 2023)
    assert out.value == D(121)  # 150 - 29, with no read of the principal, even a gap
    assert Flag.JUDGEMENT in out.flags and "leases_inside_debt" in out.notes
    before = fcf_normalised_before_leases(g, 2023)
    assert before.value == D(121) and "leases_inside_debt" not in before.notes
    assert fcf_normalised_total_capex(g, 2023).value == D(50)
    usual = fcf_normalised(world(), 2023)
    assert usual.value == D(109) and "leases_inside_debt" not in usual.notes


def test_a_lease_principal_that_is_a_gap_empties_only_the_figures_that_charge_it():
    g = world(lease_principal_paid=[-10, C(None, Status.CONFLICT, reason="conflict:filings")])
    assert four(g) == [None, D(121), None, D(50)]


def test_a_maintenance_capex_that_is_a_gap_empties_only_the_figures_that_use_it():
    g = world(dep_ppe=[C(None, reason="note_only"), C(None, reason="note_only")])
    assert four(g) == [None, None, D(38), D(50)]


def test_a_profit_or_a_da_that_is_not_tagged_is_a_gap_of_the_figure():
    out = fcf_normalised(world(da_total=[None, None]), 2023)
    assert out.value is None and "da_total" in (out.reason or "")


def test_the_bridge_follows_the_figure_from_the_profit_row_by_row():
    g = world(impairment_goodwill=[0, 10], disposal_gains_assets=[0, 5])
    rows = bridge(g, 2023)
    assert list(rows) == [*BRIDGE_ROWS, "result"]
    assert {k: v.value for k, v in rows.items()} == {
        "net_profit": D(100), "da": D(50), "impairments": D(10), "disposal_gains": D(-5),
        "discontinued_ops": D(0), "associates": D(0), "lease_principal": D(-12), "capex": D(-29),
        "result": D(114)}
    assert sum(rows[k].value for k in BRIDGE_ROWS) == rows["result"].value
    assert rows["result"].detail["which"] == "fcf_normalised"
    assert bridge_row(g, 2023, "capex").value == D(-29)


def test_the_bridge_falls_to_the_first_twin_that_has_a_figure():
    g = world(dep_ppe=[C(None, reason="note_only"), C(None, reason="note_only")])
    rows = bridge(g, 2023)
    assert rows["result"].value == D(38) and rows["result"].detail["which"] == "fcf_normalised_total_capex"
    assert rows["capex"].value == D(-100) and rows["lease_principal"].value == D(-12)
    assert sum(rows[k].value for k in BRIDGE_ROWS) == D(38)


def test_the_bridge_of_a_before_leases_result_charges_no_lease_row():
    g = world(lease_principal_paid=[-10, C(None, Status.CONFLICT, reason="conflict:filings")])
    rows = bridge(g, 2023)
    assert rows["result"].detail["which"] == "fcf_normalised_before_leases"
    assert rows["lease_principal"].value == D(0) and rows["result"].value == D(121)


def test_an_assumed_zero_term_keeps_its_note_in_the_bridge_row():
    rows = bridge(world(), 2023)
    assert "assumed_zero:disposal_gains_assets@2023" in rows["disposal_gains"].notes
    assert "assumed_zero:disposal_gains_investments@2023" in rows["disposal_gains"].notes


def test_the_total_capex_twin_is_never_above_the_maintenance_one():
    for lines in ({}, {"impairment_goodwill": [0, 10]}, {"capex_ppe": [-90, -60]}, {"revenue": [800, 800]}):
        g = world(**lines)
        for whole, maintenance in ((fcf_normalised_total_capex, fcf_normalised),
                                   (fcf_normalised_total_capex_before_leases, fcf_normalised_before_leases)):
            if whole(g, 2023).value is not None and maintenance(g, 2023).value is not None:
                assert whole(g, 2023).value <= maintenance(g, 2023).value, lines


def test_the_variants_are_listed_in_the_order_of_the_spec():
    assert list(VARIANTS) == ["fcf_normalised", "fcf_normalised_before_leases",
                              "fcf_normalised_total_capex", "fcf_normalised_total_capex_before_leases"]


def world5(impaired):
    lines = {"revenue": [800, 850, 900, 950, 1000], "ppe_net": [280, 300, 320, 340, 360],
             "capex_ppe": [-90] * 5, "dep_ppe": [45] * 5, "net_profit": [90] * 5, "da_total": [48] * 5,
             "lease_principal_paid": [-10] * 5, "impairment_goodwill": impaired}
    return grid(lines, years=[2019, 2020, 2021, 2022, 2023])


def test_impairments_in_three_of_the_last_five_years_put_the_note_on_the_figures_of_the_last_year_only():
    g = world5([10, 10, 10, 10, 10])
    for fn in FOUR:
        out = fn(g, 2023)
        assert out.value is not None and "impairments_recur" in out.notes, fn.__name__
        assert "impairments_recur" not in fn(g, 2022).notes, fn.__name__  # only the last stored year
    assert "impairments_recur" in bridge(g, 2023)["result"].notes


def test_two_years_with_impairments_in_five_do_not_recur_and_a_year_with_none_has_no_note():
    assert "impairments_recur" not in fcf_normalised(world5([0, 10, 0, 10, 0]), 2023).notes
    assert "impairments_recur" not in fcf_normalised(world5([0, 0, 0, 0, 0]), 2023).notes
    assert "impairments_recur" not in fcf_normalised(world(), 2023).notes
```

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_fcf_normalised.py -q 2>&1 | tail -5
```
Esperado: `ImportError: cannot import name 'BRIDGE_ROWS'`.

- [ ] **Step 3: La implementación**

En `src/valor/metrics/normalised.py`, cambiar las importaciones. Sustituir el bloque

```python
from decimal import Decimal

from valor.calc import Grid, Val, calc, missing
```
por

```python
from dataclasses import replace
from decimal import Decimal

from valor.calc import Grid, Val, calc, missing
from valor.metrics.blocks import leases_inside_debt
from valor.metrics.capex import lease_principal, maintenance_capex, total_capex
```
y añadir al final del fichero:

```python
def _negate(value: Decimal) -> Decimal:
    return Decimal(0) - value


def discontinued_year(g: Grid, y: int) -> bool:
    """The year has a result of discontinued operations that is not zero."""
    value = g.opt("discontinued_ops", y).value
    return value is not None and value != 0


def disposal_gains(g: Grid, y: int) -> Val:
    """Minus the gains on disposals, as they enter the sum (a loss is a negative gain, so it is added)."""
    name = f"disposal_gains_removed@{y}"
    assets = g.opt("disposal_gains_assets", y)
    if discontinued_year(g, y):  # the sale of the business is inside the discontinued result
        return calc(name, _negate, assets)
    return calc(name, lambda a, i: Decimal(0) - a - i, assets, g.opt("disposal_gains_investments", y))


def discontinued_ops(g: Grid, y: int) -> Val:
    """Minus the result of the discontinued operations. It already holds their depreciation, their
    impairment and the gain on their sale, which the other terms may hold too: the year is judged."""
    name = f"discontinued_ops_removed@{y}"
    result = g.opt("discontinued_ops", y)
    if discontinued_year(g, y):
        return calc(name, _negate, result, flags=[Flag.JUDGEMENT], notes=["discontinued_ops_year"])
    return calc(name, _negate, result)


def lease_charge(g: Grid, y: int, *, charged: bool) -> Val:
    """Minus the lease principal, as ``capex.fcf`` charges it. A year whose debt already holds the finance
    leases does not charge it again: judged and noted, and the principal is not read at all."""
    if not charged:
        return calc(f"lease_principal_not_charged@{y}", _zero)
    if leases_inside_debt(g, y):
        return calc(f"lease_principal_charged@{y}", _zero, flags=[Flag.JUDGEMENT],
                    notes=["leases_inside_debt"])
    return calc(f"lease_principal_charged@{y}", _negate, lease_principal(g, y))


def capex_charge(g: Grid, y: int, *, whole: bool) -> Val:
    """Minus the maintenance capex (an estimate, E) or, for the twin, the whole capex."""
    if whole:
        return calc(f"capex_charged@{y}", _negate, total_capex(g, y))
    return calc(f"capex_charged@{y}", _negate, maintenance_capex(g, y))


BRIDGE_ROWS = ("net_profit", "da", "impairments", "disposal_gains", "discontinued_ops", "associates",
               "lease_principal", "capex")
# name -> (whole capex, lease principal charged): the order of the spec (A2)
VARIANTS = {"fcf_normalised": (False, True), "fcf_normalised_before_leases": (False, False),
            "fcf_normalised_total_capex": (True, True),
            "fcf_normalised_total_capex_before_leases": (True, False)}


def rows(g: Grid, y: int, *, whole_capex: bool, charge_lease: bool) -> dict[str, Val]:
    """The terms of the sum, each with the sign it enters with."""
    return {"net_profit": g.v("net_profit", y), "da": g.v("da_total", y),
            "impairments": impairments(g, y), "disposal_gains": disposal_gains(g, y),
            "discontinued_ops": discontinued_ops(g, y), "associates": associates(g, y),
            "lease_principal": lease_charge(g, y, charged=charge_lease),
            "capex": capex_charge(g, y, whole=whole_capex)}


IMPAIRMENTS_RECUR = "impairments_recur"  # the note of A3: they are added back, and they are habitual


def _figure(g: Grid, y: int, name: str, *, whole_capex: bool, charge_lease: bool) -> Val:
    terms = rows(g, y, whole_capex=whole_capex, charge_lease=charge_lease)
    last = bool(g.years) and y == g.years[-1]  # the note speaks of the last stored year only
    notes = [IMPAIRMENTS_RECUR] if last and recurs(g, y) else []
    return calc(f"{name}@{y}", _sum, *terms.values(), notes=notes)


def fcf_normalised(g: Grid, y: int) -> Val:
    """The headline: maintenance capex, lease principal charged (paired with the adjusted EV)."""
    return _figure(g, y, "fcf_normalised", whole_capex=False, charge_lease=True)


def fcf_normalised_before_leases(g: Grid, y: int) -> Val:
    """The same without the lease principal (paired with the EV with leases and the conservative EV)."""
    return _figure(g, y, "fcf_normalised_before_leases", whole_capex=False, charge_lease=False)


def fcf_normalised_total_capex(g: Grid, y: int) -> Val:
    """The headline with the whole capex: nothing estimated, and never above the headline."""
    return _figure(g, y, "fcf_normalised_total_capex", whole_capex=True, charge_lease=True)


def fcf_normalised_total_capex_before_leases(g: Grid, y: int) -> Val:
    return _figure(g, y, "fcf_normalised_total_capex_before_leases", whole_capex=True, charge_lease=False)


def bridge(g: Grid, y: int) -> dict[str, Val]:
    """The rows of the sum of the first variant that has a figure, and its result (``detail.which`` says
    which variant): the annex follows the figure from the profit with them."""
    which = next((name for name, (whole, charge) in VARIANTS.items()
                  if _figure(g, y, name, whole_capex=whole, charge_lease=charge).value is not None),
                 next(iter(VARIANTS)))
    whole, charge = VARIANTS[which]
    result = replace(_figure(g, y, which, whole_capex=whole, charge_lease=charge),
                     detail={"which": which})
    return {**rows(g, y, whole_capex=whole, charge_lease=charge), "result": result}


def bridge_row(g: Grid, y: int, row: str) -> Val:
    return bridge(g, y)[row]
```

En `src/valor/reasons.py`, justo después de la línea `    _note("leases_inside_debt", "los arrendamientos van dentro de la deuda de la empresa"),`, añadir:

```python
    _note("discontinued_ops_year", "hay operaciones interrumpidas en el año: su resultado sale del FCF "
                                   "normalizado, pero las amortizaciones, los deterioros y el capex del "
                                   "año pueden incluirlas; la cifra de ese año no es fiable sin leer la "
                                   "nota"),
```
y en `DERIVED_NAMES_ES`, antes de `"own_cash": "Caja propia",`:

```python
    "fcf_normalised": "FCF normalizado",
    "fcf_normalised_before_leases": "FCF normalizado antes de arrendamientos",
    "fcf_normalised_total_capex": "FCF normalizado con todo el capex",
    "fcf_normalised_total_capex_before_leases": "FCF normalizado con todo el capex, antes de arrendamientos",
    "disposal_gains_removed": "Plusvalías por ventas quitadas",
    "discontinued_ops_removed": "Operaciones interrumpidas quitadas",
    "lease_principal_charged": "Principal de arrendamientos restado",
    "lease_principal_not_charged": "Principal de arrendamientos no restado",
    "capex_charged": "Capex restado",
```

En `ROLES`: `disposal_gains_assets` y `disposal_gains_investments` pasan a `("metric", ())`.

- [ ] **Step 4: Filas de mutación**

```toml
[[mutation]]
task = "p9-5"
file = "src/valor/metrics/normalised.py"
old = '''    return calc(name, lambda a, i: Decimal(0) - a - i, assets, g.opt("disposal_gains_investments", y))'''
new = '''    return calc(name, lambda a, i: Decimal(0) - a + i, assets, g.opt("disposal_gains_investments", y))'''
tests = ["tests/test_fcf_normalised.py"]
note = "a gain on a sold business is added instead of taken out"

[[mutation]]
task = "p9-5"
file = "src/valor/metrics/normalised.py"
old = '''    if discontinued_year(g, y):  # the sale of the business is inside the discontinued result'''
new = '''    if False:  # the sale of the business is inside the discontinued result'''
tests = ["tests/test_fcf_normalised.py"]
note = "a discontinued year reads the gain on the sold business a second time"

[[mutation]]
task = "p9-5"
file = "src/valor/metrics/normalised.py"
old = '''        return calc(name, _negate, result, flags=[Flag.JUDGEMENT], notes=["discontinued_ops_year"])'''
new = '''        return calc(name, _negate, result, flags=[], notes=["discontinued_ops_year"])'''
tests = ["tests/test_fcf_normalised.py"]
note = "a discontinued year is not judged"

[[mutation]]
task = "p9-5"
file = "src/valor/metrics/normalised.py"
old = '''    if leases_inside_debt(g, y):
        return calc(f"lease_principal_charged@{y}", _zero,'''
new = '''    if False:
        return calc(f"lease_principal_charged@{y}", _zero,'''
tests = ["tests/test_fcf_normalised.py"]
note = "the lease principal is charged again where the debt holds the leases"

[[mutation]]
task = "p9-5"
file = "src/valor/metrics/normalised.py"
old = '''    if not charged:
        return calc(f"lease_principal_not_charged@{y}", _zero)'''
new = '''    if charged:
        return calc(f"lease_principal_not_charged@{y}", _zero)'''
tests = ["tests/test_fcf_normalised.py"]
note = "the before-leases twin charges the principal and the headline does not"

[[mutation]]
task = "p9-5"
file = "src/valor/metrics/normalised.py"
old = '''    if whole:
        return calc(f"capex_charged@{y}", _negate, total_capex(g, y))'''
new = '''    if not whole:
        return calc(f"capex_charged@{y}", _negate, total_capex(g, y))'''
tests = ["tests/test_fcf_normalised.py"]
note = "the headline charges the whole capex and the twin the maintenance one"

[[mutation]]
task = "p9-5"
file = "src/valor/metrics/normalised.py"
old = '''                  if _figure(g, y, name, whole_capex=whole, charge_lease=charge).value is not None),'''
new = '''                  if _figure(g, y, name, whole_capex=whole, charge_lease=charge).value is None),'''
tests = ["tests/test_fcf_normalised.py"]
note = "the bridge shows the first variant that has no figure"

[[mutation]]
task = "p9-5"
file = "src/valor/metrics/normalised.py"
old = '''    notes = [IMPAIRMENTS_RECUR] if last and recurs(g, y) else []'''
new = '''    notes = [IMPAIRMENTS_RECUR] if recurs(g, y) else []'''
tests = ["tests/test_fcf_normalised.py"]
note = "the note of recurring impairments goes on the figures of every year that recurs"

[[mutation]]
task = "p9-5"
file = "src/valor/metrics/normalised.py"
old = '''    notes = [IMPAIRMENTS_RECUR] if last and recurs(g, y) else []'''
new = '''    notes = [IMPAIRMENTS_RECUR] if last else []'''
tests = ["tests/test_fcf_normalised.py"]
note = "the note of recurring impairments goes on the last year even when they do not recur"
```

- [ ] **Step 5: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-5
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(fcf): the four normalised figures and their bridge" -m "$TRAILERS"
```

---

## Task 6: El suelo del capex con derechos de uso y la barra de la sección A5

**Files:**
- Modify: `src/valor/metrics/capex.py` (`capex_floor`), `src/valor/reasons.py`
- Create: `tests/test_fcf_normalised_bar.py`
- Modify: `tools/mutations.toml` (filas `p9-6`)

**Interfaces:**
- Consumes: `capex._ifrs_filer`, `capex._holds_finance_leases`, `calc.ASSUMED_ZERO`.
- Produces: `capex.FLOOR_INCLUDES_ROU = "floor_includes_rou"`, y esa nota en el suelo de un año con `floor_from_da_total` cuando `dep_rou` es un cero supuesto y la empresa tiene arrendamientos financieros o presenta con NIIF desde 2019. La cifra del suelo no cambia.

**Decisiones de la tarea:**
- **Quién defiende que el alquiler entra una sola vez en cada régimen.** No lo defienden solas las filas `p9-6` de esta tarea (que solo mutan el suelo del capex): la defienden la Task 2 (el principal de `lease_principal`), la Task 5 (`lease_charge`, el cargo en las cuatro cifras) y la prueba de Micron de la Task 17 (`test_micron_adds_back_only_the_tagged_impairment_and_charges_no_principal_inside_its_debt`). Esta tarea añade la barra que las junta, `test_the_two_worlds_have_the_same_figure_in_each_contract_year_though_the_profit_differs` y `test_the_rent_is_in_the_figure_exactly_once_in_each_regime`, y la nota del suelo.
- La nota `floor_includes_rou` solo se pone en la rama `floor_from_da_total`. Con `dep_ppe` etiquetado el suelo es la mitad de esa depreciación y el motor no puede saber si trae la de los derechos de uso.

- [ ] **Step 1: Las pruebas que fallan**

Crear `tests/test_fcf_normalised_bar.py`. Cálculo a mano de cada mundo: ingresos 1 000, otros costes 600, equipos de 200 que se deprecian 20 al año y se reponen con 20, alquiler de 100 al año durante diez años al 5 %. Años 2020 (año 0) a 2030.

- Mundo de EE. UU.: beneficio `1000 - 600 - 20 - 100 = 280`; D&A 20; sin principal. Cifra: `280 + 20 - 20 = 280`.
- Mundo NIIF 16: derecho de uso 772, depreciación `772 / 10 = 77,2`, pasivo inicial 772, interés del año `5 % x pasivo anterior`, principal `100 - interés`. Beneficio `1000 - 600 - 20 - 77,2 - interés = 302,8 - interés`; D&A `20 + 77,2 = 97,2`. Cifra: `(302,8 - interés) + 97,2 - (100 - interés) - 20 = 280`, en todos los años.
- Capex de mantenimiento: ingresos constantes, crecimiento 0, capex 20, suelo `10`, así que `min(20, max(20, 10)) = 20`. El capex total también es 20.

```python
"""The bar of the section A5: one business written twice (US operating lease, IFRS 16) gives the same FCF
normalizado in each of its ten contract years, although the profit differs in every one."""

from decimal import Decimal

from metric_support import C, grid

from valor.metrics.capex import capex_floor, maintenance_capex
from valor.metrics.normalised import fcf_normalised, fcf_normalised_total_capex

D = Decimal
YEARS = list(range(2020, 2031))  # year 0 and ten years of contract
RENT, RATE, COSTS, RIGHT_OF_USE = D(100), D("0.05"), D(600), D(772)
CONTRACT = YEARS[1:]


def _flat(value):
    return [None] + [value] * 10


def us_world():
    return grid({"revenue": [1000] * 11, "ppe_net": [200] * 11, "capex_ppe": _flat(-20),
                 "dep_ppe": _flat(20), "da_total": _flat(20), "net_profit": _flat(280)},
                years=YEARS, standard="us-gaap")


def ifrs_lines(*, dep_ppe: bool = True, dep_rou: bool = True):
    depreciation = RIGHT_OF_USE / 10
    liability, interest, principal, balance = RIGHT_OF_USE, [None], [None], [None]
    for _ in range(10):
        opening = liability
        paid_interest = liability * RATE
        interest.append(paid_interest)
        principal.append(RENT - paid_interest)
        liability -= RENT - paid_interest
        balance.append(C(opening, concept="ifrs-full:NoncurrentLeaseLiabilities"))
    lines = {"revenue": [1000] * 11, "ppe_net": [200] * 11, "capex_ppe": _flat(-20),
             "da_total": _flat(20 + depreciation),
             "net_profit": [None] + [D(1000) - COSTS - 20 - depreciation - i for i in interest[1:]],
             "lease_principal_paid": [None] + [-p for p in principal[1:]], "lease_noncurrent": balance}
    if dep_ppe:
        lines["dep_ppe"] = _flat(20)
    if dep_rou:
        lines["dep_rou"] = _flat(depreciation)
    return lines


def ifrs_world(**kw):
    return grid(ifrs_lines(**kw), years=YEARS, standard="ifrs-full")


def test_the_two_worlds_have_the_same_figure_in_each_contract_year_though_the_profit_differs():
    us, ifrs = us_world(), ifrs_world()
    for y in CONTRACT:
        for fn in (fcf_normalised, fcf_normalised_total_capex):
            assert fn(us, y).value == D(280), (fn.__name__, y)
            assert fn(ifrs, y).value == D(280), (fn.__name__, y)
    profits = {y: ifrs.v("net_profit", y).value for y in CONTRACT}
    assert len(set(profits.values())) == 10 and all(p != D(280) for p in profits.values())
    interest_year_1 = D(1000) - COSTS - 20 - RIGHT_OF_USE / 10 - profits[2021]
    assert interest_year_1 == D("38.6")  # 5 % of 772: the profit of year 1 is 264,2


def test_the_rent_is_in_the_figure_exactly_once_in_each_regime():
    once = D(1000) - COSTS - RENT - 20  # revenue less the other costs, the rent once, the capex of 20
    for world in (us_world(), ifrs_world()):
        for y in CONTRACT:
            assert fcf_normalised(world, y).value == once == D(280)


def test_the_floor_of_a_filer_with_dep_ppe_is_half_of_it_and_says_nothing_of_rights_of_use():
    out = capex_floor(ifrs_world(), 2025)
    assert out.value == D(10) and "floor_includes_rou" not in out.notes


def test_without_dep_ppe_and_dep_rou_the_ifrs_floor_holds_the_right_of_use_depreciation_and_says_so():
    g = ifrs_world(dep_ppe=False, dep_rou=False)
    floor = capex_floor(g, 2025)
    assert floor.value == D("48.6")  # half of 97,2
    assert {"floor_from_da_total", "floor_includes_rou", "assumed_zero:dep_rou@2025"} <= set(floor.notes)
    out = maintenance_capex(g, 2025)
    assert out.value == D(20) and "floor_exceeds_capex" in out.notes and "floor_includes_rou" in out.notes
    assert fcf_normalised(g, 2025).value == D(280)  # the capex caps it, the figure does not move
    assert "floor_includes_rou" in fcf_normalised(g, 2025).notes


def test_a_floor_that_subtracts_a_tagged_right_of_use_depreciation_does_not_say_it_holds_it():
    floor = capex_floor(ifrs_world(dep_ppe=False), 2025)
    assert floor.value == D(10) and "floor_from_da_total" in floor.notes  # half of 97,2 - 77,2
    assert "floor_includes_rou" not in floor.notes


def test_a_us_filer_with_only_operating_leases_gets_no_such_note():
    lines = {"revenue": [1000] * 11, "ppe_net": [200] * 11, "capex_ppe": _flat(-20), "da_total": _flat(20),
             "net_profit": _flat(280)}
    floor = capex_floor(grid(lines, years=YEARS, standard="us-gaap"), 2025)
    assert floor.value == D(10) and "floor_includes_rou" not in floor.notes


def test_a_us_filer_with_finance_leases_gets_the_note():
    lines = {"revenue": [1000] * 11, "ppe_net": [200] * 11, "capex_ppe": _flat(-20), "da_total": _flat(30),
             "net_profit": _flat(280), "lease_noncurrent": _flat(50)}
    assert "floor_includes_rou" in capex_floor(grid(lines, years=YEARS, standard="us-gaap"), 2025).notes


def test_an_ifrs_filer_before_ifrs_16_gets_no_such_note():
    lines = {"revenue": [1000] * 3, "ppe_net": [200] * 3, "capex_ppe": [None, -20, -20],
             "da_total": [None, 30, 30], "net_profit": [None, 280, 280]}
    g = grid(lines, years=[2017, 2018, 2019], standard="ifrs-full")
    assert "floor_includes_rou" not in capex_floor(g, 2018).notes
```

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_fcf_normalised_bar.py -q 2>&1 | tail -6
```
Esperado: fallan las pruebas de la nota (`floor_includes_rou` no está) y pasa la barra, porque la cifra ya es la misma.

- [ ] **Step 3: La implementación**

En `src/valor/metrics/capex.py`, añadir `ASSUMED_ZERO` a la importación (`from valor.calc import ASSUMED_ZERO, Grid, NotMeaningful, Val, calc, div, missing`) y, bajo `CAPEX_DOUBLE_COUNT = ...`, la constante:

```python
# The floor of a year whose D&A is read as a whole holds the right-of-use depreciation (the rent is
# charged again where the floor binds): the figure is not changed, the floor says so.
FLOOR_INCLUDES_ROU = "floor_includes_rou"
```
y sustituir en `capex_floor` la rama `floor_from_da_total`:

```python
    if g.v("dep_ppe", y).reason == NOT_TAGGED:
        return calc(name, lambda total, acquired, other, rou: _half(total - acquired - other - rou),
                    g.v("da_total", y), g.opt("amort_acquired_intangibles", y),
                    g.opt("amort_other", y), g.opt("dep_rou", y),
                    flags=[Flag.JUDGEMENT], notes=["floor_from_da_total"])
```
por

```python
    if g.v("dep_ppe", y).reason == NOT_TAGGED:
        rou = g.opt("dep_rou", y)
        notes = ["floor_from_da_total"]
        if f"{ASSUMED_ZERO}dep_rou@{y}" in rou.notes and (_ifrs_filer(g, y) or _holds_finance_leases(g, y)):
            notes.append(FLOOR_INCLUDES_ROU)
        return calc(name, lambda total, acquired, other, depreciation: _half(
                        total - acquired - other - depreciation),
                    g.v("da_total", y), g.opt("amort_acquired_intangibles", y),
                    g.opt("amort_other", y), rou, flags=[Flag.JUDGEMENT], notes=notes)
```

En `src/valor/reasons.py`, tras la nota `floor_from_da_total`:

```python
    _note("floor_includes_rou", "el suelo del capex de mantenimiento se calcula sobre una amortización que "
                                "incluye la de los derechos de uso: puede cargar parte del alquiler dos "
                                "veces y dejar la cifra más baja"),
```

- [ ] **Step 4: Filas de mutación**

```toml
[[mutation]]
task = "p9-6"
file = "src/valor/metrics/capex.py"
old = '''        if f"{ASSUMED_ZERO}dep_rou@{y}" in rou.notes and (_ifrs_filer(g, y) or _holds_finance_leases(g, y)):'''
new = '''        if f"{ASSUMED_ZERO}dep_rou@{y}" in rou.notes:'''
tests = ["tests/test_fcf_normalised_bar.py"]
note = "a US filer with only operating leases gets the note on its floor"

[[mutation]]
task = "p9-6"
file = "src/valor/metrics/capex.py"
old = '''        if f"{ASSUMED_ZERO}dep_rou@{y}" in rou.notes and (_ifrs_filer(g, y) or _holds_finance_leases(g, y)):'''
new = '''        if _ifrs_filer(g, y) or _holds_finance_leases(g, y):'''
tests = ["tests/test_fcf_normalised_bar.py"]
note = "a floor that already subtracts a tagged right-of-use depreciation says it holds it"

[[mutation]]
task = "p9-6"
file = "src/valor/metrics/capex.py"
old = '''        if f"{ASSUMED_ZERO}dep_rou@{y}" in rou.notes and (_ifrs_filer(g, y) or _holds_finance_leases(g, y)):'''
new = '''        if f"{ASSUMED_ZERO}dep_rou@{y}" in rou.notes and _ifrs_filer(g, y):'''
tests = ["tests/test_fcf_normalised_bar.py"]
note = "a US filer with finance leases gets no note"
```
Cada fila la mata una prueba: la primera, el mundo de EE. UU. con solo arrendamientos operativos; la segunda, el mundo NIIF con `dep_rou` etiquetado y sin `dep_ppe`; la tercera, el mundo de EE. UU. con arrendamientos financieros.

- [ ] **Step 5: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-6
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(fcf): the maintenance floor says it holds the right-of-use depreciation, and the A5 bar" -m "$TRAILERS"
```

## Task 7: Los ajustes posibles que el mapeo no lee (separable)

La spec (A1) da por hecho que los hechos guardados llegan hasta donde se construye la cifra. No es así: la tabla `gap` del almacén solo guarda los conceptos propios de la empresa, y los conceptos estándar que ninguna línea lee no se guardan. Por eso esta tarea hace el escaneo en el `fetch`, lo guarda en `company.detail["possible_adjustments"]` y lo lee la cuadrícula. Si el controlador decide recortar esta regla, las tareas 1 a 6 y 8 en adelante no dependen de ella, salvo la prueba de Pluxee 2024 de la Task 17, que pasa de 105 con J a 105 sin J.

**Files:**
- Create: `src/valor/adjustments.py`, `tests/test_adjustments.py`, `tests/test_fcf_possible.py`, `tests/test_adjustments_stored.py`
- Modify: `src/valor/calc.py` (`Grid.__init__`), `src/valor/metrics/normalised.py`, `src/valor/pipeline.py`, `src/valor/esef/pipeline.py`, `src/valor/analysis.py`, `src/valor/compare.py`, `src/valor/reasons.py`, `tests/metric_support.py`, `tests/test_esef_golden.py`
- Modify: `tools/mutations.toml` (filas `p9-7`)

**Interfaces:**
- Consumes: `RawFact` e `is_standard_concept` (de `valor.sec.facts`), `is_annual_form` e `is_annual_duration` (de `valor.periods`), `YearLabels.label(end) -> tuple[int, bool]`, `Chart.ids()`, `Mapping.for_line(line_id)`.
- Produces:
  - `adjustments.possible_adjustments(raw: list[RawFact], chart: Chart, mapping: Mapping, labels: YearLabels) -> dict[str, list[dict[str, str]]]`, con la clave el año fiscal como texto y entradas `{"concept": <nombre sin prefijo>, "term": <término>}` ordenadas por término y concepto. Términos: `impairment`, `disposal_assets`, `disposal_investments`, `discontinued`.
  - `adjustments.term_of(name: str) -> str | None`.
  - `Grid(facts, basis_events=(), chart=None, *, standard=None, possible_adjustments=None)` y `Grid.possible(y: int, term: str) -> list[str]`.
  - `normalised.possible_untagged(g, y) -> list[str]` y `normalised.POSSIBLE_NOTE = "possible_untagged_adjustment:"`.
  - `tests/metric_support.grid(..., possible=None)`.
  - La clave `possible_adjustments` en el `detail` de la empresa, escrita por los dos `fetch`.

**Decisiones de la tarea:**
- El escaneo clasifica por el nombre del concepto, no por su definición: es una pista, no una medida. Por eso solo añade J y una nota, nunca cambia una cifra.
- Se escanean los hechos de duración anual de formulario anual, con concepto estándar, de valor distinto de cero, que ninguna línea lee ni usa de puerta (`unless_tagged`) y que no están en la lista de «nunca candidato» de la Parte B.
- La lista de «nunca candidato» son nombres exactos y palabras (también los importes por acción y los flujos de caja de las operaciones interrumpidas, que no son un resultado del año): un concepto que mezcla amortización con deterioro, que mezcla deterioro con reestructuración, el deterioro de participadas o de inversiones financieras, las existencias, los clientes y los instrumentos financieros no se señalan.
- El término `impairment` se señala si las tres líneas de deterioros son un cero supuesto. Los otros términos, si su línea lo es.
- La frase de la spec lleva `{concept}` y `{year}` y el registro solo tiene frases estáticas. Aquí el registro guarda la genérica (la prueba de cierre `test_every_head_the_engine_can_write_has_a_family` exige una familia por cada cabeza que el motor escribe, y esta tarea escribe `possible_untagged_adjustment:`); la frase completa, con el concepto y el año, la hace `reasons.judgement_sentence` y la añade la Task 11, que es la única que la lee. Así la Task 7 se puede quitar entera sin dejar una función huérfana.

- [ ] **Step 1: Las pruebas que fallan**

En `tests/metric_support.py`, `grid` gana `possible: Mapping[str, Sequence[Mapping[str, str]]] | None = None` y pasa `possible_adjustments=possible` a `Grid`.

Crear `tests/test_adjustments.py`:

```python
"""The scan of the facts that no line reads and whose name may be an adjustment (Plan 9, A1)."""

from rawfacts import CHART, MAPPING, flow

from valor.adjustments import possible_adjustments, term_of
from valor.chart import load_ifrs
from valor.periods import build_year_labels

RAW = [
    flow("Revenues", 2021, 100),
    flow("ImpairmentOfOtherAssets", 2021, 7),
    flow("GainLossOnSaleOfBusinessUnit", 2021, 5),
    flow("GainLossOnDisposalOfEquipment", 2021, 3),
    flow("IncomeLossFromDiscontinuedOperationsOther", 2021, -3),
    flow("GoodwillImpairmentLoss", 2021, 9),  # a candidate of a line: the mapping reads it
    flow("ImpairmentOfInventory", 2021, 4),  # a write-down of inventories is a loss of the business
    flow("RestructuringCostsAndAssetImpairmentCharges", 2021, 11),
    flow("ImpairmentOfNothing", 2021, 0),  # tagged zero: nothing to correct
    flow("ImpairmentOfOwnThing", 2021, 8, prefix="co"),  # a company extension is a gap of its own
    flow("ImpairmentOfLateThing", 2021, 6, form="10-Q"),  # not an annual report
    flow("GainLossOnSaleOfAccountsReceivable", 2021, 2),  # the cost of factoring
]


def test_the_scan_lists_what_no_line_reads_by_year_term_and_name():
    found = possible_adjustments(RAW, CHART, MAPPING, build_year_labels(RAW))
    assert found == {"2021": [
        {"concept": "IncomeLossFromDiscontinuedOperationsOther", "term": "discontinued"},
        {"concept": "GainLossOnDisposalOfEquipment", "term": "disposal_assets"},
        {"concept": "GainLossOnSaleOfBusinessUnit", "term": "disposal_investments"},
        {"concept": "ImpairmentOfOtherAssets", "term": "impairment"}]}


def test_an_ifrs_concept_of_the_taxonomy_is_scanned_like_a_us_one():
    chart, mapping = load_ifrs()
    raw = [flow("Revenue", 2021, 100, taxonomy="ifrs-full"),
           flow("GainsLossesOnDisposalsOfInvestments", 2021, 66, taxonomy="ifrs-full"),
           flow("AdjustmentsForLossesGainsOnDisposalOfNoncurrentAssets", 2021, 3, taxonomy="ifrs-full")]
    found = possible_adjustments(raw, chart, mapping, build_year_labels(raw))
    assert found == {"2021": [
        {"concept": "GainsLossesOnDisposalsOfInvestments", "term": "disposal_investments"}]}


def test_the_term_is_read_from_the_name():
    assert term_of("ImpairmentOfLongLivedAssets") == "impairment"
    assert term_of("DisposalGroupNotDiscontinuedOperationGainLossOnDisposal") == "disposal_assets"
    assert term_of("GainLossOnSaleOfSecuritiesNet") == "disposal_investments"
    assert term_of("GainLossOnSaleOfEquityInvestments") == "disposal_investments"
    assert term_of("DepreciationAmortisationAndImpairmentLoss") is None  # bundled with the D&A
    assert term_of("ImpairmentOfInvestmentsAccountedForUsingTheEquityMethod") is None
    assert term_of("Revenues") is None
    assert term_of("IncomeLossFromDiscontinuedOperationsNetOfTaxPerDilutedShare") is None  # per share
    assert term_of("ImpairmentOfLongLivedAssetsPerBasicShare") is None
    assert term_of("CashProvidedByUsedInOperatingActivitiesDiscontinuedOperations") is None
    assert term_of("CashFlowsFromUsedInInvestingActivitiesDiscontinuedOperations") is None
    assert term_of("IncomeLossFromDiscontinuedOperationsNetOfTax") == "discontinued"
```

Crear `tests/test_fcf_possible.py`:

```python
"""A figure whose adjustments the filing may tag with a concept nobody reads is judged and says which."""

from decimal import Decimal

from metric_support import grid

from valor.metrics.normalised import (
    POSSIBLE_NOTE, fcf_normalised, fcf_normalised_before_leases, fcf_normalised_total_capex,
    fcf_normalised_total_capex_before_leases, possible_untagged)
from valor.model import Flag

D = Decimal
Y = [2022, 2023]
FOUR = (fcf_normalised, fcf_normalised_before_leases, fcf_normalised_total_capex,
        fcf_normalised_total_capex_before_leases)
BUSINESS = {"concept": "GainLossOnSaleOfBusinessUnit", "term": "disposal_investments"}


def world(possible=None, **lines):
    base = {"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
            "dep_ppe": [45, 50], "net_profit": [90, 100], "da_total": [48, 50],
            "lease_principal_paid": [-10, -12]}
    return grid({**base, **lines}, years=Y, possible=possible)


def test_a_figure_without_a_possible_adjustment_is_not_judged():
    out = fcf_normalised(world(), 2023)
    assert out.value == D(109) and Flag.JUDGEMENT not in out.flags
    assert not [n for n in out.notes if n.startswith(POSSIBLE_NOTE)]


def test_the_four_figures_are_judged_and_name_the_concept_and_no_value_moves():
    g = world({"2023": [BUSINESS]})
    assert [f(g, 2023).value for f in FOUR] == [D(109), D(121), D(38), D(50)]
    for fn in FOUR:
        out = fn(g, 2023)
        assert Flag.JUDGEMENT in out.flags
        assert f"{POSSIBLE_NOTE}GainLossOnSaleOfBusinessUnit" in out.notes


def test_a_term_the_filer_does_tag_is_not_a_possible_adjustment():
    g = world({"2023": [BUSINESS]}, disposal_gains_investments=[0, 30])
    assert possible_untagged(g, 2023) == []


def test_the_term_must_be_an_assumed_zero_in_every_line_it_reads():
    impairment = {"concept": "ImpairmentOfOtherAssets", "term": "impairment"}
    assert possible_untagged(world({"2023": [impairment]}), 2023) == [
        f"{POSSIBLE_NOTE}ImpairmentOfOtherAssets"]
    tagged = world({"2023": [impairment]}, impairment_goodwill=[0, 10])
    assert possible_untagged(tagged, 2023) == []


def test_a_discontinued_term_is_checked_against_its_own_line():
    found = {"concept": "IncomeLossFromDiscontinuedOperationsOther", "term": "discontinued"}
    assert possible_untagged(world({"2023": [found]}), 2023) == [
        f"{POSSIBLE_NOTE}IncomeLossFromDiscontinuedOperationsOther"]
    assert possible_untagged(world({"2023": [found]}, discontinued_ops=[0, -5]), 2023) == []


def test_only_the_adjustments_of_the_year_count():
    assert possible_untagged(world({"2022": [BUSINESS]}), 2023) == []


def test_two_concepts_give_two_notes_in_order():
    other = {"concept": "GainLossOnSaleOfSubsidiaryStock", "term": "disposal_investments"}
    notes = possible_untagged(world({"2023": [BUSINESS, other]}), 2023)
    assert notes == [f"{POSSIBLE_NOTE}GainLossOnSaleOfBusinessUnit",
                     f"{POSSIBLE_NOTE}GainLossOnSaleOfSubsidiaryStock"]
```

Crear `tests/test_adjustments_stored.py`:

```python
"""A `valor fetch` stores the scan of the possible adjustments beside the company."""

from golden_support import fetch_and_read, golden_cache, stored_company

TERMS = {"impairment", "disposal_assets", "disposal_investments", "discontinued"}


def test_a_sec_fetch_stores_the_scan(capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("MU"), "MU")
    stored = stored_company(tmp_path, "sec:0000723125").detail["possible_adjustments"]
    assert isinstance(stored, dict)
    assert all(year.isdigit() and entries for year, entries in stored.items())
    assert all(set(e) == {"concept", "term"} and e["term"] in TERMS
               for entries in stored.values() for e in entries)
```

En `tests/test_esef_golden.py`, al final de las pruebas de la `world`, añadir:

```python
def test_a_fetch_stores_the_scan_of_the_possible_adjustments(world):
    stored = world.company.detail["possible_adjustments"]
    assert isinstance(stored, dict)
    assert all(set(e) == {"concept", "term"} for entries in stored.values() for e in entries)


def test_pluxees_66_millions_are_a_possible_adjustment_the_mapping_does_not_read(world):
    if world.spec["lei"] != COMPANIES["PLUXEE"]["lei"]:
        pytest.skip("only Pluxee tags the sale of a stake with this concept")
    entries = world.company.detail["possible_adjustments"]["2024"]
    assert {"concept": "GainsLossesOnDisposalsOfInvestments", "term": "disposal_investments"} in entries
    fact = world.facts.get(("disposal_gains_investments", 2024))
    assert fact is None or fact.value is None  # the mapping does not read it
```

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_adjustments.py tests/test_fcf_possible.py -q 2>&1 | tail -5
```
Esperado: `ModuleNotFoundError: valor.adjustments`.

- [ ] **Step 3: La implementación**

Crear `src/valor/adjustments.py`:

```python
"""Facts a filing tags with a standard concept that no chart line reads and whose name says they may be
an adjustment of the normalised FCF (Plan 9, A1): an impairment, a disposal result or a discontinued
operation the engine does not subtract. A hint by name, never a measure: it only judges a figure."""

from __future__ import annotations

from collections import defaultdict

from valor.chart import Chart, Mapping
from valor.periods import YearLabels, is_annual_duration, is_annual_form
from valor.sec.facts import RawFact, is_standard_concept

# Never a candidate (Part B of the spec): bundles of D&A or restructuring, the impairment of the
# investees and of the financial investments, the write-downs of the business, the factoring cost.
NEVER_NAMES = frozenset({
    "RestructuringCostsAndAssetImpairmentCharges", "RestructuringSettlementAndImpairmentProvisions",
    "EquityMethodInvestmentOtherThanTemporaryImpairment", "InventoryWriteDown",
    "EquitySecuritiesWithoutReadilyDeterminableFairValueImpairmentLossAnnualAmount",
    "GainLossOnSaleOfAccountsReceivable"})
NEVER_WORDS = ("Inventory", "Inventories", "Receivable", "CreditLoss", "FinancialInstrument",
               "FinancialAsset", "Restructuring", "EquityMethod", "EquitySecurities",
               "DepreciationAndAmortisation", "DepreciationAmortisation", "DepreciationAndAmortization",
               "PerShare", "PerBasic", "PerDiluted",  # a per-share figure is never an amount of the year
               "CashProvidedBy", "CashFlows", "OperatingActivities", "InvestingActivities",
               "FinancingActivities")  # the cash flows of the discontinued operations are not a result
INVESTMENT_WORDS = ("Investment", "Business", "Securities", "Subsidiar")


def term_of(name: str) -> str | None:
    """The term of the sum a concept name may belong to, or ``None`` when it is not a hint."""
    if name in NEVER_NAMES or any(word in name for word in NEVER_WORDS):
        return None
    if "Impairment" in name:
        return "impairment"
    if "Discontinued" in name and "NotDiscontinued" not in name:
        return "discontinued"
    if "Disposal" in name or ("Sale" in name and ("GainLoss" in name or "GainsLosses" in name)):
        return "disposal_investments" if any(w in name for w in INVESTMENT_WORDS) else "disposal_assets"
    return None


def possible_adjustments(raw: list[RawFact], chart: Chart, mapping: Mapping,
                         labels: YearLabels) -> dict[str, list[dict[str, str]]]:
    """Fiscal year -> the concepts of its annual filings that may hide an adjustment the mapping leaves in."""
    read = {c.concept for line in chart.ids() for c in mapping.for_line(line)}
    gates = {gate for line in chart.ids() for c in mapping.for_line(line) for gate in c.unless_tagged}
    found: dict[int, set[tuple[str, str]]] = defaultdict(set)
    for f in raw:
        if not is_standard_concept(f.concept) or not is_annual_form(f.form):
            continue
        if f.start is None or not is_annual_duration(f.start, f.end) or f.value == 0:
            continue
        if f.concept in read or f.concept in gates:
            continue
        name = f.concept.split(":", 1)[1]
        term = term_of(name)
        if term is not None:
            found[labels.label(f.end)[0]].add((term, name))
    return {str(year): [{"concept": name, "term": term} for term, name in sorted(entries)]
            for year, entries in sorted(found.items())}
```

En `src/valor/calc.py`, cambiar la firma de `Grid.__init__` (la línea que termina en `*, standard: str | None = None):`) por

```python
                 chart: Chart | None = None, *, standard: str | None = None,
                 possible_adjustments: Mapping[str, Sequence[Mapping[str, str]]] | None = None):
```
y, justo después de la línea `self.standard = standard  # "ifrs-full", "us-gaap" or None: the company's, not a line's`, añadir:

```python
        # fiscal year -> the concepts of its filings no line reads whose name may be an adjustment (A1)
        self._possible = {int(year): [dict(e) for e in entries]
                          for year, entries in (possible_adjustments or {}).items()}
```
y, junto a `def opt`, el método:

```python
    def possible(self, y: int, term: str) -> list[str]:
        """The concepts of year ``y`` that no line reads and whose name says they may be of ``term``."""
        return [e["concept"] for e in self._possible.get(y, ()) if e["term"] == term]
```

En `src/valor/metrics/normalised.py`, cambiar `from valor.calc import Grid, Val, calc, missing` por `from valor.calc import ASSUMED_ZERO, Grid, Val, calc, missing` y añadir, antes de `def _figure`:

```python
POSSIBLE_NOTE = "possible_untagged_adjustment:"
POSSIBLE_TERMS = (("impairment", IMPAIRMENT_LINES), ("disposal_assets", ("disposal_gains_assets",)),
                  ("disposal_investments", ("disposal_gains_investments",)),
                  ("discontinued", ("discontinued_ops",)))


def possible_untagged(g: Grid, y: int) -> list[str]:
    """One note for each concept of the filing that may hold an adjustment of a term the filer does not tag
    (an assumed zero in every line it reads): the figure is judged and says which concept."""
    notes: list[str] = []
    for term, lines in POSSIBLE_TERMS:
        if all(f"{ASSUMED_ZERO}{line}@{y}" in g.opt(line, y).notes for line in lines):
            notes += [f"{POSSIBLE_NOTE}{concept}" for concept in g.possible(y, term)]
    return notes
```
y cambiar el cuerpo de `_figure` (tal como lo dejó la Task 5):

```python
    terms = rows(g, y, whole_capex=whole_capex, charge_lease=charge_lease)
    last = bool(g.years) and y == g.years[-1]  # the note speaks of the last stored year only
    notes = [IMPAIRMENTS_RECUR] if last and recurs(g, y) else []
    return calc(f"{name}@{y}", _sum, *terms.values(), notes=notes)
```
por

```python
    terms = rows(g, y, whole_capex=whole_capex, charge_lease=charge_lease)
    last = bool(g.years) and y == g.years[-1]  # the note speaks of the last stored year only
    notes = [IMPAIRMENTS_RECUR] if last and recurs(g, y) else []
    possible = possible_untagged(g, y)
    return calc(f"{name}@{y}", _sum, *terms.values(), flags=[Flag.JUDGEMENT] if possible else (),
                notes=[*notes, *possible])
```
(las dos líneas de `last` y `notes` no cambian: las filas `p9-5` siguen encontrando su `old`).

En `src/valor/pipeline.py` y `src/valor/esef/pipeline.py`, importar `from valor.adjustments import possible_adjustments` (en orden alfabético entre los `from valor...`) y añadir al `detail`, justo después de la línea de `basis_events`:
- SEC: `"possible_adjustments": possible_adjustments(raw_all, chart, mapping, result.labels),`
- ESEF: `"possible_adjustments": possible_adjustments(raw, chart, mapping, result.labels),`

En `src/valor/analysis.py` y `src/valor/compare.py`, la construcción de la `Grid` (que la Task 2 dejó con `standard=...`) añade `possible_adjustments=(company.detail or {}).get("possible_adjustments")` (en `compare.py`, `(entry.company.detail or {}).get(...)`):

```python
    g = Grid(facts, (company.detail or {}).get("basis_events", ()), standard=company.accounting_standard,
             possible_adjustments=(company.detail or {}).get("possible_adjustments"))
```

En `src/valor/reasons.py`, tras la nota `floor_includes_rou` de la Task 6:

```python
    _note("possible_untagged_adjustment", "la empresa etiqueta un concepto que el motor no lee y que puede "
                                          "ser una plusvalía o un deterioro: el FCF normalizado de ese año "
                                          "puede incluirlo sin corregir"),
```
(la nota va en el registro desde aquí; la frase con el concepto y el año, en la Task 11).

- [ ] **Step 4: Filas de mutación**

```toml
[[mutation]]
task = "p9-7"
file = "src/valor/adjustments.py"
old = '''        if f.start is None or not is_annual_duration(f.start, f.end) or f.value == 0:'''
new = '''        if f.start is None or not is_annual_duration(f.start, f.end):'''
tests = ["tests/test_adjustments.py"]
note = "a tagged zero is listed as a possible adjustment"

[[mutation]]
task = "p9-7"
file = "src/valor/adjustments.py"
old = '''        if f.concept in read or f.concept in gates:'''
new = '''        if f.concept in gates:'''
tests = ["tests/test_adjustments.py"]
note = "a concept a line reads is listed as a possible adjustment"

[[mutation]]
task = "p9-7"
file = "src/valor/adjustments.py"
old = '''    if name in NEVER_NAMES or any(word in name for word in NEVER_WORDS):'''
new = '''    if name in NEVER_NAMES:'''
tests = ["tests/test_adjustments.py"]
note = "an inventory write-down is a hint"

[[mutation]]
task = "p9-7"
file = "src/valor/metrics/normalised.py"
old = '''        if all(f"{ASSUMED_ZERO}{line}@{y}" in g.opt(line, y).notes for line in lines):'''
new = '''        if True:'''
tests = ["tests/test_fcf_possible.py"]
note = "a term the filer does tag is still flagged"

[[mutation]]
task = "p9-7"
file = "src/valor/metrics/normalised.py"
old = '''    return calc(f"{name}@{y}", _sum, *terms.values(), flags=[Flag.JUDGEMENT] if possible else (),'''
new = '''    return calc(f"{name}@{y}", _sum, *terms.values(), flags=(),'''
tests = ["tests/test_fcf_possible.py"]
note = "a possible adjustment is noted and not judged"

[[mutation]]
task = "p9-7"
file = "src/valor/pipeline.py"
old = '''            "possible_adjustments": possible_adjustments(raw_all, chart, mapping, result.labels),'''
new = '''            "possible_adjustments_x": possible_adjustments(raw_all, chart, mapping, result.labels),'''
tests = ["tests/test_adjustments_stored.py"]
note = "the SEC fetch does not store the scan"

[[mutation]]
task = "p9-7"
file = "src/valor/esef/pipeline.py"
old = '''            "possible_adjustments": possible_adjustments(raw, chart, mapping, result.labels),'''
new = '''            "possible_adjustments_x": possible_adjustments(raw, chart, mapping, result.labels),'''
tests = ["tests/test_esef_golden.py"]
note = "the ESEF fetch does not store the scan"
```

- [ ] **Step 5: Medir el ruido**

El escaneo clasifica por nombre y puede señalar de más. Antes del commit, crear `tests/test_tmp_noise.py` (no se commitea) que haga el `fetch` de cada fixture SEC congelada (`AAPL`, `KO`, `WMT`, `MU`, `UL`, `DEO`) con `fetch_and_read(capsys, tmp_path, golden_cache(ticker), ticker)` e imprima `stored_company(tmp_path, ticker).detail["possible_adjustments"]` (si el almacén no resuelve el ticker, con el CIK de la prueba de la empresa). Las cuatro fixtures ESEF ya están en el `World` de `tests/test_esef_golden.py`: allí se imprime `world.company.detail["possible_adjustments"]`. El informe de la tarea lista, por empresa, los conceptos y su término, y el fichero temporal se borra.

Lo esperado es Pluxee 2024 con `GainsLossesOnDisposalsOfInvestments`. Si Apple, Coca-Cola, Walmart o Micron reciben una entrada que la spec no espera, el implementador la pone en el informe y no la quita sin preguntar: la nota solo añade J, y J no mueve ninguna celda de la spec.

- [ ] **Step 6: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-7
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(fcf): flag a figure whose filing tags a possible adjustment nobody reads" -m "$TRAILERS"
```

---

## Task 8: Las series de `valor metrics`, el crecimiento y el nombre de la media

**Files:**
- Modify: `src/valor/analysis.py`, `src/valor/report.py` (una fila del crecimiento), `src/valor/cli.py` (la ayuda de `--fcf-window`)
- Modify: `tests/test_analysis.py`, `tests/test_analysis_own_cash.py`, `tests/test_discontinued.py`, `tests/test_metrics_cli.py`, `tests/test_golden_micron.py`, `tests/test_report.py`
- Create: `tests/test_analysis_fcf_normalised.py`
- Modify: `tools/mutations.toml` (filas `p9-8`)

**Interfaces:**
- Consumes: `normalised.fcf_normalised`, `fcf_normalised_before_leases`, `fcf_normalised_total_capex`, `fcf_normalised_total_capex_before_leases`, `normalised.BRIDGE_ROWS`, `normalised.bridge_row`.
- Produces: en `analyse(...)`: `series.cash` con cuatro claves nuevas; el grupo `series.fcf_bridge` (nueve claves: `BRIDGE_ROWS` y `result`); `series.growth` con `fcf_normalised_yoy` y `fcf_normalised_cagr{3,5,10}` en lugar de `fcf_yoy` y `fcf_cagr{3,5,10}`; el bloque de nivel superior `fcf_cash_means` con el contenido del antiguo `normalised_fcf`.

**Decisiones de la tarea:**
- Una clave nunca cambia de significado: `fcf_yoy` y `fcf_cagr*` salen de la salida (la spec, C1) y no se reutilizan.
- `report.py` solo cambia aquí la fila `fcf_yoy` de `METRIC_GROUPS`, porque una prueba existente exige que cada fila sea una serie del motor. El resto de la tabla de caja es de la Task 11.
- Los cinco cambios de `"normalised_fcf"` en las pruebas existentes son mecánicos y se hacen con `sed`.

- [ ] **Step 1: Las pruebas que fallan**

Crear `tests/test_analysis_fcf_normalised.py`. Mundo de diez años (2014 a 2023): ingresos 1 000 constantes, capex de 30, depreciación de PP&E de 40 (suelo 20), así que el capex de mantenimiento es `max(30 - 0, 20) = 30`. Beneficio neto `100 + 10 k` con `k = 0` en 2014, D&A 50, principal de arrendamientos 12. La cifra de 2023 (`k = 9`): `190 + 50 - 12 - 30 = 198`. La de 2022: 188. 2014 no tiene cifra: sin ejercicio anterior no hay crecimiento ni capex de mantenimiento.

```python
"""`valor metrics` gives the four normalised figures, the bridge and the mean under its new name."""

from datetime import date
from decimal import Decimal

from metric_support import facts_of

from valor.analysis import analyse
from valor.fx import FxBook
from valor.metrics.normalised import BRIDGE_ROWS
from valor.store import Company

D = Decimal
YEARS = list(range(2014, 2024))


def run(**kw):
    facts = facts_of({
        "revenue": [1000] * 10, "ppe_net": [360] * 10, "capex_ppe": [-30] * 10, "dep_ppe": [40] * 10,
        "net_profit": [100 + 10 * k for k in range(10)], "da_total": [50] * 10,
        "lease_principal_paid": [-12] * 10}, years=YEARS)
    firm = Company("c", "Synth", ticker="SYN", currency="USD", fetched_on="2026-10-21", detail={})
    return analyse(firm, facts, None, FxBook({}), today=date(2024, 4, 5), **kw)


def value(out, group, name, year):
    return Decimal(out["series"][group][name][str(year)]["value"])


def test_the_cash_group_has_the_four_figures_and_the_old_four_keep_their_keys():
    out = run()
    assert value(out, "cash", "fcf_normalised", 2023) == D(198)  # 190 + 50 - 12 - 30
    assert value(out, "cash", "fcf_normalised_before_leases", 2023) == D(210)
    assert value(out, "cash", "fcf_normalised_total_capex", 2023) == D(198)  # capex 30 = maintenance 30
    assert value(out, "cash", "fcf_normalised_total_capex_before_leases", 2023) == D(210)
    assert {"fcf", "fcf_before_leases", "fcf_simple", "fcf_simple_before_leases", "fcf_minus_sbc",
            "cash_conversion"} <= set(out["series"]["cash"])


def test_the_bridge_group_has_one_key_per_row_and_the_result():
    out = run()
    assert list(out["series"]["fcf_bridge"]) == [*BRIDGE_ROWS, "result"]
    assert value(out, "fcf_bridge", "net_profit", 2023) == D(190)
    assert value(out, "fcf_bridge", "lease_principal", 2023) == D(-12)
    assert value(out, "fcf_bridge", "capex", 2023) == D(-30)
    assert value(out, "fcf_bridge", "result", 2023) == D(198)
    assert out["series"]["fcf_bridge"]["result"]["2023"]["detail"]["which"] == "fcf_normalised"


def test_the_growth_of_the_cash_figure_leaves_and_the_growth_of_the_normalised_one_arrives():
    growth = run()["series"]["growth"]
    assert not {"fcf_yoy", "fcf_cagr3", "fcf_cagr5", "fcf_cagr10"} & set(growth)
    assert {"fcf_normalised_yoy", "fcf_normalised_cagr3", "fcf_normalised_cagr5",
            "fcf_normalised_cagr10"} <= set(growth)
    cell = growth["fcf_normalised_yoy"]["2023"]
    assert cell["value"] is not None, cell  # the cash figure of this world is a gap: it would fail here
    assert Decimal(cell["value"]).quantize(D("0.000001")) == D("0.053191")  # 198 / 188 - 1


def test_the_mean_of_the_cash_figure_is_renamed_and_keeps_its_content():
    out = run(fcf_window=7, lynch="cyclical")
    assert "normalised_fcf" not in out
    means = out["fcf_cash_means"]
    assert set(means) == {"fcf", "fcf_before_leases", "judgement"}
    assert set(means["fcf"]) == {"last5", "full", "judgement"}
    assert means["judgement"] == {"window": 7, "lynch": "cyclical"}
```

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_analysis_fcf_normalised.py -q 2>&1 | tail -5
```
Esperado: `KeyError: 'fcf_normalised'`.

- [ ] **Step 3: La implementación**

En `src/valor/analysis.py`:

- Importar el módulo, justo después de `from valor.metrics import market as mk`: `from valor.metrics import normalised as figures`.
- `GROWTH_SERIES`: sustituir `"fcf": capex.fcf}` por `"fcf_normalised": figures.fcf_normalised}`.
- En `YEARLY["cash"]`, tras `"fcf_minus_sbc": capex.fcf_minus_sbc, "cash_conversion": ratios.cash_conversion,`, añadir las cuatro cifras:

```python
        "fcf_normalised": figures.fcf_normalised,
        "fcf_normalised_before_leases": figures.fcf_normalised_before_leases,
        "fcf_normalised_total_capex": figures.fcf_normalised_total_capex,
        "fcf_normalised_total_capex_before_leases": figures.fcf_normalised_total_capex_before_leases,
```
- Después del grupo `"cash"` y antes de `"solidity"`, el grupo del puente:

```python
    "fcf_bridge": {row: partial(figures.bridge_row, row=row) for row in (*figures.BRIDGE_ROWS, "result")},
```
- Renombrar la clave de salida `"normalised_fcf": {` por `"fcf_cash_means": {`.

En `src/valor/report.py`, la fila `("fcf_yoy", "FCF, variación anual", "pct")` de `METRIC_GROUPS["metrics_growth"]` pasa a `("fcf_normalised_yoy", "FCF normalizado, variación anual", "pct")`. En `tests/test_report.py:935`, la fila de `PINNED_METRICS` igual.

En `src/valor/cli.py`, la ayuda de `--fcf-window` de `metrics` (línea ~2088) queda `help="years of the cash FCF mean chosen by judgement (7 or more); needs --lynch"`.

Las pruebas existentes que leen la clave vieja:

```bash
sed -i 's/"normalised_fcf"/"fcf_cash_means"/g' tests/test_discontinued.py tests/test_golden_micron.py \
  tests/test_analysis.py tests/test_analysis_own_cash.py tests/test_metrics_cli.py
```
`tests/test_analysis_own_cash.py::test_without_own_cash_the_analysis_is_what_it_was` fija el resumen de toda la salida de Apple (`APPLE_DIGEST`) y cambia con esta tarea, porque la salida gana claves y pierde otras. El implementador **no copia el valor que imprime la aserción sin mirar**: guarda la salida de Apple antes y después (`json.dumps(out, default=str, sort_keys=True)` a dos ficheros en el directorio temporal), comprueba con `diff` que lo único que cambia son las claves que esta tarea nombra (las cuatro de `series.cash`, el grupo `series.fcf_bridge`, las claves de crecimiento renombradas y `fcf_cash_means`) y que ninguna cifra de una clave que se queda se mueve, y solo entonces fija el valor nuevo y lo nombra en el informe. Las Tasks 9 y 10 vuelven a hacerlo con sus claves.

En `tests/test_discontinued.py::test_the_warning_changes_no_figure` el grupo `fcf_bridge` es nuevo y la fila `discontinued_ops` del puente lleva el resultado de las operaciones interrumpidas (la spec lo saca de la cifra), así que las dos series ya no son iguales en un año con ese resultado, y lo mismo las cuatro cifras de `series.cash` en un mundo con beneficio. La prueba sigue diciendo que **el aviso** no cambia ninguna cifra: compara todo menos esos dos sitios, y una prueba nueva fija lo que sí cambia. La línea `assert marked["series"] == plain["series"] and marked["averages"] == plain["averages"]` pasa a

```python
    assert apart(marked["series"]) == apart(plain["series"]) and marked["averages"] == plain["averages"]
```
y, antes de la prueba, se añaden el ayudante y la prueba nueva:

```python
NORMALISED = ("fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
              "fcf_normalised_total_capex_before_leases")


def apart(series):
    """The series without what the discontinued result is meant to move: the bridge and the four figures."""
    return {group: {k: v for k, v in rows.items() if k not in NORMALISED}
            for group, rows in series.items() if group != "fcf_bridge"}


def test_the_discontinued_result_leaves_the_normalised_figure_and_the_bridge_shows_it():
    base = {"revenue": [100, 110, 120, 130], "ppe_net": [100, 100, 100, 100], "capex_ppe": [-10] * 4,
            "dep_ppe": [10] * 4, "net_profit": [20, 21, 22, 23], "da_total": [10] * 4,
            "lease_principal_paid": [-3] * 4}
    plain = analysed(facts_of({**base, "discontinued_ops": [None] * 4}, years=YEARS))
    marked = analysed(facts_of({**base, "discontinued_ops": [None, None, 40, -50]}, years=YEARS))

    def at(out, group, name, year):
        cell = out["series"][group][name][str(year)]
        assert cell["value"] is not None, cell
        return Decimal(cell["value"])

    for year, result in ((2024, 40), (2025, -50)):
        assert at(marked, "fcf_bridge", "discontinued_ops", year) == -result
        figure_marked = at(marked, "cash", "fcf_normalised", year)
        assert figure_marked == at(plain, "cash", "fcf_normalised", year) - result
        assert at(marked, "fcf_bridge", "result", year) == at(marked, "cash", "fcf_normalised", year)
    assert at(marked, "cash", "fcf_normalised", 2023) == at(plain, "cash", "fcf_normalised", 2023)
    assert at(plain, "fcf_bridge", "discontinued_ops", 2024) == 0
```
(`Decimal` ya se importa en el fichero). Las cifras de 2024 y 2025 las da `-result` por construcción: el valor exacto de la cifra lo fija `tests/test_fcf_normalised.py`.

En `tests/test_analysis.py`, `test_the_answer_covers_the_requested_years_and_every_group_of_metrics` pasa a esperar `{"returns", "cash", "fcf_bridge", "solidity", "growth", "per_share"}`. En `tests/test_golden_micron.py:152`, la fila `fcf_cagr3` pasa a `fcf_normalised_cagr3` y su motivo esperado se lee del motor: el final de 2023 es `-5 708` (no positivo), y si el inicio de 2020 no tiene cifra el motivo nombra esa entrada. El informe de la tarea dice cuál salió y por qué.

- [ ] **Step 4: Filas de mutación**

```toml
[[mutation]]
task = "p9-8"
file = "src/valor/analysis.py"
old = '''    "fcf_normalised": figures.fcf_normalised}'''
new = '''    "fcf_normalised": capex.fcf}'''
tests = ["tests/test_analysis_fcf_normalised.py"]
note = "the growth of the normalised FCF is read from the cash figure"

[[mutation]]
task = "p9-8"
file = "src/valor/analysis.py"
old = '''        "fcf_normalised": figures.fcf_normalised,
        "fcf_normalised_before_leases": figures.fcf_normalised_before_leases,'''
new = '''        "fcf_normalised": figures.fcf_normalised_before_leases,
        "fcf_normalised_before_leases": figures.fcf_normalised,'''
tests = ["tests/test_analysis_fcf_normalised.py"]
note = "the two normalised figures of the cash group swap their keys"

[[mutation]]
task = "p9-8"
file = "src/valor/analysis.py"
old = '''        "fcf_cash_means": {'''
new = '''        "normalised_fcf": {'''
tests = ["tests/test_analysis_fcf_normalised.py"]
note = "the mean keeps the old name"
```

- [ ] **Step 5: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-8
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(analysis): the normalised FCF series, its bridge and growth; the mean is the cash one" -m "$TRAILERS"
```

## Task 9: Las rentabilidades del último ejercicio y su rango

**Files:**
- Modify: `src/valor/metrics/market.py`, `src/valor/analysis.py`, `src/valor/report.py` (solo `_yield_label`, sus constantes y `drawn_simple`: lo mínimo para que `report-tables` siga entendiendo toda clave de `market.yields` que esta tarea escribe)
- Modify: `tests/test_analysis.py` (el conjunto exacto de claves de `market.yields`), `tests/test_analysis_own_cash.py` (el de `own_cash.yields` y el resumen de Apple)
- Create: `tests/test_market_range.py`, `tests/test_analysis_fcf_yields.py`, `tests/test_yield_labels.py`
- Modify: `tools/mutations.toml` (filas `p9-9`)

**Interfaces:**
- Consumes: `figures.fcf_normalised`, `fcf_normalised_before_leases`, `fcf_normalised_total_capex`, `fcf_normalised_total_capex_before_leases` (Task 5), `capex.fcf_simple_flow`, `capex.fcf_simple_before_leases`, `mk.fcf_yield`, los cuatro VE de `analyse`.
- Produces, en `valor.metrics.market`:
  - `RANGE_YEARS = 5` y `RANGE_MIN = 3`.
  - `year_yield(name: str, flow: Val, year: int, ev: Val) -> Val`: la rentabilidad del flujo del ejercicio `year` sobre el VE de hoy, con `detail.fiscal_year` y `detail.years_used == [year]`.
  - `yield_range(low: str, high: str, flows: Mapping[int, Val], ev: Val, *, size: int = RANGE_YEARS, judged: bool = False) -> tuple[Val, Val]`: la menor y la mayor rentabilidad de los últimos `size` ejercicios guardados, cada una con `detail.fiscal_year` (su año) y `detail.years_used` (los años que cuentan).
- Produces, en `analyse`, dentro de `market.yields` (y, con caja propia, dentro de `market.own_cash.yields`):

| Clave | Flujo | Sobre | Rango |
|---|---|---|---|
| `fcf_normalised_yield_adjusted` | `fcf_normalised` | VE ajustado | sí |
| `fcf_normalised_yield_adjusted_with_leases` | `fcf_normalised_before_leases` | VE con arrendamientos | no |
| `fcf_normalised_yield_conservative` | `fcf_normalised_before_leases` | VE conservador | sí |
| `fcf_normalised_total_capex_yield_adjusted` | `fcf_normalised_total_capex` | VE ajustado | sí |
| `fcf_normalised_total_capex_yield_conservative` | `fcf_normalised_total_capex_before_leases` | VE conservador | sí |
| `fcf_simple_yield_adjusted_year` | `capex.fcf_simple_flow` | VE ajustado | sí |
| `fcf_simple_yield_conservative_year` | `capex.fcf_simple_before_leases` | VE conservador | sí |

  Cada rango son dos claves hermanas, la clave seguida de `_range_low` y `_range_high`. La gemela de caja propia añade `_own_cash` al final de la clave, y a las dos simples se lo inserta antes de `_year` (`fcf_simple_yield_adjusted_own_cash_year`). La de VE con arrendamientos no tiene gemela de caja propia, como hoy.
- Produces, en `valor.report` (los pasa aquí de la Task 11 para que ninguna tarea deje `report-tables` roto): `NORMALISED_YIELDS: tuple[str, ...]` (las cinco claves normalizadas de la tabla), `NORMALISED_YIELD_ES: dict[str, str]` (su etiqueta), `RANGE_SIDES: dict[str, str]`; `_yield_label(key, cell, last=None)` entiende las claves normalizadas, sus extremos de rango y sus gemelas de caja propia (las etiquetas viejas no cambian hasta la Task 11); `drawn_simple` mira solo las claves terminadas en `_last5`.

**Decisiones de la tarea:**
- **La caja propia ya llega filtrada.** Desde el Plan 8 (arreglo final, `5c547e5`) `analyse` filtra `own` con `blocks.has_client_funds_in(g, int(year))` y solo lo que queda llega a `_own_cash_market`. Las gemelas de caja propia de esta tarea salen de ese `own` ya filtrado (la tarea solo añade los parámetros `stored` y `window` a `_own_cash_market`) y no vuelven a leer `company.detail["own_cash"]`: un año sin fondos de clientes no tiene gemelas. Por eso el `run` de `tests/test_analysis_fcf_yields.py` lleva `restricted_cash`.
- El rango recorre los últimos `RANGE_YEARS` ejercicios guardados, o los `N` de `--fcf-window` (la spec, C3). Con `--fcf-window` el rango lleva J y `detail.window == N`. Sin él, no lleva ninguna de las dos cosas.
- Un ejercicio sin cifra (un hueco o una cifra no significativa) se deja fuera y `years_used` lo refleja. Con menos de `RANGE_MIN` ejercicios el rango es un hueco con el motivo `insufficient_history:needs_3_meaningful_years`, que el registro ya traduce («hacen falta al menos 3 años con significado»). No hace falta ninguna familia nueva.
- Si el VE no existe o no es positivo, el motivo del rango es el del VE, no el de la historia. Así «Pluxee sin VE» no dice «falta historia».
- Las rentabilidades simples del último ejercicio llevan rango porque la spec lo pide («They have the range too»).
- Las claves viejas (`fcf_yield_*_{last5,full,judgement}`, las simples de `_last5` y sus gemelas) no se tocan.
- **`report-tables` no se rompe entre la Task 9 y la 11.** `unknowns_tables` y `references` llaman a `_yield_label` con toda clave que `note_yields` deja pasar; con una clave que no conoce, `_yield_label` revienta (`internal: 'fcf_normalised_yield'`) y fallan cientos de pruebas. Por eso esta tarea trae de la Task 11 el reconocimiento de las claves nuevas en `_yield_label` y la línea de `drawn_simple` que deja fuera las simples de `_year` y sus rangos. Lo que la Task 11 conserva es la tabla de mercado, el cambio de «FCF» a «FCF de caja» en las claves viejas y el contraste.

- [ ] **Step 1: Las pruebas que fallan**

Crear `tests/test_market_range.py`:

```python
"""The yield of one year and the range of the last years, on cells written by hand."""

from decimal import Decimal

from valor.calc import calc, missing
from valor.metrics.market import RANGE_MIN, RANGE_YEARS, year_yield, yield_range
from valor.model import Flag, Status

D = Decimal
EV = calc("adjusted_ev@2023", lambda: D(1000))


def flow(year, value):
    return calc(f"f@{year}", lambda: D(value))


def gap(year):
    return missing(f"f@{year}", "missing_input:net_profit")


def flows(**by_year):
    return {int(y[1:]): flow(int(y[1:]), v) if v is not None else gap(int(y[1:]))
            for y, v in by_year.items()}


def test_the_constants_are_the_ones_of_the_spec():
    assert (RANGE_YEARS, RANGE_MIN) == (5, 3)


def test_the_yield_of_a_year_names_the_year():
    got = year_yield("y", flow(2023, 150), 2023, EV)
    assert got.value == D("0.15")
    assert got.detail["fiscal_year"] == 2023 and got.detail["years_used"] == [2023]


def test_the_yield_of_a_flow_without_figure_is_the_gap_and_names_no_year():
    got = year_yield("y", gap(2023), 2023, EV)
    assert got.value is None and "fiscal_year" not in got.detail


def test_the_range_is_the_lowest_and_the_highest_of_the_last_five_years_with_their_years():
    low, high = yield_range("lo", "hi", flows(y2018=1, y2019=100, y2020=150, y2021=120, y2022=80,
                                              y2023=140), EV)
    assert (low.name, high.name) == ("lo", "hi")
    assert (low.value, high.value) == (D("0.08"), D("0.15"))
    assert (low.detail["fiscal_year"], high.detail["fiscal_year"]) == (2022, 2020)
    assert low.detail["years_used"] == [2019, 2020, 2021, 2022, 2023]  # 2018 is outside the five
    assert "window" not in low.detail and Flag.JUDGEMENT not in low.flags


def test_a_judged_window_widens_the_range_marks_it_and_says_its_size():
    values = dict(y2015=10, y2016=10, y2017=100, y2018=150, y2019=120, y2020=80, y2021=140, y2022=90,
                  y2023=110)
    low, high = yield_range("lo", "hi", flows(**values), EV, size=7, judged=True)
    assert (low.value, high.value) == (D("0.08"), D("0.15"))  # the two years of 10 are outside the 7
    assert low.detail["years_used"] == [2017, 2018, 2019, 2020, 2021, 2022, 2023]
    assert low.detail["window"] == 7 and Flag.JUDGEMENT in low.flags and Flag.JUDGEMENT in high.flags


def test_a_year_without_a_figure_is_left_out_and_the_years_used_say_so():
    low, high = yield_range("lo", "hi", flows(y2019=100, y2020=150, y2021=None, y2022=80, y2023=140), EV)
    assert low.detail["years_used"] == [2019, 2020, 2022, 2023]
    assert (low.value, high.value) == (D("0.08"), D("0.15"))


def test_two_years_with_a_figure_are_not_a_range():
    low, high = yield_range("lo", "hi", flows(y2019=None, y2020=None, y2021=None, y2022=80, y2023=140), EV)
    for cell, name in ((low, "lo"), (high, "hi")):
        assert cell.value is None and cell.name == name and cell.detail["years_used"] == []
        assert cell.reason == "insufficient_history:needs_3_meaningful_years"


def test_three_years_with_a_figure_are_a_range():
    low, high = yield_range("lo", "hi", flows(y2019=None, y2020=None, y2021=100, y2022=80, y2023=140), EV)
    assert (low.value, high.value) == (D("0.08"), D("0.14"))


def test_an_ev_that_is_not_positive_is_the_reason_of_the_range_and_not_the_history():
    low, high = yield_range("lo", "hi", flows(y2021=100, y2022=80, y2023=140),
                            calc("adjusted_ev@2023", lambda: D(-5)))
    for cell in (low, high):
        assert cell.value is None and cell.status == Status.NOT_MEANINGFUL
        assert cell.reason == "denominator<=0:adjusted_ev"


def test_an_ev_that_is_a_gap_is_the_reason_of_the_range_and_not_the_history():
    low, _ = yield_range("lo", "hi", flows(y2021=100, y2022=80, y2023=140),
                         missing("adjusted_ev@2023", "missing_input:price"))
    assert low.value is None and not str(low.reason).startswith("insufficient_history")
```

Crear `tests/test_yield_labels.py`, con el mundo de `test_analysis_fcf_yields.py`:

```python
"""Every yield key the engine writes has a label, so that no report command breaks on it."""

from decimal import Decimal

from test_analysis import company
from test_analysis_fcf_yields import ENTRY, run

from valor.report import NORMALISED_YIELDS, _yield_label, drawn_simple, note_yields, unknowns_tables

D = Decimal
PLAIN = "Rentabilidad FCF"


def test_every_yield_of_the_note_has_a_label_and_the_unknowns_table_builds():
    for out in (run(), run(company=company(own_cash={"2023": ENTRY}))):
        market = out["market"]
        for yields in (market["yields"], (market.get("own_cash") or {}).get("yields") or {}):
            for key, cell in note_yields(yields).items():
                assert _yield_label(key, cell).startswith(PLAIN), key
        assert "unknowns" in unknowns_tables(out, {"lines": []})


def test_the_labels_of_every_new_key_and_of_the_ends_of_its_range():
    assert _yield_label("fcf_normalised_yield_adjusted", None, 2023) == (
        "Rentabilidad FCF normalizado sobre VE ajustado (2023)")
    assert _yield_label("fcf_normalised_total_capex_yield_conservative",
                        {"detail": {"fiscal_year": 2022}}) == (
        "Rentabilidad FCF normalizado con todo el capex sobre VE conservador (2022)")
    assert _yield_label("fcf_normalised_yield_conservative_own_cash_range_low", None, 2023) == (
        "Rentabilidad FCF normalizado sobre VE conservador (2023): extremo bajo del rango")
    assert _yield_label("fcf_yield_adjusted_last5", None) == "Rentabilidad FCF sobre VE ajustado (5 años)"
    assert set(NORMALISED_YIELDS) <= set(run()["market"]["yields"])


def test_only_the_simple_yields_of_five_years_stand_in_for_a_cash_yield():
    yields = {"fcf_yield_adjusted_last5": {"value": None},  # the cash yield it stands in for has no figure
              "fcf_simple_yield_adjusted_last5": {"value": D(1)},
              "fcf_simple_yield_adjusted_year": {"value": D(1)},
              "fcf_simple_yield_adjusted_year_range_low": {"value": D(1)}}
    assert drawn_simple(yields) == {"fcf_simple_yield_adjusted_last5"}


def test_the_simple_yields_of_the_year_and_their_range_are_not_part_of_the_note_and_the_normalised_are():
    shown = note_yields(run()["market"]["yields"])
    assert not [k for k in shown
                if k.startswith("fcf_simple_yield_") and (k.endswith("_year") or "_range_" in k)]
    assert "fcf_normalised_yield_adjusted_range_low" in shown
```

Crear `tests/test_analysis_fcf_yields.py`. Mundo de diez años (2014 a 2023) del Task 8 más caja de operaciones 200, deuda de 100 (10 y 90), caja de 50, pasivo total de 300 y arrendamientos de 2 y 8. Con el precio de 10 y las 100 acciones de `test_analysis.company()`, la capitalización es 1 000. VE ajustado `1 000 + 100 - 50 = 1 050`; con arrendamientos `1 050 + 10 = 1 060`; conservador `1 000 + 300 - 50 = 1 250`. Las cifras del ejercicio `2018 + k` (con `k = 0` en 2014) son `108 + 10 k` y, antes de arrendamientos, `120 + 10 k`; el capex de mantenimiento y el total son 30, así que la cifra con todo el capex es la misma. Las del último ejercicio: 198 y 210. Las de 2019: 158 y 170. Las de 2017: 138. Las simples del último ejercicio: `200 - 30 - 12 = 158` y `200 - 30 = 170`, iguales en todos los años.

```python
"""The yields of the normalised FCF of the last year, their ranges and their own-cash twins."""

from datetime import date
from decimal import Decimal

from metric_support import facts_of
from test_analysis import company, quote

from valor.analysis import analyse
from valor.fx import FxBook

D = Decimal
YEARS = list(range(2014, 2024))
ENTRY = {"id": 4, "amount": "30", "printed": "30", "scale": "units", "pdf_sha256": "ab" * 32,
         "pdf_page": 3, "exceeds_liquid": False}

NORMALISED = ("fcf_normalised_yield_adjusted", "fcf_normalised_yield_adjusted_with_leases",
              "fcf_normalised_yield_conservative", "fcf_normalised_total_capex_yield_adjusted",
              "fcf_normalised_total_capex_yield_conservative")
RANGED = ("fcf_normalised_yield_adjusted", "fcf_normalised_yield_conservative",
          "fcf_normalised_total_capex_yield_adjusted", "fcf_normalised_total_capex_yield_conservative",
          "fcf_simple_yield_adjusted_year", "fcf_simple_yield_conservative_year")
SIMPLE = ("fcf_simple_yield_adjusted_year", "fcf_simple_yield_conservative_year")
NEW_KEYS = ({*NORMALISED, *SIMPLE}
            | {f"{k}_range_{side}" for k in RANGED for side in ("low", "high")})


def own(key):
    return key.replace("_year", "_own_cash_year") if key.endswith("_year") else f"{key}_own_cash"


NEW_OWN_KEYS = ({own(k) for k in (*NORMALISED, *SIMPLE) if "with_leases" not in k}
                | {f"{own(k)}_range_{side}" for k in RANGED for side in ("low", "high")})


def run(**kw):
    facts = facts_of({
        "revenue": [1000] * 10, "ppe_net": [360] * 10, "capex_ppe": [-30] * 10, "dep_ppe": [40] * 10,
        "net_profit": [100 + 10 * k for k in range(10)], "da_total": [50] * 10,
        "lease_principal_paid": [-12] * 10, "cfo": [200] * 10, "st_debt": [10] * 10, "lt_debt": [90] * 10,
        "cash": [50] * 10, "total_liabilities": [300] * 10, "lease_current": [2] * 10,
        "lease_noncurrent": [8] * 10,
        # a line of client funds in every year: ``analyse`` reads an own cash only for a year in which the
        # company has some (Plan 8, ``blocks.has_client_funds_in``), and no EV subtracts it
        "restricted_cash": [20] * 10}, years=YEARS)
    firm = kw.pop("company", None) or company()
    return analyse(firm, facts, quote(), FxBook({}), today=date(2024, 4, 5), **kw)


def near(cell, expected):
    assert cell["value"] is not None, cell
    assert abs(D(cell["value"]) - expected) < D("1e-12"), (cell["value"], expected)


def test_the_five_yields_are_the_last_year_over_each_ev_and_say_the_year():
    yields = run()["market"]["yields"]
    near(yields["fcf_normalised_yield_adjusted"], D(198) / D(1050))
    near(yields["fcf_normalised_yield_adjusted_with_leases"], D(210) / D(1060))
    near(yields["fcf_normalised_yield_conservative"], D(210) / D(1250))
    near(yields["fcf_normalised_total_capex_yield_adjusted"], D(198) / D(1050))
    near(yields["fcf_normalised_total_capex_yield_conservative"], D(210) / D(1250))
    for key in NORMALISED:
        assert yields[key]["detail"]["fiscal_year"] == 2023, key


def test_the_simple_yields_of_the_year_are_the_simple_flow_over_each_ev():
    yields = run()["market"]["yields"]
    near(yields["fcf_simple_yield_adjusted_year"], D(158) / D(1050))
    near(yields["fcf_simple_yield_conservative_year"], D(170) / D(1250))
    assert yields["fcf_simple_yield_adjusted_year"]["detail"]["fiscal_year"] == 2023


def test_the_range_runs_over_the_last_five_years_and_names_the_year_of_each_end():
    yields = run()["market"]["yields"]
    low = yields["fcf_normalised_yield_adjusted_range_low"]
    high = yields["fcf_normalised_yield_adjusted_range_high"]
    near(low, D(158) / D(1050))
    near(high, D(198) / D(1050))
    assert (low["detail"]["fiscal_year"], high["detail"]["fiscal_year"]) == (2019, 2023)
    assert low["detail"]["years_used"] == [2019, 2020, 2021, 2022, 2023]
    near(yields["fcf_normalised_yield_conservative_range_low"], D(170) / D(1250))
    near(yields["fcf_normalised_yield_conservative_range_high"], D(210) / D(1250))
    assert "window" not in low["detail"] and "J" not in low["mark"]


def test_the_yield_with_leases_has_no_range():
    yields = run()["market"]["yields"]
    assert not [k for k in yields if k.startswith("fcf_normalised_yield_adjusted_with_leases_range")]


def test_the_simple_yield_of_the_year_has_a_range():
    yields = run()["market"]["yields"]
    near(yields["fcf_simple_yield_adjusted_year_range_low"], D(158) / D(1050))
    near(yields["fcf_simple_yield_adjusted_year_range_high"], D(158) / D(1050))


def test_a_judged_window_widens_the_range_and_marks_it():
    yields = run(fcf_window=7, lynch="cyclical")["market"]["yields"]
    low = yields["fcf_normalised_yield_adjusted_range_low"]
    near(low, D(138) / D(1050))  # 2017 is the first of the last seven years
    assert low["detail"]["fiscal_year"] == 2017 and low["detail"].get("window") == 7
    assert "J" in low["mark"]
    near(yields["fcf_normalised_yield_adjusted"], D(198) / D(1050))  # the headline did not move


def test_the_old_cash_yields_keep_their_keys_and_the_new_ones_are_all_there():
    yields = run()["market"]["yields"]
    assert {"fcf_yield_adjusted_last5", "fcf_yield_adjusted_full", "fcf_yield_conservative_last5",
            "fcf_simple_yield_adjusted_last5"} <= set(yields)
    assert NEW_KEYS <= set(yields)


def test_the_own_cash_twins_use_the_own_cash_ev():
    out = run(company=company(own_cash={"2023": ENTRY}))
    yields = out["market"]["own_cash"]["yields"]
    near(yields["fcf_normalised_yield_adjusted_own_cash"], D(198) / D(1070))  # 1 000 + 100 - 30
    near(yields["fcf_normalised_yield_conservative_own_cash"], D(210) / D(1270))  # 1 000 + 300 - 30
    near(yields["fcf_normalised_yield_adjusted_own_cash_range_low"], D(158) / D(1070))
    near(yields["fcf_simple_yield_adjusted_own_cash_year"], D(158) / D(1070))
    assert NEW_OWN_KEYS <= set(yields)
    assert "fcf_normalised_yield_adjusted_with_leases_own_cash" not in yields
    assert not [k for k in out["market"]["yields"] if "own_cash" in k]
```

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_market_range.py tests/test_analysis_fcf_yields.py tests/test_yield_labels.py -q 2>&1 | tail -5
```
Esperado: `ImportError: cannot import name 'RANGE_MIN'`, `KeyError: 'fcf_normalised_yield_adjusted'` y `ImportError: cannot import name 'NORMALISED_YIELDS'`.

- [ ] **Step 3: La implementación**

En `src/valor/metrics/market.py`, añadir, justo después de `fcf_yield` y antes de `def per(`:

```python
RANGE_YEARS = 5  # the stored fiscal years the range of a yield looks at, unless a window was judged
RANGE_MIN = 3  # the years with a figure a range needs


def year_yield(name: str, flow: Val, year: int, ev: Val) -> Val:
    """The yield of the flow of fiscal year ``year`` over today's EV; the cell says which year it is."""
    out = fcf_yield(name, flow, ev)
    if out.value is None:
        return out
    return replace(out, detail={**out.detail, "fiscal_year": year, "years_used": [year]})


def yield_range(low: str, high: str, flows: Mapping[int, Val], ev: Val, *, size: int = RANGE_YEARS,
                judged: bool = False) -> tuple[Val, Val]:
    """The lowest and the highest yield of the last ``size`` stored fiscal years (each year's flow over
    today's EV), each naming its year. A range, not a mean: it shows how much one year can mislead. A
    year without a figure is left out; with fewer than ``RANGE_MIN`` there is no range, and when the EV
    is the reason (a gap, or not positive) the range says that one."""
    years = sorted(flows)[-size:]
    each = {y: fcf_yield(low, flows[y], ev) for y in years}
    kept = {y: v for y, v in each.items() if v.value is not None}
    if len(kept) < RANGE_MIN:
        ev_is_the_reason = ev.value is None or ev.value <= 0
        gap = each[years[-1]] if ev_is_the_reason else missing(
            low, f"{INSUFFICIENT_HISTORY}:needs_{RANGE_MIN}_meaningful_years")
        return (replace(gap, name=low, detail={"years_used": []}),
                replace(gap, name=high, detail={"years_used": []}))

    def end(name: str, year: int) -> Val:
        cell = kept[year]
        detail = {**cell.detail, "fiscal_year": year, "years_used": sorted(kept),
                  **({"window": size} if judged else {})}
        flags = cell.flags | {Flag.JUDGEMENT} if judged else cell.flags
        return replace(cell, name=name, flags=flags, detail=detail)

    lowest = min(kept, key=lambda y: kept[y].value)
    highest = max(kept, key=lambda y: kept[y].value)
    return end(low, lowest), end(high, highest)
```

En `src/valor/analysis.py`, antes de `def _own_cash_market(`:

```python
# The yields of the last fiscal year: (key, the flow of each year, the EV it is over, whether it has a range)
YEAR_YIELDS: tuple[tuple[str, Yearly, str, bool], ...] = (
    ("fcf_normalised_yield_adjusted", figures.fcf_normalised, "adjusted", True),
    ("fcf_normalised_yield_adjusted_with_leases", figures.fcf_normalised_before_leases,
     "with_leases", False),
    ("fcf_normalised_yield_conservative", figures.fcf_normalised_before_leases, "conservative", True),
    ("fcf_normalised_total_capex_yield_adjusted", figures.fcf_normalised_total_capex, "adjusted", True),
    ("fcf_normalised_total_capex_yield_conservative",
     figures.fcf_normalised_total_capex_before_leases, "conservative", True),
    ("fcf_simple_yield_adjusted_year", capex.fcf_simple_flow, "adjusted", True),
    ("fcf_simple_yield_conservative_year", capex.fcf_simple_before_leases, "conservative", True))


def _own_key(key: str) -> str:
    """``fcf_normalised_yield_adjusted`` -> ``..._own_cash``; ``fcf_simple_yield_adjusted_year`` ->
    ``fcf_simple_yield_adjusted_own_cash_year``."""
    if key.endswith("_year"):
        return f"{key.removesuffix('_year')}_own_cash_year"
    return f"{key}_own_cash"


def _year_yields(g: Grid, stored: list[int], last: int, evs: Mapping[str, Val], window: int | None,
                 *, own: bool = False) -> dict[str, Val]:
    """The yields of ``YEAR_YIELDS`` over the EVs in ``evs`` (the ones a second basis lacks are skipped), and
    the ranges of those that have one, over the last five stored years or the ``window`` judged."""
    size, out = window or mk.RANGE_YEARS, {}
    for base, flow, which, ranged in YEAR_YIELDS:
        if which not in evs:
            continue
        key = _own_key(base) if own else base
        flows = {y: flow(g, y) for y in stored}
        out[key] = mk.year_yield(key, flows[last], last, evs[which])
        if ranged:
            out[f"{key}_range_low"], out[f"{key}_range_high"] = mk.yield_range(
                f"{key}_range_low", f"{key}_range_high", flows, evs[which], size=size,
                judged=window is not None)
    return out
```

`Yearly` ya está definido al principio de `analysis.py`. `Mapping` ya está importado. En `market.py`, el `import` de `valor.model` pasa a `from valor.model import INSUFFICIENT_HISTORY, Flag, Status`.

En `_own_cash_market`, añadir a la firma los parámetros `stored: list[int], window: int | None` (tras `simple`) y, justo antes de `return {"fiscal_year": last, "entry": dict(entry), "cash": _d(blocks.own_cash(own, last)),`, la línea

```python
    yields |= _year_yields(g, stored, last, {"adjusted": adjusted, "conservative": conservative}, window,
                           own=True)
```

En `analyse`, sustituir `    own_market = _own_cash_market(g, last, m, own, norm, simple)` por

```python
    yields |= _year_yields(g, stored, last, evs, fcf_window)
    own_market = _own_cash_market(g, last, m, own, norm, simple, stored, fcf_window)
```

En `src/valor/report.py`:

1. Justo antes de `def _yield_label(`, las constantes (la Task 11 las usa tal cual):

```python
NORMALISED_YIELDS = ("fcf_normalised_yield_adjusted", "fcf_normalised_yield_adjusted_with_leases",
                     "fcf_normalised_yield_conservative", "fcf_normalised_total_capex_yield_adjusted",
                     "fcf_normalised_total_capex_yield_conservative")
NORMALISED_YIELD_ES = {
    "fcf_normalised_yield_adjusted": "Rentabilidad FCF normalizado sobre VE ajustado",
    "fcf_normalised_yield_adjusted_with_leases":
        "Rentabilidad FCF normalizado sobre VE ajustado con arrendamientos",
    "fcf_normalised_yield_conservative": "Rentabilidad FCF normalizado sobre VE conservador",
    "fcf_normalised_total_capex_yield_adjusted":
        "Rentabilidad FCF normalizado con todo el capex sobre VE ajustado",
    "fcf_normalised_total_capex_yield_conservative":
        "Rentabilidad FCF normalizado con todo el capex sobre VE conservador"}
RANGE_SIDES = {"_range_low": "extremo bajo del rango", "_range_high": "extremo alto del rango"}
```

2. `_yield_label`: la firma pasa a `def _yield_label(key: str, cell: dict[str, Any] | None, last: int | str | None = None) -> str:` y, justo después de su docstring y antes de la línea `    simple = key.startswith("fcf_simple_yield_")`, se añade:

```python
    for suffix, side in RANGE_SIDES.items():
        if key.endswith(suffix):
            return f"{_yield_label(key.removesuffix(suffix), None, last)}: {side}"
    if key.startswith("fcf_normalised_"):
        year = ((cell or {}).get("detail") or {}).get("fiscal_year") or last or "último ejercicio"
        return f"{NORMALISED_YIELD_ES[key.removesuffix('_own_cash')]} ({year})"
```
El resto del cuerpo (las etiquetas «Rentabilidad FCF sobre VE …» de las claves viejas) no se toca aquí.

3. `drawn_simple`: añadir una línea nueva, sin tocar las que hay, entre `            if key.startswith("fcf_simple_yield_") and has_value(cell)` y `            and not has_value(yields.get(`:

```python
            and key.endswith("_last5")
```

Ajustar las pruebas viejas:

- `tests/test_analysis.py::test_the_top_level_shape_and_the_company_fields_are_exact` (línea ~439): el conjunto exacto de `market.yields` pasa a `{...lo que ya tiene...} | NEW_KEYS`, con `from test_analysis_fcf_yields import NEW_KEYS` al principio del fichero.
- `tests/test_analysis_own_cash.py::test_the_market_block_on_own_cash_is_the_last_year_and_has_its_four_yields` (línea ~87 tras el Plan 8): `assert set(block["yields"]) == YIELDS` pasa a `== YIELDS | NEW_OWN_KEYS`, con `from test_analysis_fcf_yields import NEW_OWN_KEYS`. Esa prueba usa el `run` propio del fichero (con una línea de fondos de clientes en todos los años), que no se toca.
- `tests/test_analysis_own_cash.py` (constante `APPLE_DIGEST`, línea ~21): `APPLE_DIGEST` cambia, porque la salida de Apple gana claves. El implementador **no copia el valor que imprime la aserción sin mirar**. Antes de fijarlo, guarda la salida de Apple antes y después (`json.dumps(out, default=str, sort_keys=True)` a dos ficheros en el directorio temporal) y comprueba con `diff` que lo único que cambia son las claves de la tabla de esta tarea y las de las Tasks 8 y 10, ninguna cifra de una clave que se queda. Después fija el valor nuevo y lo nombra en el informe.

- [ ] **Step 4: Filas de mutación**

```toml
[[mutation]]
task = "p9-9"
file = "src/valor/metrics/market.py"
old = '''    lowest = min(kept, key=lambda y: kept[y].value)'''
new = '''    lowest = max(kept, key=lambda y: kept[y].value)'''
tests = ["tests/test_market_range.py", "tests/test_analysis_fcf_yields.py"]
note = "the low end of the range is the highest yield"

[[mutation]]
task = "p9-9"
file = "src/valor/metrics/market.py"
old = '''RANGE_MIN = 3'''
new = '''RANGE_MIN = 2'''
tests = ["tests/test_market_range.py"]
note = "two years are enough for a range"

[[mutation]]
task = "p9-9"
file = "src/valor/metrics/market.py"
old = '''        ev_is_the_reason = ev.value is None or ev.value <= 0'''
new = '''        ev_is_the_reason = False'''
tests = ["tests/test_market_range.py"]
note = "an EV that is not usable is reported as a lack of history"

[[mutation]]
task = "p9-9"
file = "src/valor/analysis.py"
old = '''    size, out = window or mk.RANGE_YEARS, {}'''
new = '''    size, out = mk.RANGE_YEARS, {}'''
tests = ["tests/test_analysis_fcf_yields.py"]
note = "a judged window does not widen the range"

[[mutation]]
task = "p9-9"
file = "src/valor/analysis.py"
old = '''        out[key] = mk.year_yield(key, flows[last], last, evs[which])'''
new = '''        out[key] = mk.year_yield(key, flows[stored[-2]], stored[-2], evs[which])'''
tests = ["tests/test_analysis_fcf_yields.py"]
note = "the yield of the year is the one of the year before"

[[mutation]]
task = "p9-9"
file = "src/valor/report.py"
old = '''            and key.endswith("_last5")'''
new = '''            and True'''
tests = ["tests/test_yield_labels.py"]
note = "a simple yield of the year is drawn as a stand-in of the cash yield"

[[mutation]]
task = "p9-9"
file = "src/valor/report.py"
old = '''        return f"{NORMALISED_YIELD_ES[key.removesuffix('_own_cash')]} ({year})"'''
new = '''        return f"{NORMALISED_YIELD_ES[key.removesuffix('_own_cash')]}"'''
tests = ["tests/test_yield_labels.py"]
note = "the label of a normalised yield does not say its year"

[[mutation]]
task = "p9-9"
file = "src/valor/analysis.py"
old = '''                judged=window is not None)'''
new = '''                judged=False)'''
tests = ["tests/test_analysis_fcf_yields.py"]
note = "a judged range is not marked"

[[mutation]]
task = "p9-9"
file = "src/valor/analysis.py"
old = '''    own_market = _own_cash_market(g, last, m, own, norm, simple, stored, fcf_window)'''
new = '''    own_market = _own_cash_market(g, last, m, (company.detail or {}).get("own_cash") or {}, norm, simple,
                                  stored, fcf_window)'''
tests = ["tests/test_analysis_own_cash.py"]
note = "the own-cash market block is built from the unfiltered records"
```

La última fila sustituye a la `p8-final` con la misma nota: su `old` termina en `norm, simple)` y esta tarea le añade `stored, fcf_window`, así que la fila vieja queda `BROKEN` por diseño (tabla del pre-flight). La nueva prueba lo mismo que la vieja: `test_a_record_counts_only_for_the_years_in_which_the_company_has_client_funds` mira que, con fondos de clientes solo en 2022 y un registro de 2023, el bloque de caja propia no exista, y con la mutación (los registros sin filtrar) existe.

- [ ] **Step 5: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-9
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(market): the yield of the normalised FCF of the last year and its range" -m "$TRAILERS"
```

## Task 10: El contraste entre el FCF de caja y el FCF normalizado

**Files:**
- Create: `src/valor/metrics/contrast.py`, `tests/test_fcf_contrast.py`
- Modify: `src/valor/analysis.py`, `src/valor/reasons.py` (el nombre en español de la cifra del cociente, en `DERIVED_NAMES_ES`), `tests/test_analysis.py` (el conjunto exacto de claves de nivel superior), `tests/test_analysis_own_cash.py` (el resumen de Apple)
- Modify: `tools/mutations.toml` (filas `p9-10`)
- Pasa por `tests/test_reasons.py`, que no se edita: su `test_every_figure_name_the_engine_writes_has_a_spanish_name` lee con `ast` toda llamada `calc(...)` del motor y exige un nombre español por cada nombre literal.

**Interfaces:**
- Consumes: `capex.fcf`, `capex.fcf_simple_flow`, `figures.fcf_normalised`, `figures.fcf_normalised_total_capex`.
- Produces: `contrast.fcf_contrast(stored: Sequence[int], pairs: Sequence[tuple[str, Mapping[int, Val], Mapping[int, Val]]]) -> dict | None`, con las constantes `PAIR_MIN = 3`, `LAST3_MIN = 2`, `RATIO_LOW = Decimal("0.80")`, `RATIO_HIGH = Decimal("1.25")`.
- Produces, en `analyse`, el bloque de nivel superior `fcf_contrast`: `None`, o un diccionario con `pair` (`"cash_vs_normalised"` o `"simple_vs_total_capex"`), `last5`, `last3` (o `None`), `apart` y `shown`. Cada ventana lleva `years`, `cash`, `normalised` y `ratio` (celdas con las marcas y los motivos de cualquier otra) y `apart`.

**Decisiones de la tarea:**
- El módulo es de funciones puras sobre series de `Val`, como `windows.py`. `analysis.py` solo lo llama.
- El cociente es `caja / normalizado`. Con una suma normalizada que no es positiva el cociente no es significativo (`div` da `denominator<=0:fcf_normalised`, que el registro ya traduce) y la ventana cuenta como separada.
- Una ventana está separada con un cociente menor que 0,80 o mayor que 1,25. Los extremos exactos no lo están.
- `last3` es `None` con menos de dos ejercicios que tengan las dos cifras. `last5` siempre existe si hay contraste, porque el par se elige por tener al menos tres.
- `shown` es `last3` solo cuando únicamente esa ventana está separada. En cualquier otro caso es `last5`.

- [ ] **Step 1: Las pruebas que fallan**

Crear `tests/test_fcf_contrast.py`:

```python
"""The contrast of the cash FCF and the normalised FCF: sums over the years both have, in two windows."""

from datetime import date
from decimal import Decimal

from metric_support import facts_of
from test_analysis import company, quote

from valor.analysis import analyse
from valor.calc import calc, missing
from valor.fx import FxBook
from valor.metrics.contrast import LAST3_MIN, PAIR_MIN, RATIO_HIGH, RATIO_LOW, fcf_contrast

D = Decimal
STORED = [2019, 2020, 2021, 2022, 2023]


def series(name, values):
    return {y: (calc(f"{name}@{y}", lambda v=v: D(v)) if v is not None
                else missing(f"{name}@{y}", "missing_input:net_profit"))
            for y, v in zip(STORED, values, strict=True)}


def contrast(cash, normalised, name="cash_vs_normalised"):
    return fcf_contrast(STORED, [(name, series("c", cash), series("n", normalised))])


def test_the_constants_are_the_ones_of_the_spec():
    assert (PAIR_MIN, LAST3_MIN, RATIO_LOW, RATIO_HIGH) == (3, 2, D("0.80"), D("1.25"))


def test_two_figures_that_agree_are_not_apart_in_either_window():
    out = contrast([100] * 5, [100] * 5)
    assert out["pair"] == "cash_vs_normalised"
    assert out["last5"]["years"] == STORED and out["last3"]["years"] == [2021, 2022, 2023]
    assert D(out["last5"]["cash"]["value"]) == 500 and D(out["last5"]["normalised"]["value"]) == 500
    assert D(out["last5"]["ratio"]["value"]) == 1
    assert (out["last5"]["apart"], out["last3"]["apart"], out["apart"], out["shown"]) == (
        False, False, False, "last5")


def test_a_break_in_the_last_three_years_is_apart_only_in_the_short_window_and_that_one_is_shown():
    out = contrast([130, 120, 100, 70, 60], [100] * 5)  # 480 / 500 = 0,96 and 230 / 300 = 0,7667
    assert D(out["last5"]["ratio"]["value"]) == D("0.96") and out["last5"]["apart"] is False
    assert abs(D(out["last3"]["ratio"]["value"]) - D(230) / D(300)) < D("1e-12")
    assert (out["last3"]["apart"], out["apart"], out["shown"]) == (True, True, "last3")


def test_a_pair_that_is_apart_in_both_windows_shows_the_long_one():
    out = contrast([133] * 5, [100] * 5)
    assert (out["last5"]["apart"], out["last3"]["apart"], out["shown"]) == (True, True, "last5")


def test_the_limits_of_the_band_are_not_apart_and_what_is_beyond_them_is():
    assert contrast([80] * 5, [100] * 5)["apart"] is False  # 0,80 exactly
    assert contrast([125] * 5, [100] * 5)["apart"] is False  # 1,25 exactly
    assert contrast([79] * 5, [100] * 5)["apart"] is True
    assert contrast([126] * 5, [100] * 5)["apart"] is True


def test_a_normalised_sum_that_is_not_positive_is_not_meaningful_and_counts_as_apart():
    out = contrast([100] * 5, [-10] * 5)
    assert out["last5"]["ratio"]["value"] is None
    assert out["last5"]["ratio"]["status"] == "not_meaningful"
    assert out["last5"]["ratio"]["reason"] == "denominator<=0:fcf_normalised"
    assert out["last5"]["apart"] is True and out["apart"] is True


def test_the_sums_are_over_exactly_the_years_in_which_both_figures_have_a_value():
    out = contrast([100, None, 100, 100, 100], [100, 100, None, 100, 100])
    assert out["last5"]["years"] == [2019, 2022, 2023]  # 2020 and 2021 lack one of the two
    assert D(out["last5"]["cash"]["value"]) == 300 and D(out["last5"]["normalised"]["value"]) == 300


def test_the_short_window_needs_two_years_and_is_null_with_fewer():
    out = contrast([100, 100, 100, None, None], [100] * 5)
    assert out["last5"]["years"] == [2019, 2020, 2021]
    assert out["last3"] is None and out["apart"] is False and out["shown"] == "last5"
    assert contrast([100, 100, 100, 100, None], [100] * 5)["last3"]["years"] == [2021, 2022]


def test_a_pair_with_fewer_than_three_years_falls_to_the_next_and_none_gives_no_contrast():
    pairs = [("cash_vs_normalised", series("c", [100, 100, None, None, None]), series("n", [100] * 5)),
             ("simple_vs_total_capex", series("s", [100] * 5), series("t", [200] * 5))]
    out = fcf_contrast(STORED, pairs)
    assert out["pair"] == "simple_vs_total_capex" and D(out["last5"]["ratio"]["value"]) == D("0.5")
    assert fcf_contrast(STORED, pairs[:1]) is None


YEARS = list(range(2014, 2024))


def run(*, drop=()):
    lines = {"revenue": [1000] * 10, "ppe_net": [360] * 10, "capex_ppe": [-30] * 10, "dep_ppe": [40] * 10,
             "net_profit": [100 + 10 * k for k in range(10)], "da_total": [50] * 10,
             "lease_principal_paid": [-12] * 10, "cfo": [200] * 10}
    facts = facts_of({k: v for k, v in lines.items() if k not in drop}, years=YEARS)
    return analyse(company(), facts, quote(), FxBook({}), today=date(2024, 4, 5))


def test_on_a_world_written_by_hand_the_block_is_the_sums_of_the_last_five_and_three_years():
    block = run()["fcf_contrast"]  # cash 200 - 30 - 12 = 158 a year; normalised 158, 168, 178, 188, 198
    assert block["pair"] == "cash_vs_normalised"
    assert block["last5"]["years"] == [2019, 2020, 2021, 2022, 2023]
    assert D(block["last5"]["cash"]["value"]) == 790 and D(block["last5"]["normalised"]["value"]) == 890
    assert abs(D(block["last5"]["ratio"]["value"]) - D(790) / D(890)) < D("1e-12")
    assert D(block["last3"]["cash"]["value"]) == 474 and D(block["last3"]["normalised"]["value"]) == 564
    assert (block["apart"], block["shown"]) == (False, "last5")


def test_without_a_maintenance_capex_the_pair_is_the_simple_flow_and_the_figure_with_the_whole_capex():
    block = run(drop=("ppe_net",))["fcf_contrast"]  # no maintenance capex: the cash FCF has no figure
    assert block["pair"] == "simple_vs_total_capex"
    assert D(block["last5"]["cash"]["value"]) == 790  # 200 - 30 - 12 a year
    assert D(block["last5"]["normalised"]["value"]) == 890  # the whole capex is 30 as well
```

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_fcf_contrast.py -q 2>&1 | tail -5
```
Esperado: `ModuleNotFoundError: No module named 'valor.metrics.contrast'`.

- [ ] **Step 3: La implementación**

Crear `src/valor/metrics/contrast.py`:

```python
"""The contrast between the cash FCF and the normalised FCF over several years.

In one year the working capital alone separates the two figures, so they are compared as sums over
exactly the years in which both have a value, and over two windows, because five years can hide a recent
break. Pure: it reads series of ``Val`` and gives the block ``fcf_contrast`` of the analysis."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any

from valor.calc import Val, calc, div

PAIR_MIN = 3  # years of the last five with both figures that a pair needs to be compared
LAST3_MIN = 2  # years of the last three with both figures that the short window needs
RATIO_LOW = Decimal("0.80")
RATIO_HIGH = Decimal("1.25")


def _has(val: Val | None) -> bool:
    return val is not None and val.value is not None


def _years(stored: Sequence[int], cash: Mapping[int, Val], normalised: Mapping[int, Val],
           size: int) -> list[int]:
    return [y for y in stored[-size:] if _has(cash.get(y)) and _has(normalised.get(y))]


def _window(label: str, years: list[int], cash: Mapping[int, Val],
            normalised: Mapping[int, Val]) -> dict[str, Any]:
    def summed(series: Mapping[int, Val], name: str) -> Val:
        return calc(f"{name}_{label}", lambda *values: sum(values, Decimal(0)), *(series[y] for y in years))

    cash_sum = summed(cash, "fcf_contrast_cash")
    normalised_sum = summed(normalised, "fcf_contrast_normalised")
    ratio = calc("fcf_contrast_ratio", lambda c, n: div(c, n, "fcf_normalised"),
                 cash_sum, normalised_sum)
    apart = ratio.value is None or not RATIO_LOW <= ratio.value <= RATIO_HIGH
    return {"years": years, "cash": cash_sum.as_dict(), "normalised": normalised_sum.as_dict(),
            "ratio": ratio.as_dict(), "apart": apart}


def fcf_contrast(stored: Sequence[int],
                 pairs: Sequence[tuple[str, Mapping[int, Val], Mapping[int, Val]]]) -> dict[str, Any] | None:
    """The first pair (name, cash figure by year, normalised figure by year) that has both in at least
    ``PAIR_MIN`` of the last five stored years, compared over the last five and the last three. ``None``
    when no pair has them. ``shown`` is the window the reports print: the short one only when it alone is
    apart."""
    for name, cash, normalised in pairs:
        if len(_years(stored, cash, normalised, 5)) >= PAIR_MIN:
            break
    else:
        return None
    last5 = _window("last5", _years(stored, cash, normalised, 5), cash, normalised)
    short = _years(stored, cash, normalised, 3)
    last3 = _window("last3", short, cash, normalised) if len(short) >= LAST3_MIN else None
    only_short = last3 is not None and last3["apart"] and not last5["apart"]
    return {"pair": name, "last5": last5, "last3": last3,
            "apart": last5["apart"] or bool(last3 and last3["apart"]),
            "shown": "last3" if only_short else "last5"}
```

En `src/valor/analysis.py`: importar `from valor.metrics import contrast` (en el orden de `ruff`, junto a los demás `from valor.metrics import …`) y, en `analyse`, tras el diccionario `norm`, no antes de que `per_year` exista, calcular

```python
    cash_contrast = contrast.fcf_contrast(stored, [
        ("cash_vs_normalised", per_year(capex.fcf), per_year(figures.fcf_normalised)),
        ("simple_vs_total_capex", per_year(capex.fcf_simple_flow),
         per_year(figures.fcf_normalised_total_capex))])
```
y en el diccionario de salida, justo tras la línea `"judgement": ({"window": fcf_window, "lynch": lynch} if fcf_window else None)},`, añadir `"fcf_contrast": cash_contrast,`.

En `src/valor/reasons.py`, en `DERIVED_NAMES_ES`, antes de `    "own_cash": "Caja propia",`, añadir `    "fcf_contrast_ratio": "Cociente del FCF de caja y el normalizado",`. El nombre de la celda del cociente es **literal** (`"fcf_contrast_ratio"`, no `f"fcf_contrast_ratio_{label}"`): la prueba de cierre de `tests/test_reasons.py` solo ve la cabeza literal de un nombre y una cabeza construida con la ventana (`fcf_contrast_ratio_`) no tendría nombre español. Los nombres de las dos sumas (`f"{name}_{label}"`) empiezan por una variable y la prueba no los lee. Y en `tests/test_fcf_contrast.py`, la importación `from valor.reasons import name_es` junto a las demás del principio y una prueba más al final:

```python
def test_the_ratio_has_a_spanish_name():
    assert name_es("fcf_contrast_ratio") == "Cociente del FCF de caja y el normalizado"
```

Ajustar las pruebas viejas: `tests/test_analysis.py::test_the_top_level_shape_and_the_company_fields_are_exact` (línea ~427) añade `"fcf_contrast"` al conjunto exacto de claves de nivel superior; `tests/test_analysis_own_cash.py::APPLE_DIGEST` se vuelve a fijar con el procedimiento de la Task 9 (comparar antes y después; solo cambia la clave nueva).

- [ ] **Step 4: Filas de mutación**

```toml
[[mutation]]
task = "p9-10"
file = "src/valor/metrics/contrast.py"
old = '''RATIO_LOW = Decimal("0.80")'''
new = '''RATIO_LOW = Decimal("0.70")'''
tests = ["tests/test_fcf_contrast.py"]
note = "the low limit of the band is 0,70"

[[mutation]]
task = "p9-10"
file = "src/valor/metrics/contrast.py"
old = '''PAIR_MIN = 3'''
new = '''PAIR_MIN = 2'''
tests = ["tests/test_fcf_contrast.py"]
note = "a pair with two years is compared"

[[mutation]]
task = "p9-10"
file = "src/valor/metrics/contrast.py"
old = '''    apart = ratio.value is None or not RATIO_LOW <= ratio.value <= RATIO_HIGH'''
new = '''    apart = ratio.value is None or not RATIO_LOW <= ratio.value < RATIO_HIGH'''
tests = ["tests/test_fcf_contrast.py"]
note = "1,25 exactly is apart"

[[mutation]]
task = "p9-10"
file = "src/valor/metrics/contrast.py"
old = '''    only_short = last3 is not None and last3["apart"] and not last5["apart"]'''
new = '''    only_short = False'''
tests = ["tests/test_fcf_contrast.py"]
note = "the short window is never the one shown"

[[mutation]]
task = "p9-10"
file = "src/valor/analysis.py"
old = '''        ("cash_vs_normalised", per_year(capex.fcf), per_year(figures.fcf_normalised)),'''
new = '''        ("cash_vs_normalised", per_year(capex.fcf), per_year(figures.fcf_normalised_before_leases)),'''
tests = ["tests/test_fcf_contrast.py"]
note = "the contrast compares the cash figure with the figure before leases"
```

- [ ] **Step 5: Suite, `ruff`, mutaciones y commit**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_fcf_contrast.py tests/test_reasons.py tests/test_analysis.py tests/test_analysis_own_cash.py -q 2>&1 | tail -5
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-10
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(contrast): the cash FCF against the normalised FCF over five and three years" -m "$TRAILERS"
```

## Task 11: Las tablas de caja y de mercado, con los nombres nuevos

**Files:**
- Modify: `src/valor/report.py`, `src/valor/reasons.py`
- Modify: `tests/test_report.py`, `tests/test_basis_labels.py`, `tests/test_report_rows.py`, `tests/test_reasons.py`, `tests/test_unknowns.py` (solo las etiquetas de la tabla de caja, la de mercado y la de incógnitas, que este plan cambia a propósito)
- Create: `tests/test_report_fcf.py`, `tests/test_fcf_labels.py`
- Modify: `tools/mutations.toml` (filas `p9-11`, que solo se añaden)

**Interfaces:**
- Consumes: las series `cash`, la clave `fcf_contrast` y las claves de `market.yields` de las Tasks 8 a 10, y la nota `possible_untagged_adjustment` de la Task 7 (esta tarea añade `reasons.judgement_sentence`).
- Produces, en `valor.report`:
  - `NORMALISED_YIELDS`, `NORMALISED_YIELD_ES`, `RANGE_SIDES` y `_yield_label(key, cell, last=None)` ya existen (Task 9). Esta tarea solo cambia en `_yield_label` el texto de las claves viejas: «FCF de caja».
  - `range_label(low)` y `range_text(low, high, notes)`.
  - `CONTRAST_NAMES`, `CONTRAST_LINE` y `contrast_line(analysis) -> list[str]`.
- Produces, en `valor.reasons`: `POSSIBLE_SENTENCE` y `judgement_sentence(code: str, year: int | None = None) -> str | None` (la frase completa de la nota `possible_untagged_adjustment:<concepto>`, o `None` para cualquier otro código) y `DERIVED_NAMES_ES` con `fcf` («FCF de caja»), `fcf_before_leases` («FCF de caja antes de arrendamientos») y `fcf_minus_sbc` («FCF de caja menos SBC»).
- Produce, en la tabla `metrics_cash`: cuatro filas nuevas al principio y las viejas con su etiqueta nueva; debajo, la línea del contraste. En la tabla `market`: las cinco rentabilidades nuevas con el ejercicio en la etiqueta, el rango bajo la ajustada y la conservadora de cada flujo, y después las de caja de hoy, todas.

**Decisiones de la tarea:**
- **Los dos guardias del Plan 8, leídos contra cada etiqueta y pie nuevos de la tabla de caja, la de mercado y la de incógnitas.** Todas las etiquetas nuevas de la tabla de mercado (las cinco rentabilidades normalizadas con su ejercicio, «Rango en N ejercicios» y sus extremos) dependen de la caja y llevan `+ whole` o `+ OWN_CASH_ONLY`, así que ninguna entra en `NO_BASIS`; la tabla de solidez no cambia. Las filas nuevas de la tabla de caja (`FCF normalizado …`) no están en el guardia de la base, pero sí en el de celdas: sus etiquetas, la línea del contraste y la frase de `possible_untagged_adjustment` son texto fijo sin guion bajo ni `@año`, y el concepto que nombra la frase es el nombre corto (`GainOnSaleOfBusiness`), sin prefijo de taxonomía.
- Las filas nuevas de la tabla de mercado solo se pintan si la clave está en `market.yields`. Un análisis anterior a este plan (o un resumen escrito a mano en una prueba) no gana filas.
- Las rentabilidades simples del último ejercicio (`fcf_simple_yield_*_year`) y los extremos de su rango no se pintan en la tabla de mercado ni entran en `note_yields`: solo tienen sitio en la primera página (Task 13). `drawn_simple` ya mira solo las claves terminadas en `_last5` (Task 9), que son las que sustituyen a la rentabilidad de caja de hoy. Es una decisión abierta: ver «Dudas para el controlador».
- La nota de juicio `possible_untagged_adjustment` (registrada en la Task 7 con su frase genérica) se explica en la tabla de incógnitas con `reasons.judgement_sentence(code)` (la define esta tarea, junto a `explain`) sin año: la tabla ya tiene la columna de años, y así las celdas de varios años se agrupan en una fila.
- Los años se escriben como los escribe `reasons.year_ranges` (`2019-2023`).
- El porcentaje de la línea del contraste va sin decimales y no se escribe si el cociente no es significativo.

- [ ] **Step 1: Las pruebas que fallan**

Crear `tests/test_report_fcf.py`. Mundo de la Task 9 multiplicado por un millón (para que las cifras se lean en millones) y con 100 millones de acciones, así que la capitalización es 1 000 M, el VE ajustado 1 050 M y el conservador 1 250 M. La cifra normalizada de 2023 es 198,0; la de caja, 158,0 (`200 - 30 - 12`). La rentabilidad ajustada: `198 / 1 050 = 18,857 %`, que se escribe `18,9 %`. Su rango: 2019 (`158 / 1 050 = 15,05 %`) a 2023. La conservadora: `210 / 1 250 = 16,8 %`; su extremo bajo, `170 / 1 250 = 13,6 %`. En la ventana de cinco años el FCF de caja suma 790 M y el normalizado 890 M: `790 / 890 = 88,8 %`, que se escribe `89 %`.

```python
"""The cash and market tables with the normalised FCF: labels, rows, ranges and the contrast line."""

import re
from datetime import date
from decimal import Decimal

from metric_support import facts_of
from test_analysis import company, quote

from valor.analysis import analyse
from valor.fx import FxBook
from valor.reasons import judgement_sentence
from valor.report import (
    CONTRAST_LINE,
    _yield_label,
    contrast_line,
    market_table,
    metrics_tables,
    unknowns_tables,
)

D = Decimal
M = 1_000_000
YEARS = list(range(2014, 2024))


def run(**kw):
    lines = {"revenue": [1000] * 10, "ppe_net": [360] * 10, "capex_ppe": [-30] * 10, "dep_ppe": [40] * 10,
             "net_profit": [100 + 10 * k for k in range(10)], "da_total": [50] * 10,
             "lease_principal_paid": [-12] * 10, "cfo": [200] * 10, "st_debt": [10] * 10,
             "lt_debt": [90] * 10,
             "cash": [50] * 10, "total_liabilities": [300] * 10, "lease_current": [2] * 10,
             "lease_noncurrent": [8] * 10}
    facts = facts_of({k: [v * M for v in vs] for k, vs in lines.items()}, years=YEARS)
    firm = company(cover_count={"status": "ok", "shares": "100000000", "as_of": "2023-12-15"})
    return analyse(firm, facts, quote(), FxBook({}), today=date(2024, 4, 5), **kw)


def rows(table):
    return [line for line in table.splitlines() if line.startswith("| ")]


def labels(table):
    return [line.split("|")[1].strip() for line in rows(table)[1:]]  # the first row is the header


def last_cell(table, label):
    line = next(x for x in rows(table) if x.startswith(f"| {label} |"))
    return line.split("|")[-2].strip()


def test_the_cash_table_opens_with_the_four_normalised_rows_and_the_cash_family_is_renamed():
    table = metrics_tables(run())["metrics_cash"]
    assert labels(table)[:4] == [
        "FCF normalizado", "FCF normalizado antes de arrendamientos", "FCF normalizado con todo el capex",
        "FCF normalizado con todo el capex, antes de arrendamientos"]
    assert {"FCF de caja", "FCF de caja antes de arrendamientos", "FCF de caja menos SBC", "FCF simple",
            "FCF simple antes de arrendamientos"} <= set(labels(table))
    assert "FCF" not in labels(table)
    assert last_cell(table, "FCF normalizado").startswith("198,0")
    assert last_cell(table, "FCF de caja").startswith("158,0")


def test_under_the_cash_table_the_contrast_is_one_line_with_the_sums_and_the_ratio():
    table = metrics_tables(run())["metrics_cash"]
    assert "- En 2019-2023 el FCF de caja suma 790,0 M USD y el FCF normalizado 890,0 M USD (89 %)." in table


def block(pair, shown, ratio, years=(2021, 2022, 2023)):
    window = {"years": list(years), "cash": {"value": D(100 * M)}, "normalised": {"value": D(125 * M)},
              "ratio": {"value": ratio}, "apart": True}
    return {"fcf_contrast": {"pair": pair, "last5": window, "last3": window, "apart": True, "shown": shown},
            "currency": "EUR"}


def test_the_second_pair_names_its_two_figures_and_the_line_has_no_percentage_when_it_means_nothing():
    text = contrast_line(block("simple_vs_total_capex", "last3", None))[0]
    assert text == ("En 2021-2023 el FCF simple suma 100,0 M EUR y el FCF normalizado con todo el capex "
                    "125,0 M EUR.")
    assert "%" not in text
    assert contrast_line({"currency": "EUR", "fcf_contrast": None}) == []
    assert "{ratio}" in CONTRAST_LINE


def test_the_window_shown_is_the_one_the_block_says():
    data = block("cash_vs_normalised", "last3", D("0.8"), years=(2022, 2023))
    data["fcf_contrast"]["last5"] = {**data["fcf_contrast"]["last5"], "years": [2019, 2020, 2021, 2022, 2023]}
    assert contrast_line(data)[0].startswith("En 2022-2023 el FCF de caja suma")


def test_the_market_table_draws_the_five_new_yields_first_with_the_year_and_the_range_under_four():
    table = market_table(run())
    names = labels(table)
    first = names.index("Rentabilidad FCF normalizado sobre VE ajustado (2023)")
    assert names[first + 1].startswith("Rango en 5 ejercicios")
    assert names.index("Rentabilidad FCF de caja sobre VE ajustado (5 años)") > first
    assert "Rentabilidad FCF normalizado sobre VE ajustado con arrendamientos (2023)" in names
    with_leases = names.index("Rentabilidad FCF normalizado sobre VE ajustado con arrendamientos (2023)")
    assert not names[with_leases + 1].startswith("Rango")  # that one has no range
    assert last_cell(table, "Rentabilidad FCF normalizado sobre VE ajustado (2023)").startswith("18,9 %")
    assert last_cell(table, "Rentabilidad FCF normalizado sobre VE conservador (2023)").startswith("16,8 %")


def test_the_range_row_has_both_ends_with_their_years():
    table = market_table(run())
    line = next(x for x in rows(table) if x.startswith("| Rango en 5 ejercicios |"))
    assert re.search(r"15,0 %.* \(2019\) – 18,9 %.* \(2023\)", line), line


def test_the_old_cash_yields_keep_their_rows_with_the_new_label():
    names = labels(market_table(run()))
    for label in ("Rentabilidad FCF de caja sobre VE ajustado (5 años)",
                  "Rentabilidad FCF de caja sobre VE ajustado con arrendamientos (5 años)",
                  "Rentabilidad FCF de caja sobre VE conservador (5 años)"):
        assert label in names


def test_the_label_of_a_cash_yield_of_today_says_it_is_of_cash():
    assert _yield_label("fcf_yield_adjusted_last5", None) == (
        "Rentabilidad FCF de caja sobre VE ajustado (5 años)")
    assert _yield_label("fcf_yield_conservative_own_cash_last5", None) == (
        "Rentabilidad FCF de caja sobre VE conservador (5 años)")


def test_the_sentence_of_a_possible_adjustment_names_the_concept_and_the_year_when_it_has_one():
    code = "possible_untagged_adjustment:GainOnSaleOfBusiness"
    assert judgement_sentence(code, 2023) == (
        "La empresa etiqueta GainOnSaleOfBusiness con un concepto que el motor no lee: el FCF normalizado "
        "de 2023 puede incluir una plusvalía o un deterioro sin corregir.")
    assert "de ese año puede incluir" in judgement_sentence(code)
    assert judgement_sentence("assumed_zero:impairment_goodwill@2023") is None
    assert judgement_sentence("possible_untagged_adjustment:") is None


def test_the_unknowns_table_explains_a_possible_adjustment_with_the_concept_it_names():
    analysis = run()
    cell = analysis["series"]["cash"]["fcf_normalised"]["2023"]
    cell["notes"] = [*cell["notes"], "possible_untagged_adjustment:GainOnSaleOfBusiness"]
    text = unknowns_tables(analysis, {"lines": []})["unknowns"]
    assert "La empresa etiqueta GainOnSaleOfBusiness" in text
    assert "puede incluir una plusvalía o un deterioro sin corregir" in text
```

Crear `tests/test_fcf_labels.py`, el cierre de la regla de etiquetas sobre las ocho empresas congeladas (la Review Focus 13):

```python
"""No yearly table says «FCF» alone and no mean is called «normalizado», on every frozen company."""

from datetime import date
from decimal import Decimal

import pytest
from golden_support import fetch_and_read, golden_cache, stored_company, stored_facts
from test_esef_golden import COMPANIES, World

from valor.analysis import analyse
from valor.fx import FxBook
from valor.report import market_table, metrics_tables
from valor.store import QuoteRow

REF = {"AAPL": "sec:0000320193", "KO": "sec:0000021344", "WMT": "sec:0000104169", "MU": "sec:0000723125"}


def first_cells(analysis):
    text = "\n".join([*metrics_tables(analysis).values(), market_table(analysis)])
    return [line.split("|")[1].strip() for line in text.splitlines() if line.startswith("| ")]


def check(analysis):
    labels = first_cells(analysis)
    tables = metrics_tables(analysis)
    # the cash table has four rows more than before and must still fit one block (40 lines): a second
    # table would rename the pins of the order of the tables (``metrics_cash_1``, ``metrics_cash_2``)
    assert "metrics_cash" in tables and "metrics_cash_2" not in tables
    assert "FCF" not in labels
    assert "FCF normalizado" in labels
    for label in labels:
        if "(5 años)" in label or "(periodo completo)" in label or "(ventana por criterio" in label:
            assert "normalizado" not in label.lower(), label  # a mean is the cash one


@pytest.mark.parametrize("ticker", sorted(REF))
def test_the_us_companies_label_the_cash_figure_and_never_call_a_mean_normalised(capsys, tmp_path, ticker):
    fetch_and_read(capsys, tmp_path, golden_cache(ticker), ticker)
    firm = stored_company(tmp_path, REF[ticker])
    price = QuoteRow(firm.company_id, "2026-10-22T09:00:00", "agreed", Decimal("100"), firm.currency,
                     "2026-10-21", None, {"reason": None})
    check(analyse(firm, stored_facts(tmp_path, firm.company_id), price, FxBook({}), today=date(2026, 10, 22)))


@pytest.mark.parametrize("name", sorted(COMPANIES))
def test_the_esef_companies_label_the_cash_figure_and_never_call_a_mean_normalised(tmp_path, name):
    world = World(name, tmp_path)
    facts = world.store.facts(world.company.company_id)
    check(analyse(world.company, facts, None, FxBook({}), today=date(2026, 10, 31)))
```

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_report_fcf.py -q 2>&1 | tail -6
```
Esperado: `ImportError: cannot import name 'judgement_sentence' from 'valor.reasons'`.

- [ ] **Step 3: La implementación**

En `src/valor/reasons.py`, dentro de `DERIVED_NAMES_ES`, la línea `"fcf": "FCF", "fcf_before_leases": "FCF antes de arrendamientos", "fcf_minus_sbc": "FCF menos SBC",` pasa a

```python
    "fcf": "FCF de caja", "fcf_before_leases": "FCF de caja antes de arrendamientos",
    "fcf_minus_sbc": "FCF de caja menos SBC",
```
(`fcf_simple`, `fcf_simple_before_leases` y `fcf_simple_flow` no cambian).

Y, junto a `explain` en el mismo fichero, la función y su frase (la nota ya está en el registro desde la Task 7):

```python
POSSIBLE_SENTENCE = ("La empresa etiqueta {concept} con un concepto que el motor no lee: el FCF normalizado "
                     "de {year} puede incluir una plusvalía o un deterioro sin corregir.")


def judgement_sentence(code: str, year: int | None = None) -> str | None:
    """The full sentence of a note whose text names a concept or a year (the registry holds the static one),
    or ``None`` for a code that has no such text."""
    head, _, rest = code.partition(":")
    if head == "possible_untagged_adjustment" and rest:
        return POSSIBLE_SENTENCE.format(concept=rest, year=year if year is not None else "ese año")
    return None
```

En `src/valor/report.py`:

1. `METRIC_GROUPS["metrics_cash"]`: sustituir el bloque

```python
        ("capex", "Capex", "millions"), ("maintenance_capex", "Capex de mantenimiento", "millions"),
        ("fcf", "FCF", "millions"), ("fcf_before_leases", "FCF antes de arrendamientos", "millions"),
        ("fcf_simple", "FCF simple", "millions"),
        ("fcf_simple_before_leases", "FCF simple antes de arrendamientos", "millions"),
        ("fcf_minus_sbc", "FCF menos SBC", "millions"),
```
por

```python
        ("fcf_normalised", "FCF normalizado", "millions"),
        ("fcf_normalised_before_leases", "FCF normalizado antes de arrendamientos", "millions"),
        ("fcf_normalised_total_capex", "FCF normalizado con todo el capex", "millions"),
        ("fcf_normalised_total_capex_before_leases",
         "FCF normalizado con todo el capex, antes de arrendamientos", "millions"),
        ("capex", "Capex", "millions"), ("maintenance_capex", "Capex de mantenimiento", "millions"),
        ("fcf", "FCF de caja", "millions"),
        ("fcf_before_leases", "FCF de caja antes de arrendamientos", "millions"),
        ("fcf_simple", "FCF simple", "millions"),
        ("fcf_simple_before_leases", "FCF simple antes de arrendamientos", "millions"),
        ("fcf_minus_sbc", "FCF de caja menos SBC", "millions"),
```

2. `_yield_label`: la línea final `    return window_label(f"Rentabilidad FCF sobre VE {YIELD_KIND_ES[kind]}", window, cell)` pasa a `    return window_label(f"Rentabilidad FCF de caja sobre VE {YIELD_KIND_ES[kind]}", window, cell)`. Las constantes, las claves nuevas y `drawn_simple` ya son de la Task 9. Después de la función, estas dos:

```python
def range_label(low: dict[str, Any] | None) -> str:
    """«Rango en 5 ejercicios», with the size of the window when it was judged."""
    detail = (low or {}).get("detail") or {}
    used = detail.get("years_used")
    text = f"Rango en {len(used)} ejercicios" if used else "Rango en los últimos ejercicios"
    return f"{text} (ventana por criterio)" if detail.get("window") else text


def range_text(low: dict[str, Any] | None, high: dict[str, Any] | None, notes: "Notes") -> str:
    """The two ends with the year of each and their marks; one cell with its reason when there is no range."""
    if not has_value(low) or not has_value(high):
        return figure(low, "pct", notes)
    return (f"{figure(low, 'pct', notes)} ({low['detail']['fiscal_year']}) – "
            f"{figure(high, 'pct', notes)} ({high['detail']['fiscal_year']})")
```
3. `metrics_tables`: tras `        extra += closing` y antes de `        if name in REVENUE_TABLES:`, añadir

```python
        if name == "metrics_cash":
            extra += contrast_line(analysis)
```
y, antes de `def metrics_tables(`, la función:

```python
CONTRAST_NAMES = {"cash_vs_normalised": ("el FCF de caja", "el FCF normalizado"),
                  "simple_vs_total_capex": ("el FCF simple", "el FCF normalizado con todo el capex")}
CONTRAST_LINE = "En {years} {cash_name} suma {cash} y {normalised_name} {normalised}{ratio}."


def contrast_line(analysis: dict[str, Any]) -> list[str]:
    """Under the cash table, always: the sums of the two figures of the contrast over the window it says to
    show, and their ratio when it means something. Nothing when the analysis has no contrast."""
    block = analysis.get("fcf_contrast")
    if not block:
        return []
    window, currency = block[block["shown"]], analysis.get("currency")
    cash_name, normalised_name = CONTRAST_NAMES[block["pair"]]
    ratio = (window.get("ratio") or {}).get("value")
    percent = f" ({spanish(Decimal(str(ratio)) / PERCENT, 0)} %)" if ratio is not None else ""
    return [CONTRAST_LINE.format(
        years=year_ranges(window["years"]), cash_name=cash_name, normalised_name=normalised_name,
        cash=_million_text(window["cash"]["value"], currency),
        normalised=_million_text(window["normalised"]["value"], currency), ratio=percent)]
```

4. `market_table`: dentro de la función, antes de `    def simple(yields: dict[str, Any], twin: str, key: str, label: str, template: str,`, añadir

```python
    def add_range(key: str, yields: dict[str, Any], suffix: str) -> None:
        low, high = yields.get(f"{key}_range_low"), yields.get(f"{key}_range_high")
        if low is None or high is None:
            return
        rows.append([range_label(low) + suffix, range_text(low, high, notes)])
        cells.extend([low, high])

```
y, justo antes de la línea `    for key, cell in market["yields"].items():` (la que va tras la fila «Precio / valor contable»), el bucle

```python
    for key in NORMALISED_YIELDS:
        if key not in market["yields"]:  # an analysis that predates the figure has none of these rows
            continue
        cell = market["yields"][key]
        add(_yield_label(key, cell, last) + whole, cell, "pct", ev=True)
        add_range(key, market["yields"], whole)
        if (twin := own_yields.get(f"{key}_own_cash")) is not None:
            add(_yield_label(f"{key}_own_cash", twin, last) + OWN_CASH_ONLY, twin, "pct", ev=True)
            add_range(f"{key}_own_cash", own_yields, OWN_CASH_ONLY)
```

5. `unknowns_tables`: la línea `            if text := _explained(str(note), JUDGEMENT_TEXT):` pasa a `            if text := reasons.judgement_sentence(str(note)) or _explained(str(note), JUDGEMENT_TEXT):`. Antes de `    market = analysis.get("market")\n    funds = has_client_funds(analysis)` (la primera vez que aparece junta esa pareja de líneas, dentro de `unknowns_tables`) añadir `    last = (analysis.get("latest_balance") or {}).get("fiscal_year")`, y las dos llamadas `_yield_label(key, cell)` de esa función pasan a `_yield_label(key, cell, last)`.

`tests/test_report.py::PINNED_METRICS` (línea ~908; `test_every_row_of_the_metric_tables_is_pinned_by_id_label_and_kind` lo compara con `METRIC_GROUPS`): la entrada `"metrics_cash"` pasa a las mismas once filas que el bloque nuevo de `METRIC_GROUPS["metrics_cash"]` de arriba, en el mismo orden (las cuatro cifras normalizadas, luego `capex`, `maintenance_capex`, `fcf` con la etiqueta «FCF de caja», `fcf_before_leases` «FCF de caja antes de arrendamientos», `fcf_simple`, `fcf_simple_before_leases`, `fcf_minus_sbc` «FCF de caja menos SBC», y las cuatro últimas como hoy). La fila `fcf_yoy` de `metrics_growth` ya la corrigió la Task 8.

Actualizar las pruebas viejas que fijan una etiqueta de la tabla de mercado o de la de caja (las de la primera página no cambian aquí, son de la Task 13): `grep -rn 'Rentabilidad FCF sobre VE\|"FCF"\|FCF menos SBC\|FCF antes de arrendamientos' tests/` y, en `tests/test_report.py` (líneas ~93, 121, 354, 778-780) y `tests/test_basis_labels.py` (por prueba, con el HEAD `5c547e5`: `test_the_own_cash_rows_sit_right_below_their_twins_and_the_source_line_names_the_record` ~96-99, `test_a_simple_own_yield_shows_only_when_the_own_yield_of_the_engine_has_no_value` ~130, `test_the_summary_has_up_to_eleven_rows_with_the_twins_right_below_their_rows` ~182-185 solo si lee la tabla de mercado, `test_the_unknowns_table_says_the_basis_in_the_labels_of_the_market_and_solidity_rows` ~348 y `test_a_company_without_client_funds_keeps_the_footnote_numbers_and_rows_of_the_market_table` ~404-405; `test_an_own_yield_falls_back_to_the_simple_one_with_the_cash_flow_note` ~209-212 lee la primera página y es de la Task 13), `Rentabilidad FCF sobre VE` pasa a `Rentabilidad FCF de caja sobre VE` solo donde la prueba lee `market_table` o la tabla de incógnitas. Donde lee la primera página, se deja.

`tests/test_unknowns.py` (que el Plan 8 no toca y esta tarea sí rompe, porque la tabla de incógnitas llama a `_yield_label`): se corrigen tres aserciones por su prueba, no por la línea. En `test_the_figures_that_need_a_quote_say_so_once_the_quote_is_missing`, la cadena que termina en `"Rentabilidad FCF sobre VE ajustado (5 años) | — | missing_input |"` pasa a `"Rentabilidad FCF de caja sobre VE ajustado (5 años) | — | missing_input |"`. En `test_apple_without_a_quote_says_what_depends_on_the_price`, `"PER; VE / EBIT; Precio / valor contable; Rentabilidad FCF sobre VE ajustado (5 años)"` pasa a `"…; Rentabilidad FCF de caja sobre VE ajustado (5 años)"`: sigue siendo una subcadena porque las claves nuevas de la Task 9 se añaden al final de `market.yields` (`yields |= _year_yields(...)`) y salen después. En `test_the_list_of_unknowns_reads_a_market_that_carries_the_simple_yields`, `"| Rentabilidad FCF sobre VE ajustado (5 años) |"` pasa a `"| Rentabilidad FCF de caja sobre VE ajustado (5 años) |"`. La de `test_a_simple_yield_the_market_table_draws_is_listed_among_the_unknowns` no cambia (la etiqueta de la rentabilidad simple no se toca). `tests/test_sec_note_figures.py` (`YIELDS`) y `tests/test_keyfigures.py` (líneas ~58-59) leen la primera página y siguen igual hasta la Task 13.

- [ ] **Step 4: Filas de mutación**

```toml
[[mutation]]
task = "p9-11"
file = "src/valor/reasons.py"
old = '''    "fcf": "FCF de caja", "fcf_before_leases": "FCF de caja antes de arrendamientos",'''
new = '''    "fcf": "FCF", "fcf_before_leases": "FCF de caja antes de arrendamientos",'''
tests = ["tests/test_report_fcf.py", "tests/test_reasons.py"]
note = "the cash FCF keeps the bare label in the reasons"

[[mutation]]
task = "p9-11"
file = "src/valor/report.py"
old = '''        ("fcf", "FCF de caja", "millions"),'''
new = '''        ("fcf", "FCF", "millions"),'''
tests = ["tests/test_report_fcf.py"]
note = "the cash table labels the cash FCF with the bare name"

[[mutation]]
task = "p9-11"
file = "src/valor/report.py"
old = '''    window, currency = block[block["shown"]], analysis.get("currency")'''
new = '''    window, currency = block["last5"], analysis.get("currency")'''
tests = ["tests/test_report_fcf.py"]
note = "the contrast line always prints the long window"

[[mutation]]
task = "p9-11"
file = "src/valor/report.py"
old = '''        if key not in market["yields"]:  # an analysis that predates the figure has none of these rows'''
new = '''        if False:  # an analysis that predates the figure has none of these rows'''
tests = ["tests/test_report.py", "tests/test_basis_labels.py"]
note = "a market block without the new yields gets rows with no cell"

[[mutation]]
task = "p9-11"
file = "src/valor/reasons.py"
old = '''        return POSSIBLE_SENTENCE.format(concept=rest, year=year if year is not None else "ese año")'''
new = '''        return POSSIBLE_SENTENCE.format(concept="el concepto", year=year if year is not None else "ese año")'''
tests = ["tests/test_report_fcf.py"]
note = "the sentence of a possible adjustment does not name the concept"

[[mutation]]
task = "p9-11"
file = "src/valor/report.py"
old = '''            if text := reasons.judgement_sentence(str(note)) or _explained(str(note), JUDGEMENT_TEXT):'''
new = '''            if text := _explained(str(note), JUDGEMENT_TEXT):'''
tests = ["tests/test_report_fcf.py"]
note = "the unknowns table prints the generic text of a possible adjustment"

[[mutation]]
task = "p9-11"
file = "src/valor/report.py"
old = '''            if text := reasons.judgement_sentence(str(note)) or _explained(str(note), JUDGEMENT_TEXT):'''
new = '''            if text := None:'''
tests = ["tests/test_unknowns.py"]
note = "the notes of judgement are not explained"

[[mutation]]
task = "p9-11"
file = "src/valor/report.py"
old = '''        extra += closing
        if name == "metrics_cash":
            extra += contrast_line(analysis)
        if name in REVENUE_TABLES:
            extra += basis_extra((int(y) for y in years), analysis)'''
new = '''        if name == "metrics_cash":
            extra += contrast_line(analysis)
        if name in REVENUE_TABLES:
            extra += basis_extra((int(y) for y in years), analysis)
        extra += closing'''
tests = ["tests/test_short_history.py"]
note = "the closing line goes after the accounting basis lines"
```

Las dos últimas filas sustituyen a la antigua `p4-6` «the notes of judgement are not explained» y a la antigua `p8-4` «the closing line goes after the accounting basis lines»: el `old` de ambas lo mueve esta tarea (la línea de `_explained` y el hueco que abre `contrast_line` tras `extra += closing`), así que las filas viejas quedan `BROKEN` por diseño y no se tocan (tabla del pre-flight).

- [ ] **Step 5: Los dos guardias del Plan 8 sobre las tablas y la primera página**

Antes de la suite entera, las tres pruebas del Plan 8 que leen el texto de las tablas de Pluxee y de las cuatro empresas de la SEC (el implementador las corre aquí aunque ninguna se edite en esta tarea; las filas nuevas de la tabla de mercado, con su sufijo de base, son de esta tarea):

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_no_raw_codes.py tests/test_pluxee_note.py tests/test_sec_note_figures.py -q 2>&1 | tail -8
```
Esperado: todo verde. `tests/test_no_raw_codes.py` falla si una celda de cualquier tabla (salvo la columna «Código» de `unknowns` y los nombres de concepto de `identity` y `overrides`) o un pie lleva una palabra con guion bajo, un id `línea@año` o un concepto con prefijo de taxonomía; `tests/test_pluxee_note.py::test_every_cash_row_of_the_market_and_solidity_tables_names_its_basis` falla si una fila de la tabla de mercado o de solidez que depende de la caja no termina en «(toda la caja)» o «(solo caja propia)» y no está en `NO_BASIS`. Si falla uno de los dos por un texto de esta tarea, se arregla el texto (una frase del registro, un sufijo de base), nunca se afloja el guardia ni se añade a `NO_BASIS` una fila que sí depende de la caja: `NO_BASIS` solo admite una fila cuyo valor no cambia con la base de la caja, y la razón se escribe en el comentario de esa fila.

- [ ] **Step 6: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-11
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): the cash and market tables with the normalised FCF, its range and the contrast line" -m "$TRAILERS"
```

## Task 12: El puente del beneficio al FCF normalizado, en el anexo técnico

**Files:**
- Modify: `src/valor/report.py`, `plugin/skills/value-analyst/templates/note.md` (solo el ancla, ver las decisiones)
- Modify: `tests/delivery_support.py` (`note_text` pone la tabla donde la plantilla), `tests/test_skill_template.py`, `tests/test_report_cli.py`, `tests/test_report_golden.py`, `tests/test_golden_peers.py` (los pins del orden de las tablas, que ganan una)
- Create: `tests/test_report_bridge.py`
- Modify: `tools/mutations.toml` (filas `p9-12`, que solo se añaden)

**Interfaces:**
- Consumes: `series.fcf_bridge` (Task 8: las filas de `BRIDGE_ROWS` y `result`, con `detail.which` en `result`), `calc.ASSUMED_ZERO`.
- Produces, en `valor.report`: `BRIDGE_LABELS`, `NOT_TAGGED_TEXT`, `WHICH_TEXT`, `BRIDGE_TEXT` (el texto fijo de A6), `bridge_tables(analysis) -> dict[str, str]` y la tabla `fcf_bridge` en `TABLE_ORDER`, justo antes de `unknowns`.

**Decisiones de la tarea:**
- **Los dos guardias del Plan 8, leídos contra el puente.** Sus etiquetas (`BRIDGE_LABELS`), «no etiquetado», la nota del año del resultado (`WHICH_TEXT` con `name_es(...)`) y `BRIDGE_TEXT` son texto en español sin guion bajo, `@año` ni prefijo de taxonomía; el puente no es una tabla de mercado ni de solidez, así que `NO_BASIS` no se toca.
- Una celda es «no etiquetado» cuando su valor es cero **y** lleva una nota `assumed_zero:`. Un cero que sale de un cálculo, o una cifra que no es cero aunque una de sus partes sea un cero supuesto, se escribe como cualquier otra cifra.
- La fila del resultado dice, con una nota, el año en que la cifra no es la primera de las cuatro (`detail.which` distinto de `fcf_normalised`).
- El texto fijo de A6 va en el pie de la tabla y una prueba lo compara con el de la spec, palabra por palabra.
- **La plantilla lleva el ancla siempre**, no «si algún test la exige»: `{{valor-table:fcf_bridge}}` en una línea propia justo antes de la línea con `{{valor-table:unknowns}}` (en el anexo técnico del Plan 8, Task 12, sección 12). `check-note` rechaza una nota que no lleve cada tabla de la corrida (`table_missing`), y el puente está en la corrida de todo análisis con cuentas; sin ancla, ninguna nota nueva se entregaría. La plantilla y el contrato no cambian de versión aquí: suben en la Task 16.
- **Los pins que ven una tabla más.** `tests/delivery_support.py::note_text` no lee la plantilla: lleva su propia copia del pie del anexo (y del apartado 10 en la versión 1), y `complete()` (usada por `tests/test_check_delivery.py`) fallaría con `table_missing` si la nota de prueba no pusiera el puente. Cuatro pins más fijan el final del orden de la corrida: `test_skill_template.py::test_the_annex_holds_the_engines_unknowns_and_sources_and_section_10_only_the_analysts_list` (`["unknowns", "sources"]`), `test_report_cli.py::test_the_peers_add_the_comparison_and_say_who_is_not_covered` (`[-3:]`), `test_report_golden.py` (`bases[-9:]` y el conjunto de `after`) y `test_golden_peers.py` (`TABLE_NAMES`). Se corrigen aquí, donde cambia lo que leen.

- [ ] **Step 1: Las pruebas que fallan**

Crear `tests/test_report_bridge.py`:

```python
"""The bridge of the annex: from the profit to the normalised FCF, year by year."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from metric_support import facts_of
from test_analysis import company

from valor.analysis import analyse
from valor.fx import FxBook
from valor.report import BRIDGE_TEXT, NOT_TAGGED_TEXT, TABLE_ORDER, bridge_tables

D = Decimal
M = 1_000_000
YEARS = list(range(2014, 2024))
SPEC = (Path(__file__).parent.parent
        / "docs/superpowers/specs/2026-12-06-value-analyst-plan9-normalised-fcf-design.md")


def world():
    lines = {"revenue": [1000] * 10, "ppe_net": [360] * 10, "capex_ppe": [-30] * 10, "dep_ppe": [40] * 10,
             "net_profit": [100 + 10 * k for k in range(10)], "da_total": [50] * 10,
             "lease_principal_paid": [-12] * 10}
    facts = facts_of({k: [v * M for v in vs] for k, vs in lines.items()}, years=YEARS)
    return analyse(company(), facts, None, FxBook({}), today=date(2024, 4, 5))


def row(table, label):
    line = next(x for x in table.splitlines() if x.startswith(f"| {label} |"))
    return [cell.strip() for cell in line.split("|")[2:-1]]


def cell(value, mark="✓", notes=(), which=None):
    out = {"value": D(value) * M, "status": "official", "mark": mark}
    if notes:
        out["notes"] = list(notes)
    if which:
        out["detail"] = {"which": which}
    return out


def by_hand(**rows):
    names = ("net_profit", "da", "impairments", "disposal_gains", "discontinued_ops", "associates",
             "lease_principal", "capex", "result")
    return {"fiscal_years": [2023], "currency": "USD",
            "series": {"fcf_bridge": {n: {"2023": rows.get(n, cell(0))} for n in names}}}


def test_the_table_follows_the_figure_from_the_profit_in_the_order_of_the_formula():
    table = bridge_tables(world())["fcf_bridge"]
    assert "**Del beneficio al FCF normalizado" in table
    labels = [x.split("|")[1].strip() for x in table.splitlines() if x.startswith("| ")][1:]
    assert labels == ["Beneficio neto consolidado", "Amortizaciones y depreciaciones", "Deterioros",
                      "Plusvalías por ventas", "Operaciones interrumpidas", "Asociadas",
                      "Principal de arrendamientos", "Capex", "FCF normalizado"]
    assert row(table, "Beneficio neto consolidado")[-1].startswith("190,0")
    assert row(table, "Amortizaciones y depreciaciones")[-1].startswith("50,0")
    assert row(table, "Principal de arrendamientos")[-1].startswith("-12,0")
    assert row(table, "Capex")[-1].startswith("-30,0")
    assert row(table, "FCF normalizado")[-1].startswith("198,0")


def test_the_bridge_prints_not_tagged_for_an_assumed_zero():
    table = bridge_tables(world())["fcf_bridge"]
    for label in ("Deterioros", "Plusvalías por ventas", "Operaciones interrumpidas", "Asociadas"):
        assert row(table, label)[-1] == NOT_TAGGED_TEXT, label  # the filer tags none of them


def test_an_assumed_zero_that_is_not_the_whole_term_is_printed_as_a_number():
    data = by_hand(impairments=cell(5, notes=["assumed_zero:impairment_intangibles@2023"]),
                   associates=cell(0, notes=["assumed_zero:associates_dividends@2023"]),
                   disposal_gains=cell(0))  # a zero the engine computed, not one it put in
    table = bridge_tables(data)["fcf_bridge"]
    assert row(table, "Deterioros")[-1].startswith("5,0")
    assert row(table, "Asociadas")[-1] == NOT_TAGGED_TEXT
    assert row(table, "Plusvalías por ventas")[-1].startswith("0,0")


def test_the_result_says_which_of_the_four_figures_it_is_when_it_is_not_the_first():
    first = bridge_tables(by_hand(result=cell(100, which="fcf_normalised")))["fcf_bridge"]
    other = bridge_tables(by_hand(result=cell(100, which="fcf_normalised_total_capex")))["fcf_bridge"]
    assert "FCF normalizado con todo el capex" not in first
    assert "«FCF normalizado con todo el capex»" in other
    assert row(other, "FCF normalizado")[-1].endswith("[1]")


def test_the_fixed_text_is_the_one_of_the_spec_word_for_word_and_closes_the_table():
    table = bridge_tables(world())["fcf_bridge"]
    assert f"- {BRIDGE_TEXT}" in table
    spec = " ".join(SPEC.read_text(encoding="utf-8").split())
    assert " ".join(BRIDGE_TEXT.split()) in spec


def test_the_table_is_in_the_run_order_before_the_unknowns():
    assert TABLE_ORDER.index("fcf_bridge") == TABLE_ORDER.index("unknowns") - 1


def test_an_analysis_without_the_group_has_no_bridge():
    assert bridge_tables({"fiscal_years": [2023], "currency": "USD", "series": {}}) == {}
```

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_report_bridge.py -q 2>&1 | tail -6
```
Esperado: `ImportError: cannot import name 'BRIDGE_TEXT' from 'valor.report'`.

- [ ] **Step 3: La implementación**

En `src/valor/report.py`:

- En `TABLE_ORDER`, justo antes de `"unknowns"`: `"fcf_bridge",` (el final queda `"latest_market", "graham", "compare", "fcf_bridge", "unknowns")`; tras el Plan 8, Task 12, la tupla puede traer más nombres: se inserta justo antes de `"unknowns"`).
- En `report_tables`, la línea `                             "metrics_stability": stability_table(analysis),` pasa a

```python
                             **bridge_tables(analysis), "metrics_stability": stability_table(analysis),
```
- Antes de `def report_tables(`, el bloque:

```python
BRIDGE_LABELS = (
    ("net_profit", "Beneficio neto consolidado"), ("da", "Amortizaciones y depreciaciones"),
    ("impairments", "Deterioros"), ("disposal_gains", "Plusvalías por ventas"),
    ("discontinued_ops", "Operaciones interrumpidas"), ("associates", "Asociadas"),
    ("lease_principal", "Principal de arrendamientos"), ("capex", "Capex"),
    ("result", "FCF normalizado"))
NOT_TAGGED_TEXT = "no etiquetado"
WHICH_TEXT = "este año la cifra es «{name}»: las anteriores de la lista no tienen cifra"
BRIDGE_TEXT = (
    "El FCF normalizado parte del beneficio contable y se fía de él: no corrige provisiones, cambios "
    "de valor razonable, gastos de reestructuración ni rebajas de existencias o de clientes, y no "
    "calcula el efecto fiscal de las partidas que quita: un deterioro deducible deja su ahorro fiscal "
    "dentro de la cifra de ese año. Solo quita lo que la empresa etiqueta con un concepto estándar: "
    "una plusvalía por una venta que no etiqueta así se queda dentro de la cifra. Va después de "
    "intereses y se compara con un valor de empresa neto de deuda y de caja: en una empresa endeudada "
    "la rentabilidad sale algo más baja de lo que saldría sin deuda, y en una con caja neta algo más "
    "alta, porque cuenta los intereses de una caja que el valor de empresa ya descuenta. El capex de "
    "mantenimiento es una estimación. El contraste es el FCF de caja, que sale del estado de flujos "
    "de efectivo.")


def _bridge_row(label: str, key: str, cells: Sequence[dict[str, Any] | None]) -> Row:
    def row(notes: Notes) -> list[str]:
        texts = []
        for cell in cells:
            value = None if cell is None else cell.get("value")
            if value is not None and Decimal(str(value)) == 0 and any(
                    str(n).startswith(ASSUMED_ZERO) for n in cell.get("notes", ())):
                texts.append(NOT_TAGGED_TEXT)  # the filer tags nothing of it: a zero put in, not a zero found
                continue
            text = figure(cell, "millions", notes)
            which = ((cell or {}).get("detail") or {}).get("which")
            if key == "result" and value is not None and which and which != "fcf_normalised":
                text += f" [{notes.ref(WHICH_TEXT.format(name=name_es(which)))}]"
            texts.append(text)
        return [label, *texts]

    return row


def bridge_tables(analysis: dict[str, Any]) -> dict[str, str]:
    """The annex table that follows the normalised FCF from the profit, year by year, and the fixed text of
    what the engine cannot see. Nothing when the analysis has no bridge."""
    group = (analysis.get("series") or {}).get("fcf_bridge")
    if not group:
        return {}
    years = [str(y) for y in analysis["fiscal_years"]]
    rows = [_bridge_row(label, key, [group[key].get(y) for y in years]) for key, label in BRIDGE_LABELS]
    unit = f"millones de {analysis['currency']}"
    return paged("fcf_bridge", f"Del beneficio al FCF normalizado ({unit})", ["Término", *years], rows,
                 [BRIDGE_TEXT], first_year=first_stored_year(analysis))
```
`name_es` y `ASSUMED_ZERO` ya se importan en `report.py` (`figure` los usa).

En `plugin/skills/value-analyst/templates/note.md`, en el anexo técnico, una línea propia `{{valor-table:fcf_bridge}}` justo antes de la línea `{{valor-table:unknowns}}`, con una línea en blanco entre las dos.

En `tests/delivery_support.py`, en `note_text`, antes del `if version == 1:` se calcula si la corrida lleva el puente (con `table_base`, que el fichero ya importa) y se antepone:

```python
    bridge = "{{valor-table:fcf_bridge}}\n\n" if any(table_base(n) == "fcf_bridge" for n in order) else ""
```
y las dos ramas lo usan: `unknown = bridge + "{{valor-table:unknowns}}\n\nLa cuota de mercado en servicios no la sé."` (versión 1, apartado 10) y `tail = "## 12. Anexo técnico\n\n" + bridge + "{{valor-table:unknowns}}\n\n{{valor-table:sources}}\n"` (versión 2).

En `tests/test_skill_template.py`, la aserción de `test_the_annex_holds_...` pasa a `== ["fcf_bridge", "unknowns", "sources"]`.

En `tests/test_report_cli.py`, `test_the_peers_add_the_comparison_and_say_who_is_not_covered`: `[-3:] == ["compare", "unknowns", "sources"]` pasa a `[-4:] == ["compare", "fcf_bridge", "unknowns", "sources"]`.

En `tests/test_report_golden.py`: el conjunto `{"compare"} <= {...} <= {"compare", "unknowns", "sources"}` gana `"fcf_bridge"` en el límite superior, y `bases[-9:] == [..., "graham", "compare", "unknowns", "sources"]` pasa a `bases[-10:] == ["latest_quarter", "latest_ytd", "latest_ltm", "latest_balance", "latest_market", "graham", "compare", "fcf_bridge", "unknowns", "sources"]`.

En `tests/test_golden_peers.py`: la lista `TABLE_NAMES` acaba hoy en `"latest_market", "graham", "compare_1",\n               "compare_2"]` y pasa a acabar en `"compare_1",\n               "compare_2", "fcf_bridge"]`. Es **un solo nombre**, sin partes, y es lo que se espera de la corrida de Apple con sus pares (`test_the_report_tables_are_nineteen_anchored_blocks_and_the_same_every_time` es la única prueba que fija nombres exactos): `paged` solo parte por líneas (presupuesto de 40: `BLOCK_OVERHEAD` de 2, más la cabecera y cada fila, más cada nota a 110 caracteres por línea) y el puente de Apple tiene la cabecera, ocho filas de `BRIDGE_ROWS`, la del resultado y, de notas, `BRIDGE_TEXT` (unas diez líneas) más la de «no etiquetado» y la de la cifra que no es la primera de las cuatro: unas 22 a 26 líneas, lejos de 40. El orden lo da `rank` sobre `TABLE_ORDER`, así que el puente cae justo detrás de `compare_2`, y `unknowns` e `identity` salen del filtro `run_only` como hoy. `run_only` **no cambia**: el puente es de todos los informes. En el comentario de arriba de la lista («the comparison is two pages…») no hace falta tocar nada. Si en la ejecución del paso 2 `got["order"]` trajera `fcf_bridge_1` y `fcf_bridge_2`, el informe de la tarea lo cuenta y la lista lleva lo que salga; no se espera. Esa prueba además busca códigos crudos del motor en cada tabla: el puente no los imprime, y si saliera uno el fallo es de la tabla, no del pin.

Lo que **no** hace falta tocar en esta tarea de lo que dejó el Plan 8, Tasks 14 a 16, con el HEAD que se leyó (`5c547e5`): `tests/note_support.py`, `tests/test_pluxee_note.py`, `tests/test_sec_note_figures.py`, `tests/test_no_raw_codes.py` y `tools/count_note.py` leen la primera página (`summary_figures`) o buscan códigos crudos y notas al pie por tabla, y ninguno fija la lista de nombres de la corrida ni la plantilla; `tools/count_note.py::count` cuenta cada tabla con su nombre y solo se queja de uno repetido, y el puente tiene un nombre único. El efecto de esta tarea sobre `test_no_raw_codes.py` es que ve una tabla más, y desde `cb1b72f` esa prueba mira **cada celda** (con su propio patrón de identificadores: palabra con guion bajo, `línea@año`, concepto con prefijo de taxonomía) y no solo los pies: el puente escribe «no etiquetado», los nombres de `BRIDGE_LABELS`, cifras, y en la nota de la fila del resultado `name_es(...)` de una de las cuatro cifras (todas con nombre en `DERIVED_NAMES_ES`, Task 5), nunca un código. `tests/test_pluxee_note.py::test_every_cash_row_of_the_market_and_solidity_tables_names_its_basis` solo mira las tablas de mercado y de solidez, y el puente no es ninguna de las dos.

- [ ] **Step 4: Filas de mutación**

```toml
[[mutation]]
task = "p9-12"
file = "src/valor/report.py"
old = '''            if value is not None and Decimal(str(value)) == 0 and any('''
new = '''            if value is not None and any('''
tests = ["tests/test_report_bridge.py"]
note = "a figure with an assumed zero among its parts is printed as not tagged"

[[mutation]]
task = "p9-12"
file = "src/valor/report.py"
old = '''                 [BRIDGE_TEXT], first_year=first_stored_year(analysis))'''
new = '''                 [], first_year=first_stored_year(analysis))'''
tests = ["tests/test_report_bridge.py"]
note = "the bridge has no fixed text"

[[mutation]]
task = "p9-12"
file = "src/valor/report.py"
old = '''            if key == "result" and value is not None and which and which != "fcf_normalised":'''
new = '''            if False:'''
tests = ["tests/test_report_bridge.py"]
note = "the result does not say which of the four figures it is"

[[mutation]]
task = "p9-12"
file = "src/valor/report.py"
old = '''    "latest_market", "graham", "compare", "fcf_bridge", "unknowns")'''
new = '''    "latest_market", "graham", "compare", "unknowns", "fcf_bridge")'''
tests = ["tests/test_report_bridge.py"]
note = "the bridge comes after the unknowns"

[[mutation]]
task = "p9-12"
file = "src/valor/report.py"
old = '''"latest_ltm", "latest_balance",
    "latest_market", "graham", "compare", "fcf_bridge", "unknowns")'''
new = '''"latest_ltm", "latest_market",
    "latest_balance", "graham", "compare", "fcf_bridge", "unknowns")'''
tests = ["tests/test_golden_peers.py", "tests/test_report.py"]
note = "the LTM ratios come before the interim balance sheet they rest on"
```

La última fila sustituye a la antigua `p3-7` con la misma nota: su `old` termina en `"compare", "unknowns")`, que esta tarea cambia, así que la fila vieja queda `BROKEN` por diseño (tabla del pre-flight). Las dos primeras filas de arriba que tocan `TABLE_ORDER` (`"the bridge comes after the unknowns"`) y esta tienen el mismo `file`, pero `old` distinto: cada una presente una vez.

- [ ] **Step 5: Los dos guardias del Plan 8 sobre las tablas y la primera página**

Antes de la suite entera, las tres pruebas del Plan 8 que leen el texto de las tablas de Pluxee y de las cuatro empresas de la SEC (el implementador las corre aquí aunque ninguna se edite en esta tarea; el puente es una tabla más que el guardia de celdas recorre):

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_no_raw_codes.py tests/test_pluxee_note.py tests/test_sec_note_figures.py -q 2>&1 | tail -8
```
Esperado: todo verde. `tests/test_no_raw_codes.py` falla si una celda de cualquier tabla (salvo la columna «Código» de `unknowns` y los nombres de concepto de `identity` y `overrides`) o un pie lleva una palabra con guion bajo, un id `línea@año` o un concepto con prefijo de taxonomía; `tests/test_pluxee_note.py::test_every_cash_row_of_the_market_and_solidity_tables_names_its_basis` falla si una fila de la tabla de mercado o de solidez que depende de la caja no termina en «(toda la caja)» o «(solo caja propia)» y no está en `NO_BASIS`. Si falla uno de los dos por un texto de esta tarea, se arregla el texto (una frase del registro, un sufijo de base), nunca se afloja el guardia ni se añade a `NO_BASIS` una fila que sí depende de la caja: `NO_BASIS` solo admite una fila cuyo valor no cambia con la base de la caja, y la razón se escribe en el comentario de esa fila.

- [ ] **Step 6: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-12
git add -A src tests plugin tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): the bridge from the profit to the normalised FCF in the annex" -m "$TRAILERS"
```

## Task 13: La primera página: la rentabilidad del último ejercicio, su rango y el aviso del contraste

**Files:**
- Modify: `src/valor/keyfigures.py`, `src/valor/report.py`
- Modify: `tests/test_keyfigures.py`, `tests/test_report.py`, `tests/test_basis_labels.py`, `tests/test_report_rows.py`, `tests/test_report_cli.py`, `tests/test_pluxee_note.py`, `tests/test_sec_note_figures.py` (los textos y las claves de la primera página y la nota de la tabla de mercado, que este plan cambia a propósito)
- Create: `tests/test_summary_fcf.py`
- Modify: `tools/mutations.toml` (las filas `p9-13`, que solo se añaden; cuatro de ellas sustituyen a filas del Plan 8)

**Interfaces:**
- Consumes: las claves de `market.yields` y `market.own_cash.yields` de la Task 9 (`fcf_normalised_yield_*`, `fcf_normalised_total_capex_yield_*`, `fcf_simple_yield_*_year`, y sus extremos `_range_low` y `_range_high`), el bloque `fcf_contrast` de la Task 10, el bloque `fcf_cash_means` de la Task 8 (`judgement.window`), y `CONTRAST_NAMES`, `CONTRAST_LINE` y `contrast_line` de la Task 11.
- Produces, en `valor.keyfigures`:
  - `MAINTENANCE_CHAIN: tuple[str, ...]`, los cuatro nombres con que un motivo señala la cadena del capex de mantenimiento (`maintenance_capex`, `capex_floor`, `growth_capex`, `growth_capex_intangibles`).
  - `is_rule(cell) -> bool`: una celda no significativa por una regla propia, que no cae a la siguiente medida.
  - `Measure.ends` y `Choice.ends`: `tuple[dict | None, dict | None] | None`, los dos extremos del rango de la medida mostrada.
  - Las notas `SIMPLE_YEAR_NOTE`, `SIMPLE_YEAR_BEFORE_LEASES_NOTE`, `TOTAL_CAPEX_NOTE`, `CYCLICAL_NOTE`, y la constante `YIELD_ROW`.
  - `key_rows` con las dos filas de rentabilidad sobre la cadena de tres eslabones (normalizado, normalizado con todo el capex, simple del año) y sus gemelas de caja propia.
- Produces, en `valor.report`: `CONTRAST_WARNING`, `contrast_warning(analysis) -> list[str]` y `range_suffix(ends, notes) -> str`.
- Cambia el texto de `SIMPLE_FCF_NOTE` y de `SIMPLE_FCF_BEFORE_LEASES_NOTE`: «el FCF del motor» pasa a «el FCF de caja».

**Decisiones de la tarea:**
- **Los dos guardias del Plan 8, leídos contra la primera página.** Las notas nuevas (`TOTAL_CAPEX_NOTE`, `CYCLICAL_NOTE`, `SIMPLE_YEAR_NOTE`, `CONTRAST_WARNING`, el rango «(entre X y Y)») son frases fijas sin guion bajo ni `@año`; un motivo de hueco sale por el registro (`reasons.cell_text`), nunca crudo. La primera página no está en `NO_BASIS`: sus filas llevan la base en la etiqueta (`+ WHOLE`, `+ OWN`) como hoy. Las gemelas de caja propia de la primera página leen `market.own_cash`, que `analyse` ya filtra por fondos de clientes, no el detalle de la empresa.
- La etiqueta de cada eslabón lleva entre paréntesis el ejercicio de su celda (`Rentabilidad FCF normalizado sobre VE ajustado (2023)`), no «(5 años)». Una celda sin cifra usa el último ejercicio guardado.
- Cada eslabón trae su propio rango, y la fila enseña el del eslabón que enseña su cifra. Los extremos se escriben con `figure`, así que llevan su marca (`Q`, `QJ`) y sus notas.
- Una celda `not_meaningful` es una regla y no cae al eslabón siguiente (la spec lo mantiene), salvo cuando su motivo señala la cadena del capex de mantenimiento: ahí la cifra «no se puede estimar» y el eslabón con todo el capex sí puede tener cifra. **La spec dice que el motivo es `input_not_meaningful:maintenance_capex…`; no lo es.** `_null_from` nombra la primera cifra que no es significativa, que en la cadena puede ser `capex_floor` (depreciación no positiva), `growth_capex` o `growth_capex_intangibles` (ventas no positivas). Por eso la regla usa la lista cerrada `MAINTENANCE_CHAIN` y no un prefijo. Un motivo sin nombre de cifra (`denominator<=0:adjusted_ev`) o con otra (`adjusted_ev`) sigue siendo una regla: el VE no positivo no se arregla cambiando de flujo.
- El texto «FCF del motor» se queda donde la rentabilidad simple de `_last5` sustituye a la de caja (la tabla de mercado): pasa a «FCF de caja». En la primera página la rentabilidad simple sustituye al FCF normalizado, así que sus notas son las nuevas `SIMPLE_YEAR_*` y dicen «FCF normalizado».
- La ventana de una empresa cíclica se lee de `fcf_cash_means.judgement.window` (es la ventana que dio `--fcf-window`; la spec no dice dónde vive). La nota fija `CYCLICAL_NOTE` se añade solo a las filas de rentabilidad que enseñan una cifra, y se cuelga como nota al pie de la fila, no de una celda.
- El aviso del contraste va entre la línea del precio y la del ASC 606. Reutiliza la frase de `contrast_line`, con la primera letra en minúscula, y una empresa con fondos de clientes añade la frase de la caja de las operaciones.
- Los años de los dos extremos del rango cuentan para la nota del ASC 606 (`years` incluye `ends[0]`, que lleva `years_used` de todo el rango).
- Los años se escriben con guion (`2019-2023`), como en `reasons.year_ranges`, no con la raya de la spec.
- Los pins de la primera página que crea el Plan 8, Task 16 (`tests/test_pluxee_note.py`, `tests/test_sec_note_figures.py`) se corrigen en esta tarea y no en la 17, porque aquí es donde cambia lo que leen y la suite de esta tarea tiene que acabar en verde. Los pasos 18 a 20 del paso 1 no se pudieron probar en el prototipo (esos ficheros no existen todavía en el árbol que lo originó): las cifras de Pluxee (202, 218 y los cuatro porcentajes) están hechas a mano de las cuentas de 2026 y comprobadas con `Decimal`, pero la etiqueta exacta, la marca y las notas las confirma el implementador con una ejecución.

- [ ] **Step 1: Las pruebas que fallan**

1. En `tests/test_keyfigures.py`, cambiar la línea de importación:

```python
from valor.keyfigures import Measure, choose, key_rows
```

por

```python
from valor.keyfigures import MAINTENANCE_CHAIN, Measure, choose, is_rule, key_rows
```

2. En el mismo fichero, justo antes de `def analysis(**over):`, insertar los ayudantes:

```python
def year_cell(value, mark="Q", year=2023):
    """A yield of the last fiscal year: it says which year it is."""
    return cell(value, mark) | {"detail": {"fiscal_year": year, "years_used": [year]}}


def ends(low, high, years=(2019, 2020, 2021, 2022, 2023)):
    """The two ends of a range, each with its year and the years the range used."""
    used = list(years)
    return (cell(low, "Q") | {"detail": {"fiscal_year": used[0], "years_used": used}},
            cell(high, "Q") | {"detail": {"fiscal_year": used[-1], "years_used": used}})


ADJUSTED = ("fcf_normalised_yield_adjusted", "fcf_normalised_total_capex_yield_adjusted",
            "fcf_simple_yield_adjusted_year")
CONSERVATIVE = ("fcf_normalised_yield_conservative", "fcf_normalised_total_capex_yield_conservative",
                "fcf_simple_yield_conservative_year")


def without(*links, only=None, reason="missing_input:dep_ppe@2024(note_only)"):
    """The override that empties the links of the yield rows: ``links`` are the positions of the chain
    (0 the normalised FCF, 1 the same with the whole capex, 2 the simple FCF of the year)."""
    keys = {"adjusted": ADJUSTED, "conservative": CONSERVATIVE}
    pick = [keys[only]] if only else list(keys.values())
    return {f"yield.{chain[i]}": gap(reason) for chain in pick for i in links}
```

3. En `analysis`, sustituir el diccionario `yields`:

```python
    yields = {"fcf_yield_adjusted_last5": cell("0.07", "Q"),
              "fcf_yield_conservative_last5": cell("0.06", "Q"),
              "fcf_simple_yield_adjusted_last5": cell("0.05", "QJ"),
              "fcf_simple_yield_conservative_last5": cell("0.04", "Q")}
```

por

```python
    yields = {"fcf_normalised_yield_adjusted": year_cell("0.07"),
              "fcf_normalised_total_capex_yield_adjusted": year_cell("0.06"),
              "fcf_simple_yield_adjusted_year": year_cell("0.05", "QJ"),
              "fcf_normalised_yield_conservative": year_cell("0.06"),
              "fcf_normalised_total_capex_yield_conservative": year_cell("0.05"),
              "fcf_simple_yield_conservative_year": year_cell("0.04")}
```

4. En `test_with_every_preferred_measure_the_eight_rows_are_today_s`, sustituir las dos primeras líneas de etiquetas:

```python
        "ROCE medio (5 años)", "ROIC medio (5 años)", "Rentabilidad FCF sobre VE ajustado (5 años)",
        "Rentabilidad FCF sobre VE conservador (5 años)", "Deuda financiera neta / EBIT",
```

por

```python
        "ROCE medio (5 años)", "ROIC medio (5 años)", "Rentabilidad FCF normalizado sobre VE ajustado (2023)",
        "Rentabilidad FCF normalizado sobre VE conservador (2023)", "Deuda financiera neta / EBIT",
```

5. Sustituir la función entera `test_the_yields_fall_back_to_the_simple_ones_and_say_what_the_simple_fcf_is` (desde su `def` hasta la línea en blanco anterior a `def test_a_simple_yield_of_a_company_with_client_funds_carries_the_cash_flow_note`) por estas cinco pruebas:

```python
def test_the_yields_fall_to_the_whole_capex_and_say_what_that_figure_is():
    no_dep = "missing_input:dep_ppe@2024(note_only)"
    rows = key_rows(analysis(**without(0, reason=no_dep)))
    assert rows[2].label == "Rentabilidad FCF normalizado con todo el capex sobre VE ajustado (2023)"
    assert rows[3].label == "Rentabilidad FCF normalizado con todo el capex sobre VE conservador (2023)"
    assert str(rows[2].cell["value"]) == "0.06" and str(rows[3].cell["value"]) == "0.05"
    (note, years), = rows[2].footnotes
    assert note == ("FCF normalizado con todo el capex = el mismo cálculo restando todo el capex en lugar "
                    "del de mantenimiento, que no se puede estimar (falta «Depreciación del inmovilizado "
                    "material» de {years}: el informe solo la da en las notas, sin cifra etiquetada): es "
                    "una cifra más baja que el FCF normalizado.")
    assert years == (2024,) and rows[3].footnotes == rows[2].footnotes


def test_the_yields_fall_to_the_simple_ones_and_say_what_the_simple_fcf_is():
    rows = key_rows(analysis(**without(0, 1)))
    assert rows[2].label == "Rentabilidad FCF simple sobre VE ajustado (2023)"
    assert rows[3].label == "Rentabilidad FCF simple sobre VE conservador (2023)"
    (adjusted, years), = rows[2].footnotes
    assert adjusted == ("FCF simple = caja de las operaciones − capex total − principal de arrendamientos, "
                        "sin estimar el capex de mantenimiento: se muestra porque el FCF normalizado no "
                        "está disponible (falta «Depreciación del inmovilizado material» de {years}: el "
                        "informe solo la da en las notas, sin cifra etiquetada)")
    assert years == (2024,)
    (conservative, years), = rows[3].footnotes
    assert conservative == ("FCF simple antes de arrendamientos = caja de las operaciones − capex total, sin "
                            "estimar el capex de mantenimiento: se muestra porque el FCF normalizado no "
                            "está disponible (falta «Depreciación del inmovilizado material» de {years}: el "
                            "informe solo la da en las notas, sin cifra etiquetada)")
    assert years == (2024,)


def test_a_maintenance_capex_that_is_not_meaningful_falls_through():
    for culprit in MAINTENANCE_CHAIN:  # the first figure that was not meaningful is named in the reason
        reason = f"input_not_meaningful:{culprit}@2023(denominator<=0:revenue)"
        stuck = cell(None, reason=reason, status="not_meaningful")
        a = analysis(**{"yield.fcf_normalised_yield_adjusted": stuck})
        row = key_rows(a)[2]
        assert row.label == "Rentabilidad FCF normalizado con todo el capex sobre VE ajustado (2023)", culprit
        assert str(row.cell["value"]) == "0.06"
        (note, years), = row.footnotes
        assert note.startswith("FCF normalizado con todo el capex = el mismo cálculo"), culprit
        assert "no significativa: «Ingresos» es cero o negativo" in note and years == (2023,)


def test_a_denominator_that_is_not_meaningful_does_not_fall_through():
    for reason in ("input_not_meaningful:adjusted_ev(denominator<=0:adjusted_ev)",
                   "denominator<=0:adjusted_ev"):
        stuck = cell(None, reason=reason, status="not_meaningful")
        row = key_rows(analysis(**{"yield.fcf_normalised_yield_adjusted": stuck}))[2]
        assert row.cell is None and row.label == "Rentabilidad FCF normalizado sobre VE ajustado (2023)"
        assert row.footnotes == (("no significativa: el VE ajustado es cero o negativo", ()),)


def test_a_rule_of_another_figure_is_a_rule_and_a_gap_is_not():
    rule = cell(None, reason="input_not_meaningful:interest_paid@2025(denominator<=0:interest_paid)",
                status="not_meaningful")
    assert is_rule(rule) and not is_rule(gap()) and not is_rule(None) and not is_rule(cell("0.1"))
    assert not is_rule(cell(None, reason="input_not_meaningful:capex_floor@2023(non_positive_depreciation)",
                            status="not_meaningful"))
```

6. En `test_a_simple_yield_of_a_company_with_client_funds_carries_the_cash_flow_note`, sustituir su primera línea de cuerpo

```python
    a = analysis(**{"yield.fcf_yield_adjusted_last5": gap("missing_input:dep_ppe@2024(note_only)")})
    a["series"]["solidity"]["client_float"] = {"2023": cell("-1")}
```

por

```python
    a = analysis(**without(0, 1, only="adjusted"))
    a["series"]["solidity"]["client_float"] = {"2023": cell("-1")}
```

7. Justo después de esa función y antes de `def test_the_interest_cover_falls_back_to_the_paid_interest_with_its_note`, insertar las cuatro pruebas de la etiqueta, el rango y la nota de las cíclicas:

```python
def test_the_label_of_a_yield_names_the_fiscal_year_of_its_cell_and_the_last_year_when_it_has_none():
    a = analysis(**{"yield.fcf_normalised_yield_adjusted": year_cell("0.07", year=2022)})
    assert key_rows(a)[2].label == "Rentabilidad FCF normalizado sobre VE ajustado (2022)"
    fallen = key_rows(analysis(**without(0, only="adjusted")))[2]
    assert fallen.label == "Rentabilidad FCF normalizado con todo el capex sobre VE ajustado (2023)"
    empty = analysis(**{f"yield.{key}": gap() for key in ADJUSTED})
    assert key_rows(empty)[2].label == "Rentabilidad FCF normalizado sobre VE ajustado (2023)"


def test_the_yield_of_the_last_year_carries_the_range_beside_it_with_the_years_it_covers():
    low, high = ends("0.039", "0.072")
    a = analysis(**{"yield.fcf_normalised_yield_adjusted_range_low": low,
                    "yield.fcf_normalised_yield_adjusted_range_high": high})
    row = key_rows(a)[2]
    assert row.ends == (low, high) and key_rows(a)[3].ends == (None, None)  # the other row has none stored
    assert key_rows(analysis())[2].ends == (None, None)


def test_a_fallback_link_brings_its_own_range():
    low, high = ends("0.030", "0.050")
    a = analysis(**{**without(0, only="adjusted"),
                    "yield.fcf_normalised_total_capex_yield_adjusted_range_low": low,
                    "yield.fcf_normalised_total_capex_yield_adjusted_range_high": high})
    assert key_rows(a)[2].ends == (low, high)


def test_a_company_analysed_as_cyclical_says_so_on_the_rows_that_show_a_yield():
    note = ("Empresa analizada como cíclica: la rentabilidad es la de un solo ejercicio y el rango cubre los "
            "7 últimos.")
    assert kf.CYCLICAL_NOTE.format(n=7) == note
    a = analysis() | {"fcf_cash_means": {"judgement": {"window": 7, "lynch": None}}}
    rows = key_rows(a)
    assert rows[2].footnotes == rows[3].footnotes == ((note, ()),)
    assert all(r.footnotes == () for i, r in enumerate(rows) if i not in (2, 3))
    assert all(r.footnotes == () for r in key_rows(analysis()))  # no window, no note
    stuck = cell(None, reason="denominator<=0:adjusted_ev", status="not_meaningful")
    refused = analysis(**{"yield.fcf_normalised_yield_adjusted": stuck})
    refused["fcf_cash_means"] = {"judgement": {"window": 7, "lynch": None}}
    assert key_rows(refused)[2].cell is None and key_rows(refused)[2].footnotes[-1][0] != note
```

8. En la prueba de las dos rentabilidades sin precio, sustituir

```python
    rows = key_rows(analysis(**{"yield.fcf_yield_adjusted_last5": no_price,
                                "yield.fcf_yield_conservative_last5": no_price,
                                "yield.fcf_simple_yield_adjusted_last5": no_price,
                                "yield.fcf_simple_yield_conservative_last5": no_price}))
```

por

```python
    rows = key_rows(analysis(**{f"yield.{key}": no_price for key in (*ADJUSTED, *CONSERVATIVE)}))
```

9. En `test_the_cash_flow_note_speaks_of_any_year_and_the_roic_refusal_names_mark_c_before_funds`, sustituir

```python
    a = analysis(**{"yield.fcf_yield_adjusted_last5": gap("missing_input:dep_ppe@2024(note_only)")})
    a["fiscal_years"] = [2022, 2023]
```

por

```python
    a = analysis(**without(0, 1, only="adjusted"))
    a["fiscal_years"] = [2022, 2023]
```

10. En `test_the_texts_the_reader_sees_are_fixed` (el nombre es el de la prueba que contiene `assert kf.SIMPLE_FCF_NOTE == (`), sustituir

```python
                                  "el FCF del motor no está disponible ({why})")
    assert kf.SIMPLE_FCF_BEFORE_LEASES_NOTE == (
        "FCF simple antes de arrendamientos = caja de las operaciones − capex total, sin estimar el capex "
        "de mantenimiento: se muestra porque el FCF del motor no está disponible ({why})")
```

por

```python
                                  "el FCF de caja no está disponible ({why})")
    assert kf.SIMPLE_YEAR_NOTE == kf.SIMPLE_FCF_NOTE.replace("el FCF de caja", "el FCF normalizado")
    assert kf.TOTAL_CAPEX_NOTE == (
        "FCF normalizado con todo el capex = el mismo cálculo restando todo el capex en lugar del de "
        "mantenimiento, que no se puede estimar ({why}): es una cifra más baja que el FCF normalizado.")
    assert kf.CYCLICAL_NOTE == ("Empresa analizada como cíclica: la rentabilidad es la de un solo ejercicio "
                                "y el rango cubre los {n} últimos.")
    assert kf.SIMPLE_FCF_BEFORE_LEASES_NOTE == (
        "FCF simple antes de arrendamientos = caja de las operaciones − capex total, sin estimar el capex "
        "de mantenimiento: se muestra porque el FCF de caja no está disponible ({why})")
    assert kf.SIMPLE_YEAR_BEFORE_LEASES_NOTE == kf.SIMPLE_FCF_BEFORE_LEASES_NOTE.replace(
        "el FCF de caja", "el FCF normalizado")
```

11. En `tests/test_report_rows.py`, en la aserción de la nota de la tabla de mercado, sustituir `se muestra porque el FCF del motor no está disponible "` por `se muestra porque el FCF de caja no está disponible "` (es la única aparición del texto en ese fichero).

12. En `tests/test_report.py`, justo antes de `def test_the_summary_table_is_exactly_this_markdown():`, insertar el análisis de la primera página (`analysis_stub` no cambia: la tabla de mercado sigue leyéndolo con las claves de caja de hoy):

```python
def summary_stub(last=2023):
    """The analysis of the first page: the yield of the last fiscal year over each EV with the range of the
    last five years beside the adjusted one. The yields of the market table stay as ``analysis_stub`` has
    them."""
    stub = analysis_stub(last)
    years = list(range(last - 4, last + 1))
    stub["market"]["yields"] |= {
        "fcf_normalised_yield_adjusted": cell("0.0725", "Q") | {
            "detail": {"fiscal_year": last, "years_used": [last]}},
        "fcf_normalised_yield_adjusted_range_low": cell("0.039", "Q") | {
            "detail": {"fiscal_year": years[0], "years_used": years}},
        "fcf_normalised_yield_adjusted_range_high": cell("0.0725", "Q") | {
            "detail": {"fiscal_year": last, "years_used": years}},
        "fcf_normalised_yield_conservative": cell(None, reason="insufficient_history:eps_cagr10")}
    return stub
```

13. En `tests/test_report.py`, cambiar a `summary_stub` las cuatro pruebas de la primera página y sus textos:
   - `test_the_summary_table_is_exactly_this_markdown`: `assert summary_figures(analysis_stub()) == "\n".join([` pasa a `assert summary_figures(summary_stub()) == "\n".join([`, y las dos filas

```python
        "| Rentabilidad FCF sobre VE ajustado (5 años) | 7,3 % Q |",
        "| Rentabilidad FCF sobre VE conservador (5 años) | — [1] |",
```

pasan a

```python
        "| Rentabilidad FCF normalizado sobre VE ajustado (2023) | 7,3 % Q (entre 3,9 % Q y 7,3 % Q en "
        "2019-2023) |",
        "| Rentabilidad FCF normalizado sobre VE conservador (2023) | — [1] |",
```

   - La prueba de las dos rentabilidades sin precio (la que construye `no_price`): el diccionario de claves

```python
    stub["market"]["yields"] = {key: no_price for key in (
        "fcf_yield_adjusted_last5", "fcf_yield_conservative_last5", "fcf_simple_yield_adjusted_last5",
        "fcf_simple_yield_conservative_last5")}
    text = summary_figures(stub)
    assert "| Rentabilidad FCF sobre VE ajustado (5 años) | — [1] |" in text
    assert "| Rentabilidad FCF sobre VE conservador (5 años) | — [1] |" in text
```

pasa a

```python
    stub["market"]["yields"] = {key: no_price for key in (
        "fcf_normalised_yield_adjusted", "fcf_normalised_total_capex_yield_adjusted",
        "fcf_simple_yield_adjusted_year", "fcf_normalised_yield_conservative",
        "fcf_normalised_total_capex_yield_conservative", "fcf_simple_yield_conservative_year")}
    text = summary_figures(stub)
    assert "| Rentabilidad FCF normalizado sobre VE ajustado (2023) | — [1] |" in text
    assert "| Rentabilidad FCF normalizado sobre VE conservador (2023) | — [1] |" in text
```

   - `test_the_summary_notes_asc_606_when_one_figure_draws_on_years_across_the_adoption`: su primera línea `analysis = analysis_stub()` pasa a `analysis = summary_stub()`.
   - `test_the_summary_with_every_figure_shows_each_one_in_its_kind`: las dos primeras líneas

```python
    analysis = analysis_stub()
    analysis["market"]["yields"]["fcf_yield_conservative_last5"] = cell("0.0611", "Q")
```

pasan a

```python
    analysis = summary_stub()
    analysis["market"]["yields"]["fcf_normalised_yield_conservative"] = cell("0.0611", "Q")
```

     y las dos filas

```python
        "| Rentabilidad FCF sobre VE ajustado (5 años) | 7,3 % Q |",
        "| Rentabilidad FCF sobre VE conservador (5 años) | 6,1 % Q |",
```

     pasan a

```python
        "| Rentabilidad FCF normalizado sobre VE ajustado (2023) | 7,3 % Q (entre 3,9 % Q y 7,3 % Q en "
        "2019-2023) |",
        "| Rentabilidad FCF normalizado sobre VE conservador (2023) | 6,1 % Q |",
```

14. En `tests/test_report.py`, en `summary_world`, justo debajo de `analysis["latest_balance"] = {"fiscal_year": 2023}`, añadir

```python
    analysis["market"]["yields"]["fcf_normalised_yield_adjusted"] = cell("0.05", "Q") | {
        "detail": {"fiscal_year": 2023, "years_used": [2023]}}
```

y en `test_the_summary_notes_come_in_this_order_price_asc_606`, la línea

```python
    analysis["market"]["yields"]["fcf_yield_adjusted_last5"]["detail"]["years_used"] = [2017, 2023]
```

pasa a

```python
    analysis["market"]["yields"]["fcf_normalised_yield_adjusted"]["detail"]["years_used"] = [2017, 2023]
```

15. En `tests/test_basis_labels.py`:
   - En el bloque `from test_report import (...)`, añadir `summary_stub,` justo después de `metrics_stub,`.
   - En `summary_world`, la primera línea `stub = analysis_stub()` pasa a `stub = summary_stub()`, y el diccionario de `own_cash`

```python
    stub["market"]["own_cash"] = {"fiscal_year": 2023, "entry": dict(ENTRY), "yields": {
        "fcf_yield_adjusted_own_cash_last5": cell("0.09", "P½J"),
        "fcf_yield_conservative_own_cash_last5": gap}}
```

pasa a

```python
    stub["market"]["own_cash"] = {"fiscal_year": 2023, "entry": dict(ENTRY), "yields": {
        "fcf_normalised_yield_adjusted_own_cash": cell("0.09", "P½J") | {
            "detail": {"fiscal_year": 2023, "years_used": [2023]}},
        "fcf_normalised_yield_conservative_own_cash": gap}}
```

   - En la prueba de las etiquetas de las ocho filas, las cuatro etiquetas de rentabilidad pasan a

```python
        "Rentabilidad FCF normalizado sobre VE ajustado (2023) (toda la caja)",
        "Rentabilidad FCF normalizado sobre VE ajustado (2023) (solo caja propia)",
        "Rentabilidad FCF normalizado sobre VE conservador (2023) (toda la caja)",
        "Rentabilidad FCF normalizado sobre VE conservador (2023) (solo caja propia)",
```

   - Sustituir la función `test_an_own_yield_falls_back_to_the_simple_one_with_the_cash_flow_note` entera por:

```python
def test_an_own_yield_falls_through_to_the_simple_one_of_the_year_with_the_cash_flow_note():
    analysis = key_analysis()
    analysis["series"]["solidity"]["client_float"] = {"2023": key_cell("-5")}
    analysis["series"]["solidity"]["net_debt_own_cash_ebit"] = {"2023": key_cell("-2.3", "P½J")}
    gap = key_cell(None, reason="insufficient_history:eps_cagr10")
    analysis["market"]["own_cash"] = {"fiscal_year": 2023, "entry": dict(ENTRY), "yields": {
        "fcf_normalised_yield_adjusted_own_cash": gap,
        "fcf_normalised_total_capex_yield_adjusted_own_cash": gap,
        "fcf_simple_yield_adjusted_own_cash_year": key_cell("0.097", "P½J") | {
            "detail": {"fiscal_year": 2023, "years_used": [2023]}},
        "fcf_normalised_yield_conservative_own_cash": key_cell("0.08", "P½J")}}
    rows = key_rows(analysis)
    assert len(rows) == 11
    twin = rows[3]
    assert twin.label == "Rentabilidad FCF simple sobre VE ajustado (2023) (solo caja propia)"
    assert kf.CFO_CLIENT_FUNDS_NOTE in [text for text, _ in twin.footnotes]
    assert rows[2].label == "Rentabilidad FCF normalizado sobre VE ajustado (2023) (toda la caja)"
    assert [r.label for r in key_rows(key_analysis())] == [
        "ROCE medio (5 años)", "ROIC medio (5 años)", "Rentabilidad FCF normalizado sobre VE ajustado (2023)",
        "Rentabilidad FCF normalizado sobre VE conservador (2023)", "Deuda financiera neta / EBIT",
        "Cobertura de intereses", "Ventas, CAGR 10 años", "BPA diluido, CAGR 10 años"]
```

16. Crear `tests/test_summary_fcf.py`:

```python
"""The yields of the first page: the figure of the last year, its range, the fixed footnotes and the
warning when the cash FCF and the normalised FCF are apart."""

from decimal import Decimal

from test_report import ASC606_LINE, cell, summary_stub, summary_world

from valor.keyfigures import CFO_CLIENT_FUNDS_NOTE
from valor.report import CONTRAST_WARNING, Notes, contrast_warning, range_suffix, summary_figures

D = Decimal
M = 1_000_000


def year_cell(value, mark="Q", year=2023):
    return cell(value, mark) | {"detail": {"fiscal_year": year, "years_used": [year]}}


def end(value, year, years, mark="Q"):
    return cell(value, mark) | {"detail": {"fiscal_year": year, "years_used": years}}


def row(text, label):
    return next(line for line in text.splitlines() if line.startswith(f"| {label} |"))


def window(years, cash, normalised, ratio):
    return {"years": years, "cash": cell(cash * M), "normalised": cell(normalised * M),
            "ratio": cell(ratio) if ratio is not None else cell(None, reason="denominator<=0:fcf_normalised")}


def block(pair="cash_vs_normalised", shown="last5", apart=True, ratio="0.89"):
    return {"pair": pair, "apart": apart, "shown": shown,
            "last5": window([2019, 2020, 2021, 2022, 2023], 790, 890, ratio and D(ratio)),
            "last3": window([2021, 2022, 2023], 474, 564, D("0.84"))}


def test_the_range_is_written_after_the_figure_with_the_ends_their_marks_and_the_years_it_covers():
    used = [2019, 2020, 2021, 2022, 2023]
    ends = (end("0.039", 2019, used), end("0.0725", 2023, used))
    assert range_suffix(ends, Notes(None)) == " (entre 3,9 % Q y 7,3 % Q en 2019-2023)"
    gapped = (end("0.039", 2019, [2019, 2021, 2022]), end("0.0725", 2023, [2019, 2021, 2022]))
    assert range_suffix(gapped, Notes(None)).endswith(" en 2019, 2021-2022)")  # a gap is never hidden


def test_a_judged_range_keeps_its_mark_and_a_range_without_both_ends_is_not_written():
    judged = (end("0.03", 2018, [2018, 2023], "QJ"), end("0.08", 2023, [2018, 2023], "QJ"))
    assert range_suffix(judged, Notes(None)) == " (entre 3,0 % QJ y 8,0 % QJ en 2018, 2023)"
    no_high = cell(None, reason="insufficient_history:needs_3_meaningful_years")
    low_only = (end("0.03", 2018, [2018, 2023]), no_high)
    assert range_suffix(low_only, Notes(None)) == "" and range_suffix(None, Notes(None)) == ""
    assert range_suffix((None, None), Notes(None)) == ""


def test_the_range_of_a_link_that_falls_through_is_the_range_of_that_link():
    stub = summary_stub()
    stub["market"]["yields"] |= {
        "fcf_normalised_yield_adjusted": cell(None, reason="missing_input:dep_ppe@2023(note_only)"),
        "fcf_normalised_total_capex_yield_adjusted": year_cell("0.05"),
        "fcf_normalised_total_capex_yield_adjusted_range_low": end("0.04", 2020, [2019, 2020, 2021]),
        "fcf_normalised_total_capex_yield_adjusted_range_high": end("0.06", 2021, [2019, 2020, 2021])}
    label = "Rentabilidad FCF normalizado con todo el capex sobre VE ajustado (2023)"
    line = row(summary_figures(stub), label)
    assert "5,0 % Q (entre 4,0 % Q y 6,0 % Q en 2019-2021) [1]" in line


def test_a_company_analysed_as_cyclical_carries_the_fixed_footnote_on_both_yield_rows():
    stub = summary_stub()
    stub["fcf_cash_means"] = {"judgement": {"window": 7, "lynch": None}}
    stub["market"]["yields"]["fcf_normalised_yield_conservative"] = year_cell("0.06")
    text = summary_figures(stub)
    note = ("Empresa analizada como cíclica: la rentabilidad es la de un solo ejercicio y el rango cubre los "
            "7 últimos.")
    assert f"- [1] {note}\n" in text
    assert row(text, "Rentabilidad FCF normalizado sobre VE ajustado (2023)").endswith("en 2019-2023) [1] |")
    assert row(text, "Rentabilidad FCF normalizado sobre VE conservador (2023)").endswith("6,0 % Q [1] |")
    assert "Empresa analizada como cíclica" not in summary_figures(summary_stub())


def test_the_warning_names_the_two_figures_the_window_and_what_to_look_at_when_they_are_apart():
    stub = summary_stub() | {"fcf_contrast": block()}
    text = summary_figures(stub)
    assert ("\n- Aviso: en 2019-2023 el FCF de caja suma 790,0 M USD y el FCF normalizado 890,0 M USD "
            "(89 %). El FCF normalizado parte del beneficio contable; una diferencia así pide mirar el "
            "capital circulante, la retribución en acciones y los impuestos diferidos.\n") in text
    assert contrast_warning(stub) == [CONTRAST_WARNING.format(
        line="en 2019-2023 el FCF de caja suma 790,0 M USD y el FCF normalizado 890,0 M USD (89 %).")]


def test_the_years_of_the_range_reach_the_asc_606_note():
    stub = summary_world()
    assert ASC606_LINE not in summary_figures(stub)
    used = [2017, 2018, 2019, 2020, 2021]
    stub["market"]["yields"] |= {
        "fcf_normalised_yield_adjusted_range_low": end("0.03", 2017, used),
        "fcf_normalised_yield_adjusted_range_high": end("0.08", 2021, used)}
    assert ASC606_LINE in summary_figures(stub)


def test_the_warning_is_on_the_window_the_contrast_says_to_show():
    stub = summary_stub() | {"fcf_contrast": block(shown="last3")}
    assert "Aviso: en 2021-2023 el FCF de caja suma 474,0 M USD y el FCF normalizado 564,0 M USD (84 %)." in (
        summary_figures(stub))


def test_the_second_pair_names_its_figures_and_a_ratio_that_means_nothing_has_no_percentage():
    stub = summary_stub() | {"fcf_contrast": block(pair="simple_vs_total_capex", ratio=None)}
    line, = contrast_warning(stub)
    assert line.startswith("Aviso: en 2019-2023 el FCF simple suma 790,0 M USD y el FCF normalizado con todo "
                           "el capex 890,0 M USD. El FCF normalizado parte del beneficio contable;")
    assert "%" not in line


def test_there_is_no_warning_when_the_figures_agree_or_there_is_no_contrast():
    assert contrast_warning(summary_stub() | {"fcf_contrast": block(apart=False)}) == []
    assert contrast_warning(summary_stub() | {"fcf_contrast": None}) == []
    assert contrast_warning(summary_stub()) == []
    assert "Aviso" not in summary_figures(summary_stub() | {"fcf_contrast": block(apart=False)})


def test_a_company_with_client_funds_ends_the_warning_with_the_sentence_on_the_cash_from_operations():
    stub = summary_stub() | {"fcf_contrast": block()}
    stub["series"]["solidity"] = {**stub["series"]["solidity"], "client_float": {"2023": cell(-5)}}
    line, = contrast_warning(stub)
    assert line.endswith(f"los impuestos diferidos. {CFO_CLIENT_FUNDS_NOTE}.")
    assert CFO_CLIENT_FUNDS_NOTE not in contrast_warning(summary_stub() | {"fcf_contrast": block()})[0]


def test_the_warning_comes_after_the_price_line_and_before_the_asc_606_note():
    stub = summary_world() | {"fcf_contrast": block()}
    stub["market"]["yields"]["fcf_normalised_yield_adjusted"]["detail"]["years_used"] = [2017, 2023]
    lines = [x for x in summary_figures(stub).splitlines() if x.startswith("- ") and not x.startswith("- [")]
    assert [x.split(":")[0].split(" (")[0] for x in lines] == ["- Precio", "- Aviso", "- ASC 606"]
```

17. En `tests/test_report_cli.py`, en `test_report_tables_takes_the_options_of_metrics_and_graham`, la nota al pie de la historia corta ya no es la séptima: la primera página tiene ahora la nota fija de la cifra de un solo año y su número cambia. Quitar el número de la aserción. Sustituir

```python
    assert ("- [7] no hay cuentas de 2011: la historia guardada es más corta; no se usa Ventas, CAGR 5 "
```

por

```python
    assert ("no hay cuentas de 2011: la historia guardada es más corta; no se usa Ventas, CAGR 5 "
```

(las dos líneas siguientes no cambian). La aserción sigue probando el texto de la nota y que sale en la primera página; lo que ya no fija es su posición.

18. **Tras el Plan 8, Task 16**: en `tests/test_pluxee_note.py` (los pins de Pluxee de la primera página, creados por esa tarea). La primera página de Pluxee ya no enseña la rentabilidad simple de tres años: el primer eslabón (`fcf_normalised`) no tiene cifra porque `dep_ppe` es `note_only`, así que el motivo señala la cadena del capex de mantenimiento, y la fila cae al segundo (`fcf_normalised_total_capex`, el de todo el capex). La cifra es la de un solo ejercicio, el último, y las etiquetas llevan ese ejercicio. Cuatro cambios, todos localizados por el texto citado:

    a. Justo debajo de la línea `FLOW, FLOW_BEFORE = D(sum(SIMPLE.values())) / 3, D(sum(BEFORE_LEASES.values())) / 3  # 344.333 and 357.333` sustituir esa línea por

```python
# The first page now shows the normalised FCF of the last year with the whole capex (A2, Task 13), by hand
# from the 2026 statements: profit 191, D&A 128 (it already holds the impairments), a gain on disposal of 2
# (the cash-flow adjustment is -2), lease principal 16, capex 99; the conservative EV pairs with the
# figure before leases.
FLOW = D(191 + 128 - 2 - PRINCIPAL[2026] - CAPEX[2026])  # 202
FLOW_BEFORE = FLOW + PRINCIPAL[2026]                     # 218
```

(`SIMPLE` y `BEFORE_LEASES`, las dos líneas de encima, se quedan: la primera prueba sigue fijando la cifra simple, que es la del contraste.)

    b. En `test_the_hand_arithmetic_of_the_pins_is_what_the_comments_say`, sustituir `({"whole": "12,4 %", "own": "9,7 %"},` y `{"whole": "10,0 %", "own": "8,2 %"})` por `({"whole": "7,3 %", "own": "5,7 %"},` y `{"whole": "6,1 %", "own": "5,0 %"})` (`202 / 2776,80578`, `202 / 3534,80578`, `218 / 3582,80578` y `218 / 4340,80578`).

    c. En `WHOLE_ROWS` y en `OWN_ROWS`, las cuatro etiquetas de rentabilidad pasan de `"Rentabilidad FCF simple sobre VE ajustado (3 años)"` y `"Rentabilidad FCF simple sobre VE conservador (3 años)"` a `"Rentabilidad FCF normalizado con todo el capex sobre VE ajustado (2026)"` y `"Rentabilidad FCF normalizado con todo el capex sobre VE conservador (2026)"`. Los sufijos `+ WHOLE` y `+ OWN` se quedan donde están.

    d. En las dos pruebas que cuentan `kf.CFO_CLIENT_FUNDS_NOTE` (`test_the_summary_of_a_company_with_client_funds_and_no_own_cash` y `test_the_summary_with_an_own_cash_has_eleven_rows_with_the_twins_below_their_rows`), el recuento sigue siendo 1, pero ya no lo da el pie de las filas de rentabilidad (la cifra normalizada no sale de la caja de las operaciones): lo da la línea del aviso del contraste, porque Pluxee está separado (195 %). Cambiar el comentario `# two rows, one footnote (C2)` por `# the contrast warning says what the cash from operations holds (C2)` y el de las cuatro filas por lo mismo, y añadir tras cada recuento `assert any(kf.TOTAL_CAPEX_NOTE in note for note in notes)`.

19. **Tras el Plan 8, Task 16**: en `tests/test_sec_note_figures.py`. Sin precio guardado, las dos filas de rentabilidad de Apple, Coca-Cola, Walmart y Micron siguen en «—», pero su etiqueta nombra el último ejercicio guardado y no «(5 años)». Sustituir

```python
YIELDS = ["Rentabilidad FCF sobre VE ajustado (5 años)", "Rentabilidad FCF sobre VE conservador (5 años)"]


def rows(roce, roic, debt, cover, sales, eps, roic_label="ROIC medio (5 años)"):
    """The eight rows of the summary: the label of each and where its value cell starts."""
    return [("ROCE medio (5 años)", roce), (roic_label, roic), (YIELDS[0], NO_FIGURE), (YIELDS[1], NO_FIGURE),
```

por

```python
LAST = {"AAPL": 2025, "KO": 2025, "WMT": 2026, "MU": 2026}  # the last stored fiscal year of each company


def rows(ticker, roce, roic, debt, cover, sales, eps, roic_label="ROIC medio (5 años)"):
    """The eight rows of the summary: the label of each and where its value cell starts."""
    yields = [f"Rentabilidad FCF normalizado sobre VE ajustado ({LAST[ticker]})",
              f"Rentabilidad FCF normalizado sobre VE conservador ({LAST[ticker]})"]
    return [("ROCE medio (5 años)", roce), (roic_label, roic), (yields[0], NO_FIGURE), (yields[1], NO_FIGURE),
```

y las cuatro llamadas de `SUMMARY` ganan el ticker como primer argumento: `rows("AAPL", "58,7 % ✓", …)`, `rows("KO", "15,0 % ✓", …)`, `rows("WMT", "16,5 % ✓", …)` y `rows("MU", "21,5 % ✓", …)` (el resto de cada llamada no cambia). Nada más de ese fichero cambia: las cifras y las marcas de las demás filas son las de hoy y siguen siéndolo (si una cambia, es un efecto no querido de este plan y se arregla en el código).

20. Cualquier otra aserción de la suite que lea la etiqueta, la cifra o las notas de las dos filas de rentabilidad de la primera página (los ficheros que el Plan 8 añade tras esta tarea y lee el árbol, como `tests/test_no_raw_codes.py` sobre las notas de pie, o las pruebas de entrega) se corrige con el texto nuevo, no con una aserción más floja. `tests/test_no_raw_codes.py` falla si un pie nuevo lleva un código crudo: la nota `CYCLICAL_NOTE`, `TOTAL_CAPEX_NOTE` y las de la rentabilidad simple del año son frases fijas sin códigos, así que no debería fallar; si falla, el código crudo sale de un motivo que el registro no traduce y se arregla en `reasons.py`.

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_keyfigures.py tests/test_summary_fcf.py tests/test_report.py tests/test_basis_labels.py tests/test_report_rows.py -q 2>&1 | tail -15
```
Esperado: `tests/test_keyfigures.py` y `tests/test_summary_fcf.py` no se recogen (`ImportError: cannot import name 'MAINTENANCE_CHAIN' from 'valor.keyfigures'` y `cannot import name 'CONTRAST_WARNING' from 'valor.report'`), y fallan las pruebas de la primera página de `test_report.py` y `test_basis_labels.py` con las etiquetas «(5 años)» de hoy.

- [ ] **Step 3: La implementación**

En `src/valor/keyfigures.py`:

1. Sustituir las dos notas del FCF simple de hoy, que pasan a decir «el FCF de caja», y añadir detrás las nuevas. Las dos asignaciones actuales (`SIMPLE_FCF_NOTE = (...)` y `SIMPLE_FCF_BEFORE_LEASES_NOTE = (...)`, sin nada entre ellas y la línea `CFO_CLIENT_FUNDS_NOTE = ...`) se sustituyen por:

```python
SIMPLE_FCF_NOTE = ("FCF simple = caja de las operaciones − capex total − principal de arrendamientos, sin "
                   "estimar el capex de mantenimiento: se muestra porque el FCF de caja no está disponible "
                   "({why})")
SIMPLE_FCF_BEFORE_LEASES_NOTE = ("FCF simple antes de arrendamientos = caja de las operaciones − capex "
                                 "total, sin estimar el capex de mantenimiento: se muestra porque el FCF de "
                                 "caja no está disponible ({why})")
# The same two figures as the third link of the yields of the first page: there they stand in for the
# normalised FCF, not for the cash one
SIMPLE_YEAR_NOTE = ("FCF simple = caja de las operaciones − capex total − principal de arrendamientos, sin "
                    "estimar el capex de mantenimiento: se muestra porque el FCF normalizado no está "
                    "disponible ({why})")
SIMPLE_YEAR_BEFORE_LEASES_NOTE = ("FCF simple antes de arrendamientos = caja de las operaciones − capex "
                                  "total, sin estimar el capex de mantenimiento: se muestra porque el FCF "
                                  "normalizado no está disponible ({why})")
TOTAL_CAPEX_NOTE = ("FCF normalizado con todo el capex = el mismo cálculo restando todo el capex en lugar "
                    "del de mantenimiento, que no se puede estimar ({why}): es una cifra más baja que el "
                    "FCF normalizado.")
CYCLICAL_NOTE = ("Empresa analizada como cíclica: la rentabilidad es la de un solo ejercicio y el rango "
                 "cubre los {n} últimos.")
# The names a reason gives to the first figure that is not meaningful when the maintenance capex is the one:
# the estimate itself, its floor (a depreciation that is not positive) and its two growth parts
YIELD_ROW = "Rentabilidad FCF normalizado"
MAINTENANCE_CHAIN = ("maintenance_capex", "capex_floor", "growth_capex", "growth_capex_intangibles")
```

2. En el `dataclass` `Measure`, justo debajo de la línea `    refuse_with_funds: bool = False  # the single-year ROIC of a company with client funds`, añadir

```python
    ends: tuple[dict[str, Any] | None, dict[str, Any] | None] | None = None  # the range: (low, high)
```

3. En el `dataclass` `Choice`, justo debajo de la línea `    footnotes: tuple[tuple[str, tuple[int, ...]], ...] = ()  # (template with {years}, years)`, añadir

```python
    ends: tuple[dict[str, Any] | None, dict[str, Any] | None] | None = None  # the range of the cell shown
```

4. Justo antes de `def choose(`, insertar `is_rule`:

```python
def is_rule(cell: dict[str, Any] | None) -> bool:
    """A figure that is not meaningful by a rule of its own: it has no fallback. One that is not
    meaningful only because the maintenance capex is (its reason names the first figure that was not
    meaningful) is a gap of the estimate, and the twin with the whole capex may have a figure."""
    if (cell or {}).get("status") != Status.NOT_MEANINGFUL.value:
        return False
    culprit = re.match(r"input_not_meaningful:([a-z_]+)", str((cell or {}).get("reason") or ""))
    return culprit is None or culprit.group(1) not in MAINTENANCE_CHAIN
```

5. En `choose`, tres cambios:
   - `        return Choice(first.label, first.kind, first.cell)` (la línea que sigue a `    if has_value(first.cell):`) pasa a `        return Choice(first.label, first.kind, first.cell, ends=first.ends)`.
   - `    if (first.cell or {}).get("status") == Status.NOT_MEANINGFUL.value:  # a rule, not a gap` pasa a `    if is_rule(first.cell):  # a rule, not a gap`.
   - `        return Choice(fallback.label, fallback.kind, fallback.cell, tuple(notes))` pasa a `        return Choice(fallback.label, fallback.kind, fallback.cell, tuple(notes), fallback.ends)`.

6. Sustituir la función `key_rows` entera (desde `def key_rows(` hasta el final del fichero) por:

```python
def key_rows(analysis: dict[str, Any]) -> list[Choice]:
    """The rows of the key-figures table, in order, each one chosen from its measures."""
    last = str(analysis["latest_balance"]["fiscal_year"])
    series, avg = analysis.get("series") or {}, analysis.get("averages") or {}
    yields = (analysis.get("market") or {}).get("yields") or {}
    funds = has_client_funds(analysis)
    funds_last = has_client_funds(analysis, last)

    simple = (CFO_CLIENT_FUNDS_NOTE,) if funds else ()
    whole = WHOLE_CASH if funds else ""
    own = (analysis.get("market") or {}).get("own_cash") or {}
    own_yields = own.get("yields") or {}

    def year(group: str, key: str) -> dict[str, Any] | None:
        return ((series.get(group) or {}).get(key) or {}).get(last)

    def mean(name: str, base: str) -> Measure:
        cell = (avg.get(name) or {}).get("last5")
        return Measure(window_label(base, "last5", cell), cell, "pct")

    def yield_(key: str, base: str, source: dict[str, Any] = yields, **more: Any) -> Measure:
        """A yield of the last fiscal year, with the fiscal year in its label and its range beside it."""
        cell = source.get(key)
        fiscal = ((cell or {}).get("detail") or {}).get("fiscal_year") if has_value(cell) else None
        low, high = source.get(f"{key}_range_low"), source.get(f"{key}_range_high")
        return Measure(f"{base} ({fiscal or last})", cell, "pct", ends=(low, high), **more)

    def chain(source: dict[str, Any], tag: str, ev: str, suffix: str = "",
              extra: tuple[str, ...] = simple) -> list[Measure]:
        """The three links of a yield row: the normalised FCF, the same with the whole capex, the simple
        FCF of the year. ``tag`` is the EV in the key, ``ev`` its name in the label."""
        simple_note = SIMPLE_YEAR_NOTE if tag == "adjusted" else SIMPLE_YEAR_BEFORE_LEASES_NOTE
        return [yield_(f"fcf_normalised_yield_{tag}{suffix}", f"Rentabilidad FCF normalizado sobre VE {ev}",
                       source),
                yield_(f"fcf_normalised_total_capex_yield_{tag}{suffix}",
                       f"Rentabilidad FCF normalizado con todo el capex sobre VE {ev}", source,
                       note=TOTAL_CAPEX_NOTE),
                yield_(f"fcf_simple_yield_{tag}{suffix}_year", f"Rentabilidad FCF simple sobre VE {ev}",
                       source, note=simple_note, extra=extra)]

    def growth(name: str, base: str) -> list[Measure]:
        return [Measure(f"{base}, CAGR {n} años", year("growth", f"{name}_cagr{n}"), "pct",
                        note=FEWER_YEARS_NOTE if n != 10 else None, n=n) for n in (10, 5, 3)]

    plan: list[tuple[list[Measure], str]] = [
        ([mean("roce", "ROCE medio"),
          Measure(f"ROCE (ejercicio {last})", year("returns", "roce"), "pct")], ""),
        ([mean("roic", "ROIC medio"),
          Measure(f"ROIC (ejercicio {last})", year("returns", "roic"), "pct", refuse_with_funds=True)],
         whole),
        (chain(yields, "adjusted", "ajustado"), whole),
        (chain(yields, "conservative", "conservador"), whole),
        ([Measure("Deuda financiera neta / EBIT", year("solidity", "net_debt_ebit"), "net_times")], whole),
        ([Measure("Cobertura de intereses", year("solidity", "interest_cover"), "times"),
          Measure("Cobertura de intereses (sobre intereses pagados)",
                  year("solidity", "interest_cover_paid"), "times", note=INTEREST_PAID_NOTE)], ""),
        (growth("revenue", "Ventas"), ""),
        (growth("eps_diluted", "BPA diluido"), ""),
    ]
    if own:  # the second basis: a twin right below each row that depends on the cash
        owned = (CFO_CLIENT_FUNDS_NOTE,)
        twin_adjusted = (chain(own_yields, "adjusted", "ajustado", "_own_cash", owned), OWN_CASH_ONLY)
        twin_conservative = (chain(own_yields, "conservative", "conservador", "_own_cash", owned),
                             OWN_CASH_ONLY)
        twin_debt = ([Measure("Deuda financiera neta / EBIT", year("solidity", "net_debt_own_cash_ebit"),
                              "net_times")], OWN_CASH_ONLY)
        plan = [*plan[:3], twin_adjusted, plan[3], twin_conservative, plan[4], twin_debt, *plan[5:]]
    first_year = first_stored_year(analysis)
    judged = (analysis.get("fcf_cash_means") or {}).get("judgement") or {}
    window = judged.get("window")  # a cyclical: the range runs over the last N years
    rows = []
    for measures, suffix in plan:
        choice = choose(measures, client_funds=funds_last, first_year=first_year)
        if window and has_value(choice.cell) and measures[0].label.startswith(YIELD_ROW):
            choice = replace(choice, footnotes=(*choice.footnotes, (CYCLICAL_NOTE.format(n=window), ())))
        rows.append(replace(choice, label=choice.label + suffix))
    return rows
```

En `src/valor/report.py`:

7. Justo antes de `def summary_figures(analysis: dict[str, Any]) -> str:`, insertar:

```python
CONTRAST_WARNING = ("Aviso: {line} El FCF normalizado parte del beneficio contable; una diferencia así pide "
                    "mirar el capital circulante, la retribución en acciones y los impuestos diferidos.")


def contrast_warning(analysis: dict[str, Any]) -> list[str]:
    """Under the key figures, when the cash FCF and the normalised FCF are apart: the line of the contrast
    (on the window it says to show) and what to look at. A company with client funds adds that the cash
    from operations holds their change."""
    block = analysis.get("fcf_contrast")
    if not block or not block.get("apart"):
        return []
    line = contrast_line(analysis)[0]
    text = CONTRAST_WARNING.format(line=line[0].lower() + line[1:])
    return [f"{text} {CFO_CLIENT_FUNDS_NOTE}."] if has_client_funds(analysis) else [text]


def range_suffix(ends: tuple[dict[str, Any] | None, dict[str, Any] | None] | None, notes: Notes) -> str:
    """«(entre 3,9 % y 7,2 % en 2019-2023)» after the yield of the last year; nothing when the range has no
    two ends with a figure."""
    low, high = ends or (None, None)
    if not (has_value(low) and has_value(high)):
        return ""
    years = year_ranges((low.get("detail") or {}).get("years_used") or [])
    return f" (entre {figure(low, 'pct', notes)} y {figure(high, 'pct', notes)} en {years})"
```

   Tras el Plan 8, Task 13, el bloque que empieza con el comentario `# ---- the summary figures` ya existe: la inserción va debajo de ese comentario y de lo que la Task 11 puso encima (`CONTRAST_NAMES`, `CONTRAST_LINE`, `contrast_line`).

8. En `summary_figures`, tres cambios:
   - Justo antes de la línea `        text += "".join(f" [{notes.ref(template, years)}]" for template, years in choice.footnotes)`, añadir la línea `        text += range_suffix(choice.ends, notes)`.
   - `    years = set().union(*(cell_years(c.cell) for c in choices))` pasa a `    years = set().union(*(cell_years(c.cell) | cell_years((c.ends or (None, None))[0]) for c in choices))`.
   - Las dos líneas `    extra = [*_short_price_line(analysis), *_pending_line(analysis), *basis_extra(years, analysis),` y `             *client_funds_notes(analysis)]` pasan a:

```python
    extra = [*_short_price_line(analysis), *_pending_line(analysis), *contrast_warning(analysis),
             *basis_extra(years, analysis),
             *client_funds_notes(analysis)]
```

- [ ] **Step 4: Filas de mutación**

`tools/mutations.toml` solo se añade. Cuatro filas de la Task 6 del Plan 8 (`p8-5` y `p8-6`, en `keyfigures.py` y `report.py`) tienen un `old` que esta tarea reescribe: `if (first.cell or {}).get("status") == Status.NOT_MEANINGFUL.value:  # a rule, not a gap`, `return Choice(first.label, first.kind, first.cell)`, la línea `extra = [...]` del resumen con `_pending_line` y la frase «el FCF del motor no está disponible». No se editan: quedan `BROKEN` por diseño y las cuatro filas de abajo, con `task = "p9-13"` y la misma nota y las mismas pruebas, cubren lo mismo sobre el código nuevo (tabla del pre-flight).

Filas nuevas, al final del fichero (las cuatro primeras sustituyen a las del Plan 8):

```toml
[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''    if is_rule(first.cell):  # a rule, not a gap'''
new = '''    if (first.cell or {}).get("status") == "never":  # a rule, not a gap'''
tests = ["tests/test_keyfigures.py"]
note = "a not-meaningful preferred measure falls back"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''    if has_value(first.cell):
        return Choice(first.label, first.kind, first.cell, ends=first.ends)'''
new = '''    if has_value(first.cell) and "C" not in split_mark(str(first.cell.get("mark") or "")):
        return Choice(first.label, first.kind, first.cell, ends=first.ends)'''
tests = ["tests/test_keyfigures.py"]
note = "a preferred measure with mark C is refused instead of shown as today"

[[mutation]]
task = "p9-13"
file = "src/valor/report.py"
old = '''    extra = [*_short_price_line(analysis), *_pending_line(analysis), *contrast_warning(analysis),'''
new = '''    extra = [*_short_price_line(analysis), *contrast_warning(analysis),'''
tests = ["tests/test_report_rows.py"]
note = "the summary drops the pending-filing line"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''"estimar el capex de mantenimiento: se muestra porque el FCF de caja no está disponible "'''
new = '''"estimar el capex de mantenimiento: se usa porque el FCF de caja no está disponible "'''
tests = ["tests/test_keyfigures.py"]
note = "the simple FCF note says «se usa» of a figure the summary may refuse"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''    return culprit is None or culprit.group(1) not in MAINTENANCE_CHAIN'''
new = '''    return True'''
tests = ["tests/test_keyfigures.py"]
note = "a yield that is not meaningful only because of the maintenance capex does not fall through"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''MAINTENANCE_CHAIN = ("maintenance_capex", "capex_floor", "growth_capex", "growth_capex_intangibles")'''
new = '''MAINTENANCE_CHAIN = ("maintenance_capex", "growth_capex", "growth_capex_intangibles")'''
tests = ["tests/test_keyfigures.py"]
note = "a depreciation that is not positive is a rule and not a gap of the estimate"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''    if (cell or {}).get("status") != Status.NOT_MEANINGFUL.value:
        return False'''
new = '''    if (cell or {}).get("status") != Status.NOT_MEANINGFUL.value:
        return True'''
tests = ["tests/test_keyfigures.py"]
note = "a gap or a figure counts as a rule"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''        return Measure(f"{base} ({fiscal or last})", cell, "pct", ends=(low, high), **more)'''
new = '''        return Measure(f"{base} ({fiscal or last})", cell, "pct", ends=None, **more)'''
tests = ["tests/test_keyfigures.py"]
note = "the yield of the first page has no range"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''        return Measure(f"{base} ({fiscal or last})", cell, "pct", ends=(low, high), **more)'''
new = '''        return Measure(f"{base} ({last})", cell, "pct", ends=(low, high), **more)'''
tests = ["tests/test_keyfigures.py"]
note = "the label of a yield names the last year and not the year of its cell"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''        return Choice(fallback.label, fallback.kind, fallback.cell, tuple(notes), fallback.ends)'''
new = '''        return Choice(fallback.label, fallback.kind, fallback.cell, tuple(notes))'''
tests = ["tests/test_keyfigures.py"]
note = "a link that falls through loses its range"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''                yield_(f"fcf_normalised_total_capex_yield_{tag}{suffix}",'''
new = '''                yield_(f"fcf_normalised_yield_{tag}{suffix}",'''
tests = ["tests/test_keyfigures.py"]
note = "the second link is the first one again"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''                       note=TOTAL_CAPEX_NOTE),'''
new = '''                       note=None),'''
tests = ["tests/test_keyfigures.py"]
note = "the whole-capex link does not say what it is"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''        simple_note = SIMPLE_YEAR_NOTE if tag == "adjusted" else SIMPLE_YEAR_BEFORE_LEASES_NOTE'''
new = '''        simple_note = SIMPLE_FCF_NOTE if tag == "adjusted" else SIMPLE_FCF_BEFORE_LEASES_NOTE'''
tests = ["tests/test_keyfigures.py"]
note = "the simple link says it stands in for the cash FCF"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''        if window and has_value(choice.cell) and measures[0].label.startswith(YIELD_ROW):'''
new = '''        if window and measures[0].label.startswith(YIELD_ROW):'''
tests = ["tests/test_keyfigures.py"]
note = "a yield row that shows no figure carries the note of the cyclical window"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''        if window and has_value(choice.cell) and measures[0].label.startswith(YIELD_ROW):'''
new = '''        if window and has_value(choice.cell):'''
tests = ["tests/test_keyfigures.py"]
note = "every row carries the note of the cyclical window"

[[mutation]]
task = "p9-13"
file = "src/valor/keyfigures.py"
old = '''    window = judged.get("window")  # a cyclical: the range runs over the last N years'''
new = '''    window = judged.get("lynch")  # a cyclical: the range runs over the last N years'''
tests = ["tests/test_keyfigures.py"]
note = "the cyclical note reads another field of the judgement"

[[mutation]]
task = "p9-13"
file = "src/valor/report.py"
old = '''        text += range_suffix(choice.ends, notes)'''
new = '''        text += ""'''
tests = ["tests/test_report.py"]
note = "the first page does not write the range"

[[mutation]]
task = "p9-13"
file = "src/valor/report.py"
old = '''    if not (has_value(low) and has_value(high)):
        return ""'''
new = '''    if not (has_value(low) or has_value(high)):
        return ""'''
tests = ["tests/test_summary_fcf.py"]
note = "a range with one end is written"

[[mutation]]
task = "p9-13"
file = "src/valor/report.py"
old = '''    return f" (entre {figure(low, 'pct', notes)} y {figure(high, 'pct', notes)} en {years})"'''
new = '''    return f" (entre {figure(high, 'pct', notes)} y {figure(low, 'pct', notes)} en {years})"'''
tests = ["tests/test_report.py", "tests/test_summary_fcf.py"]
note = "the range is written from the high end to the low end"

[[mutation]]
task = "p9-13"
file = "src/valor/report.py"
old = '''    years = set().union(*(cell_years(c.cell) | cell_years((c.ends or (None, None))[0]) for c in choices))'''
new = '''    years = set().union(*(cell_years(c.cell) for c in choices))'''
tests = ["tests/test_summary_fcf.py"]
note = "the years of the range do not reach the ASC 606 note"

[[mutation]]
task = "p9-13"
file = "src/valor/report.py"
old = '''    if not block or not block.get("apart"):
        return []
    line = contrast_line(analysis)[0]'''
new = '''    if not block:
        return []
    line = contrast_line(analysis)[0]'''
tests = ["tests/test_summary_fcf.py"]
note = "the warning is written when the figures agree"

[[mutation]]
task = "p9-13"
file = "src/valor/report.py"
old = '''    text = CONTRAST_WARNING.format(line=line[0].lower() + line[1:])'''
new = '''    text = CONTRAST_WARNING.format(line=line)'''
tests = ["tests/test_summary_fcf.py"]
note = "the warning starts a sentence in the middle of one"

[[mutation]]
task = "p9-13"
file = "src/valor/report.py"
old = '''    return [f"{text} {CFO_CLIENT_FUNDS_NOTE}."] if has_client_funds(analysis) else [text]'''
new = '''    return [text]'''
tests = ["tests/test_summary_fcf.py"]
note = "the warning of a company with client funds does not say the cash from operations holds their change"

[[mutation]]
task = "p9-13"
file = "src/valor/report.py"
old = '''    extra = [*_short_price_line(analysis), *_pending_line(analysis), *contrast_warning(analysis),'''
new = '''    extra = [*_short_price_line(analysis), *_pending_line(analysis),'''
tests = ["tests/test_summary_fcf.py"]
note = "the first page has no warning"
```

- [ ] **Step 5: Los dos guardias del Plan 8 sobre las tablas y la primera página**

Antes de la suite entera, las tres pruebas del Plan 8 que leen el texto de las tablas de Pluxee y de las cuatro empresas de la SEC (el implementador las corre aquí aunque ninguna se edite en esta tarea; esta tarea corrige los pins de los otros dos, y el guardia de celdas recorre las notas de pie nuevas):

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_no_raw_codes.py tests/test_pluxee_note.py tests/test_sec_note_figures.py -q 2>&1 | tail -8
```
Esperado: todo verde. `tests/test_no_raw_codes.py` falla si una celda de cualquier tabla (salvo la columna «Código» de `unknowns` y los nombres de concepto de `identity` y `overrides`) o un pie lleva una palabra con guion bajo, un id `línea@año` o un concepto con prefijo de taxonomía; `tests/test_pluxee_note.py::test_every_cash_row_of_the_market_and_solidity_tables_names_its_basis` falla si una fila de la tabla de mercado o de solidez que depende de la caja no termina en «(toda la caja)» o «(solo caja propia)» y no está en `NO_BASIS`. Si falla uno de los dos por un texto de esta tarea, se arregla el texto (una frase del registro, un sufijo de base), nunca se afloja el guardia ni se añade a `NO_BASIS` una fila que sí depende de la caja: `NO_BASIS` solo admite una fila cuyo valor no cambia con la base de la caja, y la razón se escribe en el comentario de esa fila.

- [ ] **Step 6: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-13
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(keyfigures): the yields of the first page on the normalised FCF, with its range and the contrast warning" -m "$TRAILERS"
```
Esperado de `tools/mutate.py`: todas las filas de `p9-13` en `KILLED (assertion)`. Las filas de `p8-5` y `p8-6` que esta tarea sustituye salen `BROKEN` si se corren (`--task p8-5`, `--task p8-6`): es lo previsto y no es un fallo. La fila de `p8-5` con `old = '''    return [choose(measures, client_funds=funds_last) for measures in rows]'''` ya salía `BROKEN` antes de este plan (la dejó rota el Plan 8, Task 13, al cambiar el final de `key_rows`); no es de esta tarea y se cuenta en «Dudas para el controlador».
Esperado de la suite: todo pasa. Con las pruebas de oro puestas, en el prototipo de esta tarea la suite dio `8822 passed, 45 skipped`; los 45 omitidos son los de siempre (pruebas que piden red o datos que no están en el árbol). Si falla otra prueba de la primera página o de una entrega congelada que no sea una de las del paso 1, es una dependencia de la cifra de hoy que este plan no vio: corregirla igual que las del paso 1 (el texto o la clave nuevos, nunca la aserción más floja) y contarlo en el informe.

## Task 14: La competencia compara el FCF normalizado del último ejercicio

**Files:**
- Modify: `src/valor/compare.py`, `src/valor/report.py`
- Modify: `tests/test_compare.py`, `tests/test_compare_golden.py`, `tests/test_report.py`
- Modify: `tools/mutations.toml` (las filas `p9-14`, que solo se añaden; seis de ellas sustituyen a filas de las Tasks 13 y `final`)

**Interfaces:**
- Consumes: `normalised.fcf_normalised` (Task 5), las claves `fcf_normalised_yield_adjusted`, `fcf_normalised_yield_adjusted_with_leases` y `fcf_normalised_yield_conservative` de `market.yields` con `detail.fiscal_year` (Task 9), `series.cash.fcf_normalised` (Task 8).
- Produces:
  - Las filas de `compare` `fcf_normalised` («FCF normalizado del año», un importe en euros, en el sitio de `fcf`) y `fcf_normalised_yield_adjusted`, `fcf_normalised_yield_adjusted_with_leases`, `fcf_normalised_yield_conservative` (ratios, en el sitio de las tres `fcf_yield_*`). Las cuatro filas viejas desaparecen con sus ids.
  - `valor.report.COMPARE_YIELD_ROWS` (las tres claves de rentabilidad) y `COMPARE_EV_ROWS = ("ev_ebit", *COMPARE_YIELD_ROWS)`.

**Decisiones de la tarea:**
- Es la spec (D5), sin añadidos de fondo: ninguna de las cuatro filas es de ventana (`WINDOWED` queda con `roic_avg_last5`), no hay rango, no hay rentabilidad de caja y no hay eslabón con todo el capex ni el simple. Una empresa sin la cifra (Pluxee) enseña un hueco con su motivo.
- La celda de cada rentabilidad dice su ejercicio: ` (ejercicio 2023)` detrás de la cifra, con el año de `detail.fiscal_year`, igual que el PER dice ` (BPA FY2023)`. Una celda con cifra que no trae el año (un análisis anterior a este plan) se escribe sin sufijo.
- La etiqueta de la fila con arrendamientos es «Rentabilidad FCF normalizado antes de arrendamientos sobre VE + arrendamientos», el mismo orden de palabras que la antigua, porque el flujo es el normalizado antes de arrendamientos. La spec solo da las otras dos.
- La nota fija de `compare` deja de decir que las rentabilidades son de la ventana de cinco años y dice que el FCF normalizado y sus rentabilidades son los del último ejercicio.
- Las pruebas que usan `lines()`, `by_year` y `pin_facts` necesitan las líneas `net_profit` y `da_total` (y el principal de arrendamientos en `lines()`): el FCF normalizado parte del beneficio consolidado y de la depreciación y amortización del flujo de caja, y sin ellas es un hueco. Las cifras esperadas se calculan a mano en los comentarios de cada prueba.
- Esta tarea no se probó contra un prototipo, porque depende del código de las Tasks 1 a 9: las cifras de las pruebas están calculadas a mano y la parte de `report.py` sí se ejecutó sobre un prototipo.

- [ ] **Step 1: Las pruebas que fallan**

1. En `tests/test_compare.py`, en `lines()`, el diccionario de `facts_of` pasa de

```python
        "dep_ppe": flat(60 * scale), "cash": flat(50 * scale), "st_debt": flat(0),
        "lt_debt": flat(100 * scale), "equity_attrib": flat(900 * scale)}, years=YEARS)
```

a

```python
        "dep_ppe": flat(60 * scale), "cash": flat(50 * scale), "st_debt": flat(0),
        "lt_debt": flat(100 * scale), "equity_attrib": flat(900 * scale),
        "net_profit": flat(150 * scale), "da_total": flat(60 * scale),
        "lease_principal_paid": flat(-10 * scale)}, years=YEARS)
```

   y su docstring pasa a

```python
    """Constant revenue, so no growth capex: maintenance capex is the capex itself (50). The normalised
    FCF of each year is 150 + 60 - 10 - 50 = 150."""
```

2. En `test_flows_are_converted_at_the_average_rate_of_the_fiscal_year`, `("revenue", "ebit", "net_profit_attrib", "fcf")` pasa a `("revenue", "ebit", "net_profit_attrib", "fcf_normalised")`, y `usd["fcf"]["mark"] == "QE"` pasa a `usd["fcf_normalised"]["mark"] == "QE"`. El valor esperado, `[D(1000), D(200), D(100), D(100)]`, no cambia: 150 dólares a 1,5.

3. En `test_each_company_is_shown_at_its_own_period_end_with_its_coverage`, `first["lines_with_value"] == 12` pasa a `== 15` (las tres líneas nuevas de `lines()`).

4. En `pin_facts()`, la línea `        "lease_current": flat(200), "lease_noncurrent": flat(300),` pasa a

```python
        "lease_current": flat(200), "lease_noncurrent": flat(300), "net_profit": flat(1500),
        "da_total": flat(600),
```

5. El comentario que explica las cifras fijadas pasa a decir cómo salen las tres rentabilidades nuevas. Sustituir su última frase `# leases (500) 4700; conservative 1200 + 11000 - 1000 = 11200.` por

```python
# leases (500) 4700; conservative 1200 + 11000 - 1000 = 11200. The normalised FCF is 1500 + 600 - 100 - 500
# = 1500 (maintenance capex 500: no PP&E, so no growth capex, and a floor of 300); before leases 1600.
```

   y sustituir las tres líneas del diccionario `PINNED_RATIOS`

```python
    "fcf_yield_adjusted": "0.214286", "fcf_yield_with_leases": "0.212766",
    "fcf_yield_conservative": "0.089286"}
```

   por

```python
    "fcf_normalised_yield_adjusted": "0.357143",  # 1500 / 4200
    "fcf_normalised_yield_adjusted_with_leases": "0.340426",  # 1600 / 4700
    "fcf_normalised_yield_conservative": "0.142857"}  # 1600 / 11200
```

6. Justo después de `test_every_ratio_row_is_the_metric_it_names_with_the_value_worked_by_hand`, añadir:

```python
def test_the_normalised_fcf_row_is_the_figure_of_the_last_year_in_euros():
    out = compare([pin_entry()], [], today=TODAY)
    cell = next(row for row in out["rows"] if row["id"] == "fcf_normalised")["values"][0]
    assert cell["value"] == D(1000)  # 1500 dollars at the average rate of 2023, 1.5
    assert cell["mark"] == "QE" and cell["notes"][-1] == "fx:USD:average 2023-01-01..2023-12-31"
```

7. En `by_year`, el diccionario devuelto pasa de

```python
    return {"revenue": rev, "ebit": ebit, "net_profit_attrib": profit, "cfo": cfo,
            "capex_ppe": flat(-50, n), "ppe_net": flat(0, n), "dep_ppe": flat(60, n),
```

   a

```python
    return {"revenue": rev, "ebit": ebit, "net_profit_attrib": profit, "cfo": cfo,
            "net_profit": profit, "da_total": flat(60, n),
            "capex_ppe": flat(-50, n), "ppe_net": flat(0, n), "dep_ppe": flat(60, n),
```

8. En `test_the_amounts_of_each_company_are_those_of_its_last_year_in_euros`, el comentario y la fila del FCF pasan a:

```python
    # AAA (euros, 2023): normalised FCF 80 + 60 - 50 (no growth capex, a floor of 30); net debt 350 - 70;
    # cap 10 x 100; EV 1000 + 350 - 70
    # BBB (dollars at 2 per euro, year to 30 September 2022): normalised FCF (200 + 60 - 50) / 2; net debt
    # (900 - 300) / 2; cap 20 x 100 / 2; EV (2000 + 900 - 300) / 2
```

   y `assert [rows["fcf"][i]["value"] for i in (0, 1)] == [D(170), D(275)]` pasa a `assert [rows["fcf_normalised"][i]["value"] for i in (0, 1)] == [D(90), D(105)]`.

9. En `LABELS`, la línea `"fcf": "FCF del año", "net_debt": "Deuda financiera neta", "market_cap": "Capitalización",` pasa a `"fcf_normalised": "FCF normalizado del año", "net_debt": "Deuda financiera neta",` seguida de `"market_cap": "Capitalización",` en la línea siguiente, y las tres últimas entradas

```python
    "fcf_yield_adjusted": "Rentabilidad FCF sobre VE ajustado",
    "fcf_yield_with_leases":
        "Rentabilidad FCF antes de arrendamientos sobre VE + arrendamientos",
    "fcf_yield_conservative": "Rentabilidad FCF sobre VE conservador"}
```

   pasan a

```python
    "fcf_normalised_yield_adjusted": "Rentabilidad FCF normalizado sobre VE ajustado",
    "fcf_normalised_yield_adjusted_with_leases":
        "Rentabilidad FCF normalizado antes de arrendamientos sobre VE + arrendamientos",
    "fcf_normalised_yield_conservative": "Rentabilidad FCF normalizado sobre VE conservador"}
```

10. En `test_every_row_has_its_exact_label_and_the_table_its_note`, la nota esperada pasa a

```python
    assert out["notes"] == [
        "Amounts in euros: flows at the average rate of each fiscal year, balances at the closing "
        "rate of the balance sheet date, market data at the price date. Ratios are not converted. "
        "Each company is at its own last fiscal year; the average ROIC uses the last-5-years window "
        "and each cell says the years it actually used; the normalised FCF and its yields are those "
        "of the last fiscal year."]
```

11. Sustituir las dos pruebas `test_a_window_row_is_not_labelled_five_years_and_is_marked_as_a_window_for_the_report` y `test_the_rendered_window_cells_say_the_years_they_used_not_a_fixed_five` (hasta el final del fichero) por:

```python
def test_only_the_average_roic_is_a_window_row_and_no_label_says_five_years():
    out, _ = table()
    windowed = [row for row in out["rows"] if row.get("window")]
    assert [(row["id"], row["window"]) for row in windowed] == [("roic_avg_last5", "last5")]
    assert not any("5 años" in row["label"] for row in out["rows"])


def test_the_rendered_yield_cells_say_their_fiscal_year_and_the_window_cell_does_not():
    from valor.report import compare_tables

    out, rows = table()
    assert rows["fcf_normalised_yield_adjusted"][0]["detail"]["fiscal_year"] == 2023
    lines = "\n".join(compare_tables(out).values()).splitlines()  # a tall table comes in parts
    adjusted = next(x for x in lines if x.startswith("| Rentabilidad FCF normalizado sobre VE ajustado |"))
    assert adjusted.count("(ejercicio 2023)") == 2 and "años" not in adjusted
    leases = next(x for x in lines if x.startswith("| Rentabilidad FCF normalizado antes de arrendamientos"))
    assert leases.count("(ejercicio 2023)") == 2
    roic = next(x for x in lines if x.startswith("| ROIC medio |"))
    assert "(" not in roic  # a gap has no years to say


def test_a_company_without_the_figure_shows_a_gap_with_its_reason_and_never_a_twin():
    untagged = [f for f in lines(1) if f.line_item != "net_profit"]  # the consolidated profit is not tagged
    out = compare([entry("AAA", "USD"), entry("BBB", "EUR", price="20", facts=untagged)], [], today=TODAY)
    rows = {row["id"]: row["values"] for row in out["rows"]}
    for key in ("fcf_normalised", "fcf_normalised_yield_adjusted",
                "fcf_normalised_yield_adjusted_with_leases",
                "fcf_normalised_yield_conservative"):
        assert rows[key][1]["value"] is None and rows[key][1]["reason"], key
        assert rows[key][0]["value"] is not None, key
    assert "net_profit" in rows["fcf_normalised"][1]["reason"]
    assert not any("total_capex" in row["id"] or "simple" in row["id"] for row in out["rows"])
    assert rows["gross_margin"][1]["value"] == D("0.4")  # what does not depend on it stays
```

12. En `tests/test_compare_golden.py`:
   - En `test_coca_cola_has_nine_named_gaps_while_the_rest_of_its_column_carries_values`, la lista `gaps` termina ahora en `"fcf_normalised_yield_adjusted", "fcf_normalised_yield_adjusted_with_leases", "fcf_normalised_yield_conservative"]` (en lugar de las tres `fcf_yield_*`; el nombre de la prueba no cambia: sigue habiendo nueve huecos), y en el conjunto `held`, `"fcf"` pasa a `"fcf_normalised"`.
   - En `METRIC_PATHS`, las tres últimas entradas pasan a

```python
    "fcf_normalised_yield_adjusted": ("market", "yields", "fcf_normalised_yield_adjusted"),
    "fcf_normalised_yield_adjusted_with_leases": (
        "market", "yields", "fcf_normalised_yield_adjusted_with_leases"),
    "fcf_normalised_yield_conservative": ("market", "yields", "fcf_normalised_yield_conservative")}
```

   - Al final del fichero, añadir:

```python
def test_the_normalised_fcf_of_the_year_is_the_figure_valor_metrics_prints_at_the_average_rate(table):
    _, rows, metrics = table
    apple = D(metrics["AAPL"]["series"]["cash"]["fcf_normalised"]["2025"]["value"])
    coca = D(metrics["KO"]["series"]["cash"]["fcf_normalised"]["2025"]["value"])
    assert apple / average(date(2024, 9, 29), date(2025, 9, 27)) == cell(rows, "fcf_normalised", 0)["value"]
    assert coca / average(date(2025, 1, 1), date(2025, 12, 31)) == cell(rows, "fcf_normalised", 1)["value"]
```

13. En `tests/test_report.py`, en `windowed_compare_stub`:
   - La función local `ev` pasa de `def ev(value, mark, years=None, lag="9.5"):` y su cuerpo (`if years is not None: detail["years_used"] = years`) a

```python
    def ev(value, mark, fiscal=None, lag="9.5"):
        detail = {"balance_sheet_date": "2023-12-31", "lag_months": lag}
        if fiscal is not None:
            detail["fiscal_year"] = fiscal
        return cell(value, mark) | {"detail": detail}
```

   - Las dos filas `fcf_yield_adjusted` y `fcf_yield_conservative` (con `"window": "last5"`) pasan a:

```python
        {"id": "fcf_normalised_yield_adjusted", "label": "Rentabilidad FCF normalizado sobre VE ajustado",
         "kind": "ratio",
         "values": [ev("0.143", "QE", 2023), cell(None, reason="missing_input:cfo")]},
        {"id": "fcf_normalised_yield_conservative",
         "label": "Rentabilidad FCF normalizado sobre VE conservador",
         "kind": "ratio", "values": [ev("0.05", "Q", 2023), cell("0.06", "Q")]}]
```

   - La prueba `test_a_window_cell_says_the_years_it_used_and_a_gap_says_none` pasa a ser estas dos:

```python
def test_a_window_cell_says_the_years_it_used_and_a_gap_says_none():
    lines = compare_tables(windowed_compare_stub())["compare"].splitlines()
    assert "| ROIC medio | 36,0 % ✓JN (4 años) | 12,0 % ✓ (5 años) |" in lines


def test_a_yield_cell_says_its_fiscal_year_when_it_knows_it_and_a_gap_says_none():
    lines = compare_tables(windowed_compare_stub())["compare"].splitlines()
    assert "| Rentabilidad FCF normalizado sobre VE ajustado | 14,3 % QE (ejercicio 2023) | — [2] |" in lines
    # a figure that does not say its year (one from an older analysis) is shown as it is
    assert ("| Rentabilidad FCF normalizado sobre VE conservador | 5,0 % Q (ejercicio 2023) | 6,0 % Q |"
            in lines)
```

   - En `test_the_comparison_says_the_quote_date_and_the_balance_lag_of_each_company`, la cadena `"VE / EBIT; Rentabilidad FCF sobre VE ajustado; "` pasa a `"VE / EBIT; Rentabilidad FCF normalizado sobre VE ajustado; "` y `"Rentabilidad FCF sobre VE conservador") in lines` pasa a `"Rentabilidad FCF normalizado sobre VE conservador") in lines`.

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_compare.py tests/test_report.py -q -k "compare or comparison or yield or window or normalised or label or amounts or flows or pinned or ratio" 2>&1 | tail -15
VALOR_REQUIRE_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_compare_golden.py -q 2>&1 | tail -8
```
Esperado: fallan por `KeyError: 'fcf_normalised'` y por las etiquetas «Rentabilidad FCF normalizado sobre VE ajustado» que aún no existen.

- [ ] **Step 3: La implementación**

En `src/valor/compare.py`:

1. `from valor.metrics import blocks, capex, eur` pasa a `from valor.metrics import blocks, eur, normalised` (`capex` solo se usaba en la fila `fcf`).
2. Las tres filas de rentabilidad de `RATIOS`, desde `    ("fcf_yield_adjusted", "Rentabilidad FCF sobre VE ajustado",` hasta el `)` que cierra `RATIOS`, pasan a

```python
    ("fcf_normalised_yield_adjusted", "Rentabilidad FCF normalizado sobre VE ajustado",
     ("market", "yields", "fcf_normalised_yield_adjusted"), False),
    ("fcf_normalised_yield_adjusted_with_leases",
     "Rentabilidad FCF normalizado antes de arrendamientos sobre VE + arrendamientos",
     ("market", "yields", "fcf_normalised_yield_adjusted_with_leases"), False),
    ("fcf_normalised_yield_conservative", "Rentabilidad FCF normalizado sobre VE conservador",
     ("market", "yields", "fcf_normalised_yield_conservative"), False),
)
```

3. El comentario y `WINDOWED` pasan de

```python
# The rows that are an average or a yield over a window of years: each company can have used a
# different number of them, so the report says it in the cell (``window_label``), never in the label.
WINDOWED = {"roic_avg_last5": "last5", "fcf_yield_adjusted": "last5",
            "fcf_yield_with_leases": "last5", "fcf_yield_conservative": "last5"}
```

a

```python
# The row that is an average over a window of years: each company can have used a different number of
# them, so the report says it in the cell (``window_label``), never in the label. The normalised FCF
# and its yields are those of the last fiscal year and say which one (``detail.fiscal_year``).
WINDOWED = {"roic_avg_last5": "last5"}
```

4. En `AMOUNTS`, `("fcf", "FCF del año"), ("net_debt", "Deuda financiera neta"),` pasa a `("fcf_normalised", "FCF normalizado del año"), ("net_debt", "Deuda financiera neta"),`.
5. En `amounts`, `        "fcf": flow(capex.fcf(g, last)),` pasa a `        "fcf_normalised": flow(normalised.fcf_normalised(g, last)),`.
6. La nota, las tres últimas líneas de `compare`, pasan de

```python
                  "Ratios are not converted. Each company is at its own last fiscal year; the "
                  "average ROIC and the FCF yields use the last-5-years window, and each cell "
                  "says the years it actually used."]}
```

a

```python
                  "Ratios are not converted. Each company is at its own last fiscal year; the "
                  "average ROIC uses the last-5-years window and each cell says the years it "
                  "actually used; the normalised FCF and its yields are those of the last fiscal "
                  "year."]}
```

En `src/valor/report.py`:

7. La línea `COMPARE_EV_ROWS = ("ev_ebit", "fcf_yield_adjusted", "fcf_yield_with_leases", "fcf_yield_conservative")` pasa a

```python
COMPARE_YIELD_ROWS = ("fcf_normalised_yield_adjusted", "fcf_normalised_yield_adjusted_with_leases",
                      "fcf_normalised_yield_conservative")
COMPARE_EV_ROWS = ("ev_ebit", *COMPARE_YIELD_ROWS)
```

8. En `_compare_row`, justo detrás de la línea `                text += f" (BPA FY{company['last_fiscal_year']})"  # spec: PER "on EPS FY<year>"`, añadir

```python
            elif row["id"] in COMPARE_YIELD_ROWS and cell.get("value") is not None:
                year = (cell.get("detail") or {}).get("fiscal_year")
                text += f" (ejercicio {year})" if year else ""
```

- [ ] **Step 4: Filas de mutación**

`tools/mutations.toml` solo se añade. Seis filas de las Tasks 13 y `final` tienen un `old` que esta tarea reescribe (las líneas de `FIELDS`, `WINDOWED` y `COMPARE_EV_ROWS`): no se editan, quedan `BROKEN` por diseño, y las cubren las seis filas `p9-14` de esta tarea, cinco de las cuales van primero (la sexta, la de `COMPARE_EV_ROWS`, ya es la tercera de las de abajo). La tabla del pre-flight lista cada una con la que la sustituye.

Las cinco que sustituyen a filas viejas, con las pruebas de la fila que sustituyen y una nota que dice lo que ahora rompe:

```toml
[[mutation]]
task = "p9-14"
file = "src/valor/compare.py"
old = '''"fcf_normalised": flow(normalised.fcf_normalised(g, last))'''
new = '''"fcf_normalised": normalised.fcf_normalised(g, last)'''
tests = ["tests/test_compare.py"]
note = "the FCF is left in the reporting currency"

[[mutation]]
task = "p9-14"
file = "src/valor/compare.py"
old = '''("market", "yields", "fcf_normalised_yield_adjusted"), False)'''
new = '''("market", "yields", "fcf_normalised_yield_conservative"), False)'''
tests = ["tests/test_compare.py"]
note = "the adjusted yield row reads the conservative yield"

[[mutation]]
task = "p9-14"
file = "src/valor/compare.py"
old = '''("market", "yields", "fcf_normalised_yield_conservative"), False)'''
new = '''("market", "yields", "fcf_normalised_yield_adjusted_with_leases"), False)'''
tests = ["tests/test_compare.py"]
note = "the conservative yield reads the one with the leases"

[[mutation]]
task = "p9-14"
file = "src/valor/compare.py"
old = '''WINDOWED = {"roic_avg_last5": "last5"}'''
new = '''WINDOWED = {}'''
tests = ["tests/test_compare.py"]
note = "the average ROIC is not marked as a window row"

[[mutation]]
task = "p9-14"
file = "src/valor/compare.py"
old = '''WINDOWED = {"roic_avg_last5": "last5"}'''
new = '''WINDOWED = {"roic_avg_last5": "last5", "fcf_normalised_yield_adjusted": "last5"}'''
tests = ["tests/test_compare.py"]
note = "the yield of the last fiscal year is marked as a window row"
```

Las demás filas nuevas, al final del fichero (la tercera sustituye a la antigua `final` «m3: the conservative yield is left out of the balance-lag line», cuyo `old` ya no aparece):

```toml
[[mutation]]
task = "p9-14"
file = "src/valor/report.py"
old = '''                text += f" (ejercicio {year})" if year else ""'''
new = '''                text += f" (ejercicio {year})"'''
tests = ["tests/test_report.py"]
note = "a yield that does not say its fiscal year is printed with a made-up one"

[[mutation]]
task = "p9-14"
file = "src/valor/report.py"
old = '''            elif row["id"] in COMPARE_YIELD_ROWS and cell.get("value") is not None:'''
new = '''            elif row["id"] == "fcf_normalised_yield_adjusted" and cell.get("value") is not None:'''
tests = ["tests/test_report.py"]
note = "only the first yield row says its fiscal year"

[[mutation]]
task = "p9-14"
file = "src/valor/report.py"
old = '''COMPARE_EV_ROWS = ("ev_ebit", *COMPARE_YIELD_ROWS)'''
new = '''COMPARE_EV_ROWS = ("ev_ebit", COMPARE_YIELD_ROWS[0], COMPARE_YIELD_ROWS[1])'''
tests = ["tests/test_report.py"]
note = "the balance line forgets the conservative yield"

[[mutation]]
task = "p9-14"
file = "src/valor/report.py"
old = '''COMPARE_EV_ROWS = ("ev_ebit", *COMPARE_YIELD_ROWS)'''
new = '''COMPARE_EV_ROWS = ("ev_ebit",)'''
tests = ["tests/test_report.py"]
note = "the balance line forgets every yield"

[[mutation]]
task = "p9-14"
file = "src/valor/compare.py"
old = '''("market", "yields", "fcf_normalised_yield_adjusted_with_leases"), False)'''
new = '''("market", "yields", "fcf_normalised_yield_adjusted"), False)'''
tests = ["tests/test_compare.py"]
note = "the row with the leases reads the yield without them"

[[mutation]]
task = "p9-14"
file = "src/valor/compare.py"
old = '''     "Rentabilidad FCF normalizado antes de arrendamientos sobre VE + arrendamientos",'''
new = '''     "Rentabilidad FCF normalizado sobre VE + arrendamientos",'''
tests = ["tests/test_compare.py"]
note = "the row with the leases loses «antes de arrendamientos» from its label"

[[mutation]]
task = "p9-14"
file = "src/valor/compare.py"
old = '''("fcf_normalised", "FCF normalizado del año")'''
new = '''("fcf_normalised", "FCF del año")'''
tests = ["tests/test_compare.py"]
note = "the amount row keeps the label of the cash FCF"

[[mutation]]
task = "p9-14"
file = "src/valor/compare.py"
old = '''"fcf_normalised": flow(normalised.fcf_normalised(g, last)),'''
new = '''"fcf_normalised": flow(normalised.fcf_normalised_before_leases(g, last)),'''
tests = ["tests/test_compare.py"]
note = "the amount row is the figure before the leases"

[[mutation]]
task = "p9-14"
file = "src/valor/compare.py"
old = '''"actually used; the normalised FCF and its yields are those of the last fiscal "'''
new = '''"actually used; the normalised FCF and its yields are those of the five fiscal "'''
tests = ["tests/test_compare.py"]
note = "the note says the yields are those of five fiscal years"
```

- [ ] **Step 5: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-14
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(compare): the competition table compares the normalised FCF of the last fiscal year" -m "$TRAILERS"
```
Esperado de `tools/mutate.py`: las catorce filas de `p9-14` en `KILLED (assertion)`. Las seis filas viejas que esta tarea sustituye (`--task 13` y `--task final`, sobre `compare.py` y `report.py`) salen `BROKEN` si se corren: es lo previsto.

## Task 15: Las etiquetas del PDF de las líneas nuevas

**Files:**
- Modify: `src/valor/data/labels_pdf.toml`
- Modify: `tests/test_pdf_labels.py`, `tests/test_pdf_import_golden.py`
- Modify: `tools/mutations.toml` (las filas `p9-15`)

**Interfaces:**
- Consumes: las líneas `impairments`, `disposal_gains_investments` y `associates_undistributed` de la Task 1 y la tabla de etiquetas `labels_pdf.toml` en `2026.3`.
- Produces: `labels_pdf.toml` en `version = "2026.4"` con cuatro entradas de empresa nuevas, dos de Nestlé (`pdf:CH0038863350`) y dos de Inditex (`lei:549300TTCXZOGZM2EY83`).

**Decisiones de la tarea:**
- La spec pide que una empresa leída de su PDF «nunca tenga un cero silencioso» en un deterioro o en un resultado de venta que su flujo de caja imprime, y que el plan lea cómo distingue la ruta del PDF entre «el estado no tiene esa línea» y «no se reconoció la etiqueta». Se leyó en el prototipo con los PDF congelados. Una etiqueta que la tabla no conoce se rechaza con `label_not_mapped` y la línea queda `missing` con el motivo `not_read_in_pdf`. Una etiqueta conocida cuyo importe ninguna comprobación cubre (la comprobación 1) se lee, se pone en cuarentena con `no_check` y la línea queda `unverified` con el motivo `pdf_check_failed:no_check`. Ninguno de los dos motivos es `not_tagged`, el único que `Grid.opt` convierte en un cero supuesto. Con las etiquetas de esta tarea la línea sigue sin valor para Nestlé, pero la causa es honesta y la cifra impresa (580, 647, 62 y 221) queda en `detail.printed` del hecho en cuarentena, a la espera del día en que una comprobación cubra su tabla. La prueba de Nestlé fija las dos cosas: ningún cero y ninguna etiqueta sin reconocer.
- Nestlé «Impairment» sin clave de estado (lo dice el comentario de la sección de Nestlé del fichero: su balance se extiende a una segunda página y no hay entrada por estado). Es el deterioro de la cifra amplia de la sección de operaciones, `impairments`, con signo `1` (se imprime positivo y es un cargo que se suma). La spec dice que `impairments` es la cifra amplia: el alcance exacto de «Impairment» de Nestlé no se puede comprobar sin conexión (decisión de la lista de dudas).
- Nestlé «Net result on disposal of businesses» es `disposal_gains_investments` con signo `-1`: se imprime positivo cuando es una pérdida que se suma al beneficio, y la línea guarda la plusvalía.
- Inditex «Results of companies accounted for using the equity method» ya mapea a `associates_share` en la cuenta de resultados. El mismo texto en el flujo de caja de 2024 y 2025 se imprime negativo (el ajuste que resta el resultado) y es `associates_undistributed` con signo `-1` y `statement = "cash_flow"`. La entrada con estado gana a la de la misma empresa sin estado en su propio estado, y la de la cuenta de resultados no cambia. Inditex no imprime dividendos de participadas: el resultado por encima de los dividendos es el resultado entero.
- Inditex «Results from companies consolidated by equity method» (los informes de 2018 y 2019) es el mismo ajuste con otra redacción y solo aparece en el flujo de caja: no necesita clave de estado.
- Se deja sin etiqueta «Dividends and interest from associates and joint ventures» de Nestlé: el importe mezcla dividendos e intereses y la línea `associates_dividends` es de dividendos. Se deja sin etiqueta «Provisions for impairment» de Inditex: son provisiones de existencias y deudores, no un deterioro de activos no corrientes. Ambas siguen en `label_not_mapped`.
- Las etiquetas nuevas no cambian los recuentos de las pruebas de oro del PDF (`MIN_PDF_COMPARED`, `UNCOVERED`): se midió con los cuatro extractos congelados y las 577 pruebas de los dos ficheros pasan. Una celda del PDF que no cubre ninguna comprobación se pone en cuarentena, no se guarda.

- [ ] **Step 1: Las pruebas que fallan**

1. En `tests/test_pdf_labels.py`, `assert table.version == "2026.3"` (en `test_every_line_the_table_names_is_in_the_chart`) pasa a `assert table.version == "2026.4"`.

2. Al final de `tests/test_pdf_labels.py` añadir:

```python


NESTLE = "pdf:CH0038863350"
INDITEX = "lei:549300TTCXZOGZM2EY83"
EQUITY_METHOD = "Results of companies accounted for using the equity method"


def test_the_pdf_wordings_of_the_new_cash_flow_lines_are_the_companies_own(table):
    assert table.version == "2026.4"
    cash = {"company": NESTLE, "statement": "cash_flow"}
    assert lookup(table, "Impairment", **cash) == Mapped("impairments", 1, "company")
    # printed positive when it is a loss that is added back: the plan stores the gain
    assert lookup(table, "Net result on disposal of businesses", **cash) == Mapped(
        "disposal_gains_investments", -1, "company")
    # the dividends of the associates also carry the interest: no label, so it is read as no line
    assert lookup(table, "Dividends and interest from associates and joint ventures", **cash) is None
    # a wording another company may print for another thing is no one else's
    assert lookup(table, "Impairment", company="c:1", statement="cash_flow") is None


def test_inditex_prints_its_equity_method_result_in_two_statements_with_two_lines(table):
    # the adjustment of the cash flow statement is the result above the dividends (Inditex prints none)
    # and is printed negative; the income statement keeps the result itself
    assert lookup(table, EQUITY_METHOD, company=INDITEX, statement="income") == Mapped(
        "associates_share", 1, "company")
    assert lookup(table, EQUITY_METHOD, company=INDITEX, statement="cash_flow") == Mapped(
        "associates_undistributed", -1, "company")
    # the wording of its 2018 and 2019 reports
    assert lookup(table, "Results from companies consolidated by equity method", company=INDITEX,
                  statement="cash_flow") == Mapped("associates_undistributed", -1, "company")
    assert lookup(table, EQUITY_METHOD, company="c:1", statement="cash_flow") is None
```

3. En `tests/test_pdf_import_golden.py`, justo antes de la línea `# ---- the measure of decision 0010, again with the PDF` añadir:

```python
def test_nestle_impairments_and_disposals_are_read_and_quarantined_never_a_silent_zero(worlds):
    """Plan 9: the cash flow statement of Nestlé prints «Impairment» and «Net result on disposal of
    businesses». Their labels are known, so the rows are read and refused by check 1 (no check covers a
    figure of that table: ``no_check``), and the line is a gap that says so. It is never an unrecognised
    label (``label_not_mapped``, ``not_read_in_pdf``) and never the assumed zero of a line nobody tags."""
    w = worlds("NESTLE")
    printed = {("impairments", 2024): "580", ("impairments", 2023): "647",
               ("disposal_gains_investments", 2024): "62", ("disposal_gains_investments", 2023): "221"}
    g = Grid(w.facts, w.company.detail.get("basis_events", ()))
    for (line, year), text in printed.items():
        fact = w.merged[(line, year)]
        assert (fact.value, fact.status) == (None, Status.UNVERIFIED), (line, year)
        assert fact.reason == "pdf_check_failed:no_check", (line, year)
        assert fact.detail["printed"] == text and fact.detail["statement"] == "cash_flow"
        assert g.opt(line, year).value is None, (line, year)  # a gap, never the zero of an untagged line
    for report in w.imports:
        assert {check for check, _ in w.quarantine(report, "impairments")} == {"no_check"}
        assert {check for check, _ in w.quarantine(report, "disposal_gains_investments")} == {"no_check"}
        unread = {entry["label"] for entry in w.imports[report]["label_not_mapped"]}
        assert not unread & {"Impairment", "Net result on disposal of businesses"}, report
    # the dividends of the associates carry the interest too: no label, so the row stays unread
    assert w.merged[("associates_dividends", 2024)].reason == "not_read_in_pdf"


def test_inditex_equity_method_adjustment_is_read_as_its_own_line_and_the_income_row_is_unchanged(worlds):
    w = worlds("INDITEX")
    for year, text in {2017: "(42)", 2018: "(54)", 2023: "(72)", 2024: "(99)", 2025: "(102)"}.items():
        fact = w.pdf.get(("associates_undistributed", year))
        if fact is not None:  # the years of the reports that print it in their cash flow statement
            assert fact.detail["printed"] == text, year
    printing = {2017, 2018, 2019, 2023, 2024, 2025}  # the years of the four reports and their comparatives
    assert {y for line, y in w.pdf if line == "associates_undistributed"} == printing
    # the income statement row is the line it was
    assert {y for line, y in w.pdf if line == "associates_share"} == printing
```

- [ ] **Step 2: Ver las pruebas fallar**

```bash
VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_pdf_labels.py tests/test_pdf_import_golden.py -q 2>&1 | tail -12
```
Esperado: fallan las dos pruebas de `test_pdf_labels.py` nuevas y `test_every_line_the_table_names_is_in_the_chart` (`'2026.3' == '2026.4'`), y las dos de `test_pdf_import_golden.py` (el estado de `impairments` es `MISSING` con el motivo `not_read_in_pdf`).

- [ ] **Step 3: La implementación**

En `src/valor/data/labels_pdf.toml`:

1. `version = "2026.3"` pasa a `version = "2026.4"`.

2. Detrás de la entrada de Inditex

```toml
[[label]]
label = "Results of companies accounted for using the equity method"
language = "en"
line = "associates_share"
sign = 1
company = "lei:549300TTCXZOGZM2EY83"
```

añadir

```toml

# The cash-flow adjustment of the same result, printed negative: the line is the result above the
# dividends received, and Inditex prints no dividends, so the whole result (Plan 9)
[[label]]
label = "Results of companies accounted for using the equity method"
language = "en"
line = "associates_undistributed"
sign = -1
statement = "cash_flow"
company = "lei:549300TTCXZOGZM2EY83"

[[label]]
label = "Results from companies consolidated by equity method"
language = "en"
line = "associates_undistributed"
sign = -1
company = "lei:549300TTCXZOGZM2EY83"
```

3. Detrás de la entrada de Nestlé

```toml
[[label]]
label = "Income from associates and joint ventures"
language = "en"
line = "associates_share"
sign = 1
company = "pdf:CH0038863350"
```

añadir

```toml

[[label]]
label = "Impairment"
language = "en"
line = "impairments"
sign = 1
company = "pdf:CH0038863350"

[[label]]
label = "Net result on disposal of businesses"
language = "en"
line = "disposal_gains_investments"
sign = -1
company = "pdf:CH0038863350"
```

- [ ] **Step 4: Filas de mutación**

Añadir al final de `tools/mutations.toml`:

```toml
[[mutation]]
task = "p9-15"
file = "src/valor/data/labels_pdf.toml"
old = '''label = "Impairment"
language = "en"
line = "impairments"'''
new = '''label = "Impairment"
language = "en"
line = "impairment_goodwill"'''
tests = ["tests/test_pdf_labels.py"]
note = "Nestlé's «Impairment» is the goodwill line"

[[mutation]]
task = "p9-15"
file = "src/valor/data/labels_pdf.toml"
old = '''label = "Impairment"
language = "en"'''
new = '''label = "Impairments"
language = "en"'''
tests = ["tests/test_pdf_import_golden.py"]
note = "Nestlé's «Impairment» is not recognised: the row is unread and the line says not_read_in_pdf"

[[mutation]]
task = "p9-15"
file = "src/valor/data/labels_pdf.toml"
old = '''line = "disposal_gains_investments"
sign = -1
company = "pdf:CH0038863350"'''
new = '''line = "disposal_gains_investments"
sign = 1
company = "pdf:CH0038863350"'''
tests = ["tests/test_pdf_labels.py"]
note = "Nestlé's net result on disposals keeps the sign it is printed with (a loss added back)"

[[mutation]]
task = "p9-15"
file = "src/valor/data/labels_pdf.toml"
old = '''label = "Net result on disposal of businesses"
language = "en"
line = "disposal_gains_investments"'''
new = '''label = "Net result on disposal of businesses"
language = "en"
line = "disposal_gains_assets"'''
tests = ["tests/test_pdf_labels.py"]
note = "Nestlé's disposal of businesses is the line of the assets"

[[mutation]]
task = "p9-15"
file = "src/valor/data/labels_pdf.toml"
old = '''line = "associates_undistributed"
sign = -1
statement = "cash_flow"'''
new = '''line = "associates_undistributed"
sign = 1
statement = "cash_flow"'''
tests = ["tests/test_pdf_labels.py"]
note = "Inditex's equity-method adjustment (printed negative) keeps the sign of the income row"

[[mutation]]
task = "p9-15"
file = "src/valor/data/labels_pdf.toml"
old = '''sign = -1
statement = "cash_flow"
company = "lei:549300TTCXZOGZM2EY83"'''
new = '''sign = -1
statement = "notes"
company = "lei:549300TTCXZOGZM2EY83"'''
tests = ["tests/test_pdf_labels.py"]
note = "Inditex's adjustment is keyed by the wrong statement"

[[mutation]]
task = "p9-15"
file = "src/valor/data/labels_pdf.toml"
old = '''label = "Results from companies consolidated by equity method"
language = "en"
line = "associates_undistributed"'''
new = '''label = "Results from companies consolidated by equity method"
language = "en"
line = "associates_share"'''
tests = ["tests/test_pdf_labels.py"]
note = "the 2018 and 2019 wording of the adjustment maps to the income line"

[[mutation]]
task = "p9-15"
file = "src/valor/data/labels_pdf.toml"
old = '''version = "2026.4"'''
new = '''version = "2026.3"'''
tests = ["tests/test_pdf_labels.py"]
note = "the label table keeps its old version"
```

- [ ] **Step 5: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-15
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(pdf): the labels of the new cash-flow lines in the Nestlé and Inditex statements" -m "$TRAILERS"
```
Esperado de `tools/mutate.py`: ocho `KILLED (assertion)`.
## Task 16: La skill y el contrato `2026.8`

**Files:**
- Modify: `plugin/skills/value-analyst/SKILL.md`, `plugin/skills/value-analyst/contract.toml`
- Modify: `tests/test_skill_pdf.py` (la prueba de la versión del contrato)
- Create: `tests/test_skill_fcf.py`
- Modify: `tools/mutations.toml` (las filas `p9-16`, que solo se añaden; la última sustituye a `p8-14`)

**Interfaces:**
- Consumes: los bloques `fcf_cash_means` (Task 8) y `fcf_contrast` con su campo `apart` (Task 10) de la respuesta de `valor metrics`, y el contrato en `2026.7` que deja el Plan 8, Task 14.
- Produces: `contract.toml` con `version = "2026.8"` y `commands.metrics.reads` con `fcf_cash_means`, `fcf_contrast` y `fcf_contrast.apart`; el paso 4 de la skill con la definición de la cifra y lo que hace la ventana. Ninguna función nueva.

**Decisiones de la tarea:**
- El contrato sube de `2026.7` a `2026.8` aquí y no antes: las Tasks 8 a 10 cambian la respuesta de `valor metrics` pero la skill no la lee hasta esta tarea, y subirlo antes rompería `tests/test_skill_pdf.py` sin que nada del contrato hubiera cambiado.
- La skill no nombra ninguna clave de la cifra por año (`series.cash.fcf_normalised…`): decide con la nota, que ya trae las tablas. Solo lee los bloques que le dicen cuándo avisar (`fcf_contrast`, `fcf_contrast.apart`) y el nombre de la media (`fcf_cash_means`). Así, si una clave de la serie cambia otra vez, la skill no se rompe.
- Las frases de la skill están en inglés, como el resto de `SKILL.md`; los nombres en español de la cifra («FCF normalizado», «media del FCF de caja») van entre comillas angulares, porque son los que ve el lector de la nota.
- Ni la skill ni sus referencias usan Coca-Cola como ejemplo de la cifra, y una prueba lo comprueba sobre todos los ficheros del plugin (spec, parte D6: sus flujos de 2024 y 2025 llevan dos pagos de unos 6.000 millones cada uno).
- La plantilla de la nota no cambia: la versión de la plantilla sigue en 2 y solo se mueve el contrato.
- La comprobación de que `fcf_contrast.apart` y `fcf_cash_means` están en la respuesta real de Apple la hace `test_every_json_field_the_skill_reads_is_in_the_real_output` con los datos congelados de Apple. En el prototipo de esta tarea esa prueba no se pudo ejecutar con la salida de las Tasks 8 a 10, porque el prototipo no las tenía. Si falla, no se quita el campo del contrato: se mira por qué la respuesta de Apple no lo trae (para Apple el bloque `fcf_contrast` existe, con el par de caja contra normalizado a cinco años) y se corrige la Task 10.

- [ ] **Step 1: Las pruebas que fallan**

1. En `tests/test_skill_pdf.py`, la prueba de la versión del contrato (en el HEAD `5c547e5` del Plan 8 se llama `test_the_contract_is_version_2026_7_and_gives_the_pdf_findings_their_modules`, junto a `CONTRACT`, que el fichero importa de `test_skill_contract`) cambia el nombre y la aserción. Sustituir

```python
def test_the_contract_is_version_2026_7_and_gives_the_pdf_findings_their_modules():
    assert CONTRACT["version"] == "2026.7"
```

por

```python
def test_the_contract_is_version_2026_8_and_gives_the_pdf_findings_their_modules():
    assert CONTRACT["version"] == "2026.8"
```

(el resto del cuerpo no cambia). Si `grep -rn '"2026.7"' tests` encuentra otro sitio que fije la versión, cambiarlo igual.

2. Crear `tests/test_skill_fcf.py`:

```python
"""The skill says what the «FCF normalizado» is (Plan 9, D6): one figure per fiscal year, never a mean,
with the contrast said when the two flows are apart, and the window of the cyclical doing what it does now."""

from __future__ import annotations

from test_skill_contract import CONTRACT, SKILL, skill_files

SKILL_MD = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())


def test_the_skill_defines_the_figure_as_one_per_year_and_calls_a_mean_a_mean():
    assert "The «FCF normalizado» is one figure per fiscal year." in SKILL_MD
    assert "It starts from the consolidated net profit" in SKILL_MD
    assert "It is never a mean: call «FCF normalizado» only that figure" in SKILL_MD
    assert "call any mean «media del FCF de caja»" in SKILL_MD


def test_a_note_that_leans_on_the_figure_says_what_the_contrast_line_says_when_the_flows_are_apart():
    assert ("When `fcf_contrast.apart` is true, a note that leans on the normalised FCF says in the same "
            "paragraph what the contrast line says.") in SKILL_MD
    reads = set(CONTRACT["commands"]["metrics"]["reads"])
    assert {"fcf_contrast", "fcf_contrast.apart", "fcf_cash_means"} <= reads


def test_the_window_of_a_cyclical_widens_the_range_and_no_longer_chooses_the_figure():
    assert "choose the FCF window" not in SKILL_MD
    assert ("The window widens the range printed beside the yield on the first page, marks that row as "
            "judged and sets the window of `fcf_cash_means`; it no longer chooses the figure the yield is "
            "made of.") in SKILL_MD
    assert "normalised_fcf" not in SKILL_MD
    assert "normalised_fcf" not in CONTRACT["commands"]["metrics"]["reads"]


def test_no_file_of_the_plugin_uses_coca_cola_as_the_example_of_the_figure():
    # its cash-flow statements of 2024 and 2025 hold two payments of about 6 thousand million each, which
    # nobody has read in print yet (Plan 9, spec decision on the contrast)
    assert [p.name for p in skill_files() if "coca" in p.read_text(encoding="utf-8").lower()] == []
```

- [ ] **Step 2: Ver las pruebas fallar**

```bash
PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_skill_fcf.py tests/test_skill_pdf.py tests/test_skill_contract.py -q 2>&1 | tail -15
```
Esperado: fallan las cuatro pruebas de `test_skill_fcf.py` (`assert 'The «FCF normalizado» is one figure per fiscal year.' in …`, `assert 'choose the FCF window' not in …` y `KeyError`/`AssertionError` sobre `fcf_contrast`, porque el contrato no lo lista) salvo la de Coca-Cola, que ya pasa (ningún fichero del plugin la nombra hoy y debe seguir así), y falla `test_the_contract_is_version_2026_8…` con `'2026.7' == '2026.8'`.

- [ ] **Step 3: La implementación**

En `plugin/skills/value-analyst/SKILL.md`, en el paso 4 («Classify (Lynch)»), sustituir las dos líneas

```
   paragraph that has the figures). For a cyclical, choose the FCF window (at least 7 years) and pass it
   in step 5 with `--fcf-window` and `--lynch cyclical`.
```

por

```
   paragraph that has the figures). For a cyclical, choose the window (at least 7 years) and pass it
   in step 5 with `--fcf-window` and `--lynch cyclical`. The window widens the range printed beside the
   yield on the first page, marks that row as judged and sets the window of `fcf_cash_means`; it no
   longer chooses the figure the yield is made of.
   - The «FCF normalizado» is one figure per fiscal year. It starts from the consolidated net profit,
     adds back what the accounts mark as not cash or not of the business and takes off the lease
     principal and the maintenance capex that the engine estimates. It is never a mean: call
     «FCF normalizado» only that figure and call any mean «media del FCF de caja». The cash FCF stays in
     the tables as the contrast. When `fcf_contrast.apart` is true, a note that leans on the normalised
     FCF says in the same paragraph what the contrast line says.
```

El ancla es el par de líneas de la sustitución: aparece una sola vez en el fichero (la otra mención de `--fcf-window` está en el paso 9 y es otra frase). Las palabras entre comillas inversas de esta frase van tras `valor metrics`, así que `test_every_field_and_code_the_skill_names_is_the_one_of_the_command_it_follows` las compara con las `reads` de ese comando: por eso las tres están en el contrato.

En `plugin/skills/value-analyst/contract.toml`, sustituir `version = "2026.7"` por `version = "2026.8"` y, en la sección `[commands.metrics]`, la línea

```toml
reads = ["series", "averages", "stability", "counts", "market", "market.shares"]
```

por

```toml
reads = ["series", "averages", "stability", "counts", "market", "market.shares", "fcf_cash_means",
         "fcf_contrast", "fcf_contrast.apart"]
```

Ambos textos aparecen una sola vez (el Plan 8, Task 14, solo toca la versión y las secciones de `[commands.render-note]`; si una línea de `reads` de `metrics` ya no es literalmente la de arriba porque otra tarea la tocó, añadir los tres nombres a la lista que haya, sin quitar ninguno).

- [ ] **Step 4: Filas de mutación**

`tools/mutations.toml` solo se añade. La fila del Plan 8 `p8-14` (`file = "plugin/skills/value-analyst/contract.toml"`, nota «the contract keeps the old version») tiene `old = '''version = "2026.7"'''`: con el contrato en `2026.8` ya no aparece y sale `BROKEN` por diseño; no se edita. La sustituye la última fila `p9-16` de abajo (`old = '''version = "2026.8"'''`, `new = '''version = "2026.7"'''`, con las mismas pruebas, `tests/test_skill_pdf.py`), que cubre lo mismo desde el lado de este plan.

```toml
[[mutation]]
task = "p9-16"
file = "plugin/skills/value-analyst/SKILL.md"
old = '''It is never a mean: call'''
new = '''It is sometimes a mean: call'''
tests = ["tests/test_skill_fcf.py"]
note = "the skill lets a mean be called «FCF normalizado»"

[[mutation]]
task = "p9-16"
file = "plugin/skills/value-analyst/SKILL.md"
old = '''call any mean «media del FCF de caja»'''
new = '''call any mean «FCF normalizado»'''
tests = ["tests/test_skill_fcf.py"]
note = "the skill gives a mean the name of the figure"

[[mutation]]
task = "p9-16"
file = "plugin/skills/value-analyst/SKILL.md"
old = '''When `fcf_contrast.apart` is true, a note'''
new = '''When `fcf_contrast.apart` is false, a note'''
tests = ["tests/test_skill_fcf.py"]
note = "the contrast is asked for when the flows are not apart"

[[mutation]]
task = "p9-16"
file = "plugin/skills/value-analyst/SKILL.md"
old = '''marks that row as judged and sets'''
new = '''marks that row as cash and sets'''
tests = ["tests/test_skill_fcf.py"]
note = "the window no longer marks the row as judged"

[[mutation]]
task = "p9-16"
file = "plugin/skills/value-analyst/SKILL.md"
old = '''longer chooses the figure the yield is made of.'''
new = '''longer chooses the figure the yield is made of (Coca-Cola, for one).'''
tests = ["tests/test_skill_fcf.py"]
note = "the skill uses Coca-Cola as the example of the figure"

[[mutation]]
task = "p9-16"
file = "plugin/skills/value-analyst/contract.toml"
old = '''"fcf_cash_means",'''
new = '''"fcf_cash_mean",'''
tests = ["tests/test_skill_fcf.py"]
note = "the contract does not name the renamed block"

[[mutation]]
task = "p9-16"
file = "plugin/skills/value-analyst/contract.toml"
old = '''version = "2026.8"'''
new = '''version = "2026.7"'''
tests = ["tests/test_skill_pdf.py"]
note = "the contract keeps the version of Plan 8"
```

Cada fila cae por una aserción: las cinco de `SKILL.md` por `test_skill_fcf.py` (cada una rompe una de las frases fijadas con la cita literal), la del bloque `fcf_cash_means` del contrato por `test_a_note_that_leans_on_the_figure_says_what_the_contrast_line_says_when_the_flows_are_apart` (el conjunto `{"fcf_contrast", "fcf_contrast.apart", "fcf_cash_means"}` ya no está incluido en las lecturas) y la de la versión por `test_skill_pdf.py`.

- [ ] **Step 5: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-16
git add -A plugin tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(skill): the skill defines the normalised FCF and the contract moves to 2026.8" -m "$TRAILERS"
```
Esperado de `tools/mutate.py`: siete `KILLED (assertion)`. `--task p8-14` saldría `BROKEN`: es lo previsto.

## Task 17: Los datos congelados: la cifra de cada año a mano y lo que no cambia

Aquí se cierra la aceptación automática de las Tasks 1 a 16 sobre **datos reales congelados** (`tests/golden/`). Es una tarea **de caracterización**: no toca `src/`. El paso 2 no espera un fallo sino que todo pase; si algo falla, no se cambia la aserción para que pase (ver las decisiones 1 y 2).

**Files:**
- Create: `tests/test_fcf_normalised_golden.py`, `tests/test_fcf_keys_unchanged.py`
- Modify: `tools/mutations.toml` (las filas `p9-17`)

**Interfaces:**
- Consumes: las series `series.cash.fcf_normalised` y sus tres gemelas (Task 8), el grupo `series.fcf_bridge` (Task 8), el bloque `fcf_contrast` (Task 10), `normalised.BRIDGE_ROWS` (Task 5), el arnés `Pluxee` y la función `run` de `tests/test_pluxee_golden.py`, la función `_cache` de `tests/test_esef_golden.py` (que falla o salta según `VALOR_REQUIRE_ESEF_GOLDEN`) y `golden_cache` de `tests/golden_support.py`.
- Produces: dos ficheros de prueba. Ninguna función de `src/`.

**Decisiones de la tarea:**
1. **Las celdas son las de la tabla «Measured on the frozen data» de la spec, recalculadas a mano con las reglas de la Parte A** (no copiadas de la salida del motor), en millones de la moneda de la empresa. Las que llevan fracción vienen de la estimación del capex de mantenimiento y se escriben con tres decimales (tolerancia 0,0006); las de Pluxee e Inditex, con la unidad (Inditex con tolerancia 0,5 porque la spec las da redondeadas). Se fijan:
   - Apple 2021 a 2025: 101 214 · 103 258,522 · 97 555 · 96 628,628 · 113 964,968.
   - Coca-Cola 2021 a 2025: 8 723 · 9 358,5 · 9 106,214 · 8 281,987 · 11 505,556. El puente de 2024 es beneficio 10 649, amortización 1 075, deterioros 886, plusvalías −1 737, asociadas −802 y capex de mantenimiento −1 789,013: 8 281,987.
   - Walmart 2022 a 2026: 13 470,119 · 11 159,481 · 12 687,243 · 14 026,768 · 14 845,299.
   - Micron 2022 a 2026: 7 497,144 · −5 708 · 4 660 · 12 751 · 89 703. **Micron 2021 (24 de ganancia en una venta, que no se leyó en la impresión) no se fija.**
   - Pluxee 2024 a 2026 con todo el capex: 105 · 223 · 202, y antes de arrendamientos 115 · 236 · 218. Pluxee 2024 es 105 y no 39: los 66 millones etiquetados `GainsLossesOnDisposalsOfInvestments` son lo cobrado por la participación (un cobro de inversión, no una plusvalía del beneficio); la prueba fija que no se leen y que el año lleva J y la nota `possible_untagged_adjustment:GainsLossesOnDisposalsOfInvestments`.
   - Inditex 2021 a 2025, antes de arrendamientos y con todo el capex: 5 018 · 5 606 · 6 516 · 6 319 · 6 689.
   - Unilever y Diageo (20-F), solo 2020: 6 452 y 2 237. **La sonda daba 2 241 para Diageo**: la diferencia de 4 millones es el concepto `DividendsReceived`, que mezcla dividendos de asociadas y de otras inversiones y que el mapeo no lee (A4, regla 3), así que la cifra de la regla es 2 237; la spec lo da así.
2. **Qué se hace si una celda no sale.** Si el motor da otra cifra, primero se recalcula a mano desde los estados impresos (no desde la salida) y se compara. Si el error está en el motor, se arregla en la tarea que lo escribió. Si el error está en la celda de la spec, se apunta la diferencia en el informe de la tarea para el controlador y no se toca la celda hasta que él la dé por resuelta (la spec lo exige: «a difference is ruled in the ledger»).
3. **Dos rutas.** Los cuatro de la SEC, Unilever y Diageo (20-F) y los dos ESEF sin Pluxee se cargan por la línea de órdenes (`valor fetch` y `valor metrics`) desde la caché, en una carpeta de datos propia; Pluxee usa su arnés. Las pruebas de la SEC, Pluxee e Inditex comparten una carpeta por fichero (fixture de módulo).
4. **La prueba de las claves que no cambian** (`tests/test_fcf_keys_unchanged.py`) fija el SHA-256 de cada grupo de la respuesta de Apple y de Pluxee (`returns`, `cash`, `solidity`, `growth`, `per_share`, `averages`, `stability`), reducidos al valor o al motivo de cada celda de cada clave que se queda. Quedan fuera las claves que este plan quita o añade (`fcf_yoy`, `fcf_cagr*` y las `fcf_normalised*`) y las marcas y notas, que este plan cambia a propósito (`floor_includes_rou`). **Los SHA-256 no se fían del plan: se calculan al ejecutar, sobre la base de la rama del Plan 9** (el commit anterior a la Task 1, el árbol sobre el que el plan corre), y no hay ningún hash de árbol fijado en el plan. Los del plan se leyeron sobre el árbol del Plan 8 antes de su arreglo final (`0acb74c`) y sirven de contraste; el paso 2 corre la prueba sobre ese commit base y, si algún valor difiere, se sustituye en `DIGESTS` por el que imprime la aserción, después de comprobar (comparando `valor metrics` celda a celda) que lo que difiere viene del arreglo final del Plan 8 y no de este plan. Pluxee es el IFRS de la prueba porque etiqueta el principal: la regla apretada de arrendamientos (A5) no le toca. Con la mutación del paso 4 (la fila `ratios.py`) la prueba cae: se comprobó a mano.
5. **Los pins de la primera página que crea el Plan 8, Task 16** (`tests/test_pluxee_note.py`, `tests/test_sec_note_figures.py`) no se tocan aquí: se corrigieron en la Task 13, donde cambia lo que leen.
6. **La cadena de la regla apretada de Unilever (ESEF)** se comprueba con la orden real: sin override, el FCF simple de 2021 a 2025 es un hueco con el motivo nuevo; con un override del concepto de extensión `ul:PaymentOfLeaseLiabilitiesIncludingCapitalOnlyClassifiedAsFinancingActivities` a `lease_principal_paid` el hueco se cierra y la línea guarda los 464 millones de 2021 (el signo lo pone el mapeo). Se comprobó con el motor de antes del plan que la orden y sus argumentos son los buenos (el FCF simple cambia de 6 632 a 6 168 millones, que son los 464 del principal); lo que cambia con este plan es que, antes del override, la celda es un hueco.
7. **Los deterioros habituales (A3) y los datos congelados.** La nota `impairments_recur` sale en la última cifra guardada de Coca-Cola (2025), Micron (2026) e Inditex (2025), y en ninguna de Apple, Walmart, Pluxee, Diageo (20-F) ni Unilever (ESEF); en Unilever (20-F) saldría pero la cifra del último ejercicio es un hueco y un hueco no lleva notas. Lo comprobé a mano con los importes de las cachés congeladas (`tests/golden/KO`, `MU`, `esef/INDITEX`): Coca-Cola, 78, 57, 46, 886 y 1 033 millones de 2021 a 2025; Micron, 63, 101 y 9 en 2022, 2023 y 2025; Inditex, 51, 28, 24, 39 y 13 de 2021 a 2025 (`AdjustmentsForImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss`). La prueba `test_the_note_of_habitual_impairments_is_on_the_last_year_of_the_companies_that_have_them` fija esto. Las otras pruebas del fichero no fijan listas de notas de la última cifra (usan `in`), así que la nota nueva no les mueve nada; y la fila de la primera página de esas tres empresas sin precio guardado se queda en «—», que no lleva notas. Si el motor no la pone donde la prueba la espera, el fallo es de la Task 5 (el `last` de `_figure`) y se arregla allí, nunca aflojando la prueba.
8. **Lo que no se pudo probar.** Las celdas de `tests/test_fcf_normalised_golden.py` dependen del motor de las Tasks 1 a 16, que no existía cuando se escribió el plan: la prueba de claves se ejecutó sobre el árbol de antes, y el esqueleto del otro fichero (las cargas, las órdenes y los argumentos de cada empresa) se ejecutó contra ese mismo árbol hasta la primera lectura de una serie nueva. Los textos y números de cada aserción están calculados a mano y comprobados con `Decimal`, no ejecutados contra el motor final.

- [ ] **Step 1: Crear los dos ficheros de prueba**

`tests/test_fcf_normalised_golden.py`:

```python
"""«FCF normalizado» on the frozen data (Plan 9, Task 17).

Every figure below is the one computed by hand from the printed statements of each company (the spec's table
of «Measured on the frozen data», recomputed with the rules of Part A), in millions of the reporting
currency. The engine's figure must agree to the thousandth where the hand figure is written to the thousandth
(the maintenance capex is an estimate with fractions) and to the unit where it is written as a whole number
because the statements are in whole millions. Micron 2021 (24 of gain on disposal, never read in print) is
not pinned.
"""

from __future__ import annotations

import io
import json
import shutil
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path

import pytest
from golden_support import golden_cache
from test_esef_golden import _cache as esef_cache
from test_pluxee_golden import Pluxee, run

from valor import cli
from valor.metrics.normalised import BRIDGE_ROWS

D = Decimal
M = 10**6
THOUSANDTH = D("0.0006")  # a figure written to the thousandth, as the probe printed it
UNIT = D("0.5")           # a figure the statements print in whole millions
INDITEX = "lei:549300TTCXZOGZM2EY83"
UNILEVER = "lei:549300MKFYEKVRWML317"

US = {
    "AAPL": {2021: "101214", 2022: "103258.522", 2023: "97555", 2024: "96628.628", 2025: "113964.968"},
    "KO": {2021: "8723", 2022: "9358.5", 2023: "9106.214", 2024: "8281.987", 2025: "11505.556"},
    "WMT": {2022: "13470.119", 2023: "11159.481", 2024: "12687.243", 2025: "14026.768", 2026: "14845.299"},
    "MU": {2022: "7497.144", 2023: "-5708", 2024: "4660", 2025: "12751", 2026: "89703"},
}
# cash FCF over normalised, as the percent the spec prints: the last five years and the last three
CONTRAST = {"AAPL": (102, 101, False, "last5"), "KO": (92, 72, True, "last3"),
            "WMT": (133, 139, True, "last5"), "MU": (95, 96, False, "last5")}


class Folder:
    """A data folder of its own: a company fetched offline from a frozen cache."""

    def __init__(self, root: Path, cache: Path, *fetch: str):
        self.env = {"VALOR_DATA_DIR": str(root / "data"), "VALOR_OFFLINE": "1"}
        shutil.copytree(cache, root / "data" / "cache")
        code, out = self.run("fetch", *fetch, "--years", "12")
        assert code == 0, out

    def run(self, *argv: str) -> tuple[int, dict]:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(list(argv), env=self.env)
        return code, json.loads(buf.getvalue())

    def metrics(self, ref: str) -> dict:
        code, out = self.run("metrics", ref, "--years", "12")
        assert code == 0, out
        return out


def cell(out: dict, group: str, name: str, year: int) -> dict:
    return out["series"][group][name][str(year)]


def millions(out: dict, group: str, name: str, year: int) -> Decimal | None:
    value = cell(out, group, name, year)["value"]
    return None if value is None else D(value) / M


def assert_figures(out: dict, name: str, expected: dict[int, str], tolerance: Decimal = THOUSANDTH) -> None:
    for year, want in expected.items():
        got = millions(out, "cash", name, year)
        assert got is not None and abs(got - D(want)) <= tolerance, (name, year, got, want)


def bridge(out: dict, row: str, year: int) -> Decimal:
    """A row of the bridge as it enters the sum, in millions."""
    return D(cell(out, "fcf_bridge", row, year)["value"]) / M


@pytest.fixture(scope="module")
def by_ticker(tmp_path_factory):
    worlds = {}
    for ticker in US:
        folder = Folder(tmp_path_factory.mktemp(f"{ticker.lower()}-b"), golden_cache(ticker), ticker)
        worlds[ticker] = folder.metrics(ticker)
    return worlds


def test_the_figure_of_every_year_is_the_one_computed_by_hand_from_the_statements(by_ticker):
    for ticker, expected in US.items():
        assert_figures(by_ticker[ticker], "fcf_normalised", expected)


def test_the_rows_of_the_bridge_add_up_to_the_figure_in_every_pinned_year(by_ticker):
    for ticker, expected in US.items():
        out = by_ticker[ticker]
        for year in expected:
            parts = [D(cell(out, "fcf_bridge", row, year)["value"]) for row in BRIDGE_ROWS]
            result = D(cell(out, "fcf_bridge", "result", year)["value"])
            figure = D(cell(out, "cash", "fcf_normalised", year)["value"])
            assert sum(parts) == result == figure, (ticker, year)


def test_the_total_capex_twin_is_never_above_the_figure_with_the_maintenance_capex(by_ticker):
    pairs = 0
    for ticker, out in by_ticker.items():
        for year in out["fiscal_years"]:
            low = millions(out, "cash", "fcf_normalised_total_capex", year)
            high = millions(out, "cash", "fcf_normalised", year)
            if low is not None and high is not None:
                pairs += 1
                assert low <= high, (ticker, year, low, high)
    assert pairs >= 20


def test_apple_has_nothing_to_add_back_and_its_bridge_is_profit_plus_depreciation_less_capex(by_ticker):
    apple = by_ticker["AAPL"]
    for year in (2021, 2023, 2025):
        for row in ("impairments", "disposal_gains", "discontinued_ops", "associates", "lease_principal"):
            assert bridge(apple, row, year) == 0, (row, year)
    assert (bridge(apple, "net_profit", 2023), bridge(apple, "da", 2023)) == (D(96995), D(11519))
    assert bridge(apple, "capex", 2023) == D(-10959)  # the floor is the whole capex that year


def test_coca_cola_2024_takes_the_largest_of_several_impairments_and_the_equity_result_net_of_dividends(
        by_ticker):
    ko = by_ticker["KO"]
    # 10,649 + 1,075 + 886 - 1,737 - 802 - 1,789.013 = 8,281.987
    expected = {"net_profit": D(10649), "da": D(1075), "impairments": D(886), "disposal_gains": D(-1737),
                "associates": D(-802), "lease_principal": D(0)}
    for row, want in expected.items():
        assert bridge(ko, row, 2024) == want, row
    assert abs(bridge(ko, "capex", 2024) + D("1789.013")) <= THOUSANDTH
    impairments = cell(ko, "fcf_bridge", "impairments", 2024)
    assert "impairments_largest_of_several" in impairments["notes"]  # 63, 886 and 6: nothing says nested
    assert "J" in impairments["mark"]


def test_walmart_adds_back_the_loss_on_a_disposal_that_the_statements_print_as_negative(by_ticker):
    wmt = by_ticker["WMT"]
    assert bridge(wmt, "disposal_gains", 2022) == D(433)  # GainLossOnSaleOfBusiness = -433: a loss
    assert bridge(wmt, "disposal_gains", 2023) == D(0)
    assert bridge(wmt, "lease_principal", 2026) == D(-891)  # the lease principal is charged once


def test_micron_adds_back_only_the_tagged_impairment_and_charges_no_principal_inside_its_debt(by_ticker):
    mu = by_ticker["MU"]
    assert bridge(mu, "impairments", 2023) == D(101)  # goodwill; the write-down of inventories is not read
    for year in (2022, 2023, 2024, 2025):
        row = cell(mu, "fcf_bridge", "lease_principal", year)
        assert D(row["value"]) == 0 and "leases_inside_debt" in row["notes"] and "J" in row["mark"], year
    assert bridge(mu, "associates", 2024) == D(11)  # the equity result is a loss of 11 and comes back


def test_the_contrast_of_each_company_is_the_one_of_the_spec_table(by_ticker):
    for ticker, (five, three, apart, shown) in CONTRAST.items():
        block = by_ticker[ticker]["fcf_contrast"]
        assert block["pair"] == "cash_vs_normalised", ticker
        assert (round(D(block["last5"]["ratio"]["value"]) * 100),
                round(D(block["last3"]["ratio"]["value"]) * 100)) == (five, three), ticker
        assert (block["apart"], block["shown"]) == (apart, shown), ticker
    ko = by_ticker["KO"]["fcf_contrast"]
    assert (ko["last5"]["apart"], ko["last3"]["apart"]) == (False, True)  # apart only by the last three years


@pytest.fixture(scope="module")
def plx(tmp_path_factory):
    world = Pluxee(tmp_path_factory.mktemp("pluxee-fcf"))
    code, out = run(world.env, "metrics", "PLX", "--years", "12")
    assert code == 0, out
    return out


def test_pluxee_has_the_figure_with_the_whole_capex_and_a_gap_where_the_maintenance_capex_is_needed(plx):
    assert_figures(plx, "fcf_normalised_total_capex", {2024: "105", 2025: "223", 2026: "202"})
    assert_figures(plx, "fcf_normalised_total_capex_before_leases", {2024: "115", 2025: "236", 2026: "218"})
    for year in (2024, 2025, 2026):  # `dep_ppe` is tagged only as a note
        for name in ("fcf_normalised", "fcf_normalised_before_leases"):
            gap = cell(plx, "cash", name, year)
            reason = f"missing_input:dep_ppe@{year}(note_only)"
            assert gap["value"] is None and gap["reason"] == reason, (name, year)


def test_pluxee_2024_bridge_pins_the_da_that_holds_the_impairments_and_the_sign_of_the_disposal(plx):
    assert cell(plx, "fcf_bridge", "result", 2024)["detail"]["which"] == "fcf_normalised_total_capex"
    expected = {"net_profit": D(139), "da": D(89), "impairments": D(0), "disposal_gains": D(3),
                "associates": D(0), "lease_principal": D(-10), "capex": D(-116), "result": D(105)}
    for row, want in expected.items():  # 139 + 89 + 3 - 10 - 116 = 105
        assert bridge(plx, row, 2024) == want, row
    assert "impairments_inside_da" in cell(plx, "fcf_bridge", "impairments", 2024)["notes"]
    assert bridge(plx, "disposal_gains", 2026) == D(-2)  # a gain of 2: the adjustment prints -2
    assert bridge(plx, "result", 2026) == D(202)


def test_pluxee_2024_leaves_the_66_millions_of_the_stake_unread_and_says_so(plx):
    figure = cell(plx, "cash", "fcf_normalised_total_capex", 2024)
    assert "J" in figure["mark"]
    assert any(note.startswith("possible_untagged_adjustment:GainsLossesOnDisposalsOfInvestments")
               for note in figure["notes"])  # the cash received for ePassi, an investing inflow, not a gain
    assert bridge(plx, "disposal_gains", 2024) == D(3)  # only the 3 of the cash-flow adjustment


def test_pluxee_contrast_is_the_simple_fcf_against_the_twin_with_the_whole_capex(plx):
    block = plx["fcf_contrast"]
    assert block["pair"] == "simple_vs_total_capex" and block["apart"] is True
    assert D("1.9") < D(block["last5"]["ratio"]["value"]) < D("2.0")  # 1,033 over 530: 195 %


@pytest.fixture(scope="module")
def inditex(tmp_path_factory):
    folder = Folder(tmp_path_factory.mktemp("inditex"), esef_cache("INDITEX"),
                    "549300TTCXZOGZM2EY83", "--isin", "ES0148396007")
    return folder.metrics(INDITEX)


def test_inditex_has_the_figure_only_with_the_whole_capex_and_before_leases(inditex):
    assert_figures(inditex, "fcf_normalised_total_capex_before_leases",
                   {2021: "5018", 2022: "5606", 2023: "6516", 2024: "6319", 2025: "6689"}, UNIT)
    for year in range(2021, 2026):
        for name in ("fcf_normalised", "fcf_normalised_before_leases"):  # no maintenance capex to estimate
            assert cell(inditex, "cash", name, year)["value"] is None, (name, year)
        charged = cell(inditex, "cash", "fcf_normalised_total_capex", year)  # the principal is not tagged
        assert charged["value"] is None
        assert charged["reason"].startswith(f"missing_input:lease_principal_paid@{year}("), year
    assert inditex["fcf_contrast"] is None


FOUR_FIGURES = ("fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
                "fcf_normalised_total_capex_before_leases")


def recur_note(out: dict, year: int) -> dict[str, bool]:
    """For each of the four figures that has a value in ``year``: does it carry the note of habitual
    impairments?"""
    return {name: "impairments_recur" in cell(out, "cash", name, year)["notes"]
            for name in FOUR_FIGURES if cell(out, "cash", name, year)["value"] is not None}


def test_the_note_of_habitual_impairments_is_on_the_last_year_of_the_companies_that_have_them(
        by_ticker, inditex, plx):
    """A3 on the frozen data. Impairments above zero in three of the last five stored years, by hand from the
    statements: Coca-Cola 2021 to 2025 (78, 57, 46, 886 and 1 033 millions: the largest of the tagged ones
    each year), Micron 2022, 2023 and 2025 (63, 101 and 9: 2024 has none) and Inditex 2021 to 2025 (51, 28, 24,
    39 and 13). Apple, Walmart and Pluxee (whose D&A already holds them) have none. The note is on the figures
    of the last stored year only. Unilever (20-F) is not pinned: its last figure is a gap, and a gap carries no
    note; Diageo (20-F) has one stored figure."""
    for out, last in ((by_ticker["KO"], 2025), (by_ticker["MU"], 2026)):
        shown = recur_note(out, last)
        assert shown and all(shown.values()), (last, shown)
        assert not any(recur_note(out, last - 1).values()), last  # only the last stored year
    shown = recur_note(inditex, 2025)
    assert shown and all(shown.values()), shown  # the figure with the whole capex and before the leases
    assert not any(recur_note(inditex, 2024).values())
    for out, last in ((by_ticker["AAPL"], 2025), (by_ticker["WMT"], 2026), (plx, 2026)):
        shown = recur_note(out, last)
        assert shown and not any(shown.values()), (last, shown)


def test_unilever_and_diageo_20f_have_the_figure_of_2020_and_a_gap_after_it(tmp_path_factory):
    for ticker, want in (("UL", "6452"), ("DEO", "2237")):
        folder = Folder(tmp_path_factory.mktemp(ticker.lower()), golden_cache(ticker), ticker)
        out = folder.metrics(ticker)
        assert_figures(out, "fcf_normalised", {2020: want})
        later = cell(out, "cash", "fcf_normalised", 2021)
        assert later["value"] is None, ticker  # the principal or the capex is not tagged
        for year in (2023, 2024, 2025):  # Diageo's profit of those years has no concept; Unilever's
            assert cell(out, "cash", "fcf_normalised", year)["value"] is None, (ticker, year)


def test_an_ifrs_filer_that_tags_its_principal_only_with_an_extension_has_a_gap_until_an_override(tmp_path):
    folder = Folder(tmp_path, esef_cache("UNILEVER"), "549300MKFYEKVRWML317", "--isin", "GB00BVZK7T90")
    before = folder.metrics(UNILEVER)
    for year in range(2021, 2026):  # 300 to 500 millions a year of rent that today's figure ignores
        gap = cell(before, "cash", "fcf_simple", year)
        assert gap["value"] is None, year
        assert gap["reason"] == f"missing_input:lease_principal_paid@{year}(not_tagged_ifrs_filer)", year
        assert cell(before, "cash", "fcf_normalised", year)["value"] is None  # `da_total` is not tagged
    extension = "ul:PaymentOfLeaseLiabilitiesIncludingCapitalOnlyClassifiedAsFinancingActivities"
    code, out = folder.run("override", UNILEVER, extension, "lease_principal_paid", "--from", "2021-12-31",
                           "--to", "2025-12-31", "--reason", "the principal of the lease liabilities, paid")
    assert code == 0, out
    code, out = folder.run("fetch", "549300MKFYEKVRWML317", "--isin", "GB00BVZK7T90", "--years", "12")
    assert code == 0, out
    after = folder.metrics(UNILEVER)
    for year in range(2021, 2026):
        assert cell(after, "cash", "fcf_simple", year)["value"] is not None, year
    code, accounts = folder.run("accounts", UNILEVER, "--years", "12")
    principal = {line["line_item"]: line["values"] for line in accounts["lines"]}["lease_principal_paid"]
    assert abs(D(principal["2021"]["value"])) == 464 * M  # the extension's 464 millions of 2021
```

`tests/test_fcf_keys_unchanged.py`:

```python
"""What keeps its key keeps its figure (Plan 9, Task 17).

The plan changes the headline cash figure and renames what was a mean, and it tightens one rule of the lease
principal (A5). Every other output of ``valor metrics`` that has the same key must say the same thing as
before: one US filer (Apple) and one IFRS filer (Pluxee, whose principal is tagged, so the tightened rule
does not touch it). Each group is condensed to the value or the reason of each cell (never the marks or the
notes, which this plan adds to on purpose, as ``floor_includes_rou``) and pinned by its SHA-256, taken on the
base of the Plan 9 branch (the commit before its Task 1), before any task of this plan; the readable cells of the cash group are pinned
beside it so that a failure says what moved. To read a group that failed, run ``valor metrics`` on the
fixture at the commit before the plan and compare cell by cell with ``condensed``.
"""

import hashlib
import io
import json
import shutil
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path

import pytest
from golden_support import golden_cache
from test_pluxee_golden import FETCH as PLUXEE_FETCH
from test_pluxee_golden import GOLDEN as PLUXEE_GOLDEN

from valor import cli

D = Decimal
M = 10**6
# The keys that went or came with this plan: the growth of the cash figure (C1) and the new series.
NEW_OR_GONE = {"growth": {"fcf_yoy", "fcf_cagr3", "fcf_cagr5", "fcf_cagr10", "fcf_normalised_yoy",
                          "fcf_normalised_cagr3", "fcf_normalised_cagr5", "fcf_normalised_cagr10"},
               "cash": {"fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
                        "fcf_normalised_total_capex_before_leases"}}
GROUPS = ("returns", "cash", "solidity", "growth", "per_share")


def metrics_of(root: Path, cache: Path, ticker: str, *fetch: str) -> dict:
    env = {"VALOR_DATA_DIR": str(root / "data"), "VALOR_OFFLINE": "1"}
    shutil.copytree(cache, root / "data" / "cache")
    for argv in (("fetch", *fetch, "--years", "12"), ("metrics", ticker, "--years", "12")):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(list(argv), env=env)
        out = json.loads(buf.getvalue())
        assert code == 0, out
    return out


def shown(cell: dict) -> str | None:
    """The value of a cell, or its reason when it has none: what the cell says, without marks or notes."""
    return cell["value"] if cell.get("value") is not None else cell.get("reason")


def condensed(out: dict) -> dict[str, dict]:
    """Per group, the value (or the reason) of every cell of every key that keeps its formula."""
    result: dict[str, dict] = {}
    for group in GROUPS:
        result[group] = {key: {year: shown(cell) for year, cell in cells.items()}
                         for key, cells in out["series"][group].items()
                         if key not in NEW_OR_GONE.get(group, ())}
    for block in ("averages", "stability"):
        result[block] = {key: {name: shown(cell) for name, cell in cells.items()}
                         for key, cells in out[block].items()}
    return result


def digest(group: dict) -> str:
    return hashlib.sha256(json.dumps(group, sort_keys=True).encode()).hexdigest()


def cash_millions(out: dict, key: str, years) -> dict[int, Decimal]:
    return {y: D(out["series"]["cash"][key][str(y)]["value"]) / M for y in years}


# SHA-256 of each condensed group, read on the base of the Plan 9 branch (the commit before its Task 1; the
# fixtures of 2026-10-21 and 2026-11-18, ``valor metrics --years 12``). The values below were read on the
# tree of the Plan 8 before its final fix (``0acb74c``): at execution time they are recomputed on the base
# that the branch really has (Task 17, step 2) and replaced here if they differ.
DIGESTS = {
    "AAPL": {
        "returns": "f1b7d214259f047799d1d6cac91e7651f3f376d21d2614a86cfd3a5d12cfcfd6",
        "cash": "d42ecda503baadd47ea15fb5f8fc7acaeb692de699797f7bbc71ce79bc85352a",
        "solidity": "7af4a31725ea4810cb67d6eb93b18ee2dde7015038b150446e802448ae2fd608",
        "growth": "70f06498442e94534be19f983faf40299e68985ceb9c7d2142f8edc572e4c128",
        "per_share": "a1a5b0c4d580622dbde25cf40fcf550a1f80e599c1f41d4cdd4dc231a294565c",
        "averages": "71795470ffaf1f616d47de2a8f8b398c1732fe7c4c1e494701e56f174b8dc703",
        "stability": "733bd67eb49ea5bd895489e4b13e6eda8203c28f5b9bc78fb0bb6f39f55e9bde",
    },
    "PLX": {
        "returns": "9f21374b6229d69fd5a995f5a6292ed43133a954d6d2e5b7dabfa398ec842790",
        "cash": "5fa19e7599099d911dc987c10b15f327303094756f2f2ea681a895245edd6945",
        "solidity": "0a9e6d7cab299503308ad927ac99ad2ab4595654e8d29acb82041d811837cfb7",
        "growth": "cd73b85cfb489cf3ff7f864a4b2d800e2cd959eee85d442885c588165b641423",
        "per_share": "1f96b58b559eaf09e4e9a505dd934e127fc99ed11bf0f6d75918b5fd9ed2cd5c",
        "averages": "e942ed0a3576fe02a7c70387d15645ede204811b7f75e56c27f00d8d6d761042",
        "stability": "08e5480252ee24f11d96435527dbd05f13a0b695bf6c43de520285295f40a9fd",
    },
}


@pytest.fixture(scope="module")
def apple(tmp_path_factory):
    return metrics_of(tmp_path_factory.mktemp("apple"), golden_cache("AAPL"), "AAPL", "AAPL")


@pytest.fixture(scope="module")
def pluxee(tmp_path_factory):
    return metrics_of(tmp_path_factory.mktemp("pluxee"), PLUXEE_GOLDEN / "cache", "PLX", *PLUXEE_FETCH)


def test_the_cash_fcf_of_apple_and_the_simple_fcf_of_pluxee_are_the_figures_of_before(apple, pluxee):
    # the cash FCF of the spec's table, the contrast (millions; 2022 and 2024 and 2025 carry the estimate)
    got = cash_millions(apple, "fcf", range(2021, 2026))
    want = {2021: D("99288"), 2022: D("114502.522"), 2023: D("99584"), 2024: D("109701.628"),
            2025: D("101738.968")}
    assert all(abs(got[y] - want[y]) <= D("0.0006") for y in want), got
    simple = cash_millions(pluxee, "fcf_simple", range(2024, 2027))
    assert simple == {2024: D(312), 2025: D(397), 2026: D(324)}


@pytest.mark.parametrize("name,group", [(n, g) for n in DIGESTS for g in DIGESTS[n]])
def test_every_output_that_keeps_its_key_keeps_its_figure(apple, pluxee, name, group):
    got = condensed({"AAPL": apple, "PLX": pluxee}[name])[group]
    assert digest(got) == DIGESTS[name][group], (
        f"{name} {group}: a key that keeps its name changed its value or its reason (digest {digest(got)}); "
        "compare `valor metrics` with the one of the commit before this plan, cell by cell")
```

- [ ] **Step 2: Ejecutarlas**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_fcf_normalised_golden.py tests/test_fcf_keys_unchanged.py -q 2>&1 | tail -15
```
Esperado: todo pasa (16 pruebas en el fichero de las cifras y 15 en el de las claves). Si falla alguna, se aplican las decisiones 1 y 2. Si falla la prueba de las claves, la salida dice qué grupo; se compara `valor metrics AAPL --years 12` (o `PLX`) de esta rama con el del commit anterior a la Task 1 celda a celda: una clave que se queda con otra cifra es un efecto no querido de alguna de las Tasks 1 a 16.

Después, la comprobación de que los SHA-256 son los del árbol anterior al plan, sobre el commit anterior a la Task 1 (el padre del commit «feat(chart): seven lines for the normalised FCF, chart 2026.4»):

```bash
BASE=$(git rev-parse "$(git log --format=%H --grep='^feat(chart): seven lines for the normalised FCF' -n 1)^")
git worktree add ../valor-before-plan9 "$BASE"
cp tests/test_fcf_keys_unchanged.py ../valor-before-plan9/tests/
(cd ../valor-before-plan9 && VALOR_REQUIRE_ESEF_GOLDEN=1 PYTHONPATH=$PWD/src ../plan8/.venv/bin/python -m pytest tests/test_fcf_keys_unchanged.py -q 2>&1 | tail -4)
git worktree remove --force ../valor-before-plan9
```
Esperado: `15 passed` sobre ese commit base. Si fallan `test_every_output_that_keeps_its_key_keeps_its_figure[...]` con un digest distinto, se copian al fichero de la rama los que imprime la aserción (solo tras la comparación celda a celda de arriba) y se vuelve a correr este bloque hasta `15 passed`; solo entonces vale el paso 2 anterior sobre la rama. (Si el `.venv` del worktree principal tiene otra ruta, se usa la suya; el worktree provisional no se deja.)

- [ ] **Step 3: Filas de mutación**

```toml
[[mutation]]
task = "p9-17"
file = "src/valor/metrics/ratios.py"
old = '''    return _ratio("sbc_revenue", y, g.v("sbc", y), g.v("revenue", y), "revenue")'''
new = '''    return _ratio("sbc_revenue", y, g.v("sbc", y), g.v("ebit", y), "revenue")'''
tests = ["tests/test_fcf_keys_unchanged.py"]
note = "a key that keeps its name changes its figure"

[[mutation]]
task = "p9-17"
file = "src/valor/metrics/normalised.py"
old = '''    return calc(f"capex_charged@{y}", _negate, maintenance_capex(g, y))'''
new = '''    return calc(f"capex_charged@{y}", _negate, total_capex(g, y))'''
tests = ["tests/test_fcf_normalised_golden.py"]
note = "the figure charges the whole capex where it should charge the maintenance one"

[[mutation]]
task = "p9-17"
file = "src/valor/metrics/normalised.py"
old = '''    if leases_inside_debt(g, y):'''
new = '''    if False:'''
tests = ["tests/test_fcf_normalised_golden.py"]
note = "a year with the leases inside the debt charges the principal a second time"

[[mutation]]
task = "p9-17"
file = "src/valor/metrics/normalised.py"
old = '''lambda a, i: Decimal(0) - a - i'''
new = '''lambda a, i: a + i'''
tests = ["tests/test_fcf_normalised_golden.py"]
note = "a loss on a disposal is taken out instead of added back"

[[mutation]]
task = "p9-17"
file = "src/valor/metrics/normalised.py"
old = '''    if g.concept("da_total", y) == DA_WITH_IMPAIRMENTS:  # the D&A already holds them'''
new = '''    if False:  # the D&A already holds them'''
tests = ["tests/test_fcf_normalised_golden.py"]
note = "the impairments inside the D&A are not recognised and the note disappears"

[[mutation]]
task = "p9-17"
file = "src/valor/metrics/normalised.py"
old = '''        return calc(name, lambda result: Decimal(0) - result, undistributed)  # rule 1'''
new = '''        return calc(name, lambda result: result, undistributed)  # rule 1'''
tests = ["tests/test_fcf_normalised_golden.py"]
note = "the equity result net of dividends is added instead of taken out"

[[mutation]]
task = "p9-17"
file = "src/valor/metrics/contrast.py"
old = '''RATIO_LOW = Decimal("0.80")'''
new = '''RATIO_LOW = Decimal("0.60")'''
tests = ["tests/test_fcf_normalised_golden.py"]
note = "the lower bound of the contrast is so low that Coca-Cola is not apart by its last three years"

[[mutation]]
task = "p9-17"
file = "src/valor/metrics/normalised.py"
old = '''RECUR_YEARS, RECUR_MIN = 5, 3  # impairments in three of the last five stored years recur'''
new = '''RECUR_YEARS, RECUR_MIN = 5, 6  # impairments in three of the last five stored years recur'''
tests = ["tests/test_fcf_normalised_golden.py"]
note = "the habitual impairments of Coca-Cola, Micron and Inditex carry no note"
```

Cada `old` aparece una vez en su fichero (los de `normalised.py` están en las funciones `capex_charge`, `lease_charge`, `disposal_gains`, `impairments` y `associates`; si una tarea posterior movió una de esas líneas, se cita el texto tal como está y se conserva su efecto). Todas caen por una aserción de las pruebas de la lista: la primera, por el SHA-256 del grupo `cash` de Apple (se comprobó en el árbol de antes del plan); las demás, por la cifra de un año de Apple, Walmart, Micron, Pluxee o Coca-Cola (la última, por `ko["last3"]["apart"]`).

- [ ] **Step 4: Suite, `ruff`, mutaciones y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q 2>&1 | tail -15
.venv/bin/ruff check .
PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task p9-17
git add -A tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test(fcf): the normalised FCF of each frozen company by hand and the keys that must not change" -m "$TRAILERS"
```
Esperado de `tools/mutate.py`: ocho `KILLED (assertion)`.

## Task 18: [controlador] La medida de aceptación sobre copias de la carpeta de datos

Aquí se miden los criterios 1 a 6 de «Acceptance» de la spec y se deja dicho qué empresas guardadas se quedan sin cifra y por qué. **Solo la hace el controlador**: lee la carpeta de datos real, que ningún implementador puede leer. Nada de esta tarea escribe en la carpeta real, en `valor-entregas` ni en la configuración.

**Condición de entrada.** Las Tasks 1 a 17 hechas, cada una con su informe y su revisión (`revisor-codigo`), y la suite entera en verde en la punta de la rama que se mide.

**Decisiones de la tarea.**
1. **Todo corre sobre copias.** `cp -a "$HOME/.local/share/valor" "$M/datos"` se hace una vez y todas las órdenes de esta tarea llevan `VALOR_DATA_DIR="$M/datos"` y `VALOR_OFFLINE=1`. La carpeta real no se abre, ni siquiera para leer.
2. **El motor es el de esta rama**, con el intérprete del worktree y `PYTHONPATH` apuntando a su `src` (el modo editable del `.venv` apunta al árbol principal). No se usa el `valor` instalado.
3. **Cada empresa guardada empieza `stale_data`.** Es lo que pide la spec y la Task 1: el gráfico pasa de `2026.3` a `2026.4`, así que ninguna empresa guardada es legible hasta que se vuelva a hacer `valor fetch`. El paso 2 lo comprueba antes de arreglarlo: si alguna empresa se abre sin `fetch`, la Task 1 está mal y se para.
4. **`valor fetch` offline lee de la caché que viaja con la copia.** Los argumentos de cada empresa son los de su alta: el ticker para una de la SEC; el LEI y `--isin` para una ESEF; para una de PDF, `valor pdf-recheck` en lugar de `fetch`. La orden exacta de cada una la dice el mensaje `stale_data` de su `metrics` y, si hace falta el ISIN, el controlador lo toma del ledger de la empresa. **Si una empresa no tiene su filing en la caché, no se hace red**: se apunta como «no medida» y se sigue.
5. **Qué se espera de la medida.** Diageo y Unilever (20-F y ESEF) quedan sin cifra de FCF normalizado en los años en que su beneficio, su amortización o su principal de arrendamientos están etiquetados con una extensión: se dice, no se arregla (A6 de la spec). Una empresa de la SEC con las cuatro partidas etiquetadas tiene cifra. Una desviación de esto se apunta con su motivo.

- [ ] **Step 1: Preparar la copia y las funciones**

```bash
M=/home/josemi/valor-plan9-medida
mkdir -p "$M"
cat > "$M/vars.sh" <<'SH'
W=/home/josemi/Software/Repos/value-analyst/.worktrees/plan8
MAIN=/home/josemi/Software/Repos/value-analyst
M=/home/josemi/valor-plan9-medida
TRAILERS='Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_018sEc4ryqriprzoMZEF8pvu'
val() {   # val <src del motor> <carpeta de datos> <argumentos de valor...>
  PYTHONPATH="$1/src" VALOR_OFFLINE=1 VALOR_DATA_DIR="$2" "$W/.venv/bin/python" \
    -c 'import sys; from valor.cli import main; sys.exit(main())' "${@:3}"
}
SH
. "$M/vars.sh"
pgrep -af 'bin/[v]alor|valor[.]mcpserver' || echo "ningún proceso de valor"
cp -a "$HOME/.local/share/valor" "$M/datos"
val "$W" "$M/datos" status | python3 -c 'import json,sys; [print(c["ticker"], c.get("company_id")) for c in json.load(sys.stdin)["companies"]]'
```
Esperado: la lista de empresas guardadas. Las órdenes de los pasos siguientes se repiten por cada una.

- [ ] **Step 2: Comprobar que ninguna se abre antes del `fetch`**

```bash
. /home/josemi/valor-plan9-medida/vars.sh
for T in $(val "$W" "$M/datos" status | python3 -c 'import json,sys; print(*[c["ticker"] for c in json.load(sys.stdin)["companies"]])'); do
  val "$W" "$M/datos" metrics "$T" --years 12 > "$M/stale-$T.json"; echo "$T exit=$? $(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("code") or d.get("error",{}).get("code"))' "$M/stale-$T.json")"
done
```
Esperado: cada línea con `exit=1` y `stale_data`. Una empresa que sale con 0 es un fallo de la Task 1 y se para aquí.

- [ ] **Step 3: `valor fetch` de cada empresa, sobre la copia, y medir**

Por cada empresa, la orden que dijo el paso 2 (SEC: `valor fetch <TICKER> --years 12`; ESEF: `valor fetch <LEI> --isin <ISIN> --years 12`; PDF: `valor pdf-recheck <empresa>`), con `val "$W" "$M/datos"` delante. Después:

```bash
. /home/josemi/valor-plan9-medida/vars.sh
cat > "$M/measure.py" <<'PY'
import json, sys
out = json.load(open(sys.argv[1]))
row = out["series"]["cash"]["fcf_normalised"]
years = sorted(out["fiscal_years"])
have = [y for y in years if row[str(y)]["value"] is not None]
reasons = sorted({row[str(y)].get("reason") or "" for y in years if row[str(y)]["value"] is None})
print(sys.argv[2], "con cifra:", len(have), "de", len(years), "| motivos de los huecos:", reasons)
print("   contraste:", out["fcf_contrast"] and (out["fcf_contrast"]["pair"], out["fcf_contrast"]["apart"], out["fcf_contrast"]["shown"]))
notes = {n for y in years for n in row[str(y)].get("notes", ()) if n.startswith("possible_untagged_adjustment:")}
judged = [y for y in years if row[str(y)]["value"] is not None and "J" in (row[str(y)].get("mark") or "")]
print("   posibles ajustes sin etiquetar:", len(notes), sorted(notes)[:12], "| años con J:", len(judged))
PY
# primero UNA empresa: `measure.py` lee claves de la salida de `metrics` (`series.cash.fcf_normalised`,
# `fiscal_years`, `fcf_contrast`, `notes`, `mark`) que nadie ha ejecutado todavía; si una no existe, se
# arregla el guion aquí y no tras recorrer todas las empresas
T1=<un ticker de la SEC>
val "$W" "$M/datos" metrics "$T1" --years 12 > "$M/despues-$T1.json" && python3 "$M/measure.py" "$M/despues-$T1.json" "$T1"
for T in <los tickers>; do val "$W" "$M/datos" metrics "$T" --years 12 > "$M/despues-$T.json"; python3 "$M/measure.py" "$M/despues-$T.json" "$T"; done
```
Esperado: una línea por empresa. Se guarda la tabla en `$M/medida.md` (empresa, años con cifra, motivo de cada hueco, par y aviso del contraste, **y cuántas notas `possible_untagged_adjustment` y cuántos años con J salen por empresa**: la Task 7 reconoce los conceptos por su nombre y puede añadir ruido; si una empresa sale con más de unas pocas notas, o con J en casi todos los años por conceptos que no son un ajuste, se dice a Josemi y se decide entre afinar `term_of` o quitar la Task 7, que es separable). **Lo que el controlador no se ha esperado** se apunta aparte con su motivo.

- [ ] **Step 4: La tabla de mercado de Pluxee con caja propia: si no cabe en una página, se para**

`market_table` no pagina (se imprime con `table()` y no con `paged()`, a diferencia de las tablas de métricas), y este plan le añade las cinco rentabilidades normalizadas con sus rangos y sus gemelas de caja propia: con la caja propia registrada, la tabla de Pluxee puede pasar de unas treinta líneas a unas 50-54, y una tabla de más de las 43 líneas de una página apaisada se parte en el PDF. Se mide sobre la copia, con la caja propia que ya tiene registrada la empresa:

```bash
. /home/josemi/valor-plan9-medida/vars.sh
val "$W" "$M/datos" report-tables PLX --years 12 > "$M/tablas-PLX.json"
PYTHONPATH="$W/src" "$W/.venv/bin/python" - "$M/tablas-PLX.json" <<'PY' | tee -a "$M/medida.md"
import json, sys
from valor.report import BLOCK_BUDGET, block_lines
tables = json.load(open(sys.argv[1]))["tables"]
for name in ("market", "metrics_cash", "metrics_solidity"):
    print(f"PLX {name}: {block_lines(tables[name])} líneas (presupuesto de una página: {BLOCK_BUDGET})")
PY
```
Anotar en `$M/medida.md` las líneas de `market` de Pluxee. Después, el controlador renderiza el PDF de Pluxee con la orden de la skill (`valor render-pdf` y `valor check-pdf`) y mira los hallazgos. **Si `check-pdf` da `table_split` sobre `market`** (o `market` pasa de las 43 líneas de la página apaisada), el controlador **se detiene y se lo dice a Josemi**: hace falta paginar `market_table` (una tarea más, fuera de este plan) o quitar filas, y no se arregla aquí con una excepción en el guardia. Sin caja propia (el caso de las otras empresas) la tabla tiene bastantes menos líneas y no se espera el problema; se mide igual con el mismo guion para cada empresa de la lista.

- [ ] **Step 5: Los criterios sobre datos congelados (4 a 6) y la suite**

```bash
. /home/josemi/valor-plan9-medida/vars.sh
cd "$W"
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q \
  tests/test_fcf_normalised_golden.py tests/test_fcf_keys_unchanged.py tests/test_fcf_normalised_bar.py \
  tests/test_fcf_labels.py tests/test_keyfigures.py tests/test_pluxee_note.py tests/test_sec_note_figures.py 2>&1 | tail -6
```
Esperado: todo verde. Cada criterio de la spec tiene su prueba: el 1, la suite, las mutaciones y `ruff`; el 2, `tests/test_fcf_normalised_bar.py::test_the_two_worlds_have_the_same_figure_in_each_contract_year_though_the_profit_differs` y `test_the_rent_is_in_the_figure_exactly_once_in_each_regime`; el 3, `tests/test_fcf_normalised_golden.py`; el 4, `tests/test_pluxee_note.py` (la primera página con «Rentabilidad FCF normalizado con todo el capex sobre VE ajustado (2026)», su nota, los 202 millones, el rango 2024-2026, el aviso del contraste y la frase de la caja del cliente); el 5, `tests/test_sec_note_figures.py` (Coca-Cola con aviso sobre 2023-2025, Apple y Micron sin él); el 6, `tests/test_fcf_labels.py`. **Una celda de la spec que el motor no reproduce no se maquilla**: se compara con el estado impreso, se dice en `$M/medida.md` y se resuelve en el registro con el controlador (decisión 2 de la Task 17).

- [ ] **Step 6: Anotar**

En `$M/medida.md`: la tabla del paso 3, las líneas del paso 4, el resultado del paso 5 y cualquier diferencia. No hay commit en esta tarea.

---

## Task 19: [controlador] Copia de seguridad, fusión local y `valor fetch` de cada empresa guardada

**No necesita un «adelante» aparte**: las fusiones locales están preautorizadas y el paso es reversible (copia fechada primero). Condición: Task 18 hecha sin ningún criterio incumplido (o con cada uno dicho a Josemi) y una revisión final de la rama por `revisor-codigo` (y por `expert-witness` si Josemi lo pide). Es el despliegue del plan: **no se cierra ningún proceso**.

**Decisiones de la tarea.**
1. **No hay migración de esquema.** Este plan no cambia el almacén: solo las versiones del gráfico, de los mapeos y de la tabla de etiquetas de PDF. Por eso cada empresa guardada pasa a `stale_data` hasta que se hace `valor fetch` (o `valor pdf-recheck`), y el servidor MCP, que solo lee, devuelve ese motivo hasta entonces.
2. **La fusión es local** (`git merge --ff-only`) y la rama ya lleva `main` si el controlador la unió antes. Sin `push`, sin PR.
3. **El `fetch` real es offline** (`VALOR_OFFLINE=1`) donde la caché lo permite: los filings ya están guardados y no se espera ninguna descarga. Si una empresa necesita red, se le pregunta a Josemi antes.
4. **Vuelta atrás.** `STAMP` está en `$M/vars.sh`. Se restaura con `rm -r` de la carpeta y `cp -a` de la copia fechada, y con `git -C "$MAIN" reset --hard "$(cat "$M/main-antes.txt")"` para la fusión. Las copias fechadas no se borran sin orden de Josemi.

- [ ] **Step 1: Puerta previa**

```bash
. /home/josemi/valor-plan9-medida/vars.sh
cd "$W" && git status --porcelain                     # vacío
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -4
.venv/bin/ruff check .
git -C "$MAIN" status --porcelain                     # vacío
git -C "$MAIN" rev-parse main > "$M/main-antes.txt"
pgrep -af 'bin/[v]alor|valor[.]mcpserver' || echo "ningún proceso de valor"
```
Esperado: todo verde y limpio. **Si `pgrep` lista un proceso de `valor`, el controlador se detiene y se lo dice a Josemi.**

- [ ] **Step 2: Copia de seguridad fechada y verificada**

```bash
. /home/josemi/valor-plan9-medida/vars.sh
echo "STAMP=$(date +%Y-%m-%d-%H%M)" >> "$M/vars.sh"; . "$M/vars.sh"
cp -a "$HOME/.local/share/valor" "$HOME/.local/share/valor.copia-$STAMP"
cmp "$HOME/.local/share/valor/valor.sqlite" "$HOME/.local/share/valor.copia-$STAMP/valor.sqlite" && echo "copia ok"
```
Esperado: `copia ok`.

- [ ] **Step 3: Fusionar en local**

```bash
. /home/josemi/valor-plan9-medida/vars.sh
git -C "$MAIN" merge --ff-only feat/plan8-note
git -C "$MAIN" log --oneline -3
```
Esperado: avance rápido. Si `main` se movió desde la Task 18, se une a la rama, se repite la puerta previa y se vuelve aquí.

- [ ] **Step 4: `valor fetch` de cada empresa guardada**

Con el `valor` del árbol principal ya con el plan, y sobre la carpeta real (`VALOR_OFFLINE=1`, sin `VALOR_DATA_DIR`), la orden de cada empresa, la misma que se usó en la Task 18, paso 3:

```bash
. /home/josemi/valor-plan9-medida/vars.sh
V="env VALOR_OFFLINE=1 $MAIN/.venv/bin/valor"
$V fetch <TICKER> --years 12                      # una empresa de la SEC
$V fetch <LEI> --isin <ISIN> --years 12           # una ESEF
$V pdf-recheck <empresa>                          # una de PDF
$V metrics <TICKER> --years 12 > "$M/real-<TICKER>.json"; echo "exit=$?"
```
Después, por empresa, `metrics` sale con 0 y `series.cash.fcf_normalised` existe. Los tickers, LEI e ISIN son los de la lista del paso 1 de la Task 18. **Una empresa no medida en la Task 18 por falta de caché se le dice a Josemi y se deja sin tocar.**

- [ ] **Step 5: El servidor MCP y la skill**

```bash
pgrep -af 'bin/[v]alor-mcp|valor[.]mcpserver' || echo "ningún servidor MCP en marcha"
```
Si hay un proceso, **no se cierra**: se le dice a Josemi que ya se puede reiniciar. La skill (el plugin) corre el mismo motor y su contrato pasa a `2026.8`: se actualiza la instalación del plugin y se reinicia la sesión de Claude Code que la use. El comando de actualización no se ha comprobado en este plan: se mira con `claude plugin --help`.

- [ ] **Step 6: Anotar**

En `$M/medida.md`: los hashes de `main` antes y después, el nombre de la copia y el resultado del paso 4. No hay commit en esta tarea.

---

## Task 20: [controlador] La decisión 0015, `docs/PENDIENTES.md` y el README

Cierra el plan con lo medido. Es documentación en el árbol principal (`main`, ya con la rama dentro tras la Task 19): sin `push`.

**Decisiones de la tarea.**
1. **La decisión 0015 es de «lo medido»**, con el formato de las anteriores (`# 0015 — …`, `Date:` y una línea de qué contiene; luego una sección por pregunta con la evidencia, el comando que la produjo y la fecha). No lleva copiada la nota de nadie: cifras, recuentos y las frases de las preguntas.
2. **Las dudas se dicen**: toda celda de la spec que el motor no reproduce, con el estado impreso que lo resuelve; y cada criterio de «Acceptance» incumplido, con su cifra. No se maquilla.
3. **`docs/PENDIENTES.md`**: se añade la sección «Plan 9: FCF normalizado (hecho, fecha)» con lo que queda abierto: el concepto de extensión que Diageo y Unilever no etiquetan (el `valor override` a mano), la rebaja de existencias de Micron que el motor no suma de vuelta (`tests/test_adjustments.py::test_the_scan_lists_what_no_line_reads_by_year_term_and_name`, que ya fija que el `ImpairmentOfInventory` no sale en la lista, y `tests/test_fcf_normalised_golden.py::test_micron_adds_back_only_the_tagged_impairment_and_charges_no_principal_inside_its_debt`), los conceptos NIIF sin verificar (los de `IFRS_UNSEEN` de `tests/test_fcf_chart.py`, los que el paso 2 de la Task 1 no halló en ninguna fixture y los nombres NIIF de las pruebas de las Tasks 3 y 7, escritos de memoria: se comprueban contra la taxonomía cuando haya una empresa NIIF que los etiquete), el año 2021 de Micron sin fijar, y la nota de pago de Pluxee del Plan 8, que sigue esperando al criterio 7.
4. **README**: la línea que dice qué plan sigue pasa a decir que el Plan 9 está hecho y qué cambió (la cifra titular es «FCF normalizado», anual, desde el beneficio; la media de cinco años es `fcf_cash_means`; las empresas guardadas piden `valor fetch`).

**Files**
- Create: `docs/decisions/0015-normalised-fcf.md`
- Modify: `docs/PENDIENTES.md`, `README.md`

- [ ] **Step 1: La decisión 0015**

Se escribe a partir de `$M/medida.md`, con estas secciones (una frase de cabecera con las fechas, como la 0013):
1. «The formula» (la de A1, término a término, y qué no se suma de vuelta: pago en acciones, capital circulante, impuestos diferidos).
2. «Measured on the frozen data» (la tabla de celdas de la spec, con las cifras del motor al lado y **la diferencia dicha** donde la haya).
3. «Stored companies» (la tabla del paso 3 de la Task 18: años con cifra, motivo de cada hueco).
4. «The criteria» (cada uno de los siete de «Acceptance»: cumplido o no, con la cifra o el hallazgo).
5. «Deployment» (la copia fechada, el `valor fetch` de cada empresa, el servidor MCP y la skill `2026.8`).
6. «Doubts» (las del paso 2 de las decisiones y las «Dudas para el controlador» de este plan que se resolvieron).
7. «What it changes in later plans».

- [ ] **Step 2: `docs/PENDIENTES.md` y `README.md`**

Se editan como dicen las decisiones 3 y 4 (con `Edit`: cada texto antiguo aparece una vez).

- [ ] **Step 3: Comprobar y commit**

```bash
. /home/josemi/valor-plan9-medida/vars.sh
cd "$MAIN" && git status --short               # solo los tres ficheros
.venv/bin/ruff check .
git add docs/decisions/0015-normalised-fcf.md docs/PENDIENTES.md README.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "docs(decision): 0015, the normalised FCF; the pending list after Plan 9" -m "$TRAILERS"
```
Después, el controlador limpia lo que creó fuera del repositorio: el worktree se retira solo cuando Josemi lo diga, `$M` se conserva hasta que lo diga y las copias fechadas de la Task 19 **no se borran sin su orden**.

## Lo que este plan deja fuera, y quién lo recoge

- **Un concepto de extensión que Diageo y Unilever no etiquetan** (beneficio, amortización, principal de arrendamientos, plusvalías): `valor override` a mano, por empresa. La spec lo dice (A6) y la Task 18 lo mide.
- **La rebaja de existencias de Micron y el resto de partidas del negocio que el beneficio ya recoge**: no se suman de vuelta (decisión de la spec).
- **El año 2021 de Micron** (24 de ganancia en una venta, que no se leyó en la impresión): no se fija.
- **La nota de pago de Pluxee del Plan 8**: criterio 7 de «Acceptance», fuera de este plan.
- **El servidor MCP en producción y la fase 2 (Hermes)**: fuera.

## Comprobación previa al choque de ficheros (pre-flight)

Una fila por cada par de tareas que comparten fichero o interfaz, y una por cada fila de mutación de un plan anterior cuyo `old` mueve una tarea, con su sustituta.

### Ficheros e interfaces compartidos

| Fichero o interfaz | Tareas | Qué comparten | Cómo se evita el choque |
|---|---|---|---|
| `src/valor/metrics/capex.py` | 2 y 6 | la Task 2 añade una rama a `lease_principal`; la 6 cambia la rama `floor_from_da_total` de `capex_floor` | regiones distintas; la 6 cita el texto de `capex_floor`, no una línea |
| `src/valor/metrics/normalised.py` | 3, 4, 5 y 7 | la 3 lo crea con `impairments` y `recurs`; la 4 añade `associates`; la 5 añade `disposal_gains`, `discontinued_ops`, `rows`, las cuatro cifras (con la nota `impairments_recur`) y el puente; la 7 reescribe el cuerpo de `_figure` para añadir la marca J de ajuste posible, conservando las dos líneas de la nota de la 5 | cada tarea añade debajo de lo que la anterior dejó; los anclajes son los nombres de función |
| `src/valor/reasons.py` | 2, 3, 4, 5, 6, 7, 8, 11, 12, 13, 14 | notas, motivos y `DERIVED_NAMES_ES`; la nota `possible_untagged_adjustment` la registra la 7 y su frase completa (`judgement_sentence`) la añade la 11 | cada tarea cita la línea de la tarea anterior tras la que inserta (decisión 13) |
| `src/valor/analysis.py` | 2, 7, 8, 9, 10 | la 2 y la 7 pasan argumentos a `Grid`; la 8 cambia `GROWTH_SERIES`, `YEARLY` y el nombre del bloque; la 9 añade rentabilidades; la 10 añade el contraste | cada tarea nombra el texto que sustituye o antes del que inserta |
| `src/valor/calc.py` y `tests/metric_support.py` | 2 y 7 | `Grid.__init__` gana `standard` y luego `possible_adjustments` | la 7 parte del `Grid(…, standard=None)` que dejó la 2 |
| `tests/test_chart_closure.py` (`ROLES`) | 1, 3, 4, 5 | los roles de las líneas nuevas | cada tarea añade su línea; la 1 deja las siete como `display` |
| `src/valor/report.py` | 8, 9, 11, 12, 13, 14 | la 8 cambia una fila del crecimiento; la 9 `_yield_label` (las claves nuevas y los extremos del rango) y restringe `drawn_simple`; la 11 las tablas, las etiquetas viejas de caja y `unknowns_tables`; la 12 el puente; la 13 las notas; la 14 las filas de la comparación | la 9 deja `report-tables` entero en verde con las claves que ya salen de `analyse`; la 11 solo cambia el texto de las claves viejas; el resto, regiones distintas |
| `src/valor/compare.py` | 2, 7 y 14 | `Grid(...)` en las dos primeras; las filas en la 14 | regiones distintas |
| `src/valor/keyfigures.py` | 13 | solo la 13 | |
| Resumen de Apple (`APPLE_DIGEST`, pruebas de análisis) | 8, 9 y 10 | cada una añade claves a la salida de Apple | cada tarea vuelve a fijar el resumen y lo dice en su informe |
| `tests/test_report.py`, `tests/test_basis_labels.py` | 9, 11, 13 y 14 | etiquetas fijas | cada tarea cambia solo las filas que mueve |
| `tests/test_unknowns.py` | 11 | tres aserciones con «Rentabilidad FCF sobre VE ajustado (5 años)» | solo la 11 |
| `tests/test_report_cli.py` | 12 y 13 (y Plan 8, Task 16) | el final del orden de las tablas (12) y la nota al pie de la historia corta (13) | pruebas distintas del mismo fichero |
| `tests/delivery_support.py`, `tests/test_skill_template.py`, `tests/test_report_golden.py`, `tests/test_golden_peers.py` | 12 | el puente es una tabla más de la corrida: la nota de prueba, la plantilla y el orden fijado | solo la 12 |
| `tests/test_discontinued.py` | 8 | el grupo `fcf_bridge` y las cuatro cifras cambian con un resultado interrumpido | solo la 8 |
| `tests/test_pluxee_note.py`, `tests/test_sec_note_figures.py`, `tests/test_report_cli.py` | 13 (y Plan 8, Task 16) | pins de la primera página | los corrige la 13, donde cambia lo que leen (decisión 14) |
| `src/valor/data/labels_pdf.toml` | 15 | solo la 15 | |
| `plugin/skills/value-analyst/SKILL.md`, `contract.toml` | 16 (y Plan 8, Task 14) | el contrato `2026.7` pasa a `2026.8` | la 16 parte del `2026.7` que dejó el Plan 8 |
| `tools/mutations.toml` | todas | filas `p9-N` | solo se añade; ninguna fila vieja se edita: las dieciséis que se rompen están en la tabla siguiente |

### Filas de mutación de planes anteriores que este plan deja `BROKEN` por diseño

`tools/mutations.toml` solo se añade (restricción global «Mutaciones»). Estas dieciséis filas tienen un `old` que una tarea de este plan mueve o reescribe: con el plan aplicado, `tools/mutate.py` las da `BROKEN` (el `old` ya no aparece una vez) y no se tocan. Cada una tiene una fila `p9-N` nueva que cubre lo mismo sobre el código nuevo. Se buscaron con un recorrido de todas las filas de `report.py`, `reasons.py`, `keyfigures.py`, `analysis.py`, `capex.py`, `compare.py`, `calc.py`, `cli.py`, `market.py`, los dos mapeos, `chart.toml`, `labels_es.toml`, `labels_pdf.toml`, `SKILL.md`, `contract.toml` y `note.md` contra cada texto que una tarea cambia, y contra las funciones que una tarea sustituye entera (`key_rows`, el bloque de `metrics_cash`, las tres filas de `RATIOS`, `WINDOWED`): ninguna otra fila de un plan anterior tiene su `old` en un texto que este plan cambie, ni queda con su `old` repetido (los de `key_rows` y los de `choose` que no cambian siguen una vez cada uno). Contra el HEAD `5c547e5` se miraron una a una las ocho filas que añadieron `cb1b72f` y `5c547e5` (tres `p8-16` y cinco `p8-final`): solo una, la de `own_market`, la rompe este plan (la de `drawn += simple(…)` de `market_table` y las de `COMPARE_FUNDS_LINE`, `has_client_funds_in`, `RAW_CODE` y la del tipo de celda de Graham quedan intactas); la fila `p8-7` de `owncash.py` ya estaba rota antes de este plan.

| Fila vieja (tarea, fichero, nota) | La rompe | Qué cambia | Fila que la sustituye |
|---|---|---|---|
| `task = 20`, `chart.toml`, «the chart goes back to the old version» | 1 | `version = "2026.3"` pasa a `"2026.4"` | `p9-1`, misma nota, `old` `2026.4` y `new` `2026.3`, pruebas `tests/test_chart.py` |
| `p4-6`, `report.py`, «the notes of judgement are not explained» | 11 | la línea de `_explained(…)` gana `reasons.judgement_sentence(…) or` | `p9-11`, misma nota, pruebas `tests/test_unknowns.py` |
| `p8-4`, `report.py`, «the closing line goes after the accounting basis lines» | 11 | `contrast_line` se mete entre `extra += closing` y `if name in REVENUE_TABLES:` | `p9-11`, misma nota, pruebas `tests/test_short_history.py` |
| `p3-7`, `report.py`, «the LTM ratios come before the interim balance sheet they rest on» | 12 | `TABLE_ORDER` acaba en `"compare", "fcf_bridge", "unknowns")` | `p9-12`, misma nota y pruebas |
| `p8-5`, `keyfigures.py`, «a not-meaningful preferred measure falls back» | 13 | `choose` usa `is_rule(first.cell)` | `p9-13`, misma nota y pruebas |
| `p8-5`, `keyfigures.py`, «a preferred measure with mark C is refused instead of shown as today» | 13 | `Choice(…)` gana `ends=first.ends` | `p9-13`, misma nota y pruebas |
| `p8-6`, `report.py`, «the summary drops the pending-filing line» | 13 | la línea `extra = […]` del resumen gana `*contrast_warning(analysis)` | `p9-13`, misma nota, pruebas `tests/test_report_rows.py` |
| `p8-6`, `keyfigures.py`, «the simple FCF note says «se usa» of a figure the summary may refuse» | 13 | «el FCF del motor» pasa a «el FCF de caja» | `p9-13`, misma nota y pruebas |
| `13`, `compare.py`, «the FCF is left in the reporting currency» | 14 | `"fcf": flow(capex.fcf(g, last))` pasa a `"fcf_normalised": flow(normalised.fcf_normalised(g, last))` | `p9-14`, misma nota y pruebas |
| `13`, `compare.py`, «the FCF yield reads the full-history mean instead of the last five years» | 14 | la fila `fcf_yield_adjusted_last5` pasa a `fcf_normalised_yield_adjusted` | `p9-14`, nota «the adjusted yield row reads the conservative yield» |
| `13`, `compare.py`, «the conservative yield reads the adjusted one» | 14 | la fila `fcf_yield_conservative_last5` pasa a `fcf_normalised_yield_conservative` | `p9-14`, nota «the conservative yield reads the one with the leases» |
| `final`, `compare.py`, «I2: the with-leases yield is not marked as a window row» | 14 | `WINDOWED = {"roic_avg_last5": "last5"}` | `p9-14`, nota «the yield of the last fiscal year is marked as a window row» |
| `final`, `compare.py`, «I2: the average ROIC is not marked as a window row» | 14 | idem | `p9-14`, nota «the average ROIC is not marked as a window row» |
| `final`, `report.py`, «m3: the conservative yield is left out of the balance-lag line» | 14 | `COMPARE_EV_ROWS = ("ev_ebit", *COMPARE_YIELD_ROWS)` | `p9-14`, nota «the balance line forgets the conservative yield» (ya estaba entre las de la tarea) |
| `p8-14`, `contract.toml`, «the contract keeps the old version» | 16 | `version = "2026.7"` pasa a `"2026.8"` | `p9-16`, nota «the contract keeps the version of Plan 8» (ya estaba entre las de la tarea) |
| `p8-final`, `analysis.py`, «the own-cash market block is built from the unfiltered records» | 9 | `own_market = _own_cash_market(g, last, m, own, norm, simple)` pasa a llevar `stored, fcf_window` | `p9-9`, misma nota, pruebas `tests/test_analysis_own_cash.py` |

Las demás filas de `p8-5` (`choose`, `key_rows`) no se rompen: la Task 13 cambia en `choose` solo las tres líneas que cita, y `key_rows` se sustituye entero pero conserva, línea por línea, las que mutan `p8-5` (`simple = …`, `note=FEWER_YEARS_NOTE if n != 10 …`), `p8-10` (`whole = …`, `if own:`) y `p8-16` (`plan = [*plan[:3], …]`). La fila de `p8-5` con `old = '''    return [choose(measures, client_funds=funds_last) for measures in rows]'''` ya salía `BROKEN` antes de este plan (la dejó rota el Plan 8, Task 13): no es de este plan y se cuenta en «Dudas para el controlador».

## Autorrevisión

**Cobertura de la spec.**

| Spec | Tarea(s) |
|---|---|
| A1 (fórmula, término a término) | 3, 4, 5 |
| A1, ajuste posible sin etiquetar | 7 |
| A2 (cuatro cifras) | 5 |
| A3 (deterioros) | 3 |
| A4 (asociadas) | 4 |
| A5 (arrendamientos, una vez por régimen) | 2, 5, 6 |
| A6 (lo que el motor no ve) | 7, 16 |
| B (gráfico, mapeos, etiquetas, PDF) | 1, 15 |
| C1 (series y puente) | 5, 8 |
| C2 (la media pierde el nombre) | 8 |
| C3 (rentabilidad y rango) | 9 |
| C4 (contraste) | 10 |
| D1 (primera página) | 13 |
| D2, D3 (tablas) | 11 |
| D4 (puente en el anexo) | 12 |
| D5 (comparación) | 14 |
| D6 (skill, plantilla, contrato) | 16 |
| «Errors», «Testing» | cada tarea; 17 |
| «Deployment» | 19 |
| «Acceptance» 1 a 6 | 17, 18 |
| «Acceptance» 7 | fuera del plan |
| Decisión 0015 | 20 |

**Marcadores de relleno.** En las Tasks 1 a 17 no hay ninguno: el código es completo. Las Tasks 18 y 19 llevan `<los tickers>` y el nombre de cada empresa guardada, que solo el controlador conoce.

**Nombres coherentes.** Las cuatro cifras (`fcf_normalised`, `fcf_normalised_before_leases`, `fcf_normalised_total_capex`, `fcf_normalised_total_capex_before_leases`), `BRIDGE_ROWS` y `bridge_row` (Task 5) son los que leen las Tasks 8, 9, 10, 12, 13, 14 y 17. `fcf_cash_means` (Task 8) lo leen la 9, la 13 y la 16. `contrast.fcf_contrast` (Task 10) lo leen la 11, la 13 y la 17.

**Segunda y tercera ronda de correcciones.** Anclajes de las Tasks 9 a 16 contrastados con `5c547e5`, el HEAD final del Plan 8 (decisión 14 y duda 15): `analyse` filtra la caja propia por fondos de clientes, `simple_yields` y `_YEARS_LIST` ya no existen y el plan no los usa, y las gemelas de caja propia de la Task 9 salen del `own` filtrado (el `run` de `tests/test_analysis_fcf_yields.py` lleva `restricted_cash`); las Tasks 11, 12 y 13 acaban con una corrida de `tests/test_no_raw_codes.py`, `tests/test_pluxee_note.py` y `tests/test_sec_note_figures.py`, y cada una dice qué etiquetas y pies nuevos leyó contra los dos guardias; `tools/mutations.toml` solo se añade (restricción global, Review Focus 16 y tabla del pre-flight con las dieciséis filas `BROKEN` por diseño y su sustituta); la Task 10 llama `calc("fcf_contrast_ratio", …)` con nombre literal y entrada en `DERIVED_NAMES_ES`, y un recorrido de todo `calc(`, `missing(`, `Val(`, `assumed_zero(` y `div(` del plan no halló otro nombre sin versión española; `impairments_recur` por empresa congelada (duda 25 y Task 17); orden de las tablas con `fcf_bridge` en una sola tabla y `metrics_cash` sin partir (Tasks 11 y 12, dudas 24 y 28); los SHA-256 de la Task 17 se calculan al ejecutar sobre la base de la rama. Cuentas: 125 filas `p9-N` en bloques TOML que se leen; `tools/mutate.py` ya salía con 1 (122 rotas contra `5c547e5`) y el plan deja 16 más (138).

## Dudas para el controlador

Cosas que el plan no pudo comprobar o que la spec deja torcidas. Ninguna bloquea.

**De la spec.**
1. **`input_not_meaningful:maintenance_capex…`** (D1) no es el motivo que da el motor: un insumo no significativo da `input_not_meaningful:<primer culpable>(…)`. La Task 13 usa la lista cerrada `MAINTENANCE_CHAIN`.
2. **El nombre `impairments_mixed_signs`** sirve a la vez de nota y de motivo del hueco, y el registro resuelve por nombre: la nota se llama `impairments_wide_line_only` (decisión 5).
3. **Las frases del registro** empiezan en minúscula (decisión 6) aunque la spec las da como oraciones.
4. **Años con guion**: los rangos se imprimen «2024-2026» y no con raya, como el resto de los informes.
5. **El candidato NIIF `ImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss`** puede quedar fuera de la lista de la spec; el plan lo lee en `impairments`.
6. **El texto fijo del contraste** conserva el punto final de la spec en las notas al pie.

**Datos y cifras.**
7. **Los datos guardados de un concepto estándar no se pueden leer** desde el almacén: la Task 7 se apoya en un campo que se guarda al hacer `fetch`. Una empresa guardada antes no lo tiene hasta el `valor fetch`.
8. **Diageo, 20-F de 2020**: 2 237 y no los 2 241 de la sonda (`DividendsReceived` no se lee).
9. **Micron 2021** no se fija.
10. **«Impairment» de Nestlé** (PDF): su alcance no se puede comprobar sin el informe; «Provisions for impairment» de Inditex y «Dividends and interest from associates…» de Nestlé se dejan sin etiqueta a propósito.
11. **Muchos nombres de concepto NIIF** de la Task 7 y de la Task 3 son de memoria; no se pudieron contrastar con la taxonomía. Los del mapeo (Task 1) están separados en `IFRS_SEEN` (una fixture los trae) e `IFRS_UNSEEN` (sin verificar), con una prueba que obliga a listar cada candidato, y la Task 20 los apunta en `docs/PENDIENTES.md`; los de las Tasks 3 y 7 no tienen esa lista.
12. **La regla de operaciones interrumpidas** (A1) no tiene un fixture que la ejerza con datos reales.
13. **`floor_includes_rou`** solo se pone en la rama `floor_from_da_total`: con `dep_ppe` etiquetado no se sabe si la depreciación trae la de los derechos de uso.
14. **El rastreo por nombre** de la Task 7 puede añadir ruido (una J más) en una empresa con muchos conceptos; la tarea es separable. `term_of` ya deja fuera los importes por acción y los flujos de caja de las operaciones interrumpidas, y la Task 18 mide cuántas notas salen por empresa congelada.

**Lo que no se pudo ejecutar al escribir el plan.**
15. **El código del Plan 8, Tasks 14 a 16, ya está en `5c547e5`** (el arreglo final del Plan 8): los anclajes se contrastaron con ese HEAD y se citan por nombre de función o de prueba (no por línea); el implementador los busca por el texto citado.
16. **Los pins de datos congelados de la Task 17** (cifras del motor de las Tasks 1 a 16) no se pudieron ejecutar: el motor no existía. Solo se ejecutó la prueba de las claves que no cambian, sobre el árbol anterior. Una diferencia se resuelve como dice la decisión 2 de la Task 17.
17. **Las correcciones de los pins del Plan 8, Task 16** (Task 13) se escribieron leyendo `tests/test_pluxee_note.py`, `tests/test_sec_note_figures.py` y `tests/note_support.py` de `5c547e5`, pero no se ejecutaron: el motor de este plan no existía. Si un pin dice otra cosa que el código final, se corrige el pin con la cifra impresa por el informe, no al revés.
18. **Las pruebas del lado de `compare.py`** de la Task 14 y las comprobaciones de la salida de Apple de la Task 16 están calculadas a mano.
19. **La prueba de Unilever ESEF con `override`** y los `fetch` de UL y DEO por la línea de órdenes (Task 17): la carga y las cifras de las series nuevas se comprobaron hasta la primera lectura de una serie nueva (la tabla de motivos de antes del plan); el resto, no.
20. **La Task 15 halló** que el «ningún cero silencioso» del PDF ya se cumplía antes del plan: las etiquetas hacen el motivo honesto.
21. **La versión de la plantilla** se queda en 2 (la 2 del Plan 8).
22. **Las filas `p9-17`**: solo la de `ratios.py` se corrió y salió `KILLED (assertion)`. Las otras seis dependen del motor de las Tasks 3 a 10 y se corren al ejecutar la Task 17; si un `old` ya no aparece una vez porque una tarea movió la línea, se cita el texto tal como está y se conserva el efecto.

**Añadidas al corregir el plan tras la revisión.**
23. **`judgement_sentence` pasa a la Task 11, pero la nota del registro se queda en la Task 7**: la prueba de cierre `test_every_head_the_engine_can_write_has_a_family` exige una familia por cada cabeza que el motor escribe, y la Task 7 escribe `possible_untagged_adjustment:`. Mover también la nota dejaría la suite roja al final de la Task 7. La Task 7 queda sin la función y se puede quitar entera.
24. **Los pins del final del orden de las tablas** (Task 12: `test_report_cli.py`, `test_report_golden.py`, `test_golden_peers.py`): se leyó el camino de las corridas congeladas (`paged` solo parte por líneas, 40 por bloque; el puente tiene del orden de 22 a 26 líneas con sus notas, bajo el presupuesto), así que `fcf_bridge` es **una** tabla y `TABLE_NAMES` lleva `"fcf_bridge"` justo tras `"compare_2"` (la Task 12 lo dice con el texto exacto). No se ejecutó: si una empresa lo partiera (`fcf_bridge_1`, `fcf_bridge_2`), el único síntoma es esa prueba y se ajusta el nombre.
25. **La nota `impairments_recur`** (Task 5), por empresa congelada, calculada a mano sobre las cachés guardadas: la llevan Coca-Cola (último ejercicio 2025), Micron (2026) e Inditex (2025); no la llevan Apple, Walmart ni Pluxee; Unilever (20-F) la esconde un hueco entre los cinco años y Diageo (20-F) tiene un solo ejercicio guardado. La Task 17 lo pone en el test `test_the_note_of_habitual_impairments_is_on_the_last_year_of_the_companies_that_have_them` y en los pins de nota al pie de Coca-Cola, Micron e Inditex; si un pin de tabla de esas tres cambia por la nota, se resuelve como dice la decisión 2 de la Task 17. No se ejecutó: es lectura de las cachés.
26. **Dieciséis filas de planes anteriores quedan `BROKEN` por diseño** (la antigua `task = 20`, `p4-6`, `p3-7`, `p8-4`, `p8-5` ×2, `p8-6` ×2, `p8-14`, la `p8-final` de `own_market` y seis de `compare.py` y `report.py` de la Task 14): están en la tabla del pre-flight, cada una con su fila de sustitución. Antes de este plan `tools/mutate.py` ya salía con 1 (122 filas rotas contra `5c547e5`, entre ellas la de `p8-5` con `return [choose(measures, client_funds=funds_last) for measures in rows]` y una de `p8-7`); con el plan salen 138. Se comprobó con un recorrido de las filas contra los textos que cambia cada tarea, no ejecutando `mutate.py` sobre el plan terminado.
27. **El código nuevo de la corrección no se ejecutó**: las pruebas añadidas al corregir (las dos de `impairments_recur` de la Task 5, la de las operaciones interrumpidas de la Task 8, las de la frase de la Task 11, la de la lista NIIF de la Task 1 y las de `term_of`) y las líneas partidas por la longitud están comprobadas solo leyendo; los prototipos ya no existían.
28. **Cerrada: `metrics_cash` no se parte.** La Task 11 añade cuatro filas a ese bloque (el peor caso medido por el revisor, unas 34 líneas frente a las 40 del presupuesto) y `tests/test_fcf_labels.py::check` afirma, sobre las ocho empresas congeladas, que existe `metrics_cash` y no `metrics_cash_2`. Si una lo partiera, esa prueba lo dice con un nombre y `TABLE_NAMES` cambia con ella.

**Añadidas en la tercera ronda (Plan 8 final, `5c547e5`).**
29. **`market_table` no pagina** (se imprime con `table()`, no con `paged()`): con las cinco rentabilidades normalizadas, sus rangos y las gemelas de caja propia, la tabla de Pluxee con caja propia pasaría de unas treinta líneas a unas 50-54, más que las 43 de una página apaisada. No se pudo medir sin el motor. La Task 18, paso 4, lo mide sobre la copia y, si `check-pdf` da `table_split` sobre `market`, es un alto del controlador: paginar `market_table` sería una tarea más, fuera de este plan.
30. **`measure.py` de la Task 18 lee claves de `metrics` que nadie ha ejecutado** (`series.cash.fcf_normalised`, `fiscal_years`, `fcf_contrast`, `notes`, `mark`): el paso 3 lo corre primero sobre una sola empresa antes del bucle.
31. **Los dos guardias del Plan 8 (celdas sin identificadores del motor, base de la caja en cada fila de mercado y solidez) se leyeron contra los textos nuevos, no se ejecutaron.** La lectura fue estática: todo literal de texto de los bloques de código del plan pasó por el patrón `ENGINE_ID` de `tests/test_no_raw_codes.py` sin hallar nada fuera de la skill, y cada etiqueta nueva de la tabla de mercado lleva su sufijo. Lo dinámico (el concepto que nombra la frase de un ajuste posible, el nombre de la cifra de la nota del puente) sale de `name_es` o del nombre corto del concepto; los tres pasos 5 de las Tasks 11, 12 y 13 corren los guardias antes del commit.
32. **Los SHA-256 de la Task 17** se leyeron sobre el árbol del Plan 8 antes de su arreglo final y se recalculan al ejecutar sobre la base real de la rama (paso 2); la prueba imprime el digest que ve. Si difieren, se comprueba celda a celda que la diferencia es del arreglo final del Plan 8 y no de este plan.
33. **El recorrido de nombres de cifra sin versión española** (Task 10, `fcf_contrast_ratio`) se hizo con expresiones regulares sobre los bloques de código del plan y no con el `ast` de `tests/test_reasons.py`: un nombre escrito de forma que la expresión no lee (una llamada partida de otra manera) se vería solo al correr esa prueba, que está en el paso 5 de la Task 10.
