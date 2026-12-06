# value-analyst — Plan 8: una nota que se pueda leer (primer tramo)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que la primera página de una nota dé una cifra donde el motor la tiene y la nota no se la desmiente, diga en castellano llano por qué cuando no la tiene, y muestre la deuda y el valor de una empresa que guarda dinero de clientes en las dos bases (toda la caja y solo la caja propia). Con los mismos datos y las mismas reglas de honestidad: **ninguna cifra que el motor da hoy cambia**, ningún código de motivo cambia, y una fila que sigue en «—» con una razón legible es una buena fila.

**Architecture:** Cuatro piezas que se tocan poco entre sí.
1. **Cifras nuevas del motor** (`capex.py`, `ratios.py`, `analysis.py`): el FCF simple antes de arrendamientos, el flujo del FCF simple con su rama `leases_inside_debt`, las dos rentabilidades FCF simples y la cobertura sobre intereses pagados.
2. **Un registro de motivos** (`valor.reasons`, módulo hoja) que sustituye a `GAP_TEXT` y `JUDGEMENT_TEXT` y da, de cada código del motor, una frase de familia (la que agrupa la tabla `unknowns`) y una frase de celda (con la línea y el año). `report.py` solo pide texto a ese registro; `Notes` agrupa por frase las notas que difieren solo en el año (C2).
3. **La cascada de la tabla de cifras clave** (`valor.keyfigures`, módulo de datos puros que no importa `report.py`): cada fila es una lista ordenada de medidas; el módulo elige cuál se muestra y qué notas la acompañan, y `report.summary_figures` solo pinta lo elegido. Así la Parte A y la Parte B no reescriben a ciegas el mismo bloque de `report.py`: la B añade filas a `keyfigures`, no toca `summary_figures`.
4. **La caja propia** (`valor.owncash`, hermano de `valor.sharecount`): tabla `own_cash` (esquema V7, `PRAGMA user_version = 7`), la orden `valor own-cash`, la segunda base en `metrics/blocks.py` y `metrics/market.py`, el juicio en la ejecución, la pregunta obligatoria del interrogatorio y la copia de auditoría.
Y, por encima, la versión de la plantilla (`template_version` en la ejecución; ausente = 1): 12 secciones y leyenda completa (v1) o 13 secciones y leyenda de las marcas usadas (v2).

**Tech Stack:** el de los Planes 1 a 7 (Python >= 3.11, SQLite, PyMuPDF, WeasyPrint, `pytest`, `ruff`). **Ninguna dependencia nueva.**

**Spec:** `docs/superpowers/specs/2026-12-05-value-analyst-plan8-readable-note-design.md` entera (Partes A, B, C, D, «Errors», «Testing», «Deployment», «Acceptance»), sobre la spec madre `docs/superpowers/specs/2026-10-21-value-analyst-design.md`.

**Lo que este plan no hace.** No fusiona, no hace `push`, no abre PR. No despliega nada: el despliegue y la medida de aceptación son las Tasks 17 a 20, marcadas **[controlador]** o **[Josemi]**. No toca los dos entregables congelados (Pluxee de 2026-11-22 y Golar de 2026-11-06): una nota nueva es una entrega nueva, en su carpeta. No da precio objetivo, ni veredicto, ni múltiplos sobre previsiones de la empresa. No hace «explicado fácil», perfil del negocio, tabla de medidas propias de la empresa ni pares con precio (segundo tramo, `docs/PENDIENTES.md`, sección 5, puntos 4 a 9). No excluye un año carve-out de una media (punto 9) ni da base de caja propia al ROIC: ambos se anotan en `docs/PENDIENTES.md` (Task 20).

**Pasos que necesitan a una persona o al controlador.**
- **[controlador]** Task 17 (medida antes y después sobre copias de la carpeta de datos), Task 18 (copia de seguridad, fusión local, migración del almacén real, reinicio del servidor MCP) y Task 20 (decisión 0014, `docs/PENDIENTES.md`, README).
- **[Josemi]** Task 19 (la nota nueva de pago de Pluxee, tope 40 USD, y la prueba de lectura): el controlador le avisa en una línea antes de empezar. La Task 18 no espera un «adelante» aparte (las fusiones locales están autorizadas; la copia fechada va antes).
- Las Tasks 1 a 16 no usan red, ni la carpeta de datos real, ni la configuración real, ni ningún documento fuera de `tests/golden/`.

## Prerrequisitos (los pone una persona, no el plan)

1. Planes 1 a 7 fusionados (`main` en `1cfcf43`) y el paquete instalado en el entorno del worktree. **Ojo:** el `.venv` del worktree es un enlace al del árbol principal y su instalación editable apunta al `src` del árbol **principal** (`.venv/lib/python3.14/site-packages/__editable__.value_analyst-0.1.0.pth` contiene `/home/josemi/Software/Repos/value-analyst/src`, no el del worktree). **Nadie ejecuta `pip`** (ni el implementador ni el controlador): las pruebas en proceso (`pytest`) ven el código de la rama porque `pyproject.toml` pone `src` en `pythonpath`; todo proceso hijo que una prueba o el controlador lance (`.venv/bin/valor`, `python -m valor`, `-c 'from valor.cli import main …'`) lleva `PYTHONPATH=<worktree>/src`, como ya hacen `tests/test_mcp_stdio.py`, `tests/test_render_pdf_cli.py` y `tests/test_http.py`: un hijo sin ella probaría el código de `main` sin avisar. Suite de partida: `8284 passed, 2 skipped` con las tres puertas de golden.
2. Las Tasks 1 a 16 corren bajo el aislamiento de `tests/conftest.py` (`HOME`, `VALOR_DATA_DIR` y el resto, vacíos o temporales; sin red). Ninguna abre un almacén real ni `~/.config/valor/`.
3. Para las Tasks 17 a 20: el controlador tiene la carpeta de datos real (`~/.local/share/valor/`) y la configuración real; **el planificador y los implementadores de las Tasks 1 a 16 no las leen**.

## Global Constraints

Las de los Planes 1 a 7 siguen vigentes: procedencia en cada cifra y `Decimal` siempre; **nada rellena un hueco con una estimación**; modo `offline` y pruebas sin red; JSON por stdout con salidas 0, 1, 2 y 3; el contacto de la SEC no sale en ningún mensaje; commits con la dirección noreply de GitHub y los trailers del encargo; nunca `git push` ni abrir PR. Este plan añade:

- **Ninguna cifra que el motor da hoy cambia**: ni su valor, ni su estado, ni sus marcas, ni su `Val.reason`. Lo que cambia es lo que una tabla imprime (etiquetas, notas, filas nuevas) y las claves nuevas del resultado de `analyse` **solo cuando hay algo que añadir** (la caja propia solo aparece si hay una cifra registrada).
- **Una empresa sin fondos de clientes conserva sus etiquetas de hoy, byte a byte.** Los únicos cambios de texto que le llegan son los de C1 (castellano en vez de códigos), C2, C3 y C4.
- **Todo texto nuevo que el lector ve es castellano llano, sin jerga del motor** («reexpresada», «carve-out», «J» solo donde ya estaban). Cada texto fijo está en una constante con nombre y una prueba que la fija.
- **No hay nada a medias**: `own-cash` valida todo antes de escribir; una orden que falla no deja fila, ni documento, ni fichero.
- **Los tests no abren el almacén real ni la carpeta de datos real.** La migración se prueba con un almacén de prueba construido sobre el esquema V6 con filas reales de prueba (Task 7). Las pruebas de Pluxee y de las cuatro empresas de la SEC leen solo `tests/golden/`.
- **Cada tarea cierra con la suite entera y `ruff`**, y deja la suite en verde:
  - `VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q` (unos 14 minutos);
  - `.venv/bin/ruff check .`
  `ruff` (línea de 110, reglas `E F I B UP`) manda sobre la forma del código de este plan: una línea que pase de 110 columnas, un `import` fuera de orden o uno que sobre se arreglan al escribirlo, sin cambiar el sentido ni la prueba.
  Una prueba antigua que fijaba un código crudo o una etiqueta que este plan cambia a propósito **se actualiza en la misma tarea** y se nombra en el informe de la tarea: es el efecto buscado, no una regresión.
- **Mutaciones**: cada tarea añade filas `p8-<N>` a `tools/mutations.toml` (solo añadir; las filas de planes anteriores son el registro de la tarea que las corrió y **no se tocan** aunque una tarea posterior reescriba el código que mutaban: en `main` ya hay 41 que no encuentran su `old`, y el runner solo corre con `--task`; cuando una tarea de este plan reescribe lo que una fila vieja guardaba, añade la fila que lo guarda ahora; `old` aparece EXACTAMENTE una vez en el fichero; `tests` son ficheros enteros) y corre `.venv/bin/python tools/mutate.py --task p8-<N>`; el resultado esperado es todo `KILLED`. Una fila `SURVIVED` o `BROKEN` se arregla (prueba o fila) antes del commit.
- **Commits**: `git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "<mensaje>" -m "$TRAILERS"`, con `TRAILERS` definido al empezar la sesión con las dos líneas `Co-Authored-By` y `Claude-Session` del encargo. Mensajes en inglés, como los de los planes anteriores.
- **Nunca leer** (ni el implementador ni sus subagentes): `~/.local/share/valor/`, `~/.config/valor/`, `~/.claude/projects/`, `~/bench-expected.json`, `/tmp/bench`, `/home/josemi/valor-barreras/`, `/home/josemi/valor-entregas/`, nada bajo `/mnt/c`, ninguna bóveda de Obsidian. La entrega congelada de Pluxee se mide en la Task 17 por el controlador, y su análisis propio no lo lee nadie.

## Decisiones fuera de la spec (o que la precisan)

La spec deja estas cosas al plan. Cada una está justificada aquí y es la que usan las tareas.

1. **Códigos de error de `own-cash`**, todos con el prefijo del módulo (como `share_count_*`; la spec nombra solo `no_client_funds` y aquí queda `own_cash_no_client_funds`):
   `usage`, `own_cash_unknown_company`, `own_cash_year_not_stored`, `own_cash_no_client_funds`, `own_cash_no_text_layer`, `own_cash_quote_not_on_page`, `own_cash_amount_not_quoted`, `own_cash_exists`, `own_cash_not_found`, `own_cash_no_folder`, `own_cash_pdf_of_another_company`, `own_cash_document_conflict`, `own_cash_pdf_unreadable`. Doce propios más `usage`. Los de `--url` se reutilizan de `sharecount` (`_stored_document`, `_document`) y se renombran al capturarlos.
2. **El campo de versión de la ejecución** se llama `template_version` (entero; ausente = 1; valores válidos 1 y 2; `report-tables --run` escribe siempre 2). Una versión desconocida (cualquier otro valor, también `true` o `"2"`) la rechazan `check-note`, `check-delivery`, `render-pdf` y `check-pdf` con el código **`template_version_unknown`** (código de error de la orden, no un hallazgo). `render-note`, `snapshot`, `interrogation` y `audit-copy` no la miran: no dependen de las secciones.
3. **`legend` va fuera de `tables`**: es una clave de primer nivel de la ejecución (`run["legend"]`, lista de `{"mark", "text"}` en el orden de `LEGEND_ES`) y se repite en la respuesta de `report-tables`. Si fuera una tabla, la regla `table_missing` de `check-delivery` (cada tabla de la ejecución va pegada en la nota) la exigiría en la nota, y la spec dice que no se pega. Las marcas «usadas» se leen de las celdas de las tablas (regex de la Task 13).
4. **El anexo** es `## 12. Anexo técnico` (el «decimotercer» apartado cuenta el Resumen como 0): `SECTIONS_V2 = (*SECTIONS_V1, "anexo técnico")`, `ANNEX_SECTION = 12`. `UNKNOWN_SECTION` e `INTERROGATION_SECTION` siguen en 10 y 11.
5. **La regex de «código crudo»** (C1), una sola, en `valor.reasons.RAW_CODE`: un identificador en minúsculas ASCII **con al menos un guion bajo** (`not_tagged`, `dep_ppe`, `missing_input:…`, `price_given_by_hand`), o las cabezas sin guion bajo que el motor escribe seguidas de `:` (`fails`, `insufficient_history` no, que lleva guion bajo). Una palabra castellana en minúsculas seguida de `:` («cifras:», «año:») no es un código; la regla de la spec («un identificador seguido de `:`, `@` o `(`») se aplica a identificadores del motor, que siempre llevan guion bajo salvo `fails:` y `cannot_check:` (esta lleva), por eso la lista cerrada `HEADS_WITHOUT_UNDERSCORE = ("fails",)`.
6. **Las notas con año se agrupan por plantilla** (C2): `Notes.ref(text, years=())` guarda `text` con el marcador literal `{year}` y la suma de años; al imprimir, `{year}` pasa a `year_ranges(...)`. El marcador se sustituye con `str.replace`, nunca con `format` (un texto libre puede llevar llaves).
7. **Una fila de `metrics_*` nunca desaparece entera** (C3): si todas sus filas fueran de historia corta, se conservan (una tabla sin filas no se imprime bien). Es un caso que no ocurre con datos reales y queda cubierto con una prueba.
8. **Años sin cifra de caja propia**: las celdas de `net_debt_own_cash` y `net_debt_own_cash_ebit` de un año sin registro llevan el motivo `own_cash_not_recorded` (estado `MISSING`), que está en `PLAIN_ABSENCE` (no entra en `unknowns`) y se imprime como «sin cifra de caja propia registrada para ese año», agrupado por C2.
9. **Las dos rentabilidades FCF simples** existen solo con ventana `last5`, como dice la spec (`fcf_simple_yield_adjusted_last5`, `fcf_simple_yield_conservative_last5`); no hay `full` ni `judgement`. En una empresa con `fcf_window`, la fila de la tabla sigue mirando `last5`, como hoy.
10. **Las filas gemelas de caja propia** (hasta 11 filas) siguen la medida mostrada de su fila de toda la caja: la gemela de la rentabilidad ajustada intenta primero la rentabilidad FCF del motor sobre el VE ajustado de caja propia, y si esa falta (no «no significativa») usa la simple sobre el mismo VE. Son las mismas reglas 2 y 3 de la cascada, con las mismas notas.
11. **El turno de la pregunta obligatoria** de `own_cash` es `TURN_OFFSET["own_cash"] = 1` (le toca B con el id 1): los tres desplazamientos 0, 1 y 2 ya están usados y no hay uno libre; el reparto rota por id de todos modos. La fuente que una respuesta puede citar se llama `own-cash-<id>` (la página citada, copiada en la copia de auditoría como `sources/own-cash-<id>.txt`).
12. **El token del importe** (Task 7): la unidad es la corrida maximal `\d+(?:[.,  ]\d+)*` que no empieza pegada a una letra, un dígito, un guion ni un separador. Un espacio corriente corta la corrida (una cifra impresa «1 548» con espacio corriente no se lee como 1548: se cita la frase donde el informe la escribe con otro separador, o se cuenta como no impresa; la limitación se dice en la ayuda de la orden). Cada corrida da el conjunto de valores que admite (todos los separadores de miles, o el último separador decimal) y se compara con `Decimal` numéricamente.
13. **Las claves nuevas de `analyse`** solo salen con caja propia registrada: `series.solidity.net_debt_own_cash` y `net_debt_own_cash_ebit` (por año mostrado) y `market.own_cash` (`fiscal_year`, `entry`, `cash`, `ev`, `ratios`, `yields`; solo si el año registrado es el último). Sin registro, la salida es idéntica byte a byte a la de hoy (prueba de la Task 9).
14. **El contrato** pasa de `version = "2026.6"` a `"2026.7"` (`tests/test_skill_pdf.py:335` y todo test que lo fije).
15. **`interest_paid` pasa a `metric`** en `tests/test_chart_closure.py` (línea 120) con `("metric", ())`: el cierre del grafo la exige citada por una métrica, y `interest_cover_paid` la cita.
16. **La prueba de lectura** (criterio 5) usa dos modelos nuevos sin contexto y las cuatro preguntas fijas de la spec; las preguntas y la tabla de respuestas van a la decisión 0014.

## Para Josemi (abierto; este plan no lo decide)

- Si la base de caja propia debe pasar a ser la cifra titular de una empresa con fondos de clientes (la spec muestra las dos, la del motor primero).
- Si la línea de Lynch, Graham y foso se queda en el Resumen (la spec la mantiene).
- Los múltiplos sobre previsiones de la empresa (segundo tramo, punto 5).

## Review Focus

Un revisor que lea esto debe comprobar, en este orden, lo que más daño haría si estuviera mal. Cada punto nombra la prueba que lo guarda.

1. **La cascada solo rellena con `MISSING`, nunca con `NOT_MEANINGFUL`** (regla 3 de la spec): `test_keyfigures.py::test_a_not_meaningful_preferred_measure_never_falls_back`.
2. **Un respaldo con marca C, o el ROIC de un solo año de una empresa con fondos de clientes, se rechaza y la fila dice cuál no se usó y por qué**: `test_a_fallback_with_mark_c_is_refused_and_says_why`, `test_single_year_roic_of_a_company_with_client_funds_is_refused`.
3. **El flujo del FCF simple en un año `leases_inside_debt` es `cfo − capex` con J y la nota, no `cfo − capex − principal`** (el VE ajustado no debe cargar los arrendamientos dos veces): `test_capex.py::test_the_simple_flow_does_not_charge_leases_twice_when_they_are_inside_the_debt` y el pin de Micron de la Task 16.
4. **El signo de `interest_paid`**: se guarda como salida (negativa); la cobertura es EBIT / (−interés pagado) y no significativa si −interés ≤ 0: `test_ratios.py::test_interest_cover_paid_*`.
5. **«Ninguna cifra que el motor da hoy cambia»**: `test_analysis_own_cash.py::test_without_own_cash_the_analysis_is_what_it_was` compara con un snapshot de la salida de Apple tomado antes de tocar nada (Task 9, paso 1).
6. **El token del importe**: `548` no casa dentro de `1,548` ni de `548.3`; `1.2` miles de millones; `1,548` con coma de miles: `test_owncash.py::test_the_amount_must_be_a_whole_token`.
7. **Una sola orden de escritura que valida todo antes** y no deja nada a medias: `test_owncash.py::test_a_refused_own_cash_leaves_nothing_behind` (fila, documento y fichero).
8. **La migración V6 → V7** con filas reales de prueba y un motor antiguo que se niega a abrir un almacén nuevo: `test_store.py::test_a_v6_store_with_rows_migrates_to_v7`, `test_an_older_engine_refuses_a_v7_store`.
9. **Ningún código crudo en ninguna tabla de ninguna empresa congelada**, salvo la columna «Código» de `unknowns` y la tabla `sources`: `test_no_raw_codes.py` (Task 16) sobre `tests/golden/*` y Pluxee; **y el cierre**: `test_reasons.py::test_every_head_the_engine_can_write_has_a_family` falla con una cabeza inventada.
10. **Una empresa sin fondos de clientes conserva sus etiquetas** y una con fondos de clientes termina en «(toda la caja)» todo lo calculado con la caja o con un VE: `test_basis_labels.py` (Task 10).
11. **Una ejecución v1 (Pluxee y Golar congeladas) sigue pasando `check-delivery`, y su PDF `check-pdf` con la leyenda completa**; la misma nota declarada v2 falla por la sección que falta; un PDF v2 con la leyenda completa falla: `test_template_version.py` (Task 12) y `test_legend_v2.py` (Task 13).
12. **«Dos lecturas» pasa por el control de palabras de veredicto**: `test_check_delivery.py::test_a_favourable_reading_with_a_verdict_word_fails`.
13. **El Resumen sigue cabiendo en dos páginas**: la prueba de PDF de la Task 13 renderiza el Resumen v2 de Pluxee (11 filas) y exige `summary_too_long` ausente.
14. **El pin de Pluxee** (Task 16) está tecleado desde las cuentas congeladas con la aritmética a la vista, y no con la salida del motor.

## Estado tras el Plan 7

- Almacén en el esquema V6 (`MIGRATIONS` tiene 6 entradas; `PRAGMA user_version = 6`); un motor viejo rechaza un almacén de versión mayor (`store.py:358-368`).
- Desde la `1cfcf43` (la última ronda del Plan 7), un recuento de acciones es un juicio de la ejecución también cuando es el de un competidor: `judgements.share_counts` lista los recuentos de la empresa **y los de sus competidores** (`cmd_report_tables` los ordena por id en `counts = sorted(...)`, `cli.py:1388-1393`) y `ShareCount.as_entry()` lleva `company_id`. La caja propia (Task 11) es solo la de la empresa analizada: no toca ese bloque.
- `report.py` (≈1650 líneas) tiene `summary_figures` con 8 filas fijas (`:313-339`), `GAP_TEXT` (`:1416`) y `JUDGEMENT_TEXT` (`:1449`), `Notes` (`:209`), `figure` (`:250`), `table` (`:274`), `paged` (`:384`), `METRIC_GROUPS` (`:625`), `metrics_tables` (`:691`), `_price_line` (`:745`), `market_table` (`:794`), `_cash_rows` (`:1290`), `unknowns_tables` (`:1485`).
- `sharecount.py` es el modelo de `own-cash`; `interrogation.py` (`MANDATORY_KINDS`, `TURN_OFFSET`, `SHOWN_KIND`, `REMOVE_COMMAND`, `NOT_REMOVED`), `auditcopy.py` (`share-count-<id>`), `runfile.py` (`JUDGEMENT_KINDS`) y `cli.py` (`cmd_share_count`, `_with_count_pdfs`, `cmd_report_tables`, `cmd_gaps`, `_analysable`) son los sitios donde el recuento de acciones se enchufa.
- `template.py` fija 12 secciones; `delivery.py` las exige en orden; `pdfreport.legend_html()` imprime la leyenda completa y `pdfcheck.LEGEND_LINE` la exige.
- Contrato de la skill: `version = "2026.6"`.
- Suite: `8284 passed, 2 skipped`.

## File Structure

| Fichero | Responsabilidad | Tarea |
|---|---|---|
| `src/valor/metrics/capex.py`, `ratios.py` | `fcf_simple_before_leases`, `fcf_simple_flow`, `interest_cover_paid` | 1 |
| `src/valor/analysis.py` | claves nuevas en `YEARLY`, ventanas simples, rentabilidades simples; después, la caja propia | 1, 9 |
| `src/valor/labels.py` (nuevo) | `labels_es`, `label_es` (movidos de `report.py`, que los reexporta) | 2 |
| `src/valor/reasons.py` (nuevo) | registro de familias, `explain`, `explain_cell`, `explain_graham`, `RAW_CODE`, `name_es` | 2 |
| `src/valor/report.py` | `Notes` con años, `figure` con motivos en castellano, Graham, líneas de cierre (3); filas fuera (4); `summary_figures` por `keyfigures` (5); filas nuevas y `market` (6); etiquetas de base y gemelas (10) | 3 a 6, 10 |
| `src/valor/keyfigures.py` (nuevo) | la cascada: `Measure`, `Row`, `Choice`, `choose`, `key_rows`, textos fijos | 5, 10 |
| `src/valor/owncash.py` (nuevo) | `OwnCash`, `OwnCashError`, `add_own_cash`, `remove_own_cash`, `own_cash_for`, `with_own_cash`, `own_cash_val`, `amount_printed` | 7 |
| `src/valor/store.py` | `SCHEMA_V7`, `MIGRATIONS` con 7 | 7 |
| `src/valor/cli.py` | `own-cash`, `_analysable`, `cmd_gaps`, `cmd_report_tables`, `_with_count_pdfs`, `_identity`, versión de plantilla | 8, 9, 11, 12 |
| `src/valor/metrics/blocks.py`, `market.py` | base de caja propia | 9 |
| `src/valor/runfile.py`, `interrogation.py`, `auditcopy.py` | `own_cash` como juicio | 11 |
| `src/valor/template.py`, `delivery.py`, `marks.py`, `pdfreport.py`, `pdfcheck.py` | versión 1/2, anexo, leyenda | 12, 13 |
| `plugin/skills/value-analyst/…`, `plugin/agents/*.md` | `SKILL.md`, `templates/note.md`, `references/*.md`, `contract.toml`, agentes | 11, 14 |
| `tools/count_note.py` (nuevo) | el contador de la aceptación | 15 |
| `tests/…` | un fichero por comportamiento nuevo (ver cada tarea) | todas |
| `tools/mutations.toml` | filas `p8-1` … `p8-16` | todas |
| `docs/decisions/0014-…`, `docs/PENDIENTES.md`, `README.md` | aceptación y cierre | 20 |

## Orden y paralelismo

Secuencial, una tarea tras otra: casi todas tocan `report.py`, `cli.py` o `analysis.py`, y el orden evita que dos tareas reescriban el mismo bloque.

- **1** (métricas) → **2** (registro) → **3** (C1 y C2 en las tablas) → **4** (C3) → **5** (cascada y resumen) → **6** (filas nuevas, `market`, C4): la Parte A y la C.
- **7** (esquema y `owncash`) → **8** (la orden) → **9** (la segunda base en el motor) → **10** (etiquetas, filas gemelas, Ficha, comparación) → **11** (el juicio: ejecución, interrogatorio, copia de auditoría, agentes): la Parte B.
- **12** (versión de plantilla y anexo) → **13** (leyenda) → **14** (skill, plantilla, contrato): la Parte D y la C5.
- **15** (contador) y **16** (pins de datos congelados y prueba de códigos crudos): aceptación automática.
- **17** a **20**: **[controlador]** y **[Josemi]**, solo tras 1 a 16 en verde y revisadas.

La 10 no reescribe `summary_figures`: añade filas a `keyfigures.key_rows`. La 6 no toca el cuerpo que la 5 deja en `summary_figures`.

---

### Task 1: Las cifras nuevas del motor (FCF simple antes de arrendamientos, rentabilidades simples, cobertura sobre intereses pagados)

Solo cálculo: ninguna tabla cambia todavía. Todo cálculo nuevo se apoya en `calc`, así que hereda estado, marcas y motivos del mismo modo que las demás cifras.

**Decisiones de la tarea.**
1. `fcf_simple_before_leases@y = cfo − total_capex`: sin estimaciones y sin cargar el principal de los arrendamientos (el gemelo del `fcf_before_leases` del motor, pero con el capex total en vez del de mantenimiento).
2. `fcf_simple_flow@y` es **el flujo** de la rentabilidad simple sobre el VE ajustado: `fcf_simple`, salvo en un año `leases_inside_debt` (los arrendamientos ya están en la deuda y el VE ajustado la resta ya cargada): ahí es `cfo − total_capex` con **J** y la nota `leases_inside_debt`, igual que hace `capex.fcf` (`capex.py:156-159`). Si no, el VE ajustado cargaría los arrendamientos dos veces.
3. Las dos rentabilidades FCF simples son solo `last5` (decisión 9 del plan): `fcf_simple_yield_adjusted_last5` (flujo `fcf_simple_flow`, VE ajustado) y `fcf_simple_yield_conservative_last5` (flujo `fcf_simple_before_leases`, VE conservador; el VE conservador ya lleva los pasivos de arrendamiento dentro). Misma ventana, mismo VE y mismas reglas de hueco que las de hoy (`windows._window`, `mk.fcf_yield`).
4. `interest_cover_paid@y = EBIT / (−interest_paid)`. `interest_paid` se guarda como **salida** (negativa, ver `chart`): `−interest_paid` es el interés pagado en positivo. Si `−interest_paid <= 0` la cobertura no significa nada: `div` ya lanza `NotMeaningful("denominator<=0:interest_paid")`. Lleva siempre **J** (el interés pagado es de caja, no es el gasto financiero de la cuenta de resultados, y puede incluir intereses de arrendamientos o de otra deuda).
5. `interest_paid` deja de ser `display` en el cierre del gráfico: ahora la lee una métrica (`tests/test_chart_closure.py:120`).

**Files**
- Modify: `src/valor/metrics/capex.py`, `src/valor/metrics/ratios.py`, `src/valor/analysis.py`, `src/valor/report.py` (`_yield_label` total y `note_yields`), `src/valor/references.py`, `tests/test_chart_closure.py`
- Modify (pruebas que cambian a propósito): `tests/test_analysis.py` en **tres** sitios: `test_the_cash_group_gives_the_hand_computed_values_of_each_line` (línea 321: el conjunto de claves de `cash` gana `fcf_simple_before_leases`), `test_the_solidity_group_gives_the_hand_computed_values_of_each_line` (línea 343: el de `solidity` gana `interest_cover_paid`) y `test_the_top_level_shape_and_the_company_fields_are_exact` (línea ~439: el de `yields` gana las dos simples)
- Test: `tests/test_capex.py`, `tests/test_ratios.py`, `tests/test_analysis.py`, `tests/test_report.py`, `tests/test_unknowns.py`, `tests/test_references.py`
- Modify: `tools/mutations.toml`

**Interfaces**
- Consumes: `valor.calc.Grid`, `Val`, `calc`, `div`; `capex.total_capex`, `capex.fcf_simple`, `blocks.leases_inside_debt`; `windows.normalised`; `market.fcf_yield`.
- Produces:
  - `capex.fcf_simple_before_leases(g: Grid, y: int) -> Val`
  - `capex.fcf_simple_flow(g: Grid, y: int) -> Val`
  - `ratios.interest_cover_paid(g: Grid, y: int) -> Val`
  - `analysis.YEARLY["cash"]["fcf_simple_before_leases"]`, `analysis.YEARLY["solidity"]["interest_cover_paid"]`
  - `analyse(...)["market"]["yields"]` con dos claves más: `fcf_simple_yield_adjusted_last5` y `fcf_simple_yield_conservative_last5`.
  - `report._yield_label(key, cell) -> str`, **total** sobre toda clave de rentabilidad que el motor escribe (`fcf_yield_<tipo>_<ventana>`, `fcf_simple_yield_<tipo>_<ventana>` y sus gemelas `<tipo>_own_cash` de la Task 9, que llevan la etiqueta de su fila: la base la añade quien llama).
  - `report.note_yields(yields: dict[str, Any]) -> dict[str, Any]`: las rentabilidades de `market.yields` (o de `market.own_cash.yields`) que forman parte de la nota. **Un solo ayudante** que usan `market_table`, `unknowns_tables` y `references.py`, para que lo que la nota puede citar sea lo que una tabla imprime. En esta tarea deja fuera toda `fcf_simple_yield_*`; la Task 6 le añade la regla de cuándo se pintan.

- [ ] **Step 1: Pruebas que fallan**

Añadir al final de `tests/test_capex.py` (añadir `fcf_simple_before_leases` y `fcf_simple_flow` al `import` de `valor.metrics.capex`):

```python
def test_the_simple_fcf_before_leases_is_cash_from_operations_less_total_capex():
    g = grid({"cfo": [200, 300], "capex_ppe": [-90, -100], "capex_intangibles": [-5, -20],
              "lease_principal_paid": [-8, -12]}, years=Y)
    out = fcf_simple_before_leases(g, 2023)
    assert out.value == 180  # 300 - (100 + 20): the lease principal is not charged
    assert out.mark == "✓"
    assert out.inputs == ("cfo@2023", "capex_ppe@2023", "capex_intangibles@2023")
    assert fcf_simple(g, 2023).value == 168  # the same year with the principal of 12


def test_the_simple_flow_is_the_simple_fcf_when_the_leases_are_outside_the_debt():
    g = grid({"cfo": [200, 300], "capex_ppe": [-90, -100], "lease_principal_paid": [-8, -12],
              "lease_current": [5, 6], "lt_debt": [60, 70]}, years=Y)
    out = fcf_simple_flow(g, 2023)
    assert out.value == 188 and out.mark == "✓" and "leases_inside_debt" not in out.notes


def test_the_simple_flow_does_not_charge_leases_twice_when_they_are_inside_the_debt():
    inside = C(70, concept="us-gaap:LongTermDebtAndCapitalLeaseObligations")
    g = grid({"cfo": [200, 300], "capex_ppe": [-90, -100], "lease_principal_paid": [-10, -12],
              "lease_current": [5, 6], "lt_debt": [60, inside]}, years=Y)
    out = fcf_simple_flow(g, 2023)
    assert out.value == 200  # 300 - 100: no principal
    assert Flag.JUDGEMENT in out.flags and out.mark == "✓J" and "leases_inside_debt" in out.notes
    assert not any("lease_principal" in i for i in out.inputs)
    assert fcf_simple(g, 2023).value == 188  # what the old flow would have said


def test_the_simple_flow_of_a_missing_cash_flow_is_a_gap_with_the_reason():
    g = grid({"cfo": [200, None], "capex_ppe": [-90, -100]}, years=Y)
    out = fcf_simple_flow(g, 2023)
    assert out.value is None and out.status == Status.MISSING
    assert out.reason.startswith("missing_input:cfo")
```

Añadir a `tests/test_ratios.py` (importar `interest_cover_paid`):

```python
def paid(**extra):
    return grid({"ebit": [90, 100], "interest_paid": [-3, -4], **extra}, years=Y)


def test_interest_cover_paid_is_ebit_over_the_interest_paid_as_a_positive_amount():
    out = interest_cover_paid(paid(), 2023)
    assert out.value == 25 and out.mark == "✓J" and Flag.JUDGEMENT in out.flags
    assert out.inputs == ("ebit@2023", "interest_paid@2023")


def test_interest_cover_paid_is_not_meaningful_when_no_interest_was_paid():
    for amount in (0, 4):  # nothing paid, or a refund the chart stores as an inflow
        out = interest_cover_paid(paid(interest_paid=[-3, amount]), 2023)
        assert out.value is None and out.status == Status.NOT_MEANINGFUL
        assert out.reason == "denominator<=0:interest_paid"


def test_interest_cover_paid_of_a_company_that_does_not_tag_it_is_a_gap():
    out = interest_cover_paid(paid(interest_paid=[None, None]), 2023)
    assert out.value is None and out.status == Status.MISSING
    assert out.reason.startswith("missing_input:interest_paid@2023")
```

Añadir a `tests/test_analysis.py`, junto a `test_the_top_level_shape_and_the_company_fields_are_exact`, y **cambiar** tres conjuntos esperados (un cambio buscado, no una regresión). Los dos de las líneas 321 y 343:

```python
    assert set(c) == {"capex", "growth_capex", "maintenance_capex", "fcf", "fcf_before_leases",
                      "fcf_simple", "fcf_simple_before_leases", "fcf_minus_sbc", "cash_conversion",
                      "accruals", "capex_revenue", "sbc_revenue"}
```
```python
    assert set(s) == {"financial_debt", "liquid", "net_debt", "net_debt_with_noncurrent_securities",
                      "leases", "net_debt_ebit", "net_debt_leases_ebit", "ebit_without_leases",
                      "net_debt_ebit_ex_leases", "interest_cover", "interest_cover_paid",
                      "current_ratio", "goodwill_equity", "goodwill_assets", "client_float"}
```
y el de `yields` de `test_the_top_level_shape_and_the_company_fields_are_exact` (ahora lleva dos más):

```python
    assert set(out["market"]["yields"]) == {
        f"fcf_yield_{kind}_{window}" for kind in ("adjusted", "adjusted_with_leases", "conservative")
        for window in ("last5", "full")} | {"fcf_simple_yield_adjusted_last5",
                                            "fcf_simple_yield_conservative_last5"}
```

```python
def test_the_simple_yields_are_the_window_mean_of_the_simple_flow_over_each_ev(rich_default):
    market = rich_default["market"]
    ev = {k: v["value"] for k, v in market["ev"].items()}
    series = rich_default["series"]["cash"]
    simple = [D(series["fcf_simple"][str(y)]["value"]) for y in rich_default["fiscal_years"][-5:]]
    before = [D(series["fcf_simple_before_leases"][str(y)]["value"])
              for y in rich_default["fiscal_years"][-5:]]
    near(market["yields"]["fcf_simple_yield_adjusted_last5"], sum(simple) / 5 / ev["adjusted"])
    near(market["yields"]["fcf_simple_yield_conservative_last5"],
         sum(before) / 5 / ev["conservative"])


def test_the_new_series_are_in_the_yearly_tables(rich_default):
    assert "fcf_simple_before_leases" in rich_default["series"]["cash"]
    assert "interest_cover_paid" in rich_default["series"]["solidity"]
```

(`near` y `rich_default` son los ayudantes que ya usa esa prueba. Si `run_rich(years=5)` muestra menos de 5 años, el implementador usa `years=12`, que es lo que enseña `rich_default`; lo comprueba al ejecutar.)

En `tests/test_chart_closure.py`, línea 120, la expectativa pasa a ser la nueva (la prueba que la comprueba fallará hasta que `interest_cover_paid` exista):

```python
    "interest_paid": ("metric", ()),
```

- [ ] **Step 2: Correrlas y ver que fallan**

```bash
.venv/bin/python -m pytest -q tests/test_capex.py tests/test_ratios.py tests/test_analysis.py tests/test_chart_closure.py 2>&1 | tail -15
```
Esperado: `ImportError` de `fcf_simple_before_leases` / `interest_cover_paid` y, en `test_chart_closure`, el fallo del cierre (`interest_paid` marcada `metric` y nadie la lee).

- [ ] **Step 3: Implementar**

En `src/valor/metrics/capex.py`, justo después de `fcf_simple`:

```python
def fcf_simple_before_leases(g: Grid, y: int) -> Val:
    """Cash from operations - total capex: nothing estimated, no lease principal charged."""
    return calc(f"fcf_simple_before_leases@{y}", lambda cfo, capex: cfo - capex,
                g.v("cfo", y), total_capex(g, y))


def fcf_simple_flow(g: Grid, y: int) -> Val:
    """The flow of the simple yield over the adjusted EV, which subtracts a debt that may already
    hold the finance leases. In a ``leases_inside_debt`` year the principal is not charged again
    (as in ``fcf``): cash from operations - total capex, judged (J) and noted."""
    if leases_inside_debt(g, y):
        return calc(f"fcf_simple_flow@{y}", lambda cfo, capex: cfo - capex,
                    g.v("cfo", y), total_capex(g, y),
                    flags=[Flag.JUDGEMENT], notes=["leases_inside_debt"])
    return fcf_simple(g, y)
```

En `src/valor/metrics/ratios.py`, tras `interest_cover`:

```python
def interest_cover_paid(g: Grid, y: int) -> Val:
    """EBIT over the interest PAID, from the cash-flow statement. ``interest_paid`` is stored as an
    outflow (negative), so the interest paid is its opposite; nothing paid means no cover to
    speak of (not meaningful). Always judged (J): it is cash, and may include more than the
    interest on the financial debt."""
    return calc(f"interest_cover_paid@{y}", lambda ebit, paid: div(ebit, -paid, "interest_paid"),
                g.v("ebit", y), g.v("interest_paid", y), flags=[Flag.JUDGEMENT])
```
(`div` ya está importado en `ratios.py`.)

En `src/valor/analysis.py`:
- en `YEARLY["cash"]`, después de `"fcf_simple": capex.fcf_simple,`: `"fcf_simple_before_leases": capex.fcf_simple_before_leases,`
- en `YEARLY["solidity"]`, después de `"interest_cover": ratios.interest_cover,`: `"interest_cover_paid": ratios.interest_cover_paid,`
- en `analyse`, tras el bucle de `yields`, antes del `return`:

```python
    simple = {"flow": normalised("fcf_simple_flow", per_year(capex.fcf_simple_flow)),
              "before_leases": normalised("fcf_simple_before_leases",
                                          per_year(capex.fcf_simple_before_leases))}
    yields["fcf_simple_yield_adjusted_last5"] = mk.fcf_yield(
        "fcf_simple_yield_adjusted_last5", simple["flow"]["last5"], evs["adjusted"])
    yields["fcf_simple_yield_conservative_last5"] = mk.fcf_yield(
        "fcf_simple_yield_conservative_last5", simple["before_leases"]["last5"],
        evs["conservative"])
```
Las claves nuevas no entran en `normalised_fcf` (la salida de hoy no cambia).

**`report.py` y `references.py`, para no dejar la suite en rojo.** Con las dos claves nuevas en `market["yields"]`, tres sitios que recorren esas rentabilidades se romperían: `market_table` y `unknowns_tables` llaman a `_yield_label`, que solo conoce `fcf_yield_<tipo>_<ventana>` (`KeyError` y `valor report-tables` contesta `internal` en **toda** empresa con precio), y `references.py` (línea 139) haría citables dos textos que ninguna tabla imprime (`tests/test_references.py::test_every_quotable_text_is_a_cell_of_the_printed_tables` se pone en rojo). Se arregla **una vez**, con dos piezas en `src/valor/report.py`, y los tres sitios las usan.

Sustituir `_yield_label` (línea ~740) y añadir debajo `note_yields`:

```python
SIMPLE_YIELD_KIND_ES = {"adjusted": "ajustado", "conservative": "conservador"}


def _yield_label(key: str, cell: dict[str, Any] | None) -> str:
    """The row label of any yield the engine writes: ``fcf_yield_<kind>_<window>``, the simple
    ``fcf_simple_yield_<kind>_<window>`` and the own-cash twins of both (``<kind>_own_cash``, which
    have the label of their row: the caller adds the basis)."""
    simple = key.startswith("fcf_simple_yield_")
    kind, window = key.removeprefix("fcf_simple_yield_" if simple else "fcf_yield_").rsplit("_", 1)
    kind = kind.removesuffix("_own_cash")
    if simple:
        return window_label(f"Rentabilidad FCF simple sobre VE {SIMPLE_YIELD_KIND_ES[kind]}", window, cell)
    return window_label(f"Rentabilidad FCF sobre VE {YIELD_KIND_ES[kind]}", window, cell)


def note_yields(yields: dict[str, Any]) -> dict[str, Any]:
    """The yields of ``market.yields`` (or of ``market.own_cash.yields``) that are part of the note: the
    table, the list of unknowns and the references read this one helper, so what the note can quote is
    what a table prints. Until Task 6 paints the simple yields, none of them is."""
    return {key: cell for key, cell in yields.items() if not key.startswith("fcf_simple_yield_")}
```

La etiqueta de las simples es **la misma** que pinta la Task 6 («Rentabilidad FCF simple sobre VE ajustado (5 años)»). Los tres sitios:

- `market_table`: `yield_rows = [(_yield_label(key, cell), cell) for key, cell in note_yields(market["yields"]).items()]` y, en la lista `cells`, `*note_yields(market["yields"]).values()` en lugar de `*market["yields"].values()`.
- `unknowns_tables` (bloque `market`, ~1539): `for key, cell in note_yields(market.get("yields") or {}).items():`.
- `src/valor/references.py` (~139): `*[(k, k, "pct", "", c) for k, c in note_yields(market["yields"]).items()]`, con `note_yields` añadido al `import` de `valor.report` (tras `figure`).

Pruebas. En `tests/test_report.py` se añade `_yield_label` al `import` de `valor.report` (la ordena `ruff`: va tras `Notes`) y, al final del fichero:

```python
def test_the_market_table_skips_the_simple_yields_the_engine_now_adds():
    stub = market_world()
    stub["market"]["yields"]["fcf_simple_yield_adjusted_last5"] = cell("0.05", "QJ")
    stub["market"]["yields"]["fcf_simple_yield_conservative_last5"] = cell("0.04", "Q")
    text = market_table(stub)
    assert "simple" not in text and "QJ" not in text


@pytest.mark.parametrize(("key", "label"), [
    ("fcf_yield_adjusted_last5", "Rentabilidad FCF sobre VE ajustado (5 años)"),
    ("fcf_yield_adjusted_with_leases_last5",
     "Rentabilidad FCF sobre VE ajustado con arrendamientos (5 años)"),
    ("fcf_yield_adjusted_own_cash_last5", "Rentabilidad FCF sobre VE ajustado (5 años)"),
    ("fcf_simple_yield_adjusted_last5", "Rentabilidad FCF simple sobre VE ajustado (5 años)"),
    ("fcf_simple_yield_conservative_last5", "Rentabilidad FCF simple sobre VE conservador (5 años)"),
    ("fcf_simple_yield_adjusted_own_cash_last5", "Rentabilidad FCF simple sobre VE ajustado (5 años)"),
    ("fcf_simple_yield_conservative_own_cash_last5",
     "Rentabilidad FCF simple sobre VE conservador (5 años)"),
])
def test_the_label_of_every_yield_key_the_engine_writes_exists(key, label):
    assert _yield_label(key, None) == label
```

Al final de `tests/test_unknowns.py` (la que muestra que `report-tables` ya no muere):

```python
def test_the_list_of_unknowns_reads_a_market_that_carries_the_simple_yields():
    """From Task 1 the engine writes two more yield keys; ``report-tables`` died on them as ``internal``."""
    yields = {"fcf_yield_adjusted_last5": cell(reason="insufficient_history:eps_cagr10"),
              "fcf_simple_yield_adjusted_last5": cell(reason="insufficient_history:eps_cagr10"),
              "fcf_simple_yield_conservative_last5": cell(reason="insufficient_history:eps_cagr10")}
    (block,) = unknowns_tables({"market": {"yields": yields}}, {"lines": []}).values()
    assert "| Rentabilidad FCF sobre VE ajustado (5 años) |" in block
    assert "simple" not in block  # a simple yield with no value is never part of the note
```

Al final de `tests/test_references.py`:

```python
def test_a_simple_yield_the_tables_do_not_print_is_not_quotable():
    analysis, accounts, graham, latest = stubs()
    analysis["market"]["yields"] |= {"fcf_yield_conservative_last5": cell("0.06"),
                                     "fcf_simple_yield_adjusted_last5": cell("0.05", "QJ"),
                                     "fcf_simple_yield_conservative_last5": cell("0.04", "Q")}
    refs = build_references(analysis, accounts, graham, latest)
    assert "market.fcf_yield_adjusted_last5" in refs
    assert not [i for i in refs if i.startswith("market.fcf_simple")]
```
(`tests/test_references.py::test_every_quotable_text_is_a_cell_of_the_printed_tables`, que ya existe y corre sobre Apple, que sí tiene las dos rentabilidades con valor, es la prueba de punta a punta: sin `note_yields` en `references.py` queda en rojo.)

- [ ] **Step 4: Pasan, y la suite entera con `ruff`**

```bash
.venv/bin/python -m pytest -q tests/test_capex.py tests/test_ratios.py tests/test_analysis.py tests/test_chart_closure.py tests/test_report.py tests/test_unknowns.py tests/test_references.py tests/test_report_cli.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```
Si `tests/test_report.py::…` (la que recorre `YEARLY`, línea ~916) falla por una serie nueva sin fila en `METRIC_GROUPS`, no es esta tarea: esa prueba exige que toda fila de `METRIC_GROUPS` exista en `YEARLY`, no al revés. Si falla otra, se arregla aquí.

- [ ] **Step 5: Mutaciones (`p8-1`)**

Añadir al final de `tools/mutations.toml`:

```toml
[[mutation]]
task = "p8-1"
file = "src/valor/metrics/capex.py"
old = '''    return calc(f"fcf_simple_before_leases@{y}", lambda cfo, capex: cfo - capex,'''
new = '''    return calc(f"fcf_simple_before_leases@{y}", lambda cfo, capex: cfo + capex,'''
tests = ["tests/test_capex.py"]
note = "the simple FCF before leases adds the capex"

[[mutation]]
task = "p8-1"
file = "src/valor/metrics/capex.py"
old = '''    if leases_inside_debt(g, y):
        return calc(f"fcf_simple_flow@{y}", lambda cfo, capex: cfo - capex,'''
new = '''    if not leases_inside_debt(g, y):
        return calc(f"fcf_simple_flow@{y}", lambda cfo, capex: cfo - capex,'''
tests = ["tests/test_capex.py"]
note = "the simple flow swaps the leases-inside-debt branch"

[[mutation]]
task = "p8-1"
file = "src/valor/metrics/capex.py"
old = '''                    flags=[Flag.JUDGEMENT], notes=["leases_inside_debt"])
    return fcf_simple(g, y)'''
new = '''                    notes=["leases_inside_debt"])
    return fcf_simple(g, y)'''
tests = ["tests/test_capex.py"]
note = "the simple flow inside the debt loses its J"

[[mutation]]
task = "p8-1"
file = "src/valor/metrics/ratios.py"
old = '''div(ebit, -paid, "interest_paid")'''
new = '''div(ebit, paid, "interest_paid")'''
tests = ["tests/test_ratios.py"]
note = "the paid-interest cover forgets the outflow sign"

[[mutation]]
task = "p8-1"
file = "src/valor/metrics/ratios.py"
old = '''g.v("ebit", y), g.v("interest_paid", y), flags=[Flag.JUDGEMENT])'''
new = '''g.v("ebit", y), g.v("interest_paid", y))'''
tests = ["tests/test_ratios.py"]
note = "the paid-interest cover loses its J"

[[mutation]]
task = "p8-1"
file = "src/valor/analysis.py"
old = '''        "fcf_simple_yield_conservative_last5", simple["before_leases"]["last5"],'''
new = '''        "fcf_simple_yield_conservative_last5", simple["flow"]["last5"],'''
tests = ["tests/test_analysis.py"]
note = "the conservative simple yield uses the adjusted flow"

[[mutation]]
task = "p8-1"
file = "src/valor/report.py"
old = '''    return {key: cell for key, cell in yields.items() if not key.startswith("fcf_simple_yield_")}'''
new = '''    return dict(yields)'''
tests = ["tests/test_report.py", "tests/test_unknowns.py", "tests/test_references.py"]
note = "the simple yields reach the table, the unknowns and the references before anything paints them"

[[mutation]]
task = "p8-1"
file = "src/valor/report.py"
old = '''    kind = kind.removesuffix("_own_cash")'''
new = '''    kind = kind'''
tests = ["tests/test_report.py"]
note = "the label of an own-cash yield key is not found"
```

```bash
.venv/bin/python tools/mutate.py --task p8-1
```
Esperado: 8 filas, `→ 8 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/metrics/capex.py src/valor/metrics/ratios.py src/valor/analysis.py src/valor/report.py src/valor/references.py tests/test_capex.py tests/test_ratios.py tests/test_analysis.py tests/test_chart_closure.py tests/test_report.py tests/test_unknowns.py tests/test_references.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(metrics): simple FCF before leases, simple yields and the paid-interest cover" -m "$TRAILERS"
```

---

### Task 2: El registro de motivos (`valor.reasons`) y su cierre

La pieza de la que cuelga toda la Parte C. Un solo sitio que dice, de cada código que el motor puede escribir, **una frase de familia** (la de hoy en `GAP_TEXT`/`JUDGEMENT_TEXT`, la que agrupa la tabla `unknowns`) y **una frase de celda** (la que irá en la nota al pie junto a una cifra, con la línea y el año). Esta tarea solo crea el registro, lo prueba y hace que `unknowns_tables` lo use; las notas al pie de las tablas las cambia la Task 3.

**Decisiones de la tarea.**
1. `valor.reasons` es un **módulo hoja**: importa `valor.labels` (nuevo, donde se mueven `labels_es` y `label_es`, que `report.py` reexporta) y `valor.marks` (solo `NO_VALUE`). No importa `report`, `analysis` ni `cli`. Así `keyfigures` y `report` lo usan sin ciclos.
2. `GAP_TEXT`, `JUDGEMENT_TEXT`, `PDF_CHECK_TEXT` y `year_ranges` se **mueven** aquí con el mismo contenido y el mismo orden (los tests que los importan de `valor.report` siguen funcionando porque `report` los reexporta). `GAP_TEXT` y `JUDGEMENT_TEXT` pasan a ser tuplas derivadas de `FAMILIES`.
3. Un código sin familia **no revienta**: `cell_sentence` devuelve «motivo del motor: `código`» (`UNTRANSLATED`). Es la red de seguridad de producción; la prueba de cierre (`test_every_head_the_engine_can_write_has_a_family`) y la prueba de códigos crudos de la Task 16 hacen que ese texto no llegue nunca a una nota de las empresas congeladas.
4. **Notas con y sin explicación en `unknowns`.** Hoy `unknowns` explica solo las notas de `JUDGEMENT_TEXT`. Para no ensancharla, `Family.shown` es `True` en las que `unknowns` ya explica y `False` en las notas que el motor escribe y hoy nadie explica (`total_equity=equity_attrib+minorities_bs`, `growth_capex_on_total_capex_with_ppe_ratio`, `capex_floor`…): tienen su frase en castellano (la regla de cierre las exige) pero `unknowns` las salta.
5. **Los motivos anidados** (`calc._null_from`): `missing_input:<línea>@<año>(<interior>)`, `input_not_meaningful:<línea>@<año>(<interior>)`, `insufficient_history:<línea>@<año>`, `filing_missing:<línea>`, `label_collision:<línea>`. La frase de celda de un anidado es «falta «<línea en castellano>» de {years}: <frase del interior>». `{years}` es un marcador que `Notes` (Task 3) sustituye con `year_ranges` tras juntar los años de las notas que solo se diferencian en el año (C2). **Una sola `{years}` por frase:** el año lo dice la línea de fuera (el suyo o, si no lo lleva, el del interior) y el interior se redacta ya «fechado» (`dated=True`), sin repetirlo.
6. **Nombres de línea en castellano**: `name_es(name)` busca el nombre (sin `@año`) en `labels_es()` (las líneas del plan de cuentas), luego en `DERIVED_NAMES_ES` (las cifras derivadas: `fcf`, `net_debt`, `adjusted_ev`…) y, si no está, lo devuelve tal cual. Un nombre con sufijo `_prior` (`<línea>_prior`, el denominador de una variación) se lee como «<línea> del periodo anterior», y uno con `[ltm]` (`capex[ltm]`) lleva «(últimos doce meses)». **El cierre está aquí, no en la Task 16:** `test_every_figure_name_the_engine_writes_has_a_spanish_name` recorre el motor, saca el nombre de cada cifra que escribe (`div(…, "ebit")`, `calc("net_debt@…", …)`) y falla si `name_es` lo devuelve sin traducir; un nombre nuevo del motor entra en `DERIVED_NAMES_ES` en la misma tarea. `labels_es.toml` NO se toca: `tests/test_labels.py` exige una entrada por línea del plan, ni una más.
7. **La traducción de los motivos de Graham** (`explain_graham`) es propia: el campo `why` de un criterio es una lista separada por comas de partes con su propia sintaxis (`fails_in:[2019, 2020]`, `insufficient_history:7_of_10_years`, `dividends_not_tagged:[…]`, `no_figure:<motivo>`). La cabecera `fails:` / `cannot_check:` es dueña de **todas** las comprobaciones hasta la siguiente cabecera (`fails:current_ratio>=2,long_term_debt<=net_current_assets` es una sola parte, el ejemplo de la spec): se lee la cabecera primero y solo se parte la lista que la sigue.
8. **Regex de código crudo** `RAW_CODE` (decisión 5 del plan): `(?<![\w.-])(?:[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b|fails:)`.

**Files**
- Create: `src/valor/labels.py`, `src/valor/reasons.py`, `tests/test_reasons.py`
- Modify: `src/valor/report.py` (importar y reexportar; `unknowns_tables` pide la frase al registro), `tools/mutations.toml`
- Test: `tests/test_reasons.py`, y las que ya fijan `GAP_TEXT` (`tests/test_identity_table.py`, `tests/test_report_cli.py`, `tests/test_unknowns.py`). `tests/test_labels.py:10` importa `labels_es` de `valor.report`: se mantiene con el reexport (`# noqa: F401`; sin él `ruff --fix` quita el `import` y esa prueba muere al recogerse).

**Interfaces**
- Consumes: `valor.marks.NO_VALUE`; `data/labels_es.toml`.
- Produces (en `valor.reasons`):
  - `@dataclass(frozen=True) class Family: prefix: str; family: str; cell: str; note: bool = False; shown: bool = True`
  - `FAMILIES: tuple[Family, ...]`
  - `GAP_TEXT: tuple[tuple[str, str], ...]`, `JUDGEMENT_TEXT: tuple[tuple[str, str], ...]`, `PDF_CHECK_TEXT: tuple[tuple[str, str], ...]`
  - `UNTRANSLATED: str = "motivo del motor: `{code}`"`
  - `RAW_CODE: re.Pattern[str]`
  - `year_ranges(years: Sequence[int]) -> str`
  - `name_es(name: str) -> str` (sin traducir, lo devuelve tal cual)
  - `explain(code: str) -> str | None` (frase de familia; `None` si no hay familia)
  - `cell_text(code: str, *, nested: bool = False, dated: bool = False) -> tuple[str, tuple[int, ...]]` (plantilla con `{years}` y los años del código; `dated`: la frase que lo contiene ya dice el año)
  - `cell_sentence(code: str) -> str` (la plantilla con sus propios años rellenos)
  - `explain_graham(why: str) -> str`
- Produces (en `valor.labels`): `labels_es() -> dict[str, str]`, `label_es(line_item: str, label: str) -> str`.

- [ ] **Step 1: Pruebas que fallan**

Crear `tests/test_reasons.py`:

```python
import ast
import re
from pathlib import Path

import pytest

import valor
from valor import reasons
from valor.reasons import (
    FAMILIES,
    GAP_TEXT,
    JUDGEMENT_TEXT,
    RAW_CODE,
    UNTRANSLATED,
    cell_sentence,
    cell_text,
    explain,
    explain_graham,
    name_es,
    year_ranges,
)

SRC = Path(valor.__file__).parent


def test_the_four_examples_of_the_spec_read_in_plain_spanish():
    assert cell_sentence("missing_input:dep_ppe@2024(note_only)") == (
        "falta «Depreciación del inmovilizado material» de 2024: el informe solo la da en las "
        "notas, sin cifra etiquetada")
    assert cell_sentence("insufficient_history:revenue@2016") == (
        "no hay cuentas de 2016: la historia guardada es más corta")
    assert cell_sentence("insufficient_history:needs_3_meaningful_years") == (
        "hacen falta al menos 3 años con significado")
    assert cell_sentence("filing_missing:total_equity@2018") == (
        "falta el informe de 2018 en mitad de la serie")


def test_a_nested_reason_translates_its_inside_with_the_same_registry():
    code = "missing_input:maintenance_capex@2024(missing_input:dep_ppe@2024(note_only))"
    text, years = cell_text(code)
    assert years == (2024,) and text.count("{years}") == 1
    assert text == ("falta «Capex de mantenimiento» de {years}: falta «Depreciación del inmovilizado "
                    "material»: el informe solo la da en las notas, sin cifra etiquetada")
    # the price: no year, and the inside is a family of its own
    assert cell_sentence("missing_input:price(quote_not_stored)") == (
        "falta «Precio»: sin cotización guardada: `valor quote` la guarda")


def test_a_year_is_said_once_however_deep_the_reason_goes():
    code = "missing_input:ebit(insufficient_history:revenue@2016)"
    text, years = cell_text(code)
    assert years == (2016,) and text.count("{years}") == 1
    assert cell_sentence(code) == (
        "falta «EBIT (resultado de explotación)» de 2016: la historia guardada es más corta")
    code = "input_not_meaningful:roic@2020(denominator<=0:invested_capital)"
    assert cell_sentence(code).count("2020") == 1


def test_two_lines_joined_by_a_plus_are_both_named():
    assert cell_sentence("missing_input:st_debt+lt_debt@2023(not_tagged)").startswith(
        "falta «Deuda financiera a corto plazo» y «Deuda financiera a largo plazo» de 2023")


@pytest.mark.parametrize("code, words", [
    ("not_tagged", "el informe no trae esta línea"),
    ("no_filing_for_year", "la historia guardada es más corta"),
    ("denominator<=0:ebit", "no significativa: «EBIT (resultado de explotación)» es cero o negativo"),
    ("denominator<=0:adjusted_ev", "el VE ajustado es cero o negativo"),
    ("cagr_end_not_positive", "el valor final no es positivo"),
    ("cagr_start_not_positive", "el valor inicial no es positivo"),
    ("insufficient_history:needs_3_values", "hacen falta al menos 3 cifras"),
    ("insufficient_history:needs_3_meaningful_values", "al menos 3 cifras con significado"),
    ("insufficient_history:7_of_10_years", "hay 7 de los 10 años que se piden"),
    ("insufficient_history:fcf_window7", "la ventana pide 7 años"),
    ("pdf_check_failed:scale", "la escala de la tabla"),
    ("non_contiguous_years:fcf_last5(2021)", "faltan años en mitad de la ventana: 2021"),
    ("share_count_check:jump", "puede haber una partición"),
    ("share_count_check:not_available", "no hay recuento de acciones en la portada"),
    ("input_not_meaningful:roic@2020(denominator<=0:invested_capital)", "no significativa"),
])
def test_each_family_has_a_sentence_a_reader_can_use(code, words):
    assert words in cell_sentence(code), cell_sentence(code)
    assert not RAW_CODE.search(cell_sentence(code).replace("`valor quote`", "")), cell_sentence(code)


def test_a_code_nobody_knows_prints_the_engine_code_and_says_so():
    assert explain("zzz_made_up") is None
    assert cell_sentence("zzz_made_up") == UNTRANSLATED.format(code="zzz_made_up")
    assert UNTRANSLATED == "motivo del motor: `{code}`"


def test_the_family_sentences_of_today_are_kept_word_for_word():
    assert explain("insufficient_history:revenue@2016") == (
        "historia insuficiente: no hay años bastantes para calcularla")
    assert explain("missing_input:dep_ppe@2024(note_only)") == "falta una cifra de la que se calcula"
    assert explain("missing_input:price(quote_not_stored)") == (
        "falta el precio: sin cotización guardada o sin tipo de cambio para convertirla")
    assert explain("floor_binds") == (
        "el capex de mantenimiento lo fija el suelo de la mitad de la depreciación")
    assert dict(GAP_TEXT)["note_only"] == "solo en las notas del informe ESEF: texto sin cifra etiquetada"
    assert dict(JUDGEMENT_TEXT)["leases_inside_debt"] == (
        "los arrendamientos van dentro de la deuda de la empresa")


def test_the_first_family_that_matches_wins_so_the_specific_ones_come_first():
    prefixes = [f.prefix for f in FAMILIES]
    assert prefixes.index("missing_input:price") < prefixes.index("missing_input:")
    assert prefixes.index("quote_not_stored") < prefixes.index("quote_")
    assert prefixes.index("cagr_start_not_positive") < prefixes.index("cagr_")
    assert prefixes.index("pdf_check_failed:scale") < prefixes.index("pdf_check_failed:")


def test_a_note_nobody_explains_in_unknowns_still_has_its_sentence():
    silent = [f for f in FAMILIES if f.note and not f.shown]
    assert {f.prefix for f in silent} >= {"total_equity=equity_attrib+minorities_bs",
                                           "growth_capex_on_total_capex_with_ppe_ratio"}
    assert all(f.cell for f in silent)
    assert all(f.prefix not in dict(JUDGEMENT_TEXT) for f in silent)


def test_a_line_name_comes_from_the_chart_then_the_derived_names_then_itself():
    assert name_es("dep_ppe@2024") == "Depreciación del inmovilizado material"
    assert name_es("net_debt") == "Deuda financiera neta"
    assert name_es("ebit_eur") == "EBIT (resultado de explotación) en euros"
    assert name_es("something_new") == "something_new"
    assert name_es("fcf_before_split_prior") == "FCF antes de la separación del periodo anterior"
    assert name_es("revenue_prior") == "Ingresos del periodo anterior"
    assert name_es("capex[ltm]") == "Capex (últimos doce meses)"
    assert name_es("capex[quarter:current]") == "Capex"


def test_year_ranges_joins_runs_and_never_hides_a_gap():
    assert year_ranges([2014, 2015, 2016, 2019]) == "2014-2016, 2019"
    assert year_ranges([]) == "—"


def test_graham_reasons_are_read_part_by_part():
    why = "insufficient_history:7_of_10_years,fails_in:[2019, 2020],dividends_not_tagged:[2012]"
    text = explain_graham(why)
    assert text == ("hay 7 de los 10 años que se piden; no cumple en 2019-2020; "
                    "la empresa no etiqueta los dividendos en 2012")
    assert explain_graham("fails:current_ratio>=2") == "el ratio corriente es inferior a 2"
    both = "current_ratio>=2,long_term_debt<=net_current_assets"  # the spec's own example of C1
    assert explain_graham(f"fails:{both}") == (
        "el ratio corriente es inferior a 2; la deuda a largo plazo supera el activo corriente neto")
    assert explain_graham(f"cannot_check:{both}") == (
        "no se puede comprobar que el ratio corriente llegue a 2; no se puede comprobar que la deuda "
        "a largo plazo no supere el activo corriente neto")
    assert explain_graham(f"fails:{both},fails_in:[2019, 2020]").endswith("activo corriente neto; "
                                                                           "no cumple en 2019-2020")
    assert explain_graham("cannot_check:long_term_debt<=net_current_assets") == (
        "no se puede comprobar que la deuda a largo plazo no supere el activo corriente neto")
    assert explain_graham("start_eps_not_positive") == "el BPA medio inicial no es positivo"
    assert explain_graham("per_x_pb=17,3") == "PER por precio / valor contable: 17,3"
    assert explain_graham("no_figure:missing_input:eps_diluted@2013(note_only)").startswith(
        "sin cifra: falta «BPA diluido» de 2013")


# ---- the closure: every head the engine can write has a family ---------------------------------

def _constants() -> dict[str, str]:
    """The module-level string constants of the engine (``NOT_TAGGED = "not_tagged"``)."""
    found: dict[str, str] = {}
    for path in SRC.rglob("*.py"):
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name) and node.targets[0].id.isupper()
                    and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
                found[node.targets[0].id] = node.value.value
    return found


# What a variable holds when the head is not a literal: the values the engine can give it at run time.
RUNTIME_HEADS = {
    "follows": ["interim_does_not_follow_the_last_annual"],
    "rate": ["no_balance_sheet_date", "no_price_date", "fiscal_start_unknown:2020",
             "fx_unavailable:USD@2020-12-31"],
    "why": ["derived_needs:cfo", "derived_basis_differs:cfo"],
    "reason": [], "culprit": [],
}
DYNAMIC = ("<expr>",)  # a head built from a variable: its pieces are heads of their own


def _head(node: ast.AST, constants: dict[str, str]) -> list[str]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.JoinedStr):
        head = ""
        for part in node.values:  # the leading text, and a constant of the engine named by a variable
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                head += part.value
            elif (isinstance(part, ast.FormattedValue) and isinstance(part.value, ast.Name)
                  and part.value.id in constants):
                head += constants[part.value.id]
            else:
                break
        return [head] if head else []
    if isinstance(node, ast.Name):
        return [constants[node.id]] if node.id in constants else RUNTIME_HEADS.get(node.id, [])
    if isinstance(node, ast.BinOp):
        return _head(node.left, constants)
    return []


def engine_heads() -> set[str]:
    constants, heads = _constants(), set()
    for path in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else None
            if name == "missing" and len(node.args) >= 2:
                heads.update(_head(node.args[1], constants))
            if name == "NotMeaningful" and node.args:
                heads.update(_head(node.args[0], constants))
            if name == "calc":
                for kw in node.keywords:
                    if kw.arg == "notes" and isinstance(kw.value, (ast.List, ast.Tuple)):
                        for element in kw.value.elts:
                            heads.update(_head(element, constants))
            for kw in node.keywords:
                if kw.arg == "reason":
                    heads.update(_head(kw.value, constants))
    return {h for h in heads if h and h not in DYNAMIC}


def test_the_scan_finds_the_heads_of_the_engine():
    heads = engine_heads()
    assert {"capex_ppe_includes_intangibles", "not_tagged", "cagr_end_not_positive",
            "insufficient_history:", "denominator<=0:", "missing_input:st_debt+lt_debt@"} <= heads
    assert len(heads) > 40


def test_the_scan_reads_an_fstring_that_starts_with_a_constant_of_the_engine():
    """``missing(label, f"{INSUFFICIENT_HISTORY}:{label}")`` (metrics/windows.py) was invisible to it."""
    node = ast.parse('f"{INSUFFICIENT_HISTORY}:{label}"', mode="eval").body
    assert _head(node, {"INSUFFICIENT_HISTORY": "insufficient_history"}) == ["insufficient_history:"]
    assert _head(ast.parse('f"missing_input:{name}@{year}"', mode="eval").body, {}) == ["missing_input:"]
    assert _head(ast.parse('f"{name}_prior"', mode="eval").body, {}) == []


def test_every_head_the_engine_can_write_has_a_family():
    missing = sorted(h for h in engine_heads() if explain(h) is None)
    assert not missing, f"codes without a family in valor.reasons.FAMILIES: {missing}"


def test_a_head_nobody_registered_would_fail_the_closure(monkeypatch):
    monkeypatch.setattr(reasons, "FAMILIES", tuple(f for f in FAMILIES if f.prefix != "not_tagged"))
    assert explain("not_tagged") is None


# Where the engine names a figure, and the positions of the arguments that are the name
NAMING_CALLS = {"div": (2,), "calc": (0,), "missing": (0,), "Val": (0,), "assumed_zero": (0,),
                "_ratio": (0, 4), "_margin": (0,), "average": (0,)}


def engine_names() -> set[str]:
    """The name of every figure the engine writes in a code or in a ``Val`` (``div(a, b, "ebit")``,
    ``calc("net_debt@2023", …)``), without the year. A name built from a variable (``f"{name}_prior"``)
    has no head here: ``name_es`` reads its suffix."""
    names: set[str] = set()
    for path in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            called = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else None
            for position in NAMING_CALLS.get(called, ()):
                if position < len(node.args):
                    names.update(_head(node.args[position], {}))
    return {name for name in names if name and name[0].isalpha()}


def test_every_figure_name_the_engine_writes_has_a_spanish_name():
    untranslated = sorted(n for n in engine_names() if name_es(n) == re.split(r"[@\[]", n)[0])
    assert not untranslated, f"names without a Spanish name in valor.reasons.DERIVED_NAMES_ES: {untranslated}"
    assert len(engine_names()) > 30


def test_the_runtime_heads_have_a_family_too():
    for codes in RUNTIME_HEADS.values():
        for code in codes:
            assert explain(code) is not None, code


def test_the_raw_code_pattern_catches_engine_codes_and_not_spanish():
    for text in ("missing_input:dep_ppe@2024(note_only)", "not_tagged", "price_given_by_hand",
                 "fails:current_ratio>=2", "ver insufficient_history aquí",
                 "fails:growth"):  # a check with no underscore: only the ``fails:`` head matches it
        assert RAW_CODE.search(text), text
    for text in ("falta «Depreciación» de 2024: el informe solo la da en las notas",
                 "cifras: 1,3x ✓", "valor share-count", "Deuda financiera neta / EBIT",
                 "sources/share-count-2.txt", "NL0015001W49", "plx:CurrentBorrowings"):
        assert not RAW_CODE.search(text), text
```

Si, al ejecutar la prueba de cierre, la lista de códigos sin familia incluye alguno que el planificador no vio (el escáner es el que manda), el implementador **añade la familia** (con frase de familia y de celda) en lugar de relajar la prueba. Las variables que la prueba no sabe resolver (`RUNTIME_HEADS`) se completan mirando de dónde sale el valor.

- [ ] **Step 2: Correrlas y ver que fallan**

```bash
.venv/bin/python -m pytest -q tests/test_reasons.py 2>&1 | tail -5
```
Esperado: `ModuleNotFoundError: No module named 'valor.reasons'`.

- [ ] **Step 3: Implementar**

**3a. `src/valor/labels.py`** (se mueve tal cual de `report.py:453-463`):

```python
"""The Spanish label of every line of the chart, as the report prints it."""

from __future__ import annotations

import functools
import tomllib
from importlib import resources


@functools.cache
def labels_es() -> dict[str, str]:
    """The Spanish label of every line of the chart (``data/labels_es.toml``): the report is in
    Spanish, the chart and ``valor accounts`` keep their English labels."""
    data = tomllib.loads(resources.files("valor.data").joinpath("labels_es.toml").read_text(encoding="utf-8"))
    return dict(data["labels"])


def label_es(line_item: str, label: str) -> str:
    """The Spanish label of a line of the chart; a line the table does not know keeps ``label``."""
    return labels_es().get(line_item, label)
```
En `report.py`, borrar las dos funciones y los tres `import` que dejan de usarse (`functools`, `tomllib` y `from importlib import resources`: `ruff` los marca) y añadir `from valor.labels import label_es, labels_es  # noqa: F401  (re-exported)` (solo `label_es` se llama dentro de `report.py`; `labels_es` se reexporta para `tests/test_labels.py`, así que el `noqa` es necesario).

**3b. `src/valor/reasons.py`.** El módulo entero:

```python
"""One registry of why the engine has no figure for a year, or has one by a rule, in plain Spanish.

Every code the engine can write (``Val.reason`` and the notes of judgement) belongs to a *family*
here, with two sentences: the family sentence, which groups the rows of the ``unknowns`` table, and
the cell sentence, which a footnote prints beside a figure (with the line and the year when the code
says them). A code with no family prints «motivo del motor: `code`» and a test fails: the closure of
``tests/test_reasons.py`` scans the engine for every head it writes. A leaf module: it imports the
Spanish labels and nothing of the report."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from valor.labels import labels_es
from valor.marks import NO_VALUE

UNTRANSLATED = "motivo del motor: `{code}`"
# An identifier of the engine in the text a reader sees: lowercase, with an underscore (the engine
# writes ``not_tagged``, ``dep_ppe``, ``missing_input:…``); a Spanish word has none. ``fails:`` is the
# one head of Graham without it.
RAW_CODE = re.compile(r"(?<![\w.-])(?:[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b|fails:)")


def year_ranges(years: Sequence[int]) -> str:
    """``2014-2016, 2019``: the years as runs, so a gap between them is never hidden."""
    runs: list[list[int]] = []
    for year in sorted(set(years)):
        if runs and year == runs[-1][-1] + 1:
            runs[-1].append(year)
        else:
            runs.append([year])
    return ", ".join(str(r[0]) if len(r) == 1 else f"{r[0]}-{r[-1]}" for r in runs) or NO_VALUE


# What each check of a PDF figure refuses (``pdf.assemble.PRECEDENCE``), in the order of that tuple
PDF_CHECK_TEXT = (
    ("printed", "la cifra impresa no se pudo leer como número"),
    ("not_consolidated", "la cifra no es de las cuentas consolidadas"),
    ("text_lookup", "la cifra no aparece en la capa de texto de la página"),
    ("duplicate_disagrees", "la misma línea se lee dos veces con valores distintos"),
    ("sign", "el signo de la cifra no es el que el plan guarda para la línea"),
    ("identity", "la cifra rompe una identidad contable del informe"),
    ("table_shape", "la tabla no tiene la forma que se esperaba"),
    ("scale", "la escala de la tabla (miles, millones) no cuadra"),
    ("currency", "la moneda de la cifra no cuadra con la del informe"),
    ("comparative", "la cifra no coincide con el comparativo de otro informe"),
    ("esef_overlap", "la cifra no coincide con el año que el primer informe ESEF etiqueta"),
    ("no_check", "ninguna comprobación ata la cifra: el total de una nota que no se pudo cotejar con el "
                "estado ni con la cifra oficial"),
)


@dataclass(frozen=True)
class Family:
    prefix: str        # a code belongs to the first family whose prefix it starts with
    family: str        # the sentence of the ``unknowns`` row: no year, no line
    cell: str          # the footnote beside a figure; ``{years}`` stands for the years of the code
    note: bool = False  # a note of judgement on a figure that has a value, not a gap
    shown: bool = True  # ``unknowns`` explains it (the notes it does not explain today are False)
    nested: str | None = None  # the cell sentence when it comes after «falta «línea» de 2024: »


def _gap(prefix: str, family: str, cell: str | None = None, nested: str | None = None) -> Family:
    return Family(prefix, family, cell or family, nested=nested)


def _note(prefix: str, text: str, *, shown: bool = True, cell: str | None = None) -> Family:
    return Family(prefix, text, cell or text, note=True, shown=shown)


FAMILIES: tuple[Family, ...] = (
    # ---- no figure: the history and the inputs
    _gap("insufficient_history", "historia insuficiente: no hay años bastantes para calcularla",
         "la historia guardada es más corta de lo que hace falta"),
    _gap("missing_input:price",
         "falta el precio: sin cotización guardada o sin tipo de cambio para convertirla",
         "falta el precio"),
    _gap("missing_input:", "falta una cifra de la que se calcula", "falta una cifra de la que se calcula"),
    _gap("input_not_meaningful:", "una cifra de la que se calcula no es significativa",
         "una cifra de la que se calcula no es significativa"),
    _gap("denominator<=0", "denominador nulo o negativo: no significativa",
         "no significativa: el denominador es cero o negativo"),
    _gap("filing_missing", "falta el informe de ese año en mitad de la serie",
         "falta el informe de ese año en mitad de la serie"),
    _gap("label_collision", "dos etiquetas del informe PDF caen en la misma línea: no se toma ninguna",
         "dos etiquetas del informe PDF caen en la misma línea: no se toma ninguna"),
    _gap("not_tagged_but_ifrs16_lease_liabilities_reported",
         "la empresa tiene arrendamientos NIIF 16 y no etiqueta el principal pagado",
         "la empresa tiene arrendamientos NIIF 16 y no etiqueta el principal pagado: no se toma como cero"),
    _gap("not_tagged_but_interest_expense_reported",
         "la empresa paga intereses de deuda y no etiqueta la deuda a largo plazo",
         "la empresa paga intereses de deuda y no etiqueta la deuda a largo plazo: no se toma como cero"),
    _gap("not_tagged", "la empresa no da esta línea en su informe", "el informe no trae esta línea"),
    _gap("no_filing_for_year", "no hay cuentas de ese año: la historia guardada es más corta",
         "no hay cuentas de ese año: la historia guardada es más corta",
         nested="la historia guardada es más corta"),
    _gap("not_computed", "la cifra no se calculó", "la cifra no se calculó"),
    _gap("no_reason", "la cifra no se calculó", "la cifra no se calculó"),
    # ---- no figure: the reading of the report
    _gap("no_mapping", "un concepto del informe sin mapear a la línea",
         "el informe trae un concepto que el motor no sabe a qué línea llevar"),
    _gap("not_read_in_pdf", "una línea que el informe PDF no dio, en un año cuyo estado imprime una fila "
                            "que ninguna etiqueta leyó: no se toma como cero",
         "el informe PDF no la da y no se toma como cero"),
    _gap("label_not_mapped", "una etiqueta del informe PDF que ninguna línea del plan reconoce: no se lee",
         "una etiqueta del informe PDF que el motor no reconoce: no se lee"),
    *(_gap(f"pdf_check_failed:{check}", f"informe PDF, comprobación fallida ({check}): {text}",
           f"informe PDF: {text}") for check, text in PDF_CHECK_TEXT),
    _gap("pdf_check_failed:", "informe PDF: una comprobación de la cifra falló y no se toma",
         "informe PDF: una comprobación de la cifra falló y no se toma"),
    _gap("ambiguous_concept:", "concepto ambiguo: puede ser la línea, su hermana o la suma de ambas",
         "el concepto del informe puede ser esta línea, su hermana o la suma de ambas"),
    _gap("split_adjustment_unknown", "no se sabe si la cifra por acción está ajustada por particiones",
         "no se sabe si la cifra por acción está ajustada por particiones"),
    _gap("note_only", "solo en las notas del informe ESEF: texto sin cifra etiquetada",
         "el informe solo la da en las notas, sin cifra etiquetada"),
    _gap("other_currency:", "el informe la presenta en otra moneda: no se convierte",
         "el informe la presenta en otra moneda: no se convierte"),
    _gap("capex_zero_from_wide_concept",
         "capex cero en el concepto amplio de inversiones: no se toma como cero (puede ser una sola fila)"),
    _gap("capex_zero_against_investing_outflow",
         "capex cero con salidas de inversión materiales en el mismo periodo: no se toma como cero"),
    _gap("capex_ppe_includes_intangibles",
         "el capex de inmovilizado material ya incluye los intangibles: sumarlos los contaría dos veces"),
    _gap("conflict:sources", "el informe ESEF y el 20-F de la SEC dan valores distintos"),
    _gap("conflict:twins", "dos versiones del mismo informe ESEF dan valores distintos"),
    _gap("conflict:concepts", "dos conceptos del informe dan valores distintos para la misma línea"),
    _gap("conflict:filings:", "dos informes dan valores distintos para ese año"),
    _gap("source_unavailable:not_indexed", "el informe de ese año no está en el índice del registro"),
    # ---- no figure: the period reports
    _gap("ltm_needs:", "falta una línea para los doce meses: el informe intermedio no la trae"),
    _gap("ltm_basis_differs:", "los doce meses no salen en la misma base"),
    _gap("derived_needs:", "falta una línea para derivar la cifra del informe intermedio"),
    _gap("derived_basis_differs:", "las líneas del informe intermedio no salen en la misma base"),
    _gap("not_reported_in_period", "el informe intermedio no da esta línea en el periodo"),
    _gap("period_length_unknown", "no se conoce la duración del periodo: `valor fetch` lo guarda",
         "no se conoce la duración del periodo: `valor fetch` lo guarda"),
    _gap("interim_does_not_follow_the_last_annual", "el informe intermedio no sigue al último informe anual"),
    _gap("no_interim_balance_sheet", "no hay balance intermedio posterior al último informe anual"),
    _gap("debt_untagged_in_interim", "el informe intermedio no etiqueta la deuda"),
    # ---- no figure: the market
    _gap("per_share_refused:", "por acción, rechazada: el recuento de acciones no casa con el informe"),
    _gap("share_count_check:jump", "salto en el recuento de acciones: puede haber una partición después "
                                   "del último informe anual"),
    _gap("share_count_check:not_available", "no hay recuento de acciones en la portada con el que "
                                            "comprobar una partición"),
    _gap("share_count_check:", "el recuento de acciones de la portada no está comprobado"),
    _gap("quote_not_stored", "sin cotización guardada: `valor quote` la guarda"),
    _gap("quote_", "la cotización guardada no sirve: le falta la moneda o la fecha"),
    _gap("fx_unavailable", "sin tipo de cambio guardado para esa fecha"),
    _gap("no_balance_sheet_date", "no hay fecha de balance para convertir a euros"),
    _gap("no_price_date", "no hay fecha de cotización para convertir a euros"),
    _gap("fiscal_start_unknown:", "no se conoce el inicio del ejercicio para convertir a euros"),
    _gap("reporting_currency_unknown", "no se sabe en qué moneda presenta la empresa"),
    _gap("cover_share_count_not_available", "la portada no trae recuento de acciones"),
    _gap("official_count_", "el recuento de acciones del informe anual registrado no se puede usar"),
    _gap("unresolved_share_classes", "la empresa tiene varias clases de acciones sin resolver"),
    # ---- no figure: a rule of the metric
    _gap("cagr_start_not_positive", "un extremo del crecimiento compuesto no es positivo: no significativo",
         "no significativo: el valor inicial no es positivo"),
    _gap("cagr_end_not_positive", "un extremo del crecimiento compuesto no es positivo: no significativo",
         "no significativo: el valor final no es positivo"),
    _gap("cagr_", "un extremo del crecimiento compuesto no es positivo: no significativo"),
    _gap("all_years_not_meaningful", "ningún año tiene significado para esta cifra"),
    _gap("non_contiguous_years:", "faltan años en mitad de la ventana: no se promedia"),
    _gap("sign_change_in_average", "la media cambia de signo: no significativa"),
    _gap("tax_rate_outside_0_1", "la tasa impositiva sale fuera de 0 a 100 %: no significativa"),
    _gap("negative_capex", "el capex es negativo: un reembolso neto no es un gasto que mantener"),
    _gap("non_positive_depreciation", "la depreciación no es positiva: no sirve de suelo para el capex"),
    _gap("not_applicable:no_lease_interest",
         "no se aplica: la empresa no etiqueta intereses de arrendamientos"),
    # ---- a figure with a value, by a rule (notes of judgement)
    _note("floor_binds", "el capex de mantenimiento lo fija el suelo de la mitad de la depreciación"),
    _note("floor_exceeds_capex", "el suelo supera el capex: el mantenimiento se toma igual al capex"),
    _note("floor_from_da_total", "el suelo usa la depreciación y amortización conjunta"),
    _note("leases_inside_debt", "los arrendamientos van dentro de la deuda de la empresa"),
    _note("approximation:", "aproximación: EBIT menos los intereses de arrendamientos"),
    _note("left_out:", "un año no significativo queda fuera de la media"),
    _note("basis_break:", "media a caballo de un cambio de base contable"),
    _note("stale_share_count", "recuento de acciones de más de seis meses"),
    _note("split_check_by_official_count", "PER con la comprobación de partición hecha por el recuento "
                                           "oficial (valor share-count)"),
    _note("official_share_count", "acciones del recuento del informe anual registrado por la skill"),
    _note("total_equity=equity_attrib+minorities_bs", "el patrimonio total suma el de los accionistas y los "
                                                      "minoritarios", shown=False),
    _note("growth_capex_on_total_capex_with_ppe_ratio",
          "el capex de crecimiento usa el capex total con el cociente del inmovilizado material",
          shown=False),
    _note("capex_floor", "el suelo del capex", shown=False),
    _note("lease_principal_not_tagged",
          "principal de arrendamientos financieros sin etiquetar: se toma como 0", shown=False),
    _note("derived:", "línea calculada por el motor, no impresa por la empresa", shown=False),
    _note("price_before_balance", "el precio es anterior al balance", shown=False),
    _note("xbrl_lag:", "el último informe aún no está en los datos XBRL", shown=False),
    _note("fiscal_year_change:", "el ejercicio cambió de duración", shown=False),
    _note("assumed_zero:", "tratada como 0", shown=False),
    # ---- the restatements table
    _gap("original_basis_unknown", "no se sabe en qué base estaba la cifra original"),
    _gap("original_value_not_recorded", "no se guardó la cifra original"),
    _gap("original_document_not_recorded", "no se guardó el documento de la cifra original"),
    _gap("restated_in_not_recorded", "no se guardó el informe donde se reexpresó"),
)

# The tuples older code (and its tests) import: derived from the registry, in its order.
GAP_TEXT: tuple[tuple[str, str], ...] = tuple((f.prefix, f.family) for f in FAMILIES if not f.note)
JUDGEMENT_TEXT: tuple[tuple[str, str], ...] = tuple(
    (f.prefix, f.family) for f in FAMILIES if f.note and f.shown)

# The Spanish name of a figure the engine derives (the lines of the chart are in ``labels_es``).
DERIVED_NAMES_ES = {
    "accruals": "Devengos", "adjusted_ev": "VE ajustado", "capex": "Capex",
    "capex_floor": "Suelo del capex", "capex_revenue": "Capex / ventas",
    "capital_employed": "Capital empleado", "cash_conversion": "Conversión en caja",
    "client_float": "Fondos de clientes netos", "conservative_ev": "VE conservador",
    "current_ratio": "Ratio corriente", "dividends_paid_amount": "Dividendos pagados",
    "dps_over_eps": "Dividendo / BPA", "ebit_margin": "Margen EBIT",
    "ebit_without_leases": "EBIT sin arrendamientos", "eps_avg_end": "BPA medio final",
    "eps_avg_start": "BPA medio inicial", "ev_ebit": "VE / EBIT",
    "ev_pension_associates": "VE con pensiones y asociadas", "ev_with_leases": "VE con arrendamientos",
    "fcf": "FCF", "fcf_before_leases": "FCF antes de arrendamientos", "fcf_minus_sbc": "FCF menos SBC",
    "fcf_simple": "FCF simple", "fcf_simple_before_leases": "FCF simple antes de arrendamientos",
    "fcf_simple_flow": "FCF simple", "goodwill_assets": "Fondo de comercio / activos",
    "goodwill_equity": "Fondo de comercio / patrimonio", "gross_margin": "Margen bruto",
    "growth_capex": "Capex de crecimiento", "interest_cover": "Cobertura de intereses",
    "interest_cover_paid": "Cobertura de intereses pagados", "invested_capital": "Capital invertido",
    "lease_principal": "Principal de arrendamientos", "leases": "Arrendamientos", "liquid": "Liquidez",
    "maintenance_capex": "Capex de mantenimiento", "market_cap": "Capitalización",
    "net_current_assets": "Activo corriente neto", "net_debt": "Deuda financiera neta",
    "net_debt_ebit": "Deuda neta / EBIT", "net_debt_leases": "Deuda neta más arrendamientos",
    "net_debt_leases_ebit": "(Deuda neta + arrendamientos) / EBIT",
    "net_debt_ebit_ex_leases": "Deuda neta / EBIT sin arrendamientos",
    "net_debt_with_noncurrent_securities": "Deuda neta con valores no corrientes",
    "net_margin": "Margen neto", "payout": "Payout", "per": "PER",
    "per3": "PER sobre el BPA medio de 3 años", "price": "Precio", "price_book": "Precio / valor contable",
    "roce": "ROCE", "roe": "ROE", "roic": "ROIC", "sbc_revenue": "SBC / ventas", "shares": "Acciones",
    "tax_rate": "Tasa impositiva",
    # the figures of the averages, of the twelve months and of the prior period (latest.py, returns.py)
    "average_capital_employed": "Capital empleado medio",
    "average_equity_attrib": "Patrimonio medio atribuido a la dominante",
    "average_invested_capital": "Capital invertido medio",
    "ebit_ltm": "EBIT de los últimos doce meses", "ev_ebit_ltm": "VE / EBIT de los últimos doce meses",
    "eps_diluted_avg3": "BPA diluido medio de 3 años", "fcf_before_split": "FCF antes de la separación",
    "net_profit_ltm": "Beneficio neto de los últimos doce meses",
    "per_cap_ltm": "PER sobre la capitalización de los últimos doce meses",
}


def name_es(name: str) -> str:
    """The Spanish name of a line or of a figure the engine derives; one it does not know comes
    back as it is (``test_every_figure_name_the_engine_writes_has_a_spanish_name`` names it)."""
    base, bracket, period = name.partition("[")  # ``capex[ltm]``, ``capex[quarter:current]``
    base = base.split("@")[0]
    if base.endswith("_eur") and base != "_eur":
        return f"{name_es(base[:-4])} en euros"
    if base.endswith("_prior"):
        return f"{name_es(base[:-6])} del periodo anterior"
    found = labels_es().get(base) or DERIVED_NAMES_ES.get(base)
    if found and bracket and period.startswith("ltm]"):
        return f"{found} (últimos doce meses)"
    return found or base


def _family(code: str) -> Family | None:
    return next((f for f in FAMILIES if code.startswith(f.prefix)), None)


def explain(code: str) -> str | None:
    """The family sentence of a code, or ``None`` if the engine has no family for it."""
    found = _family(code)
    return found.family if found else None


_MISSING = re.compile(r"^(missing_input|input_not_meaningful):([^@(]+?)(?:@(\d{4}))?(?:\((.*)\))?$", re.S)
_HISTORY = (
    (re.compile(r"^needs_(\d+)_meaningful_years$"), "hacen falta al menos {0} años con significado"),
    (re.compile(r"^needs_(\d+)_meaningful_values$"), "hacen falta al menos {0} cifras con significado"),
    (re.compile(r"^needs_(\d+)_values$"), "hacen falta al menos {0} cifras"),
    (re.compile(r"^(\d+)_of_(\d+)_years$"), "hay {0} de los {1} años que se piden"),
    (re.compile(r"^\w+_window(\d+)$"), "la ventana pide {0} años y la historia guardada es más corta"),
)
_NON_CONTIGUOUS = re.compile(r"^non_contiguous_years:[^(]*\(([\d, ]*)\)$")
_DENOMINATOR = re.compile(r"^denominator<=0:(\w+)$")
_FILING_MISSING = re.compile(r"^filing_missing:[^@]+@(\d{4})$")


def _lines(raw: str) -> str:
    return " y ".join(f"«{name_es(part)}»" for part in raw.split("+"))


def cell_text(code: str, *, nested: bool = False, dated: bool = False) -> tuple[str, tuple[int, ...]]:
    """The footnote sentence of a code as a template with ``{years}`` where the code names years,
    and those years. Two cells whose templates are equal differ only in the year (C2). ``dated``: the
    sentence this one sits in already says the year, so this one leaves it out (one ``{years}`` each)."""
    if match := _MISSING.match(code):
        kind, names, year, inner = match.groups()
        years = (int(year),) if year and not dated else ()
        if kind == "input_not_meaningful":  # the inside already says it is not meaningful
            text, inner_years = cell_text(inner or "", nested=True, dated=dated or bool(years))
            return text + (" en {years}" if years else ""), years or inner_years
        head = "falta " + _lines(names)
        if not inner:
            return head + (" de {years}" if years else ""), years
        _, inner_years = cell_text(inner, nested=True)
        years = years or (() if dated else inner_years)  # the outer line says the year, else the inside's
        text, _ = cell_text(inner, nested=True, dated=dated or bool(years))
        return f"{head}{' de {years}' if years else ''}: {text}", years
    if code.startswith("insufficient_history:"):
        rest = code.split(":", 1)[1]
        for pattern, template in _HISTORY:
            if found := pattern.match(rest):
                return template.format(*found.groups()), ()
        if found := re.match(r"^[\w]+@(\d{4})$", rest):
            if dated:
                return "la historia guardada es más corta", ()
            return "no hay cuentas de {years}: la historia guardada es más corta", (int(found[1]),)
    if found := _NON_CONTIGUOUS.match(code):
        holes = found[1].replace(" ", "").replace(",", ", ")
        return f"faltan años en mitad de la ventana: {holes}", ()
    if found := _DENOMINATOR.match(code):
        what = name_es(found[1])
        subject = f"el {what}" if what.startswith("VE ") else f"«{what}»"
        return f"no significativa: {subject} es cero o negativo", ()
    if found := _FILING_MISSING.match(code):  # the engine writes filing_missing:<line>@<year> (calc.py)
        if dated:
            return "falta el informe de ese año en mitad de la serie", ()
        return "falta el informe de {years} en mitad de la serie", (int(found[1]),)
    family = _family(code)
    if family is None:
        return UNTRANSLATED.format(code=code), ()
    return (family.nested if nested and family.nested else family.cell), ()


def cell_sentence(code: str) -> str:
    text, years = cell_text(code)
    return text.replace("{years}", year_ranges(years))


_GRAHAM_CHECKS = {
    "current_ratio>=2": ("el ratio corriente es inferior a 2",
                         "no se puede comprobar que el ratio corriente llegue a 2"),
    "long_term_debt<=net_current_assets": (
        "la deuda a largo plazo supera el activo corriente neto",
        "no se puede comprobar que la deuda a largo plazo no supere el activo corriente neto"),
}
_YEARS_LIST = re.compile(r"\[([\d, ]*)\]")
_UNTAGGED = re.compile(r"^(\w+)_not_tagged:\[([\d, ]*)\]$")
_GRAHAM_NAMES = {"dividends": "los dividendos"}


def _years_of(raw: str) -> str:
    return year_ranges([int(y) for y in re.findall(r"\d{4}", raw)])


def _graham_part(part: str) -> str:
    if part.startswith("fails:"):
        return "; ".join(_GRAHAM_CHECKS[c][0] if c in _GRAHAM_CHECKS else cell_sentence(c)
                         for c in part[6:].split(","))
    if part.startswith("cannot_check:"):
        return "; ".join(_GRAHAM_CHECKS[c][1] if c in _GRAHAM_CHECKS else cell_sentence(c)
                         for c in part[13:].split(","))
    if part.startswith("fails_in:"):
        return f"no cumple en {_years_of(part)}"
    if part.startswith("no_figure_in:"):
        return f"sin cifra en {_years_of(part)}"
    if found := _UNTAGGED.match(part):
        return f"la empresa no etiqueta {_GRAHAM_NAMES.get(found[1], found[1])} en {_years_of(part)}"
    if part.startswith("no_figure:"):
        return f"sin cifra: {cell_sentence(part[10:])}"
    if part == "start_eps_not_positive":
        return "el BPA medio inicial no es positivo"
    if part.startswith("per_x_pb="):
        return f"PER por precio / valor contable: {part[9:]}"
    return cell_sentence(part)


_GRAHAM_HEAD = re.compile(r"(?:fails_in|no_figure_in|no_figure|insufficient_history|fails|cannot_check"
                          r"|\w+_not_tagged):|start_eps_not_positive$|per_x_pb=")
_CHECK_LISTS = ("fails:", "cannot_check:")


def _graham_parts(why: str) -> list[str]:
    """The parts of a reason of Graham. The head of a list of checks (``fails:``, ``cannot_check:``) owns
    every piece up to the next head: ``fails:current_ratio>=2,long_term_debt<=net_current_assets`` is one."""
    parts: list[str] = []
    for piece in re.split(r",(?=[a-z])", why):
        if parts and parts[-1].startswith(_CHECK_LISTS) and not _GRAHAM_HEAD.match(piece):
            parts[-1] += "," + piece
        elif piece:
            parts.append(piece)
    return parts


def explain_graham(why: str) -> str:
    """The reason of a criterion of Graham, which is a list of parts separated by commas
    (``insufficient_history:7_of_10_years,fails_in:[2019, 2020]``), as a sentence."""
    return "; ".join(_graham_part(part) for part in _graham_parts(why))
```

Nota: el patrón de `insufficient_history:<línea>@<año>` solo admite `\w+` como línea; `name_es` no se usa en esa frase (no nombra la línea, solo el año, como pide la spec).

**3c. `report.py`**: sustituir las definiciones de `PDF_CHECK_TEXT`, `GAP_TEXT`, `JUDGEMENT_TEXT` y `year_ranges` por `from valor.reasons import GAP_TEXT, JUDGEMENT_TEXT, PDF_CHECK_TEXT, year_ranges  # noqa: F401` (se reexportan: los tests de `report` los importan de ahí). `unknowns_tables` sigue usando `_explained(reason, GAP_TEXT)`: cambia solo que ahora hay familia para más códigos y `sin valor` se vuelve raro. **No** se toca nada más de `report.py` en esta tarea.

- [ ] **Step 4: Pasan, y la suite entera con `ruff`**

```bash
.venv/bin/python -m pytest -q tests/test_reasons.py tests/test_unknowns.py tests/test_identity_table.py tests/test_report_cli.py tests/test_labels.py tests/test_report.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```
Las pruebas de `unknowns` que fijaban «sin valor» para un código que ahora tiene familia se actualizan aquí al texto nuevo (y se nombran en el informe). Las que fijaban los textos de hoy no deben cambiar.

- [ ] **Step 5: Mutaciones (`p8-2`)**

```toml
[[mutation]]
task = "p8-2"
file = "src/valor/reasons.py"
old = '''    _gap("not_tagged", "la empresa no da esta línea en su informe", "el informe no trae esta línea"),'''
new = '''    _gap("not_tagged_x", "la empresa no da esta línea en su informe", "el informe no trae esta línea"),'''
tests = ["tests/test_reasons.py"]
note = "a head of the engine loses its family"

[[mutation]]
task = "p8-2"
file = "src/valor/reasons.py"
old = '''        return f"{head}{' de {years}' if years else ''}: {text}", years'''
new = '''        return f"{head}: {text}", years'''
tests = ["tests/test_reasons.py"]
note = "a nested reason drops the year of the outer line"

[[mutation]]
task = "p8-2"
file = "src/valor/reasons.py"
old = '''        text, _ = cell_text(inner, nested=True, dated=dated or bool(years))'''
new = '''        text, _ = cell_text(inner, nested=True)'''
tests = ["tests/test_reasons.py"]
note = "a nested reason says its year again inside the sentence of the outer one"

[[mutation]]
task = "p8-2"
file = "src/valor/reasons.py"
old = '''RAW_CODE = re.compile(r"(?<![\w.-])(?:[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b|fails:)")'''
new = '''RAW_CODE = re.compile(r"(?<![\w.-])(?:[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b)")'''
tests = ["tests/test_reasons.py"]
note = "the raw-code pattern forgets the fails: head"

[[mutation]]
task = "p8-2"
file = "src/valor/reasons.py"
old = '''    for piece in re.split(r",(?=[a-z])", why):'''
new = '''    for piece in why.split(","):'''
tests = ["tests/test_reasons.py"]
note = "the Graham reason splits inside a list of years"

[[mutation]]
task = "p8-2"
file = "src/valor/reasons.py"
old = '''        if parts and parts[-1].startswith(_CHECK_LISTS) and not _GRAHAM_HEAD.match(piece):'''
new = '''        if parts and parts[-1].startswith(_CHECK_LISTS) and _GRAHAM_HEAD.match(piece):'''
tests = ["tests/test_reasons.py"]
note = "the second check of a failed Graham criterion is not joined to its head"

[[mutation]]
task = "p8-2"
file = "src/valor/reasons.py"
old = '''    return next((f for f in FAMILIES if code.startswith(f.prefix)), None)'''
new = '''    return next((f for f in reversed(FAMILIES) if code.startswith(f.prefix)), None)'''
tests = ["tests/test_reasons.py"]
note = "the last family that matches wins instead of the first"

[[mutation]]
task = "p8-2"
file = "src/valor/reasons.py"
old = '''    if base.endswith("_eur") and base != "_eur":'''
new = '''    if base.endswith("_eurx") and base != "_eur":'''
tests = ["tests/test_reasons.py"]
note = "the name of a figure in euros loses its suffix"
```
```bash
.venv/bin/python tools/mutate.py --task p8-2
```
Esperado: `→ 8 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/labels.py src/valor/reasons.py src/valor/report.py tests/test_reasons.py tests/ tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): one registry of reasons in plain Spanish, with its closure test" -m "$TRAILERS"
```

---

### Task 3: Ningún código crudo en las notas al pie (C1) y una nota por frase (C2)

Las tablas empiezan a hablar el castellano del registro de la Task 2. Tras esta tarea, `figure()` y todo lo que imprime un motivo del motor (`Notes`, las líneas omitidas, el aviso de partición, el aviso de acciones, la tabla de Graham, la de reexpresiones, la línea del precio) lo pide al registro.

**Decisiones de la tarea.**
1. `Notes` guarda la **plantilla** de cada nota (con `{years}`) y los años de cada una; al imprimir sustituye `{years}` por `year_ranges(...)`. Dos notas que solo se diferencian en el año son una (C2); si se diferencian en cualquier otra cosa, siguen siendo dos. `Notes.items` pasa a ser una propiedad que devuelve las frases ya impresas; `Notes.ref(text, years=())` conserva su firma (más el argumento opcional) y `Notes.reason(code)` es el atajo que pide la frase al registro.
2. El sufijo « (EV <= 0)» desaparece (`EV_NOT_POSITIVE` se borra): la frase de celda de un VE no positivo ya dice «el VE ajustado es cero o negativo».
3. «tratada como 0: …» nombra las líneas con `name_es` (castellano), en el orden en que el motor las trata.
4. El aviso de `accounts_tables` para el recuento de acciones deja de ser la frase inglesa de `valor accounts --table`: la tabla del informe usa `SPLIT_WARNING_ES`. La constante inglesa `SPLIT_WARNING` se queda donde la usa `valor accounts`.
5. La tabla de Graham traduce la columna «Motivo» con `explain_graham` (tras reescribir el punto decimal de `per_x_pb=` como hoy).
6. La línea del precio deja de imprimir los códigos entre paréntesis (`(price_given_by_hand, price_checked)`): ya está dicho en castellano a su izquierda. `_price_line` la comparten el resumen **y** la tabla `market` (y `latest_market`, la de Graham): las pruebas de las tres se actualizan **aquí**, no en la Task 6 (allí ya no hay nada que decir del precio).
7. `GRAHAM_FAMILIES` (las cabezas de Graham) entran en `FAMILIES`, para que `unknowns` pueda explicar un criterio desconocido y para que el cierre las cubra.
8. Lo que el escáner no ve (un código escrito fuera de `missing(...)`/`NotMeaningful(...)`/`notes=`) lo caza la prueba de códigos crudos sobre las empresas congeladas de la Task 16; allí se añade la familia que falte.

**Files**
- Modify: `src/valor/report.py`, `src/valor/reasons.py` (familias de Graham), `tests/test_reasons.py`, `tests/test_pdfreport.py:26` (el ayudante `block`: `Notes.items` deja de ser una lista que se pueda ampliar) y las pruebas que fijaban un código crudo o el sufijo «(códigos)» del precio: `tests/test_report.py` (líneas 93-110, 185, 238, 303, 373-381, 460, 683, 755 y las otras que lista el párrafo «Las pruebas que se ponen en rojo a propósito» del Step 1), `tests/test_report_golden.py`, `tests/test_golden_peers.py` (con el pin de los diecinueve bloques), `tests/test_report_cli.py`, `tests/test_references.py`, `tests/test_unknowns.py` y `tests/test_analysis.py` (la nota de `filing_missing`)
- Create: `tests/test_report_reasons.py`
- Modify: `tools/mutations.toml`

**Interfaces**
- Consumes: `valor.reasons.cell_text`, `cell_sentence`, `name_es`, `explain_graham`, `year_ranges`.
- Produces: `Notes.ref(text: str | None, years: Iterable[int] = ()) -> int`, `Notes.reason(code: str | None) -> int`, `Notes.items` (propiedad), `report.SPLIT_WARNING_ES`.

- [ ] **Step 1: Pruebas que fallan**

Crear `tests/test_report_reasons.py`:

```python
from decimal import Decimal

from test_report import cell

from valor.labels import labels_es
from valor.reasons import RAW_CODE
from valor.report import Notes, accounts_tables, figure, graham_table

D = Decimal


def test_a_missing_figure_says_why_in_spanish_not_with_the_code():
    notes = Notes()
    text = figure(cell(None, reason="missing_input:dep_ppe@2024(note_only)"), "millions", notes)
    assert text == "— [1]"
    assert notes.items == ["falta «Depreciación del inmovilizado material» de 2024: el informe solo la "
                           "da en las notas, sin cifra etiquetada"]


def test_notes_that_differ_only_in_the_year_are_one_note_with_the_years_as_ranges():
    notes = Notes()
    cells = [cell(None, reason=f"missing_input:dep_ppe@{y}(note_only)") for y in (2024, 2025, 2026, 2023)]
    refs = [figure(c, "millions", notes) for c in cells]
    assert refs == ["— [1]"] * 4
    assert notes.items == ["falta «Depreciación del inmovilizado material» de 2023-2026: el informe solo "
                           "la da en las notas, sin cifra etiquetada"]
    other = Notes()
    for y in (2024, 2026):
        figure(cell(None, reason=f"missing_input:dep_ppe@{y}(note_only)"), "millions", other)
    assert "de 2024, 2026:" in other.items[0]  # a gap between the years is never hidden


def test_notes_that_differ_in_more_than_the_year_stay_apart():
    notes = Notes()
    figure(cell(None, reason="missing_input:dep_ppe@2024(note_only)"), "millions", notes)
    figure(cell(None, reason="missing_input:sbc@2024(note_only)"), "millions", notes)
    figure(cell(None, reason="not_tagged"), "millions", notes)
    assert len(notes.items) == 3 and notes.items[2] == "el informe no trae esta línea"


def test_an_enterprise_value_at_or_below_zero_reads_without_the_old_suffix():
    notes = Notes()
    figure(cell(None, reason="denominator<=0:adjusted_ev"), "pct", notes)
    assert notes.items == ["no significativa: el VE ajustado es cero o negativo"]


def test_an_assumed_zero_names_its_lines_in_spanish():
    notes = Notes()
    value = cell("3") | {"notes": ["assumed_zero:liquid_investments@2026",
                                   "assumed_zero:marketable_current@2026"]}
    assert figure(value, "millions", notes).endswith("[1]")
    labels = labels_es()
    assert notes.items == [f"tratada como 0: {labels['liquid_investments']}, {labels['marketable_current']}"]


def test_the_split_warning_of_the_accounts_is_spanish():
    accounts = {"currency": "USD", "fiscal_years": [2023], "share_count_check": "jump",
                "lines": [{"line_item": "revenue", "label": "Revenue", "statement": "is",
                           "unit": "currency", "values": {"2023": cell("1000")}}]}
    text = accounts_tables(accounts)["accounts_is"]
    assert ("- Cifras por acción: salto en el recuento de acciones: puede haber una partición "
            "después del último informe anual") in text
    assert "Per-share lines" not in text


def test_the_omitted_lines_say_the_reason_in_spanish():
    accounts = {"currency": "USD", "fiscal_years": [2023], "share_count_check": "ok",
                "lines": [{"line_item": "revenue", "label": "Revenue", "statement": "is",
                           "unit": "currency", "values": {"2023": cell("1000")}},
                          {"line_item": "rnd", "label": "I+D", "statement": "is", "unit": "currency",
                           "values": {"2023": cell(None, reason="ambiguous_concept:rnd")}}]}
    text = accounts_tables(accounts)["accounts_is"]
    assert "Sin dato en ningún año: I+D (el concepto del informe puede ser esta línea" in text
    assert not RAW_CODE.search(text.replace("accounts_is", ""))


def graham_result(why):
    return {"currency": "USD", "passed": 0, "of": 1, "covered": 0, "failed": 0, "unknown": 1,
            "criteria": [{"id": "dividends", "label": "Dividendos", "verdict": "unknown", "why": why,
                          "years": [2022, 2023], "figures": {}}]}


def test_the_graham_reason_is_read_part_by_part():
    text = graham_table(graham_result("insufficient_history:7_of_10_years,fails_in:[2019, 2020]"))
    assert "hay 7 de los 10 años que se piden; no cumple en 2019-2020" in text
    assert "insufficient_history" not in text and "fails_in" not in text


def test_the_graham_product_keeps_its_spanish_decimal_comma():
    text = graham_table(graham_result("per_x_pb=17.3"))
    assert "PER por precio / valor contable: 17,3" in text
```

En `tests/test_reasons.py` añadir:

```python
GRAHAM_HEADS = ("fails:", "cannot_check:", "fails_in:", "no_figure_in:", "no_figure:",
                "start_eps_not_positive", "per_x_pb=", "dividends_not_tagged:")


def test_every_head_of_graham_has_a_family_and_is_in_the_source():
    source = (SRC / "metrics" / "graham.py").read_text(encoding="utf-8")
    for head in GRAHAM_HEADS:
        assert explain(head) is not None, head
        assert head.rstrip(":=") in source, head  # the list is honest: graham.py still writes it
```

Y **actualizar** las pruebas que fijaban un código crudo, con el texto nuevo (cada una se nombra en el informe):
- `tests/test_report.py:99` y `:110`: `- [1] la historia guardada es más corta de lo que hace falta` (el código `insufficient_history:eps_cagr10` no trae año).
- `:185`: `- [1] el informe no trae esta línea`.
- `:238`: `- [1] no se guardó la cifra original`, `- [2] no se guardó el documento de la cifra original`, `- [3] no se guardó el informe donde se reexpresó` (la prueba lee tres notas seguidas).
- `:303`: `- [1] hacen falta al menos 3 cifras`.
- `:373-381`: la prueba parametrizada del «EV <= 0» pasa a comprobar que la nota es la frase en castellano y que no lleva sufijo.
- `:460`: `- [1] sin cotización guardada: `valor quote` la guarda`.
- `:683`: `- [1] no se sabe en qué base estaba la cifra original`.
- `:755`: `- [1] la historia guardada es más corta de lo que hace falta`.

**Las pruebas que se ponen en rojo a propósito**, además de las de arriba (medidas aplicando las Tasks 1 a 3 sobre `main` `1cfcf43`, con las tres puertas de golden: **65** en rojo según el planificador, **62** según la segunda revisión; los números de línea de abajo son los de `main` antes de las Tasks 1 y 2, así que cada prueba se busca por su nombre; el implementador rehace la lista con `… pytest -q 2>&1 | grep FAILED` y la coteja con esta). **Regla:** una prueba que fijaba un código crudo, el sufijo «(códigos)» de la línea del precio o el «(EV <= 0)» se actualiza **al texto exacto nuevo** (el que imprime la tabla); nunca se afloja (ni `in` donde había `==`, ni una expresión regular donde había un texto): una prueba aflojada esconde una regresión. Líneas de `def`:
- `tests/test_report.py` (39): 83, 103, 173, 233, 291, 350, 373 (las seis variantes del «EV <= 0»: la nota es la frase nueva, sin sufijo), 439, 457, 467, 535, 553, 562, 577, 584, 599, 639, 677, 772, 776, 841, 937, 974, 995, 1014, 1066, 1075, 1151, 1207, 1234, 1246, 1256, 1275, 1308, 1553, 1579, 1588, 1601, 1674. Entre ellas, las del precio: `test_each_price_note_has_its_own_sentence` (cuatro variantes), `test_the_market_table_is_exactly_this_with_every_label_kind_window_and_balance_date`, `test_the_market_table_says_when_the_price_precedes_the_balance_sheet_and_the_filing_is_pending`, `test_the_summary_carries_the_price_line_and_the_balance_date_of_its_ev_yields`, `test_the_summary_price_line_says_when_the_price_precedes_the_balance_sheet`, `test_the_summary_notes_come_in_this_order_price_balance_asc_606`, `test_a_hand_price_is_said_under_the_graham_table_when_per_or_price_book_use_it`, `test_the_hand_price_line_names_the_source_the_person_said_they_read`, `test_a_price_older_than_the_interim_balance_is_said_under_the_ltm_ratios`; y las de Graham (`test_the_graham_table_lists_the_verdicts_the_figures_and_the_years`, `test_the_graham_figures_take_the_currency_of_the_data_and_the_kind_of_each_figure`, `test_the_graham_product_of_per_and_price_book_is_in_spanish_format_never_a_raw_decimal` y `test_the_graham_text_cannot_close_an_anchor_or_break_a_row`).
- `tests/test_report_golden.py` (6): 124, 138 (las dos variantes AAPL/KO), 151, 165, 183, 255 (el motivo de Graham, `insufficient_history:9_of_10_years`, la línea del precio, `missing_input:marketable_current@2025(…)`, `denominator<=0:cfo_prior`).
- `tests/test_golden_peers.py` (3): 318, 339, 376. La de 318 fija `TABLE_NAMES` (línea 54), los nombres de los bloques según dónde corta la página cada tabla: con frases más cortas y notas agrupadas la tabla de crecimiento deja de partirse (`metrics_growth_1` y `_2` pasan a `metrics_growth`) y `compare_2` desaparece. **Se actualiza `TABLE_NAMES` a lo que imprime el motor** y se comprueba a mano que solo se movió la numeración `_N` de un trozo (que un nombre base aparezca o desaparezca es una regresión). Las Tasks 4, 6 y 10 lo mueven otra vez: cada una repite esa comprobación.
- `tests/test_report_cli.py` (2): 99, 150. `tests/test_references.py` (1): 58 (`test_what_the_engine_says_about_a_figure_is_beside_it_not_inside_the_sentence`). `tests/test_analysis.py` (1): 607 (`test_a_missing_report_is_named_in_the_windows_the_counts_and_the_footnotes`: la nota ya no dice `filing_missing:total_equity@2018` sino exactamente `falta el informe de 2018 en mitad de la serie`, la rama `_FILING_MISSING` de `cell_text`).
- `tests/test_pdfreport.py:26`, el ayudante `block`, **no se afloja ni se reajusta con números de página**: `Notes.items` es ahora una propiedad (una lista nueva en cada lectura) y `footnotes.items.extend(...)` ya no añade nada, sin error: las tres pruebas de presupuesto de página (`test_the_page_holds_the_forty_three_lines_the_budget_was_measured_with` y las dos `[34-3]`, `[27-10]`) dan 37 líneas en vez de 43. La línea se cambia a
  ```python
      for i in range(notes):
          footnotes.ref(f"nota {i}: tratada como 0: concepto_a, concepto_b")
  ```

- [ ] **Step 2: Correrlas y ver que fallan**

```bash
.venv/bin/python -m pytest -q tests/test_report_reasons.py tests/test_reasons.py 2>&1 | tail -15
```
Esperado: fallan por las frases (las notas siguen siendo códigos), y la de Graham por `explain("fails:")` ausente.

- [ ] **Step 3: Implementar**

**3a. `src/valor/reasons.py`**: añadir al final de `FAMILIES`, antes del cierre de la tupla (las del restatements ya están):

```python
    # ---- the criteria of Graham (``metrics/graham.py``: the ``why`` of a criterion)
    _gap("fails:", "el criterio no se cumple"),
    _gap("cannot_check:", "no se puede comprobar una parte del criterio"),
    _gap("fails_in:", "el criterio falla en algún año"),
    _gap("no_figure_in:", "falta la cifra en algún año del criterio"),
    _gap("dividends_not_tagged:", "la empresa no etiqueta los dividendos"),
    _gap("no_figure:", "falta una cifra del criterio"),
    _gap("start_eps_not_positive", "el BPA medio inicial no es positivo"),
    _gap("per_x_pb=", "el producto del PER por el precio / valor contable"),
```

**3b. `src/valor/report.py`.**
- Imports: `from valor import reasons` y `from valor.reasons import GAP_TEXT, JUDGEMENT_TEXT, PDF_CHECK_TEXT, name_es, year_ranges  # noqa: F401  (re-exported)` (el reexport de la Task 2 se amplía; `ruff --fix` ordena el bloque).
- Borrar `EV_NOT_POSITIVE` (línea 57) y su uso.
- `Notes` pasa a ser:

```python
class Notes:
    """The numbered footnotes of one table: one per distinct sentence, in order of appearance. A
    sentence with ``{years}`` gathers the years of every note that differs from it only in them."""

    def __init__(self) -> None:
        self._order: list[str] = []
        self._years: dict[str, set[int]] = {}

    @property
    def items(self) -> list[str]:
        return [text.replace("{years}", year_ranges(sorted(self._years[text]))) if "{years}" in text
                else text for text in self._order]

    def ref(self, text: str | None, years: Iterable[int] = ()) -> int:
        template = clean(text or "no_reason")
        if template not in self._years:
            self._order.append(template)
            self._years[template] = set()
        self._years[template].update(years)
        return self._order.index(template) + 1

    def reason(self, code: str | None) -> int:
        """The footnote of a code of the engine, in the words of ``valor.reasons``."""
        template, years = reasons.cell_text(code or "not_computed")
        return self.ref(template, years)
```
- `figure()`: la rama sin valor y la de ceros:

```python
    if cell is None or cell.get("value") is None:
        return f"{NO_VALUE} [{notes.reason(cell.get('reason') if cell else 'not_computed')}]"
```
```python
        text += f" [{notes.ref('tratada como 0: ' + ', '.join(name_es(z) for z in zeros))}]"
```
- `_omitted_name`: `found = dict.fromkeys(reasons.cell_sentence(c["reason"]) for c in cells if c and c.get("reason") and c["reason"] not in PLAIN_ABSENCE)` y `return f"{item} ({'; '.join(found)})" if found else item` (la variable local ya no se llama `reasons`).
- Nueva constante junto a `SPLIT_WARNING`: `SPLIT_WARNING_ES = "Cifras por acción: {why}"`; en `accounts_tables`: `extra.append(SPLIT_WARNING_ES.format(why=reasons.cell_sentence(f"share_count_check:{check}")))`.
- En `metrics_tables`: `extra.append(SHARES_WARNING.format(guard=reasons.cell_sentence(guard)))` (el `guard` ya llega como `share_count_check:<estado>`).
- `restatements_tables` (`_restated_row`): sustituir `notes.ref('original_basis_unknown')` y las otras tres por `notes.reason('original_basis_unknown')`, etc.
- `graham_table`: `why` pasa a `reasons.explain_graham(PER_X_PB.sub(...))`:

```python
        why = PER_X_PB.sub(lambda m: "per_x_pb=" + spanish(Decimal(m.group(1)), 1),
                           criterion["why"] or "")  # the product, in Spanish format
        rows.append([clean(criterion["label"]), _verdict_text(criterion),
                     "; ".join(shown) or NO_VALUE, clean(reasons.explain_graham(why)) or NO_VALUE,
                     _years_text(criterion["years"])])
```
- `_price_line`: la línea queda

```python
    out = [f"Precio: {'; '.join(parts)}"] if parts else []
```
(sin el paréntesis de códigos; `codes` sigue usándose para escoger `parts`).
- `unknowns_tables`: el criterio de Graham desconocido usa ya `_explained(why, GAP_TEXT)` (que ahora conoce las cabezas de Graham); sin cambio de código.

- [ ] **Step 4: Pasan, y la suite entera con `ruff`**

```bash
.venv/bin/python -m pytest -q tests/test_report_reasons.py tests/test_reasons.py tests/test_report.py tests/test_report_golden.py tests/test_golden_peers.py tests/test_references.py tests/test_unknowns.py tests/test_report_cli.py tests/test_analysis.py tests/test_pdfreport.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```
Una prueba de las doradas que fije una nota cruda se actualiza al texto nuevo, por la regla de arriba; se nombra en el informe. Si `check-note` o `check-pdf` rechazan una nota por un número que ahora aparece en la frase (un año), no se relaja el control: el año ya está en la tabla y `pdfcheck` lo cuenta como cifra de la tabla.

- [ ] **Step 5: Mutaciones (`p8-3`)**

```toml
[[mutation]]
task = "p8-3"
file = "src/valor/report.py"
old = '''        self._years[template].update(years)'''
new = '''        self._years[template].update(())'''
tests = ["tests/test_report_reasons.py"]
note = "notes that differ in the year forget the years"

[[mutation]]
task = "p8-3"
file = "src/valor/report.py"
old = '''        return f"{NO_VALUE} [{notes.reason(cell.get('reason') if cell else 'not_computed')}]"'''
new = '''        return f"{NO_VALUE} [{notes.ref(cell.get('reason') if cell else 'not_computed')}]"'''
tests = ["tests/test_report_reasons.py"]
note = "a missing figure footnotes the raw code again"

[[mutation]]
task = "p8-3"
file = "src/valor/report.py"
old = '''        text += f" [{notes.ref('tratada como 0: ' + ', '.join(name_es(z) for z in zeros))}]"'''
new = '''        text += f" [{notes.ref('tratada como 0: ' + ', '.join(zeros))}]"'''
tests = ["tests/test_report_reasons.py"]
note = "the assumed zero names the lines by their ids"

[[mutation]]
task = "p8-3"
file = "src/valor/report.py"
old = '''extra.append(SPLIT_WARNING_ES.format(why=reasons.cell_sentence(f"share_count_check:{check}")))'''
new = '''extra.append(SPLIT_WARNING.format(check=clean(check)))'''
tests = ["tests/test_report_reasons.py"]
note = "the split warning goes back to English"

[[mutation]]
task = "p8-3"
file = "src/valor/report.py"
old = '''clean(reasons.explain_graham(why)) or NO_VALUE,'''
new = '''clean(why) or NO_VALUE,'''
tests = ["tests/test_report_reasons.py"]
note = "the Graham reason is printed raw"

[[mutation]]
task = "p8-3"
file = "src/valor/report.py"
old = '''    out = [f"Precio: {'; '.join(parts)}"] if parts else []'''
new = '''    out = [f"Precio: {'; '.join(parts)} ({', '.join(codes)})"] if parts else []'''
tests = ["tests/test_report.py"]
note = "the price line prints its codes again"
```
```bash
.venv/bin/python tools/mutate.py --task p8-3
```
Esperado: `→ 6 KILLED`. (La última necesita que alguna prueba de `test_report.py` fije la línea del precio exacta: si ninguna lo hace, el implementador añade una aquí en `tests/test_report_reasons.py` con `_price_line` sobre un `analysis` con `price_given_by_hand`.)

- [ ] **Step 6: Commit**

```bash
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): footnotes in plain Spanish, one note per sentence" -m "$TRAILERS"
```

---

### Task 4: Las filas vacías por historia corta se quitan (C3)

Una fila de las tablas `metrics_*` cuyas celdas están **todas** vacías porque la historia guardada es más corta que la que la cifra pide sale de la tabla, y una sola línea de cierre dice cuáles y cuántos ejercicios hay. Una fila vacía por cualquier otro motivo se queda. No se pierde nada: las filas quitadas siguen en `unknowns` con su motivo (que lee de `analysis`, no de la tabla).

**Decisiones de la tarea.**
1. «Vacía por historia corta» = toda celda de la fila tiene `value is None` y su `reason` empieza por `insufficient_history` (que es lo que `calc._null_from` deja cuando un año anterior al primer informe falta, y lo que ponen las ventanas y los CAGR). Una celda que falta del diccionario (`None`) **no** cuenta: no se sabe por qué, así que la fila se queda.
2. Si todas las filas de una tabla serían quitadas, no se quita ninguna (una tabla sin filas no se imprime): decisión 7 del plan.
3. La línea de cierre: `Sin datos por historia corta ({n} ejercicios): {filas}` (con «1 ejercicio» en singular). `n` es `analysis["history"]["years_with_data"]` (los ejercicios guardados) y, si la clave no está, el número de años mostrados. Las filas van por su etiqueta, separadas por «, », en el orden de la tabla.
4. Lo mismo para la tabla de estabilidad (`metrics_stability`): una fila cuyas tres celdas están vacías por historia corta sale y entra en la línea.
5. La tabla `summary_figures` no pasa por aquí (la Task 5 la reescribe: nunca pierde una fila).

**Files**
- Modify: `src/valor/report.py` (`metrics_tables`, `stability_table`), `tests/test_report.py` (la prueba de la tabla de estabilidad, `test_the_stability_table_says_the_deviation_is_the_sample_one`, línea 277 en `main`), y `TABLE_NAMES` de `tests/test_golden_peers.py:54` si el corte de la página de alguna tabla vuelve a moverse (se comprueba como en la Task 3: solo puede cambiar la numeración `_N` de un trozo)
- Create: `tests/test_short_history.py`
- Modify: `tools/mutations.toml`

**Interfaces**
- Produces: `report.SHORT_HISTORY_LINE: str`, `report.short_history(cells: Iterable[dict | None]) -> bool`, `report.history_years_text(analysis: dict) -> str`.

- [ ] **Step 1: Pruebas que fallan**

Crear `tests/test_short_history.py`:

```python
from test_report import analysis_stub, cell, metrics_stub, stability_stub

from valor.report import (
    SHORT_HISTORY_LINE,
    history_years_text,
    metrics_tables,
    short_history,
    stability_table,
)

SHORT = "insufficient_history:needs_3_meaningful_years"


def with_short_row(group, key, **extra):
    stub = metrics_stub()
    stub["fiscal_years"] = [2023, 2024]
    for k, series in stub["series"][group].items():
        stub["series"][group][k] = {"2023": series.get("2023"),
                                    "2024": series.get("2024") or series.get("2023")}
    stub["series"][group][key] = {"2023": cell(None, reason=SHORT), "2024": cell(None, reason=SHORT)}
    stub["history"] = {"first_year": 2021, "years_with_data": 4}
    return {**stub, **extra}


def test_a_row_empty_for_short_history_leaves_the_table_and_the_closing_line_says_so():
    stub = with_short_row("growth", "revenue_cagr10")
    text = metrics_tables(stub)["metrics_growth"]
    assert "Ventas, CAGR 10 años" not in text.split("\n\n", 1)[1].split("\n- ")[0]
    assert "- Sin datos por historia corta (4 ejercicios): Ventas, CAGR 10 años" in text


def test_the_closing_line_names_every_dropped_row_in_table_order():
    stub = with_short_row("growth", "revenue_cagr10")
    stub["series"]["growth"]["eps_diluted_cagr10"] = {"2023": cell(None, reason=SHORT),
                                                      "2024": cell(None, reason=SHORT)}
    text = metrics_tables(stub)["metrics_growth"]
    assert ("- Sin datos por historia corta (4 ejercicios): Ventas, CAGR 10 años, "
            "BPA, CAGR 10 años") in text


def test_a_row_empty_for_another_reason_stays():
    stub = with_short_row("growth", "revenue_cagr10")
    stub["series"]["growth"]["revenue_cagr5"] = {"2023": cell(None, reason="cagr_end_not_positive"),
                                                 "2024": cell(None, reason="cagr_end_not_positive")}
    text = metrics_tables(stub)["metrics_growth"]
    assert "| Ventas, CAGR 5 años | — [1] | — [1] |" in text
    assert "Sin datos por historia corta (4 ejercicios): Ventas, CAGR 10 años" in text
    assert "CAGR 5 años" not in text.split("Sin datos por historia corta")[1]


def test_a_row_with_one_value_stays_even_if_the_rest_is_short_history():
    stub = with_short_row("growth", "revenue_cagr10")
    stub["series"]["growth"]["revenue_cagr10"]["2024"] = cell("0.05")
    text = metrics_tables(stub)["metrics_growth"]
    assert "| Ventas, CAGR 10 años | — [1] | 5,0 % ✓ |" in text
    assert "Sin datos por historia corta" not in text


def test_a_cell_that_is_not_there_is_no_proof_of_short_history():
    assert short_history([cell(None, reason=SHORT), None]) is False
    assert short_history([]) is False
    assert short_history([cell(None, reason=SHORT), cell(None, reason=SHORT)]) is True
    assert short_history([cell(None, reason="not_tagged")]) is False


def test_a_table_whose_every_row_is_short_history_keeps_its_rows():
    stub = with_short_row("growth", "revenue_cagr10")
    for key in stub["series"]["growth"]:
        stub["series"]["growth"][key] = {"2023": cell(None, reason=SHORT), "2024": cell(None, reason=SHORT)}
    text = metrics_tables(stub)["metrics_growth"]
    assert "| Ventas, CAGR 10 años |" in text and "Sin datos por historia corta" not in text


def test_the_history_is_said_in_exercises_with_its_singular():
    assert history_years_text({"history": {"years_with_data": 1}, "fiscal_years": [2023]}) == "1 ejercicio"
    assert history_years_text({"history": {"years_with_data": 4}, "fiscal_years": [2023]}) == "4 ejercicios"
    assert history_years_text({"fiscal_years": [2022, 2023]}) == "2 ejercicios"
    assert SHORT_HISTORY_LINE == "Sin datos por historia corta ({years}): {rows}"


def test_the_stability_row_with_three_short_cells_leaves_and_is_named():
    analysis = {**analysis_stub(), "stability": stability_stub(),
                "history": {"first_year": 2020, "years_with_data": 4}}
    text = stability_table(analysis)
    assert "| ROIC |" not in text
    assert "- Sin datos por historia corta (4 ejercicios): ROIC" in text
    assert "| Crecimiento de ventas | 5,2 % ✓ |" in text
```

En `tests/test_report.py`, `test_the_stability_table_says_the_deviation_is_the_sample_one` (línea ~277) deja de esperar la fila `| ROIC | — [1] | — [1] | — [1] |` y la nota `- [1] ...`; espera, tras la tabla, la línea `- Sin datos por historia corta (1 ejercicio): ROIC` y luego la de la desviación muestral. (`analysis_stub` no tiene `history`: es el caso del «1 ejercicio».)

- [ ] **Step 2: Correrlas y ver que fallan**

```bash
.venv/bin/python -m pytest -q tests/test_short_history.py 2>&1 | tail -8
```
Esperado: `ImportError` de `SHORT_HISTORY_LINE`.

- [ ] **Step 3: Implementar**

En `src/valor/report.py`: importar `INSUFFICIENT_HISTORY` de `valor.model` (junto a `Status`), y añadir antes de `metrics_tables`:

```python
SHORT_HISTORY_LINE = "Sin datos por historia corta ({years}): {rows}"


def short_history(cells: Iterable[dict[str, Any] | None]) -> bool:
    """Every cell of a row is empty because the stored history is shorter than the figure asks for.
    A cell that is not there says nothing about why, so it never counts."""
    found = list(cells)
    return bool(found) and all(
        c is not None and c.get("value") is None
        and str(c.get("reason") or "").startswith(INSUFFICIENT_HISTORY) for c in found)


def history_years_text(analysis: dict[str, Any]) -> str:
    n = (analysis.get("history") or {}).get("years_with_data") or len(analysis["fiscal_years"])
    return f"{n} ejercicio" if n == 1 else f"{n} ejercicios"


Entry = tuple[str, list[dict[str, Any] | None], str]  # the label of a row, its cells, its kind


def _without_short_rows(entries: list[Entry], analysis: dict[str, Any]) -> tuple[list[Entry], list[str]]:
    """The rows of a metrics table without the ones that are empty for short history, and the closing
    line that names them. A table whose every row would go keeps them all."""
    kept = [e for e in entries if not short_history(e[1])]
    if not kept or len(kept) == len(entries):
        return entries, []
    dropped = [label for label, cells, _ in entries if short_history(cells)]
    return kept, [SHORT_HISTORY_LINE.format(years=history_years_text(analysis), rows=", ".join(dropped))]
```

`metrics_tables`: sustituir la construcción de `rows` por

```python
        entries = [(label, [analysis["series"][group][key].get(y) for y in years], kind)
                   for key, label, kind in rows_def]
        entries, closing = _without_short_rows(entries, analysis)
        rows = [_line_row(label, cells, kind) for label, cells, kind in entries]
```
y la línea de cierre se añade a `extra` justo antes del bloque `if name in REVENUE_TABLES:` con `extra += closing`.

`stability_table`:

```python
def stability_table(analysis: dict[str, Any]) -> str:
    notes, rows, cells = Notes(), [], []
    entries = [(label, [analysis["stability"][key][part] for part in ("stdev", "min", "max")], "pct")
               for key, label in STABILITY_ROWS]
    entries, closing = _without_short_rows(entries, analysis)
    for label, parts, _ in entries:
        cells += parts
        rows.append([label, *(figure(c, "pct", notes) for c in parts)])
    years = set().union(*(cell_years(c) for c in cells))
    return table("metrics_stability", "Estabilidad (sobre los años que se muestran)",
                 ["Métrica", "Desviación típica", "Mínimo", "Máximo"], rows, notes,
                 [*closing, STDEV_NOTE, *basis_extra(years, analysis)])
```
(La línea de cierre va antes de la nota de la desviación muestral, como fija la prueba.)

- [ ] **Step 4: Pasan, y la suite entera con `ruff`**

```bash
.venv/bin/python -m pytest -q tests/test_short_history.py tests/test_report.py tests/test_golden_tables.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```
Una prueba dorada que contase una fila de una empresa de historia corta (Pluxee) se actualiza a la tabla sin ella.

- [ ] **Step 5: Mutaciones (`p8-4`)**

```toml
[[mutation]]
task = "p8-4"
file = "src/valor/report.py"
old = '''        c is not None and c.get("value") is None
        and str(c.get("reason") or "").startswith(INSUFFICIENT_HISTORY) for c in found)'''
new = '''        (c is None or c.get("value") is None)
        and str(c.get("reason") or "").startswith(INSUFFICIENT_HISTORY) for c in found)'''
tests = ["tests/test_short_history.py"]
note = "a cell that is not there counts as short history"

[[mutation]]
task = "p8-4"
file = "src/valor/report.py"
old = '''    return bool(found) and all('''
new = '''    return all('''
tests = ["tests/test_short_history.py"]
note = "an empty row counts as short history"

[[mutation]]
task = "p8-4"
file = "src/valor/report.py"
old = '''    if not kept or len(kept) == len(entries):'''
new = '''    if len(kept) == len(entries):'''
tests = ["tests/test_short_history.py"]
note = "a table may lose every row"

[[mutation]]
task = "p8-4"
file = "src/valor/report.py"
old = '''.startswith(INSUFFICIENT_HISTORY) for c in found)'''
new = '''.startswith("missing_input") for c in found)'''
tests = ["tests/test_short_history.py"]
note = "any gap counts as short history, not only the history family"

[[mutation]]
task = "p8-4"
file = "src/valor/report.py"
old = '''    return f"{n} ejercicio" if n == 1 else f"{n} ejercicios"'''
new = '''    return f"{n} ejercicios"'''
tests = ["tests/test_short_history.py"]
note = "one exercise is said in the plural"

[[mutation]]
task = "p8-4"
file = "src/valor/report.py"
old = '''                 [*closing, STDEV_NOTE, *basis_extra(years, analysis)])'''
new = '''                 [STDEV_NOTE, *basis_extra(years, analysis)])'''
tests = ["tests/test_short_history.py"]
note = "the stability table drops its closing line"
```
```bash
.venv/bin/python tools/mutate.py --task p8-4
```
Esperado: `→ 6 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): rows empty for short history leave the metrics tables" -m "$TRAILERS"
```

---

### Task 5: La cascada de las cifras clave (`valor.keyfigures`) y la tabla `summary_figures` por encima

Parte A de la spec. Cada fila de la tabla es una **lista ordenada de medidas**: la preferida y sus respaldos. `keyfigures.key_rows(analysis)` elige qué se muestra y con qué notas; `report.summary_figures` solo pinta lo elegido. Las filas de la Parte B (las gemelas de caja propia, Task 10) se añaden a `key_rows`, no a `summary_figures`: es lo que evita que dos tareas reescriban el mismo bloque.

**Decisiones de la tarea.**
1. **Un respaldo entra solo si la preferida es `missing`** (regla 3 de la spec). Una preferida `not_meaningful` (una regla, no un hueco) da «—» con su motivo aunque haya respaldo con valor.
2. **Un respaldo se rechaza** si su marca lleva `C` (`split_mark(cell["mark"])`) o si es el ROIC de un solo año de una empresa con fondos de clientes. La fila queda en «—» y **su nota dice el motivo de la preferida y nombra los respaldos no usados y por qué**. Un respaldo sin valor se salta sin decir nada.
3. **Con un respaldo mostrado, la etiqueta nombra la medida mostrada** («ROCE (ejercicio 2026)», «Rentabilidad FCF simple sobre VE ajustado (5 años)», «Ventas, CAGR 5 años») y una nota dice qué medida preferida falta y por qué.
4. **Los cuatro textos fijos** de la spec son constantes de `keyfigures` fijadas por prueba (`SIMPLE_FCF_NOTE`, `SIMPLE_FCF_BEFORE_LEASES_NOTE`, `CFO_CLIENT_FUNDS_NOTE`, `INTEREST_PAID_NOTE`, `FEWER_YEARS_NOTE`; más el genérico `FALLBACK_NOTE` y los dos rechazos). Los marcadores son `{preferred}`, `{why}`, `{shown}` y `{n}`, que se sustituyen con `str.replace` (no `format`: el motivo puede traer `{years}`).
5. **`summary_figures` nunca pierde una fila**: siempre salen las 8 de hoy (las 11 con caja propia, Task 10).
6. **`window_label`, `years_text`, `WINDOW_NOMINAL`, `has_client_funds` y `_float_cells` se mueven** a `keyfigures` y `report` los reexporta (las pruebas los importan de `valor.report`). El módulo no importa `report`.
7. **En esta tarea `summary_figures` mantiene** sus líneas de cierre de hoy (precio, balance, base contable, fondos de clientes): C4 las recorta en la Task 6. Las notas de la tabla ya salen en castellano (Task 3).
8. La rentabilidad **simple** sobre un VE ajustado de una empresa con fondos de clientes lleva además `CFO_CLIENT_FUNDS_NOTE` (la caja de las operaciones incluye la variación de esos fondos).
9. **`tests/test_chart_closure.py`** fija qué módulos leen líneas del plan (`READERS`) y cuáles solo las nombran (`SUPPORTERS`); `keyfigures.py` escribe los literales `"revenue"` y `"eps_diluted"` (`growth("revenue", …)`) solo para elegir entre cifras de crecimiento que `analysis.py` ya calculó: no calcula nada desde una línea, así que entra en `SUPPORTERS` con su justificación (sin ella `test_the_role_of_each_line_matches_who_reads_it` da `keyfigures.py:170 names revenue`).
10. En el **conjunto dorado de Pluxee no hay marca C** (`detail.esef.carve_out == []` en `tests/golden/esef/PLUXEE`; la nota congelada, hecha con datos vivos, sí la tenía en 2023). Con el dorado, los CAGR de 3 años de Pluxee salen con valor (ventas 7,4 %, BPA 30,1 %): el rechazo por marca C se prueba aquí con celdas fabricadas, y la aceptación (Task 17) mide el efecto real sobre la copia de datos.

**Files**
- Create: `src/valor/keyfigures.py`, `tests/test_keyfigures.py`
- Modify: `src/valor/report.py` (`summary_figures`, y borrar lo movido), `tests/test_chart_closure.py` (`SUPPORTERS`: `"keyfigures.py"`, con su comentario), `tests/test_report.py` (`test_the_summary_table_is_exactly_this_markdown`, línea 83 en `main`), `tools/mutations.toml`

**Interfaces**
- Consumes: `valor.reasons.cell_text`, `year_ranges`; `valor.marks.split_mark`; `valor.model.Status`.
- Produces (en `valor.keyfigures`):
  - `@dataclass(frozen=True) class Measure: label: str; cell: dict | None; kind: str; note: str | None = None; extra: tuple[str, ...] = (); n: int | None = None; refuse_with_funds: bool = False`
  - `@dataclass(frozen=True) class Choice: label: str; kind: str; cell: dict | None; footnotes: tuple[tuple[str, tuple[int, ...]], ...] = ()` (cada nota es una plantilla con `{years}` y sus años)
  - `choose(measures: Sequence[Measure], *, client_funds: bool) -> Choice`
  - `key_rows(analysis: dict) -> list[Choice]`
  - `window_label(base: str, window: str, cell: dict | None) -> str`, `years_text(n: int) -> str`, `has_client_funds(analysis: dict) -> bool`, `has_value(cell: dict | None) -> bool`
  - las constantes de texto de la decisión 4.

- [ ] **Step 1: Pruebas que fallan**

Crear `tests/test_keyfigures.py`:

```python
from decimal import Decimal

from valor import keyfigures as kf
from valor.keyfigures import Measure, choose, key_rows

D = Decimal


def cell(value, mark="✓", reason=None, status=None):
    out = {"value": None if value is None else D(str(value)), "mark": mark if value is not None else "—",
           "status": status or ("official" if value is not None else "missing")}
    if reason:
        out["reason"] = reason
    return out


def gap(reason="insufficient_history:needs_3_meaningful_years"):
    return cell(None, reason=reason)


def analysis(**over):
    """A complete analysis for the eight rows: every figure has a value unless ``over`` says otherwise.
    ``over`` maps ``group.key`` (or ``avg.name`` / ``yield.key``) to a cell."""
    series = {"returns": {"roce": {"2023": cell("0.2")}, "roic": {"2023": cell("0.15")}},
              "solidity": {"net_debt_ebit": {"2023": cell("1.25")}, "interest_cover": {"2023": cell("12")},
                           "interest_cover_paid": {"2023": cell("8", "✓J")}},
              "growth": {f"{n}_cagr{k}": {"2023": cell("0.05")}
                         for n in ("revenue", "eps_diluted") for k in (3, 5, 10)}}
    avg = {"roce": {"last5": cell("0.18")}, "roic": {"last5": cell("0.12")}}
    yields = {"fcf_yield_adjusted_last5": cell("0.07", "Q"),
              "fcf_yield_conservative_last5": cell("0.06", "Q"),
              "fcf_simple_yield_adjusted_last5": cell("0.05", "QJ"),
              "fcf_simple_yield_conservative_last5": cell("0.04", "Q")}
    for path, value in over.items():
        if "/" in path:  # ``returns/roce``: a series of a group
            group, key = path.split("/")
            series[group][key] = {"2023": value}
            continue
        head, _, tail = path.partition(".")  # ``avg.roce``, ``yield.<key>``, ``growth.revenue_cagr10``
        if head == "avg":
            avg[tail]["last5"] = value
        elif head == "yield":
            yields[tail] = value
        else:
            series[head][tail] = {"2023": value}
    return {"fiscal_years": [2023], "latest_balance": {"fiscal_year": 2023}, "series": series,
            "averages": avg, "market": {"yields": yields}}


def labels(rows):
    return [(r.label, None if r.cell is None else str(r.cell["value"])) for r in rows]


def test_with_every_preferred_measure_the_eight_rows_are_today_s():
    rows = key_rows(analysis())
    assert [r.label for r in rows] == [
        "ROCE medio (5 años)", "ROIC medio (5 años)", "Rentabilidad FCF sobre VE ajustado (5 años)",
        "Rentabilidad FCF sobre VE conservador (5 años)", "Deuda financiera neta / EBIT",
        "Cobertura de intereses", "Ventas, CAGR 10 años", "BPA diluido, CAGR 10 años"]
    assert all(r.footnotes == () for r in rows)


def test_a_missing_preferred_measure_falls_back_and_the_label_names_the_measure_shown():
    rows = key_rows(analysis(**{"avg.roce": gap()}))
    assert rows[0].label == "ROCE (ejercicio 2023)" and str(rows[0].cell["value"]) == "0.2"
    (template, years), = rows[0].footnotes
    assert template == ("ROCE medio (5 años) no está disponible (hacen falta al menos 3 años con "
                        "significado): se muestra ROCE (ejercicio 2023)")


def test_a_not_meaningful_preferred_measure_never_falls_back():
    row = choose([Measure("ROIC medio", cell(None, reason="all_years_not_meaningful",
                                             status="not_meaningful"), "pct"),
                  Measure("ROIC (ejercicio 2023)", cell("0.15"), "pct", note=kf.FALLBACK_NOTE)],
                 client_funds=False)
    assert row.cell is None and row.label == "ROIC medio"
    assert row.footnotes == (("ningún año tiene significado para esta cifra", ()),)


def test_a_fallback_with_mark_c_is_refused_and_says_why():
    rows = key_rows(analysis(**{"growth.revenue_cagr10": gap("insufficient_history:revenue@2016"),
                                "growth.revenue_cagr5": gap("insufficient_history:revenue@2021"),
                                "growth.revenue_cagr3": cell("0.07", "✓C")}))
    assert rows[6].cell is None and rows[6].label == "Ventas, CAGR 10 años"
    (text, years), = rows[6].footnotes
    assert text.startswith("no hay cuentas de {years}: la historia guardada es más corta")
    assert "no se usa Ventas, CAGR 3 años porque su cifra es de un año de cuentas combinadas" in text
    assert years == (2016,)


def test_a_fallback_with_a_combined_mark_among_others_is_still_refused():
    for mark in ("✓C", "QCJ", "P½C"):
        row = choose([Measure("A", gap(), "pct"), Measure("B", cell("0.1", mark), "pct")], client_funds=False)
        assert row.cell is None, mark


def test_single_year_roic_of_a_company_with_client_funds_is_refused():
    base = {"avg.roic": gap()}
    with_funds = analysis(**base)
    with_funds["series"]["solidity"]["client_float"] = {"2023": cell("-2607000000")}
    row = key_rows(with_funds)[1]
    assert row.cell is None and row.label == "ROIC medio (5 años)"
    (text, _), = row.footnotes
    assert "no se usa ROIC (ejercicio 2023) porque la empresa guarda dinero de clientes" in text
    plain = key_rows(analysis(**base))[1]  # the same company without client funds
    assert plain.label == "ROIC (ejercicio 2023)" and plain.cell is not None


def test_the_yields_fall_back_to_the_simple_ones_and_say_what_the_simple_fcf_is():
    no_dep = gap("missing_input:dep_ppe@2024(note_only)")
    rows = key_rows(analysis(**{"yield.fcf_yield_adjusted_last5": no_dep,
                                "yield.fcf_yield_conservative_last5": no_dep}))
    assert rows[2].label == "Rentabilidad FCF simple sobre VE ajustado (5 años)"
    assert rows[3].label == "Rentabilidad FCF simple sobre VE conservador (5 años)"
    (adjusted, _), = rows[2].footnotes
    assert adjusted.startswith("FCF simple = caja de las operaciones − capex total − principal de "
                               "arrendamientos, sin estimar el capex de mantenimiento: se usa porque el FCF "
                               "del motor no está disponible (falta «Depreciación del inmovilizado material»")
    (conservative, _), = rows[3].footnotes
    assert conservative.startswith(
        "FCF simple antes de arrendamientos = caja de las operaciones − capex total, ")


def test_a_simple_yield_of_a_company_with_client_funds_carries_the_cash_flow_note():
    a = analysis(**{"yield.fcf_yield_adjusted_last5": gap("missing_input:dep_ppe@2024(note_only)")})
    a["series"]["solidity"]["client_float"] = {"2023": cell("-1")}
    texts = [t for t, _ in key_rows(a)[2].footnotes]
    assert kf.CFO_CLIENT_FUNDS_NOTE in texts
    assert kf.CFO_CLIENT_FUNDS_NOTE == (
        "La caja de las operaciones incluye la variación de los fondos de clientes")


def test_the_interest_cover_falls_back_to_the_paid_interest_with_its_note():
    no_expense = gap("missing_input:interest_expense_debt@2023(note_only)")
    rows = key_rows(analysis(**{"solidity/interest_cover": no_expense}))
    assert rows[5].label == "Cobertura de intereses (sobre intereses pagados)"
    (text, _), = rows[5].footnotes
    assert text.startswith("Cobertura sobre intereses pagados: los intereses pagados son caja del estado de "
                           "flujos de efectivo y pueden incluir intereses de arrendamientos y de otra deuda")


def test_the_growth_rows_walk_the_chain_ten_five_three_with_the_years_in_the_label():
    ten = gap("insufficient_history:revenue@2016")
    rows = key_rows(analysis(**{"growth.revenue_cagr10": ten}))
    assert rows[6].label == "Ventas, CAGR 5 años"
    rows = key_rows(analysis(**{"growth.revenue_cagr10": ten, "growth.revenue_cagr5": ten}))
    assert rows[6].label == "Ventas, CAGR 3 años"
    (text, _), = rows[6].footnotes
    assert text.startswith("Crecimiento anual compuesto sobre 3 años, no sobre 10: Ventas, CAGR 10 años "
                           "no está disponible (no hay cuentas de {years}")
    eps = key_rows(analysis(**{"growth.eps_diluted_cagr10": ten}))[7]
    assert eps.label == "BPA diluido, CAGR 5 años"


def test_net_debt_over_ebit_has_no_fallback_and_a_missing_one_keeps_its_row():
    rows = key_rows(analysis(**{"solidity/net_debt_ebit": gap("denominator<=0:ebit")}))
    assert rows[4].cell is None and rows[4].label == "Deuda financiera neta / EBIT"
    assert len(rows) == 8


def test_no_fallback_with_a_value_leaves_a_dash_with_the_reason_of_the_preferred():
    rows = key_rows(analysis(**{"avg.roce": gap(), "returns/roce": gap("not_tagged")}))
    assert rows[0].cell is None
    assert rows[0].footnotes == (("hacen falta al menos 3 años con significado", ()),)


def test_the_texts_the_reader_sees_are_fixed():
    assert kf.FALLBACK_NOTE == "{preferred} no está disponible ({why}): se muestra {shown}"
    assert kf.REFUSAL_COMBINED == ("su cifra es de un año de cuentas combinadas, anterior a la separación "
                                   "de la empresa (marca C)")
    assert kf.REFUSAL_CLIENT_FUNDS_ROIC == ("la empresa guarda dinero de clientes y el ROIC de un solo año "
                                            "da saltos con ese dinero: sin media no es una cifra fiable")
    assert kf.SIMPLE_FCF_NOTE.endswith("el FCF del motor no está disponible ({why})")
    assert kf.INTEREST_PAID_NOTE.endswith("no está disponible ({why})")
    assert kf.FEWER_YEARS_NOTE == ("Crecimiento anual compuesto sobre {n} años, no sobre 10: {preferred} "
                                   "no está disponible ({why})")


def test_a_why_with_braces_is_not_a_format_string():
    row = choose([Measure("A", cell(None, reason="not_tagged {x}"), "pct"),
                  Measure("B", cell("0.1"), "pct", note="{preferred}: {why} -> {shown}")], client_funds=False)
    assert row.footnotes[0][0].startswith("A: ")
```

En `tests/test_chart_closure.py`, `SUPPORTERS` gana `"keyfigures.py"`, con su justificación en el comentario que ya lo precede:

```python
# keyfigures.py (Plan 8, Task 5) picks among growth figures analysis.py already computed, by the id of
# the line they are about (``growth("revenue", …)``): it names lines and computes nothing from them.
SUPPORTERS = ("derive.py", "basis.py", "integrity.py", "normalise.py", "interim.py", "readings.py",
              "capexzero.py", "pdf/assemble.py", "pdf/labels.py", "sharecount.py", "keyfigures.py")
```

Y en `tests/test_report.py`, `test_the_summary_table_is_exactly_this_markdown` (línea 83 en `main`): las dos notas pasan a `- [1] la historia guardada es más corta de lo que hace falta` (ya hecho en la Task 3) y no cambia nada más (el stub no trae medidas de respaldo con valor); añadir una prueba hermana con un stub en el que `roce` falta y `series.returns.roce` tiene valor, que fija el texto de la fila y de la nota:

```python
def test_the_summary_shows_the_fallback_with_its_label_and_a_note():
    stub = analysis_stub()
    stub["averages"]["roce"]["last5"] = cell(None, reason="insufficient_history:needs_3_meaningful_years")
    stub["series"]["returns"] = {"roce": {"2023": cell("0.2")}}
    text = summary_figures(stub)
    assert "| ROCE (ejercicio 2023) | 20,0 % ✓ [1] |" in text
    assert ("- [1] ROCE medio (5 años) no está disponible (hacen falta al menos 3 años con significado): "
            "se muestra ROCE (ejercicio 2023)") in text
```

- [ ] **Step 2: Correrlas y ver que fallan**

```bash
.venv/bin/python -m pytest -q tests/test_keyfigures.py 2>&1 | tail -5
```
Esperado: `ImportError: cannot import name 'keyfigures'`.

- [ ] **Step 3: Implementar**

Crear `src/valor/keyfigures.py`:

```python
"""The key figures of the summary: for each row an ordered list of measures, the preferred one and
its fallbacks, and the rule that picks which is shown.

A fallback is used only when the preferred measure is ``missing`` (a gap), never when it is
``not_meaningful`` (a rule: no figure is the answer). A fallback is refused when its mark carries C
(a combined, carve-out year) or when it is the single-year ROIC of a company with client funds; the
row then shows «—» and its footnote says why the preferred is missing and which fallback was not
used. Pure: it reads the analysis dict and imports nothing of the report."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from valor import reasons
from valor.marks import split_mark
from valor.model import Status

FALLBACK_NOTE = "{preferred} no está disponible ({why}): se muestra {shown}"
REFUSAL_COMBINED = ("su cifra es de un año de cuentas combinadas, anterior a la separación de la empresa "
                    "(marca C)")
REFUSAL_CLIENT_FUNDS_ROIC = ("la empresa guarda dinero de clientes y el ROIC de un solo año da saltos con "
                             "ese dinero: sin media no es una cifra fiable")
SIMPLE_FCF_NOTE = ("FCF simple = caja de las operaciones − capex total − principal de arrendamientos, sin "
                   "estimar el capex de mantenimiento: se usa porque el FCF del motor no está disponible "
                   "({why})")
SIMPLE_FCF_BEFORE_LEASES_NOTE = ("FCF simple antes de arrendamientos = caja de las operaciones − capex "
                                 "total, sin estimar el capex de mantenimiento: se usa porque el FCF del "
                                 "motor no está disponible ({why})")
CFO_CLIENT_FUNDS_NOTE = "La caja de las operaciones incluye la variación de los fondos de clientes"
INTEREST_PAID_BASE = ("Cobertura sobre intereses pagados: los intereses pagados son caja del estado de "
                      "flujos de efectivo y pueden incluir intereses de arrendamientos y de otra deuda que "
                      "la financiera")
INTEREST_PAID_NOTE = (INTEREST_PAID_BASE
                      + "; la cobertura sobre el gasto financiero no está disponible ({why})")
FEWER_YEARS_NOTE = ("Crecimiento anual compuesto sobre {n} años, no sobre 10: {preferred} no está "
                    "disponible ({why})")

WINDOW_NOMINAL = {"last5": "5 años", "full": "periodo completo", "judgement": "ventana por criterio"}


def years_text(n: int) -> str:
    return f"{n} año" if n == 1 else f"{n} años"


def window_label(base: str, window: str, cell: dict[str, Any] | None) -> str:
    """The label of a mean or a yield over a window, with the years it actually used: the last five
    of a four-year history are four. A figure that is not there (or has no trace of its years)
    shows the window by name."""
    used = ((cell or {}).get("detail") or {}).get("years_used") if (
        cell and cell.get("value") is not None) else None
    if used is None:
        return f"{base} ({WINDOW_NOMINAL[window]})"
    span = years_text(len(used)) if used else "sin años"  # a figure with a value and no years
    if window == "last5":
        return f"{base} ({span})"
    return f"{base} ({WINDOW_NOMINAL[window]}, {span})"


def _float_cells(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    cells = ((analysis.get("series") or {}).get("solidity") or {}).get("client_float") or {}
    return [c or {} for c in cells.values()]


def has_client_funds(analysis: dict[str, Any]) -> bool:
    """Whether the company has a client-funds asset line: the float variant has a figure in some year,
    or it lacks only the obligations (the calculation names the first missing line, the assets)."""
    return any(c.get("value") is not None
               or str(c.get("reason") or "").startswith("missing_input:client_funds_obligations")
               for c in _float_cells(analysis))


@dataclass(frozen=True)
class Measure:
    label: str                      # the row label when this is the measure shown
    cell: dict[str, Any] | None
    kind: str                       # how ``report.figure`` formats it
    note: str | None = None         # the footnote when it is a fallback that is shown (default FALLBACK_NOTE)
    extra: tuple[str, ...] = ()     # fixed footnotes that go with it when shown
    n: int | None = None            # the years of a CAGR, for FEWER_YEARS_NOTE
    refuse_with_funds: bool = False  # the single-year ROIC of a company with client funds


@dataclass(frozen=True)
class Choice:
    label: str
    kind: str
    cell: dict[str, Any] | None     # None: the row shows «—»
    footnotes: tuple[tuple[str, tuple[int, ...]], ...] = ()  # (template with {years}, years)


def has_value(cell: dict[str, Any] | None) -> bool:
    return cell is not None and cell.get("value") is not None


def _fill(template: str, **parts: str) -> str:
    for key, text in parts.items():
        template = template.replace("{" + key + "}", text)
    return template


def _refusal(measure: Measure, client_funds: bool) -> str | None:
    if "C" in split_mark(str((measure.cell or {}).get("mark") or "")):
        return REFUSAL_COMBINED
    if measure.refuse_with_funds and client_funds:
        return REFUSAL_CLIENT_FUNDS_ROIC
    return None


def choose(measures: Sequence[Measure], *, client_funds: bool) -> Choice:
    first, *fallbacks = measures
    if has_value(first.cell):
        return Choice(first.label, first.kind, first.cell)
    why, years = reasons.cell_text(str((first.cell or {}).get("reason") or "not_computed"))
    if (first.cell or {}).get("status") == Status.NOT_MEANINGFUL.value:  # a rule, not a gap
        return Choice(first.label, first.kind, None, ((why, years),))
    refused: list[str] = []
    for fallback in fallbacks:
        if not has_value(fallback.cell):
            continue
        if (refusal := _refusal(fallback, client_funds)) is not None:
            refused.append(f"no se usa {fallback.label} porque {refusal}")
            continue
        template = fallback.note or FALLBACK_NOTE
        notes = [(_fill(template, preferred=first.label, why=why, shown=fallback.label,
                        n=str(fallback.n or "")), years)]
        notes += [(text, ()) for text in fallback.extra]
        return Choice(fallback.label, fallback.kind, fallback.cell, tuple(notes))
    return Choice(first.label, first.kind, None, (("; ".join([why, *refused]), years),))


def key_rows(analysis: dict[str, Any]) -> list[Choice]:
    """The rows of the key-figures table, in order, each one chosen from its measures."""
    last = str(analysis["latest_balance"]["fiscal_year"])
    series, avg = analysis.get("series") or {}, analysis.get("averages") or {}
    yields = (analysis.get("market") or {}).get("yields") or {}
    funds = has_client_funds(analysis)

    def year(group: str, key: str) -> dict[str, Any] | None:
        return ((series.get(group) or {}).get(key) or {}).get(last)

    def mean(name: str, base: str) -> Measure:
        cell = (avg.get(name) or {}).get("last5")
        return Measure(window_label(base, "last5", cell), cell, "pct")

    def yield_(key: str, base: str, **more: Any) -> Measure:
        cell = yields.get(key)
        return Measure(window_label(base, "last5", cell), cell, "pct", **more)

    def growth(name: str, base: str) -> list[Measure]:
        return [Measure(f"{base}, CAGR {n} años", year("growth", f"{name}_cagr{n}"), "pct",
                        note=FEWER_YEARS_NOTE if n != 10 else None, n=n) for n in (10, 5, 3)]

    simple = (CFO_CLIENT_FUNDS_NOTE,) if funds else ()
    rows = [
        [mean("roce", "ROCE medio"),
         Measure(f"ROCE (ejercicio {last})", year("returns", "roce"), "pct")],
        [mean("roic", "ROIC medio"),
         Measure(f"ROIC (ejercicio {last})", year("returns", "roic"), "pct", refuse_with_funds=True)],
        [yield_("fcf_yield_adjusted_last5", "Rentabilidad FCF sobre VE ajustado"),
         yield_("fcf_simple_yield_adjusted_last5", "Rentabilidad FCF simple sobre VE ajustado",
                note=SIMPLE_FCF_NOTE, extra=simple)],
        [yield_("fcf_yield_conservative_last5", "Rentabilidad FCF sobre VE conservador"),
         yield_("fcf_simple_yield_conservative_last5", "Rentabilidad FCF simple sobre VE conservador",
                note=SIMPLE_FCF_BEFORE_LEASES_NOTE, extra=simple)],
        [Measure("Deuda financiera neta / EBIT", year("solidity", "net_debt_ebit"), "net_times")],
        [Measure("Cobertura de intereses", year("solidity", "interest_cover"), "times"),
         Measure("Cobertura de intereses (sobre intereses pagados)",
                 year("solidity", "interest_cover_paid"), "times", note=INTEREST_PAID_NOTE)],
        growth("revenue", "Ventas"),
        growth("eps_diluted", "BPA diluido"),
    ]
    return [choose(measures, client_funds=funds) for measures in rows]
```

`FEWER_YEARS_NOTE` lleva `{n}`, `{preferred}` y `{why}`; la preferida del CAGR es la de 10 años (`first`).

**`report.py`**: borrar `WINDOW_NOMINAL`, `years_text`, `window_label`, `_float_cells` y `has_client_funds` y añadir `from valor.keyfigures import (WINDOW_NOMINAL, _float_cells, has_client_funds, key_rows, window_label, years_text)  # noqa: F401  (re-exported)` (`ruff --fix` ordena el bloque; quita del `noqa` lo que `ruff` no marque, si algo). Sustituir `summary_figures` por:

```python
def summary_figures(analysis: dict[str, Any]) -> str:
    last = str(analysis["latest_balance"]["fiscal_year"])
    choices = key_rows(analysis)
    notes = Notes()
    rows = []
    for choice in choices:
        text = (figure(choice.cell, choice.kind, notes) if choice.cell is not None
                else NO_VALUE)
        text += "".join(f" [{notes.ref(template, years)}]" for template, years in choice.footnotes)
        rows.append([choice.label, text])
    years = set().union(*(cell_years(c.cell) for c in choices))
    ev_based = [(c.label, c.cell) for c in choices[2:4]]  # the two yields over an EV
    extra = [*(_price_line(analysis, [cell for _, cell in ev_based])
               if any((c or {}).get("value") is not None for _, c in ev_based) else []),
             *_balance_lines(ev_based), *basis_extra(years, analysis),
             *([CLIENT_FUNDS_NOTE] if has_client_funds(analysis) else [])]
    return table("summary_figures", f"Cifras clave (ejercicio {last})", ["Cifra", "Valor"], rows,
                 notes, extra)
```
Una fila con valor cuya `figure()` ya trae sus propias notas (`[1]`) y además sus `footnotes` de respaldo muestra los dos números seguidos (`20,0 % ✓ [1]` o `… [1] [2]`).

- [ ] **Step 4: Pasan, y la suite entera con `ruff`**

```bash
.venv/bin/python -m pytest -q tests/test_keyfigures.py tests/test_report.py tests/test_references.py tests/test_golden_tables.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```
Las pruebas de las empresas congeladas que fijaban la tabla de cifras clave (Apple, Micron…) se actualizan solo si una fila pasó a respaldo; no debería ocurrir con datos completos.

- [ ] **Step 5: Mutaciones (`p8-5`)**

```toml
[[mutation]]
task = "p8-5"
file = "src/valor/keyfigures.py"
old = '''    if (first.cell or {}).get("status") == Status.NOT_MEANINGFUL.value:  # a rule, not a gap'''
new = '''    if (first.cell or {}).get("status") == "never":  # a rule, not a gap'''
tests = ["tests/test_keyfigures.py"]
note = "a not-meaningful preferred measure falls back"

[[mutation]]
task = "p8-5"
file = "src/valor/keyfigures.py"
old = '''    if "C" in split_mark(str((measure.cell or {}).get("mark") or "")):'''
new = '''    if "C" == str((measure.cell or {}).get("mark") or ""):'''
tests = ["tests/test_keyfigures.py"]
note = "the C mark is only seen when it is alone"

[[mutation]]
task = "p8-5"
file = "src/valor/keyfigures.py"
old = '''    if measure.refuse_with_funds and client_funds:'''
new = '''    if measure.refuse_with_funds and not client_funds:'''
tests = ["tests/test_keyfigures.py"]
note = "the single-year ROIC rule is inverted"

[[mutation]]
task = "p8-5"
file = "src/valor/keyfigures.py"
old = '''    return Choice(first.label, first.kind, None, (("; ".join([why, *refused]), years),))'''
new = '''    return Choice(first.label, first.kind, None, ((why, years),))'''
tests = ["tests/test_keyfigures.py"]
note = "the dash note forgets the fallbacks it refused"

[[mutation]]
task = "p8-5"
file = "src/valor/keyfigures.py"
old = '''    simple = (CFO_CLIENT_FUNDS_NOTE,) if funds else ()'''
new = '''    simple = ()'''
tests = ["tests/test_keyfigures.py"]
note = "the simple yield forgets the client-funds cash-flow note"

[[mutation]]
task = "p8-5"
file = "src/valor/keyfigures.py"
old = '''                        note=FEWER_YEARS_NOTE if n != 10 else None, n=n) for n in (10, 5, 3)]'''
new = '''                        note=FEWER_YEARS_NOTE if n != 10 else None, n=n) for n in (10, 3, 5)]'''
tests = ["tests/test_keyfigures.py"]
note = "the CAGR chain tries three years before five"
```
```bash
.venv/bin/python tools/mutate.py --task p8-5
```
Esperado: `→ 6 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): key figures with a cascade of measures and plain footnotes" -m "$TRAILERS"
```

---

### Task 6: Las filas nuevas de las tablas de detalle y el resumen más corto (C4)

Las cifras de respaldo de la Task 5 tienen que estar también en las tablas de detalle, para que la nota del resumen no remita a algo que el lector no puede ver; y el resumen deja de cargar con la procedencia larga del precio.

**Decisiones de la tarea.**
1. `metrics_growth` gana siempre «Ventas, CAGR 3 años» y «BPA, CAGR 3 años» (antes de las de 5 años). `metrics_cash` gana siempre «FCF simple antes de arrendamientos» (tras «FCF simple»). Una fila vacía por historia corta la quita la Task 4, así que no estorba en una empresa joven.
2. **Filas condicionales** (`BACKUP_ROWS`): `metrics_solidity` muestra «Cobertura de intereses (sobre intereses pagados)» solo si la cobertura de hoy no tiene valor en algún año mostrado; `market` muestra cada rentabilidad FCF simple solo si **ella tiene valor y** su gemela de hoy no (una empresa sin cotización tiene las cuatro vacías: mostrar la simple diría «se usa» de una cifra que no existe). Es la regla de la spec: la tabla de detalle no se llena de dos medidas casi iguales. **Una sola regla, `drawn_simple(yields)`, decide cuáles** (vale igual para las rentabilidades de la caja propia de la Task 9, cuya gemela es la misma clave sin `simple_`), y la usan `market_table` (vía `simple_yields`), `note_yields` (y con ella `unknowns_tables` y `references.py`, Task 1) y la Task 10: lo que la nota puede citar es lo que una tabla imprime.
3. La fila condicional de `metrics_solidity` lleva `INTEREST_PAID_BASE` como nota de la tabla (sin la parte `{why}`: en la tabla de detalle cada celda vacía de la fila de hoy ya tiene su motivo). Las filas simples de `market` llevan `SIMPLE_FCF_NOTE` / `SIMPLE_FCF_BEFORE_LEASES_NOTE` con el motivo de su gemela, y `CFO_CLIENT_FUNDS_NOTE` si la empresa tiene fondos de clientes.
4. **C4.** `summary_figures` deja de llevar `_price_line` y `_balance_lines`. En su lugar, **una** línea corta: `Precio: {precio} {moneda}, cotización del {fecha}` y, si el precio se dio a mano o no se contrastó con otra fuente, `; precio dado a mano, sin contrastar` (solo las palabras que valgan: `precio dado a mano`, `sin contrastar`, unidas con «, »). Sin precio con valor no hay línea (las filas con «—» ya llevan su motivo). La procedencia larga y las líneas de balance siguen en `market` (que la Task 3 ya dejó sin los códigos del precio). **Decisión fuera de la spec:** la línea «Datos pendientes» (el último informe aún no está en los datos XBRL) se queda en el resumen: es un aviso sobre si las cifras son las últimas, no procedencia.
5. La spec dice que el anexo técnico (Task 12) lleva «la procedencia completa del precio». Aquí se lee así: esa procedencia es la de la tabla `market`, que sigue en la sección 4; el anexo no la duplica. Se anota como duda.
6. `market_table` cuenta las marcas de las rentabilidades simples **solo cuando las pinta** (la lista `cells` de la leyenda y de los años de la nota ASC 606): lo consigue sin código aparte porque lee `note_yields`, que desde esta tarea deja pasar una `fcf_simple_yield_*` solo si `simple_yields` la elige.

**Files**
- Modify: `src/valor/report.py` (`METRIC_GROUPS`, `metrics_tables`, `market_table`, `note_yields` (la de la Task 1), `summary_figures`, nuevas `drawn_simple`, `simple_yields` y `_short_price_line`), `tests/test_report.py` (`PINNED_METRICS` y los cinco tests del resumen de abajo), `tests/test_references.py` y `tests/test_unknowns.py` (una prueba nueva en cada una)
- Create: `tests/test_report_rows.py`
- Modify: `tools/mutations.toml`

**Interfaces**
- Consumes: `keyfigures.has_value`, `SIMPLE_FCF_NOTE`, `SIMPLE_FCF_BEFORE_LEASES_NOTE`, `CFO_CLIENT_FUNDS_NOTE`, `INTEREST_PAID_BASE`, `window_label`; `reasons.cell_text`; `Notes.ref(text, years)`.
- Produces: `report.BACKUP_ROWS: dict[str, tuple[tuple[str, tuple[str, str, str]], ...]]`, `report.SIMPLE_YIELDS: tuple[tuple[str, str, str, str], ...]`, `report.drawn_simple(yields: dict) -> set[str]` (las claves simples que se pintan: con valor, y su gemela sin él; vale para `market.yields` y para `market.own_cash.yields`), `report.simple_yields(yields: dict) -> list[tuple[str, str, str, str]]` (sus filas de `SIMPLE_YIELDS`), `report.note_yields` (la de la Task 1, ahora con esa regla), `report._short_price_line(analysis) -> list[str]`.

- [ ] **Step 1: Pruebas que fallan**

Crear `tests/test_report_rows.py`:

```python
from test_report import analysis_stub, cell, market_world, metrics_stub

from valor import keyfigures as kf
from valor.report import market_table, metrics_tables, note_yields, summary_figures

GAP = "missing_input:interest_expense_debt@2023(note_only)"


def test_the_growth_table_has_the_three_year_rows_before_the_five_year_ones():
    text = metrics_tables(metrics_stub())["metrics_growth"]
    rows = [line.split(" | ")[0].lstrip("| ") for line in text.splitlines() if line.startswith("| ")]
    assert rows.index("Ventas, CAGR 3 años") < rows.index("Ventas, CAGR 5 años")
    assert rows.index("BPA, CAGR 3 años") < rows.index("BPA, CAGR 5 años")


def test_the_cash_table_has_the_simple_fcf_before_leases_right_after_the_simple_fcf():
    text = metrics_tables(metrics_stub())["metrics_cash"]
    rows = [line.split(" | ")[0].lstrip("| ") for line in text.splitlines() if line.startswith("| ")]
    assert rows.index("FCF simple antes de arrendamientos") == rows.index("FCF simple") + 1


def test_the_paid_interest_cover_row_shows_only_when_todays_cover_misses_a_year():
    stub = metrics_stub()
    stub["fiscal_years"] = [2022, 2023]
    for key in stub["series"]["solidity"]:
        stub["series"]["solidity"][key] = {"2022": cell("2.5"), "2023": cell("2.5")}
    stub["series"]["solidity"]["interest_cover_paid"] = {"2022": cell("7", "✓J"),
                                                          "2023": cell("8", "✓J")}
    assert "sobre intereses pagados" not in metrics_tables(stub)["metrics_solidity"]
    stub["series"]["solidity"]["interest_cover"]["2022"] = cell(None, reason=GAP)
    text = metrics_tables(stub)["metrics_solidity"]
    assert "| Cobertura de intereses (sobre intereses pagados) | 7,0x ✓J | 8,0x ✓J |" in text
    assert f"- {kf.INTEREST_PAID_BASE}" in text


def test_a_company_whose_series_has_no_paid_cover_shows_no_row_and_no_error():
    stub = metrics_stub()
    stub["series"]["solidity"]["interest_cover"]["2023"] = cell(None, reason=GAP)
    assert "sobre intereses pagados" not in metrics_tables(stub)["metrics_solidity"]


def simple_world(adjusted=None, conservative=None, funds=False):
    analysis = market_world()
    yields = analysis["market"]["yields"]
    yields["fcf_simple_yield_adjusted_last5"] = (
        cell("0.05", "QJ") | {"detail": {"years_used": [2022, 2023]}})
    yields["fcf_simple_yield_conservative_last5"] = cell("0.04", "Q") | {"detail": {"years_used": [2023]}}
    no_dep = cell(None, reason="missing_input:dep_ppe@2024(note_only)")
    if adjusted:
        yields["fcf_yield_adjusted_last5"] = no_dep
    if conservative:
        yields["fcf_yield_conservative_last5"] = no_dep
    if funds:
        analysis["series"]["solidity"]["client_float"] = {"2023": cell("-1")}
    return analysis


def test_the_simple_yields_are_absent_from_the_market_table_while_todays_have_a_value():
    assert "simple" not in market_table(simple_world())


def test_the_simple_adjusted_yield_shows_alone_when_only_todays_adjusted_is_missing():
    text = market_table(simple_world(adjusted=True))
    assert "| Rentabilidad FCF simple sobre VE ajustado (2 años) | 5,0 % QJ [" in text
    assert "Rentabilidad FCF simple sobre VE conservador" not in text
    assert ("FCF simple = caja de las operaciones − capex total − principal de arrendamientos, sin "
            "estimar el capex de mantenimiento: se usa porque el FCF del motor no está disponible "
            "(falta «Depreciación del inmovilizado material»") in text


def test_the_simple_conservative_yield_shows_when_only_the_conservative_one_is_missing():
    text = market_table(simple_world(conservative=True))
    assert "| Rentabilidad FCF simple sobre VE conservador (1 año) | 4,0 % Q [" in text
    assert "Rentabilidad FCF simple sobre VE ajustado" not in text


def test_no_simple_row_when_the_simple_yield_has_no_value_either():
    """A company with no stored quote: every yield is a gap, and «se usa» would be said of nothing."""
    analysis = simple_world(adjusted=True, conservative=True)
    for key in ("fcf_simple_yield_adjusted_last5", "fcf_simple_yield_conservative_last5"):
        analysis["market"]["yields"][key] = cell(None, reason="missing_input:price(quote_not_stored)")
    text = market_table(analysis)
    assert "simple" not in text and "se usa porque" not in text


def test_a_simple_yield_is_in_the_note_only_when_the_table_draws_it():
    plain, drawn = simple_world(), simple_world(adjusted=True)
    assert [k for k in note_yields(plain["market"]["yields"]) if "simple" in k] == []
    assert [k for k in note_yields(drawn["market"]["yields"]) if "simple" in k] == [
        "fcf_simple_yield_adjusted_last5"]


def test_the_rule_is_the_same_for_the_own_cash_yields():
    own = {"fcf_yield_adjusted_own_cash_last5": cell(None, reason="insufficient_history:eps_cagr10"),
           "fcf_yield_conservative_own_cash_last5": cell("0.07"),
           "fcf_simple_yield_adjusted_own_cash_last5": cell("0.09"),
           "fcf_simple_yield_conservative_own_cash_last5": cell("0.08")}
    assert [k for k in note_yields(own) if "simple" in k] == ["fcf_simple_yield_adjusted_own_cash_last5"]


def test_a_simple_yield_of_a_company_with_client_funds_carries_the_cash_flow_note():
    assert kf.CFO_CLIENT_FUNDS_NOTE in market_table(simple_world(adjusted=True, funds=True))
    assert kf.CFO_CLIENT_FUNDS_NOTE not in market_table(simple_world(adjusted=True))


def test_the_simple_yield_marks_reach_the_market_legend_inputs_only_when_it_is_drawn():
    plain = market_table(simple_world())
    drawn = market_table(simple_world(adjusted=True))
    assert plain.count("QJ") == 0 and "QJ" in drawn


def test_the_summary_price_line_is_one_short_line_with_the_price_its_date_and_what_is_doubtful():
    lines = summary_figures(market_world()).splitlines()
    assert "- Precio: 10,00 USD, cotización del 2026-10-20; precio dado a mano, sin contrastar" in lines
    assert not any(line.startswith("- Balance del") for line in lines)
    assert sum(line.startswith("- Precio") for line in lines) == 1


def test_a_price_that_was_checked_and_not_given_by_hand_says_no_doubt():
    analysis = market_world()
    analysis["market"]["price"]["notes"] = ["price_checked"]
    assert "- Precio: 10,00 USD, cotización del 2026-10-20" in summary_figures(analysis).splitlines()


def test_only_not_checked_says_only_that():
    analysis = market_world()
    analysis["market"]["price"]["notes"] = ["price_not_checked"]
    assert "- Precio: 10,00 USD, cotización del 2026-10-20; sin contrastar" in (
        summary_figures(analysis).splitlines())


def test_the_summary_keeps_the_pending_filing_line_and_no_price_line_without_a_price():
    analysis = market_world()
    analysis["xbrl_lag"] = {"form": "10-K", "filed": "2026-10-01"}
    assert any(line.startswith("- Datos pendientes:") for line in summary_figures(analysis).splitlines())
    analysis["market"]["price"] = cell(None, reason="missing_input:price(quote_not_stored)")
    assert "- Precio:" not in summary_figures(analysis)


def test_the_summary_without_a_quote_has_no_price_line():
    assert "- Precio:" not in summary_figures(analysis_stub())
```

Cambios en `tests/test_report.py` (los textos que fija ya no son los del resumen; la línea del precio de `market` y la de Graham ya las dejó la Task 3 sin los códigos):
- `test_the_summary_carries_the_price_line_and_the_balance_date_of_its_ev_yields` (línea ~937): se renombra `test_the_summary_carries_one_short_price_line_and_no_balance_date`; espera `"- Precio: 10,00 USD, cotización del 2026-10-20; precio dado a mano, sin contrastar" in lines`, `not any(l.startswith("- Balance del") for l in lines)` y conserva la aserción `| ROIC medio (3 años) | 12,0 % ✓ |`.
- `test_the_summary_without_ev_yields_has_no_price_or_balance_line` (~954) y `test_the_summary_with_a_quote_but_no_ev_yield_has_no_price_line` (~1036): el segundo cambia de sentido, porque la línea corta no depende de que haya rentabilidades sobre VE; se renombra `test_the_summary_price_line_does_not_need_an_ev_yield` y espera la línea corta presente aunque `yields = {}`. El primero se queda (el stub no trae precio).
- `test_the_summary_price_line_needs_only_one_ev_yield_with_a_value` (~1055): se borra (la regla ya no existe; la cubre el anterior).
- `test_the_summary_price_line_says_when_the_price_precedes_the_balance_sheet` (~1066): se borra del resumen (la línea corta no lo dice); su gemela de `market` (línea 776 en `main`, ya actualizada por la Task 3) cubre el texto.
- `test_the_summary_notes_come_in_this_order_price_balance_asc_606` (~1075): pasa a `test_the_summary_notes_come_in_this_order_price_asc_606` y espera `text[text.index("- Precio"):] == "\n".join(["- Precio: 10,00 USD, cotización del 2026-10-20; precio dado a mano, sin contrastar", ASC606_LINE, "<!-- /valor-table:summary_figures -->"])`.
- `test_the_net_float_variant_is_absent_...` (~1650) y `test_the_footnote_also_covers_the_ev_of_the_market_table` (~1693): no cambian.
- `PINNED_METRICS` (líneas 874-909) **gana las tres filas** que esta tarea mete en `METRIC_GROUPS`, o `test_every_row_of_the_metric_tables_is_pinned_by_id_label_and_kind` (línea 911) se pone en rojo: en `metrics_cash`, tras `("fcf_simple", "FCF simple", "millions"),` la fila `("fcf_simple_before_leases", "FCF simple antes de arrendamientos", "millions"),`; en `metrics_growth`, antes de `("revenue_cagr5", …)` la fila `("revenue_cagr3", "Ventas, CAGR 3 años", "pct"),` y antes de `("eps_diluted_cagr5", …)` la fila `("eps_diluted_cagr3", "BPA, CAGR 3 años", "pct"),`. (`test_every_metric_id_of_the_tables_is_a_series_of_the_engine`, línea 915, cruza `METRIC_GROUPS` con `YEARLY` y pasa porque la Task 1 añadió `fcf_simple_before_leases`.)
- `TABLE_NAMES` de `tests/test_golden_peers.py:54`: con filas nuevas el corte de página puede moverse otra vez; mismo control que en la Task 3 (solo la numeración `_N`).

En `tests/test_unknowns.py`:

```python
def test_a_simple_yield_the_market_table_draws_is_listed_among_the_unknowns():
    yields = {"fcf_yield_adjusted_last5": cell(reason="insufficient_history:eps_cagr10"),
              "fcf_simple_yield_adjusted_last5": cell("0.05", notes=["leases_inside_debt"])}
    (block,) = unknowns_tables({"market": {"yields": yields}}, {"lines": []}).values()
    assert "| Rentabilidad FCF simple sobre VE ajustado (5 años) |" in block
```

En `tests/test_references.py`:

```python
def test_a_simple_yield_the_market_table_draws_is_quotable():
    analysis, accounts, graham, latest = stubs()
    yields = analysis["market"]["yields"]
    yields["fcf_yield_adjusted_last5"] = cell(None, reason="missing_input:dep_ppe@2024(note_only)")
    yields["fcf_simple_yield_adjusted_last5"] = cell("0.05", "QJ")
    refs = build_references(analysis, accounts, graham, latest)
    assert "market.fcf_simple_yield_adjusted_last5" in refs
```

- [ ] **Step 2: Correrlas y ver que fallan**

```bash
.venv/bin/python -m pytest -q tests/test_report_rows.py 2>&1 | tail -8
```
Esperado: fallan las de filas nuevas y la línea corta.

- [ ] **Step 3: Implementar**

En `METRIC_GROUPS`: en `metrics_cash`, tras `("fcf_simple", "FCF simple", "millions")` añadir `("fcf_simple_before_leases", "FCF simple antes de arrendamientos", "millions")`; en `metrics_growth`, antes de `revenue_cagr5` y de `eps_diluted_cagr5`, `("revenue_cagr3", "Ventas, CAGR 3 años", "pct")` y `("eps_diluted_cagr3", "BPA, CAGR 3 años", "pct")`.

Debajo de `FLOAT_VARIANT`:

```python
# Rows that appear only when the figure they back up has no value in some year shown: the detail
# table does not carry two almost equal measures. (table, (twin key, (key, label, kind)))
BACKUP_ROWS = {
    "metrics_solidity": (("interest_cover", ("interest_cover_paid",
                                             "Cobertura de intereses (sobre intereses pagados)", "times")),),
}
BACKUP_NOTES = {"interest_cover_paid": INTEREST_PAID_BASE}


def with_backup(analysis: dict[str, Any], name: str, group: str, years: Sequence[str],
                rows: list[tuple[str, str, str]]) -> tuple[list[tuple[str, str, str]], list[str]]:
    """The rows of a metrics table plus the backup rows whose twin lacks a value in a year shown,
    and the notes those rows carry. A series the analysis does not hold adds nothing."""
    series, notes = analysis["series"][group], []
    out = list(rows)
    for twin, row in BACKUP_ROWS.get(name, ()):
        if row[0] in series and any(not has_value(series[twin].get(y)) for y in years):
            out.insert(next(i for i, r in enumerate(out) if r[0] == twin) + 1, row)
            notes.append(BACKUP_NOTES[row[0]])
    return out, notes
```
(imports: `from valor.keyfigures import CFO_CLIENT_FUNDS_NOTE, INTEREST_PAID_BASE, SIMPLE_FCF_BEFORE_LEASES_NOTE, SIMPLE_FCF_NOTE, has_value`, junto a los que la Task 5 ya trae; `ruff --fix` los ordena.)

`metrics_tables`: tras `rows_def = with_float(...)` añadir `rows_def, backup_notes = with_backup(analysis, name, group, years, rows_def)` y `extra = [*backup_notes, ...]` (las notas de la fila condicional van antes de la nota de fondos de clientes).

En `report.py`, junto a `_yield_label` (que la Task 1 dejó total):

```python
# The two simple yields and the yield of today each one stands in for: (twin, key, label, note)
SIMPLE_YIELDS = (
    ("fcf_yield_adjusted_last5", "fcf_simple_yield_adjusted_last5",
     "Rentabilidad FCF simple sobre VE ajustado", SIMPLE_FCF_NOTE),
    ("fcf_yield_conservative_last5", "fcf_simple_yield_conservative_last5",
     "Rentabilidad FCF simple sobre VE conservador", SIMPLE_FCF_BEFORE_LEASES_NOTE))


def drawn_simple(yields: dict[str, Any]) -> set[str]:
    """The simple yields of ``yields`` the tables draw: the ones that have a value where the yield of today
    they stand in for (the same key without ``simple_``; the own-cash ones too) has none. The one rule of
    the market table, the list of unknowns and the references (via ``note_yields``)."""
    return {key for key, cell in yields.items()
            if key.startswith("fcf_simple_yield_") and has_value(cell)
            and not has_value(yields.get(key.replace("fcf_simple_yield_", "fcf_yield_", 1)))}


def simple_yields(yields: dict[str, Any]) -> list[tuple[str, str, str, str]]:
    """The rows of ``SIMPLE_YIELDS`` the market table draws (the first basis)."""
    drawn = drawn_simple(yields)
    return [row for row in SIMPLE_YIELDS if row[1] in drawn]
```
y **sustituir** `note_yields` (la de la Task 1, que dejaba fuera todas las simples) por:

```python
def note_yields(yields: dict[str, Any]) -> dict[str, Any]:
    """The yields of ``market.yields`` (or of ``market.own_cash.yields``) that are part of the note: the
    table, the list of unknowns and the references read this one helper, so what the note can quote is
    what a table prints. A simple yield is part of it only when ``drawn_simple`` says a table draws it."""
    drawn = drawn_simple(yields)
    return {key: cell for key, cell in yields.items()
            if not key.startswith("fcf_simple_yield_") or key in drawn}
```
y, dentro de `market_table`, sustituyendo la construcción de `yield_rows` y de las filas de rentabilidad:

```python
    yield_rows = [(_yield_label(key, cell), cell) for key, cell in market["yields"].items()
                  if key.startswith("fcf_yield_")]
    simple = simple_yields(market["yields"])
    simple_rows = []
    for twin, key, label, template in simple:
        cell = market["yields"][key]
        reason = str((market["yields"].get(twin) or {}).get("reason") or "not_computed")
        why, years = reasons.cell_text(reason)
        refs = [notes.ref(template.replace("{why}", why), years)]
        if has_client_funds(analysis):
            refs.append(notes.ref(CFO_CLIENT_FUNDS_NOTE))
        simple_rows.append([window_label(label, "last5", cell),
                            figure(cell, "pct", notes) + "".join(f" [{n}]" for n in refs)])
```
`rows` añade `*simple_rows` tras las filas de rentabilidad, y `ev_based` los incluye para que la línea de balance los nombre:

```python
    simple_cells = [(row[0], market["yields"][key])
                    for row, (_, key, _, _) in zip(simple_rows, simple, strict=True)]
    ev_based = [*ev_rows, *ratio_rows, *yield_rows, *simple_cells]
```
(La lista `cells` **no cambia**: ya lee `note_yields(market["yields"])`, que ahora incluye las simples que se pintan.) `Notes.ref` devuelve el número de la nota (Task 3).

`summary_figures`: sustituir la línea `ev_based = …` y el bloque `extra` (si no, `ev_based` queda sin usar y `ruff` lo canta) por

```python
    extra = [*_short_price_line(analysis), *_pending_line(analysis), *basis_extra(years, analysis),
             *([CLIENT_FUNDS_NOTE] if has_client_funds(analysis) else [])]
```
y escribir

```python
def _short_price_line(analysis: dict[str, Any]) -> list[str]:
    """The one price line of the summary: the price, its date and the two doubts worth the words."""
    market = analysis["market"]
    price, quote = market.get("price") or {}, market.get("quote") or {}
    if price.get("value") is None:
        return []
    notes = set(price.get("notes", ()))
    doubts = [text for code, text in (("price_given_by_hand", "precio dado a mano"),
                                      ("price_not_checked", "sin contrastar")) if code in notes]
    line = f"Precio: {spanish(price['value'], 2)} {quote.get('currency') or analysis['currency']}"
    if quote.get("price_date"):
        line += f", cotización del {quote['price_date']}"
    return [f"{line}; {', '.join(doubts)}" if doubts else line]


def _pending_line(analysis: dict[str, Any]) -> list[str]:
    return [line for line in _price_line(analysis, []) if line.startswith("Datos pendientes")]
```
La línea corta usa `spanish(Decimal, 2)`; `price["value"]` es un `Decimal`. `_pending_line` reutiliza la frase de `_price_line` sin duplicarla.

- [ ] **Step 4: Pasan, y la suite entera con `ruff`**

```bash
.venv/bin/python -m pytest -q tests/test_report_rows.py tests/test_report.py tests/test_golden_tables.py tests/test_references.py tests/test_unknowns.py tests/test_golden_peers.py tests/test_report_golden.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```
Las pruebas doradas que cuentan filas de `metrics_growth` o `metrics_cash` ganan las tres filas nuevas. `PINNED_METRICS` ya está actualizada (Step 1).

- [ ] **Step 5: Mutaciones (`p8-6`)**

```toml
[[mutation]]
task = "p8-6"
file = "src/valor/report.py"
old = '''        if row[0] in series and any(not has_value(series[twin].get(y)) for y in years):'''
new = '''        if row[0] in series and all(not has_value(series[twin].get(y)) for y in years):'''
tests = ["tests/test_report_rows.py"]
note = "the backup row needs every year of the twin missing, not one"

[[mutation]]
task = "p8-6"
file = "src/valor/report.py"
old = '''            and not has_value(yields.get(key.replace("fcf_simple_yield_", "fcf_yield_", 1)))}'''
new = '''            and True}'''
tests = ["tests/test_report_rows.py"]
note = "the simple yields always show"

[[mutation]]
task = "p8-6"
file = "src/valor/report.py"
old = '''            if key.startswith("fcf_simple_yield_") and has_value(cell)'''
new = '''            if key.startswith("fcf_simple_yield_")'''
tests = ["tests/test_report_rows.py"]
note = "a simple yield with no value shows because its twin has none"

[[mutation]]
task = "p8-6"
file = "src/valor/report.py"
old = '''            if not key.startswith("fcf_simple_yield_") or key in drawn}'''
new = '''            if True}'''
tests = ["tests/test_report_rows.py", "tests/test_references.py", "tests/test_unknowns.py"]
note = "the note can quote a simple yield no table draws"

[[mutation]]
task = "p8-6"
file = "src/valor/report.py"
old = '''        if has_client_funds(analysis):
            refs.append(notes.ref(CFO_CLIENT_FUNDS_NOTE))'''
new = '''        if False:
            refs.append(notes.ref(CFO_CLIENT_FUNDS_NOTE))'''
tests = ["tests/test_report_rows.py"]
note = "the simple yield forgets the client-funds cash-flow note"

[[mutation]]
task = "p8-6"
file = "src/valor/report.py"
old = '''    doubts = [text for code, text in (("price_given_by_hand", "precio dado a mano"),
                                      ("price_not_checked", "sin contrastar")) if code in notes]'''
new = '''    doubts = [text for code, text in (("price_given_by_hand", "precio dado a mano"),
                                      ("price_checked", "sin contrastar")) if code in notes]'''
tests = ["tests/test_report_rows.py"]
note = "the short price line mistakes checked for not checked"

[[mutation]]
task = "p8-6"
file = "src/valor/report.py"
old = '''    if price.get("value") is None:
        return []
    notes = set(price.get("notes", ()))'''
new = '''    notes = set(price.get("notes", ()))'''
tests = ["tests/test_report_rows.py"]
note = "a missing price still prints a price line"

[[mutation]]
task = "p8-6"
file = "src/valor/report.py"
old = '''    extra = [*_short_price_line(analysis), *_pending_line(analysis), *basis_extra(years, analysis),'''
new = '''    extra = [*_short_price_line(analysis), *basis_extra(years, analysis),'''
tests = ["tests/test_report_rows.py"]
note = "the summary drops the pending-filing line"
```
```bash
.venv/bin/python tools/mutate.py --task p8-6
```
Esperado: `→ 8 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): backup rows in the detail tables and one short price line in the summary" -m "$TRAILERS"
```

---

### Task 7: El almacén V7 y `valor.owncash` (la caja propia, sin la orden todavía)

La Parte B de la spec empieza aquí: la tabla, el modelo y todas las comprobaciones, sin la orden de la línea de comandos (Task 8) ni cifras (Task 9). Es el gemelo de `sharecount.py`: mismo flujo (validar todo, escribir en una transacción, nada a medias), con estas diferencias.

**Decisiones de la tarea.**
1. **Una por empresa y ejercicio** (`own_cash_active`: índice único parcial `(company_id, fiscal_year) WHERE removed_at IS NULL`). Quitar la vigente permite registrar otra.
2. **El importe** se da como número en la escala que dice `--scale` (`units`, `thousands`, `millions`, `billions`): solo dígitos ASCII con, como mucho, un punto decimal (`548`, `1.2`). El importe en la moneda es `importe × escala` y tiene que salir entero (`own_cash_amount_not_whole` es un `usage`).
3. **El importe tiene que estar impreso en una cita como una cifra entera** (decisión 12 del plan): `printed_values(text)` lee las corridas de dígitos de la cita y devuelve los valores que cada una admite; el importe casa si es igual, numéricamente, a alguno. `548` no casa en `1,548` (que admite 1548 y 1,548), ni en `548.3` (que admite 548,3), ni en `1 548` ni en `7 548` (un espacio corriente entre dígitos no se lee: se cita otra frase). **Y la cita no puede empezar ni acabar dentro de una cifra de la página** (B-M2): si la página imprime `548 123` con un espacio fino, estrecho o duro entre los grupos (la normalización los pliega a un espacio corriente, el mismo que separa dos columnas, así que `_quote_on_page` los marca antes), una cita que acaba en `548` se rechaza con `own_cash_amount_not_quoted`; con los grupos separados por un espacio corriente no se puede distinguir de dos columnas y no se toca.
4. **Sin fondos de clientes ese año, se rechaza** (`own_cash_no_client_funds`): al menos una línea `client_funds_lines()` con valor en ese ejercicio, leída por la `Grid` (con los overrides ya aplicados: Pluxee los necesita).
5. **La comprobación cruzada** compara el importe con `blocks.liquid` de ese año (la suma de las líneas que el VE resta como caja). Si el importe la supera, se **acepta** y el registro lleva `exceeds_liquid = true` (nota `own_cash_exceeds_liquid` en las cifras, Task 9). Si el año no tiene `liquid` (un hueco), no hay comparación y `reference.liquid` es `null`.
6. **`remove`** exige el id de la empresa dada; un id de otra empresa, desconocido o ya quitado es `own_cash_not_found`.
7. La PDF con `--url` se guarda como documento igual que en `share-count` (se reutilizan `sharecount._stored_document` y `sharecount._document`; sus `ShareCountError` se vuelven `OwnCashError` con el prefijo `own_cash_`). Un PDF ilegible o una página inexistente es `own_cash_pdf_unreadable`.

**Files**
- Modify: `src/valor/store.py` (`SCHEMA_V7`, `MIGRATIONS`), `tests/test_store.py` (líneas 82, 94, 99 y 183: `6` pasa a `7` y `7` a `8`, porque las pruebas de migración añaden «una migración posterior» a la lista; y la línea 428: `test_a_database_at_schema_5_gets_the_share_count_table_without_losing_a_fact` afirma `set(after_rows) - set(before_rows) == {"share_count"}  # and the table is the only addition`, que pasa a `== {"own_cash", "share_count"}  # the only additions` (la línea de debajo, `after_rows["share_count"] == []`, no cambia). Ninguna otra prueba fuera de `tests/test_store.py` fija el número de migraciones: se comprobó con `grep -rn "schema_version\|MIGRATIONS" tests/`)
- Create: `src/valor/owncash.py`, `tests/test_owncash.py`, `tests/test_store_v7.py`
- Modify: `tools/mutations.toml`

**Interfaces**
- Consumes: `sharecount._stored_document`, `sharecount._document`, `ShareCountError`; `blocks.liquid`, `blocks.client_funds_lines`; `calc.Grid`; `valor.citations.ELLIPSIS`, `occurs`; `valor.documents.normalise_for_match`; `valor.pdf.text`; `valor.runfile.sha256_file`.
- Produces (`valor.owncash`):
  - `SCALES: dict[str, int]` = `{"units": 1, "thousands": 1_000, "millions": 1_000_000, "billions": 1_000_000_000}`
  - `class OwnCashError(ValueError)` con `.code`
  - `@dataclass(frozen=True) class OwnCash: id: int; company_id: str; fiscal_year: int; amount: Decimal; printed: str; scale: str; pdf_sha256: str; pdf_path: str; pdf_page: int; quotes: tuple[str, ...]; reason: str; reference: dict[str, Any]; created_at: str; removed_at: str | None = None` con `.active` y `.as_entry() -> dict`
  - `printed_values(text: str) -> set[Decimal]`
  - `add_own_cash(store, *, company_id, fiscal_year, amount, scale, pdf, page, quotes, reason, facts, today, basis_events=(), now=None, url=None, published=None, folder=None, own_companies=(), report=None) -> OwnCash`
  - `remove_own_cash(store, company_id, own_id, *, now=None) -> OwnCash`
  - `own_cash_for(store, company_id, *, include_removed=False) -> list[OwnCash]`
  - `with_own_cash(company, rows) -> Company` (pone `detail["own_cash"] = {"<año>": {...}}`)
- `as_entry()` devuelve: `{"id", "fiscal_year", "amount" (str, en la moneda), "printed", "scale", "pdf_sha256", "pdf_path", "pdf_page", "quotes", "reason", "cross_check": reference}`.

- [ ] **Step 1: Pruebas que fallan**

`tests/test_store_v7.py`:

```python
import sqlite3
from decimal import Decimal

import pytest

import valor.store as store_module
from valor.model import Fact, Source, Status
from valor.store import Company, Store, StoreError

LEI = "lei:213800TESTPLUXEE0001"


def build_v6(path, monkeypatch):
    """A store as the Plan 7 engine leaves it: schema 6, a company, a fact and a share count."""
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:6])
    old = Store(path)
    assert old.schema_version == 6
    old.upsert_company(Company(LEI, "Pluxee N.V.", ticker="PLX"))
    old.replace_facts(LEI, Source.ESEF_XBRL, [Fact(
        LEI, "client_funds_assets", 2026, "2026-08-31", Source.ESEF_XBRL, Status.OFFICIAL,
        value=Decimal("922000000"), document="d")])
    old.conn.execute(
        """INSERT INTO share_count (company_id, ordinary, treasury, as_of, pdf_sha256, pdf_path, pdf_page,
               quotes, reason, reference, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (LEI, 141331634, 3691345, "2026-08-31", "ab" * 32, "/x.pdf", 1, "[]", "r", "{}",
         "2026-11-19T10:00:00"))
    old.conn.commit()
    old.close()


def test_a_v6_store_with_rows_migrates_to_v7_and_keeps_every_row(tmp_path, monkeypatch):
    path = tmp_path / "v6.sqlite"
    build_v6(path, monkeypatch)
    monkeypatch.undo()
    new = Store(path)
    assert new.schema_version == len(store_module.MIGRATIONS) == 7
    assert new.company("PLX").name == "Pluxee N.V."
    assert new.conn.execute("SELECT count(*) FROM fact").fetchone()[0] == 1
    assert new.conn.execute("SELECT ordinary FROM share_count").fetchone()[0] == 141331634
    assert new.conn.execute("SELECT count(*) FROM own_cash").fetchone()[0] == 0
    new.close()
    assert Store(path).schema_version == 7  # a second open migrates nothing


def test_an_older_engine_refuses_a_v7_store(tmp_path, monkeypatch):
    path = tmp_path / "v7.sqlite"
    Store(path).close()
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:6])
    with pytest.raises(StoreError, match="written by a newer valor"):
        Store(path)


def test_a_read_only_v6_store_is_not_migrated_by_the_new_engine(tmp_path, monkeypatch):
    path = tmp_path / "v6.sqlite"
    build_v6(path, monkeypatch)
    monkeypatch.undo()
    with pytest.raises(StoreError, match="run any valor command"):
        Store(path, read_only=True)


def test_two_own_cash_rows_for_one_company_and_year_are_refused_unless_one_was_removed(tmp_path):
    s = Store(tmp_path / "v7.sqlite")
    s.upsert_company(Company(LEI, "Pluxee N.V.", ticker="PLX"))
    row = (LEI, 2026, "548000000", "548", "millions", "ab" * 32, "/x.pdf", 1, "[]", "r", "{}", "t")
    sql = """INSERT INTO own_cash (company_id, fiscal_year, amount, printed, scale, pdf_sha256, pdf_path,
                 pdf_page, quotes, reason, reference, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)"""
    s.conn.execute(sql, row)
    with pytest.raises(sqlite3.IntegrityError):
        s.conn.execute(sql, row)
    s.conn.execute("UPDATE own_cash SET removed_at = 't2'")
    s.conn.execute(sql, row)  # the removed one does not count
    other_year = (LEI, 2025, *row[2:])
    s.conn.execute(sql, other_year)  # another year does not clash
    s.close()
```
(`Store(path, read_only=True)`: comprobar el nombre real del parámetro en `store.py` —`grep -n "read_only" src/valor/store.py`— y usar ese; la prueba existente de `_check_version` en `tests/test_store.py` lo muestra.)

`tests/test_owncash.py`:

```python
import json
from datetime import date
from decimal import Decimal

import pytest
from pdf_support import Page, make_pdf

from valor import owncash
from valor.model import Fact, Source, Status
from valor.owncash import (
    OwnCashError,
    add_own_cash,
    own_cash_for,
    printed_values,
    remove_own_cash,
    with_own_cash,
)
from valor.store import Company, Store

LEI = "lei:213800TESTPLUXEE0001"
TODAY = date(2026, 11, 19)
PAGE = Page(
    title="Cash and cash equivalents",
    years=(2026, 2025),
    note="Amounts in millions of euros, as presented in the consolidated statement of financial position.",
    rows=(("Own cash excluding restricted cash for clients", "548", "512"),
          ("Restricted cash related to the float", "922", "854"),
          ("Cash held at the registrar and agents", "1,548", "1,401"),
          ("Average balance of the year", "548.3", "500.1")))
GOOD = dict(fiscal_year=2026, amount="548", scale="millions", page=1,
            quotes=["Own cash excluding restricted cash for clients 548"],
            reason="the company states its own cash apart from the cash held for its clients")


def facts(**over):
    lines = {"client_funds_assets": "922000000", "cash": "1306000000", "st_debt": "137000000",
             "lt_debt": "1089000000"} | over
    return [Fact(LEI, line, 2026, "2026-08-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(v))
            for line, v in lines.items() if v is not None]


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Pluxee N.V.", ticker="PLX"))
    yield s
    s.close()


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "annual.pdf", [PAGE])


def add(store, pdf, facts_=None, **changes):
    return add_own_cash(store, company_id=LEI, pdf=pdf, facts=facts_ or facts(), today=TODAY,
                        **(GOOD | changes))


def test_an_own_cash_read_on_a_page_is_recorded_in_currency_units(store, pdf):
    row = add(store, pdf)
    assert row.amount == Decimal("548000000") and row.printed == "548" and row.scale == "millions"
    assert row.active and own_cash_for(store, LEI) == [row]
    assert row.reference == {"liquid": "1306000000", "exceeds_liquid": False}
    assert row.as_entry()["amount"] == "548000000"


@pytest.mark.parametrize("text, wanted, found", [
    ("Own cash 548 million", "548", True),
    ("Own cash 1,548 million", "548", False),         # inside a larger figure
    ("Own cash 1,548 million", "1548", True),         # a comma of thousands
    ("Own cash 1,548 million", "1.548", True),        # or a decimal comma: both are literal readings
    ("Own cash 548.3 million", "548", False),         # a decimal tail
    ("Own cash 548.3 million", "548.3", True),
    ("Own cash 1 548 million", "548", False),         # a plain space between digits is not read
    ("Own cash 1 548 million", "1", False),
    ("Own cash 1.234.567 million", "1234567", True),  # dots of thousands
    ("Own cash 1.234,5 million", "1234.5", True),     # European decimals
    ("Own cash 1.234,5 million", "1234", False),
    ("Own cash 2026-548 million", "548", False),      # glued to a hyphen
    ("Own cash ab548 million", "548", False),         # glued to a letter
    ("Own cash 548m", "548", True),                   # a unit glued after it is fine
    ("Own cash 0.5 billion", "0.5", True),
    ("Own cash 12,34 million", "1234", False),        # two digits after a comma are decimals, not thousands
])
def test_the_amount_must_be_a_whole_token(text, wanted, found):
    assert (Decimal(wanted) in printed_values(text)) is found


def test_the_whole_token_rule_through_the_command_function(store, pdf):
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, amount="548", quotes=["Cash held at the registrar and agents 1,548"])
    assert caught.value.code == "own_cash_amount_not_quoted"
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, amount="548", quotes=["Average balance of the year 548.3"])
    assert caught.value.code == "own_cash_amount_not_quoted"


@pytest.mark.parametrize("changes, code", [
    ({"quotes": ["Own cash excluding restricted cash for clients 549"]}, "own_cash_quote_not_on_page"),
    ({"quotes": []}, "usage"),
    ({"quotes": ["a b c 1", "a b c 2", "a b c 3", "a b c 4"]}, "usage"),
    ({"quotes": ["Own cash ... clients 548"]}, "usage"),
    ({"quotes": ["Own 548"]}, "usage"),
    ({"reason": "   "}, "usage"),
    ({"page": 0}, "usage"),
    ({"scale": "lakhs"}, "usage"),
    ({"amount": "5,48"}, "usage"),
    ({"amount": "0"}, "usage"),
    ({"amount": "0.0000001"}, "usage"),
    ({"fiscal_year": 2020}, "own_cash_year_not_stored"),
    ({"page": 9}, "own_cash_pdf_unreadable"),
])
def test_a_refused_own_cash_leaves_nothing_behind(store, pdf, tmp_path, changes, code):
    folder = tmp_path / "docs"
    folder.mkdir()
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, url="https://example.com/r.pdf", folder=folder, **changes)
    assert caught.value.code == code
    assert own_cash_for(store, LEI, include_removed=True) == []
    assert store.conn.execute("SELECT count(*) FROM document").fetchone()[0] == 0
    assert list(folder.iterdir()) == []


def test_a_quotation_that_cuts_a_figure_the_page_prints_in_groups_is_refused(store, pdf, monkeypatch):
    """The page prints 548 123 with a narrow no-break space: a quotation that ends in 548 is a cut figure."""
    monkeypatch.setattr(owncash.pdf_text, "page_text", lambda *_: "Own cash excluding restricted cash for "
                                                                  "clients 548\u202f123 million of euros")
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf)
    assert caught.value.code == "own_cash_amount_not_quoted"
    assert own_cash_for(store, LEI, include_removed=True) == []
    whole = add(store, pdf, amount="548123", scale="units",
                quotes=["Own cash excluding restricted cash for clients 548\u202f123"])
    assert whole.amount == Decimal("548123")


def test_a_quotation_that_starts_inside_a_grouped_figure_is_refused(store, pdf, monkeypatch):
    monkeypatch.setattr(owncash.pdf_text, "page_text", lambda *_: "Own cash excluding restricted cash for "
                                                                  "clients 12\u202f548 million of euros")
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, quotes=["restricted cash for clients 12\u202f548", "548 million of euros"])
    assert caught.value.code == "own_cash_amount_not_quoted"


def test_a_company_without_client_funds_that_year_is_refused(store, pdf):
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, facts(client_funds_assets=None))
    assert caught.value.code == "own_cash_no_client_funds"


def test_an_unknown_company_is_refused(store, pdf):
    with pytest.raises(OwnCashError) as caught:
        add_own_cash(store, company_id="lei:nobody", pdf=pdf, facts=facts(), today=TODAY, **GOOD)
    assert caught.value.code == "own_cash_unknown_company"


def test_a_page_with_no_text_layer_is_refused(store, tmp_path):
    scan = make_pdf(tmp_path / "scan.pdf", [Page(title="x", rows=PAGE.rows, text_layer=False)])
    with pytest.raises(OwnCashError) as caught:
        add(store, scan)
    assert caught.value.code == "own_cash_no_text_layer"


def test_a_second_own_cash_for_the_same_year_is_refused_until_the_first_is_removed(store, pdf):
    first = add(store, pdf)
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf)
    assert caught.value.code == "own_cash_exists"
    removed = remove_own_cash(store, LEI, first.id)
    assert not removed.active and removed.removed_at is not None
    second = add(store, pdf)
    assert second.id != first.id and own_cash_for(store, LEI) == [second]


def test_a_second_own_cash_with_a_url_writes_neither_a_document_nor_a_file(store, pdf, tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    add(store, pdf)
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, url="https://example.com/r.pdf", folder=folder)
    assert caught.value.code == "own_cash_exists"
    assert list(folder.iterdir()) == []
    assert store.conn.execute("SELECT count(*) FROM document").fetchone()[0] == 0


def test_an_amount_above_the_cash_the_ev_subtracts_is_accepted_and_flagged(store, pdf):
    row = add(store, pdf, facts(cash="500000000"))
    assert row.reference == {"liquid": "500000000", "exceeds_liquid": True}


def test_an_amount_equal_to_that_cash_is_not_above_it(store, pdf):
    assert add(store, pdf, facts(cash="548000000")).reference["exceeds_liquid"] is False


def test_without_a_liquid_figure_for_the_year_there_is_no_comparison(store, pdf):
    row = add(store, pdf, facts(cash=None))
    assert row.reference == {"liquid": None, "exceeds_liquid": False}


def test_remove_needs_the_id_of_that_company(store, pdf):
    row = add(store, pdf)
    store.upsert_company(Company(company_id="lei:other", name="Other", ticker="OTH"))
    for company, ident in (("lei:other", row.id), (LEI, row.id + 99)):
        with pytest.raises(OwnCashError) as caught:
            remove_own_cash(store, company, ident)
        assert caught.value.code == "own_cash_not_found"
    remove_own_cash(store, LEI, row.id)
    with pytest.raises(OwnCashError) as caught:
        remove_own_cash(store, LEI, row.id)  # already removed
    assert caught.value.code == "own_cash_not_found"


def test_the_pdf_is_stored_as_a_document_with_its_address(store, pdf, tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    report = {}
    row = add(store, pdf, url="https://example.com/r.pdf", published="2026-10-29", folder=folder,
              report=report)
    assert report == {"document": "stored"}
    stored = store.conn.execute("SELECT url, kind FROM document").fetchone()
    assert stored["url"] == f"pdf:{row.pdf_sha256}" and stored["kind"] == "pdf_report"


def test_a_pdf_already_stored_with_another_address_is_a_document_conflict(store, pdf, tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    add(store, pdf, url="https://example.com/r.pdf", folder=folder)
    remove_own_cash(store, LEI, own_cash_for(store, LEI)[0].id)
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, url="https://example.com/other.pdf", folder=folder)
    assert caught.value.code == "own_cash_document_conflict"


def test_a_url_without_a_folder_is_refused(store, pdf):
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, url="https://example.com/r.pdf")
    assert caught.value.code == "own_cash_no_folder"


def test_with_own_cash_puts_each_year_in_the_company_detail(store, pdf):
    row = add(store, pdf)
    company = with_own_cash(store.company("PLX"), [row])
    assert company.detail["own_cash"] == {"2026": {
        "id": row.id, "amount": "548000000", "printed": "548", "scale": "millions",
        "pdf_sha256": row.pdf_sha256, "pdf_page": 1, "exceeds_liquid": False}}
    assert with_own_cash(store.company("PLX"), []).detail.get("own_cash") is None


def test_the_row_is_stored_with_its_quotes_as_json(store, pdf):
    add(store, pdf)
    raw = store.conn.execute("SELECT quotes, amount FROM own_cash").fetchone()
    assert json.loads(raw["quotes"]) == ["Own cash excluding restricted cash for clients 548"]
    assert raw["amount"] == "548000000"
```

- [ ] **Step 2: Correrlas y ver que fallan**

```bash
.venv/bin/python -m pytest -q tests/test_store_v7.py tests/test_owncash.py 2>&1 | tail -8
```
Esperado: `ModuleNotFoundError: valor.owncash` y `no such table: own_cash`.

- [ ] **Step 3: Implementar**

En `store.py`, tras `SCHEMA_V6`:

```python
# Plan 8: the share of a client-funds company's cash that is its own, read by the skill in an annual report
# and checked by the engine (``valor own-cash``). One in force per company and fiscal year.
SCHEMA_V7 = """
CREATE TABLE IF NOT EXISTS own_cash (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT NOT NULL REFERENCES company(company_id),
    fiscal_year INTEGER NOT NULL,
    amount TEXT NOT NULL,
    printed TEXT NOT NULL,
    scale TEXT NOT NULL,
    pdf_sha256 TEXT NOT NULL,
    pdf_path TEXT NOT NULL,
    pdf_page INTEGER NOT NULL,
    quotes TEXT NOT NULL,
    reason TEXT NOT NULL,
    reference TEXT NOT NULL,
    created_at TEXT NOT NULL,
    removed_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS own_cash_active ON own_cash (company_id, fiscal_year)
    WHERE removed_at IS NULL;
"""
```
y `MIGRATIONS = [..., SCHEMA_V6, SCHEMA_V7]`. (`schema_version` ya existe como `PRAGMA user_version`: la spec dice «el almacén gana una versión de esquema», que aquí es solo el 7.)

Crear `src/valor/owncash.py`:

```python
"""The share of a client-funds company's cash that is its own: a figure the company itself states apart from
the cash it holds for its clients, read by the skill in a published annual report and recorded with
``valor own-cash``.

The engine checks what it can, all of it literal: the company has client funds that fiscal year, the year is
stored, the page has a text layer, one to three whole quotations (no ellipsis, at least three words) are on
the page, and the amount is printed in a quotation as a whole number (``printed_values``). It compares the
amount with the cash the EV subtracts and, if it is more, accepts it and says so (``exceeds_liquid``). Whether
that is really the company's own cash is a judgement: the run lists it and the interrogation asks one question
about it."""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from valor.calc import Grid
from valor.citations import ELLIPSIS, occurs
from valor.documents import normalise_for_match
from valor.http import BENIGN_PARAMETERS, redact_url_secrets
from valor.metrics.blocks import client_funds_lines, liquid
from valor.model import Fact
from valor.pdf import text as pdf_text
from valor.runfile import sha256_file
from valor.sharecount import ShareCountError, _document, _stored_document
from valor.store import Company, Store

SCALES = {"units": 1, "thousands": 1_000, "millions": 1_000_000, "billions": 1_000_000_000}
MAX_QUOTES = 3
MIN_QUOTE_WORDS = 3
AMOUNT = re.compile(r"\d+(?:\.\d+)?")
SEPARATORS = ".,   '"
_SEP = re.escape(SEPARATORS)
# a run of digit groups joined by single separators, glued to nothing before it (a letter, a digit, a hyphen,
# a separator, or a digit and a plain space) nor followed by a digit group after a plain space
RUN = re.compile(rf"(?<![\w\-{_SEP}])(?<!\d )\d+(?:[{_SEP}]\d+)*(?![\d])(?! \d)(?![{_SEP}]\d)")
# The spaces a page may print between the groups of a figure (no-break, figure, thin, narrow no-break). The
# match folds them into plain spaces, which also separate two columns, so they are marked before it.
GROUP_SPACES = re.compile(r"(?<=\d)[\u00a0\u2007\u2009\u202f](?=\d)")
JOINED = "\u2063"  # an invisible separator the normalisation leaves alone


class OwnCashError(ValueError):
    """An own cash that cannot be recorded or removed; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class OwnCash:
    id: int
    company_id: str
    fiscal_year: int
    amount: Decimal  # in currency units
    printed: str  # as the command was given, in the scale
    scale: str
    pdf_sha256: str
    pdf_path: str
    pdf_page: int
    quotes: tuple[str, ...]
    reason: str
    reference: dict[str, Any]
    created_at: str
    removed_at: str | None = None

    @property
    def active(self) -> bool:
        return self.removed_at is None

    def as_entry(self) -> dict[str, Any]:
        """What the run file lists of it (``judgements.own_cash``)."""
        return {"id": self.id, "fiscal_year": self.fiscal_year, "amount": format(self.amount, "f"),
                "printed": self.printed, "scale": self.scale, "pdf_sha256": self.pdf_sha256,
                "pdf_path": self.pdf_path, "pdf_page": self.pdf_page, "quotes": list(self.quotes),
                "reason": self.reason, "cross_check": self.reference}


def _is_thousands(parts: list[str]) -> bool:
    return 1 <= len(parts[0]) <= 3 and all(len(p) == 3 for p in parts[1:])


def _run_values(run: str) -> set[Decimal]:
    """Every number a run of digit groups can be: all its separators thousands marks (one kind, groups of
    three), or its last separator the decimal mark and the others thousands marks of another kind."""
    seps = re.findall(f"[{_SEP}]", run)
    parts = re.split(f"[{_SEP}]", run)
    if not seps:
        return {Decimal(run)}
    out: set[Decimal] = set()
    if len(set(seps)) == 1 and _is_thousands(parts):
        out.add(Decimal("".join(parts)))
    head = parts[:-1]
    if seps[-1] not in seps[:-1] and len(set(seps[:-1])) <= 1 and (len(head) == 1 or _is_thousands(head)):
        out.add(Decimal("".join(head) + "." + parts[-1]))
    return out


def printed_values(text: str) -> set[Decimal]:
    """The numbers a quotation prints, as whole tokens: ``1,548`` is 1548 or 1.548 and is not 548 nor 1;
    ``548.3`` is 548.3 and is not 548; ``1 548`` (a plain space between digits) is none."""
    return {value for run in RUN.finditer(text) for value in _run_values(run.group())}


# The codes of the share-count helpers this module reuses, under its own prefix. Spelled out: the contract
# of the skill checks that each code it lists is written in the module that gives it.
TRANSLATED = {"share_count_no_folder": "own_cash_no_folder",
              "share_count_pdf_of_another_company": "own_cash_pdf_of_another_company",
              "share_count_document_conflict": "own_cash_document_conflict",
              "share_count_pdf_unreadable": "own_cash_pdf_unreadable"}


@contextmanager
def _as_own_cash() -> Iterator[None]:
    """The errors of the share-count helpers this module reuses, under this module's codes."""
    try:
        yield
    except ShareCountError as exc:
        raise OwnCashError(TRANSLATED.get(exc.code, exc.code), str(exc)) from exc  # none else is expected


def _amount_units(amount: str, scale: str) -> Decimal:
    if scale not in SCALES:
        raise OwnCashError("usage", f"--scale is one of {', '.join(SCALES)}, not {scale!r}")
    if not (amount.isascii() and AMOUNT.fullmatch(amount)):
        raise OwnCashError("usage", f"--amount {amount!r} is digits with at most a decimal point "
                                    "(548, 1.2): the separators of thousands are the quotation's business")
    units = Decimal(amount) * SCALES[scale]
    if units <= 0:
        raise OwnCashError("usage", "the amount of own cash is more than 0")
    if units != units.to_integral_value():
        raise OwnCashError("usage", f"{amount} {scale} is not a whole number of currency units")
    return units


def _check_form(fiscal_year: int, page: int, quotes: Sequence[str], reason: str) -> None:
    if not 1 <= len(quotes) <= MAX_QUOTES:
        raise OwnCashError("usage", f"give from 1 to {MAX_QUOTES} quotations (--quote), not {len(quotes)}")
    for quote in quotes:
        if ELLIPSIS.search(quote):
            raise OwnCashError("usage", "a quotation of own cash is whole: no ellipsis")
        if sum(1 for w in quote.split() if re.search(r"[^\W\d_]", w)) < MIN_QUOTE_WORDS:
            raise OwnCashError("usage", f"each quotation needs at least {MIN_QUOTE_WORDS} words, not only "
                                        f"numbers: {quote!r}")
    if page < 1 or fiscal_year < 1900:
        raise OwnCashError("usage", "the page is 1 or more and the fiscal year a year")
    if not reason.strip():
        raise OwnCashError("usage", "an own cash needs a justification (--reason)")


def _whole_figures(quote: str, text: str) -> bool:
    """The quotation is on the page without starting or ending inside a figure the page prints in groups
    (``548 123`` with a narrow no-break space): a quotation that ends in ``548`` there is a cut figure."""
    page = normalise_for_match(GROUP_SPACES.sub(JOINED, text))
    plain = normalise_for_match(quote)
    return occurs([plain], page) or occurs([re.sub(r"(?<=\d) (?=\d)", JOINED, plain)], page)


def _check_page(pdf: Path, page: int, quotes: Sequence[str], printed: str) -> None:
    try:
        has_text = pdf_text.has_text_layer(pdf, page)
        text = pdf_text.page_text(pdf, page) if has_text else ""
    except (pdf_text.TextError, IndexError, ValueError) as exc:
        raise OwnCashError("own_cash_pdf_unreadable",
                           f"page {page} of {pdf.name} cannot be read: {exc}") from exc
    if not has_text:
        raise OwnCashError("own_cash_no_text_layer", f"page {page} of {pdf.name} has no text layer: a "
                                                     "scanned page cannot back an own cash")
    haystack = normalise_for_match(text)
    for quote in quotes:
        if not occurs([normalise_for_match(quote)], haystack):
            raise OwnCashError("own_cash_quote_not_on_page", f"{quote!r} is not on page {page} of "
                                                              f"{pdf.name}: quote the words as the page "
                                                              "prints them")
        if not _whole_figures(quote, text):
            raise OwnCashError("own_cash_amount_not_quoted", f"{quote!r} starts or ends inside a figure the "
                                                             "page prints in groups: quote the whole figure")
    if Decimal(printed) not in {v for quote in quotes for v in printed_values(quote)}:
        raise OwnCashError("own_cash_amount_not_quoted",
                           f"{printed} is not printed in any quotation as a whole figure ({printed} inside "
                           "1,548 or 548.3 does not count, nor a figure split by a plain space): quote the "
                           "sentence or the row of the page that gives it")


def _cross_check(facts: Sequence[Fact], basis_events: Sequence[Any], year: int,
                 amount: Decimal) -> dict[str, Any]:
    """The amount against the cash the EV subtracts that year. More than that is accepted and said."""
    total = liquid(Grid(list(facts), basis_events), year)
    if total.value is None:
        return {"liquid": None, "exceeds_liquid": False}
    return {"liquid": format(total.value, "f"), "exceeds_liquid": amount > total.value}


def _exists(fiscal_year: int) -> OwnCashError:
    return OwnCashError("own_cash_exists", f"there is already an own cash in force for fiscal {fiscal_year}: "
                                           "remove it first (`valor own-cash <company> remove <id>`)")


def add_own_cash(store: Store, *, company_id: str, fiscal_year: int, amount: str, scale: str, pdf: Path,
                 page: int, quotes: Sequence[str], reason: str, facts: Sequence[Fact], today: date,
                 basis_events: Sequence[Any] = (), now: datetime | None = None, url: str | None = None,
                 published: str | None = None, folder: Path | None = None,
                 own_companies: Sequence[str] = (), report: dict[str, str] | None = None) -> OwnCash:
    """Record an own cash after every check above; nothing is written if one fails (a refused command leaves
    no row, no document and no file)."""
    units = _amount_units(amount, scale)
    _check_form(fiscal_year, page, quotes, reason)
    if store.conn.execute("SELECT 1 FROM company WHERE company_id = ?", (company_id,)).fetchone() is None:
        raise OwnCashError("own_cash_unknown_company", f"no company {company_id!r} in the store")
    grid = Grid(list(facts), basis_events)
    if fiscal_year not in grid.years:
        raise OwnCashError("own_cash_year_not_stored", f"fiscal year {fiscal_year} is not stored for this "
                                                       f"company (stored: {', '.join(map(str, grid.years))})")
    if not any(grid.v(line, fiscal_year).value is not None for line in client_funds_lines()):
        raise OwnCashError("own_cash_no_client_funds", f"the company has no client funds in fiscal "
                                                       f"{fiscal_year}: it has no own cash to split")
    if store.conn.execute("SELECT 1 FROM own_cash WHERE company_id = ? AND fiscal_year = ? "
                          "AND removed_at IS NULL", (company_id, fiscal_year)).fetchone():
        raise _exists(fiscal_year)  # before any document is written: the unique index stays the net of a race
    _check_page(pdf, page, quotes, amount)
    reference = _cross_check(facts, basis_events, fiscal_year, units)
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    digest = sha256_file(pdf)
    address = redact_url_secrets(url, allow=BENIGN_PARAMETERS) if url else None
    with _as_own_cash():
        kept = (_stored_document(store, digest, address, published, {company_id, *own_companies})
                if url else None)
        document = (_document(pdf, digest, company_id, address, published, folder, today)
                    if address and not kept else None)
    try:
        with store.atomic() as db:
            if document is not None:
                store.upsert_document(document)
            cur = db.execute(
                """INSERT INTO own_cash (company_id, fiscal_year, amount, printed, scale, pdf_sha256,
                       pdf_path, pdf_page, quotes, reason, reference, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (company_id, fiscal_year, format(units, "f"), amount, scale, digest, str(pdf.resolve()), page,
                 json.dumps([" ".join(q.split()) for q in quotes], ensure_ascii=False), reason.strip(),
                 json.dumps(reference, sort_keys=True), stamp))
    except sqlite3.IntegrityError as exc:
        raise _exists(fiscal_year) from exc
    assert cur.lastrowid is not None
    if report is not None and url:
        report["document"] = "already stored" if kept else "stored"
    return _get(store, cur.lastrowid)


def _row(row: sqlite3.Row) -> OwnCash:
    data = dict(row)
    return OwnCash(**{**data, "amount": Decimal(data["amount"]), "quotes": tuple(json.loads(data["quotes"])),
                      "reference": json.loads(data["reference"])})


def _get(store: Store, own_id: int) -> OwnCash:
    return _row(store.conn.execute("SELECT * FROM own_cash WHERE id = ?", (own_id,)).fetchone())


def remove_own_cash(store: Store, company_id: str, own_id: int, *, now: datetime | None = None) -> OwnCash:
    found = store.conn.execute("SELECT * FROM own_cash WHERE id = ? AND company_id = ?",
                               (own_id, company_id)).fetchone()
    if found is None or found["removed_at"] is not None:
        raise OwnCashError("own_cash_not_found", f"no own cash {own_id} in force for this company")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.transaction() as db:
        db.execute("UPDATE own_cash SET removed_at = ? WHERE id = ? AND removed_at IS NULL", (stamp, own_id))
    return _get(store, own_id)


def own_cash_for(store: Store, company_id: str, *, include_removed: bool = False) -> list[OwnCash]:
    sql = "SELECT * FROM own_cash WHERE company_id = ?"
    if not include_removed:
        sql += " AND removed_at IS NULL"
    return [_row(r) for r in store.conn.execute(sql + " ORDER BY fiscal_year, id", (company_id,))]


def with_own_cash(company: Company, rows: Sequence[OwnCash]) -> Company:
    """The company with its own cash by fiscal year in ``detail.own_cash`` (nothing when there is none)."""
    if not rows:
        return company
    entries = {str(r.fiscal_year): {
        "id": r.id, "amount": format(r.amount, "f"), "printed": r.printed, "scale": r.scale,
        "pdf_sha256": r.pdf_sha256, "pdf_page": r.pdf_page,
        "exceeds_liquid": bool(r.reference.get("exceeds_liquid"))} for r in rows}
    return replace(company, detail={**(company.detail or {}), "own_cash": entries})
```

`_check_page` recibe solo lo que usa (`printed` es el texto del importe: `Decimal(printed)` no falla porque `_amount_units` ya validó el formato). Las reglas de `ruff` (E F I B UP, 110 columnas) gobiernan la forma de todo bloque de este plan; el código de arriba ya las cumple.

- [ ] **Step 4: Pasan, y la suite entera con `ruff`**

```bash
.venv/bin/python -m pytest -q tests/test_store_v7.py tests/test_owncash.py tests/test_store.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```
Otras pruebas que fijan `6` migraciones (`grep -rn "schema_version\|MIGRATIONS" tests/ | grep -v test_store`): se actualizan a `7` en esta tarea.

- [ ] **Step 5: Mutaciones (`p8-7`)**

```toml
[[mutation]]
task = "p8-7"
file = "src/valor/owncash.py"
old = '''RUN = re.compile(rf"(?<![\w\-{_SEP}])(?<!\d )\d+'''
new = '''RUN = re.compile(rf"(?<![\w\-{_SEP}])\d+'''
tests = ["tests/test_owncash.py"]
note = "a plain space between digits no longer hides the figure"

[[mutation]]
task = "p8-7"
file = "src/valor/owncash.py"
old = '''    return 1 <= len(parts[0]) <= 3 and all(len(p) == 3 for p in parts[1:])'''
new = '''    return 1 <= len(parts[0]) <= 3 and all(len(p) >= 1 for p in parts[1:])'''
tests = ["tests/test_owncash.py"]
note = "any group after a separator counts as thousands"

[[mutation]]
task = "p8-7"
file = "src/valor/owncash.py"
old = '''    return {"liquid": format(total.value, "f"), "exceeds_liquid": amount > total.value}'''
new = '''    return {"liquid": format(total.value, "f"), "exceeds_liquid": amount >= total.value}'''
tests = ["tests/test_owncash.py"]
note = "an amount equal to the cash counts as above it"

[[mutation]]
task = "p8-7"
file = "src/valor/owncash.py"
old = '''    if not any(grid.v(line, fiscal_year).value is not None for line in client_funds_lines()):'''
new = '''    if any(grid.v(line, fiscal_year).value is not None for line in client_funds_lines()):'''
tests = ["tests/test_owncash.py"]
note = "the client-funds check is inverted"

[[mutation]]
task = "p8-7"
file = "src/valor/owncash.py"
old = '''    if fiscal_year not in grid.years:'''
new = '''    if fiscal_year < 1900:'''
tests = ["tests/test_owncash.py"]
note = "a fiscal year that is not stored is accepted"

[[mutation]]
task = "p8-7"
file = "src/valor/owncash.py"
old = '''    found = store.conn.execute("SELECT * FROM own_cash WHERE id = ? AND company_id = ?",
                               (own_id, company_id)).fetchone()'''
new = '''    found = store.conn.execute("SELECT * FROM own_cash WHERE id = ?", (own_id,)).fetchone()'''
tests = ["tests/test_owncash.py"]
note = "remove ignores the company of the id"

[[mutation]]
task = "p8-7"
file = "src/valor/store.py"
old = '''CREATE UNIQUE INDEX IF NOT EXISTS own_cash_active ON own_cash (company_id, fiscal_year)
    WHERE removed_at IS NULL;'''
new = '''CREATE UNIQUE INDEX IF NOT EXISTS own_cash_active ON own_cash (company_id, fiscal_year);'''
tests = ["tests/test_store_v7.py", "tests/test_owncash.py"]
note = "a removed own cash still blocks the next one"

[[mutation]]
task = "p8-7"
file = "src/valor/owncash.py"
old = '''    if Decimal(printed) not in {v for quote in quotes for v in printed_values(quote)}:'''
new = '''    if Decimal(printed) not in {v for quote in quotes for v in printed_values(quote)} and False:'''
tests = ["tests/test_owncash.py"]
note = "the amount is never checked against the quotations"

[[mutation]]
task = "p8-7"
file = "src/valor/owncash.py"
old = '''        if not _whole_figures(quote, text):'''
new = '''        if False:'''
tests = ["tests/test_owncash.py"]
note = "a quotation may start or end inside a figure printed in groups"

[[mutation]]
task = "p8-7"
file = "src/valor/owncash.py"
old = '''    if store.conn.execute("SELECT 1 FROM own_cash WHERE company_id = ? AND fiscal_year = ? "
                          "AND removed_at IS NULL", (company_id, fiscal_year)).fetchone():'''
new = '''    if False:'''
tests = ["tests/test_owncash.py"]
note = "a refused second own cash writes its document before the index refuses it"
```
```bash
.venv/bin/python tools/mutate.py --task p8-7
```
Esperado: `→ 10 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(store): schema 7 and the own-cash module that records and checks it" -m "$TRAILERS"
```

---

### Task 8: La orden `valor own-cash`

La orden de escritura que usa `owncash.py`. Ninguna cifra cambia todavía (eso es la Task 9): después de esta tarea el motor sabe registrar y quitar una caja propia y la lista en `valor gaps`.

**Decisiones de la tarea.**
1. Forma de la orden, literal de la spec: `valor own-cash TICKER --fiscal-year Y --amount N --scale {units,thousands,millions,billions} --pdf FILE --page P --quote "…" [--quote …] --reason "…" [--url U --published D]`, y `valor own-cash TICKER remove ID` (con el ticker: el id se comprueba contra la empresa).
2. `--scale` no usa `choices=` de `argparse` (saldría con código 2 y sin JSON): la valida el módulo y da `{"error": "usage"}`, como el resto de opciones.
3. Una orden de escritura sin paso de aprobación, igual que `share-count`. No está en `READ_ONLY_COMMANDS`, así que el servidor MCP (que solo lee) no la expone: se fija con una prueba que lee la lista real de herramientas.
4. `valor gaps` gana la clave `own_cash`: todas las cajas propias de la empresa, también las quitadas (`removed_at`), como `share_counts`. Es lo que lee la skill para saber si ya hay una.
5. El mensaje `next` de un registro dice cuándo entra en vigor y cómo deshacerlo; el de una baja, que la siguiente corrida ya no la usa.
6. `_analysable` (que añade la caja propia a la empresa para el cálculo) se cambia en la Task 9, donde hay algo que probar con ella.

**Files**
- Modify: `src/valor/cli.py` (import, `OWN_CASH_USAGE`, `cmd_own_cash`, el analizador, `cmd_gaps`), `tests/test_mcp_server.py` (el conjunto `WRITES`)
- Create: `tests/test_own_cash_cli.py`
- Modify: `tools/mutations.toml`

**Interfaces**
- Consumes: `owncash.add_own_cash`, `remove_own_cash`, `own_cash_for`, `OwnCashError`; `cli._resolve_stored`, `_facts`, `_count_pdf_origin`, `_linked`.
- Produces: `cli.cmd_own_cash(ctx, args)`, `cli.OWN_CASH_USAGE: str`; `valor gaps` con la clave `own_cash: list[dict]`.
- Salida de un registro: `{id, fiscal_year, amount, printed, scale, pdf_sha256, pdf_path, pdf_page, quotes, reason, cross_check, [document], next}`. Salida de una baja: lo mismo con `removed_at` y otro `next`.

- [ ] **Step 1: Pruebas que fallan**

`tests/test_own_cash_cli.py`:

```python
import io
import json
from contextlib import redirect_stdout
from datetime import UTC, datetime

import pytest
from pdf_support import make_pdf
from test_owncash import GOOD, LEI, PAGE, facts

import valor.quote as market
from valor.cli import READ_ONLY_COMMANDS, main
from valor.model import Source
from valor.store import Company, Store


@pytest.fixture
def world(tmp_path, monkeypatch):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Acme N.V.", ticker="ACM", currency="EUR",
                             detail={"source": Source.ESEF_XBRL.value}))
    s.replace_facts(LEI, Source.ESEF_XBRL, facts())
    s.close()
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 11, 19, 10, 0, tzinfo=UTC))
    return {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}, make_pdf(tmp_path / "annual.pdf", [PAGE])


def run(env, *argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(list(argv), env=env)
    return code, json.loads(out.getvalue())


def record(env, pdf, **changes):
    g = GOOD | changes
    argv = ["own-cash", "ACM", "--fiscal-year", str(g["fiscal_year"]), "--amount", g["amount"],
            "--scale", g["scale"], "--pdf", str(pdf), "--page", str(g["page"]), "--reason", g["reason"]]
    for quote in g["quotes"]:
        argv += ["--quote", quote]
    return run(env, *argv)


def test_own_cash_records_the_figure_and_says_how_to_undo_it(world):
    env, pdf = world
    code, out = record(env, pdf)
    assert code == 0, out
    assert out["amount"] == "548000000" and out["fiscal_year"] == 2026
    assert out["cross_check"]["exceeds_liquid"] is False
    assert f"valor own-cash ACM remove {out['id']}" in out["next"]
    assert "next `valor metrics` or `valor report-tables`" in out["next"]


@pytest.mark.parametrize(("changes", "code"), [
    ({"quotes": ["Own cash excluding restricted cash for clients 549"]}, "own_cash_quote_not_on_page"),
    ({"quotes": ["Cash held at the registrar and agents 1,548"]}, "own_cash_amount_not_quoted"),
    ({"fiscal_year": 2020}, "own_cash_year_not_stored"),
    ({"scale": "lakhs"}, "usage"),
    ({"amount": "5,48"}, "usage"),
])
def test_own_cash_errors_are_the_codes_of_the_module_and_leave_the_store_untouched(world, changes, code):
    env, pdf = world
    assert record(env, pdf, **changes)[1]["error"] == code
    assert run(env, "gaps", "ACM")[1]["own_cash"] == []


def test_a_company_without_client_funds_is_refused(tmp_path, monkeypatch):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Acme N.V.", ticker="ACM", currency="EUR",
                             detail={"source": Source.ESEF_XBRL.value}))
    s.replace_facts(LEI, Source.ESEF_XBRL, facts(client_funds_assets=None))
    s.close()
    env = {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}
    assert record(env, make_pdf(tmp_path / "a.pdf", [PAGE]))[1]["error"] == "own_cash_no_client_funds"


def test_missing_options_are_a_usage_error_that_prints_the_form(world):
    env, _ = world
    code, out = run(env, "own-cash", "ACM", "--fiscal-year", "2026")
    assert code == 1 and out["error"] == "usage"
    assert "valor own-cash <company> --fiscal-year" in out["message"]


def test_remove_needs_the_id_of_that_company_and_a_number(world):
    env, pdf = world
    ident = record(env, pdf)[1]["id"]
    assert run(env, "own-cash", "ACM", "remove", "x")[1]["error"] == "usage"
    assert run(env, "own-cash", "ACM", "remove", str(ident + 5))[1]["error"] == "own_cash_not_found"
    code, out = run(env, "own-cash", "ACM", "remove", str(ident))
    assert code == 0 and out["removed_at"] and "no longer uses it" in out["next"]
    assert run(env, "own-cash", "ACM", "remove", str(ident))[1]["error"] == "own_cash_not_found"
    assert record(env, pdf)[0] == 0  # the year is free again


def test_gaps_lists_every_own_cash_with_its_removal(world):
    env, pdf = world
    first = record(env, pdf)[1]["id"]
    run(env, "own-cash", "ACM", "remove", str(first))
    second = record(env, pdf)[1]["id"]
    listed = run(env, "gaps", "ACM")[1]["own_cash"]
    assert [(e["id"], e["removed_at"] is None) for e in listed] == [(first, False), (second, True)]


def test_the_pdf_is_stored_with_its_address_when_one_is_given(world):
    env, pdf = world
    out = run(
        env, "own-cash", "ACM", "--fiscal-year", "2026", "--amount", "548", "--scale", "millions", "--pdf",
        str(pdf), "--page", "1", "--quote", GOOD["quotes"][0], "--reason", GOOD["reason"], "--url",
        "https://example.com/r.pdf", "--published", "2026-10-29")[1]
    assert out["document"] == "stored"


def test_published_without_url_is_a_usage_error(world):
    env, pdf = world
    code, out = run(env, "own-cash", "ACM", "--fiscal-year", "2026", "--amount", "548", "--scale", "millions",
                    "--pdf", str(pdf), "--page", "1", "--quote", GOOD["quotes"][0], "--reason", "r",
                    "--published", "2026-10-29")
    assert code == 1 and out["error"] == "usage"


def test_own_cash_is_not_a_read_command():
    assert "own-cash" not in READ_ONLY_COMMANDS
```
En `tests/test_mcp_server.py`, el conjunto `WRITES` (hoy en dos líneas, y con la nueva entrada la primera pasaría de 110 columnas) pasa a

```python
WRITES = {"fetch", "override", "pdf_import", "basis_reading", "share_count", "own_cash", "quote", "fx",
          "snapshot", "interrogation", "audit_copy", "pdf_fetch", "render_pdf"}
```
(la prueba `assert not names & WRITES` fija que la herramienta no existe; la fila `p8-8` que añade `"own-cash"` a `READ_ONLY_COMMANDS` es la que hace que `test_own_cash_is_not_a_read_command` pueda fallar).

- [ ] **Step 2: Correrlas y ver que fallan**

```bash
.venv/bin/python -m pytest -q tests/test_own_cash_cli.py 2>&1 | tail -6
```
Esperado: `argument command: invalid choice: 'own-cash'` (código 2, sin JSON).

- [ ] **Step 3: Implementar**

En `cli.py`, importar `from valor.owncash import OwnCashError, add_own_cash, own_cash_for, remove_own_cash` justo después del bloque `from valor.overrides import (…)` y antes de `from valor.pdf import fetch as pdf_fetch` (es donde `ruff` lo quiere); debajo de `cmd_share_count`:

```python
OWN_CASH_USAGE = ('usage: valor own-cash <company> --fiscal-year <Y> --amount <N> --scale '
                  '{units,thousands,millions,billions} --pdf <path> --page <N> --quote "<text>" '
                  '[--quote ...] --reason "<text>" [--url <address> [--published YYYY-MM-DD]]; '
                  'or: valor own-cash <company> remove <id>')


def cmd_own_cash(ctx: Context, args: argparse.Namespace) -> None:
    """Write command: record the part of a client-funds company's cash that is its own, as the company
    states it in a published annual report (every quotation is checked against the PDF page), or remove one.
    No approval step, like a share count."""
    rest = args.rest
    try:
        if len(rest) == 3 and rest[1] == "remove":
            if not (rest[2].isascii() and rest[2].isdecimal() and len(rest[2]) <= 18):
                raise CliError("usage", OWN_CASH_USAGE)
            company = _resolve_stored(ctx, rest[0])
            removed = remove_own_cash(ctx.store, company.company_id, int(rest[2]))
            _emit({**removed.as_entry(), "removed_at": removed.removed_at,
                   "next": "removed; the next `valor metrics` or `valor report-tables` no longer uses it"})
            return
        given = (args.fiscal_year, args.amount, args.scale, args.pdf, args.page, args.quote, args.reason)
        if len(rest) != 1 or any(v is None for v in given):
            raise CliError("usage", OWN_CASH_USAGE)
        company = _resolve_stored(ctx, rest[0])
        today = market.now().astimezone(market.EXCHANGE_TZ).date()
        url, published = _count_pdf_origin(args.url, args.published, today)
        other = _linked(ctx, company)
        report: dict[str, str] = {}
        created = add_own_cash(
            ctx.store, company_id=company.company_id, fiscal_year=args.fiscal_year, amount=args.amount,
            scale=args.scale, pdf=Path(args.pdf), page=args.page, quotes=args.quote, reason=args.reason,
            facts=_facts(ctx, company), today=today,
            basis_events=(company.detail or {}).get("basis_events", ()), url=url, published=published,
            folder=ctx.config.docs_dir / "pdf",
            own_companies=[other.company_id] if other is not None else [], report=report)
    except OwnCashError as exc:
        raise CliError(exc.code, str(exc)) from exc
    ref = company.ticker or company.company_id
    _emit({**created.as_entry(), **report,
           "next": "recorded; it takes effect at the next `valor metrics` or `valor report-tables`; undo "
                   f"with `valor own-cash {ref} remove {created.id}`"})
```
El analizador, tras el de `share-count`:

```python
    s = sub.add_parser("own-cash", help="record the part of a client-funds company's cash that is its "
                                        "own, read in a published annual report (PDF page and quotations), "
                                        "or `own-cash <company> remove <id>`")
    s.add_argument("rest", nargs="+")
    s.add_argument("--fiscal-year", type=int, help="the fiscal year the figure is of")
    s.add_argument("--amount", help="the amount as the report prints it, in the scale (548, 1.2): digits "
                                    "and at most a decimal point; a figure the page splits with a plain "
                                    "space (1 548) cannot be quoted: quote a sentence that writes it whole")
    s.add_argument("--scale", help="units, thousands, millions or billions")
    s.add_argument("--pdf", help="the annual report, a PDF with a text layer")
    s.add_argument("--page", type=int, help="the page of the PDF that prints the figure")
    s.add_argument("--quote", action="append", help="a passage of the page that prints it; repeat for each "
                                                      "(1 to 3)")
    s.add_argument("--reason", help="why this is the company's own cash")
    s.add_argument("--url", help="the address the PDF came from (http or https): stored with its text")
    s.add_argument("--published", help="the date the report was published, YYYY-MM-DD (with --url)")
    s.set_defaults(func=cmd_own_cash)
```
`cmd_gaps`: tras `"share_counts"` añadir

```python
        "own_cash": [c.as_entry() | {"removed_at": c.removed_at} for c in own_cash_for(
            ctx.store, company.company_id, include_removed=True)],
```

- [ ] **Step 4: Pasan, y la suite entera con `ruff`**

```bash
.venv/bin/python -m pytest -q tests/test_own_cash_cli.py tests/test_mcp_server.py tests/test_skill_contract.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```
Si una prueba de `valor gaps` fija el conjunto exacto de claves de la salida, gana `own_cash`.

- [ ] **Step 5: Mutaciones (`p8-8`)**

```toml
[[mutation]]
task = "p8-8"
file = "src/valor/cli.py"
old = '''            removed = remove_own_cash(ctx.store, company.company_id, int(rest[2]))'''
new = '''            removed = remove_own_cash(ctx.store, "", int(rest[2]))'''
tests = ["tests/test_own_cash_cli.py"]
note = "remove forgets the company"

[[mutation]]
task = "p8-8"
file = "src/valor/cli.py"
old = '''        if len(rest) != 1 or any(v is None for v in given):
            raise CliError("usage", OWN_CASH_USAGE)'''
new = '''        if len(rest) != 1:
            raise CliError("usage", OWN_CASH_USAGE)'''
tests = ["tests/test_own_cash_cli.py"]
note = "a missing option is no longer a usage error"

[[mutation]]
task = "p8-8"
file = "src/valor/cli.py"
old = '''        "own_cash": [c.as_entry() | {"removed_at": c.removed_at} for c in own_cash_for(
            ctx.store, company.company_id, include_removed=True)],'''
new = '''        "own_cash": [c.as_entry() | {"removed_at": c.removed_at} for c in own_cash_for(
            ctx.store, company.company_id)],'''
tests = ["tests/test_own_cash_cli.py"]
note = "gaps hides the removed ones"

[[mutation]]
task = "p8-8"
file = "src/valor/cli.py"
old = '''                   f"with `valor own-cash {ref} remove {created.id}`"})'''
new = '''                   f"with `valor own-cash remove {created.id}`"})'''
tests = ["tests/test_own_cash_cli.py"]
note = "the undo hint forgets the company"

[[mutation]]
task = "p8-8"
file = "src/valor/cli.py"
old = '''            if not (rest[2].isascii() and rest[2].isdecimal() and len(rest[2]) <= 18):
                raise CliError("usage", OWN_CASH_USAGE)'''
new = '''            if not rest[2]:
                raise CliError("usage", OWN_CASH_USAGE)'''
tests = ["tests/test_own_cash_cli.py"]
note = "remove accepts an id that is not a number"

[[mutation]]
task = "p8-8"
file = "src/valor/cli.py"
old = '''                      "report-tables", "render-note", "check-note")'''
new = '''                      "report-tables", "render-note", "check-note", "own-cash")'''
tests = ["tests/test_own_cash_cli.py"]
note = "the MCP server would expose the write command"
```
```bash
.venv/bin/python tools/mutate.py --task p8-8
```
Esperado: `→ 6 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(cli): valor own-cash records and removes a client-funds company's own cash" -m "$TRAILERS"
```

---

### Task 9: La segunda base en el motor (caja propia en la deuda neta, el VE y las rentabilidades)

Con la caja propia guardada (Task 7) y la orden que la registra (Task 8), el motor calcula la segunda base. Solo cuando hay un registro: sin él, la salida de `valor metrics` es idéntica byte a byte a la de hoy.

**Decisiones de la tarea.**
1. **La caja propia sustituye a toda la caja, no se suma a nada.** `net_debt_own_cash = deuda financiera − caja propia` y los dos VE restan la caja propia donde hoy restan `liquid`. Comprobado a mano con Pluxee (con el `st_debt` de 137 M del override de la nota congelada): 1.226 − 548 = 678 M; 678 / 295 (EBIT) = 2,298 → «2,3x». Sin el override el motor da 541 M (1,83x): no es un fallo de esta tarea sino de ese hueco (`unknowns` lo dice).
2. **La cifra de la caja propia** (`blocks.own_cash`) es un `Val` con estado `PDF_CHECKED_PARTIAL` (marca `P½`), bandera J y la nota `own_cash` (más `own_cash_exceeds_liquid` si el registro lo trae). No lleva `inputs` ni `detail` de la fuente: el id del registro y la página van en `detail` para quien los quiera ver.
3. **Un año sin registro es un hueco que lo dice** con el motivo propio `own_cash_not_recorded` (estado `MISSING`), nunca la primera base. Las funciones de la deuda neta lo devuelven con ese motivo tal cual (sin pasar por `calc`, que lo envolvería en `missing_input:…`). El motivo está en `PLAIN_ABSENCE` y en el registro de motivos.
4. **Las claves nuevas solo salen con registro**: `series.solidity.net_debt_own_cash` y `net_debt_own_cash_ebit` (por cada año mostrado) y `market.own_cash`, solo si el último año guardado tiene registro (el VE es del balance de hoy). Claves de `market.own_cash`: `fiscal_year`, `entry` (el registro tal como lo lee la empresa), `cash` (la cifra), `ev` (`adjusted`, `conservative`), `ratios` (`ev_ebit`) y `yields` (cuatro, solo de la ventana `last5`). Todo vive bajo `market.own_cash`, así que ningún bucle sobre `market["ev"]` o `market["yields"]` cambia.
5. **Las cuatro rentabilidades**: `fcf_yield_adjusted_own_cash_last5` (FCF normalizado / VE ajustado), `fcf_yield_conservative_own_cash_last5` (FCF antes de arrendamientos / VE conservador), `fcf_simple_yield_adjusted_own_cash_last5` y `fcf_simple_yield_conservative_own_cash_last5` (los FCF simples de la Task 1 sobre los mismos VE). Con la cifra de Pluxee el FCF normalizado no existe (la historia no alcanza para el capex de mantenimiento) y las dos simples sí: es el caso que la cascada de la Task 5 cubre.
6. **`valor metrics` y todo lo que pasa por `_analysable` lee la caja propia** (`compare` también, para los pares): `_analysable` la pone en `company.detail["own_cash"]` con `with_own_cash`. `analyse` solo lee ese diccionario.
7. **La salida sin registro no cambia**: una prueba de caracterización con Apple (datos de `tests/golden/AAPL`) compara el resumen criptográfico de la salida de `analyse` antes y después. El hash se toma en el paso 1, con el árbol tal como lo deja la Task 8.

**Files**
- Modify: `src/valor/metrics/blocks.py`, `src/valor/metrics/ratios.py`, `src/valor/metrics/market.py`, `src/valor/analysis.py`, `src/valor/cli.py` (`_analysable`), `src/valor/reasons.py` (tres familias y cinco nombres), `src/valor/report.py` (`PLAIN_ABSENCE`)
- Create: `tests/test_own_cash_metrics.py`, `tests/test_analysis_own_cash.py`
- Modify: `tests/test_own_cash_cli.py` (una prueba), `tools/mutations.toml`

**Interfaces**
- Consumes: `OwnCash`/`with_own_cash` (Task 7: `company.detail["own_cash"] = {"<año>": {"id", "amount", "printed", "scale", "pdf_sha256", "pdf_page", "exceeds_liquid"}}`, con `amount` en la unidad de la moneda como texto), `Grid`, `calc`, `missing`, `Market`, `fcf_yield`, `ev_ebit`, `norm`/`simple` de `analyse` (Task 1).
- Produces (en `valor.metrics.blocks`): `OWN_CASH_NOT_RECORDED = "own_cash_not_recorded"`, `OWN_CASH_NOTE = "own_cash"`, `OWN_CASH_EXCEEDS_NOTE = "own_cash_exceeds_liquid"`, `own_cash(entries: Mapping[str, Mapping[str, Any]], y: int) -> Val`, `net_debt_own_cash(g: Grid, y: int, entries) -> Val`.
- Produces (en `valor.metrics.ratios`): `net_debt_own_cash_ebit(g: Grid, y: int, entries) -> Val`.
- Produces (en `valor.metrics.market`): `adjusted_ev_own_cash(g, y, m, entries) -> Val`, `conservative_ev_own_cash(g, y, m, entries) -> Val`.
- Produces (en `valor.analysis`): `_own_cash_market(g, last, m, own, norm, simple) -> dict | None`; las claves de salida de la decisión 4.

- [ ] **Step 1: La prueba de caracterización de Apple y las pruebas que fallan**

Primero, con el árbol tal como lo deja la Task 8, `tests/test_analysis_own_cash.py` con solo la parte de Apple. El hash de la salida actual no se conoce de antemano: la primera corrida falla enseñándolo y se pega.

```python
"""The second basis in ``analyse``: its keys, its numbers on Pluxee by hand, and that nothing else moves."""

import hashlib
import json
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from golden_support import fetch_and_read, golden_cache, stored_company, stored_facts
from test_analysis import company, run
from test_pluxee_golden import FLOAT, OFFICIAL, QUOTE, M, Pluxee

from valor.analysis import analyse
from valor.fx import FxBook
from valor.store import QuoteRow

D = Decimal
# The digest of Apple's whole analysis (no own cash), taken before this task touched anything.
APPLE_DIGEST = "paste the digest the first run prints"


def test_without_own_cash_the_analysis_is_what_it_was(capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    firm = stored_company(tmp_path, "sec:0000320193")
    quote = QuoteRow(firm.company_id, "2024-01-02T10:00:00", "agreed", D("100"), "USD", "2023-12-31", None,
                     {"reason": None})
    out = analyse(firm, stored_facts(tmp_path, firm.company_id), quote, FxBook({}), today=date(2024, 1, 2))
    out.pop("fetched_on")  # the day of the capture, not a figure
    digest = hashlib.sha256(json.dumps(out, default=str).encode()).hexdigest()
    assert digest == APPLE_DIGEST, digest
```
Correr: `VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q tests/test_analysis_own_cash.py -k without_own_cash 2>&1 | tail -8`. Falla en la última línea con `AssertionError: <64 hex>`: ese es el hash **antes** de tocar nada. Se pega en `APPLE_DIGEST` y la prueba pasa. (Si falla por `fetched_on` ausente, la clave no existe en la salida: quitar el `pop`.)

Después, el resto del fichero. Añadir a `tests/test_analysis_own_cash.py`:

```python
ENTRY = {"id": 4, "amount": "30", "printed": "30", "scale": "units", "pdf_sha256": "ab" * 32,
         "pdf_page": 3, "exceeds_liquid": False}
YIELDS = {"fcf_yield_adjusted_own_cash_last5", "fcf_yield_conservative_own_cash_last5",
          "fcf_simple_yield_adjusted_own_cash_last5", "fcf_simple_yield_conservative_own_cash_last5"}


def close(a, b):
    assert abs(D(a) - D(b)) < D("1e-9"), (a, b)


def test_a_company_with_no_own_cash_gets_no_second_basis():
    out = run()
    assert not [k for k in out["series"]["solidity"] if "own_cash" in k]
    assert "own_cash" not in out["market"]


def test_the_net_debt_on_own_cash_is_the_debt_less_it_and_only_where_it_was_recorded():
    out = run(company=company(own_cash={"2023": ENTRY}))
    solidity = out["series"]["solidity"]
    debt, cover = solidity["net_debt_own_cash"], solidity["net_debt_own_cash_ebit"]
    assert D(debt["2023"]["value"]) == 70 and debt["2023"]["mark"] == "P½J"  # 100 of debt less 30
    close(D(cover["2023"]["value"]) * 50, D(solidity["net_debt_ebit"]["2023"]["value"]) * 70)  # same EBIT
    for year in ("2014", "2022"):
        for cells in (debt, cover):
            assert cells[year]["value"] is None and cells[year]["reason"] == "own_cash_not_recorded"
            assert cells[year]["status"] == "missing"
    assert D(solidity["net_debt"]["2023"]["value"]) == 50  # the first basis, untouched


def test_the_second_basis_is_given_for_the_years_shown_only():
    out = run(years=3, company=company(own_cash={"2023": ENTRY}))
    assert set(out["series"]["solidity"]["net_debt_own_cash"]) == {"2021", "2022", "2023"}


def test_the_market_block_on_own_cash_is_the_last_year_and_has_its_four_yields():
    out = run(company=company(own_cash={"2023": ENTRY}))
    block, market = out["market"]["own_cash"], out["market"]
    assert block["fiscal_year"] == 2023 and block["entry"]["id"] == 4
    assert D(block["cash"]["value"]) == 30 and block["cash"]["mark"] == "P½J"
    adjusted = block["ev"]["adjusted"]
    assert D(adjusted["value"]) == 1070  # 1,000 of market cap + 100 of debt - 30 (the first basis: 1,050)
    assert adjusted["mark"].startswith("Q") and "own_cash" in adjusted["notes"]
    close(D(block["ratios"]["ev_ebit"]["value"]) * 1050, D(market["ratios"]["ev_ebit"]["value"]) * 1070)
    assert set(block["yields"]) == YIELDS
    close(D(block["yields"]["fcf_yield_adjusted_own_cash_last5"]["value"]) * 1070,
          D(market["yields"]["fcf_yield_adjusted_last5"]["value"]) * 1050)
    assert D(market["ev"]["adjusted"]["value"]) == 1050  # the first basis is still there, unchanged


def test_a_record_of_an_older_year_gives_the_cell_but_not_the_market_block():
    out = run(company=company(own_cash={"2022": ENTRY}))
    cells = out["series"]["solidity"]["net_debt_own_cash"]
    assert D(cells["2022"]["value"]) == 70 and cells["2023"]["reason"] == "own_cash_not_recorded"
    assert "own_cash" not in out["market"]


def test_a_record_the_report_could_not_back_carries_the_note_that_says_so():
    out = run(company=company(own_cash={"2023": ENTRY | {"exceeds_liquid": True}}))
    assert out["market"]["own_cash"]["cash"]["notes"] == ["own_cash", "own_cash_exceeds_liquid"]
    assert "own_cash_exceeds_liquid" in out["series"]["solidity"]["net_debt_own_cash"]["2023"]["notes"]


# ---- Pluxee, by hand from the frozen ESEF reports ------------------------------------------------
ST_DEBT = ["override", "PLX", "plx:CurrentBorrowingsAndFinancialDebts", "st_debt", "--from", "2026-08-31",
           "--to", "2026-08-31", "--reason", "current borrowings: the short-term debt of the balance sheet"]
PLX_OWN = {"2026": {"id": 1, "amount": "548000000", "printed": "548", "scale": "millions",
                    "pdf_sha256": "ab" * 32, "pdf_page": 4, "exceeds_liquid": False}}


@pytest.fixture(scope="module")
def pluxee_full(tmp_path_factory):
    return Pluxee(tmp_path_factory.mktemp("pluxee-own-cash"), [*FLOAT, ST_DEBT])


def test_pluxee_on_own_cash_by_hand(pluxee_full):
    # 2026 (millions of euros, frozen ESEF): st_debt 137 (override) + lt_debt 1,089 = 1,226 of financial debt;
    # EBIT 295; own cash 548 (the figure of the annual report's page, here a stand-in); market cap
    # 137,640,289 shares x 20 = 2,752.805780; minorities 104; no temporary equity; total liabilities
    # 5,938; obligations to clients 3,906; FCF simple 312 / 397 / 324 (2024 to 2026), before leases
    # 322 / 410 / 340 (the lease principal of those years: 10 / 13 / 16).
    company_ = replace(pluxee_full.company, detail={
        **(pluxee_full.company.detail or {}), "official_count": OFFICIAL, "own_cash": PLX_OWN})
    out = analyse(company_, pluxee_full.all_facts, QUOTE, FxBook({}), today=date(2026, 11, 19))
    solidity = out["series"]["solidity"]
    assert D(solidity["net_debt_own_cash"]["2026"]["value"]) == 678 * M  # 1,226 - 548
    assert solidity["net_debt_own_cash"]["2026"]["mark"] == "P½J"
    cover = D(solidity["net_debt_own_cash_ebit"]["2026"]["value"])
    assert cover.quantize(D("0.0001")) == D("2.2983")  # 678 / 295
    assert solidity["net_debt_own_cash"]["2025"]["reason"] == "own_cash_not_recorded"
    assert D(solidity["net_debt"]["2026"]["value"]) == -80 * M  # first basis: 1,226 - 1,306, all its cash
    block = out["market"]["own_cash"]
    assert D(block["ev"]["adjusted"]["value"]) == D("3534805780")  # 2,752.805780 + 1,226 + 104 - 548
    conservative = D(block["ev"]["conservative"]["value"])
    assert conservative == D("4340805780")  # 2,752.805780 + 5,938 - 3,906 + 104 - 548
    assert block["ev"]["adjusted"]["mark"] == "QP½J"
    assert D(block["ratios"]["ev_ebit"]["value"]).quantize(D("0.0001")) == D("11.9824")  # 3,534.805780 / 295
    yields = block["yields"]
    assert yields["fcf_yield_adjusted_own_cash_last5"]["value"] is None  # no maintenance capex to build it
    simple = D(yields["fcf_simple_yield_adjusted_own_cash_last5"]["value"])
    assert simple.quantize(D("0.000001")) == D("0.097412")  # (312 + 397 + 324) / 3 = 344.333 over 3,534.806
    before = D(yields["fcf_simple_yield_conservative_own_cash_last5"]["value"])
    assert before.quantize(D("0.000001")) == D("0.082320")  # (322 + 410 + 340) / 3 = 357.333 over 4,340.806
    assert D(out["market"]["ev"]["adjusted"]["value"]) == D("2776805780")  # the first basis did not move
```

`tests/test_own_cash_metrics.py`:

```python
"""The own-cash basis one figure at a time, on hand-built years: Y = [2022, 2023]."""

from datetime import date
from decimal import Decimal

from metric_support import grid, q

from valor.calc import MARKET, Val
from valor.metrics.blocks import OWN_CASH_NOT_RECORDED, net_debt_own_cash, own_cash
from valor.metrics.market import Market, adjusted_ev, adjusted_ev_own_cash, conservative_ev_own_cash, ev_ebit
from valor.metrics.ratios import net_debt_own_cash_ebit
from valor.model import Status
from valor.reasons import cell_sentence, explain, name_es
from valor.report import PLAIN_ABSENCE

D = Decimal
Y = [2022, 2023]
OWN = {"2023": {"id": 3, "amount": "40", "pdf_page": 2, "exceeds_liquid": False}}


def lines(**extra):
    base = {"st_debt": [20, 20], "lt_debt": [80, 80], "cash": [50, 60], "minorities_bs": [5, 5],
            "temporary_equity": [20, 20], "total_liabilities": [400, 400],
            "client_funds_obligations": [50, 50], "ebit": [90, 100]}
    return grid({**base, **extra}, years=Y)


def market():
    cap = Val("market_cap", D(1000), Status.OFFICIAL, flags=frozenset({MARKET}))
    return Market(price=Val("price", D(10), Status.OFFICIAL, flags=frozenset({MARKET})),
                  shares=Val("shares", D(100), Status.OFFICIAL), cap=cap, guard=None,
                  price_date=date(2024, 3, 31))


def test_the_own_cash_is_half_checked_judged_and_noted():
    cash = own_cash(OWN, 2023)
    assert cash.value == 40 and cash.status == Status.PDF_CHECKED_PARTIAL and cash.mark == "P½J"
    assert cash.notes == ("own_cash",) and cash.detail == {"own_cash_id": 3, "pdf_page": 2}


def test_an_own_cash_the_balance_cannot_hold_says_so():
    cash = own_cash({"2023": OWN["2023"] | {"exceeds_liquid": True}}, 2023)
    assert cash.notes == ("own_cash", "own_cash_exceeds_liquid")


def test_a_year_with_no_record_is_a_gap_that_says_so():
    cash = own_cash(OWN, 2022)
    assert cash.value is None and cash.status == Status.MISSING and cash.reason == OWN_CASH_NOT_RECORDED


def test_the_net_debt_on_own_cash_is_the_debt_less_the_own_cash():
    debt = net_debt_own_cash(lines(), 2023, OWN)
    assert debt.value == 60 and debt.mark == "P½J"  # 20 + 80 less 40
    assert "own_cash" in debt.notes


def test_a_year_with_no_record_has_no_net_debt_on_own_cash_and_never_the_first_basis():
    g = lines()
    for fn in (net_debt_own_cash, net_debt_own_cash_ebit):
        cell = fn(g, 2022, OWN)
        assert cell.value is None and cell.status == Status.MISSING
        assert cell.reason == "own_cash_not_recorded"  # not wrapped in missing_input:


def test_the_ratio_over_ebit_and_its_refusal_when_the_ebit_is_not_positive():
    assert q(net_debt_own_cash_ebit(lines(), 2023, OWN)) == D("0.6")
    losing = lines(ebit=[90, -5])
    cell = net_debt_own_cash_ebit(losing, 2023, OWN)
    assert cell.value is None and cell.status == Status.NOT_MEANINGFUL
    assert net_debt_own_cash(losing, 2023, OWN).value == 60


def test_the_adjusted_ev_takes_off_only_the_own_cash():
    g, m = lines(), market()
    ev = adjusted_ev_own_cash(g, 2023, m, OWN)
    assert ev.value == 1085 and ev.mark == "QP½J"  # 1,000 + 100 + 5 + 20 - 40
    assert adjusted_ev(g, 2023, m).value == 1065  # the first basis takes off all its 60 of cash
    assert ev.detail["balance_sheet_date"] == "2023-12-31"
    assert q(ev_ebit(g, 2023, ev)) == D("10.85")


def test_the_conservative_ev_keeps_the_client_obligations_out_and_takes_off_the_own_cash():
    ev = conservative_ev_own_cash(lines(), 2023, market(), OWN)
    assert ev.value == 1335  # 1,000 + 400 - 50 + 5 + 20 - 40


def test_the_registry_knows_the_three_codes_and_their_order_does_not_mix_them_up():
    assert cell_sentence("own_cash_not_recorded") == "sin cifra de caja propia registrada para ese año"
    assert explain("own_cash_exceeds_liquid").startswith("la caja propia registrada supera")
    assert explain("own_cash").startswith("caja propia leída")
    assert "own_cash_not_recorded" in PLAIN_ABSENCE


def test_the_names_of_the_new_figures_are_in_spanish():
    assert name_es("own_cash@2026") == "Caja propia"
    assert name_es("net_debt_own_cash") == "Deuda financiera neta (solo caja propia)"
    assert name_es("net_debt_own_cash_ebit") == "Deuda neta / EBIT (solo caja propia)"
    assert name_es("adjusted_ev_own_cash") == "VE ajustado (solo caja propia)"
    assert name_es("conservative_ev_own_cash") == "VE conservador (solo caja propia)"
```
En `tests/test_own_cash_cli.py`, el bloque de imports de la Task 8 pasa a

```python
import io
import json
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pdf_support import make_pdf
from test_owncash import GOOD, LEI, PAGE, facts

import valor.quote as market
from valor.cli import READ_ONLY_COMMANDS, build_context, main
from valor.config import load_config
from valor.model import Source
from valor.store import Company, Store
```
y al final del fichero:

```python
def make_analysable(env):
    """The test store has no chart and mapping versions (nothing fetched it): stamp the running ones."""
    ctx = build_context(load_config(env))
    try:
        company = ctx.store.company(LEI)
        detail = {**company.detail, "chart_version": ctx.chart.version,
                  "mapping_version": ctx.mapping_for(company).version}
        ctx.store.upsert_company(replace(company, detail=detail))
    finally:
        ctx.store.close()


def test_metrics_uses_the_own_cash_while_it_is_recorded_and_not_after_removing_it(world):
    env, pdf = world
    make_analysable(env)
    ident = record(env, pdf)[1]["id"]
    out = run(env, "metrics", "ACM", "--years", "1")[1]
    cell = out["series"]["solidity"]["net_debt_own_cash"]["2026"]
    assert Decimal(cell["value"]) == Decimal("678000000") and cell["mark"] == "P½J"  # 137 + 1,089 - 548
    assert out["market"]["own_cash"]["fiscal_year"] == 2026
    assert run(env, "own-cash", "ACM", "remove", str(ident))[0] == 0
    again = run(env, "metrics", "ACM", "--years", "1")[1]
    assert "net_debt_own_cash" not in again["series"]["solidity"] and "own_cash" not in again["market"]
```
(`world` ya existe en el fichero; `run` y `record` son los de la Task 8.)

- [ ] **Step 2: Correrlas y ver que fallan**

```bash
.venv/bin/python -m pytest -q tests/test_own_cash_metrics.py tests/test_analysis_own_cash.py tests/test_own_cash_cli.py 2>&1 | tail -12
```
Esperado: `ImportError: cannot import name 'OWN_CASH_NOT_RECORDED'` en el primero; en `test_analysis_own_cash.py` fallan todas menos la de Apple; en `test_own_cash_cli.py`, `KeyError: 'net_debt_own_cash'` en la prueba nueva.

- [ ] **Step 3: Implementar**

**3a. `src/valor/metrics/blocks.py`.** Imports: `from collections.abc import Mapping` (antes de `from dataclasses import replace`), `from typing import Any` (tras `from decimal import Decimal`), y `Status` en `from valor.model import NOT_TAGGED, Flag, Status`. Después de `net_debt_with_noncurrent_securities`:

```python
OWN_CASH_NOT_RECORDED = "own_cash_not_recorded"
OWN_CASH_NOTE = "own_cash"
OWN_CASH_EXCEEDS_NOTE = "own_cash_exceeds_liquid"


def own_cash(entries: Mapping[str, Mapping[str, Any]], y: int) -> Val:
    """The own cash recorded with ``valor own-cash`` for fiscal year ``y``: what the company's own report says
    it holds apart from its clients' money. Read from a PDF page and quoted by hand, so a half-checked
    figure (P½) and always a judgement (J); a year with no record is a gap that says so."""
    entry = entries.get(str(y))
    if entry is None:
        return missing(f"own_cash@{y}", OWN_CASH_NOT_RECORDED)
    notes = (OWN_CASH_NOTE, *((OWN_CASH_EXCEEDS_NOTE,) if entry.get("exceeds_liquid") else ()))
    return Val(f"own_cash@{y}", Decimal(entry["amount"]), Status.PDF_CHECKED_PARTIAL,
               flags=frozenset({Flag.JUDGEMENT}), notes=notes,
               detail={"own_cash_id": entry["id"], "pdf_page": entry["pdf_page"]})


def net_debt_own_cash(g: Grid, y: int, entries: Mapping[str, Mapping[str, Any]]) -> Val:
    """The financial debt less the company's own cash instead of all its cash (the cash it holds for its
    clients is not its own): the second basis of a company with client funds. A year with no record is a
    gap that says so, never the first basis."""
    cash = own_cash(entries, y)
    if cash.value is None:
        return missing(f"net_debt_own_cash@{y}", OWN_CASH_NOT_RECORDED)
    return calc(f"net_debt_own_cash@{y}", lambda debt, own: debt - own, financial_debt(g, y), cash)
```

**3b. `src/valor/metrics/ratios.py`.** El import pasa a `from valor.metrics.blocks import OWN_CASH_NOT_RECORDED, leases, net_debt, net_debt_own_cash, total_equity` (`missing` ya está importado). Tras `net_debt_ebit`:

```python
def net_debt_own_cash_ebit(g: Grid, y: int, entries) -> Val:
    net = net_debt_own_cash(g, y, entries)
    if net.reason == OWN_CASH_NOT_RECORDED:  # keep the reason as it is: not wrapped as a missing input
        return missing(f"net_debt_own_cash_ebit@{y}", OWN_CASH_NOT_RECORDED)
    return _ratio("net_debt_own_cash_ebit", y, net, g.v("ebit", y), "ebit")
```

**3c. `src/valor/metrics/market.py`.** Imports: `from collections.abc import Mapping` y `own_cash` en `from valor.metrics.blocks import financial_debt, leases, liquid, own_cash`. Tras `conservative_ev`:

```python
def adjusted_ev_own_cash(g: Grid, y: int, m: Market, entries: Mapping[str, Mapping[str, Any]]) -> Val:
    """The adjusted EV with the company's own cash as the only cash taken off (the second basis of a company
    with client funds): market cap + financial debt + minorities + temporary equity - own cash."""
    ev = calc(f"adjusted_ev_own_cash@{y}", lambda cap, debt, mi, temp, cash: cap + debt + mi + temp - cash,
              m.cap, financial_debt(g, y), g.opt("minorities_bs", y), g.opt("temporary_equity", y),
              own_cash(entries, y))
    return _dated(ev, g, y, m)


def conservative_ev_own_cash(g: Grid, y: int, m: Market, entries: Mapping[str, Mapping[str, Any]]) -> Val:
    """The conservative EV (every liability but the client obligations counts as debt) with the company's own
    cash as the only cash taken off."""
    ev = calc(f"conservative_ev_own_cash@{y}",
              lambda cap, liabilities, clients, mi, temp, cash: (
                  cap + liabilities - clients + mi + temp - cash),
              m.cap, g.v("total_liabilities", y), g.opt("client_funds_obligations", y),
              g.opt("minorities_bs", y), g.opt("temporary_equity", y), own_cash(entries, y))
    return _dated(ev, g, y, m)
```

**3d. `src/valor/analysis.py`.** Imports: `from collections.abc import Callable, Mapping`. Antes de `def analyse`:

```python
def _own_cash_market(g: Grid, last: int, m: mk.Market, own: Mapping[str, Mapping[str, Any]],
                     norm: dict[str, dict[str, Val]],
                     simple: dict[str, dict[str, Val]]) -> dict[str, Any] | None:
    """The market block on the second basis (the company's own cash instead of all its cash), for the last
    year only: the EV is of today's balance sheet. None when that year has no record."""
    entry = own.get(str(last))
    if entry is None:
        return None
    adjusted = mk.adjusted_ev_own_cash(g, last, m, own)
    conservative = mk.conservative_ev_own_cash(g, last, m, own)
    yields = {
        "fcf_yield_adjusted_own_cash_last5": mk.fcf_yield(
            "fcf_yield_adjusted_own_cash_last5", norm["fcf"]["last5"], adjusted),
        "fcf_yield_conservative_own_cash_last5": mk.fcf_yield(
            "fcf_yield_conservative_own_cash_last5", norm["fcf_before_leases"]["last5"], conservative),
        "fcf_simple_yield_adjusted_own_cash_last5": mk.fcf_yield(
            "fcf_simple_yield_adjusted_own_cash_last5", simple["flow"]["last5"], adjusted),
        "fcf_simple_yield_conservative_own_cash_last5": mk.fcf_yield(
            "fcf_simple_yield_conservative_own_cash_last5", simple["before_leases"]["last5"], conservative)}
    return {"fiscal_year": last, "entry": dict(entry), "cash": _d(blocks.own_cash(own, last)),
            "ev": {"adjusted": _d(adjusted), "conservative": _d(conservative)},
            "ratios": {"ev_ebit": _d(mk.ev_ebit(g, last, adjusted))},
            "yields": {k: _d(v) for k, v in yields.items()}}
```
En `analyse`, justo después de construir `series` (el diccionario por años):

```python
    own = (company.detail or {}).get("own_cash") or {}
    if own:  # a second basis, only where one was recorded: nothing changes for a company without it
        series["solidity"]["net_debt_own_cash"] = {
            str(y): _d(blocks.net_debt_own_cash(g, y, own)) for y in shown}
        series["solidity"]["net_debt_own_cash_ebit"] = {
            str(y): _d(ratios.net_debt_own_cash_ebit(g, y, own)) for y in shown}
```
Tras el cálculo de `simple`/`yields` (Task 1) y antes del `return`: `own_market = _own_cash_market(g, last, m, own, norm, simple)`. Dentro del diccionario `"market": {...}`, al final: `**({"own_cash": own_market} if own_market else {}),`.

**3e. `src/valor/cli.py`.** `with_own_cash` se añade al import de `valor.owncash` (que la Task 8 puso entre `valor.overrides` y `valor.pdf`). En `_analysable`, antes del último `return company` (el que sigue a `with_share_count(...)`):

```python
    company = with_own_cash(company, own_cash_for(ctx.store, company.company_id))
    return company
```

**3f. `src/valor/report.py`.** `PLAIN_ABSENCE = ("not_tagged", "no_filing_for_year", "not_read_in_pdf", "own_cash_not_recorded")`.

**3g. `src/valor/reasons.py`.** En `FAMILIES`, al final (antes del `)` que la cierra; el orden importa: la familia de `own_cash` va la última porque su prefijo es el de las otras dos):

```python
    # ---- the second basis of a company with client funds (valor own-cash)
    _gap("own_cash_not_recorded", "no se ha registrado la caja propia de ese año",
         "sin cifra de caja propia registrada para ese año"),
    _note("own_cash_exceeds_liquid", "la caja propia registrada supera la caja que muestra el balance: se "
                                     "aceptó con la cita del informe"),
    _note("own_cash", "caja propia leída de la página citada del informe y registrada a mano: es un juicio, "
                      "no una cifra del balance"),
```
Y en `DERIVED_NAMES_ES`, tras `"tax_rate": "Tasa impositiva",` y antes del comentario de las cifras de los promedios (el diccionario ya no es estrictamente alfabético; lo que importa es no repetir clave): `"adjusted_ev_own_cash": "VE ajustado (solo caja propia)"`, `"conservative_ev_own_cash": "VE conservador (solo caja propia)"`, `"net_debt_own_cash": "Deuda financiera neta (solo caja propia)"`, `"net_debt_own_cash_ebit": "Deuda neta / EBIT (solo caja propia)"`, `"own_cash": "Caja propia"`.

- [ ] **Step 4: Pasan, y la suite entera con `ruff`**

```bash
.venv/bin/python -m pytest -q tests/test_own_cash_metrics.py tests/test_analysis_own_cash.py tests/test_own_cash_cli.py tests/test_reasons.py tests/test_analysis.py 2>&1 | tail -8
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```
La prueba de cierre de motivos (`test_reasons.py::test_every_head_the_engine_can_write_has_a_family`) cubre `own_cash_not_recorded` (llega por la constante `OWN_CASH_NOT_RECORDED`): si falla por otra cabeza nueva, se añade su familia, no se relaja la prueba.

- [ ] **Step 5: Mutaciones (`p8-9`)**

```toml
[[mutation]]
task = "p8-9"
file = "src/valor/metrics/blocks.py"
old = '''    return Val(f"own_cash@{y}", Decimal(entry["amount"]), Status.PDF_CHECKED_PARTIAL,'''
new = '''    return Val(f"own_cash@{y}", Decimal(entry["amount"]), Status.OFFICIAL,'''
tests = ["tests/test_own_cash_metrics.py"]
note = "the own cash looks officially checked"

[[mutation]]
task = "p8-9"
file = "src/valor/metrics/blocks.py"
old = '''               flags=frozenset({Flag.JUDGEMENT}), notes=notes,'''
new = '''               flags=frozenset(), notes=notes,'''
tests = ["tests/test_own_cash_metrics.py"]
note = "the own cash is not judged"

[[mutation]]
task = "p8-9"
file = "src/valor/metrics/blocks.py"
old = '''lambda debt, own: debt - own, financial_debt(g, y), cash)'''
new = '''lambda debt, own: debt + own, financial_debt(g, y), cash)'''
tests = ["tests/test_own_cash_metrics.py", "tests/test_analysis_own_cash.py"]
note = "own cash added to the debt instead of taken off"

[[mutation]]
task = "p8-9"
file = "src/valor/metrics/blocks.py"
old = '''    if cash.value is None:
        return missing(f"net_debt_own_cash@{y}", OWN_CASH_NOT_RECORDED)'''
new = '''    if False:
        return missing(f"net_debt_own_cash@{y}", OWN_CASH_NOT_RECORDED)'''
tests = ["tests/test_own_cash_metrics.py"]
note = "a year with no record is wrapped as a missing input"

[[mutation]]
task = "p8-9"
file = "src/valor/metrics/market.py"
old = '''lambda cap, debt, mi, temp, cash: cap + debt + mi + temp - cash,
              m.cap, financial_debt(g, y), g.opt("minorities_bs", y), g.opt("temporary_equity", y),
              own_cash(entries, y))'''
new = '''lambda cap, debt, mi, temp, cash: cap + debt + mi + temp - cash,
              m.cap, financial_debt(g, y), g.opt("minorities_bs", y), g.opt("temporary_equity", y),
              liquid(g, y))'''
tests = ["tests/test_own_cash_metrics.py"]
note = "the adjusted EV on own cash takes off all the cash"

[[mutation]]
task = "p8-9"
file = "src/valor/metrics/market.py"
old = '''g.opt("minorities_bs", y), g.opt("temporary_equity", y), own_cash(entries, y))'''
new = '''g.opt("minorities_bs", y), g.opt("temporary_equity", y), liquid(g, y))'''
tests = ["tests/test_own_cash_metrics.py"]
note = "the conservative EV on own cash takes off all the cash"

[[mutation]]
task = "p8-9"
file = "src/valor/analysis.py"
old = '''    entry = own.get(str(last))
    if entry is None:
        return None'''
new = '''    entry = own.get(str(last))
    if entry is not None:
        return None'''
tests = ["tests/test_analysis_own_cash.py"]
note = "the market block follows the record upside down"

[[mutation]]
task = "p8-9"
file = "src/valor/analysis.py"
old = '''            str(y): _d(blocks.net_debt_own_cash(g, y, own)) for y in shown}'''
new = '''            str(y): _d(blocks.net_debt_own_cash(g, y, own)) for y in stored}'''
tests = ["tests/test_analysis_own_cash.py"]
note = "the second basis is given for years that are not shown"

[[mutation]]
task = "p8-9"
file = "src/valor/cli.py"
old = '''    company = with_own_cash(company, own_cash_for(ctx.store, company.company_id))
    return company'''
new = '''    return company'''
tests = ["tests/test_own_cash_cli.py"]
note = "the analysis never reads the own cash"

[[mutation]]
task = "p8-9"
file = "src/valor/report.py"
old = '''PLAIN_ABSENCE = ("not_tagged", "no_filing_for_year", "not_read_in_pdf", "own_cash_not_recorded")'''
new = '''PLAIN_ABSENCE = ("not_tagged", "no_filing_for_year", "not_read_in_pdf")'''
tests = ["tests/test_own_cash_metrics.py"]
note = "an unrecorded year would be listed as an unknown"
```
```bash
.venv/bin/python tools/mutate.py --task p8-9
```
Esperado: `→ 10 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(metrics): the second basis, net debt, EV and yields on the company's own cash" -m "$TRAILERS"
```

---

---

### Task 10: La base dicha en cada etiqueta, las filas de caja propia y sus líneas de fuente

Parte B de la spec, lo que se ve. Con la Task 9 el motor ya da la segunda base; esta tarea la pinta y, sobre todo, **dice con qué caja está hecha cada cifra**: una empresa con fondos de clientes lleva «(toda la caja)» en cada fila calculada con la caja que el motor resta o con un VE, y «(solo caja propia)» en las gemelas. Una empresa sin fondos de clientes conserva sus etiquetas **byte a byte**.

**Decisiones de la tarea.**
1. **El sufijo va al final de la etiqueta**, también después del paréntesis de la ventana: «Rentabilidad FCF sobre VE ajustado (5 años) (toda la caja)». Es la lectura literal de la spec («ends in»). Las constantes son `keyfigures.WHOLE_CASH = " (toda la caja)"` y `keyfigures.OWN_CASH_ONLY = " (solo caja propia)"`.
2. **Qué filas llevan «(toda la caja)»** (solo si `has_client_funds(analysis)`): en `summary_figures`, «ROIC medio», sus respaldos, las dos rentabilidades FCF (con sus respaldos simples) y la deuda neta / EBIT; en `metrics_solidity`, `liquid` («Liquidez»), `net_debt`, `net_debt_ebit` y `net_debt_leases_ebit`; en `market`, cada VE, «VE / EBIT» y cada rentabilidad (PER, precio / valor contable, precio y capitalización no); en `latest`, «Liquidez» y «Deuda financiera neta» del balance intermedio y las cuatro filas de `EV_BASED_LATEST`. **Decisión fuera de la spec:** «Liquidez» entra porque es, literalmente, la caja que el motor resta (la regla general de la spec); la spec no la nombra.
3. **No llevan sufijo** `metrics_returns` («ROIC», «ROIC con arrendamientos») ni «ROCE»: la spec nombra solo `summary_figures`, `metrics_solidity`, `market` y `latest`. Se anota como duda: una empresa con fondos de clientes enseña «ROIC medio (5 años) (toda la caja)» en el resumen y «ROIC» a secas en la tabla de rentabilidad.
4. **El sufijo se pone después de elegir**: `choose` sigue trabajando con las etiquetas de las medidas sin sufijo (las notas dicen «no se usa ROIC (ejercicio 2026) porque…», no «ROIC (ejercicio 2026) (toda la caja)»); `key_rows` añade el sufijo a la etiqueta de la fila elegida.
5. **Filas gemelas del resumen** (hasta 11): con `market.own_cash` (cifra del último ejercicio), `key_rows` pone detrás de cada fila de rentabilidad y de la deuda neta / EBIT su gemela «(solo caja propia)». La gemela de rentabilidad recorre la misma cascada que la primera (la del motor, y si no hay, la simple con `SIMPLE_FCF_NOTE` o `SIMPLE_FCF_BEFORE_LEASES_NOTE` y `CFO_CLIENT_FUNDS_NOTE`). Si dos filas caen al respaldo por el mismo motivo, su nota sale igual y `Notes` la une (C2): una nota, dos filas.
6. **Filas gemelas de `metrics_solidity`**: `net_debt_own_cash` («Deuda financiera neta (solo caja propia)») justo debajo de `net_debt` y `net_debt_own_cash_ebit` («Deuda neta / EBIT (solo caja propia)») justo debajo de `net_debt_ebit`, **solo si la serie existe** (Task 9: solo con alguna caja propia registrada). Los años sin registro salen «—» sin nota (`own_cash_not_recorded` es ausencia llana).
7. **`market`**: «VE ajustado (M) (solo caja propia)», «VE conservador (M) (solo caja propia)», «VE / EBIT ({año}) (solo caja propia)» y las rentabilidades propias van justo debajo de su gemela. Una rentabilidad **simple** propia sale solo si la rentabilidad propia del motor no tiene valor (la misma regla de la Task 6), debajo de la simple de la primera base si esta sale. Las filas propias no existen sin `market.own_cash`.
8. **La línea de fuente** (`_own_cash_line`): `Caja propia: {importe} M {moneda}, cifra del ejercicio {año} del informe anual (PDF, p. {página}; registro {id} de `valor own-cash`, juicio J)`, y si el registro lleva `exceeds_liquid`, `; la cifra supera la caja que muestra el balance y se aceptó con la cita del informe`. Sale bajo `market`, `metrics_solidity` y `summary_figures` (con la nota de fondos de clientes de siempre: la primera base sigue en las tablas).
9. **Sin caja propia registrada** (y con fondos de clientes) la nota de hoy se queda **intacta** y una segunda línea añade `OWN_CASH_HINT` (la spec: «today's caveat stays, and adds…»). Dos líneas, no una más larga, para que los tests que fijan la nota de hoy sigan valiendo. Con una caja propia registrada para un año que no es el último (la serie existe, `market.own_cash` no), no sale la sugerencia ni la línea de fuente.
10. **Ficha**: la fila «Restado del VE como caja» termina con `. Caja propia registrada: {importe} (informe anual, PDF p. {página}; registro {id} de `valor own-cash`, juicio J)` si la empresa tiene caja propia del último año; `cli._identity` lo lee de `company.detail["own_cash"]` (que `_analysable` rellena en la Task 9).
11. **`compare`**: `compare.header` gana `"client_funds": bool` (`keyfigures.has_client_funds(analysis)`); `compare_tables` añade, si alguna empresa de la tabla lo tiene, la línea `COMPARE_FUNDS_LINE`. Las etiquetas de `compare` no cambian (una etiqueta sirve a varias empresas).
12. **Referencias**: `metric.*` pasa por `with_basis` (etiquetas con sufijo, filas gemelas citables) y `market.own_cash`, `market.ev_adjusted_own_cash`, `market.ev_conservative_own_cash`, `market.ev_ebit_own_cash` y las cuatro rentabilidades propias (con su clave tal cual) se pueden citar. Las etiquetas de `latest.*` no cambian.
13. **`unknowns`**: lee también el bloque propio y usa las mismas etiquetas que las tablas (las filas de métricas por `with_basis`; las de mercado y de `latest` con el sufijo).

**Files**
- Modify: `src/valor/keyfigures.py` (constantes y `key_rows`), `src/valor/report.py` (ver abajo), `src/valor/references.py`, `src/valor/compare.py` (`header`), `src/valor/cli.py` (`_identity`), `tests/test_keyfigures.py` (una prueba de la Task 5), `tools/mutations.toml`
- Create: `tests/test_basis_labels.py`

**Interfaces**
- Consumes: `keyfigures.has_client_funds`, `has_value`, `window_label`, `SIMPLE_FCF_NOTE`, `SIMPLE_FCF_BEFORE_LEASES_NOTE`, `CFO_CLIENT_FUNDS_NOTE`; `analysis["market"]["own_cash"]` y `analysis["series"]["solidity"]["net_debt_own_cash"|"net_debt_own_cash_ebit"]` (Task 9); `Notes.ref`; `reasons.cell_text`.
- Produces: `keyfigures.WHOLE_CASH`, `keyfigures.OWN_CASH_ONLY`; `report.OWN_CASH_HINT`, `report.OWN_CASH_EXCEEDS_TEXT`, `report.COMPARE_FUNDS_LINE`, `report.WHOLE_CASH_KEYS`, `report.OWN_CASH_TWINS`, `report.with_basis(analysis, group, rows) -> list[tuple[str, str, str]]`, `report._own_cash_line(analysis) -> list[str]`, `report.client_funds_notes(analysis) -> list[str]`, `report._own_key(key) -> str`, `report.own_cash_rows(own) -> list[tuple]`, `report._latest_label(label, key, funds, keys) -> str`; `report.latest_balance_table(latest, funds=False)`; `compare.header(...)["client_funds"]`; `cli._identity(...)["own_cash"] = {"year", "id", "amount", "pdf_page"}`.

- [ ] **Step 1: Pruebas que fallan**

Crear `tests/test_basis_labels.py`:

```python
from types import SimpleNamespace

from test_identity_table import _grid_facts
from test_keyfigures import analysis as key_analysis
from test_keyfigures import cell as key_cell
from test_references import cell as ref_cell
from test_references import stubs as ref_stubs
from test_report import (
    analysis_stub,
    cell,
    compare_stub,
    latest_stub,
    market_world,
    metrics_stub,
)

from valor import keyfigures as kf
from valor.keyfigures import OWN_CASH_ONLY, WHOLE_CASH, key_rows
from valor.references import CURRENT, build_references
from valor.report import (
    METRIC_GROUPS,
    OWN_CASH_HINT,
    compare_tables,
    identity_tables,
    latest_market_tables,
    market_table,
    metrics_tables,
    summary_figures,
    unknowns_tables,
)

FUNDS = {"2023": cell(-5)}
ENTRY = {"id": 3, "amount": "678000000", "printed": "678", "scale": "millions",
         "pdf_sha256": "ab" * 32, "pdf_page": 87, "exceeds_liquid": False}
SOURCE_LINE = ("Caja propia: 678,0 M USD, cifra del ejercicio 2023 del informe anual (PDF, p. 87; "
               "registro 3 de `valor own-cash`, juicio J)")


def labels(text: str) -> list[str]:
    """The first column of a table, without its header."""
    rows = [line[2:].split(" | ")[0] for line in text.splitlines()
            if line.startswith("| ") and not line.startswith("| ---")]
    return rows[1:]


def with_funds(analysis):
    analysis["series"].setdefault("solidity", {})["client_float"] = FUNDS
    return analysis


def own_block(*, exceeds=False, engine=True):
    def at(value, years=None):
        out = cell(value, "P½J")
        out["notes"] = ["own_cash"]
        out["detail"] = {"balance_sheet_date": "2025-12-31", "lag_months": "9.7"}
        if years is not None:
            out["detail"]["years_used"] = years
        return out

    gap = cell(None, reason="insufficient_history:eps_cagr10")
    return {"fiscal_year": 2023, "entry": {**ENTRY, "exceeds_liquid": exceeds}, "cash": at(678_000_000),
            "ev": {"adjusted": at(900_000_000), "conservative": at(910_000_000)},
            "ratios": {"ev_ebit": at("8.5")},
            "yields": {
                "fcf_yield_adjusted_own_cash_last5": at("0.09", [2021, 2022, 2023]) if engine else gap,
                "fcf_yield_conservative_own_cash_last5": at("0.08", [2021, 2022, 2023]) if engine else gap,
                "fcf_simple_yield_adjusted_own_cash_last5": at("0.097", [2022, 2023]),
                "fcf_simple_yield_conservative_own_cash_last5": at("0.082", [2022, 2023])}}


def test_a_company_without_client_funds_keeps_every_label_of_today():
    assert all(WHOLE_CASH not in label and OWN_CASH_ONLY not in label
               for label in labels(market_table(market_world())))
    today = [label for _, label, _ in METRIC_GROUPS["metrics_solidity"][2]]
    assert labels(metrics_tables(metrics_stub())["metrics_solidity"]) == today
    assert WHOLE_CASH not in summary_figures(analysis_stub())
    tables = latest_market_tables(latest_stub(), market_world())
    assert all(WHOLE_CASH not in text for text in tables.values())


def test_with_client_funds_every_ev_row_and_every_multiple_or_yield_over_it_says_the_whole_cash():
    for label in labels(market_table(with_funds(market_world()))):
        over_an_ev = "VE" in label or label.startswith("Rentabilidad")
        assert label.endswith(WHOLE_CASH) == over_an_ev, label


def test_the_own_cash_rows_sit_right_below_their_twins_and_the_source_line_names_the_record():
    analysis = with_funds(market_world())
    analysis["market"]["own_cash"] = own_block()
    text = market_table(analysis)
    rows = labels(text)
    for twin, own in (("VE ajustado (M)", "VE ajustado (M)"), ("VE conservador (M)", "VE conservador (M)"),
                      ("VE / EBIT (2023)", "VE / EBIT (2023)"),
                      ("Rentabilidad FCF sobre VE ajustado (4 años)",
                       "Rentabilidad FCF sobre VE ajustado (3 años)"),
                      ("Rentabilidad FCF sobre VE conservador (1 año)",
                       "Rentabilidad FCF sobre VE conservador (3 años)")):
        assert rows.index(own + OWN_CASH_ONLY) == rows.index(twin + WHOLE_CASH) + 1, own
    assert f"\n- {SOURCE_LINE}\n" in text
    assert "supera la caja" not in text and OWN_CASH_HINT not in text


def test_a_figure_above_the_balance_cash_says_so_in_the_source_line():
    analysis = with_funds(market_world())
    analysis["market"]["own_cash"] = own_block(exceeds=True)
    assert (SOURCE_LINE + "; la cifra supera la caja que muestra el balance y se aceptó con la cita "
            "del informe") in market_table(analysis)


def test_a_company_with_client_funds_and_no_own_cash_keeps_today_s_note_and_adds_the_hint():
    text = market_table(with_funds(market_world()))
    assert "\n- Deuda neta y VE: los fondos de clientes restringidos quedan fuera de la caja" in text
    assert f"\n- {OWN_CASH_HINT}" in text
    assert OWN_CASH_HINT == ("Si el informe anual de la empresa separa su caja propia de la de sus clientes, "
                             "la orden `valor own-cash` la registra y las tablas enseñan una segunda base "
                             "(«solo caja propia»)")
    assert OWN_CASH_HINT not in market_table(market_world())  # no client funds: nothing to add


def test_a_simple_own_yield_shows_only_when_the_own_yield_of_the_engine_has_no_value():
    full = with_funds(market_world())
    full["market"]["own_cash"] = own_block()
    assert not [label for label in labels(market_table(full)) if "FCF simple" in label]
    short = with_funds(market_world())
    short["market"]["own_cash"] = own_block(engine=False)
    text = market_table(short)
    assert "Rentabilidad FCF sobre VE ajustado (5 años) (solo caja propia)" in labels(text)  # a dash
    assert "Rentabilidad FCF simple sobre VE ajustado (2 años) (solo caja propia)" in labels(text)
    assert "Rentabilidad FCF simple sobre VE conservador (2 años) (solo caja propia)" in labels(text)
    assert kf.CFO_CLIENT_FUNDS_NOTE in text and kf.SIMPLE_FCF_NOTE.split("{why}")[0] in text


def solidity_stub(*, own):
    stub = metrics_stub()
    stub["series"]["solidity"]["client_float"] = FUNDS
    if own:
        stub["series"]["solidity"]["net_debt_own_cash"] = {"2023": cell(-678_000_000, "P½J")}
        stub["series"]["solidity"]["net_debt_own_cash_ebit"] = {"2023": cell("-2.3", "P½J")}
    return stub


def test_the_solidity_table_says_the_basis_and_adds_the_own_cash_twins_only_when_they_exist():
    rows = labels(metrics_tables(solidity_stub(own=True))["metrics_solidity"])
    assert rows == [
        "Deuda financiera", "Liquidez (toda la caja)", "Deuda financiera neta (toda la caja)",
        "Deuda financiera neta (solo caja propia)", "Arrendamientos", "Deuda neta / EBIT (toda la caja)",
        "Deuda neta / EBIT (solo caja propia)", "(Deuda neta + arrendamientos) / EBIT (toda la caja)",
        "Cobertura de intereses", "Ratio corriente", "Fondo de comercio / patrimonio",
        "Fondo de comercio / activos", "Float neto (fondos de clientes − obligaciones)"]
    without = labels(metrics_tables(solidity_stub(own=False))["metrics_solidity"])
    assert not [label for label in without if OWN_CASH_ONLY in label]
    assert "Deuda neta / EBIT (toda la caja)" in without


def summary_world():
    stub = analysis_stub()
    stub["series"]["solidity"]["client_float"] = FUNDS
    stub["series"]["solidity"]["net_debt_own_cash_ebit"] = {"2023": cell("-2.3", "P½J")}
    gap = cell(None, reason="insufficient_history:eps_cagr10")
    stub["market"]["own_cash"] = {"fiscal_year": 2023, "entry": dict(ENTRY), "yields": {
        "fcf_yield_adjusted_own_cash_last5": cell("0.09", "P½J"),
        "fcf_yield_conservative_own_cash_last5": gap}}
    return stub


def test_the_summary_has_up_to_eleven_rows_with_the_twins_right_below_their_rows():
    text = summary_figures(summary_world())
    assert labels(text) == [
        "ROCE medio (5 años)", "ROIC medio (5 años) (toda la caja)",
        "Rentabilidad FCF sobre VE ajustado (5 años) (toda la caja)",
        "Rentabilidad FCF sobre VE ajustado (5 años) (solo caja propia)",
        "Rentabilidad FCF sobre VE conservador (5 años) (toda la caja)",
        "Rentabilidad FCF sobre VE conservador (5 años) (solo caja propia)",
        "Deuda financiera neta / EBIT (toda la caja)", "Deuda financiera neta / EBIT (solo caja propia)",
        "Cobertura de intereses", "Ventas, CAGR 10 años", "BPA diluido, CAGR 10 años"]
    assert f"\n- {SOURCE_LINE}\n" in text and "\n- Deuda neta y VE:" in text
    plain = summary_world()
    del plain["market"]["own_cash"]
    assert len(labels(summary_figures(plain))) == 8
    assert f"\n- {OWN_CASH_HINT}" not in summary_figures(summary_world())


def test_an_own_yield_falls_back_to_the_simple_one_with_the_cash_flow_note():
    analysis = key_analysis()
    analysis["series"]["solidity"]["client_float"] = {"2023": key_cell("-5")}
    analysis["series"]["solidity"]["net_debt_own_cash_ebit"] = {"2023": key_cell("-2.3", "P½J")}
    gap = key_cell(None, reason="insufficient_history:eps_cagr10")
    analysis["market"]["own_cash"] = {"fiscal_year": 2023, "entry": dict(ENTRY), "yields": {
        "fcf_yield_adjusted_own_cash_last5": gap,
        "fcf_simple_yield_adjusted_own_cash_last5": key_cell("0.097", "P½J"),
        "fcf_yield_conservative_own_cash_last5": key_cell("0.08", "P½J")}}
    rows = key_rows(analysis)
    assert len(rows) == 11
    twin = rows[3]
    assert twin.label == "Rentabilidad FCF simple sobre VE ajustado (5 años) (solo caja propia)"
    assert kf.CFO_CLIENT_FUNDS_NOTE in [text for text, _ in twin.footnotes]
    assert rows[2].label == "Rentabilidad FCF sobre VE ajustado (5 años) (toda la caja)"
    assert [r.label for r in key_rows(key_analysis())] == [
        "ROCE medio (5 años)", "ROIC medio (5 años)", "Rentabilidad FCF sobre VE ajustado (5 años)",
        "Rentabilidad FCF sobre VE conservador (5 años)", "Deuda financiera neta / EBIT",
        "Cobertura de intereses", "Ventas, CAGR 10 años", "BPA diluido, CAGR 10 años"]


def test_the_latest_tables_carry_the_whole_cash_label_only_with_client_funds():
    tables = latest_market_tables(latest_stub(), with_funds(market_world()))
    assert labels(tables["latest_balance"]) == [
        "Deuda financiera", "Liquidez (toda la caja)", "Deuda financiera neta (toda la caja)",
        "Ratio corriente", "Activo total"]
    market = labels(tables["latest_market"])
    assert [label for label in market if label.endswith(WHOLE_CASH)] == [
        "VE ajustado, balance intermedio (M) (toda la caja)", "VE / EBIT (últimos doce meses) (toda la caja)",
        "VE con arrendamientos, balance intermedio (M) (toda la caja)",
        "Rentabilidad FCF antes de la separación sobre VE con arrendamientos (últimos doce meses) "
        "(toda la caja)"]
    assert "PER (últimos doce meses)" in market and "Capitalización (M)" in market


def ficha(monkeypatch, own):
    import valor.cli as cli
    from valor.store import Company

    facts = _grid_facts(cash="5000000", client_funds_assets="1000000")
    monkeypatch.setattr(cli, "_facts", lambda ctx, company: facts)
    company = Company(company_id="esef:1", name="X", currency="EUR",
                      detail={"own_cash": own} if own else None)
    identity = cli._identity(None, company, [2024, 2025])
    return identity, identity_tables(identity)["identity"]


def test_the_ficha_adds_the_own_cash_and_its_source_to_the_row_of_the_cash_the_ev_subtracts(monkeypatch):
    identity, text = ficha(monkeypatch, {"2025": {**ENTRY, "amount": "500000"}})
    assert identity["own_cash"] == {"year": 2025, "id": 3, "amount": "500000", "pdf_page": 87}
    row = next(r for r in text.splitlines() if r.startswith("| Restado del VE como caja"))
    assert row.endswith(". Caja propia registrada: 0,5 M EUR (informe anual, PDF p. 87; registro 3 de "
                        "`valor own-cash`, juicio J) |")
    _, without = ficha(monkeypatch, None)
    assert "Caja propia registrada" not in without
    other_year = ficha(monkeypatch, {"2024": {**ENTRY, "amount": "500000"}})[1]
    assert "Caja propia registrada" not in other_year  # the Ficha is of the latest year


def test_the_comparison_names_the_companies_with_client_funds_and_keeps_its_labels():
    stub = compare_stub()
    stub["companies"][0]["client_funds"] = True
    stub["companies"][1]["client_funds"] = False
    text = compare_tables(stub)["compare"]
    assert ("- Con fondos de clientes: AAA. Su caja incluye dinero de clientes y la deuda neta y el VE de "
            "esta tabla se calculan con toda ella") in text
    assert WHOLE_CASH not in text and OWN_CASH_ONLY not in text
    assert "Con fondos de clientes" not in compare_tables(compare_stub())["compare"]


def test_the_header_of_the_comparison_says_whether_the_company_has_client_funds():
    from valor.compare import header
    from valor.store import Company

    entry = SimpleNamespace(company=Company("esef:1", "X", currency="EUR"), quote=None, facts=[])
    analysis = {"latest_balance": {"fiscal_year": 2023, "period_end": "2023-12-31"},
                "history": {"first_year": 2020, "years_with_data": 4},
                "series": {"solidity": {"client_float": {"2023": cell(-5)}}}}
    assert header(entry, analysis)["client_funds"] is True
    analysis["series"]["solidity"]["client_float"] = {
        "2023": cell(None, reason="missing_input:client_funds_assets@2023")}
    assert header(entry, analysis)["client_funds"] is False


def test_the_second_basis_is_quotable_by_its_own_ids():
    analysis, accounts, graham, latest = ref_stubs()
    analysis["series"]["solidity"]["client_float"] = {"2022": ref_cell("-5"), "2023": ref_cell("-5")}
    analysis["series"]["solidity"]["net_debt_own_cash"] = {
        "2022": ref_cell(None, reason="own_cash_not_recorded"), "2023": ref_cell("-678000000", "P½J")}
    analysis["market"]["own_cash"] = {
        "fiscal_year": 2023, "entry": dict(ENTRY), "cash": ref_cell("678000000", "P½J"),
        "ev": {"adjusted": ref_cell("900000000", "P½J"), "conservative": ref_cell("910000000", "P½J")},
        "ratios": {"ev_ebit": ref_cell("8.5", "P½J")},
        "yields": {"fcf_yield_adjusted_own_cash_last5": ref_cell("0.09", "P½J")}}
    refs = build_references(analysis, accounts, graham, latest)
    assert refs["metric.net_debt"]["label"] == "Deuda financiera neta (toda la caja)"
    assert refs["metric.net_debt_own_cash"]["label"] == "Deuda financiera neta (solo caja propia)"
    assert {"market.own_cash", "market.ev_adjusted_own_cash", "market.ev_conservative_own_cash",
            "market.ev_ebit_own_cash", "market.fcf_yield_adjusted_own_cash_last5"} <= set(refs)
    assert refs["market.own_cash"]["values"][CURRENT]["text"] == "678,0 M USD P½J"
    plain, accounts, graham, latest = ref_stubs()
    assert not [i for i in build_references(plain, accounts, graham, latest) if "own_cash" in i]


def test_the_unknowns_table_lists_the_own_cash_judgement_under_the_label_of_its_row():
    analysis = with_funds(market_world())
    analysis["market"]["own_cash"] = own_block()
    text = unknowns_tables(analysis, {"lines": []})["unknowns"]
    assert "VE ajustado (solo caja propia)" in text
    assert "caja propia leída de la página citada del informe y registrada a mano" in text


def test_the_unknowns_table_reads_the_simple_own_cash_yields_under_the_label_of_their_row():
    analysis = with_funds(market_world())
    analysis["market"]["own_cash"] = own_block(engine=False)  # the engine yields are gaps: simple ones show
    text = unknowns_tables(analysis, {"lines": []})["unknowns"]  # _yield_label knows the own-cash keys
    assert "Rentabilidad FCF simple sobre VE ajustado (2 años) (solo caja propia)" in text
    assert "Rentabilidad FCF simple sobre VE conservador (2 años) (solo caja propia)" in text
    full = with_funds(market_world())
    full["market"]["own_cash"] = own_block()  # the engine yields have a value: no simple one is read
    assert "FCF simple" not in unknowns_tables(full, {"lines": []})["unknowns"]


def test_the_unknowns_table_leaves_out_a_year_with_no_own_cash_recorded():
    analysis = with_funds(market_world())
    analysis["series"]["solidity"]["net_debt_own_cash"] = {
        "2022": cell(None, reason="own_cash_not_recorded"), "2023": cell(-678_000_000, "P½J")}
    text = unknowns_tables(analysis, {"lines": []}).get("unknowns", "")
    assert "own_cash_not_recorded" not in text and "no se ha registrado la caja propia" not in text
```

Nota para el implementador: `test_the_unknowns_table_lists...` supone que la tabla se llama `unknowns` y que `unknowns_tables(analysis, accounts)` acepta `graham`/`latest` omitidos (así es hoy); si la clave de la tabla ya no es `unknowns`, se toma la única que devuelva. Si algún helper de otro fichero de tests (`test_keyfigures.analysis`, `test_references.stubs`) cambió de nombre en las tareas anteriores, se importa el que haga su papel; la prueba no depende de nada más de ellos.

En `tests/test_keyfigures.py`, la prueba `test_single_year_roic_of_a_company_with_client_funds_is_refused` cambia una línea: `assert row.cell is None and row.label == "ROIC medio (5 años) (toda la caja)"` (la empresa tiene fondos de clientes: la fila lleva el sufijo; la nota no).

- [ ] **Step 2: Correrlas y ver que fallan**

```bash
.venv/bin/python -m pytest -q tests/test_basis_labels.py tests/test_keyfigures.py 2>&1 | tail -15
```
Esperado: `ImportError` de `WHOLE_CASH` y `OWN_CASH_HINT`.

- [ ] **Step 3: Implementar**

**3a. `src/valor/keyfigures.py`.** Constantes bajo `WINDOW_NOMINAL`:

```python
WHOLE_CASH = " (toda la caja)"      # the label says the basis: the cash the engine subtracts is all of it
OWN_CASH_ONLY = " (solo caja propia)"  # the second basis, with the company's own cash
```
`from dataclasses import dataclass, replace`. Sustituir el final de `key_rows` (desde `simple = ...` hasta el `return`) por:

```python
    simple = (CFO_CLIENT_FUNDS_NOTE,) if funds else ()
    whole = WHOLE_CASH if funds else ""
    own = (analysis.get("market") or {}).get("own_cash") or {}
    own_yields = own.get("yields") or {}

    def own_yield(key: str, base: str, **more: Any) -> Measure:
        cell = own_yields.get(key)
        return Measure(window_label(base, "last5", cell), cell, "pct", **more)

    plan: list[tuple[list[Measure], str]] = [
        ([mean("roce", "ROCE medio"),
          Measure(f"ROCE (ejercicio {last})", year("returns", "roce"), "pct")], ""),
        ([mean("roic", "ROIC medio"),
          Measure(f"ROIC (ejercicio {last})", year("returns", "roic"), "pct", refuse_with_funds=True)],
         whole),
        ([yield_("fcf_yield_adjusted_last5", "Rentabilidad FCF sobre VE ajustado"),
          yield_("fcf_simple_yield_adjusted_last5", "Rentabilidad FCF simple sobre VE ajustado",
                 note=SIMPLE_FCF_NOTE, extra=simple)], whole),
        ([yield_("fcf_yield_conservative_last5", "Rentabilidad FCF sobre VE conservador"),
          yield_("fcf_simple_yield_conservative_last5", "Rentabilidad FCF simple sobre VE conservador",
                 note=SIMPLE_FCF_BEFORE_LEASES_NOTE, extra=simple)], whole),
        ([Measure("Deuda financiera neta / EBIT", year("solidity", "net_debt_ebit"), "net_times")], whole),
        ([Measure("Cobertura de intereses", year("solidity", "interest_cover"), "times"),
          Measure("Cobertura de intereses (sobre intereses pagados)",
                  year("solidity", "interest_cover_paid"), "times", note=INTEREST_PAID_NOTE)], ""),
        (growth("revenue", "Ventas"), ""),
        (growth("eps_diluted", "BPA diluido"), ""),
    ]
    if own:  # the second basis: a twin right below each row that depends on the cash
        owned = (CFO_CLIENT_FUNDS_NOTE,)
        twin_adjusted = ([own_yield("fcf_yield_adjusted_own_cash_last5",
                                    "Rentabilidad FCF sobre VE ajustado"),
                          own_yield("fcf_simple_yield_adjusted_own_cash_last5",
                                    "Rentabilidad FCF simple sobre VE ajustado", note=SIMPLE_FCF_NOTE,
                                    extra=owned)], OWN_CASH_ONLY)
        twin_conservative = ([own_yield("fcf_yield_conservative_own_cash_last5",
                                        "Rentabilidad FCF sobre VE conservador"),
                              own_yield("fcf_simple_yield_conservative_own_cash_last5",
                                        "Rentabilidad FCF simple sobre VE conservador",
                                        note=SIMPLE_FCF_BEFORE_LEASES_NOTE, extra=owned)], OWN_CASH_ONLY)
        twin_debt = ([Measure("Deuda financiera neta / EBIT", year("solidity", "net_debt_own_cash_ebit"),
                              "net_times")], OWN_CASH_ONLY)
        plan = [*plan[:3], twin_adjusted, plan[3], twin_conservative, plan[4], twin_debt, *plan[5:]]
    chosen = [(choose(measures, client_funds=funds), suffix) for measures, suffix in plan]
    return [replace(choice, label=choice.label + suffix) for choice, suffix in chosen]
```
(La función conserva sus ayudas `year`, `mean`, `yield_`, `growth` de la Task 5; `choose` sigue trabajando con las etiquetas sin sufijo.)

**3b. `src/valor/report.py`.**

Imports: `from valor.keyfigures import OWN_CASH_ONLY, WHOLE_CASH` (junto al resto de lo que ya viene de `keyfigures`). Debajo de `FLOAT_VARIANT`:

```python
OWN_CASH_HINT = ("Si el informe anual de la empresa separa su caja propia de la de sus clientes, la orden "
                 "`valor own-cash` la registra y las tablas enseñan una segunda base («solo caja propia»)")
OWN_CASH_EXCEEDS_TEXT = "la cifra supera la caja que muestra el balance y se aceptó con la cita del informe"
COMPARE_FUNDS_LINE = ("Con fondos de clientes: {names}. Su caja incluye dinero de clientes y la deuda neta y "
                      "el VE de esta tabla se calculan con toda ella")
# the rows of the solidity table computed with the cash the engine subtracts, and the own-cash twin of
# each one
WHOLE_CASH_KEYS = ("liquid", "net_debt", "net_debt_ebit", "net_debt_leases_ebit")
OWN_CASH_TWINS = (
    ("net_debt", ("net_debt_own_cash", "Deuda financiera neta" + OWN_CASH_ONLY, "net_millions")),
    ("net_debt_ebit", ("net_debt_own_cash_ebit", "Deuda neta / EBIT" + OWN_CASH_ONLY, "net_times")))


def with_basis(analysis: dict[str, Any], group: str,
               rows: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """The rows of a metrics group with the net float variant (``with_float``), and, in the solidity
    group, the basis said in the label (a company with client funds) and the own-cash twins right below
    their rows (only when the analysis holds their series)."""
    rows = with_float(analysis, group, rows)
    if group != "solidity":
        return rows
    funds = has_client_funds(analysis)
    solidity = (analysis.get("series") or {}).get("solidity") or {}
    out: list[tuple[str, str, str]] = []
    for key, label, kind in rows:
        out.append((key, label + WHOLE_CASH if funds and key in WHOLE_CASH_KEYS else label, kind))
        out += [twin for twin_of, twin in OWN_CASH_TWINS if twin_of == key and twin[0] in solidity]
    return out


def _own_cash_line(analysis: dict[str, Any]) -> list[str]:
    """Where the own cash comes from: the year, the page, the record and that it is a judgement."""
    own = (analysis.get("market") or {}).get("own_cash")
    if not own:
        return []
    entry = own["entry"]
    text = (f"Caja propia: {_million_text(entry['amount'], analysis['currency'])}, cifra del ejercicio "
            f"{own['fiscal_year']} del informe anual (PDF, p. {entry['pdf_page']}; registro {entry['id']} "
            "de `valor own-cash`, juicio J)")
    return [f"{text}; {OWN_CASH_EXCEEDS_TEXT}" if entry.get("exceeds_liquid") else text]


def client_funds_notes(analysis: dict[str, Any]) -> list[str]:
    """The caveat on client funds, as today, and after it the second basis: its source when one is
    recorded for the latest year, what to do when none is recorded for any year."""
    if not has_client_funds(analysis):
        return []
    if (analysis.get("market") or {}).get("own_cash"):
        return [CLIENT_FUNDS_NOTE, *_own_cash_line(analysis)]
    recorded = (((analysis.get("series") or {}).get("solidity") or {}).get("net_debt_own_cash"))
    return [CLIENT_FUNDS_NOTE] if recorded else [CLIENT_FUNDS_NOTE, OWN_CASH_HINT]


def _own_key(key: str) -> str:
    """The key of the own-cash twin of a yield: ``fcf_yield_adjusted_last5`` ->
    ``fcf_yield_adjusted_own_cash_last5``."""
    head, window = key.rsplit("_", 1)
    return f"{head}_own_cash_{window}"


def own_cash_rows(own: dict[str, Any]) -> list[tuple[str, str, str, str, dict[str, Any] | None]]:
    """The figures of the second basis a note can quote, as the rows ``references.py`` builds ``market.*``
    from: ``(key, label, kind, unit, cell)``. They are written here, not in ``references.py``, because
    this module is one of the readers of the chart (``test_chart_closure``) and may name the cash line."""
    return [("own_cash", "Caja propia", "millions", "currency", own["cash"]),
            *[(f"ev_{k}_own_cash", f"VE {k} (solo caja propia)", "millions", "currency", c)
              for k, c in own["ev"].items()],
            *[(f"{k}_own_cash", f"{k} (solo caja propia)", "times", "", c)
              for k, c in own["ratios"].items()],
            *[(k, k, "pct", "", c) for k, c in note_yields(own["yields"]).items()]]


def _latest_label(label: str, key: str, funds: bool, keys: Sequence[str]) -> str:
    return label + WHOLE_CASH if funds and key in keys else label
```
`metrics_tables`: sustituir `with_float(analysis, group, rows_def)` por `with_basis(analysis, group, rows_def)` y, en la línea `extra = …`, sustituir la expresión `[CLIENT_FUNDS_NOTE] if name == "metrics_solidity" and has_client_funds(analysis) else []` por `client_funds_notes(analysis) if name == "metrics_solidity" else []` (la condición de `NO_OBLIGATIONS_NOTE` y la de `SHARES_WARNING` no cambian).

`_yield_label` **no cambia**: la Task 1 ya la dejó total y quita `_own_cash` antes de buscar el tipo (la gemela propia lleva la etiqueta de su fila; el sufijo de base lo pone quien llama). `drawn_simple` y `note_yields` (Task 6) valen tal cual para `market.own_cash.yields`.

`summary_figures` (la versión de la Task 6): en `extra`, sustituir `*([CLIENT_FUNDS_NOTE] if has_client_funds(analysis) else [])` por `*client_funds_notes(analysis)`.

`market_table` queda **entera** así (lleva las piezas de la Task 6: rentabilidades simples condicionales con sus notas, marcas solo de lo que se pinta):

```python
def market_table(analysis: dict[str, Any]) -> str:
    market, notes = analysis["market"], Notes()
    last = analysis["latest_balance"]["fiscal_year"]
    whole = WHOLE_CASH if has_client_funds(analysis) else ""
    own = market.get("own_cash") or {}
    own_yields = own.get("yields") or {}
    rows: list[list[str]] = []
    cells: list[dict[str, Any] | None] = []  # what the table paints: its marks and the years of its notes
    ev_based: list[tuple[str, dict[str, Any] | None]] = []

    def add(label: str, cell: dict[str, Any] | None, kind: str, *refs: int, ev: bool = False) -> None:
        rows.append([label, figure(cell, kind, notes) + "".join(f" [{n}]" for n in refs)])
        cells.append(cell)
        if ev:
            ev_based.append((label, cell))

    def simple(yields: dict[str, Any], twin: str, key: str, label: str, template: str, suffix: str) -> None:
        if key not in drawn_simple(yields):  # has a value, and its twin has none (the rule of the Task 6)
            return
        cell = yields[key]
        why, years = reasons.cell_text(str((yields.get(twin) or {}).get("reason") or "not_computed"))
        refs = [notes.ref(template.replace("{why}", why), years)]
        if has_client_funds(analysis):
            refs.append(notes.ref(CFO_CLIENT_FUNDS_NOTE))
        add(window_label(label, "last5", cell) + suffix, cell, "pct", *refs, ev=True)

    add("Precio", market["price"], "plain")
    add("Capitalización (M)", market["market_cap"], "millions")
    for key, cell in market["ev"].items():
        add(f"VE {EV_ES[key]} (M){whole}", cell, "millions", ev=True)
        if key in (own.get("ev") or {}):
            add(f"VE {EV_ES[key]} (M){OWN_CASH_ONLY}", own["ev"][key], "millions", ev=True)
    add(f"PER (BPA {last})", market["ratios"]["per"], "times")
    add(f"VE / EBIT ({last}){whole}", market["ratios"]["ev_ebit"], "times", ev=True)
    if "ev_ebit" in (own.get("ratios") or {}):
        add(f"VE / EBIT ({last}){OWN_CASH_ONLY}", own["ratios"]["ev_ebit"], "times", ev=True)
    add(f"Precio / valor contable ({last})", market["ratios"]["price_book"], "times")
    for key, cell in market["yields"].items():
        if not key.startswith("fcf_yield_"):
            continue
        add(_yield_label(key, cell) + whole, cell, "pct", ev=True)
        if (twin := own_yields.get(_own_key(key))) is not None:
            add(_yield_label(_own_key(key), twin) + OWN_CASH_ONLY, twin, "pct", ev=True)
    for twin, key, label, template in SIMPLE_YIELDS:
        simple(market["yields"], twin, key, label, template, whole)
        simple(own_yields, _own_key(twin), _own_key(key), label, template, OWN_CASH_ONLY)
    years = set().union(*(cell_years(c) for c in cells))
    extra = [*_price_line(analysis, [cell for _, cell in ev_based]), *_official_count_line(market),
             *_balance_lines(ev_based), *basis_extra(years, analysis), *client_funds_notes(analysis)]
    return table("market", f"Ratios a precio de hoy ({analysis['currency']})", ["Ratio", "Valor"],
                 rows, notes, extra)
```
(`SIMPLE_YIELDS` y `drawn_simple` existen desde la Task 6 y no se tocan. Las funciones `_yield_label`, `_price_line`, `_balance_lines` y `_official_count_line` son las de hoy.)

Latest: `BALANCE_WHOLE = ("liquid", "net_debt")`. `latest_balance_table(latest, funds=False)`: la comprensión de filas usa `_latest_label(label, key, funds, BALANCE_WHOLE)` en lugar de `label`; `latest_market_table`: `funds = has_client_funds(analysis)` y `label = _latest_label(label, key, funds, EV_BASED_LATEST)` tanto en `rows` como en `ev_based`; `latest_market_tables` llama `latest_balance_table(latest, has_client_funds(analysis))`.

`unknowns_tables`: (a) en el bucle de métricas, `with_float(analysis, group, rows)` pasa a `with_basis(analysis, group, rows)`; (b) con `funds = has_client_funds(analysis)` calculado **antes** de `market = analysis.get("market")` (el bloque `latest` de más abajo lo usa también, y no siempre hay `market`) y `whole = WHOLE_CASH if funds else ""` dentro del bloque `market`: `read(f"VE {EV_ES[key]}{whole}", None, cell)`, el mismo sufijo en «VE / EBIT» y en `_yield_label(key, cell)`, y después

```python
        own = market.get("own_cash") or {}
        read("Caja propia", None, own.get("cash"))
        for key, cell in (own.get("ev") or {}).items():
            read(f"VE {EV_ES[key]}{OWN_CASH_ONLY}", None, cell)
        read(f"VE / EBIT{OWN_CASH_ONLY}", None, (own.get("ratios") or {}).get("ev_ebit"))
        for key, cell in note_yields(own.get("yields") or {}).items():
            read(_yield_label(key, cell) + OWN_CASH_ONLY, None, cell)
```
(c) en el bloque `latest`, `label = _latest_label(label, key, funds, BALANCE_WHOLE)` en el bucle de `BALANCE_ROWS` y `_latest_label(label, key, funds, EV_BASED_LATEST)` en el de `LATEST_MARKET_ROWS`, calculado antes de la prueba `"últimos doce meses" in label`.

`_cash_rows`: tras el `if funds: text += (...)` y antes de `rows.append`:

```python
        if own := identity.get("own_cash"):
            text += (f". Caja propia registrada: {_million_text(own['amount'], currency)} (informe anual, "
                     f"PDF p. {own['pdf_page']}; registro {own['id']} de `valor own-cash`, juicio J)")
```
`_compare_lines`: al final, antes del `return`:

```python
    funds = [clean(c["name"]) for c in result["companies"] if c.get("client_funds")]
    lines = [*quotes, *balances]
    return [*lines, COMPARE_FUNDS_LINE.format(names=", ".join(funds))] if funds else lines
```
(en lugar de `return [*quotes, *balances]`).

**3c. `src/valor/references.py`.** Importar `with_basis` y `own_cash_rows` (de `valor.report`; `with_float` deja de usarse aquí y sale del import). En el bucle de métricas: `for key, label, kind in with_basis(analysis, group, rows):`. Después de definir `market_rows` y antes del bucle `for key, label, kind, unit, cell in market_rows:`:

```python
    own = market.get("own_cash") or {}
    if own:  # the second basis, quotable by its own ids
        market_rows += own_cash_rows(own)
```
(La literal `"cash"` no puede escribirse en `references.py`: `tests/test_chart_closure.py::test_the_role_of_each_line_matches_who_reads_it` da `references.py names cash` a cualquier módulo que no sea lector ni auxiliar de la gráfica. `report.py` es lector, por eso `own_cash_rows` vive allí; no se toca la prueba del cierre.)

**3d. `src/valor/compare.py`.** `from valor.keyfigures import has_client_funds`; en `header`, antes de `"quote"`: `"client_funds": has_client_funds(analysis),`.

**3e. `src/valor/cli.py`.** En `_identity`, dentro de `if years:` tras `found["ev_cash"] = …`:

```python
        if entry := ((company.detail or {}).get("own_cash") or {}).get(str(latest)):
            found["own_cash"] = {"year": latest, "id": entry["id"], "amount": entry["amount"],
                                 "pdf_page": entry["pdf_page"]}
```

- [ ] **Step 4: Pasan, y la suite entera con `ruff`**

```bash
.venv/bin/python -m pytest -q tests/test_basis_labels.py tests/test_keyfigures.py tests/test_report.py tests/test_report_rows.py tests/test_references.py tests/test_identity_table.py tests/test_compare.py tests/test_unknowns.py tests/test_chart_closure.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```
Una prueba de la suite que fije la etiqueta de una empresa **con** fondos de clientes (las de Pluxee de `tests/test_pluxee_golden.py` o de las tablas) cambia a la etiqueta con sufijo y **solo eso**; el implementador las lista en el mensaje del commit. Una empresa sin fondos no puede cambiar ni un byte: si falla una prueba de ese tipo, el fallo es del código.

- [ ] **Step 5: Mutaciones (`p8-10`)**

```toml
[[mutation]]
task = "p8-10"
file = "src/valor/report.py"
old = '''    return label + WHOLE_CASH if funds and key in keys else label'''
new = '''    return label + WHOLE_CASH if key in keys else label'''
tests = ["tests/test_basis_labels.py"]
note = "a company without client funds gets the basis in its latest labels"

[[mutation]]
task = "p8-10"
file = "src/valor/report.py"
old = '''        out.append((key, label + WHOLE_CASH if funds and key in WHOLE_CASH_KEYS else label, kind))'''
new = '''        out.append((key, label + WHOLE_CASH if key in WHOLE_CASH_KEYS else label, kind))'''
tests = ["tests/test_basis_labels.py"]
note = "a company without client funds gets the basis in the solidity table"

[[mutation]]
task = "p8-10"
file = "src/valor/report.py"
old = '''        out += [twin for twin_of, twin in OWN_CASH_TWINS if twin_of == key and twin[0] in solidity]'''
new = '''        out += [twin for twin_of, twin in OWN_CASH_TWINS if twin_of == key]'''
tests = ["tests/test_basis_labels.py"]
note = "the own-cash rows appear although the analysis holds no series for them"

[[mutation]]
task = "p8-10"
file = "src/valor/report.py"
old = '''            add(f"VE {EV_ES[key]} (M){OWN_CASH_ONLY}", own["ev"][key], "millions", ev=True)'''
new = '''            add(f"VE {EV_ES[key]} (M){whole}", own["ev"][key], "millions", ev=True)'''
tests = ["tests/test_basis_labels.py"]
note = "the own-cash EV row carries the label of the whole cash"

[[mutation]]
task = "p8-10"
file = "src/valor/report.py"
old = '''        if key not in drawn_simple(yields):  # has a value, and its twin has none (the rule of the Task 6)'''
new = '''        if key not in yields:  # has a value, and its twin has none (the rule of the Task 6)'''
tests = ["tests/test_basis_labels.py"]
note = "a simple own yield shows although the yield of the engine has a value"

[[mutation]]
task = "p8-10"
file = "src/valor/report.py"
old = '''    return [CLIENT_FUNDS_NOTE] if recorded else [CLIENT_FUNDS_NOTE, OWN_CASH_HINT]'''
new = '''    return [CLIENT_FUNDS_NOTE]'''
tests = ["tests/test_basis_labels.py"]
note = "the hint to record the own cash is lost"

[[mutation]]
task = "p8-10"
file = "src/valor/report.py"
old = '''    funds = [clean(c["name"]) for c in result["companies"] if c.get("client_funds")]'''
new = '''    funds = [clean(c["name"]) for c in result["companies"] if not c.get("client_funds")]'''
tests = ["tests/test_basis_labels.py"]
note = "the comparison names the companies without client funds"

[[mutation]]
task = "p8-10"
file = "src/valor/report.py"
old = '''        if own := identity.get("own_cash"):'''
new = '''        if own := None:'''
tests = ["tests/test_basis_labels.py"]
note = "the Ficha forgets the own cash"

[[mutation]]
task = "p8-10"
file = "src/valor/keyfigures.py"
old = '''    if own:  # the second basis: a twin right below each row that depends on the cash'''
new = '''    if not own:  # the second basis: a twin right below each row that depends on the cash'''
tests = ["tests/test_basis_labels.py"]
note = "the twin rows of the summary are inverted"

[[mutation]]
task = "p8-10"
file = "src/valor/keyfigures.py"
old = '''    whole = WHOLE_CASH if funds else ""'''
new = '''    whole = ""'''
tests = ["tests/test_basis_labels.py"]
note = "the summary never says the basis"

[[mutation]]
task = "p8-10"
file = "src/valor/references.py"
old = '''    if own:  # the second basis, quotable by its own ids'''
new = '''    if False:  # the second basis, quotable by its own ids'''
tests = ["tests/test_basis_labels.py"]
note = "the own-cash figures cannot be quoted"

[[mutation]]
task = "p8-10"
file = "src/valor/report.py"
old = '''PLAIN_ABSENCE = ("not_tagged", "no_filing_for_year", "not_read_in_pdf", "own_cash_not_recorded")'''
new = '''PLAIN_ABSENCE = ("not_tagged", "no_filing_for_year", "not_read_in_pdf")'''
tests = ["tests/test_basis_labels.py"]
note = "a year with no own cash recorded is listed as an unknown"

[[mutation]]
task = "p8-10"
file = "src/valor/report.py"
old = '''    kind = kind.removesuffix("_own_cash")'''
new = '''    kind = kind'''
tests = ["tests/test_basis_labels.py"]
note = "the label of an own-cash yield is not found"
```
```bash
.venv/bin/python tools/mutate.py --task p8-10
```
Esperado: `→ 13 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): the basis in every label, the own-cash rows and their source lines" -m "$TRAILERS"
```


### Task 11: La caja propia como juicio (ejecución, interrogatorio, copia de auditoría, agentes)

Parte B de la spec, el último eslabón: una caja propia es un juicio que la skill ha puesto, así que la ejecución la lista, el interrogatorio hace una pregunta obligatoria sobre ella, la copia de auditoría lleva la página que cita y los tres auditores y el juez saben leerla. Todo se enchufa donde ya está enchufado el recuento de acciones: no se inventa un mecanismo nuevo.

**Decisiones de la tarea.**
1. **`judgements.own_cash`** es la quinta clave de `JUDGEMENT_KINDS` y va **la última** (`("overrides", "restatements", "basis_readings", "share_counts", "own_cash")`). Una ejecución anterior al Plan 8 no la tiene: `judgements_of` lee una lista vacía. Cada entrada es `OwnCash.as_entry()` (Task 7). La ejecución lista **las cajas propias vigentes de la empresa principal** (como los recuentos; las de los pares no se listan, porque la tabla de pares no las usa).
2. **El PDF de la caja propia** sale en `documents` como el de un recuento (`{"id": <sha256>, "kind": "pdf_report", "url": "pdf:<sha256>", "filed": None, "text_path": None, "text_sha256": None}`) y **una sola vez** aunque lo cite también un recuento (el informe anual suele ser el mismo): `_with_count_pdfs` ya deduplica por `sha256`, solo hay que pasarle las dos listas.
3. **`own_cash` es un tipo de pregunta obligatoria** (`MANDATORY_KINDS["own_cash"] = "own_cash"`, **el último** de los cuatro, así `mandatory_items` la deja al final). Turno: `TURN_OFFSET["own_cash"] = 1` (la 1 le toca a B, la 2 a C, la 3 a A, la 4 a B; el reparto rota por id y quitar una no mueve las demás). Texto de la tabla del apartado 11: «caja propia» (`SHOWN_KIND`). Orden de baja: `valor own-cash <company> remove` (la forma real de la orden; el `<company>` queda como marcador en el mensaje) y código `own_cash_not_removed`.
4. **Quitar una caja propia no necesita `valor fetch`** (solo cambia lo que se calcula en la siguiente ejecución): comparte con el recuento de acciones el mensaje «`report-tables --run` otra vez» sin «`valor fetch`». Una tupla con nombre, `NO_FETCH = ("share_count", "own_cash")`, sustituye al `if kind == "share_count"` de hoy.
5. **La página que cita** se llama `own-cash-<id>` (como `share-count-<id>`): en la copia de auditoría es `sources/own-cash-<id>.txt`; una respuesta la cita con `"kind": "cita"` y `"source": "own-cash-<id>"`. El id es exacto (sin ceros a la izquierda, sin signo, sin otras cifras Unicode, sin mayúsculas, sin espacios): lo comprueba la misma comparación de cadena que usa el recuento.
6. **`auditcopy` se generaliza con una tabla**, `PAGE_JUDGEMENTS = {"share_counts": ("share-count", "share count"), "own_cash": ("own-cash", "own cash")}`: la clave de `judgements`, el prefijo del nombre del fichero y cómo lo llaman los mensajes. Los mensajes de error de un recuento **no cambian** («share count 1»). Un PDF que cita un recuento **y** una caja propia no tiene fichero de texto propio (se copian las dos páginas, no el PDF).
7. **El almacén copiado** (`--store`) olvida también las rutas de `own_cash.pdf_path` (`sources/own-cash-<id>.txt`). Un almacén que aún no tiene la tabla (esquema V6, copiado antes de migrar) **no falla**: se comprueba con `sqlite_master` antes del `UPDATE`.
8. **Los textos de la skill** se cambian con un guion de reemplazos con aserciones (cada texto antiguo aparece exactamente una vez, o no se escribe nada): el de los tres auditores y el del juez (dónde está la página, el esquema `override|basis_reading|share_count|own_cash`, una frase de la pregunta obligatoria), la guía `interrogation.md`, `SKILL.md` y `contract.toml`. **El contrato completo de `own-cash` entra en esta tarea y no en la 14**: el texto de la skill que nombra `valor own-cash` falla `test_every_command_and_option_the_skill_names_exists` si la orden no está en `contract.toml`. La 14 hace lo que queda del contrato (la versión y `template_version_unknown`).
9. **Los códigos de error traducidos** de `own-cash` (`own_cash_no_folder`, `own_cash_pdf_of_another_company`, `own_cash_document_conflict`, `own_cash_pdf_unreadable`) ya están escritos tal cual en `owncash.TRANSLATED` (Task 7); el contrato los lista y una prueba nueva fija que la lista del contrato es exactamente lo que la orden puede dar.

**Files**
- Modify: `src/valor/runfile.py`, `src/valor/interrogation.py`, `src/valor/auditcopy.py`, `src/valor/cli.py` (`cmd_report_tables`, `_with_count_pdfs`), `plugin/agents/value-auditor-{sonnet,opus,fable}.md`, `plugin/agents/value-judge.md`, `plugin/skills/value-analyst/{SKILL.md,contract.toml}`, `plugin/skills/value-analyst/references/interrogation.md`
- Modify (pruebas): `tests/test_run_judgements.py` (líneas 24, 25 y 74), `tests/interrogation_support.py` (`run_with`), `tests/test_interrogation_cli.py` (`ASKER`), `tests/test_share_count_judgement.py`, `tests/test_skill_agents.py`, `tests/test_audit_copy.py`, `tests/test_own_cash_cli.py`, `tests/test_skill_contract.py`, `tools/mutations.toml`
- Create: `tests/test_own_cash_judgement.py`
- No cambian, y el plan lo comprueba: `tests/test_peer_share_count.py` (llama `_count_name(c)` con un argumento: por eso `key` tiene valor por defecto) y el bloque `counts = sorted(...)` de `cmd_report_tables` (lo guardan las filas `p7-final`)

**Interfaces**
- Consumes: `owncash.OwnCash.as_entry()` (Task 7), `owncash.own_cash_for`, `owncash.TRANSLATED`; `sharecount`-style entries (`id`, `pdf_path`, `pdf_page`, `pdf_sha256`, `text_path`, `text_sha256`); la orden `valor own-cash` (Task 8).
- Produces:
  - `runfile.JUDGEMENT_KINDS` con cinco claves; `judgements_of(run)["own_cash"]`; `build_run(...)["judgements"]["own_cash"]`.
  - `interrogation.MANDATORY_KINDS`, `TURN_OFFSET`, `SHOWN_KIND`, `REMOVE_COMMAND`, `NOT_REMOVED` con la clave `own_cash`; `interrogation.NO_FETCH: tuple[str, ...]`; `interrogation.PAGE_SOURCES: dict[str, str]`; `interrogation._judgement_page(run, ident, cache) -> Source | None` (antes `_share_count_page`).
  - `auditcopy.PAGE_JUDGEMENTS: dict[str, tuple[str, str]]`; `auditcopy._cited(run) -> list[tuple[str, dict]]`; `auditcopy._count_name(entry, key="share_counts") -> str` (la llamada de un solo argumento de `tests/test_peer_share_count.py:117` sigue valiendo); `auditcopy._copy_count_page(entry, folder, seen, key) -> str`.
  - La ejecución: `judgements.own_cash: list[dict]`. La copia: `sources/own-cash-<id>.txt`, y en su `run.json` cada entrada sin `pdf_path` y con `text_path` y `text_sha256`.
  - `contract.toml`: `[commands.own-cash]` (`reads = ["id", "next"]`, 15 códigos de error, `modules = ["owncash.py"]`), `own_cash_not_removed` entre los códigos de `findings.interrogation`, `judgements.own_cash` en el vocabulario de la ejecución.

- [ ] **Step 1: Pruebas que fallan**

**1a. Pruebas existentes que cambian a propósito** (la lista de claves de los juicios y el reparto de turnos crecen):

- `tests/test_run_judgements.py`: las líneas 24 y 25 pasan a
  ```python
      assert list(judgements) == ["overrides", "restatements", "basis_readings", "share_counts", "own_cash"]
      assert list(JUDGEMENT_KINDS) == ["overrides", "restatements", "basis_readings", "share_counts",
                                       "own_cash"]
  ```
  y la línea 74 (`"share_counts": []}`) pasa a `"share_counts": [], "own_cash": []}`. Se añade al final del fichero:
  ```python
  def test_a_run_written_before_plan_8_lists_no_own_cash_and_a_damaged_entry_is_an_error():
      assert judgements_of({"judgements": {"overrides": [], "share_counts": []}})["own_cash"] == []
      with pytest.raises(RunFileError, match="judgements.own_cash"):
          judgements_of({"judgements": {"own_cash": "1"}})
  ```
- `tests/interrogation_support.py`, `run_with`:
  ```python
  def run_with(world_run: dict, overrides=(), readings=(), share_counts=(), own_cash=()) -> dict:
      """The run of the world with judgements of its own (the frozen Apple has none)."""
      run = copy.deepcopy(world_run)
      run["judgements"] = {"overrides": [{"id": i, "effect": "applied"} for i in overrides],
                           "restatements": [], "basis_readings": [{"id": i} for i in readings],
                           "share_counts": [{"id": i} for i in share_counts],
                           "own_cash": [{"id": i} for i in own_cash]}
      return run
  ```
- `tests/test_interrogation_cli.py`, línea 417: `ASKER = {"override": "A", "basis_reading": "B", "share_count": "C", "own_cash": "B"}  # the turn of id 1 of each kind` (si la línea pasa de 110 columnas, el comentario va en la línea de encima).
- `tests/test_share_count_judgement.py`: en `test_the_share_count_is_a_mandatory_kind_dealt_first_to_the_third_auditor`, el diccionario esperado de `REMOVE_COMMAND` gana `"own_cash": "valor own-cash <company> remove"` (y el de `[turn_of(kind, 1) ...] == [0, 1, 2]` se queda: solo mira los tres tipos antiguos). En `test_the_removal_message_asks_for_a_fetch_only_where_a_fetch_changes_the_figures`, la tupla del bucle pasa a `(("basis_reading", "basis_readings"), ("share_count", "share_counts"), ("own_cash", "own_cash"))` y se añade `assert "`valor fetch`" not in notes["own_cash"]`.
- `tests/test_skill_agents.py`, `test_the_mandatory_question_of_an_auditor_fits_each_kind_the_engine_asks_for`: el diccionario `wanted` gana
  ```python
              "own_cash": "For an own cash: is the cited PDF this company's annual report, and does the "
                          "cited page print this amount as cash of the company itself, apart from the money "
                          "it holds for its clients?"}
  ```
  (la coma y la llave de cierre pasan de la entrada `share_count` a esta).
- `tests/test_audit_copy.py`: `checked_note` gana el parámetro `own` y escribe la clave:
  ```python
  def checked_note(world: World, tmp_path, capsys, text, counts=(), documents=(), own=()):
      """A run with one snapshot (and the share counts and the own cash given), and a note quoting it
      that passed check-note."""
      url = "https://example.com/r"
      data = tmp_path / "data"
      seed_cache(data / "cache", url, PAGE.encode(), "2026-10-22")
      run = world.copy_to(tmp_path / "notes")
      if counts or documents or own:
          saved = json.loads(run.read_text(encoding="utf-8"))
          saved["judgements"]["share_counts"] = list(counts)
          saved["judgements"]["own_cash"] = list(own)
          saved["documents"] = [*saved["documents"], *documents]
          run.write_text(json.dumps(saved), encoding="utf-8")
      environ = {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}
      assert main(["snapshot", url, "--run", str(run), "--tier", "C"], env=environ) == 0
      ident = json.loads(capsys.readouterr().out)["id"]
      note = run.with_suffix(".md")
      note.write_text("{{valor-table:summary_figures}}\n\n" + text.format(ident=ident), encoding="utf-8")
      assert main(["render-note", str(note), str(run)], env=environ) == 0
      assert main(["check-note", str(note), str(run)], env=environ) == 0
      capsys.readouterr()
      return note, run, ident
  ```
  (el resto de la función es la de hoy: solo cambian el parámetro, la clave `own_cash` y la docstring, partida en dos líneas.)
- `tests/test_skill_contract.py`: en `test_every_json_field_the_skill_reads_is_in_the_real_output`, el conjunto `untested` gana `"own-cash"` (necesita un PDF y una empresa con fondos de clientes: `test_own_cash_cli` la ejecuta) y su comentario lo dice.

**1b. Pruebas nuevas.**

`tests/test_own_cash_judgement.py`:

```python
"""The own cash as a judgement of the run: dealt to an auditor, its page quotable, removed when the
interrogation does not support it (Task 11)."""

import json
from pathlib import Path

import pytest
import test_interrogation_record as structure
from interrogation_support import backed, question, record, run_with
from test_interrogation_answers import _count_run, cita, codes, one
from test_interrogation_cli import NOTE, _unsupported, interrogate, prepared

from valor.interrogation import (
    MANDATORY_KINDS,
    MAX_QUESTIONS,
    NOT_REMOVED,
    REMOVE_COMMAND,
    SHOWN_KIND,
    TURN_OFFSET,
    check_answers,
    final_outcome,
    interrogation_tables,
    mandatory_items,
    turn_of,
)

PLUGIN = Path(__file__).parent.parent / "plugin"


def test_the_own_cash_is_a_mandatory_kind_dealt_first_to_the_second_auditor():
    assert MANDATORY_KINDS["own_cash"] == "own_cash" and list(MANDATORY_KINDS)[-1] == "own_cash"
    assert SHOWN_KIND["own_cash"] == "caja propia"
    assert REMOVE_COMMAND["own_cash"] == "valor own-cash <company> remove"
    assert NOT_REMOVED["own_cash"] == "own_cash_not_removed"
    assert TURN_OFFSET["own_cash"] == 1
    assert [turn_of("own_cash", i) for i in (1, 2, 3, 4)] == [1, 2, 0, 1]  # B, C, A, B


def test_an_own_cash_in_the_run_needs_its_mandatory_question_from_its_auditor(aapl_world):
    run = run_with(aapl_world.run, overrides=(1,), readings=(1,), share_counts=(1,), own_cash=(1,))
    assert mandatory_items(run) == [("override", 1), ("basis_reading", 1), ("share_count", 1),
                                    ("own_cash", 1)]
    ten = [question(f"q{i}", ["A"]) for i in range(MAX_QUESTIONS)]
    asked = [question("o1", ["A"], mandatory={"kind": "override", "id": 1}),
             question("r1", ["B"], mandatory={"kind": "basis_reading", "id": 1}),
             question("s1", ["C"], mandatory={"kind": "share_count", "id": 1}),
             question("c1", ["B"], mandatory={"kind": "own_cash", "id": 1})]
    assert structure.codes(record(questions=[*ten, *asked]), run) == []
    assert structure.codes(record(questions=[*ten, *asked[:3]]), run) == ["mandatory_missing"]
    wrong = [*asked[:3], {**asked[3], "askers": ["A"]}]
    assert structure.codes(record(questions=wrong), run) == ["mandatory_asker"]


def _own_run(run, tmp_path, *, copied=False):
    """The page of a made-up PDF as the page an own cash cites: the entry of a count, filed as own cash."""
    made, text = _count_run(run, tmp_path, copied=copied)
    judged = made["judgements"]
    judged["own_cash"], judged["share_counts"] = judged["share_counts"], []
    return made, text


@pytest.mark.parametrize("copied", [False, True])
def test_a_quotation_of_the_page_an_own_cash_cites_backs_an_answer(aapl_world, tmp_path, copied):
    run, text = _own_run(aapl_world.run, tmp_path, copied=copied)
    quote = " ".join(text.split()[:10])
    assert codes(one(backed(evidence=[cita(quote, source="own-cash-1")])), run, tmp_path) == []
    other = cita("sells cars and trucks to businesses across every continent", source="own-cash-1")
    (problem,) = check_answers(one(backed(evidence=[other])), run, tmp_path)
    assert problem.code == "evidence_not_backed" and "citation_quote_not_found" in problem.message


def test_the_name_of_one_kind_of_page_does_not_open_the_page_of_the_other(aapl_world, tmp_path):
    run, text = _own_run(aapl_world.run, tmp_path)
    quote = " ".join(text.split()[:10])
    (problem,) = check_answers(one(backed(evidence=[cita(quote, source="share-count-1")])), run, tmp_path)
    assert problem.code == "evidence_not_backed" and "neither a document nor a snapshot" in problem.message
    (tmp_path / "counts").mkdir()
    counted, text = _count_run(aapl_world.run, tmp_path / "counts")
    quote = " ".join(text.split()[:10])
    (problem,) = check_answers(one(backed(evidence=[cita(quote, source="own-cash-1")])), counted, tmp_path)
    assert problem.code == "evidence_not_backed" and "neither a document nor a snapshot" in problem.message


@pytest.mark.parametrize("ident", ["own-cash-01", "own-cash-١", "own-cash-+1", "Own-Cash-1",
                                   "own-cash-1 ", "own_cash-1", "own-cash-2"])
def test_the_id_of_an_own_cash_source_is_exact(aapl_world, tmp_path, ident):
    run, text = _own_run(aapl_world.run, tmp_path)
    quote = " ".join(text.split()[:10])
    problems = check_answers(one(backed(evidence=[cita(quote, source=ident)])), run, tmp_path)
    assert [p.code for p in problems] == ["evidence_not_backed"]
    assert "neither a document nor a snapshot" in problems[0].message


def test_a_changed_pdf_and_a_missing_one_of_an_own_cash_are_said_as_what_they_are(aapl_world, tmp_path):
    run, text = _own_run(aapl_world.run, tmp_path)
    quote = " ".join(text.split()[:10])
    pdf = Path(run["judgements"]["own_cash"][0]["pdf_path"])
    pdf.write_bytes(pdf.read_bytes() + b"\n%another download")
    (problem,) = check_answers(one(backed(evidence=[cita(quote, source="own-cash-1")])), run, tmp_path)
    assert "citation_text_changed" in problem.message
    pdf.unlink()
    (problem,) = check_answers(one(backed(evidence=[cita(quote, source="own-cash-1")])), run, tmp_path)
    assert "citation_text_missing" in problem.message and "cannot be read" in problem.message


def test_an_own_cash_the_interrogation_did_not_support_must_be_removed_first(aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys, questions=[_unsupported("own_cash")],
                         note_text=NOTE.replace("no la sé.", "no la sé. La línea que daba el juicio."))
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene una marca conocida."), encoding="utf-8")
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["own_cash"] = [{"id": 1}]
    run.write_text(json.dumps(saved), encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["own_cash_not_removed"]
    message = out["problems"][0]["message"]
    assert "`valor own-cash <company> remove 1`" in message and "`report-tables --run`" in message
    # a removal changes what is calculated at the next run, not the facts
    assert "`valor fetch`" not in message
    saved["judgements"]["own_cash"] = []
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0


def test_the_table_of_section_11_names_an_own_cash_question():
    rec = record(questions=[question("c1", ["B"], mandatory={"kind": "own_cash", "id": 1})])
    finals = {q["id"]: final_outcome(q) for q in rec["questions"]}
    assert "(obligatoria: caja propia 1)" in "\n".join(interrogation_tables(rec, finals).values())


def test_the_guide_and_every_agent_say_where_the_page_of_an_own_cash_is():
    guide = " ".join((PLUGIN / "skills/value-analyst/references/interrogation.md").read_text(
        encoding="utf-8").split())
    letters = "ABC"
    later = ", ".join(f"{i} to {letters[turn_of('own_cash', i)]}" for i in (2, 3))
    assert f"own cash 1 goes to {letters[turn_of('own_cash', 1)]}, {later}" in guide
    assert '`"source": "own-cash-<id>"`' in guide
    sentence = ("for each own cash of `judgements.own_cash`, the text of the page it cites "
                "(`sources/own-cash-<id>.txt`, its `text_path`)")
    for name in ("value-auditor-sonnet", "value-auditor-opus", "value-auditor-fable", "value-judge"):
        agent = (PLUGIN / "agents" / f"{name}.md").read_text(encoding="utf-8")
        assert sentence in " ".join(agent.split()), name
```

`tests/test_audit_copy.py`, al final del fichero:

```python
def _own(pdf, ident=1):
    return {"id": ident, "fiscal_year": 2026, "amount": "548000000", "printed": "548", "scale": "millions",
            "pdf_sha256": sha256_file(pdf), "pdf_path": str(pdf), "pdf_page": 1, "quotes": ["a b c"],
            "reason": "r", "cross_check": {}}


def _own_listed(entry):  # not `_listed`: the file has one already (line 272), with another signature
    """The entry report-tables writes among the documents for the PDF a judgement cites."""
    return {"id": entry["pdf_sha256"], "kind": "pdf_report", "url": f"pdf:{entry['pdf_sha256']}",
            "filed": None, "text_path": None, "text_sha256": None}


def test_the_copy_holds_the_text_of_the_page_an_own_cash_cites_and_the_entry_points_at_it(
        aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", own=[_own(pdf)])
    out = tmp_path / "copy"
    code, made = copy(note, run, out, capsys)
    assert code == 0 and "sources/own-cash-1.txt" in made["files"]
    entry = json.loads((out / run.name).read_text(encoding="utf-8"))["judgements"]["own_cash"][0]
    page = out / "sources" / "own-cash-1.txt"
    assert entry["text_path"] == str(page) and "pdf_path" not in entry
    assert "Ordinary Shares issued 141,331,634" in page.read_text(encoding="utf-8")
    assert entry["text_sha256"] == sha256_file(page)


def test_the_pdf_of_an_own_cash_listed_among_the_documents_does_not_stop_the_copy(
        aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    own = _own(pdf)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", own=[own],
                                documents=[_own_listed(own)])
    code, made = copy(note, run, tmp_path / "copy", capsys)
    assert code == 0, made
    assert f"sources/{own['pdf_sha256']}.txt" not in made["files"]
    copied = json.loads((tmp_path / "copy" / run.name).read_text(encoding="utf-8"))
    assert own["pdf_sha256"] not in [d["id"] for d in copied["documents"]]


def test_a_share_count_and_an_own_cash_citing_one_pdf_are_two_pages_and_no_document(
        aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    count, own = _count(pdf), _own(pdf)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", counts=[count],
                                own=[own], documents=[_listed(count)])
    code, made = copy(note, run, tmp_path / "copy", capsys)
    assert code == 0, made
    assert {"sources/share-count-1.txt", "sources/own-cash-1.txt"} <= set(made["files"])
    assert f"sources/{count['pdf_sha256']}.txt" not in made["files"]


@pytest.mark.parametrize(("change", "code"), [({}, "audit_copy_source_missing"),
                                              ({"pdf_sha256": "0" * 64}, "audit_copy_source_changed")])
def test_an_own_cash_whose_pdf_is_gone_or_changed_is_not_copied(aapl_world, tmp_path, capsys, change, code):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n",
                                own=[_own(pdf) | change])
    if not change:
        pdf.unlink()
    done, out = copy(note, run, tmp_path / "copy", capsys)
    assert done == 1 and out["error"] == code and "own cash 1" in out["message"]
    assert not (tmp_path / "copy").exists()


@pytest.mark.parametrize("change", [{"id": True}, {"id": "../x"}, {"id": None}, {"pdf_page": True},
                                    {"pdf_page": "1"}])
def test_an_own_cash_with_an_odd_id_or_page_is_a_bad_id(aapl_world, tmp_path, capsys, change):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n",
                                own=[_own(pdf) | change])
    code, out = copy(note, run, tmp_path / "copy", capsys)
    assert code == 1 and out["error"] == "audit_copy_bad_id"
    assert not (tmp_path / "copy").exists()


def test_two_own_cash_of_one_id_are_a_bad_id(aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n",
                                own=[_own(pdf), _own(pdf)])
    assert copy(note, run, tmp_path / "copy", capsys)[1].get("error") == "audit_copy_bad_id"


def test_a_copy_with_its_store_carries_no_path_of_an_own_cash(aapl_world, tmp_path, capsys):
    import shutil
    import sqlite3
    from contextlib import closing

    from run_support import APPLE

    from valor.store import Store

    pdf = _page(tmp_path)
    mine = tmp_path / "mine.sqlite"
    shutil.copy(aapl_world.data_dir / "valor.sqlite", mine)
    store = Store(mine)
    store.conn.execute(
        """INSERT INTO own_cash (company_id, fiscal_year, amount, printed, scale, pdf_sha256, pdf_path,
               pdf_page, quotes, reason, reference, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (APPLE, 2023, "1", "1", "units", sha256_file(pdf), str(pdf), 1, "[]", "r", "{}", "t"))
    store.conn.commit()
    store.close()
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", own=[_own(pdf)])
    out = tmp_path / "copy"
    assert copy(note, run, out, capsys, "--store", str(mine))[0] == 0
    with closing(sqlite3.connect(out / "data" / "valor.sqlite")) as db:
        assert db.execute("SELECT pdf_path FROM own_cash").fetchall() == [("sources/own-cash-1.txt",)]
    for path in out.rglob("*"):
        if path.is_file():
            assert b"private-analyst-folder" not in path.read_bytes(), path


def test_forgetting_the_paths_of_a_store_without_the_own_cash_table_does_not_fail(tmp_path):
    import sqlite3
    from contextlib import closing

    from valor.auditcopy import _forget_paths

    db = tmp_path / "v6.sqlite"
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("CREATE TABLE document (url TEXT, raw_path TEXT, text_path TEXT)")
        conn.execute("CREATE TABLE share_count (id INTEGER PRIMARY KEY, pdf_path TEXT)")
        conn.execute("INSERT INTO share_count (pdf_path) VALUES ('/home/x/a.pdf')")
        conn.commit()
    _forget_paths(db, tmp_path / "copy", {})  # a store copied before the migration to V7
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute("SELECT pdf_path FROM share_count").fetchall() == [("sources/share-count-1.txt",)]
```

`tests/test_own_cash_cli.py`, al final (usa el `world`, `run`, `record` y `make_analysable` de las Tasks 8 y 9; arriba, el `import` de `valor.cli` pasa a `from valor.cli import READ_ONLY_COMMANDS, _with_count_pdfs, build_context, main` y se añade `from valor.runfile import judgements_of` entre `from valor.model import Source` y `from valor.store import Company, Store`):

```python
def test_report_tables_lists_the_own_cash_in_force_and_the_pdf_it_rests_on(world, tmp_path):
    env, pdf = world
    make_analysable(env)
    ident = record(env, pdf)[1]["id"]
    path = tmp_path / "notes" / "acme.json"
    assert run(env, "report-tables", "ACM", "--run", str(path))[0] == 0
    saved = json.loads(path.read_text(encoding="utf-8"))
    (entry,) = judgements_of(saved)["own_cash"]
    assert entry["id"] == ident and entry["fiscal_year"] == 2026 and entry["amount"] == "548000000"
    assert entry["pdf_page"] == 1 and entry["quotes"] and entry["cross_check"]["exceeds_liquid"] is False
    digest = entry["pdf_sha256"]
    assert [d["id"] for d in saved["documents"]].count(digest) == 1
    assert run(env, "own-cash", "ACM", "remove", str(ident))[0] == 0
    assert run(env, "report-tables", "ACM", "--run", str(path))[0] == 0  # a removed one is no judgement
    assert judgements_of(json.loads(path.read_text(encoding="utf-8")))["own_cash"] == []


def test_a_pdf_cited_by_a_count_and_by_an_own_cash_is_listed_once():
    from types import SimpleNamespace

    same, other = SimpleNamespace(pdf_sha256="a" * 64), SimpleNamespace(pdf_sha256="b" * 64)
    listed = _with_count_pdfs([], [same, other, same])
    assert listed == [{"id": digest, "kind": "pdf_report", "url": f"pdf:{digest}", "filed": None,
                       "text_path": None, "text_sha256": None} for digest in ("a" * 64, "b" * 64)]
```
(Si `report-tables ACM --run` no puede correr sobre el almacén mínimo de la prueba por algo ajeno a esta tarea, el implementador completa la preparación de `make_analysable` —nunca la salida de la orden— y lo cuenta en su informe.)

`tests/test_skill_contract.py`, al final:

```python
def test_the_errors_of_own_cash_are_the_codes_the_command_can_give():
    """What the module raises, what it translates from the share-count helpers and what a stored company
    can give."""
    from valor.owncash import TRANSLATED

    raised = set(re.findall(r'OwnCashError\(\s*"([a-z_]+)"', module_text("owncash.py")))
    given = raised | set(TRANSLATED.values()) | {"ambiguous", "not_fetched"}
    assert set(CONTRACT["commands"]["own-cash"]["errors"]) == given
```

- [ ] **Step 2: Correrlas y ver que fallan**

```bash
.venv/bin/python -m pytest -q tests/test_run_judgements.py tests/test_own_cash_judgement.py tests/test_share_count_judgement.py tests/test_audit_copy.py tests/test_own_cash_cli.py tests/test_skill_agents.py tests/test_skill_contract.py 2>&1 | tail -25
```
Esperado: fallos por `KeyError: 'own_cash'` (los mapas del interrogatorio), `own_cash` sin lista en la ejecución, `sources/own-cash-1.txt` sin copiar, `KeyError: 'own-cash'` en el contrato y las frases de los agentes sin el texto nuevo.

- [ ] **Step 3: Implementar**

**3a. `src/valor/runfile.py`.** La línea 33 pasa a

```python
JUDGEMENT_KINDS = ("overrides", "restatements", "basis_readings", "share_counts", "own_cash")
```
y el comentario de encima gana al final: `The own cash of a company that keeps its clients' money is the fifth (Plan 8).` `build_run` y `judgements_of` ya recorren la tupla: no cambian.

**3b. `src/valor/interrogation.py`.**

- `MANDATORY_KINDS` y `TURN_OFFSET` (líneas 76 a 80):
  ```python
  MANDATORY_KINDS = {"override": "overrides", "basis_reading": "basis_readings",
                     "share_count": "share_counts", "own_cash": "own_cash"}
  # The turn of a mandatory question is fixed by the judgement itself, never by its place in a list: removing
  # one override (as the interrogation may ask) must not move the turn of the others. The three offsets are
  # taken: the own cash shares the reading's, and the turn rotates with the id all the same.
  TURN_OFFSET = {"override": 0, "basis_reading": 1, "share_count": 2, "own_cash": 1}
  ```
  y el docstring de `mandatory_items` dice «the overrides, the readings, the share counts and the own cash, each by id».
- `_share_count_page` pasa a `_judgement_page`, con su tabla (el sitio de la llamada, en `_evidence_problem`, cambia el nombre):
  ```python
  # The pages a judgement cites, as sources an answer may quote: the name of the source is the prefix and the id
  # (``share-count-1``, ``own-cash-1``), and the value is where the run lists those judgements.
  PAGE_SOURCES = {"share-count": "share_counts", "own-cash": "own_cash"}


  def _judgement_page(run: dict[str, Any], ident: str, cache: dict) -> Source | None:
      """The page a share count or an own cash of the run cites, as a source an answer may quote:
      ``share-count-<id>`` or ``own-cash-<id>``. In the audit copy the entry has the text of the page
      (``text_path``); in the analyst's run it has the PDF, whose page is read here, once, into a file of the
      folder the cache keeps. ``None`` if the run has no such judgement. A page that cannot be read gives a
      source with no text, which verify refuses by its code."""
      judged = judgements_of(run)
      entry = next((c for prefix, key in PAGE_SOURCES.items() for c in judged[key]
                    if type(c.get("id")) is int and ident == f"{prefix}-{c['id']}"), None)
      if entry is None:
          return None
      if entry.get("text_path"):
          return Source(ident, "web", entry["text_path"], entry.get("text_sha256"))

      key = ("judgement-page", ident)
      if key not in cache:
          pdf, page = Path(str(entry.get("pdf_path") or "")), entry.get("pdf_page")
          # a PDF that is gone or is not the recorded one is the source itself: verify then says «changed» or
          # «cannot be read», as it does of a document, and not that the run has no text
          cache[key] = Source(ident, "web", str(pdf) if entry.get("pdf_path") else None,
                              entry.get("pdf_sha256"))
          try:
              if sha256_file(pdf) == entry.get("pdf_sha256"):
                  path = Path(cache["_scratch"]) / f"{ident}.txt"
                  try:
                      path.write_text(pdf_text.page_text(pdf, page), encoding="utf-8")
                  except pdf_text.TextError:  # a page the PDF does not have holds no quotation
                      path.write_text("", encoding="utf-8")
                  cache[key] = Source(ident, "web", str(path), sha256_file(path))
          except OSError:
              pass
      return cache[key]
  ```
  (solo cambian la tabla, la búsqueda de la entrada y la clave del caché; el resto es el cuerpo de hoy.) El sitio de la llamada, en `_evidence_problem`, pasa a `source = _judgement_page(run, str(item.get("source")), cache)`.
- `SHOWN_KIND`, `REMOVE_COMMAND`, `NOT_REMOVED` (líneas 567 a 572) ganan, cada uno, la entrada `own_cash`, y se añade la tupla de las bajas que no piden `valor fetch`:
  ```python
  SHOWN_KIND = {"override": "override", "basis_reading": "lectura de base",
                "share_count": "recuento de acciones", "own_cash": "caja propia"}
  REMOVE_COMMAND = {"override": "valor override remove", "basis_reading": "valor basis-reading remove",
                    "share_count": "valor share-count remove", "own_cash": "valor own-cash <company> remove"}
  NOT_REMOVED = {"override": "override_not_removed", "basis_reading": "basis_reading_not_removed",
                 "share_count": "share_count_not_removed", "own_cash": "own_cash_not_removed"}
  # The kinds whose removal changes what the next run calculates, not the facts a fetch stores.
  NO_FETCH = ("share_count", "own_cash")
  ```
- En `check_finals`, el comentario y la condición de `again`:
  ```python
              # an override or a reading changes the figures a fetch stores; a share count or an own cash
              # only the next run
              again = "`report-tables --run`" if item["kind"] in NO_FETCH else (
                  "`valor fetch` and `report-tables --run`")
  ```

**3c. `src/valor/auditcopy.py`.** En el docstring del módulo, las dos líneas centrales del primer párrafo pasan a (el resto no cambia):

```
run recorded; the one exception is the PDF of a share count or an own cash, which has no text and is not
listed: its page is copied instead) and, if asked, a copy of the database for the read-only commands
```
Debajo de los imports se añade la tabla y se sustituyen `_is_count_pdf`, `_count_name`, `_copy_count_page`, `_pointing_at`, `_forget_paths` y el bucle de `audit_copy`:

```python
# The judgements that cite a page of a PDF, by their key in ``judgements``: the prefix of the page in the copy
# (``sources/<prefix>-<id>.txt``) and what the messages call one.
PAGE_JUDGEMENTS = {"share_counts": ("share-count", "share count"), "own_cash": ("own-cash", "own cash")}


def _cited(run: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Every judgement of the run that cites a page, with the key of its kind in ``judgements``."""
    judgements = run.get("judgements") or {}
    return [(key, entry) for key in PAGE_JUDGEMENTS for entry in judgements.get(key, [])]


def _is_count_pdf(entry: dict[str, Any], run: dict[str, Any]) -> bool:
    """The entry ``report-tables`` writes for the PDF a share count or an own cash cites, exactly as it writes
    it: no text (the page each cites is the source, copied as ``share-count-<id>`` or ``own-cash-<id>``).
    Nothing else is skipped."""
    ident = entry.get("id")
    return (isinstance(ident, str) and entry.get("kind") == "pdf_report"
            and entry.get("url") == f"pdf:{ident}"
            and not entry.get("text_path") and entry.get("text_sha256") is None
            and any(c.get("pdf_sha256") == ident for _, c in _cited(run)))


def _count_name(entry: dict[str, Any], key: str = "share_counts") -> str:
    prefix, label = PAGE_JUDGEMENTS[key]
    ident = entry.get("id")
    if type(ident) is not int or ident < 1:  # a bool or a string would be a file name of its own
        raise AuditCopyError("audit_copy_bad_id", f"{ident!r}: the id of a {label} is a whole number")
    return f"{prefix}-{ident}"


def _copy_count_page(entry: dict[str, Any], folder: Path, seen: set[str], key: str) -> str:
    """The text of the page a share count or an own cash cites, copied as a source: the auditor and the judge
    can only read the copy, and the judgement stands on that page. A PDF that is gone, unreadable or no longer
    the one the run recorded is no copy."""
    name = _count_name(entry, key)
    if name in seen:
        raise AuditCopyError("audit_copy_bad_id", f"{name!r}: a source id appears once in the run")
    seen.add(name)
    pdf, page = Path(str(entry.get("pdf_path") or "")), entry.get("pdf_page")
    label = f"{PAGE_JUDGEMENTS[key][1]} {entry.get('id')}"
    if type(page) is not int:
        raise AuditCopyError("audit_copy_bad_id", f"{label}: the cited page is a whole number, not {page!r}")
    try:
        found = sha256_file(pdf)
        if found != entry.get("pdf_sha256"):  # before the page is read: other bytes may have fewer pages
            raise AuditCopyError("audit_copy_source_changed", f"{label}: the PDF is not the one the run "
                                 "recorded (its hash differs)")
        text = pdf_text.page_text(pdf, page)
    except (OSError, pdf_text.TextError) as exc:
        raise AuditCopyError("audit_copy_source_missing", f"{label}: the cited page cannot be read "
                             f"({getattr(exc, 'strerror', None) or exc}): the PDF is gone "
                             "or unreadable") from exc
    data = text.encode("utf-8")
    (folder / f"{name}.txt").write_bytes(data)
    return _sha(data)
```

`_pointing_at`:

```python
def _pointing_at(run: dict[str, Any], folder: Path, hashes: dict[str, str]) -> dict[str, Any]:
    """The run with every stored text read from ``folder/sources``, and every share count and own cash reading
    the text of its page there (its ``pdf_path`` is a path of the analyst's machine and does not travel)."""
    def point(entry: dict[str, Any]) -> dict[str, Any]:
        return {**entry, "text_path": str(folder / "sources" / f"{entry['id']}.txt")}

    def point_page(key: str, entry: dict[str, Any]) -> dict[str, Any]:
        kept = {k: v for k, v in entry.items() if k != "pdf_path"}
        name = _count_name(entry, key)
        return {**kept, "text_path": str(folder / "sources" / f"{name}.txt"), "text_sha256": hashes[name]}
    judgements = run.get("judgements") or {}
    # the PDF of a count has no text file in the copy: not listed, so nothing points at a missing file
    kept = [point(d) for d in run.get("documents", []) if not _is_count_pdf(d, run)]
    return {**run, "documents": kept,
            "snapshots": [point(s) for s in run.get("snapshots", [])],
            "judgements": {**judgements, **{key: [point_page(key, c) for c in judgements.get(key, [])]
                                            for key in PAGE_JUDGEMENTS}}}
```

`_forget_paths`: las dos últimas líneas de su docstring pasan a

```
    them. A share count or an own cash shows the copy's own text of its page. The file is rebuilt
    (``VACUUM``): an UPDATE alone leaves the old paths in the free pages when ``secure_delete`` is off."""
```
y, tras el `UPDATE share_count`:

```python
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'own_cash'").fetchone():
            db.execute("UPDATE own_cash SET pdf_path = 'sources/own-cash-' || id || '.txt'")
```

En `audit_copy`, el diccionario `hashes` se sustituye por

```python
        hashes = {}
        for key, entry in _cited(run):
            hashes[_count_name(entry, key)] = _copy_count_page(entry, texts, seen, key)
```

**3d. `src/valor/cli.py`.** El docstring de `_with_count_pdfs` pasa a

```
    """The documents with the PDF each share count or own cash rests on, unless the store lists it already:
    a figure of the run must trace to a source of the table. The PDF has no stored text here (the count
    cites its page), so a citation to it fails loudly, as with any document whose text is gone."""
```
(el cuerpo no cambia: solo lee `pdf_sha256`). En `cmd_report_tables` el bloque `counts = sorted(...)` de `main` (`cli.py:1389-1392`: lista **también los recuentos de los competidores**, arreglo de la `1cfcf43`) **no se toca**. Solo se sustituye la línea de `documents` que viene justo debajo por estas dos (la caja propia es la de la empresa principal: la de un competidor no entra en las tablas de la nota):

```python
    owns = own_cash_for(ctx.store, company.company_id)  # the main company's, not a peer's
    documents = _with_count_pdfs(document_entries(_documents(ctx, company)), [*counts, *owns])
```
y en `judgements={...}` de `build_run`:

```python
                judgements={"overrides": in_force, "restatements": restated_figures(accounts),
                            "basis_readings": readings,
                            "share_counts": [c.as_entry() for c in counts],
                            "own_cash": [o.as_entry() for o in owns]}))
```
(`own_cash_for` ya está importado desde la Task 8.)

**3e. Los textos de la skill.** Guardar el guion siguiente **fuera del árbol** (por ejemplo `$TMPDIR/edit_texts.py`), correrlo desde la raíz del repositorio y no añadirlo al repositorio. Cada texto antiguo aparece exactamente una vez; si alguno no, el guion lo dice y no escribe nada de ese fichero:

```python
"""Task 11: the texts of the plugin that name the kinds of mandatory question. Each replacement must find its
old text exactly once, or nothing is written."""
from pathlib import Path

PLUGIN = Path("plugin")
SKILL = PLUGIN / "skills" / "value-analyst"


def replace(path: Path, pairs: list[tuple[str, str]]) -> None:
    text = path.read_text(encoding="utf-8")
    for old, new in pairs:
        assert text.count(old) == 1, (path.name, old[:60])
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")


for name in ("sonnet", "opus", "fable"):
    replace(PLUGIN / "agents" / f"value-auditor-{name}.md", [
        ("`judgements.share_counts`, the text of the page it cites (`sources/share-count-<id>.txt`, its `text_path`),\n"
         "and `MANIFEST.json`.",
         "`judgements.share_counts`, the text of the page it cites (`sources/share-count-<id>.txt`, its `text_path`),\n"
         "for each own cash of `judgements.own_cash`, the text of the page it cites (`sources/own-cash-<id>.txt`,\n"
         "its `text_path`), and `MANIFEST.json`."),
        ('"mandatory": {"kind": "override|basis_reading|share_count", "id"',
         '"mandatory": {"kind": "override|basis_reading|share_count|own_cash", "id"'),
        ("one per mapping override, basis reading or share count of the\nrun (`judgements` in the run file)",
         "one per mapping override, basis reading, share count or own cash of the\nrun (`judgements` in the run file)"),
        ("at that date, as the cited page prints them? A figure",
         "at that date, as the cited page prints them? For an own cash: is the cited PDF this company's annual\n"
         "report, and does the cited page print this amount as cash of the company itself, apart from the money it\n"
         "holds for its clients? A figure"),
    ])

replace(PLUGIN / "agents" / "value-judge.md", [
    ("(`sources/share-count-<id>.txt`, its `text_path`)) and the path of your brief inside it",
     "(`sources/share-count-<id>.txt`, its `text_path`), and for each own cash of `judgements.own_cash`, the text\n"
     "of the page it cites (`sources/own-cash-<id>.txt`, its `text_path`)) and the path of your brief inside it"),
])

replace(SKILL / "references" / "interrogation.md", [
    ("readings of `judgements.basis_readings` and the share counts of `judgements.share_counts`. Its turn is\n"
     "fixed by its id:",
     "readings of `judgements.basis_readings`, the share counts of `judgements.share_counts` and the own cash\n"
     "of `judgements.own_cash`. Its turn is fixed by its id:"),
    ("to B, 2 to C, 3 to A; share count 1 goes to C, 2 to A, 3 to B. Removing one judgement never moves the\n"
     "turn of the others.",
     "to B, 2 to C, 3 to A; share count 1 goes to C, 2 to A, 3 to B; own cash 1 goes to B, 2 to C, 3 to A.\n"
     "Removing one judgement never moves the turn of the others."),
    ("`\"basis_reading\"`, or `\"share_count\"`), asked by that auditor alone, outside its cap. The page a share\n"
     "count cites is in each copy as `sources/share-count-<id>.txt` (its `text_path` in `judgements.share_counts`):\n"
     "an answer may quote it as `\"kind\": \"cita\"` with `\"source\": \"share-count-<id>\"`, and the quotation must be\n"
     "in that page.",
     "`\"basis_reading\"`, `\"share_count\"` or `\"own_cash\"`), asked by that auditor alone, outside its cap. The\n"
     "page a share count cites is in each copy as `sources/share-count-<id>.txt` (its `text_path` in\n"
     "`judgements.share_counts`): an answer may quote it as `\"kind\": \"cita\"` with `\"source\":\n"
     "\"share-count-<id>\"`, and the quotation must be in that page. The page an own cash cites is in each copy\n"
     "as `sources/own-cash-<id>.txt` (its `text_path` in `judgements.own_cash`), and an answer quotes it with\n"
     "`\"source\": \"own-cash-<id>\"` in the same way."),
    ("`override_not_removed` (or `basis_reading_not_removed`, or `share_count_not_removed`), the interrogation\n"
     "   did not support that judgement: `valor override remove <id>` (or `valor basis-reading remove <id>`,\n"
     "   or `valor share-count remove <id>`), `valor fetch <TICKER> --years 12` (not after a share count),\n",
     "`override_not_removed` (or `basis_reading_not_removed`, `share_count_not_removed` or\n"
     "   `own_cash_not_removed`), the interrogation\n"
     "   did not support that judgement: `valor override remove <id>` (or `valor basis-reading remove <id>`,\n"
     "   `valor share-count remove <id>` or `valor own-cash <company> remove <id>`), `valor fetch <TICKER>\n"
     "   --years 12` (not after a share count or an own cash),\n"),
    ("now say `missing:no_mapping` (after a share count, where the market capitalisation is now\n"
     "   missing),",
     "now say `missing:no_mapping` (after a share count, where the market capitalisation is now\n"
     "   missing; after an own cash, where the rows «solo caja propia» are gone),"),
])

replace(SKILL / "SKILL.md", [
    ("   - Every override, every reading and every share count will be a mandatory question of the interrogation.\n"
     "     To take one back: `valor override remove <id>`, `valor basis-reading remove <id>` or `valor share-count\n"
     "     remove <id>`; after an override or a reading,",
     "   - A company that holds client funds and whose annual report states how much of its cash is its own:\n"
     "     record the figure of the latest fiscal year (one figure; the figure of an earlier year only when the\n"
     "     note argues from it),\n"
     "     with `valor own-cash <TICKER> --fiscal-year <year> --amount <figure as printed> --scale <units|thousands|\n"
     "     millions|billions> --pdf <path> --page <N> --quote \"<line as printed>\" --reason \"<why>\"` (the same\n"
     "     rules as a share count: the digits as printed, every quotation on that page, `--url` and `--published`\n"
     "     when the PDF came from the web). It is a second basis of the net debt and the enterprise value, never a\n"
     "     replacement of the first: the tables show both. If the report does not state it, record nothing: say\n"
     "     so in «Lo que no sé» and warn in the summary that the single basis overstates the cash.\n"
     "   - Every override, every reading, every share count and every own cash will be a mandatory question of the\n"
     "     interrogation. To take one back: `valor override remove <id>`, `valor basis-reading remove <id>`,\n"
     "     `valor share-count remove <id>` or `valor own-cash <TICKER> remove <id>`; after an override or a\n"
     "     reading,"),
    ("`override_not_removed`, `basis_reading_not_removed` and\n"
     "   `share_count_not_removed` need the removal (`valor share-count remove <id>` needs no `valor fetch`; the\n"
     "   others need `valor fetch <TICKER>`)",
     "`override_not_removed`, `basis_reading_not_removed`,\n"
     "   `share_count_not_removed` and `own_cash_not_removed` need the removal (`valor share-count remove <id>`\n"
     "   needs no `valor fetch`, and neither does `valor own-cash <TICKER> remove <id>`; the\n"
     "   others need `valor fetch <TICKER>`)"),
])

replace(SKILL / "contract.toml", [
    ('modules = ["sharecount.py"]\n',
     'modules = ["sharecount.py"]\n'
     "\n"
     "[commands.own-cash]\n"
     'reads = ["id", "next"]\n'
     'errors = ["own_cash_unknown_company", "own_cash_year_not_stored", "own_cash_no_client_funds", '
     '"own_cash_no_text_layer", "own_cash_quote_not_on_page", "own_cash_amount_not_quoted", "own_cash_exists", '
     '"own_cash_not_found", "own_cash_no_folder", "own_cash_pdf_of_another_company", '
     '"own_cash_document_conflict", "own_cash_pdf_unreadable", "usage", "ambiguous", "not_fetched"]\n'
     'modules = ["owncash.py"]\n'),
    ('"share_count_not_removed", ', '"share_count_not_removed", "own_cash_not_removed", '),
    ('"judgements.share_counts", ', '"judgements.share_counts", "judgements.own_cash", '),
])
```

```bash
python3 "$TMPDIR/edit_texts.py"
git diff --stat plugin
```
Esperado: seis ficheros cambiados (los tres auditores, el juez, `SKILL.md`, `interrogation.md`) más `contract.toml`: siete.

- [ ] **Step 4: Pasan, y la suite entera con `ruff`**

```bash
.venv/bin/python -m pytest -q tests/test_run_judgements.py tests/test_own_cash_judgement.py tests/test_share_count_judgement.py tests/test_audit_copy.py tests/test_own_cash_cli.py tests/test_skill_agents.py tests/test_skill_contract.py tests/test_interrogation_record.py tests/test_interrogation_answers.py tests/test_interrogation_cli.py tests/test_peer_share_count.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```
Si `test_skill_contract.py` se queja de una palabra del texto nuevo («`x` is neither a field nor a code of the command»), la palabra no debe llevar comillas de código en el texto (se escribe en llano) o entrar en el contrato, no se silencia la prueba.

- [ ] **Step 5: Mutaciones (`p8-11`)**

Añadir al final de `tools/mutations.toml`:

```toml
[[mutation]]
task = "p8-11"
file = "src/valor/runfile.py"
old = '''JUDGEMENT_KINDS = ("overrides", "restatements", "basis_readings", "share_counts", "own_cash")'''
new = '''JUDGEMENT_KINDS = ("overrides", "restatements", "basis_readings", "share_counts")'''
tests = ["tests/test_run_judgements.py", "tests/test_own_cash_judgement.py"]
note = "the run does not list the own cash"

[[mutation]]
task = "p8-11"
file = "src/valor/interrogation.py"
old = '''                   "share_count": "share_counts", "own_cash": "own_cash"}'''
new = '''                   "share_count": "share_counts"}'''
tests = ["tests/test_own_cash_judgement.py", "tests/test_share_count_judgement.py"]
note = "the own cash is no mandatory question"

[[mutation]]
task = "p8-11"
file = "src/valor/interrogation.py"
old = '''TURN_OFFSET = {"override": 0, "basis_reading": 1, "share_count": 2, "own_cash": 1}'''
new = '''TURN_OFFSET = {"override": 0, "basis_reading": 1, "share_count": 2, "own_cash": 2}'''
tests = ["tests/test_own_cash_judgement.py"]
note = "the own cash goes to another auditor"

[[mutation]]
task = "p8-11"
file = "src/valor/interrogation.py"
old = '''"own_cash": "own_cash_not_removed"}'''
new = '''"own_cash": "share_count_not_removed"}'''
tests = ["tests/test_own_cash_judgement.py", "tests/test_share_count_judgement.py"]
note = "an unsupported own cash is refused with the code of a share count"

[[mutation]]
task = "p8-11"
file = "src/valor/interrogation.py"
old = '''PAGE_SOURCES = {"share-count": "share_counts", "own-cash": "own_cash"}'''
new = '''PAGE_SOURCES = {"share-count": "share_counts"}'''
tests = ["tests/test_own_cash_judgement.py"]
note = "an answer cannot quote the page of an own cash"

[[mutation]]
task = "p8-11"
file = "src/valor/interrogation.py"
old = '''NO_FETCH = ("share_count", "own_cash")'''
new = '''NO_FETCH = ("share_count",)'''
tests = ["tests/test_own_cash_judgement.py", "tests/test_share_count_judgement.py"]
note = "removing an own cash asks for a fetch"

[[mutation]]
task = "p8-11"
file = "src/valor/interrogation.py"
old = '''"own_cash": "valor own-cash <company> remove"}'''
new = '''"own_cash": "valor own-cash remove"}'''
tests = ["tests/test_own_cash_judgement.py", "tests/test_share_count_judgement.py"]
note = "the removal command of an own cash is not the real one"

[[mutation]]
task = "p8-11"
file = "src/valor/auditcopy.py"
old = '''PAGE_JUDGEMENTS = {"share_counts": ("share-count", "share count"), "own_cash": ("own-cash", "own cash")}'''
new = '''PAGE_JUDGEMENTS = {"share_counts": ("share-count", "share count")}'''
tests = ["tests/test_audit_copy.py"]
note = "the copy holds no page of an own cash"

[[mutation]]
task = "p8-11"
file = "src/valor/auditcopy.py"
old = '''            db.execute("UPDATE own_cash SET pdf_path = 'sources/own-cash-' || id || '.txt'")'''
new = '''            db.execute("UPDATE own_cash SET pdf_path = pdf_path")'''
tests = ["tests/test_audit_copy.py"]
note = "the copied store keeps the path of the analyst's PDF"

[[mutation]]
task = "p8-11"
file = "src/valor/auditcopy.py"
old = '''        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'own_cash'").fetchone():'''
new = '''        if True:'''
tests = ["tests/test_audit_copy.py"]
note = "a store copied before the V7 migration breaks the copy"

[[mutation]]
task = "p8-11"
file = "src/valor/cli.py"
old = '''                            "own_cash": [o.as_entry() for o in owns]}))'''
new = '''                            "own_cash": []}))'''
tests = ["tests/test_own_cash_cli.py"]
note = "report-tables forgets to list the own cash"

[[mutation]]
task = "p8-11"
file = "src/valor/cli.py"
old = '''document_entries(_documents(ctx, company)), [*counts, *owns])'''
new = '''document_entries(_documents(ctx, company)), counts)'''
tests = ["tests/test_own_cash_cli.py"]
note = "the PDF of an own cash is not among the documents"

[[mutation]]
task = "p8-11"
file = "src/valor/interrogation.py"
old = '''"basis_reading": "basis_readings",
                   "share_count": "share_counts", "own_cash": "own_cash"}'''
new = '''"basis_reading": "basis_readings",
                   "own_cash": "own_cash"}'''
tests = ["tests/test_share_count_judgement.py", "tests/test_interrogation_record.py"]
note = "the share count is not a mandatory question"

[[mutation]]
task = "p8-11"
file = "src/valor/interrogation.py"
old = '''NO_FETCH = ("share_count", "own_cash")'''
new = '''NO_FETCH = ("own_cash",)'''
tests = ["tests/test_share_count_judgement.py"]
note = "a share count is told to fetch again"

[[mutation]]
task = "p8-11"
file = "src/valor/interrogation.py"
old = '''source = _judgement_page(run, str(item.get("source")), cache)'''
new = '''source = None'''
tests = ["tests/test_interrogation_answers.py", "tests/test_own_cash_judgement.py"]
note = "an answer cannot cite the page of a share count or of an own cash"

[[mutation]]
task = "p8-11"
file = "src/valor/interrogation.py"
old = '''if type(c.get("id")) is int and ident == f"{prefix}-{c['id']}"), None)'''
new = '''if str(c.get("id")) in ident), None)'''
tests = ["tests/test_interrogation_answers.py", "tests/test_own_cash_judgement.py"]
note = "the id of a page source has aliases"

[[mutation]]
task = "p8-11"
file = "src/valor/auditcopy.py"
old = '''            hashes[_count_name(entry, key)] = _copy_count_page(entry, texts, seen, key)'''
new = '''            hashes[_count_name(entry, key)] = "0" * 64'''
tests = ["tests/test_audit_copy.py"]
note = "the copy does not hold the page of a share count or of an own cash"
```

Las cinco últimas filas (`p8-11`) existen porque la Task 11 reescribe el texto que guardaban las filas `p7-8` de esos mismos sitios (`MANDATORY_KINDS`, `if item["kind"] == "share_count"`, `_share_count_page(`, la comprensión de `share-count-{c['id']}` y `hashes = {_count_name(c)…}`): esas filas viejas dejan de encontrar su `old` (ver «Mutaciones» arriba, regla de solo añadir) y lo que guardaban lo guardan ahora estas.
```bash
.venv/bin/python tools/mutate.py --task p8-11
```
Esperado: `→ 17 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add -A src tests tools/mutations.toml plugin
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(own-cash): the own cash as a judgement of the run, of the interrogation and of the audit copy" -m "$TRAILERS"
```


### Task 12: La versión de la plantilla y el anexo técnico (Parte D, el motor)

Parte D de la spec, la mitad del motor: la corrida dice con qué plantilla se escribió la nota, `report-tables --run` escribe la 2, y `check-delivery` pide las trece secciones (la 13 es «Anexo técnico») a una corrida 2 y las doce de siempre a una corrida 1. Las notas viejas (Pluxee y Golar congeladas) siguen pasando porque su corrida no trae el campo y «sin campo» es «versión 1». La leyenda por versión es la Task 13; el resto de la plantilla (el resumen) y el texto de la skill, la Task 14. La plantilla de la skill gana **el anexo en esta misma tarea**: sus pruebas la pasan por una corrida de versión 2 (la de `report-tables`), y con doce secciones darían `section_missing`.

**Decisiones de la tarea.**
1. **El campo se llama `template_version`**, es un entero (`1` o `2`) y va **en la raíz de la corrida**, junto a `format` y `engine`. Ausente es `1`. Presente y que no sea un `int` de verdad (ni `True`, ni `2.0`, ni `"2"`, ni `None`) o que no esté en `(1, 2)` es **desconocido**.
2. **El código de error es `template_version_unknown`** (la spec dice «su propio código» y no lo nombra). Lo dan, **antes de leer nada más y sin escribir nada**, `check-note`, `check-delivery`, `render-pdf` y `check-pdf`. No es un hallazgo de `check-delivery` sino un error de la orden (código de salida 1, sin `not_deliverable` de por medio): una corrida que el motor no sabe leer no se puede juzgar. `render-note`, `snapshot`, `interrogation` y `audit-copy` no miran el campo (una prueba lo fija).
3. **Dónde vive**: en `valor.template` (módulo hoja que ya conoce las secciones): `SECTIONS_V1` (las doce de hoy), `SECTIONS_V2 = (*SECTIONS_V1, "anexo técnico")`, `ANNEX_SECTION = 12`, `TEMPLATE_VERSIONS = (1, 2)`, `TEMPLATE_VERSION = 2`, `template_version(run)`, `sections_of(version)` y `TemplateVersionError`. El nombre suelto `SECTIONS` **desaparece** (ya no hay «la» lista): los dos sitios que lo importaban en pruebas pasan a decir `SECTIONS_V1` (`test_template`) y `SECTIONS_V2` (`test_skill_template`, porque la plantilla ya tiene el anexo). `UNKNOWN_SECTION` e `INTERROGATION_SECTION` siguen siendo 10 y 11, así que el interrogatorio no cambia. **La plantilla** (`templates/note.md`) cambia aquí solo las secciones 10 a 12: la 10 pierde la tabla `unknowns` y dice que la lista del motor está en el anexo; la 11 se queda con el marcador del interrogatorio; la 12 lleva `unknowns` y `sources`. El resumen y los textos de la skill son de la Task 14. `section(text, number)` indexa `SECTIONS_V2`, que empieza igual que la V1.
4. **El anexo es la sección `## 12. Anexo técnico`**, la última, y lleva solo tablas del motor (`unknowns`, `sources`). `check-delivery` pide que **exista y vaya en su sitio**; **no** exige qué tablas lleva (hoy tampoco exige en qué sección va cada tabla: pide que todas las de la corrida estén pegadas en algún sitio). `outside_10_and_11` **no** cambia: el anexo no es un sitio donde se retire una frase, y la regla de los pasajes cambiados tras el interrogatorio le vale como a cualquier otra sección (lo dice la spec).
5. **«Dos lecturas»** no tiene código nuevo: es un párrafo del resumen, y la revisión de palabras de veredicto (`VERDICT`, `verdict_in_note`) ya lee toda la prosa fuera de las tablas. Esta tarea **fija con pruebas** que lo cubre (spec, Parte D). Que el párrafo exista no se exige (una nota sin auditores con tesis contraria no tiene qué poner).
6. **El mensaje de `section_order`** cita el último título de su versión («0 «Resumen» to 11 «Interrogatorio»» en la 1, «… to 12 «Anexo técnico»» en la 2): el de la versión 1 queda **byte a byte** como hoy.
7. **El límite de dos páginas del resumen** (`summary_too_long`) ya existe y no se toca; su prueba con once filas y la leyenda nueva es de la Task 13, que es la que cambia lo que ocupa.
8. **La fixture `delivery_support`** pasa a escribir notas de versión 2 por defecto (anexo al final, el marcador de `interrogation` justo debajo del título de la sección 11) y a poder escribir las de versión 1 (`version=1`: sin campo en la corrida, `unknowns` en la 10 y `sources` en la 11, como hasta ahora). Así el mismo `check-delivery` real recorre las dos.

**Files**
- Modify: `src/valor/template.py`, `src/valor/runfile.py` (`build_run`), `src/valor/delivery.py` (`check_template`), `src/valor/cli.py` (el ayudante `_known_template` y las cuatro órdenes), `plugin/skills/value-analyst/contract.toml` (los errores de las cuatro órdenes), `plugin/skills/value-analyst/templates/note.md` (secciones 10 a 12)
- Modify (pruebas): `tests/delivery_support.py`, `tests/test_template.py`, `tests/test_skill_template.py`, `tests/test_check_delivery.py`, `tools/mutations.toml`
- Create: `tests/test_template_version.py`

**Interfaces**
- Consumes: `tablesyntax.table_blocks` (ya lo usa `template`), `runfile.load_run`, `cli.CliError`.
- Produces:
  - `template.SECTIONS_V1: tuple[str, ...]` (12), `template.SECTIONS_V2: tuple[str, ...]` (13), `template.ANNEX_TITLE = "anexo técnico"`, `template.ANNEX_SECTION = 12`, `template.TEMPLATE_VERSIONS = (1, 2)`, `template.TEMPLATE_VERSION = 2`.
  - `template.TemplateVersionError(Exception)`.
  - `template.template_version(run: dict[str, Any]) -> int` (1 si falta el campo; `TemplateVersionError` si es desconocido).
  - `template.sections_of(version: int) -> tuple[str, ...]` (`SECTIONS_V2` si `version == 2`, si no `SECTIONS_V1`).
  - `runfile.build_run(...)["template_version"] == 2`.
  - `cli._known_template(run: dict[str, Any]) -> dict[str, Any]`: devuelve la misma corrida o lanza `CliError("template_version_unknown", ...)`.
  - `check-note`, `check-delivery`, `render-pdf`, `check-pdf`: error `template_version_unknown`.
  - Pruebas: `delivery_support.note_text(order, version=2)`, `delivery_support.complete(world, folder, capsys, version=2)`.

- [ ] **Step 1: Pruebas que fallan**

**1a. Pruebas existentes que cambian a propósito** (el nombre `SECTIONS` desaparece y la nota de la fixture pasa a tener anexo):

- `tests/test_template.py`: la importación pasa a `from valor.template import (ANNEX_SECTION, INTERROGATION_SECTION, SECTIONS_V1, SECTIONS_V2, UNKNOWN_SECTION, TemplateVersionError, section, sections, sections_of, template_version, title)` (sin `SECTIONS`; se añade `import pytest` encima, en su bloque de `import x`), y la línea 28 pasa a
  ```python
      assert SECTIONS_V1[UNKNOWN_SECTION] == "lo que no sé"
      assert SECTIONS_V1[INTERROGATION_SECTION] == "interrogatorio"
  ```
- `tests/test_skill_template.py`: la importación `from valor.template import SECTIONS, sections` pasa a `from valor.template import SECTIONS_V2, sections` y el cuerpo de `test_the_sections_of_the_template_are_the_engines_in_order` a `assert [s.title for s in sections(TEMPLATE)] == list(SECTIONS_V2)`. Se añade una prueba que fija qué lleva el anexo:
  ```python
  def test_the_annex_holds_the_engines_unknowns_and_sources_and_section_10_only_the_analysts_list():
      from valor.template import ANNEX_SECTION, UNKNOWN_SECTION, section

      annex, unknown = section(TEMPLATE, ANNEX_SECTION), section(TEMPLATE, UNKNOWN_SECTION)
      assert annex is not None and unknown is not None
      assert TABLE.findall(annex.body(TEMPLATE)) == ["unknowns", "sources"]
      assert TABLE.findall(unknown.body(TEMPLATE)) == []
      assert "anexo técnico" in unknown.body(TEMPLATE)
  ```
- `tests/delivery_support.py`. Edición 1, la cabecera del módulo: «the note with the twelve sections of the template» pasa a «the note with the sections of the template (twelve, thirteen from template version 2)». Edición 2, `note_text`:

  ```python
  # antes
  def note_text(order: list[str]) -> str:
      """The note of the analysis: every table of the run where the template puts it (``order``)."""
      return f"""# Apple (AAPL)
  ```
  ```python
  # después
  def note_text(order: list[str], version: int = 2) -> str:
      """The note of the analysis: every table of the run where the template puts it (``order``). Version
      1 is the twelve sections (the engine's unknowns in 10, the sources in 11); version 2 adds the annex
      «Anexo técnico», where those two tables go, and leaves 10 with the analyst's own list."""
      if version == 1:
          unknown = "{{valor-table:unknowns}}\n\nLa cuota de mercado en servicios no la sé."
          tail = "{{valor-table:sources}}\n"
      else:
          unknown = "La cuota de mercado en servicios no la sé. Lo que el motor no sabe, en el anexo técnico."
          tail = "## 12. Anexo técnico\n\n{{valor-table:unknowns}}\n\n{{valor-table:sources}}\n"
      return f"""# Apple (AAPL)
  ```
  y el final de la cadena `f"""` (las dos secciones últimas):
  ```text
  ## 10. Lo que no sé

  {{{{valor-table:unknowns}}}}

  La cuota de mercado en servicios no la sé.

  ## 11. Interrogatorio

  {{{{valor-table:sources}}}}
  """
  ```
  pasa a
  ```text
  ## 10. Lo que no sé

  {unknown}

  ## 11. Interrogatorio

  {tail}"""
  ```
  Edición 3, `complete`:
  ```python
  # antes
  def complete(world: World, folder: Path, capsys) -> Analysis:
      """Every step, in the skill's order."""
      run = world.copy_to(folder)
      saved = json.loads(run.read_text(encoding="utf-8"))
      saved["judgements"]["restatements"] = []  # the frozen cache keeps only the last 10-K: nothing to cite
      run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
      note = run.with_suffix(".md")
      note.write_text(note_text(saved["order"]), encoding="utf-8")
  ```
  ```python
  # después
  def complete(world: World, folder: Path, capsys, version: int = 2) -> Analysis:
      """Every step, in the skill's order, for the template ``version`` (1: a run without the field, as one
      written before Plan 8)."""
      run = world.copy_to(folder)
      saved = json.loads(run.read_text(encoding="utf-8"))
      saved["judgements"]["restatements"] = []  # the frozen cache keeps only the last 10-K: nothing to cite
      if version == 1:
          del saved["template_version"]
      assert saved.get("template_version", 1) == version
      run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
      note = run.with_suffix(".md")
      note.write_text(note_text(saved["order"], version), encoding="utf-8")
  ```
  y la línea que añade el marcador del interrogatorio:
  ```python
  # antes
      note.write_text(audited + "\n{{valor-table:interrogation}}\n", encoding="utf-8")
  ```
  ```python
  # después
      heading = "## 11. Interrogatorio\n"
      assert audited.count(heading) == 1
      note.write_text(audited.replace(heading, heading + "\n{{valor-table:interrogation}}\n", 1),
                      encoding="utf-8")
  ```
  (En la versión 1 el marcador queda **antes** de `sources`, en la misma sección 11; da igual: las dos tablas están y `check-delivery` pide que estén, no su orden.)

**1b. Pruebas nuevas.**

Se añaden al final de `tests/test_template.py`:

```python
def test_the_annex_is_the_thirteenth_section_and_the_first_twelve_do_not_move():
    assert len(SECTIONS_V1) == 12 and len(SECTIONS_V2) == 13
    assert SECTIONS_V2[:12] == SECTIONS_V1 and SECTIONS_V2[ANNEX_SECTION] == "anexo técnico"
    assert sections_of(1) == SECTIONS_V1 and sections_of(2) == SECTIONS_V2


def test_the_annex_is_found_as_a_section_after_the_interrogation():
    text = TEXT + "\n## 12. Anexo técnico\n\nTablas.\n"
    annex = section(text, ANNEX_SECTION)
    assert annex is not None and annex.body(text).strip() == "Tablas."
    assert section(TEXT, ANNEX_SECTION) is None
    last = section(text, INTERROGATION_SECTION)
    assert last is not None and last.end == annex.start


def test_a_run_without_the_field_is_version_1_and_only_1_and_2_are_known():
    assert template_version({}) == 1
    assert template_version({"template_version": 1}) == 1
    assert template_version({"template_version": 2}) == 2


@pytest.mark.parametrize("found", [0, 3, -1, "2", 2.0, True, None, [2], {"v": 2}])
def test_any_other_version_is_refused_with_what_the_run_said(found):
    with pytest.raises(TemplateVersionError) as raised:
        template_version({"template_version": found})
    assert repr(found) in str(raised.value) and "1 and 2" in str(raised.value)
```

`tests/test_template_version.py` (nuevo):

```python
"""The template version of a run (Plan 8, part D): ``report-tables --run`` writes 2; a run that says nothing
is 1; one that says anything else is refused by the four commands that judge a note, before they read
anything else and without writing a file."""

import inspect
import json

import pytest
from interrogation_support import run_with

import valor.cli as cli
from valor.cli import main
from valor.interrogation import with_interrogation
from valor.runfile import build_run
from valor.template import TEMPLATE_VERSION


def test_report_tables_writes_the_current_version_into_the_run(aapl_world):
    assert TEMPLATE_VERSION == 2
    assert aapl_world.run["template_version"] == 2
    built = build_run(company="X", ticker=None, company_id="x", as_of="2026-12-05", params={}, order=[],
                      tables={}, references={}, documents=[], snapshots=[], engine="test")
    assert built["template_version"] == 2


def test_the_version_survives_the_interrogation_that_rewrites_the_run(aapl_world):
    written = with_interrogation(run_with(aapl_world.run), {"interrogation": "x"}, "0" * 64, {})
    assert written["template_version"] == 2


def folder_of(world, tmp_path, version):
    """The run of the world with ``template_version`` set to ``version``, a note and a PDF name beside it."""
    run = world.copy_to(tmp_path)
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["template_version"] = version
    run.write_text(json.dumps(saved), encoding="utf-8")
    note = run.with_suffix(".md")
    note.write_text("# Apple (AAPL)\n\n## Resumen\n\nTexto.\n", encoding="utf-8")
    return note, run


@pytest.mark.parametrize("version", [3, 0, "2", 2.0, True, None, [2]])
@pytest.mark.parametrize("command", ["check-note", "check-delivery", "render-pdf", "check-pdf"])
def test_the_four_commands_refuse_an_unknown_version_and_write_nothing(aapl_world, tmp_path, capsys,
                                                                        command, version):
    note, run = folder_of(aapl_world, tmp_path, version)
    target = tmp_path / "Apple (AAPL) 2026-10-22.pdf" if command == "check-pdf" else note
    before = sorted(p.name for p in tmp_path.iterdir())
    capsys.readouterr()
    code = main([command, str(target), str(run)])
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "template_version_unknown"
    assert "template version" in out["message"] and repr(version) in out["message"]
    assert sorted(p.name for p in tmp_path.iterdir()) == before


@pytest.mark.parametrize("version", [None, 1, 2])
def test_a_known_version_or_none_is_not_refused_by_check_note(aapl_world, tmp_path, capsys, version):
    note, run = folder_of(aapl_world, tmp_path, 1)
    saved = json.loads(run.read_text(encoding="utf-8"))
    if version is None:
        del saved["template_version"]
    else:
        saved["template_version"] = version
    run.write_text(json.dumps(saved), encoding="utf-8")
    capsys.readouterr()
    main(["check-note", str(note), str(run)])
    out = json.loads(capsys.readouterr().out)
    assert out.get("error") != "template_version_unknown"


def test_render_note_does_not_look_at_the_version(aapl_world, tmp_path, capsys):
    note, run = folder_of(aapl_world, tmp_path, 3)
    note.write_text("# Apple\n\n{{valor-table:summary_figures}}\n", encoding="utf-8")
    capsys.readouterr()
    assert main(["render-note", str(note), str(run)], env={"VALOR_DATA_DIR": str(tmp_path / "nowhere")}) == 0


@pytest.mark.parametrize("name", ["cmd_render_note", "cmd_snapshot", "cmd_interrogation", "cmd_audit_copy"])
def test_the_other_note_commands_never_ask_for_the_version(name):
    assert "_known_template" not in inspect.getsource(getattr(cli, name))
```

Al final de `tests/test_check_delivery.py` (y en la cabecera `from delivery_support import FILING, complete` queda igual) se añaden, con su propia fixture de módulo:

```python
@pytest.fixture(scope="module")
def old_analysis(aapl_world, tmp_path_factory):
    """The same analysis written for template version 1: no field in the run, twelve sections."""
    class Quiet:
        def readouterr(self):
            return None
    return complete(aapl_world, tmp_path_factory.mktemp("delivery-v1"), Quiet(), version=1)


def test_an_analysis_of_template_version_1_still_passes_check_delivery(old_analysis, capsys):
    """The frozen deliveries (Pluxee, Golar) were written before the field existed: a run without it is
    version 1, twelve sections and no annex, and it passes as it did."""
    run = json.loads(old_analysis.run.read_text(encoding="utf-8"))
    text = old_analysis.note.read_text(encoding="utf-8")
    assert "template_version" not in run and "## 12." not in text
    code, out = deliver(old_analysis.note, old_analysis.run, capsys)
    assert code == 0 and out["ok"] is True


def test_the_same_note_declared_version_2_lacks_the_annex(old_analysis):
    run = json.loads(old_analysis.run.read_text(encoding="utf-8"))
    text = old_analysis.note.read_text(encoding="utf-8")
    assert template_codes(text, run) == []
    run["template_version"] = 1
    assert template_codes(text, run) == []
    run["template_version"] = 2
    assert template_codes(text, run) == ["section_missing"]


def test_a_version_2_note_needs_the_annex_last_and_in_its_place(analysis):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    assert run["template_version"] == 2 and "## 12. Anexo técnico" in text
    assert template_codes(text, run) == []
    assert template_codes(text.replace("## 12. Anexo técnico", "## 12. Apéndice"), run) == ["section_missing"]
    swapped = (text.replace("## 11. Interrogatorio", "## 11. @").replace("## 12. Anexo técnico",
               "## 11. Interrogatorio").replace("## 11. @", "## 12. Anexo técnico"))
    assert template_codes(swapped, run) == ["section_order"]


def test_the_order_message_names_the_last_section_of_each_version(analysis, old_analysis):
    for done, last in ((analysis, "12 «Anexo técnico»"), (old_analysis, "11 «Interrogatorio»")):
        run = json.loads(done.run.read_text(encoding="utf-8"))
        text = done.note.read_text(encoding="utf-8")
        text = (text.replace("## 5. Graham", "## 5. X").replace("## 4. Métricas a 10 años", "## 5. Graham")
                .replace("## 5. X", "## 4. Métricas a 10 años"))
        result = Delivery()
        check_template(text, run, result)
        order = [f["message"] for f in result.findings if f["code"] == "section_order"]
        assert order and order[0].endswith(f"0 «Resumen» to {last}")


@pytest.mark.parametrize("paragraph", [
    "Dos lecturas. A favor: recomiendo comprar mientras el precio no suba.",
    "Dos lecturas. A favor: los servicios pesan más. En contra: la acción está sobrevalorada.",
    "Dos lecturas. A favor: es una oportunidad de compra.",
])
def test_the_paragraph_two_readings_is_under_the_verdict_check(analysis, paragraph):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    said = text.replace(NO_VERDICT, f"{paragraph}\n\n{NO_VERDICT}", 1)
    assert "verdict_in_note" in template_codes(said, run)


def test_a_reading_that_gives_no_verdict_passes(analysis):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    reading = ("Dos lecturas. A favor: los servicios ya pesan más que el teléfono. En contra, según el "
               "auditor A: «la cuota de servicios depende de un solo acuerdo»; lo resolvería el contrato.")
    assert template_codes(text.replace(NO_VERDICT, f"{reading}\n\n{NO_VERDICT}", 1), run) == []
```

- [ ] **Step 2: Ejecutarlas y verlas fallar**

```bash
.venv/bin/python -m pytest -q tests/test_template.py tests/test_template_version.py tests/test_skill_template.py tests/test_check_delivery.py -x
```
Esperado: errores de importación (`SECTIONS_V1`, `template_version`, `TemplateVersionError`, `sections_of` no existen) y, tras arreglarlos a mano, fallos de `KeyError: 'template_version'` en `complete`.

- [ ] **Step 3: Implementar**

**3a. `src/valor/template.py`.** La docstring del módulo pasa a decir «numbered from 0 («Resumen») to 11 («Interrogatorio»), and from template version 2 a 12th, the annex». Se añade `from typing import Any` (después de `from dataclasses import dataclass`) y se sustituye el bloque de `SECTIONS`:

```python
# The title of each section as ``pdfreport.title_of`` reads it (its number and emphasis dropped,
# casefolded), in the order of the template. Version 1 is the twelve of the parent spec; version 2 (Plan 8)
# adds the annex, which holds what a decision does not need on a first reading and a reviewer does.
SECTIONS_V1 = ("resumen", "ficha", "clasificación de lynch", "contabilidad a 10 años", "métricas a 10 años",
               "graham", "fosos (dorsey)", "calidad (buffett, munger, fisher)", "competencia",
               "señales de alerta contables", "lo que no sé", "interrogatorio")
ANNEX_TITLE = "anexo técnico"
SECTIONS_V2 = (*SECTIONS_V1, ANNEX_TITLE)
UNKNOWN_SECTION, INTERROGATION_SECTION, ANNEX_SECTION = 10, 11, 12
TEMPLATE_VERSIONS = (1, 2)
TEMPLATE_VERSION = 2  # what ``report-tables --run`` writes; a run that says nothing is a version 1
HEADING = re.compile(r"(?m)^## +(.+?)[ \t]*$")


class TemplateVersionError(Exception):
    """The run file names a template version this engine does not read."""


def template_version(run: dict[str, Any]) -> int:
    """The template version of a run: 1 when the run says none (written before Plan 8), else what it says,
    which has to be a whole number this engine knows (a ``True``, a ``2.0`` or a text is not one)."""
    found = run.get("template_version", 1)
    if type(found) is int and found in TEMPLATE_VERSIONS:
        return found
    raise TemplateVersionError(f"the run file declares template version {found!r}, which this engine does "
                               "not read (it knows 1 and 2): run `valor report-tables ... --run` again, "
                               "or use the engine that wrote it")


def sections_of(version: int) -> tuple[str, ...]:
    """The titles of the sections a note of that template version has, in order."""
    return SECTIONS_V2 if version == 2 else SECTIONS_V1
```
(la línea `HEADING = ...` de hoy se queda donde está: se mueve aquí solo si queda dentro del bloque que se sustituye, pero **una sola vez**), y `section()`:

```python
def section(text: str, number: int) -> Section | None:
    """The section of the template with that number, if the note has it (the numbers of version 2 start
    like those of version 1)."""
    wanted = SECTIONS_V2[number]
    return next((s for s in sections(text) if s.title == wanted), None)
```

**3b. `src/valor/runfile.py`.** Importación (entre `from valor.store import Document` y lo demás, por orden alfabético: `valor.store` < `valor.template`):

```python
from valor.store import Document
from valor.template import TEMPLATE_VERSION
```
y en `build_run`, dentro del diccionario devuelto, una línea propia **después de `"format": RUN_FORMAT, "engine": engine, ...`**, así:

```python
    return {"format": RUN_FORMAT,
            "template_version": TEMPLATE_VERSION,
            "engine": engine, "company": company, "ticker": ticker,
            "company_id": company_id, "as_of": as_of, "params": params, "order": order,
```
(el resto del diccionario queda como está).

**3c. `src/valor/delivery.py`.** La importación pasa a `from valor.template import sections, sections_of, template_version`. La docstring del módulo: «the twelve sections of the template in order» pasa a «the sections of the template in order (twelve, thirteen from template version 2)». En `check_template` se sustituye el principio:

```python
def check_template(text: str, run: dict[str, Any], result: Delivery) -> None:
    text = as_printed(text)
    titles = sections_of(template_version(run))
    found = [s.title for s in sections(text)]
    wanted = [s for s in titles if s in found]
    for title in titles:
        if title not in found:
            result.add("section_missing", f"the note has no section «{title}» (## N. Title)")
    if [t for t in found if t in titles] != wanted:
        result.add("section_order", "the sections of the template go in its order, 0 «Resumen» to "
                                    f"{len(titles) - 1} «{titles[-1].capitalize()}»")
```
y más abajo `summary = next((s for s in sections(text) if s.title == titles[0]), None)`.

**3d. `src/valor/cli.py`.** La importación, entre `from valor.store import ...` y `from valor.tickers import ticker_key`: `from valor.template import TemplateVersionError, template_version`. El ayudante, justo encima de `cmd_render_pdf`:

```python
def _known_template(run: dict[str, Any]) -> dict[str, Any]:
    """The run itself, when its template version is one this engine reads: the commands that judge a note
    (check-note, render-pdf, check-pdf, check-delivery) ask before they read anything else."""
    try:
        template_version(run)
    except TemplateVersionError as exc:
        raise CliError("template_version_unknown", str(exc)) from exc
    return run
```
Y las cuatro órdenes:

- `cmd_render_pdf`: `run = load_run(run_path)` pasa a `run = _known_template(load_run(run_path))`.
- `cmd_check_pdf`: ídem (`run = load_run(run_path)` antes de `try: pdf = report.read_bytes()`).
- `cmd_check_delivery`:
  ```python
      text = _read_text(note, "the note")
      run = _known_template(load_run(run_path))
      result = check_delivery(note, text, run_path, run)
  ```
- `cmd_check_note`: `run = load_run(run_path)` (la que va antes de `missing = [key for key in ("engine", ...`) pasa a `run = _known_template(load_run(run_path))`.

**3e. `plugin/skills/value-analyst/templates/note.md`**, las secciones 10 y 11 de hoy (hasta el final del fichero):

```text
## 10. Lo que no sé

{{valor-table:unknowns}}

<<Cada hueco de datos que importa y cada juicio con «evidencia débil» o «no_lo_se», en un sitio.>> <<tras el interrogatorio: lo que el interrogatorio rebajó, el texto de cada retirada tal cual.>>

## 11. Interrogatorio

<<tras el interrogatorio: el marcador de la tabla interrogation, solo en su línea, cuando valor interrogation la haya escrito en la corrida.>>

{{valor-table:sources}}
```
pasan a (tres secciones, hasta el final del fichero):

```text
## 10. Lo que no sé

<<Lo que importa y no se sabe: cada hueco de datos que pesa y cada juicio con «evidencia débil» o «no_lo_se», en un sitio. La lista de lo que el motor no sabe está en el anexo técnico, sección 12: aquí va la tuya.>> <<tras el interrogatorio: lo que el interrogatorio rebajó, el texto de cada retirada tal cual.>>

## 11. Interrogatorio

<<tras el interrogatorio: el marcador de la tabla interrogation, solo en su línea, cuando valor interrogation la haya escrito en la corrida.>>

## 12. Anexo técnico

{{valor-table:unknowns}}

{{valor-table:sources}}
```

**3f. `plugin/skills/value-analyst/contract.toml`**: `template_version_unknown` entra en la lista `errors` de las cuatro órdenes (el contrato de errores exige todo código de la orden y de lo que llama en `cli.py`):

```bash
sed -i 's/^errors = \["note_check_failed", "run_file", "io"\]$/errors = ["note_check_failed", "run_file", "template_version_unknown", "io"]/' plugin/skills/value-analyst/contract.toml
sed -i 's/"unclosed_comment", "io"\]$/"unclosed_comment", "template_version_unknown", "io"]/' plugin/skills/value-analyst/contract.toml
sed -i 's/^errors = \["pdf_check_failed", "pdf_unreadable", "io", "output_not_ours"\]$/errors = ["pdf_check_failed", "pdf_unreadable", "io", "output_not_ours", "template_version_unknown"]/' plugin/skills/value-analyst/contract.toml
sed -i 's/^errors = \["not_deliverable", "io", "run_file", "internal"\]$/errors = ["not_deliverable", "io", "run_file", "internal", "template_version_unknown"]/' plugin/skills/value-analyst/contract.toml
grep -c template_version_unknown plugin/skills/value-analyst/contract.toml
```
Esperado: `4`. (La versión del contrato no se toca aquí: sube en la Task 14.)

- [ ] **Step 4: Verlas pasar, y todo**

```bash
.venv/bin/python -m pytest -q tests/test_template.py tests/test_template_version.py tests/test_skill_template.py tests/test_check_delivery.py tests/test_skill_contract.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q
.venv/bin/ruff check .
```
Esperado: verde. Si una prueba de otra parte construye una corrida a mano y la pasa por `check_template`, no tiene el campo: es versión 1 y no cambia. Si alguna fija la **lista de claves** de una corrida entera, gana `template_version` (cambio a propósito).

- [ ] **Step 5: Mutación**

Se añaden a `tools/mutations.toml`:

```toml
[[mutation]]
task = "p8-12"
file = "src/valor/template.py"
old = '''    found = run.get("template_version", 1)'''
new = '''    found = run.get("template_version", 2)'''
tests = ["tests/test_template.py"]
note = "a run without the field is read as version 2"

[[mutation]]
task = "p8-12"
file = "src/valor/template.py"
old = '''    if type(found) is int and found in TEMPLATE_VERSIONS:'''
new = '''    if found in TEMPLATE_VERSIONS:'''
tests = ["tests/test_template.py"]
note = "a True or a 2.0 is taken for a version"

[[mutation]]
task = "p8-12"
file = "src/valor/template.py"
old = '''    return SECTIONS_V2 if version == 2 else SECTIONS_V1'''
new = '''    return SECTIONS_V1 if version == 2 else SECTIONS_V2'''
tests = ["tests/test_template.py"]
note = "the versions swap their sections"

[[mutation]]
task = "p8-12"
file = "src/valor/runfile.py"
old = '''            "template_version": TEMPLATE_VERSION,'''
new = '''            "template_version": 1,'''
tests = ["tests/test_template_version.py"]
note = "report-tables writes the old version"

[[mutation]]
task = "p8-12"
file = "src/valor/delivery.py"
old = '''    titles = sections_of(template_version(run))'''
new = '''    titles = sections_of(1)'''
tests = ["tests/test_check_delivery.py"]
note = "check-delivery asks every run for twelve sections"

[[mutation]]
task = "p8-12"
file = "src/valor/delivery.py"
old = '''f"{len(titles) - 1} «{titles[-1].capitalize()}»")'''
new = '''"11 «Interrogatorio»")'''
tests = ["tests/test_check_delivery.py"]
note = "the order message names the old last section for every version"

[[mutation]]
task = "p8-12"
file = "src/valor/cli.py"
old = '''    run = _known_template(load_run(run_path))
    result = check_delivery(note, text, run_path, run)'''
new = '''    run = load_run(run_path)
    result = check_delivery(note, text, run_path, run)'''
tests = ["tests/test_template_version.py"]
note = "check-delivery reads a run of an unknown version"

[[mutation]]
task = "p8-12"
file = "src/valor/cli.py"
old = '''    run = _known_template(load_run(run_path))
    missing = [key for key in'''
new = '''    run = load_run(run_path)
    missing = [key for key in'''
tests = ["tests/test_template_version.py"]
note = "check-note reads a run of an unknown version"

[[mutation]]
task = "p8-12"
file = "src/valor/cli.py"
old = '''    run = _known_template(load_run(run_path))
    text = _read_text(note, "the note")
    target = _pdf_of(note)'''
new = '''    run = load_run(run_path)
    text = _read_text(note, "the note")
    target = _pdf_of(note)'''
tests = ["tests/test_template_version.py"]
note = "render-pdf prints a run of an unknown version"

[[mutation]]
task = "p8-12"
file = "src/valor/cli.py"
old = '''    run = _known_template(load_run(run_path))
    try:
        pdf = report.read_bytes()'''
new = '''    run = load_run(run_path)
    try:
        pdf = report.read_bytes()'''
tests = ["tests/test_template_version.py"]
note = "check-pdf checks a run of an unknown version"
```
```bash
.venv/bin/python tools/mutate.py --task p8-12
```
Esperado: `→ 10 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add -A src tests tools/mutations.toml plugin
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(template): the run says its template version and version 2 adds the technical annex" -m "$TRAILERS"
```


### Task 13: La leyenda de marcas solo con las marcas que se usan (C5)

C5 de la spec. `report-tables` guarda en la corrida `legend`: las marcas que de verdad salen impresas en las tablas, en el orden de `LEGEND_ES`, cada una con su texto en español. Una corrida de versión 2 imprime esa leyenda (y `check-pdf` la exige, con `legend_missing`); una de versión 1 conserva la leyenda fija entera y su comprobación de hoy, letra por letra. `P½` gana en la versión 2 la frase de la cifra dada a mano.

**Decisiones de la tarea.**
1. **`legend` es una clave de la raíz de la corrida, no una tabla**: la spec dice «es dato para el PDF, no una tabla de la nota». Es una lista de objetos `{"mark": "✓", "text": "XBRL oficial"}` en el orden de `LEGEND_ES`. Una lista y no un diccionario para que el orden sea parte del dato y no dependa de quien lo relea. Lo escribe `build_run` (de las tablas que recibe, sin parámetro nuevo), así que las tres vías de escribir una corrida (`report-tables --run`, la entrevista que la reescribe con `{**run}`, y las pruebas que llaman a `build_run`) la tienen. `load_run` la valida **si está** (una lista de objetos con `mark` y `text` de tipo `str`): una corrida con la clave mal formada es `run_file` (ya está en todos los contratos que llaman a `load_run`), no un `internal` en la impresión.
2. **Qué cuenta como «marca que aparece»**: en cada fila de cada tabla del motor (líneas que empiezan por `|`, menos la de `|---|`), cada palabra (separada por espacios o por `|`) que sea **entera** una marca: una base (`✓`, `✓!`, `P`, `P½`, `P¹`, `Q`, `Q!` y, tras una `Q`, el estado de PDF `P…`) seguida de las letras (`E J R G S N M C`), o la raya `—`. Una letra suelta **no** es marca (una etiqueta puede acabar en «C»); las líneas de nota al pie no se leen. Cada palabra se parte con `split_mark` (`QP½J` son `Q`, `P½` y `J`), y `Q!` explica además `Q` y `✓!`, como `marks.legend`. **La prosa no se mira**: una cifra citada en la prosa es la misma celda que sale en una tabla, con la misma marca (una prueba lo comprueba sobre las referencias de Apple y, si alguna marca de referencia no está en las tablas, se cuenta como duda, no se fuerza).
3. **El texto de `P½` en la versión 2** es `LEGEND_ES_V2["P½"] = LEGEND_ES["P½"] + ", o cifra dada a mano, citada a una página y comprobada literalmente"` (la frase es la de la spec). `LEGEND_ES` no se toca (los PDF viejos se comprueban con él). La corrida guarda el texto ya resuelto: el PDF y su comprobación salen de la corrida y no de una constante, así que una leyenda futura distinta no rompe una corrida vieja.
4. **Una corrida de versión 2 sin ninguna marca** (tablas sin cifras) imprime **sin línea de leyenda** y `check-pdf` no la pide. Es un caso de laboratorio (con cifras siempre sale al menos `✓`).
5. **`legend_html()` conserva su firma sin argumentos** (varias pruebas la sustituyen con `lambda: ""`): gana un parámetro opcional `marks`, y quien decide qué se imprime es una función nueva, `legend_for(run)`. Lo mismo en `pdfcheck`: `LEGEND_LINE` y `_legend_lines(lines, sizes)` siguen valiendo para la versión 1; las tres funciones que usan la leyenda ganan un parámetro `legend` con la fija como valor por defecto.
6. **Las dígitos de la leyenda** (el `¹` de `P¹` se lee como un 1 en el comprobador de números) siguen sin ser números de la nota: `_legend_lines` recibe la leyenda de la corrida y excluye **esa**.
7. **El límite de dos páginas del resumen** (`summary_too_long`) no se toca; la prueba de que el resumen con once filas, el párrafo «Dos lecturas» y la leyenda entera sigue acabando en la página 2 va en esta tarea, porque es la leyenda la que cambia lo que ocupa. Si no cupiera, se dice (es una duda de la spec), no se encoge la letra.

**Files**
- Modify: `src/valor/marks.py`, `src/valor/runfile.py` (`build_run`, `load_run`), `src/valor/pdfreport.py` (`legend_html`, `build_html`), `src/valor/pdfcheck.py` (`LEGEND_LINE`, `_summary_findings`, `_legend_lines`, `_number_findings`, `check_pdf`), `tools/mutations.toml`
- Modify (pruebas): `tests/test_check_delivery.py` (una prueba de punta a punta)
- Create: `tests/test_legend_marks.py`, `tests/test_pdf_legend.py`

**Interfaces**
- Consumes: `marks.LEGEND_ES`, `marks.split_mark`, `template.template_version` (Task 12), `pdfreport.LEGEND_TITLE`, `pdfmap.Line`.
- Produces:
  - `marks.LEGEND_ES_V2: dict[str, str]`; `marks.CELL_MARK: re.Pattern[str]`; `marks.marks_in_table(table: str) -> set[str]`; `marks.legend_entries(tables: Iterable[str]) -> list[dict[str, str]]`.
  - `runfile.build_run(...)["legend"]: list[dict[str, str]]`; `runfile._checked_legend(legend: object, path: Path) -> None`.
  - `pdfreport.legend_html(marks: Iterable[tuple[str, str]] | None = None) -> str`; `pdfreport.legend_items(run) -> list[tuple[str, str]]`; `pdfreport.legend_text(items) -> str` (`""` si no hay marcas); `pdfreport.legend_for(run) -> str`.
  - `pdfcheck.legend_line(run) -> str`; `pdfcheck._summary_findings(pages, lines, legend=LEGEND_LINE)`; `pdfcheck._legend_lines(lines, sizes, legend=LEGEND_LINE)`; `pdfcheck._number_findings(lines, sizes, printed, legend=LEGEND_LINE)`.

- [ ] **Step 1: Pruebas que fallan**

`tests/test_legend_marks.py` (nuevo):

```python
"""The legend of the marks a run prints (Plan 8, C5): only the marks of the tables, in the order of the
fixed legend, with the Spanish text; the version-2 text of P½; and the run that carries it."""

import json

import pytest
from run_support import World

from valor.marks import LEGEND_ES, LEGEND_ES_V2, legend_entries, marks_in_table, split_mark
from valor.runfile import RunFileError, build_run, load_run

TABLE = "\n".join([
    "<!-- valor-table:t -->", "**Cuentas**", "",
    "| Línea | 2022 | 2023 |", "|---|---:|---:|",
    "| Ventas | 383.285,0 M USD ✓ | 394.328,0 M USD ✓R |",
    "| Margen | 12,3 % QP½JE [1] | — [2] |",
    "| Cobertura C | 1,83x ✓! | 5 |",
    "", "- [1] una nota con P, Q y E sueltas", "<!-- /valor-table:t -->"])


def test_the_marks_of_a_table_are_the_whole_words_that_are_marks():
    assert marks_in_table(TABLE) == {"✓", "R", "Q", "P½", "J", "E", "✓!", "—"}


def test_a_lone_letter_the_header_the_unit_and_the_footnotes_are_no_marks():
    assert marks_in_table("| Cobertura C | M | 4 |\n|---|---|---|\n- [1] P Q E") == set()
    assert marks_in_table("") == set()


def test_the_label_of_a_row_is_no_mark_even_when_it_reads_like_one():
    table = "| Ratio | Valor |\n|---|---|\n| PER (BPA 2024) | 20,1x ✓ |\n| PEG | 1,2x |"
    assert marks_in_table(table) == {"✓"}  # PER would be P, E and R, and PEG P, E and G


def test_a_quote_on_a_statement_that_fails_an_identity_explains_both_marks():
    assert [e["mark"] for e in legend_entries(["| Precio | 5 Q! |"])] == ["✓!", "Q"]


def test_the_entries_come_in_the_order_of_the_fixed_legend_with_their_spanish_text():
    entries = legend_entries([TABLE, "| x | 1 P¹ |"])
    assert [e["mark"] for e in entries] == ["✓", "✓!", "Q", "P½", "P¹", "E", "J", "R", "—"]
    assert [e["mark"] for e in entries] == [k for k in LEGEND_ES if k in {e["mark"] for e in entries}]
    assert entries[0] == {"mark": "✓", "text": "XBRL oficial"}
    assert legend_entries(["sin tablas"]) == [] and legend_entries([]) == []


def test_version_2_adds_the_hand_given_figure_to_the_text_of_p_half_and_nothing_else():
    assert list(LEGEND_ES_V2) == list(LEGEND_ES)
    assert "cifra dada a mano" not in LEGEND_ES["P½"]
    assert LEGEND_ES_V2["P½"] == (LEGEND_ES["P½"]
                                  + ", o cifra dada a mano, citada a una página y comprobada literalmente")
    assert {k: v for k, v in LEGEND_ES_V2.items() if k != "P½"} == {
        k: v for k, v in LEGEND_ES.items() if k != "P½"}
    (entry,) = [e for e in legend_entries(["| x | 1 P½ |"])]
    assert entry["text"] == LEGEND_ES_V2["P½"]


def test_build_run_writes_the_legend_of_its_tables():
    built = build_run(company="X", ticker=None, company_id="x", as_of="2026-12-05", params={},
                      order=["t"], tables={"t": TABLE}, references={}, documents=[], snapshots=[],
                      engine="test")
    assert [e["mark"] for e in built["legend"]][:2] == ["✓", "✓!"] and built["legend"][-1]["mark"] == "—"


def test_apple_run_legend_lists_the_marks_of_its_tables_and_covers_those_of_its_references(
        aapl_world: World):
    run = aapl_world.run
    marks = {e["mark"] for e in run["legend"]}
    assert "✓" in marks and marks <= set(LEGEND_ES)
    in_tables = set().union(*(marks_in_table(t) for t in run["tables"].values()))
    assert marks >= in_tables and (marks - in_tables) <= {"Q", "✓!"}
    assert [e["text"] for e in run["legend"] if e["mark"] == "✓"] == ["XBRL oficial"]
    quoted = {part for ref in run["references"].values() for cell in ref["values"].values()
              for part in split_mark(cell["mark"] or "")}
    assert quoted <= marks, "a figure the note can quote carries a mark no table prints"


@pytest.mark.parametrize("legend", ["x", [1], [{"mark": "✓"}], [{"mark": "✓", "text": 3}], {"mark": "✓"}])
def test_a_run_with_a_damaged_legend_is_a_run_file_error(aapl_world, tmp_path, legend):
    run = aapl_world.copy_to(tmp_path)
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["legend"] = legend
    run.write_text(json.dumps(saved), encoding="utf-8")
    with pytest.raises(RunFileError, match="legend"):
        load_run(run)


def test_a_run_without_a_legend_is_still_a_run(aapl_world, tmp_path):
    run = aapl_world.copy_to(tmp_path)
    saved = json.loads(run.read_text(encoding="utf-8"))
    del saved["legend"]
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert "legend" not in load_run(run)
```

`tests/test_pdf_legend.py` (nuevo):

```python
"""What the PDF prints as its legend and what check-pdf asks for, by template version (Plan 8, C5)."""

import pymupdf
from test_pdfcheck import judge, passed
from test_pdfreport import RUN, block, note

from valor.marks import LEGEND_ES, LEGEND_ES_V2
from valor.pdfcheck import LEGEND_LINE, _legend_lines, legend_line
from valor.pdfmap import Line
from valor.pdfreport import legend_html, legend_text, render_pdf

SHORT = [{"mark": "✓", "text": "XBRL oficial"},
         {"mark": "J", "text": "juicio (override o mapeo por criterio)"},
         {"mark": "P¹", "text": "cifra de PDF leída una sola vez: ningún informe posterior la confirma todavía"}]
RUN2 = {**RUN, "template_version": 2, "legend": SHORT}
TEXT = note(block("a", 5), "Texto final.")


def page_one(pdf):
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return " ".join(doc[0].get_text().split())


def codes(pdf, run, text=TEXT):
    return [f.code for f in judge(pdf, passed(text), run).findings]


def test_a_version_2_pdf_prints_only_the_marks_of_its_run_and_passes_check_pdf():
    pdf = render_pdf(TEXT, RUN2)
    page = page_one(pdf)
    assert " ".join(legend_line(RUN2).split()) in page
    assert "puerta de minoritarios" not in page and "estimación" not in page
    assert codes(pdf, RUN2) == []


def test_a_version_1_run_keeps_the_full_legend_and_its_check_to_the_letter():
    assert legend_line(RUN) == LEGEND_LINE
    assert legend_text(LEGEND_ES.items()) == LEGEND_LINE
    pdf = render_pdf(TEXT, RUN)
    assert " ".join(LEGEND_LINE.split()) in page_one(pdf)
    assert codes(pdf, RUN) == []


def test_each_version_refuses_the_legend_of_the_other():
    full, short = render_pdf(TEXT, RUN), render_pdf(TEXT, RUN2)
    assert "legend_missing" in codes(short, RUN)
    assert "legend_missing" in codes(full, RUN2)


def test_a_version_2_run_with_no_marks_prints_no_legend_and_asks_for_none():
    run = {**RUN, "template_version": 2, "legend": []}
    pdf = render_pdf(TEXT, run)
    assert "Marcas." not in page_one(pdf) and legend_line(run) == ""
    assert "legend_missing" not in codes(pdf, run)


def test_the_fixed_legend_html_is_what_it_was_and_a_given_list_replaces_it():
    assert legend_html().count("<b>") == 1 + len(LEGEND_ES)
    assert legend_html([("✓", "XBRL oficial")]) == '<div class="legend"><b>Marcas.</b> <b>✓</b> XBRL oficial</div>'


def test_the_digit_of_p1_in_a_short_legend_is_no_number_of_the_note():
    words = legend_line(RUN2).split(" ")
    half = len(words) // 2
    rows = [" ".join(words[:half]), " ".join(words[half:])]
    lines = [Line(1, 50.0, 100.0 + 10 * k, 500.0, 108.0 + 10 * k, 7.0, False, text)
             for k, text in enumerate(rows)]
    sizes = [(595.0, 842.0)]
    assert _legend_lines(lines, sizes, legend_line(RUN2)) == {0, 1}
    assert _legend_lines(lines, sizes) == set()  # the fixed legend is not what this page prints
    assert _legend_lines(lines, sizes, "") == set()


def test_a_summary_with_eleven_rows_the_two_readings_and_the_whole_legend_ends_on_page_2():
    """The longest summary the version 2 asks for: 8 rows and up to 3 of own cash, a price line, the
    paragraph «Dos lecturas», the three unknowns, the latest period, and every mark of the legend."""
    run = {**RUN, "template_version": 2,
           "legend": [{"mark": k, "text": v} for k, v in LEGEND_ES_V2.items()]}
    reading = " ".join(["La lectura favorable cabe en dos frases con un hecho que la decidiría."] * 2)
    contrary = [f"En contra, según el auditor {x}: una tesis de dos líneas, y el hecho que la zanjaría "
                "sería la nota del informe sobre el cliente principal." for x in "ABC"]
    summary = "\n\n".join([
        "Acme fabrica piezas de precisión y gana dinero cobrando por pieza y por mantenimiento; vende a "
        "la industria del automóvil y a la aeronáutica, con contratos de varios años.",
        "Precio: 250,0 USD a 20 de octubre de 2026 (precio dado a mano, sin contrastar).",
        block("summary_figures", 11, columns=2, notes=3, caption="Cifras clave"),
        "Clasificación de Lynch: estable. Graham: cumple 5 de 7 criterios. Foso: estrecho, confianza media.",
        f"Dos lecturas. A favor: {reading}", *contrary,
        "Último periodo: las ventas del último trimestre crecen y el EBIT se mantiene.",
        "Lo que no sé, lo más importante: la cuota de mercado; el peso del cliente principal; la deuda.",
        "Sin precio objetivo ni veredicto: la decisión es tuya."])
    text = note("Informe.", summary=summary)
    pdf = render_pdf(text, run)
    found = [f.code for f in judge(pdf, passed(text), run).findings]
    assert "summary_too_long" not in found and "legend_missing" not in found
```

Se añade al final de `tests/test_check_delivery.py`:

```python
def test_the_pdf_of_each_version_carries_the_legend_of_its_run(analysis, old_analysis):
    import pymupdf

    from valor.marks import LEGEND_ES
    from valor.pdfcheck import LEGEND_LINE, legend_line

    for done, version in ((analysis, 2), (old_analysis, 1)):
        run = json.loads(done.run.read_text(encoding="utf-8"))
        with pymupdf.open(done.pdf) as doc:
            printed = " ".join(" ".join(page.get_text().split()) for page in doc)
        wanted = legend_line(run)
        assert " ".join(wanted.split()) in printed
        if version == 1:
            assert wanted == LEGEND_LINE
        else:
            assert 0 < len(run["legend"]) < len(LEGEND_ES) and "P¹ cifra de PDF leída" not in printed
```
(Apple no tiene cifras de PDF: su leyenda corta no trae `P¹`. La corrida de la versión 1 de esa fixture sí trae `legend`, porque `complete(version=1)` solo borra `template_version`: una corrida 1 la ignora, y de eso va la prueba.)

- [ ] **Step 2: Ejecutarlas y verlas fallar**

```bash
.venv/bin/python -m pytest -q tests/test_legend_marks.py tests/test_pdf_legend.py tests/test_check_delivery.py -x
```
Esperado: errores de importación (`LEGEND_ES_V2`, `marks_in_table`, `legend_entries`, `legend_line`, `legend_text` no existen).

- [ ] **Step 3: Implementar**

**3a. `src/valor/marks.py`**, debajo de `LEGEND_ES` (el diccionario de hoy no se toca):

```python
# The legend of a version-2 run (Plan 8): the same, with the hand-given figure in the mark of a figure
# checked in part. The old legend stays as it was: the PDFs already printed are checked against it.
LEGEND_ES_V2 = {**LEGEND_ES, "P½": LEGEND_ES["P½"]
                + ", o cifra dada a mano, citada a una página y comprobada literalmente"}
```
y, al final del fichero (después de `legend`):

```python
# A word of a table row that is a mark whole: a base (✓ · ✓! · P · P½ · P¹ · Q · Q! and, after a Q, the state
# of a PDF figure) and then the letters of its flags, or the dash of no value. A lone letter is no mark.
CELL_MARK = re.compile(r"(?:Q!?(?:P[½¹]?)?|✓!?|P[½¹]?)[EJRGSNMC]*|—")
_CELL_WORDS = re.compile(r"[|\s]+")


def marks_in_table(table: str) -> set[str]:
    """The marks printed in the value cells of one engine table, one by one (``QP½J`` is Q, P½ and J). Only
    the rows are read, and not their first cell, the label (``PER`` is P, E and R to ``split_mark``): the
    footnotes and the caption say marks in words, they do not print them."""
    found: set[str] = set()
    for line in table.split("\n"):
        if not line.startswith("|") or not line.strip("|-: "):  # not a row, or the line under the header
            continue
        for cell in line.strip("|").split("|")[1:]:  # the first cell is the label of the row
            for word in _CELL_WORDS.split(cell):
                if CELL_MARK.fullmatch(word):
                    found.update(split_mark(word))
    return found


def legend_entries(tables: Iterable[str]) -> list[dict[str, str]]:
    """The legend of a run: the marks its tables print, in the order of the fixed legend, each with its
    Spanish text (version 2)."""
    used: set[str] = set()
    for table in tables:
        used |= marks_in_table(table)
    if "Q!" in used:  # a quote on a statement that fails an identity: explain both
        used |= {"Q", "✓!"}
    return [{"mark": k, "text": v} for k, v in LEGEND_ES_V2.items() if k in used]
```

**3b. `src/valor/runfile.py`.** Importación `from valor.marks import legend_entries` (entre `valor.http` y `valor.store`). En `build_run`, una línea nueva en el diccionario devuelto, **justo después de `"tables": tables,`**:

```python
            "tables": tables, "legend": legend_entries(tables.values()), "references": references,
            "documents": documents,
```
(la línea de hoy es `"tables": tables, "references": references, "documents": documents,`; se parte como arriba). En `load_run`, tras el bloque de `snapshots`:

```python
    if "snapshots" in run:
        _checked_snapshots(run["snapshots"], path)
    if "legend" in run:
        _checked_legend(run["legend"], path)
```
y la función, debajo de `_checked_snapshots`:

```python
def _checked_legend(legend: object, path: Path) -> None:
    ok = isinstance(legend, list) and all(
        isinstance(e, dict) and isinstance(e.get("mark"), str) and isinstance(e.get("text"), str)
        for e in legend)
    if not ok:
        raise RunFileError(f"{path}: 'legend' must be a list of {{mark, text}} entries: run "
                           f"`valor report-tables ... --run {path}` again")
```

**3c. `src/valor/pdfreport.py`.** Importaciones: `from collections.abc import Iterable` (después de `from bisect import bisect_left`) y `from valor.template import template_version` (después de `from valor.tablesyntax import ...`, antes de `from valor.tokens import BLANKS`). Se sustituye `legend_html`:

```python
def legend_html(marks: Iterable[tuple[str, str]] | None = None) -> str:
    """The legend of the summary: the marks given, as ``(mark, text)``, or the whole fixed one (version 1)."""
    pairs = LEGEND_ES.items() if marks is None else marks
    items = " · ".join(f"<b>{html.escape(k)}</b> {html.escape(v)}" for k, v in pairs)
    return f'<div class="legend"><b>{LEGEND_TITLE}</b> {items}</div>'


def legend_items(run: dict[str, Any]) -> list[tuple[str, str]]:
    """The marks of the legend of a version-2 run, in its order."""
    return [(e["mark"], e["text"]) for e in run.get("legend", ())]


def legend_text(items: Iterable[tuple[str, str]]) -> str:
    """The legend as a line of text, as ``check-pdf`` looks for it on the summary page (``""`` for none)."""
    pairs = list(items)
    return f"{LEGEND_TITLE} " + " · ".join(f"{k} {v}" for k, v in pairs) if pairs else ""


def legend_for(run: dict[str, Any]) -> str:
    """What the summary prints as its legend: the whole fixed one for a version-1 run, the marks of the
    run's tables for a version-2 one, and nothing for a version-2 run that prints no mark."""
    if template_version(run) == 1:
        return legend_html()
    items = legend_items(run)
    return legend_html(items) if items else ""
```
y en `build_html`, `{legend_html()}` pasa a `{legend_for(run)}`.

**3d. `src/valor/pdfcheck.py`.** La importación `from valor.pdfreport import FOOTER_PT, HEADING_PT, LEGEND_TITLE, MARGIN_MM, WIDE_COLUMNS, columns_of` pasa a `from valor.pdfreport import (FOOTER_PT, HEADING_PT, MARGIN_MM, WIDE_COLUMNS, columns_of, legend_items, legend_text)` (con la forma de varias líneas que `ruff format`/isort pida; `LEGEND_TITLE` ya no se usa aquí: si otra parte del módulo lo usa, se queda) y `from valor.template import template_version` (después de `from valor.report import table_base`, antes de `from valor.tokens ...`). La constante y la función nueva:

```python
# The legend as the renderer writes it (``pdfreport.legend_html``): a line that only says «Marcas.» is not it.
LEGEND_LINE = legend_text(LEGEND_ES.items())


def legend_line(run: dict[str, Any]) -> str:
    """The legend the summary has to carry for this run: the fixed one of a version-1 run, the marks of
    ``run['legend']`` for a version-2 one (``""`` when it has none: nothing is asked for)."""
    return LEGEND_LINE if template_version(run) == 1 else legend_text(legend_items(run))
```
`_summary_findings(pages, lines, legend=LEGEND_LINE)`: la condición de hoy

```python
        if " ".join(LEGEND_LINE.split()) not in " ".join(shown.split()):  # the whole legend, however wrapped
```
pasa a

```python
        if legend and " ".join(legend.split()) not in " ".join(shown.split()):  # however wrapped
```
`_legend_lines(lines, sizes, legend=LEGEND_LINE)`: `wanted = " ".join(legend.split())` y, justo debajo, `if not wanted: return set()`. `_number_findings(lines, sizes, printed, legend=LEGEND_LINE)`: `legend_lines = _legend_lines(lines, sizes, legend)` (el nombre local `legend` de hoy choca con el parámetro: se renombra a `legend_at`). En `check_pdf`, una línea tras crear `result`: `legend = legend_line(run)`, y las dos llamadas pasan a `_summary_findings(pages, lines, legend)` y `_number_findings(lines, sizes, check["printed_numbers"], legend)`.

- [ ] **Step 4: Verlas pasar, y todo**

```bash
.venv/bin/python -m pytest -q tests/test_legend_marks.py tests/test_pdf_legend.py tests/test_pdfcheck.py tests/test_pdfreport.py tests/test_check_delivery.py tests/test_labels.py tests/test_marks.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q
.venv/bin/ruff check .
```
Esperado: verde. Dos pruebas pueden decir algo sobre la spec y no sobre el código: si `test_apple_run_legend_lists_...` falla en su última línea (una marca de las referencias que ninguna tabla imprime), se anota en el informe de la tarea y la afirmación se rebaja a las marcas de la serie que sí se imprime, sin tocar el motor; si el resumen de once filas no cabe en dos páginas, se anota igual y **no** se encoge la letra (es una duda de la spec).

- [ ] **Step 5: Mutación**

```toml
[[mutation]]
task = "p8-13"
file = "src/valor/marks.py"
old = '''    return [{"mark": k, "text": v} for k, v in LEGEND_ES_V2.items() if k in used]'''
new = '''    return [{"mark": k, "text": v} for k, v in LEGEND_ES_V2.items() if k not in used]'''
tests = ["tests/test_legend_marks.py"]
note = "the legend lists the marks that are not used"

[[mutation]]
task = "p8-13"
file = "src/valor/marks.py"
old = '''        used |= {"Q", "✓!"}'''
new = '''        used |= {"Q"}'''
tests = ["tests/test_legend_marks.py"]
note = "a Q! does not explain the failed identity"

[[mutation]]
task = "p8-13"
file = "src/valor/marks.py"
old = '''CELL_MARK = re.compile(r"(?:Q!?(?:P[½¹]?)?|✓!?|P[½¹]?)[EJRGSNMC]*|—")'''
new = '''CELL_MARK = re.compile(r"(?:Q!?(?:P[½¹]?)?|✓!?|P[½¹]?|[EJRGSNMC])[EJRGSNMC]*|—")'''
tests = ["tests/test_legend_marks.py"]
note = "a lone letter is taken for a mark"

[[mutation]]
task = "p8-13"
file = "src/valor/marks.py"
old = '''        for cell in line.strip("|").split("|")[1:]:  # the first cell is the label of the row'''
new = '''        for cell in line.strip("|").split("|"):  # the first cell is the label of the row'''
tests = ["tests/test_legend_marks.py"]
note = "the label of a row is read for marks"

[[mutation]]
task = "p8-13"
file = "src/valor/marks.py"
old = '''                + ", o cifra dada a mano, citada a una página y comprobada literalmente"}'''
new = '''                + ""}'''
tests = ["tests/test_legend_marks.py"]
note = "version 2 does not say the hand-given figure"

[[mutation]]
task = "p8-13"
file = "src/valor/runfile.py"
old = '''"legend": legend_entries(tables.values()), '''
new = '''"legend": [], '''
tests = ["tests/test_legend_marks.py"]
note = "the run forgets its legend"

[[mutation]]
task = "p8-13"
file = "src/valor/runfile.py"
old = '''        _checked_legend(run["legend"], path)'''
new = '''        pass'''
tests = ["tests/test_legend_marks.py"]
note = "a damaged legend is not seen when the run is loaded"

[[mutation]]
task = "p8-13"
file = "src/valor/pdfreport.py"
old = '''    if template_version(run) == 1:
        return legend_html()'''
new = '''    if template_version(run) != 1:
        return legend_html()'''
tests = ["tests/test_pdf_legend.py"]
note = "the versions swap their legends in the PDF"

[[mutation]]
task = "p8-13"
file = "src/valor/pdfcheck.py"
old = '''    return LEGEND_LINE if template_version(run) == 1 else legend_text(legend_items(run))'''
new = '''    return LEGEND_LINE'''
tests = ["tests/test_pdf_legend.py"]
note = "check-pdf asks every run for the fixed legend"

[[mutation]]
task = "p8-13"
file = "src/valor/pdfcheck.py"
old = '''        if legend and " ".join(legend.split()) not in'''
new = '''        if not legend and " ".join(legend.split()) not in'''
tests = ["tests/test_pdf_legend.py"]
note = "check-pdf does not ask for the legend of the run"

[[mutation]]
task = "p8-13"
file = "src/valor/pdfcheck.py"
old = '''    wanted = " ".join(legend.split())'''
new = '''    wanted = " ".join(LEGEND_LINE.split())'''
tests = ["tests/test_pdf_legend.py"]
note = "the digits of a short legend are read as numbers of the note"
```
```bash
.venv/bin/python tools/mutate.py --task p8-13
```
Esperado: `→ 11 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add -A src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(pdf): the legend of the marks lists only the marks the tables print" -m "$TRAILERS"
```


### Task 14: La skill, la plantilla y el contrato (el resumen en dos lecturas, las reglas de redacción, la caja propia, `2026.7`)

Los textos de la skill dicen ahora lo que el motor hace. Hasta aquí las Tasks 11 y 12 han tocado solo lo que **tenían** que tocar para no dejar la suite en rojo (la orden `own-cash` y sus códigos en el contrato, las preguntas obligatorias, el anexo en la plantilla); esta tarea reescribe el **resumen** de la plantilla, las reglas de redacción, los pasos 6 a 9 del flujo, la guía del interrogatorio y la de ESEF, y sube la versión del contrato.

**Decisiones de la tarea.**
1. **El resumen de la plantilla** pasa a: apertura sobre el negocio (dos o tres frases, un hueco), la tabla `summary_figures` (que ya trae la línea corta del precio, Task 6), la línea de Lynch, Graham y foso, el párrafo «Dos lecturas», el último periodo, lo que no sé y la línea del veredicto. **Desaparece el hueco del precio** («La cotización con su fecha y sus fuentes»): la spec (Parte D) acorta las fuentes del precio a la línea de C4, que ya pinta el motor dentro de la tabla; mantener el hueco duplicaría la procedencia que la Task 6 quitó del resumen. Se anota como duda.
2. **«Dos lecturas» es un solo párrafo con dos huecos**: `Dos lecturas. A favor: <<…>>. En contra: <<tras el interrogatorio: …>>.` El primero se escribe en el paso 7, **antes** de la copia de auditoría (la spec lo exige: se interroga como el resto); el segundo espera al paso 9. Quedan **exactamente cuatro** huecos `<<tras el interrogatorio:` en la plantilla (los overrides de la Ficha, «En contra», la sección 10 y el marcador de la sección 11): lo fija `test_the_template_at_step_seven…` (ya existe) y una prueba nueva.
3. **No hay código nuevo del motor** para «Dos lecturas»: la Task 12 ya fijó con pruebas que la revisión de palabras de veredicto (`verdict_in_note`) lee el párrafo.
4. **Los textos de la skill se cambian con un guion de reemplazos con aserciones** (como en la Task 11): cada texto antiguo aparece una vez o no se escribe nada. Los anclajes de esta tarea **no coinciden** con los de la Task 11 (ella toca las viñetas de `override`/`share-count` del paso 5 y los códigos `*_not_removed` del paso 9; esta, los pasos 6, 7, 8 y 9 en otras frases). Se corre desde la raíz del repositorio, **después** de la Task 11.
5. **Ninguna palabra de código nueva sin contrato.** Los textos nuevos de `SKILL.md`, `writing.md`, `interrogation.md` y `esef.md` solo ponen entre comillas inversas: órdenes y opciones de `own-cash` (que la Task 11 dejó en `contract.toml`), códigos de `own-cash` (`own_cash_quote_not_on_page`, `own_cash_amount_not_quoted`, de su lista de errores) y `template_version_unknown` (que la Task 12 puso en los errores de `check-note`). Todo lo demás es prosa. `test_every_field_and_code_the_skill_names_is_the_one_of_the_command_it_follows` lo comprueba.
6. **El código de la versión de plantilla desconocida** se nombra en el paso 8 (`check-note` es la primera orden que lo da): «la corrida la escribió un motor de otra versión: para y díselo a Josemi». No se da un remedio (volver a correr `report-tables` no está probado sobre una corrida de otra versión).
7. **La guía de ESEF gana la sección «Own cash»** antes de «The share count», con **una** orden de ejemplo que una prueba **ejecuta** contra el motor sobre una página que la imprime (igual que ya se hace con el ejemplo del recuento de acciones): el ejemplo no puede quedarse viejo. Ni «Pluxee» ni ninguna palabra de la lista prohibida entran en el plugin (`test_nothing_in_the_plugin_names_pluxee_or_a_trap_the_final_test_measures`).
8. **El contrato sube de `2026.6` a `2026.7`** aquí y no antes: las Tasks 11 y 12 añaden entradas con la versión vieja para no romper `tests/test_skill_pdf.py` mientras tanto. La prueba se renombra a `test_the_contract_is_version_2026_7_…`.

**Files**
- Modify: `plugin/skills/value-analyst/templates/note.md`, `plugin/skills/value-analyst/SKILL.md`, `plugin/skills/value-analyst/references/{writing,interrogation,esef}.md`, `plugin/skills/value-analyst/contract.toml` (solo la versión)
- Modify (pruebas): `tests/test_skill_template.py`, `tests/test_skill_pdf.py` (líneas 334-335), `tools/mutations.toml`
- Create: `tests/test_skill_own_cash.py`

**Interfaces**
- Consumes: `valor.template.SECTIONS_V2` y `sections` (Task 12); `[commands.own-cash]` y `template_version_unknown` en `[commands.check-note].errors` de `contract.toml` (Tasks 11 y 12); `owncash.add_own_cash` por la orden `valor own-cash` (Tasks 7 y 8).
- Produces: `contract.toml` con `version = "2026.7"`; la plantilla con el resumen de la decisión 1; los textos de las decisiones 4 a 7. Ninguna función nueva.

- [ ] **Step 1: Pruebas que fallan**

En `tests/test_skill_template.py`, tras `WRITING = …` añadir las dos constantes (las dos aplanadas, porque una frase se parte en dos líneas):

```python
SKILL_MD = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
INTERROGATION = " ".join((SKILL / "references" / "interrogation.md").read_text(encoding="utf-8").split())
```
y al final del fichero:

```python
def summary_of_the_template() -> str:
    return next(s for s in sections(TEMPLATE) if s.title == SECTIONS_V2[0]).body(TEMPLATE)


def test_the_summary_of_the_template_follows_the_order_of_the_spec():
    body = summary_of_the_template()
    wanted = ["<<Dos o tres frases", "{{valor-table:summary_figures}}", "Clasificación de Lynch:",
              "Dos lecturas. A favor:", "Último periodo:", "Lo que no sé, lo más importante:", NO_VERDICT]
    at = [body.index(part) for part in wanted]
    assert at == sorted(at)
    assert body.lstrip().startswith("<<Dos o tres frases")  # the business first
    assert body.rstrip().endswith(f"{NO_VERDICT}.")


def test_the_summary_has_no_price_hole_because_the_table_prints_the_short_price_line():
    body = summary_of_the_template()
    assert "market.price" not in body and "cotización" not in body.lower()


def test_dos_lecturas_has_a_favourable_half_to_write_now_and_a_contrary_half_for_after_the_interrogation():
    paragraph = next(p for p in summary_of_the_template().split("\n\n") if p.startswith("Dos lecturas."))
    favourable, contrary = paragraph.split(" En contra: ")
    assert favourable.startswith("Dos lecturas. A favor: <<") and AFTER not in favourable
    assert contrary.startswith(AFTER) and "dato que la resolvería" in contrary
    assert "Tesis contrarias" not in TEMPLATE
    assert TEMPLATE.count(AFTER) == 4  # the overrides, the contrary half, section 10 and the marker of 11


def test_at_step_seven_the_favourable_half_is_written_and_the_contrary_half_still_waits(aapl_world):
    text = fill(TEMPLATE, aapl_world.run, step=7)
    assert "Dos lecturas. A favor: Texto. En contra: <<tras el interrogatorio:" in text


def test_the_writing_guide_describes_the_summary_of_version_two():
    flat = " ".join(WRITING.split())
    for point in ("two or three sentences on what the company is", "8 rows, up to 11", "short price line",
                  "«Dos lecturas» is a reading, not a verdict", "written before the audit copies are made",
                  "one line for each auditor", "the fact that would settle it",
                  "Never cite a fallback figure without the qualifier of its label",
                  "Say plainly which key figures are «—»", "they are in the annex"):
        assert point in flat, point
    assert "one line per auditor's contrary thesis" not in flat  # replaced by «Dos lecturas»


def test_the_workflow_says_when_each_half_of_the_two_readings_is_written():
    assert "The favourable reading of «Dos lecturas» is not one of them: it is written now" in SKILL_MD
    assert "the contrary lines of «Dos lecturas» in the summary" in SKILL_MD
    assert "theses in the summary" not in SKILL_MD
    assert "«Anexo técnico», holds engine tables only and you write nothing in it" in SKILL_MD
    assert "`template_version_unknown`" in SKILL_MD
    assert "If the report does not state it, record nothing" in SKILL_MD
    assert "the single basis overstates the cash" in SKILL_MD
    assert ("The copy carries the paragraph «Dos lecturas» with its favourable reading already written"
            in INTERROGATION)
    assert "finish the paragraph «Dos lecturas»" in INTERROGATION
```

En `tests/test_skill_pdf.py`, líneas 334-335:

```python
def test_the_contract_is_version_2026_7_and_gives_the_pdf_findings_their_modules():
    assert CONTRACT["version"] == "2026.7"
```

Crear `tests/test_skill_own_cash.py`:

```python
"""The skill's guidance on own cash (Plan 8, Part B): what the reference says, with no fact of any company,
and an example the engine accepts."""

import io
import json
import re
import shlex
from contextlib import redirect_stdout
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from pdf_support import Page, make_pdf

import valor.quote as market
from valor.cli import build_parser, main
from valor.model import Fact, Source, Status
from valor.store import Company, Store

REFERENCE = Path(__file__).parents[1] / "plugin" / "skills" / "value-analyst" / "references" / "esef.md"
COMMAND = re.compile(r"`(valor own-cash [^`]+)`")
ACME_LEI = "lei:ACME0000000000000001"


def _text() -> str:
    return REFERENCE.read_text(encoding="utf-8")


def _section() -> str:
    text = _text()
    return " ".join(text[text.index("## Own cash"):text.index("## The share count")].split())


def _commands() -> list[list[str]]:
    return [shlex.split(c) for c in COMMAND.findall(_section())]


def test_the_reference_has_its_own_cash_section_before_the_share_count():
    text = _text()
    assert text.index("## Client funds") < text.index("## Own cash") < text.index("## The share count")
    flat = " ".join(text[text.index("## Client funds"):text.index("## Own cash")].split())
    assert "record it (the section «Own cash» below)" in flat


def test_the_section_says_what_the_own_cash_is_and_how_it_is_recorded():
    text = _section()
    for words in ("second basis", "never a replacement of the first", "each with its basis in its label",
                  "the latest fiscal year", "the digits are as printed", "always pass `--url` and "
                  "`--published`", "does not state it", "overstates the cash",
                  "a plain space cannot be quoted as it stands", "own_cash_quote_not_on_page",
                  "own_cash_amount_not_quoted", "never a column of figures whose labels are on other lines",
                  "your judgement, not an engine figure", "a mandatory question of the interrogation",
                  "this company's annual report", "which table or note", "needs no fetch"):
        assert words in text, words


def test_the_section_gives_one_recording_and_one_removal_and_both_parse():
    commands = _commands()
    recording = [c for c in commands if "--fiscal-year" in c]
    removal = [c for c in commands if len(c) == 5 and c[3] == "remove"]
    assert len(recording) == 1 and len(removal) == 1 and len(commands) == 2
    for words in commands:
        assert "<<" not in " ".join(words)
        build_parser().parse_args(words[1:])  # an unknown option or command exits here


def test_the_recording_example_is_accepted_by_the_engine_on_a_page_that_prints_it(tmp_path, monkeypatch):
    """Only the path of the PDF is replaced: the page, the figure, the year and the quotation are the
    reference's own, so the example cannot go stale."""
    words = next(c for c in _commands() if "--fiscal-year" in c)
    year = int(words[words.index("--fiscal-year") + 1])
    data = tmp_path / "data"
    store = Store(data / "valor.sqlite")
    store.upsert_company(Company(company_id=ACME_LEI, name="Acme N.V.", ticker="ACME", currency="EUR",
                                 detail={"source": Source.ESEF_XBRL.value}))
    store.replace_facts(ACME_LEI, Source.ESEF_XBRL, [
        Fact(ACME_LEI, line, year, f"{year}-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(v))
        for line, v in (("client_funds_assets", "922000000"), ("cash", "1306000000"))])
    store.close()
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 11, 19, 10, 0, tzinfo=UTC))
    page = int(words[words.index("--page") + 1])
    printed = words[words.index("--amount") + 1]
    quote = words[words.index("--quote") + 1]
    label = quote.removesuffix(printed).strip()
    pages = [Page(title="Filler")] * (page - 1) + [Page(
        title="Cash and cash equivalents", years=(year, year - 1), note="Amounts in millions of euros.",
        rows=((label, printed, "512"),))]
    words[words.index("--pdf") + 1] = str(make_pdf(tmp_path / "annual.pdf", pages))
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(words[1:], env={"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"})
    assert code == 0, out.getvalue()
    assert json.loads(out.getvalue())["amount"] == "548000000"
```

- [ ] **Step 2: Correrlas y ver que fallan**

```bash
.venv/bin/python -m pytest -q tests/test_skill_template.py tests/test_skill_own_cash.py tests/test_skill_pdf.py 2>&1 | tail -16
```
Esperado: fallan las pruebas nuevas de `test_skill_template.py` (el texto antiguo del resumen), las cuatro de `test_skill_own_cash.py` (`ValueError: substring not found`: no hay sección «Own cash») y `test_the_contract_is_version_2026_7…` (`'2026.6' == '2026.7'`).

- [ ] **Step 3: Implementar**

Guardar el guion siguiente **fuera del árbol** (por ejemplo `$TMPDIR/edit_texts14.py`), correrlo desde la raíz del repositorio y no añadirlo al repositorio. Cada texto antiguo aparece exactamente una vez en el fichero tal como lo deja la Task 11, o no se escribe nada (el guion lo probó el planificador sobre una copia del plugin **sin** los cambios de las Tasks 11 y 12: los anclajes no se pisan).

```python
"""Task 14: the summary of the template, the writing rules, the workflow and the own-cash reference. Each
replacement must find its old text exactly once, or nothing is written."""
from pathlib import Path

PLUGIN = Path("plugin")
SKILL = PLUGIN / "skills" / "value-analyst"


def replace(path: Path, pairs: list[tuple[str, str]]) -> None:
    text = path.read_text(encoding="utf-8")
    for old, new in pairs:
        assert text.count(old) == 1, (path.name, old[:60])
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")


replace(SKILL / "templates" / "note.md", [
    ("<<Una frase: qué es la empresa y cómo gana dinero, sin cifras escritas a mano.>>\n"
     "\n"
     "<<La cotización con su fecha y sus fuentes: el precio como referencia del motor (market.price) y las "
     "fuentes y la fecha que dice la tabla market.>>\n"
     "\n",
     "<<Dos o tres frases: qué es la empresa, cómo gana dinero y a quién se lo vende, sin cifras escritas a "
     "mano.>>\n"
     "\n"),
    ("Tesis contrarias del interrogatorio: <<tras el interrogatorio: una línea por auditor, resumida de su "
     "tesis contraria>>.\n",
     "Dos lecturas. A favor: <<la lectura favorable, en una o dos frases y solo con referencias del motor; "
     "se escribe ahora, antes de la copia de auditoría, para que los auditores la interroguen>>. En contra: "
     "<<tras el interrogatorio: una línea por auditor, con su tesis contraria y el dato que la "
     "resolvería>>.\n"),
])

replace(SKILL / "references" / "writing.md", [
    ("## The summary (section «Resumen», at most two pages)\n"
     "\n"
     "Company, ticker and date; the key-figures table; the Lynch category; Graham criteria passed out of\n"
     "seven; the moat conclusion and its confidence; one line per auditor's contrary thesis; the latest\n"
     "period in two or three lines; the three most important items of «Lo que no sé»; and the line «Sin\n"
     "precio objetivo ni veredicto: la decisión es tuya». If it does not fit in two pages, shorten the\n"
     "summary, never the font.",
     "## The summary (section «Resumen», at most two pages)\n"
     "\n"
     "In this order: two or three sentences on what the company is and how it earns money, with no figure\n"
     "typed by hand; the key-figures table (8 rows, up to 11 when the engine has an own-cash figure), which\n"
     "carries the short price line; the Lynch category, the Graham criteria passed out of seven and the moat\n"
     "conclusion with its confidence, in one line; the paragraph «Dos lecturas»; the latest period in two or\n"
     "three lines; the three most important items of «Lo que no sé»; and the line «Sin precio objetivo ni\n"
     "veredicto: la decisión es tuya». The engine's unknowns are not in the summary: they are in the annex.\n"
     "If it does not fit in two pages, shorten the summary, never the font.\n"
     "\n"
     "«Dos lecturas» is a reading, not a verdict. It opens with the favourable reading in one or two\n"
     "sentences, written before the audit copies are made, so that the auditors question it like the rest.\n"
     "After the interrogation it gains one line for each auditor: its contrary thesis in your words and the\n"
     "fact that would settle it. `valor check-delivery` reads it with the same list of verdict phrases as\n"
     "the rest of the note.\n"
     "\n"
     "Two rules for the prose of the summary:\n"
     "\n"
     "- Never cite a fallback figure without the qualifier of its label. When a row of the key-figures table\n"
     "  shows a named fallback measure in the place of the one asked for («FCF simple», «solo caja propia»,\n"
     "  «sobre intereses pagados»), the prose names that measure and carries its qualifier; it never writes\n"
     "  the figure as if it were the usual one.\n"
     "- Say plainly which key figures are «—», and why in a phrase («el FCF normalizado no se puede calcular:\n"
     "  la historia es corta»). A reader who finds a dash in the table must find its reason in the text."),
])

replace(SKILL / "SKILL.md", [
    ("Write every section of\n"
     "   `templates/note.md` following `references/writing.md`.",
     "Write every section of\n"
     "   `templates/note.md` following `references/writing.md`. The note has thirteen sections: the last,\n"
     "   «Anexo técnico», holds engine tables only and you write nothing in it. The summary opens on the\n"
     "   business, and its paragraph «Dos lecturas» starts with a favourable reading: both are written now."),
    ("except the ones\n"
     "   that start «tras el interrogatorio»: those wait for step 9.",
     "except the ones\n"
     "   that start «tras el interrogatorio»: those wait for step 9. The favourable reading of «Dos lecturas» is\n"
     "   not one of them: it is written now, so that the audit copies carry it and the auditors question it like\n"
     "   the rest."),
    ("then render and\n"
     "   check again.",
     "then render and\n"
     "   check again. If it answers `template_version_unknown`, the run file was written by an engine of\n"
     "   another version: stop and tell Josemi."),
    ("the\n"
     "   theses in the summary, the verdict of each override",
     "the\n"
     "   contrary lines of «Dos lecturas» in the summary, the verdict of each override"),
])

replace(SKILL / "references" / "interrogation.md", [
    ("and the record keeps its SHA-256 (`audited_note_sha256`).",
     "and the record keeps its SHA-256 (`audited_note_sha256`). The copy carries the paragraph «Dos lecturas»\n"
     "   with its favourable reading already written (step 7 of the skill) and its contrary lines still open: the\n"
     "   auditors question the favourable reading like any other sentence."),
    ("the theses, the verdicts of the overrides, the withdrawals in section 10)",
     "the contrary lines of «Dos lecturas», the verdicts of the overrides, the withdrawals in section 10)"),
    ("3. In the summary, one line per auditor's contrary thesis, in your words, and in the Ficha the verdict of\n"
     "   each override.",
     "3. In the summary, finish the paragraph «Dos lecturas»: after its favourable reading, which you do not\n"
     "   touch now, one line for each auditor with its contrary thesis in your words and the fact that would\n"
     "   settle it; and in the Ficha the verdict of each override."),
])

replace(SKILL / "references" / "esef.md", [
    ("- The engine does not separate cash tied to the float but unrestricted. When the company publishes how much of\n"
     "  its cash is tied to the float, the note quotes that split beside the net cash.",
     "- The engine does not separate cash tied to the float but unrestricted by itself. When the company states how\n"
     "  much of its cash is its own, record it (the section «Own cash» below); when it only says how much is tied\n"
     "  to the float, the note quotes that split beside the net cash."),
    ("## The share count\n"
     "\n"
     "When `valor metrics` shows",
     "## Own cash\n"
     "\n"
     "A company that holds client funds sometimes states, in a published annual report, how much of its cash is\n"
     "its own and how much it holds for its clients. The engine subtracts all the cash and liquid lines from the\n"
     "debt; the own cash is a second basis beside that one, never a replacement of the first: once one is\n"
     "recorded, the tables of the net debt, the enterprise value and the yields show both, each with its basis\n"
     "in its label.\n"
     "\n"
     "- Record it from the annual report only: one figure, that of the latest fiscal year (an earlier year only\n"
     "  when the note argues from it), with one command. The page's own words go in each quotation (one to three, each of at least three words, not only\n"
     "  numbers) and the digits are as printed:\n"
     "  `valor own-cash ACME --fiscal-year 2025 --amount 548 --scale millions --pdf /path/to/annual-report.pdf --page 4 --quote \"Own cash excluding cash held for clients 548\" --reason \"note on cash and cash equivalents: the company states its own cash apart from the cash held for its clients\" --url \"https://example.com/annual-report.pdf\" --published 2026-01-31`\n"
     "  When the PDF came from the web, always pass `--url` and `--published`, as for a share count.\n"
     "- `--amount` is the figure as the page prints it, in the scale you give (548 with `--scale millions` is 548\n"
     "  million): digits and at most one decimal point. A figure the page splits with a plain space cannot be\n"
     "  quoted as it stands: quote a sentence of the text that writes it whole. The engine refuses a quotation\n"
     "  that is not on the page (`own_cash_quote_not_on_page`) and an amount that no quotation prints\n"
     "  (`own_cash_amount_not_quoted`).\n"
     "- How to quote it is as for a share count: a sentence of the text, or a table row read up to and including\n"
     "  its figure; never a column of figures whose labels are on other lines.\n"
     "- It is your judgement, not an engine figure: the tables mark it with a J and the note says so wherever it\n"
     "  uses it. Every own cash is a mandatory question of the interrogation.\n"
     "- To take one back: `valor own-cash ACME remove 3` (the id the recording printed). It needs no fetch\n"
     "  of the data; the next `valor report-tables` no longer uses it.\n"
     "- The auditors check it. They ask whether the cited PDF is this company's annual report and whether the\n"
     "  page prints that amount as the company's own cash, apart from what it holds for its clients. Cite the\n"
     "  right page, and say in `--reason` which table or note it is.\n"
     "- When the annual report does not state it, record nothing and invent nothing: say so in «Lo que no sé»\n"
     "  and warn in the summary that the single basis overstates the cash.\n"
     "\n"
     "## The share count\n"
     "\n"
     "When `valor metrics` shows"),
])

replace(SKILL / "contract.toml", [('version = "2026.6"', 'version = "2026.7"')])
```

```bash
python3 "$TMPDIR/edit_texts14.py"
git diff --stat plugin
```
Esperado: seis ficheros cambiados: `SKILL.md`, `contract.toml`, `esef.md`, `interrogation.md`, `writing.md` y `templates/note.md`.

- [ ] **Step 4: Pasan, y la suite entera con `ruff`**

```bash
.venv/bin/python -m pytest -q tests/test_skill_template.py tests/test_skill_own_cash.py tests/test_skill_pdf.py tests/test_skill_contract.py tests/test_skill_client_funds.py tests/test_skill_agents.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```
Si `test_every_field_and_code_the_skill_names_is_the_one_of_the_command_it_follows` nombra una palabra de los textos nuevos, la palabra va sin comillas inversas (prosa), no al contrato: el contrato solo lista lo que el motor da.

- [ ] **Step 5: Mutaciones (`p8-14`)**

```toml
[[mutation]]
task = "p8-14"
file = "plugin/skills/value-analyst/templates/note.md"
old = '''Dos lecturas. A favor: <<la lectura favorable'''
new = '''Lecturas. A favor: <<la lectura favorable'''
tests = ["tests/test_skill_template.py"]
note = "the summary loses the paragraph Dos lecturas"

[[mutation]]
task = "p8-14"
file = "plugin/skills/value-analyst/templates/note.md"
old = '''En contra: <<tras el interrogatorio: una línea por auditor, con su tesis contraria'''
new = '''En contra: <<una línea por auditor, con su tesis contraria'''
tests = ["tests/test_skill_template.py"]
note = "the contrary half is asked for before the interrogation"

[[mutation]]
task = "p8-14"
file = "plugin/skills/value-analyst/templates/note.md"
old = '''a quién se lo vende, sin cifras escritas a mano.>>

'''
new = '''a quién se lo vende, sin cifras escritas a mano.>>

La cotización: {{valor:market.price}}.

'''
tests = ["tests/test_skill_template.py"]
note = "the summary brings back the price line the table already prints"

[[mutation]]
task = "p8-14"
file = "plugin/skills/value-analyst/references/writing.md"
old = '''written before the audit copies are made'''
new = '''written after the audit copies are made'''
tests = ["tests/test_skill_template.py"]
note = "the guide says the favourable reading escapes the audit copies"

[[mutation]]
task = "p8-14"
file = "plugin/skills/value-analyst/references/writing.md"
old = '''- Never cite a fallback figure without the qualifier of its label.'''
new = '''- Cite a fallback figure without the qualifier of its label.'''
tests = ["tests/test_skill_template.py"]
note = "the guide allows a fallback figure without its qualifier"

[[mutation]]
task = "p8-14"
file = "plugin/skills/value-analyst/SKILL.md"
old = '''The favourable reading of «Dos lecturas» is'''
new = '''The contrary reading of «Dos lecturas» is'''
tests = ["tests/test_skill_template.py"]
note = "the workflow writes the wrong half of the two readings at step 7"

[[mutation]]
task = "p8-14"
file = "plugin/skills/value-analyst/references/interrogation.md"
old = '''its favourable reading already written (step 7 of the skill)'''
new = '''its favourable reading still to write (step 7 of the skill)'''
tests = ["tests/test_skill_template.py"]
note = "the interrogation guide copies the note before the favourable reading exists"

[[mutation]]
task = "p8-14"
file = "plugin/skills/value-analyst/references/esef.md"
old = '''never a replacement of the first'''
new = '''a replacement of the first'''
tests = ["tests/test_skill_own_cash.py"]
note = "the reference makes the own cash replace the first basis"

[[mutation]]
task = "p8-14"
file = "plugin/skills/value-analyst/references/esef.md"
old = '''--amount 548 --scale millions'''
new = '''--amount 5,48 --scale millions'''
tests = ["tests/test_skill_own_cash.py"]
note = "the example of the reference gives an amount the engine refuses"

[[mutation]]
task = "p8-14"
file = "plugin/skills/value-analyst/contract.toml"
old = '''version = "2026.7"'''
new = '''version = "2026.6"'''
tests = ["tests/test_skill_pdf.py"]
note = "the contract keeps the old version"
```
```bash
.venv/bin/python tools/mutate.py --task p8-14
```
Esperado: `→ 10 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add -A tests tools/mutations.toml plugin
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(skill): the summary in two readings, the writing rules, the own cash and contract 2026.7" -m "$TRAILERS"
```


### Task 15: El contador de la aceptación (`tools/count_note.py`)

La aceptación (Task 17) compara el antes y el después con **una regla fija**, escrita en un guion y no en la cabeza del controlador. El guion se prueba como cualquier otra cosa: la regla que mide es la que dice la spec («Acceptance»: líneas de nota al pie; las que son códigos crudos por el patrón de C1; las que nombran ids de línea crudos; celdas vacías).

**Decisiones de la tarea.**
1. **Entrada: una nota (`.md`) o una corrida (`.json`).** Sobre la nota se leen los bloques de tabla del motor (`tablesyntax.table_blocks`); sobre la corrida, su clave `tables`. Así se cuenta igual lo que sale del motor del Plan 7 y de esta rama (que escriben una corrida, no una nota) y la nota congelada de Pluxee (el controlador la cuenta él: este plan no la lee).
2. **La regla** (una sola, también en la docstring del guion y en la decisión 0014):
   - *línea de nota al pie*: una línea de un bloque de tabla que empieza por `- ` (la numerada `- [n] texto` y las líneas extra de debajo de la tabla). La tabla `interrogation` (y sus partes) no se cuenta: la escribe el registro después de la corrida y una corrida no la tiene;
   - *código crudo*: una línea de nota al pie con algún token del patrón C1 (`valor.reasons.RAW_CODE`) que **no** es el id de una línea del plan de cuentas; *id de línea crudo*: una línea de nota al pie cuyos tokens C1 son **todos** ids del plan de cuentas (`tratada como 0: liquid_investments, st_debt`). Las dos clases **no se solapan** (una línea con las dos cosas es de código crudo): la spec dice «83 códigos crudos y 21 más que nombran ids», así que suman, y esta regla es la única que las hace disjuntas;
   - *celda vacía*: una celda de datos (ni la cabecera ni la primera columna) que es la raya `—` sola o con sus números de nota (`— [1] [3]`). *Fila vacía*: una fila cuyas celdas de datos están todas vacías (es la medida de «filas «—» de 8» de la cifra clave: la tabla `summary_figures` tiene dos columnas).
3. **La salida** es un JSON por stdout: los seis totales (`rows`, `empty_rows`, `empty_cells`, `footnote_lines`, `raw_code_lines`, `raw_id_lines`), `tables` (cuántas tablas contó) y `by_table` (los seis, por tabla). Un fichero que no se puede contar da **salida 1** con **una** línea en stderr (`count_note: cannot count …`) y sin traza.
4. **Duda (la regla es mía, la cifra de la spec es suya):** el controlador corre el guion sobre la salida del motor del Plan 7 y compara con los 109, 83, 21 y 156 que la spec midió en la nota congelada; si no coinciden, lo dice como duda (la regla queda como está: es la que se aplica al antes y al después, y lo que importa es la diferencia).
5. **El hijo no importa el `valor` del entorno sino el de este árbol.** El `.venv` del worktree tiene el paquete en modo editable apuntando al **árbol principal** (`.venv/.../__editable__.value_analyst-0.1.0.pth` → `…/value-analyst/src`), no al worktree: `pytest` lo salva con `pythonpath = ["src"]`, pero un proceso hijo no. La prueba de la orden pasa `PYTHONPATH=<worktree>/src` y el controlador, al medir (Task 17), también. Se anota como duda y se añade a los prerrequisitos.

**Files**
- Create: `tools/count_note.py`, `tests/test_count_note.py`
- Modify: `tools/mutations.toml`

**Interfaces**
- Consumes: `valor.reasons.RAW_CODE` (Task 2), `valor.chart.load_chart().ids()`, `valor.report.table_base`, `valor.tablesyntax.table_blocks`.
- Produces: `count_note.KEYS`, `count_note.blocks_of(path) -> list[tuple[str, str]]`, `count_note.count_block(text: str, line_ids: frozenset[str]) -> dict[str, int]`, `count_note.count(path) -> dict[str, Any]`, `count_note.main(argv) -> int`; la orden `python tools/count_note.py PATH`.

- [ ] **Step 1: Pruebas que fallan**

Crear `tests/test_count_note.py`:

```python
"""tools/count_note.py: the fixed counting rule of the acceptance of Plan 8 (footnote lines, raw codes, raw
line ids, empty cells and empty rows), on a note and on a run file."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "count_note.py"
_spec = importlib.util.spec_from_file_location("count_note", TOOL)
count_note = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(count_note)

IDS = frozenset({"liquid_investments", "st_debt"})
KEY = """**Cifras clave (ejercicio 2024)**

| Cifra | Valor |
|---|---:|
| ROCE medio (5 años) | 12,0 % ✓ |
| ROIC medio (5 años) | — [1] |
| Cobertura de intereses | — [2] [3] |

- [1] no se puede calcular
- [2] falta la cifra
- [3] fails:cobertura"""
ACCOUNTS = """**Cuenta de resultados**

| Línea | 2023 | 2024 |
|---|---:|---:|
| Ingresos | 10,0 M ✓ | — [1] |
| Gastos | — [2] | — [1] [3] |

- [1] falta «ebit» de 2024: missing_input:ebit@2024(not_tagged)
- [2] tratada como 0: liquid_investments, st_debt
- [3] la cifra no se puede calcular: faltan datos del informe
- precio: 12,50 EUR"""
INTERROGATION = """| Pregunta | Respuesta |
|---|---|
| a | — |

- Tesis contraria de A (opus): not_tagged"""


def block(name: str, body: str) -> str:
    return f"<!-- valor-table:{name} -->\n{body}\n<!-- /valor-table:{name} -->"


TABLES = {"summary_figures": KEY, "accounts_is": ACCOUNTS, "interrogation": INTERROGATION}
NOTE = "\n\n".join(["# Nota", *(block(name, body) for name, body in TABLES.items()), "Fin."])
KEY_COUNTS = {"rows": 3, "empty_rows": 2, "empty_cells": 2, "footnote_lines": 3, "raw_code_lines": 1,
              "raw_id_lines": 0}
ACCOUNTS_COUNTS = {"rows": 2, "empty_rows": 1, "empty_cells": 3, "footnote_lines": 4, "raw_code_lines": 1,
                   "raw_id_lines": 1}


def write(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_a_note_is_counted_by_the_fixed_rule_table_by_table(tmp_path):
    got = count_note.count(write(tmp_path, "note.md", NOTE))
    assert got["by_table"] == {"summary_figures": KEY_COUNTS, "accounts_is": ACCOUNTS_COUNTS}
    assert got["tables"] == 2
    assert {key: got[key] for key in count_note.KEYS} == {
        key: KEY_COUNTS[key] + ACCOUNTS_COUNTS[key] for key in count_note.KEYS}


def test_the_table_of_the_interrogation_is_not_counted_even_when_split_in_parts(tmp_path):
    text = block("interrogation_2", INTERROGATION)
    assert count_note.count(write(tmp_path, "note.md", text))["tables"] == 0


def test_a_run_file_is_counted_like_the_note_it_would_become(tmp_path):
    run = {"tables": {name: block(name, body) for name, body in TABLES.items()}}
    from_run = count_note.count(write(tmp_path, "run.json", json.dumps(run)))
    assert from_run == count_note.count(write(tmp_path, "note.md", NOTE))


@pytest.mark.parametrize(("line", "kind"), [
    ("- [1] falta: missing_input:ebit@2024(not_tagged)", "raw_code_lines"),
    ("- [1] tratada como 0: liquid_investments, st_debt", "raw_id_lines"),
    ("- [1] tratada como 0: liquid_investments; y not_tagged", "raw_code_lines"),  # the two never overlap
    ("- [1] fails:no_data", "raw_code_lines"),
    ("- [1] la cifra no se puede calcular", None),
    ("- precio dado a mano, sin contrastar", None),
])
def test_a_footnote_line_is_a_raw_code_or_a_raw_line_id_or_neither(line, kind):
    got = count_note.count_block(line, IDS)
    assert got["footnote_lines"] == 1
    assert [key for key in ("raw_code_lines", "raw_id_lines") if got[key]] == ([kind] if kind else [])


def test_a_table_row_and_a_paragraph_are_not_footnote_lines():
    text = "| a | b |\n|---|---|\n| x_y_z | not_tagged |\nUn párrafo: not_tagged"
    assert count_note.count_block(text, IDS)["footnote_lines"] == 0


def test_an_empty_cell_is_the_dash_with_or_without_its_numbers_in_a_data_column_of_a_row():
    text = "\n".join(["| — | 2024 [1] |", "|---|---:|", "| — | — |", "| Ingresos | — [1] [2] |",
                       "| Gastos | — sin dato |", "| Otros | 10,0 M ✓ [1] |", "| A \\| B | — |"])
    got = count_note.count_block(text, IDS)
    assert got["rows"] == 5 and got["empty_cells"] == 3 and got["empty_rows"] == 3


def test_a_header_before_the_separator_is_never_counted():
    text = "| Cifra | — |\n|---|---:|\n| ROCE | 1,0 % ✓ |"
    assert count_note.count_block(text, IDS)["empty_cells"] == 0


def test_a_second_table_in_a_block_has_its_own_header():
    text = "| a | — |\n|---|---|\n| x | 1 |\n\n| b | — |\n|---|---|\n| y | — |"
    got = count_note.count_block(text, IDS)
    assert got["rows"] == 2 and got["empty_cells"] == 1


def run_tool(*args: str) -> subprocess.CompletedProcess[str]:
    """The child process reads the ``valor`` of this checkout, not whichever the environment has installed."""
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    return subprocess.run([sys.executable, str(TOOL), *args], env=env, capture_output=True, text=True,
                          timeout=60)


def test_the_command_prints_the_counts_as_json(tmp_path):
    done = run_tool(str(write(tmp_path, "note.md", NOTE)))
    assert done.returncode == 0 and done.stderr == ""
    got = json.loads(done.stdout)
    assert got["footnote_lines"] == 7 and got["empty_cells"] == 5
    assert got["by_table"]["accounts_is"]["rows"] == 2


@pytest.mark.parametrize("name, text", [("absent.md", None), ("broken.json", "{"), ("other.json", "{}")])
def test_a_file_it_cannot_count_is_exit_1_with_one_line_on_stderr(tmp_path, name, text):
    path = tmp_path / name if text is None else write(tmp_path, name, text)
    done = run_tool(str(path))
    assert done.returncode == 1 and done.stdout == ""
    assert done.stderr.startswith("count_note: cannot count ") and "Traceback" not in done.stderr


def test_help_prints_usage_and_a_missing_path_is_exit_2(tmp_path):
    assert "usage" in run_tool("--help").stdout.lower()
    assert run_tool().returncode == 2
```

- [ ] **Step 2: Correrlas y ver que fallan**

```bash
.venv/bin/python -m pytest -q tests/test_count_note.py 2>&1 | tail -6
```
Esperado: error de colección (`FileNotFoundError` al cargar `tools/count_note.py`).

- [ ] **Step 3: Implementar**

Crear `tools/count_note.py`:

```python
"""Count what makes the tables of a note hard to read, by one fixed rule (Plan 8, acceptance).

The input is a delivered note (``.md``: the engine table blocks it holds) or a run file (``.json``: its
``tables``), so that the tables of the Plan 7 engine, those of this branch and the frozen note are all
counted the same way. The rule, fixed here and recorded in decision 0014:

- a *footnote line* is a line of a table block that starts with ``- `` (the numbered ``- [n] text`` of a
  table and its extra lines); the table of the interrogation is not counted, because the record writes it
  after the run and a run never has it;
- a footnote line is a *raw code* line when it holds a token of the C1 pattern (``valor.reasons.RAW_CODE``)
  that is not the id of a line of the chart of accounts, and a *raw line id* line when every such token is
  one: the two kinds never overlap;
- an *empty cell* is a data cell (not the header, not the first column) that is the dash alone or with its
  footnote numbers; an *empty row* is a row whose data cells are all empty.

usage: python tools/count_note.py PATH
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from valor.chart import load_chart
from valor.reasons import RAW_CODE
from valor.report import table_base
from valor.tablesyntax import table_blocks

KEYS = ("rows", "empty_rows", "empty_cells", "footnote_lines", "raw_code_lines", "raw_id_lines")
EMPTY = re.compile(r"—(?: \[\d+\])*")  # a cell with no figure: the dash and its footnote numbers
SEPARATOR = re.compile(r":?-+:?")
PIPE = re.compile(r"(?<!\\)\|")  # a pipe written inside a cell is escaped
SKIPPED = frozenset({"interrogation"})  # the record writes it after the run: a run never has it


def blocks_of(path: Path) -> list[tuple[str, str]]:
    """``(name, text)`` of each engine table of a note (``.md``) or of a run file (``.json``)."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        return list(json.loads(text)["tables"].items())
    return [(name, text[start:end]) for start, end, name in table_blocks(text)]


def count_block(text: str, line_ids: frozenset[str]) -> dict[str, int]:
    counts = dict.fromkeys(KEYS, 0)
    in_rows = False  # after the separator line of a table: before it is the header
    for line in text.split("\n"):
        if not line.startswith("|"):
            in_rows = False
        if line.startswith("- "):
            counts["footnote_lines"] += 1
            tokens = [m[0].rstrip(":") for m in RAW_CODE.finditer(line)]
            if any(token not in line_ids for token in tokens):
                counts["raw_code_lines"] += 1
            elif tokens:
                counts["raw_id_lines"] += 1
        elif line.startswith("|"):
            cells = [cell.strip() for cell in PIPE.split(line.strip().strip("|"))]
            if not in_rows:
                in_rows = all(SEPARATOR.fullmatch(cell) for cell in cells)
            else:
                data = cells[1:]
                counts["rows"] += 1
                counts["empty_cells"] += sum(1 for cell in data if EMPTY.fullmatch(cell))
                if data and all(EMPTY.fullmatch(cell) for cell in data):
                    counts["empty_rows"] += 1
    return counts


def count(path: Path) -> dict[str, Any]:
    line_ids = frozenset(load_chart().ids())
    by_table = {name: count_block(text, line_ids) for name, text in blocks_of(path)
                if table_base(name) not in SKIPPED}
    total = {key: sum(counts[key] for counts in by_table.values()) for key in KEYS}
    return {**total, "tables": len(by_table), "by_table": by_table}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("path", type=Path, help="a note (.md) or a run file (.json)")
    args = parser.parse_args(argv)
    try:
        result = count(args.path)
    except (OSError, ValueError, KeyError, AttributeError) as exc:
        print(f"count_note: cannot count {args.path}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Pasan, y la suite entera con `ruff`**

```bash
.venv/bin/python -m pytest -q tests/test_count_note.py
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```
Esperado: `18 passed` en el fichero nuevo.

- [ ] **Step 5: Mutaciones (`p8-15`)**

```toml
[[mutation]]
task = "p8-15"
file = "tools/count_note.py"
old = '''        if line.startswith("- "):
            counts["footnote_lines"] += 1'''
new = '''        if line.startswith("- ["):
            counts["footnote_lines"] += 1'''
tests = ["tests/test_count_note.py"]
note = "the extra lines under a table are not footnote lines"

[[mutation]]
task = "p8-15"
file = "tools/count_note.py"
old = '''            if any(token not in line_ids for token in tokens):'''
new = '''            if any(token in line_ids for token in tokens):'''
tests = ["tests/test_count_note.py"]
note = "a line of raw codes is taken for one of line ids"

[[mutation]]
task = "p8-15"
file = "tools/count_note.py"
old = '''            elif tokens:
                counts["raw_id_lines"] += 1'''
new = '''            else:
                counts["raw_id_lines"] += 1'''
tests = ["tests/test_count_note.py"]
note = "a plain Spanish footnote counts as a raw line id"

[[mutation]]
task = "p8-15"
file = "tools/count_note.py"
old = '''                if table_base(name) not in SKIPPED}'''
new = '''                if name not in SKIPPED}'''
tests = ["tests/test_count_note.py"]
note = "the second part of the interrogation table is counted"

[[mutation]]
task = "p8-15"
file = "tools/count_note.py"
old = '''EMPTY = re.compile(r"—(?: \[\d+\])*")'''
new = '''EMPTY = re.compile(r"—(?: \[\d+\])?")'''
tests = ["tests/test_count_note.py"]
note = "a dash with two footnote numbers is not an empty cell"

[[mutation]]
task = "p8-15"
file = "tools/count_note.py"
old = '''                data = cells[1:]'''
new = '''                data = cells'''
tests = ["tests/test_count_note.py"]
note = "the label column counts as a data column"

[[mutation]]
task = "p8-15"
file = "tools/count_note.py"
old = '''            if not in_rows:
                in_rows = all(SEPARATOR.fullmatch(cell) for cell in cells)'''
new = '''            if False:
                pass'''
tests = ["tests/test_count_note.py"]
note = "the header is counted as a row"

[[mutation]]
task = "p8-15"
file = "tools/count_note.py"
old = '''                if data and all(EMPTY.fullmatch(cell) for cell in data):'''
new = '''                if data and any(EMPTY.fullmatch(cell) for cell in data):'''
tests = ["tests/test_count_note.py"]
note = "a row with one empty cell is an empty row"

[[mutation]]
task = "p8-15"
file = "tools/count_note.py"
old = '''        print(f"count_note: cannot count {args.path}: {exc}", file=sys.stderr)
        return 1'''
new = '''        print(f"count_note: cannot count {args.path}: {exc}", file=sys.stderr)
        return 0'''
tests = ["tests/test_count_note.py"]
note = "a file it cannot count exits 0"
```
```bash
.venv/bin/python tools/mutate.py --task p8-15
```
Esperado: `→ 9 KILLED`.

- [ ] **Step 6: Commit**

```bash
git add -A tools tests
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(tools): count_note, the fixed counting rule of the acceptance of Plan 8" -m "$TRAILERS"
```

---

### Task 16: Los pins de los datos congelados (Pluxee fila a fila, las cuatro de la SEC) y la prueba de códigos crudos

Aquí se cierra la aceptación automática: lo que las tareas 1 a 15 hicieron sobre cifras inventadas se comprueba sobre **datos reales congelados** (`tests/golden/`). Es una tarea **de caracterización**: no toca `src/`. Por eso el paso 2 no espera un fallo sino que pasen, y la prueba de que miden algo es el paso 5, las mutaciones (la lección de las puertas de calidad: una puerta no vale hasta verla matar algo).

**Decisiones de la tarea.**
1. **Los pins de Pluxee están tecleados desde las cuentas congeladas con la aritmética a la vista** (Review Focus 14), no copiados de lo que imprime el motor: las constantes `CFO`, `CAPEX`, `PRINCIPAL`, `EBIT`, `DEBT`… son las líneas del informe de Pluxee (millones de euros, ejercicio al 31 de agosto) y los textos esperados salen de calcularlas (`pct`, `times`, `cagr`). La primera prueba fija la aritmética misma (312, 397, 324; 344,333; los cuatro VE; 12,4 / 10,0 / 9,7 / 8,2 %; 6,4x; 7,4 %; 30,1 %), para que un error de tecleo salte ahí y no en una fila. Lo único que **no** se recalcula es el ROCE medio del 21,0 % (cifra del Plan 7 que este plan no toca).
2. **Dos rutas, cada una para lo que puede hacer.** Las cifras con precio y recuento de acciones (rentabilidades, VE) van por `analyse` + las funciones de `report` sobre el arnés `Pluxee` de `test_pluxee_golden.py`, inyectando `official_count` (el recuento del informe anual, como en la Task 9) y, para la segunda base, `own_cash` en `company.detail`: la orden `report-tables PLX` no tiene recuento de acciones guardado en la carpeta congelada y no podría dar un VE. La **orden real** (`valor own-cash`, `metrics`, `report-tables`, `own-cash remove`) se prueba de punta a punta en una carpeta de datos propia con una página de PDF fabricada (la caja propia de 548 es un valor de relleno, no la de Pluxee; el PDF lo hace `pdf_support.make_pdf`).
3. **La deuda de 137 a corto plazo es el override `ST_DEBT`**: el concepto `plx:CurrentBorrowingsAndFinancialDebts` no lo mapea el plan de cuentas (hueco, ver `test_pluxee_unmapped_short_term_debt_is_a_gap...`). Con el dorado a secas la deuda financiera de 2026 es 1.089 y la deuda neta sobre la caja propia es 541 (1,83x), no 678 (2,3x): **los 678 / 2,3x de la spec valen solo con el override** (duda para Josemi, ya anotada en el plan).
4. **En el dorado de Pluxee no hay marca C** (Task 5, decisión 9): los CAGR de 3 años salen con valor (ventas 7,4 %, BPA 30,1 %) y se muestran como respaldo de los de 10 y 5 años (ambos vacíos por historia corta). El rechazo por marca C no se prueba aquí (se probó con celdas fabricadas en la Task 5) y lo mide la aceptación real (Task 17).
5. **El ROIC de un solo año de Pluxee (70,6 % en 2026) no se muestra**: la prueba lo exige (`"70,6" not in text`) y exige la frase del rechazo. Es el caso real de la regla 4 de la spec.
6. **Las cuatro de la SEC (Apple, Coca-Cola, Walmart, Micron) no guardan fondos de clientes**: lo que se fija es la otra mitad de la regla. Las cifras y marcas de la columna de valores son **las de hoy**, leídas sobre el árbol en `2c0a526` (el motor tal como lo dejó el Plan 7) el 2026-12-06 con `report-tables` sobre cada carpeta dorada, antes de tocar nada; una etiqueta o una cifra que cambie es un fallo. El único cambio esperado es el que pide la spec: **los dos CAGR de 10 años, que hoy son «—» en las cuatro** (la historia guardada empieza en 2017), pasan a mostrar el de 5 años con su nota («Crecimiento anual compuesto sobre 5 años, no sobre 10: …»). Los CAGR de 5 años se comprueban además **a mano** desde dos cifras guardadas (`growth_text`: (último / hace cinco años)^(1/5) − 1), que coinciden con los del motor a la primera cifra decimal.
7. **«Ninguna etiqueta cambia sin fondos de clientes»** se fija con un barrido de texto sobre todas las tablas de cada empresa de la SEC («toda la caja», «solo caja propia», «Caja propia», `own-cash` y `OWN_CASH_HINT` no aparecen) y con la presencia de las etiquetas de hoy de `metrics_solidity` sin sufijo. No se fija la lista completa de filas de `metrics_solidity` (la Task 6 puede haber añadido filas de respaldo).
8. **Apple y la cobertura de intereses**: 2024 y 2025 no llevan ni `interest_expense_debt` ni `interest_paid` (la 10-K de Apple los da hasta 2023), así que la fila queda en «—» con la etiqueta preferida; el respaldo «sobre intereses pagados» no sale. El motivo de la nota lo da el registro de la Task 2.
9. **El pin de Micron** (Review Focus 3): en 2021, 2022 y 2023 (`leases_inside_debt`) el flujo `fcf_simple_flow` es `cfo + capex_ppe` (de `golden_tables.MICRON`), con J y la nota `leases_inside_debt`, y `fcf_simple` es ese mismo importe menos el principal de `MICRON_LEASE_PRINCIPAL` (109, 103, 85 millones). La suma de 2023 (1.559 − 7.676 = −6.117) coincide con la que fija `test_golden_micron.py` para el FCF titular.
10. **La prueba de códigos crudos** usa **la misma regla** que la aceptación: `tools/count_note.py` (Task 15) sobre una ejecución `{"tables": …}`. Cubre los cuatro de la SEC, Pluxee y Pluxee con la caja propia registrada por la orden. **Quedan fuera Diageo, Inditex y Unilever**: su carpeta dorada solo se prueba a nivel de `fetch_esef` (`test_esef_golden.py`); la orden `valor fetch` necesita un ISIN que ningún fichero del repo trae. Si la columna «Código» de `unknowns` o la tabla `sources` aparecieran como línea de nota al pie, es un fallo real, no una excepción de la prueba.
11. **`tests/golden/esef/SOURCES.md` gana una sección en prosa** (nunca filas `| EMPRESA | …`: `test_esef_golden.checked` las leería como cifras comprobadas contra el informe y las compararía con el motor). Dice qué se calculó a mano y de qué líneas guardadas, y cuáles no están comprobadas contra una página.
12. **Coste**: cada `Pluxee(...)` y cada `fetch` de una empresa de la SEC se hace offline desde la caché; las pruebas construyen trece carpetas (cuatro de Pluxee y nueve de la SEC: las cuatro de cada fichero y una segunda de Micron). Se estima en uno o dos minutos; no se ha medido.

**Files**
- Create: `tests/note_support.py`, `tests/test_pluxee_note.py`, `tests/test_sec_note_figures.py`, `tests/test_no_raw_codes.py`
- Modify: `tests/golden/esef/SOURCES.md`, `tools/mutations.toml`

**Interfaces**
- Consumes: `keyfigures.REFUSAL_CLIENT_FUNDS_ROIC`, `CFO_CLIENT_FUNDS_NOTE`, `INTEREST_PAID_BASE` (Task 5); `report.CLIENT_FUNDS_NOTE`, `OWN_CASH_HINT`, `summary_figures`, `market_table`, `metrics_tables` (Tasks 5, 6 y 10); `reasons.RAW_CODE` (Task 2); `count_note.count` (Task 15); `capex.fcf_simple`, `capex.fcf_simple_flow` (Task 1); `test_analysis_own_cash.PLX_OWN`, `ST_DEBT` (Task 9); `test_pluxee_golden.Pluxee`, `run`, `FLOAT`, `OFFICIAL`, `QUOTE`; `golden_support.golden_cache`; `golden_tables.MICRON`, `MICRON_LEASE_PRINCIPAL`; `pdf_support.Page`, `make_pdf`; la orden `valor own-cash` (Task 8).
- Produces: `note_support.table_rows(block) -> list[tuple[str, list[str]]]`, `labels(block) -> list[str]`, `values(block) -> dict[str, str]`, `note_lines(block) -> list[tuple[int | None, str]]`, `refs(cell) -> list[int]`, `record_own_cash(pluxee, folder) -> dict`, `OWN_PAGE`, `OWN_QUOTE`, `OWN_REASON`.

- [ ] **Step 1: Crear los cuatro ficheros de prueba**

`tests/note_support.py`:

```python
"""What the tests that read the tables of a note share (Plan 8, Task 16): the rows and the footnotes of a
table block, and the Pluxee data folder with its own cash recorded through the real command."""

import re
from pathlib import Path

from pdf_support import Page, make_pdf
from test_pluxee_golden import Pluxee, run

NOTE = re.compile(r"^- (?:\[(\d+)\] )?(.*)$")
REF = re.compile(r"\[(\d+)\]")


def table_rows(block: str) -> list[tuple[str, list[str]]]:
    """The rows of the table of a block, each as (label, the cells after it), the header left out."""
    lines = block.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("|---")) + 1
    rows = []
    for line in lines[start:]:
        if not line.startswith("| "):
            break
        label, *cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
        rows.append((label, cells))
    return rows


def labels(block: str) -> list[str]:
    return [label for label, _ in table_rows(block)]


def values(block: str) -> dict[str, str]:
    """The first cell after the label of every row: the whole value column of a two-column table."""
    return {label: cells[0] for label, cells in table_rows(block)}


def note_lines(block: str) -> list[tuple[int | None, str]]:
    """The footnote lines of a block: (their number or None for a line without one, their text)."""
    return [(int(found[1]) if found[1] else None, found[2])
            for line in block.splitlines() if (found := NOTE.match(line))]


def refs(cell: str) -> list[int]:
    return [int(number) for number in REF.findall(cell)]


OWN_PAGE = Page(
    title="Cash and cash equivalents",
    years=(2026, 2025),
    note="Amounts in millions of euros, as presented in the consolidated statement of financial position.",
    rows=(("Own cash excluding restricted cash for clients", "548", "512"),
          ("Restricted cash related to the float", "922", "854")))
OWN_QUOTE = "Own cash excluding restricted cash for clients 548"
OWN_REASON = "the company states its own cash apart from the cash held for its clients"


def record_own_cash(pluxee: Pluxee, folder: Path) -> dict:
    """The own cash of 2026 (548 million) recorded on a fabricated page, by the command itself."""
    pdf = make_pdf(folder / "annual-report.pdf", [OWN_PAGE])
    code, out = run(pluxee.env, "own-cash", "PLX", "--fiscal-year", "2026", "--amount", "548", "--scale",
                    "millions", "--pdf", str(pdf), "--page", "1", "--quote", OWN_QUOTE, "--reason",
                    OWN_REASON)
    assert code == 0, out
    return out
```

`tests/test_pluxee_note.py`:

```python
"""Pluxee's frozen ESEF reports through the readable note (Plan 8, Task 16).

The expected figures are typed from the frozen accounts (millions of euros, fiscal year ending 31 August) with
the arithmetic in view, never copied from what the engine prints. The short-term debt of 137 is the override
of ``ST_DEBT`` (the report's current borrowings, which the chart does not map): without it the debt is 1,089.
"""

from dataclasses import replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import pytest
from note_support import labels, note_lines, record_own_cash, table_rows, values
from test_analysis_own_cash import PLX_OWN, ST_DEBT
from test_pluxee_golden import FLOAT, OFFICIAL, QUOTE, Pluxee, run

import valor.keyfigures as kf
from valor.analysis import analyse
from valor.fx import FxBook
from valor.report import CLIENT_FUNDS_NOTE, OWN_CASH_HINT, market_table, metrics_tables, summary_figures

D = Decimal
M = 10**6
YEARS = (2024, 2025, 2026)
CFO = {2024: 438, 2025: 508, 2026: 439}       # net cash provided by operating activities
CAPEX = {2024: 116, 2025: 98, 2026: 99}       # purchases of property, plant and equipment (no intangibles)
PRINCIPAL = {2024: 10, 2025: 13, 2026: 16}    # principal of the lease liabilities paid
EBIT, INTEREST_PAID = 295, 46                 # 2026
DEBT, CASH, OWN_CASH = 137 + 1089, 1306, 548  # financial debt (137 + 1,089), all the cash, the own cash
CAP = D(137_640_289) * 20 / M                 # the report's shares x the price of 20 euros: 2,752.805780
MINORITIES, LIABILITIES, OWED_TO_CLIENTS = 104, 5938, 3906
REVENUE = {2023: 1052, 2026: 1302}
EPS = {2023: D("0.55"), 2026: D("1.21")}      # diluted earnings per share as the report prints them
ROCE_MEAN = "21,0 % ✓"                        # the engine's own (a Plan 7 figure this plan leaves as is)
TODAY = date(2026, 11, 19)

SIMPLE = {year: CFO[year] - CAPEX[year] - PRINCIPAL[year] for year in YEARS}  # 312, 397, 324
BEFORE_LEASES = {year: CFO[year] - CAPEX[year] for year in YEARS}             # 322, 410, 340
FLOW, FLOW_BEFORE = D(sum(SIMPLE.values())) / 3, D(sum(BEFORE_LEASES.values())) / 3  # 344.333 and 357.333
EV_ADJUSTED = {"whole": CAP + DEBT + MINORITIES - CASH, "own": CAP + DEBT + MINORITIES - OWN_CASH}
EV_CONSERVATIVE = {basis: CAP + LIABILITIES - OWED_TO_CLIENTS + MINORITIES - cash
                   for basis, cash in (("whole", CASH), ("own", OWN_CASH))}


def one_decimal(amount: Decimal) -> str:
    return str(amount.quantize(D("0.1"), ROUND_HALF_UP)).replace(".", ",")


def pct(ratio: Decimal) -> str:
    return one_decimal(ratio * 100) + " %"


def times(ratio: Decimal) -> str:
    return one_decimal(ratio) + "x"


def cagr(first: Decimal, last: Decimal, years: int) -> Decimal:
    return D(str((float(last) / float(first)) ** (1 / years) - 1))


CAGR_REVENUE = pct(cagr(D(REVENUE[2023]), D(REVENUE[2026]), 3))  # (1,302 / 1,052) ^ (1 / 3) - 1 = 7.4 %
CAGR_EPS = pct(cagr(EPS[2023], EPS[2026], 3))                    # (1.21 / 0.55) ^ (1 / 3) - 1 = 30.1 %
YIELD_ADJUSTED = {basis: pct(FLOW / ev) for basis, ev in EV_ADJUSTED.items()}
YIELD_CONSERVATIVE = {basis: pct(FLOW_BEFORE / ev) for basis, ev in EV_CONSERVATIVE.items()}
COVER = times(D(EBIT) / INTEREST_PAID)                           # 295 / 46 on the interest PAID

WHOLE = " (toda la caja)"
OWN = " (solo caja propia)"
WHOLE_ROWS = [
    ("ROCE medio (3 años)", ROCE_MEAN),
    ("ROIC medio (5 años)" + WHOLE, "—"),
    ("Rentabilidad FCF simple sobre VE ajustado (3 años)" + WHOLE, YIELD_ADJUSTED["whole"]),
    ("Rentabilidad FCF simple sobre VE conservador (3 años)" + WHOLE, YIELD_CONSERVATIVE["whole"]),
    ("Deuda financiera neta / EBIT" + WHOLE, "Caja neta " + times(D(CASH - DEBT) / EBIT)),
    ("Cobertura de intereses (sobre intereses pagados)", COVER),
    ("Ventas, CAGR 3 años", CAGR_REVENUE + " ✓"),
    ("BPA diluido, CAGR 3 años", CAGR_EPS + " ✓"),
]
OWN_ROWS = [
    WHOLE_ROWS[0], WHOLE_ROWS[1], WHOLE_ROWS[2],
    ("Rentabilidad FCF simple sobre VE ajustado (3 años)" + OWN, YIELD_ADJUSTED["own"]),
    WHOLE_ROWS[3],
    ("Rentabilidad FCF simple sobre VE conservador (3 años)" + OWN, YIELD_CONSERVATIVE["own"]),
    WHOLE_ROWS[4],
    ("Deuda financiera neta / EBIT" + OWN, times(D(DEBT - OWN_CASH) / EBIT)),
    *WHOLE_ROWS[5:],
]
SOURCE_LINE = ("Caja propia: 548,0 M EUR, cifra del ejercicio 2026 del informe anual (PDF, p. 4; registro 1 "
               "de `valor own-cash`, juicio J)")


@pytest.fixture(scope="module")
def pluxee(tmp_path_factory):
    return Pluxee(tmp_path_factory.mktemp("pluxee-note"), [*FLOAT, ST_DEBT])


def analysed(world: Pluxee, **detail):
    detail = {**(world.company.detail or {}), "official_count": OFFICIAL, **detail}
    company = replace(world.company, detail=detail)
    return analyse(company, world.all_facts, QUOTE, FxBook({}), today=TODAY)


def test_the_hand_arithmetic_of_the_pins_is_what_the_comments_say():
    assert (SIMPLE, BEFORE_LEASES) == ({2024: 312, 2025: 397, 2026: 324}, {2024: 322, 2025: 410, 2026: 340})
    assert CAP == D("2752.80578") and EV_ADJUSTED == {"whole": D("2776.80578"), "own": D("3534.80578")}
    assert EV_CONSERVATIVE == {"whole": D("3582.80578"), "own": D("4340.80578")}
    assert (YIELD_ADJUSTED, YIELD_CONSERVATIVE) == ({"whole": "12,4 %", "own": "9,7 %"},
                                                    {"whole": "10,0 %", "own": "8,2 %"})
    assert (COVER, CAGR_REVENUE, CAGR_EPS) == ("6,4x", "7,4 %", "30,1 %")


def test_the_summary_of_a_company_with_client_funds_and_no_own_cash(pluxee):
    text = summary_figures(analysed(pluxee))
    assert labels(text) == [label for label, _ in WHOLE_ROWS]
    shown = values(text)
    for label, start in WHOLE_ROWS:
        assert shown[label].startswith(start), (label, shown[label])
    notes = [note for _, note in note_lines(text)]
    refused = "no se usa ROIC (ejercicio 2026) porque " + kf.REFUSAL_CLIENT_FUNDS_ROIC
    assert any(refused in note for note in notes)  # the single-year ROIC is 70.6 %: the float moves it
    assert "70,6" not in text
    assert sum(kf.CFO_CLIENT_FUNDS_NOTE in note for note in notes) == 1  # two rows, one footnote (C2)
    assert any(kf.INTEREST_PAID_BASE in note for note in notes)
    assert CLIENT_FUNDS_NOTE in notes and OWN_CASH_HINT in notes  # today's caveat stays, and the hint comes


def test_the_summary_with_an_own_cash_has_eleven_rows_with_the_twins_below_their_rows(pluxee):
    text = summary_figures(analysed(pluxee, own_cash=PLX_OWN))
    assert labels(text) == [label for label, _ in OWN_ROWS]
    shown = values(text)
    for label, start in OWN_ROWS:
        assert shown[label].startswith(start), (label, shown[label])
    notes = [note for _, note in note_lines(text)]
    assert SOURCE_LINE in notes and OWN_CASH_HINT not in notes and CLIENT_FUNDS_NOTE in notes
    assert sum(kf.CFO_CLIENT_FUNDS_NOTE in note for note in notes) == 1  # four rows, one footnote (C2)


def test_the_market_table_names_the_cash_of_every_ev_and_ratio(pluxee):
    shown = values(market_table(analysed(pluxee, own_cash=PLX_OWN)))
    assert shown["VE ajustado (M)" + WHOLE].startswith("2.776,8")
    assert shown["VE ajustado (M)" + OWN].startswith("3.534,8")
    assert shown["VE conservador (M)" + WHOLE].startswith("3.582,8")
    assert shown["VE conservador (M)" + OWN].startswith("4.340,8")
    assert shown["VE / EBIT (2026)" + WHOLE].startswith(times((EV_ADJUSTED["whole"]) / EBIT))
    assert shown["VE / EBIT (2026)" + OWN].startswith(times(EV_ADJUSTED["own"] / EBIT))
    assert shown["Capitalización (M)"].startswith("2.752,8")  # the market cap is no cash: no suffix


def test_the_solidity_table_has_the_own_cash_twins_only_in_the_year_it_was_recorded(pluxee):
    text = metrics_tables(analysed(pluxee, own_cash=PLX_OWN))["metrics_solidity"]
    rows = dict(table_rows(text))
    for label in ("Liquidez" + WHOLE, "Deuda financiera neta" + WHOLE, "Deuda neta / EBIT" + WHOLE):
        assert label in rows, label
    debt, ratio = rows["Deuda financiera neta" + OWN], rows["Deuda neta / EBIT" + OWN]
    assert debt[:3] == ratio[:3] == ["—", "—", "—"]  # 2023 to 2025: nothing recorded, and no footnote either
    assert debt[3].startswith(one_decimal(D(DEBT - OWN_CASH)))  # 1,226 - 548 = 678
    assert ratio[3].startswith(times(D(DEBT - OWN_CASH) / EBIT))  # 678 / 295
    assert rows["Deuda financiera neta" + WHOLE][3].startswith("Caja neta 80,0")  # 1,226 - 1,306
    plain = metrics_tables(analysed(pluxee))["metrics_solidity"]
    assert not [label for label in labels(plain) if OWN in label]


def test_the_own_cash_recorded_by_the_command_reaches_the_tables_and_leaves_with_it(
        tmp_path_factory):
    world = Pluxee(tmp_path_factory.mktemp("pluxee-own-cash"), [*FLOAT, ST_DEBT])
    recorded = record_own_cash(world, tmp_path_factory.mktemp("own-cash-pdf"))
    assert recorded["amount"] == "548000000" and recorded["cross_check"]["exceeds_liquid"] is False
    code, metrics = run(world.env, "metrics", "PLX", "--years", "4")
    assert code == 0, metrics
    solidity = metrics["series"]["solidity"]
    assert D(solidity["net_debt_own_cash"]["2026"]["value"]) == (DEBT - OWN_CASH) * M
    assert solidity["net_debt_own_cash"]["2026"]["mark"] == "P½J"
    assert solidity["net_debt_own_cash"]["2025"]["reason"] == "own_cash_not_recorded"
    assert D(solidity["net_debt"]["2026"]["value"]) == (DEBT - CASH) * M  # the first basis did not move
    code, out = run(world.env, "report-tables", "PLX")
    assert code == 0, out
    shown = values(out["tables"]["summary_figures"])
    assert shown["Deuda financiera neta / EBIT" + OWN].startswith(times(D(DEBT - OWN_CASH) / EBIT))
    assert shown["Deuda financiera neta / EBIT" + WHOLE].startswith("Caja neta 0,3x")
    assert "Deuda financiera neta" + OWN in labels(out["tables"]["metrics_solidity"])
    code, removed = run(world.env, "own-cash", "PLX", "remove", str(recorded["id"]))
    assert code == 0, removed
    code, again = run(world.env, "metrics", "PLX", "--years", "4")
    assert code == 0 and not [key for key in again["series"]["solidity"] if "own_cash" in key]
    code, out = run(world.env, "report-tables", "PLX")
    assert code == 0 and len(labels(out["tables"]["summary_figures"])) == 8
    assert OWN_CASH_HINT in [note for _, note in note_lines(out["tables"]["summary_figures"])]
```

`tests/test_sec_note_figures.py`:

```python
"""The four frozen SEC companies through the readable summary (Plan 8, Task 16).

None of them keeps client funds, so what must hold is the other half of the rule: the labels and the figures
that were there stay byte for byte, nothing says «toda la caja» or «caja propia», and the only change is the
one the spec asks for: a growth over ten years the filings cannot give falls back to the one over five, and
says so. The figures of the summary are today's (Plan 7), read on the frozen data before this plan touched
anything.
"""

import json
import shutil
from decimal import Decimal
from types import SimpleNamespace

import pytest
from golden_support import golden_cache
from golden_tables import MICRON, MICRON_LEASE_PRINCIPAL
from note_support import labels, note_lines, refs, values
from test_pluxee_golden import run

from valor import cli
from valor.calc import Grid
from valor.config import load_config
from valor.metrics.capex import fcf_simple, fcf_simple_flow
from valor.report import OWN_CASH_HINT

D = Decimal
M = 10**6
NO_FIGURE = "—"  # no quote is stored in these folders: a yield over an EV has no figure to show
YIELDS = ["Rentabilidad FCF sobre VE ajustado (5 años)", "Rentabilidad FCF sobre VE conservador (5 años)"]


def rows(roce, roic, debt, cover, sales, eps, roic_label="ROIC medio (5 años)"):
    """The eight rows of the summary: the label of each and where its value cell starts."""
    return [("ROCE medio (5 años)", roce), (roic_label, roic), (YIELDS[0], NO_FIGURE), (YIELDS[1], NO_FIGURE),
            ("Deuda financiera neta / EBIT", debt), ("Cobertura de intereses", cover),
            ("Ventas, CAGR 5 años", sales), ("BPA diluido, CAGR 5 años", eps)]


# The figures and marks of today's summary on each frozen company, read before this plan changed anything. The
# two growth rows are the five-year fallback of a ten-year figure the filings cannot give (history from 2017).
SUMMARY = {
    "AAPL": rows("58,7 % ✓", "89,2 % ✓J", "0,3x ✓J", "—", "8,7 % ✓", "17,9 % ✓"),
    "KO": rows("15,0 % ✓", "—", "—", "8,3x ✓", "7,7 % ✓", "11,2 % ✓"),
    "WMT": rows("16,5 % ✓", "16,1 % ✓", "1,1x ✓", "12,9x ✓", "4,9 % ✓", "11,5 % ✓"),
    "MU": rows("21,5 % ✓", "36,0 % ✓JN", "Caja neta 0,4x ✓J", "937,2x ✓J", "36,9 % ✓", "70,6 % ✓",
               roic_label="ROIC medio (4 años)"),
}


def build(ticker: str, factory) -> SimpleNamespace:
    root = factory.mktemp(ticker.lower())
    shutil.copytree(golden_cache(ticker), root / "cache")
    env = {"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"}
    assert run(env, "fetch", ticker, "--years", "12")[0] == 0
    code, out = run(env, "report-tables", ticker)
    assert code == 0, out
    ctx = cli.build_context(load_config(env))
    try:
        all_facts = cli._facts(ctx, ctx.store.company(ticker))
    finally:
        ctx.store.close()
    facts = {(f.line_item, f.fiscal_year): f.value for f in all_facts}
    return SimpleNamespace(ticker=ticker, tables=out["tables"], all_facts=all_facts, facts=facts)


@pytest.fixture(scope="module", params=sorted(SUMMARY))
def sec(request, tmp_path_factory):
    return build(request.param, tmp_path_factory)


def growth_text(facts, line: str, last: int) -> str:
    """The compound growth over the five years to ``last``, by hand from the two stored figures."""
    ratio = float(facts[(line, last)]) / float(facts[(line, last - 5)])
    return f"{(ratio ** 0.2 - 1) * 100:.1f}".replace(".", ",") + " %"


def last_year(summary: str) -> int:
    return int(summary.split("(ejercicio ")[1].split(")")[0])


def test_the_summary_keeps_the_figures_of_today_and_the_growth_falls_back_to_five_years(sec):
    summary = sec.tables["summary_figures"]
    assert labels(summary) == [label for label, _ in SUMMARY[sec.ticker]]
    shown = values(summary)
    for label, start in SUMMARY[sec.ticker]:
        assert shown[label].startswith(start), (sec.ticker, label, shown[label])


def test_the_growth_rows_are_the_hand_growth_over_five_years_and_say_why_it_is_not_ten(sec):
    summary = sec.tables["summary_figures"]
    last, shown = last_year(summary), values(summary)
    numbered = {number: text for number, text in note_lines(summary) if number is not None}
    for label, line, base in (("Ventas, CAGR 5 años", "revenue", "Ventas"),
                              ("BPA diluido, CAGR 5 años", "eps_diluted", "BPA diluido")):
        assert shown[label].startswith(growth_text(sec.facts, line, last) + " ✓"), (sec.ticker, label)
        prefix = (f"Crecimiento anual compuesto sobre 5 años, no sobre 10: {base}, CAGR 10 años no está "
                  "disponible (")
        assert any(numbered.get(number, "").startswith(prefix) for number in refs(shown[label])), label


def test_a_company_without_client_funds_says_nothing_of_the_cash_basis(sec):
    everything = json.dumps(sec.tables, ensure_ascii=False)
    for text in ("toda la caja", "solo caja propia", "Caja propia", "own-cash", OWN_CASH_HINT):
        assert text not in everything, (sec.ticker, text)
    solidity = set(labels(sec.tables["metrics_solidity"]))
    assert {"Liquidez", "Deuda financiera neta", "Deuda neta / EBIT"} <= solidity


@pytest.fixture(scope="module")
def micron(tmp_path_factory):
    return build("MU", tmp_path_factory)


def test_micron_simple_flow_does_not_charge_the_lease_principal_its_debt_already_holds(micron):
    grid = Grid(micron.all_facts, ())
    for year in (2021, 2022, 2023):
        by_hand = (D(MICRON["cfo"][year]) + D(MICRON["capex_ppe"][year])) * M  # operations less the capex
        flow, simple = fcf_simple_flow(grid, year), fcf_simple(grid, year)
        assert flow.value == by_hand, year
        assert simple.value == by_hand - MICRON_LEASE_PRINCIPAL[year] * M, year  # what the old flow said
        assert flow.mark == "✓J" and "leases_inside_debt" in flow.notes, year
        assert "leases_inside_debt" not in simple.notes, year
    assert D(MICRON["cfo"][2023]) + D(MICRON["capex_ppe"][2023]) == -6117  # no growth capex: 1,559 - 7,676
```

`tests/test_no_raw_codes.py`:

```python
"""No raw reason code reaches a footnote of any frozen real company (Plan 8, C1).

The companies the command line can fetch offline from tests/golden: Apple, Coca-Cola, Walmart and Micron
from their 10-K, and Pluxee from its ESEF reports, the last one also with an own cash recorded. The count is
that of tools/count_note.py, the rule of the acceptance: a footnote line (of any table but the
interrogation) with an identifier of the engine in it, or with only chart line ids. The column «Código» of
unknowns and the table sources are cells, not footnote lines, and stay as they are.
"""

import importlib.util
import json
import shutil
from pathlib import Path

import pytest
from golden_support import golden_cache
from note_support import record_own_cash
from test_analysis_own_cash import ST_DEBT
from test_pluxee_golden import FLOAT, Pluxee, run

from valor.reasons import RAW_CODE

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("count_note", ROOT / "tools" / "count_note.py")
count_note = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(count_note)

SEC = ["AAPL", "KO", "WMT", "MU"]


@pytest.fixture(scope="module", params=[*SEC, "PLUXEE", "PLUXEE_OWN_CASH"])
def tables(request, tmp_path_factory):
    name = request.param
    root = tmp_path_factory.mktemp(name.lower())
    if name in SEC:
        shutil.copytree(golden_cache(name), root / "cache")
        env, ticker = {"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"}, name
        assert run(env, "fetch", ticker, "--years", "12")[0] == 0
    else:
        world = Pluxee(root, [*FLOAT, ST_DEBT])
        env, ticker = world.env, "PLX"
        if name == "PLUXEE_OWN_CASH":
            record_own_cash(world, tmp_path_factory.mktemp("own-cash-pdf"))
    code, out = run(env, "report-tables", ticker)
    assert code == 0, out
    return out["tables"]


def footnote_codes(tables: dict[str, str]) -> list[str]:
    """The footnote lines that still name an engine identifier, for the message of a failure."""
    return [f"{name}: {line}" for name, text in tables.items() if not name.startswith("interrogation")
            for line in text.splitlines() if line.startswith("- ") and RAW_CODE.search(line)]


def test_no_footnote_of_any_table_is_a_raw_code(tables, tmp_path):
    path = tmp_path / "run.json"
    path.write_text(json.dumps({"tables": tables}), encoding="utf-8")
    counted = count_note.count(path)
    assert counted["tables"] >= 10 and counted["footnote_lines"] > 0  # it did count something
    assert counted["raw_code_lines"] == 0 and counted["raw_id_lines"] == 0, footnote_codes(tables)
    assert footnote_codes(tables) == []
    assert "motivo del motor" not in json.dumps(tables, ensure_ascii=False)  # the safety net never showed
```

- [ ] **Step 2: Correrlas (esperado: pasan)**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 .venv/bin/python -m pytest -q tests/test_pluxee_note.py tests/test_sec_note_figures.py tests/test_no_raw_codes.py 2>&1 | tail -15
```
Esperado: todo en verde. Si algo falla, **no se fuerza el test**: se lee el fallo con esta tabla.
- *La aritmética de `test_the_hand_arithmetic_of_the_pins_is_what_the_comments_say`*: es un error de tecleo; se corrige contra las líneas guardadas (`valor accounts PLX --years 4` sobre una copia con `VALOR_DATA_DIR`).
- *Una fila de Pluxee distinta de la tecleada*: el motor del Plan 7 daba, con las mismas entradas, «ROCE medio (3 años) 21,0 % ✓», «ROIC medio (5 años) — [1]», «Deuda financiera neta / EBIT Caja neta 0,3x ✓J», «Cobertura de intereses — [4]» y los CAGR de 10 años vacíos (medido el 2026-12-06). Si la diferencia está en una fila que las tareas 1 a 10 tocaron (una rentabilidad, una etiqueta), es un fallo de esas tareas o del plan: se cuenta como duda con el valor visto y el esperado, y no se cambia la constante.
- *Una cifra de la SEC distinta*: igual; las del Plan 7 están en el `SUMMARY` del fichero. Si cambió una **cifra** de una fila que el plan no toca (ROCE, ROIC, deuda / EBIT, cobertura), es un cambio no deseado y se arregla en el código, no en la prueba.
- *`report-tables PLX` falla en la prueba de punta a punta o en la de códigos crudos*: se cuenta tal cual en el informe (sobre la carpeta congelada de Pluxee funcionaba en el motor del Plan 7).
- *La columna «Código» de `unknowns` o la tabla `sources` en `footnote_codes`*: es un fallo real de la Task 3; se dice y se arregla allí.

- [ ] **Step 3: Anotar a mano lo calculado en `tests/golden/esef/SOURCES.md`**

Añadir al final del fichero (una línea en blanco antes), **sin filas de tabla**:

```markdown

## Plan 8: figures calculated from the rows above

Not checked against a page of the report: calculated from the lines the frozen Pluxee reports store, with the
arithmetic of `tests/test_pluxee_note.py` in view. Millions of euros; fiscal years end on 31 August. The cash
flow of 2025 and 2026 and the revenue of both years are rows of the table above; the other lines are read
from the stored facts (`valor accounts PLX --years 4` on a copy of the frozen cache).

- Simple free cash flow, 2024 to 2026: cash from operations (438, 508, 439) less the purchases of property,
  plant and equipment (116, 98, 99) less the principal of the lease liabilities paid (10, 13, 16): 312, 397 and
  324, a mean of 344.333. Before leases (the same without the principal): 322, 410 and 340, a mean of 357.333.
- Financial debt, 2026: current borrowings 137 (`plx:CurrentBorrowingsAndFinancialDebts`, a concept the chart
  does not map: the tests override it to `st_debt`) plus long-term borrowings 1,089 = 1,226. Without the
  override the debt is 1,089: the net debt on the own cash of 548 would be 541 (1.83x), not 678 (2.30x).
- EBIT 295 and interest paid 46 (2026): cover on the interest paid 295 / 46 = 6.41x. The financial expense of
  the income statement is not tagged, so the cover on it is a gap.
- Enterprise value, 2026: 137,640,289 shares x a price of 20 euros = 2,752.805780; minorities 104; total
  liabilities 5,938; obligations to clients 3,906; cash 1,306; own cash 548 (a stand-in, a fabricated page: it
  is not Pluxee's figure). Adjusted: 2,752.806 + 1,226 + 104 - 1,306 = 2,776.806 (all the cash) and 3,534.806
  (own cash). Conservative: 2,752.806 + 5,938 - 3,906 + 104 - 1,306 = 3,582.806 and 4,340.806.
- Yields: 344.333 / 2,776.806 = 12.4 %, 357.333 / 3,582.806 = 10.0 %, 344.333 / 3,534.806 = 9.7 %,
  357.333 / 4,340.806 = 8.2 %.
- Growth over three years: revenue (1,302 / 1,052)^(1/3) - 1 = 7.4 %; diluted earnings per share (1.21 / 0.55)^(1/3)
  - 1 = 30.1 %. The history starts in 2023, so the ten- and five-year figures are gaps.
- The mean ROCE of 21.0 % over 2024 to 2026 is the engine's own figure, not recalculated here.

## Plan 8: the summary of the four SEC companies

The value column of `summary_figures` as the Plan 7 engine printed it on the frozen filings (Apple 2025, Coca-Cola
2025, Walmart 2026, Micron 2026; no quote stored, so the two yields over an EV are gaps): the pins of
`tests/test_sec_note_figures.py`. The growth over five years is recalculated there from two stored figures,
(last year / five years earlier)^(1/5) - 1, for the revenue and the diluted earnings per share.
```
Después: `.venv/bin/python -m pytest -q tests/test_esef_golden.py 2>&1 | tail -3` (el fichero sigue leyéndose: ninguna línea nueva empieza por `| EMPRESA |`).

- [ ] **Step 4: Suite entera y `ruff`**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -5
.venv/bin/ruff check .
```

- [ ] **Step 5: Mutaciones (`p8-16`)**

Añadir al final de `tools/mutations.toml`:

```toml
[[mutation]]
task = "p8-16"
file = "src/valor/keyfigures.py"
old = '''    if measure.refuse_with_funds and client_funds:'''
new = '''    if measure.refuse_with_funds and not client_funds:'''
tests = ["tests/test_pluxee_note.py"]
note = "the single-year ROIC of Pluxee (70.6 %) is shown"

[[mutation]]
task = "p8-16"
file = "src/valor/metrics/ratios.py"
old = '''div(ebit, -paid, "interest_paid")'''
new = '''div(ebit, paid, "interest_paid")'''
tests = ["tests/test_pluxee_note.py"]
note = "the interest paid keeps its outflow sign: Pluxee has no cover on it"

[[mutation]]
task = "p8-16"
file = "src/valor/metrics/capex.py"
old = '''        return calc(f"fcf_simple_flow@{y}", lambda cfo, capex: cfo - capex,'''
new = '''        return calc(f"fcf_simple_flow@{y}", lambda cfo, capex: cfo - capex - 1,'''
tests = ["tests/test_sec_note_figures.py"]
note = "Micron's simple flow is off by one"

[[mutation]]
task = "p8-16"
file = "src/valor/keyfigures.py"
old = '''    whole = WHOLE_CASH if funds else ""'''
new = '''    whole = WHOLE_CASH'''
tests = ["tests/test_sec_note_figures.py"]
note = "a company without client funds gets the whole-cash suffix"

[[mutation]]
task = "p8-16"
file = "src/valor/keyfigures.py"
old = '''OWN_CASH_ONLY = " (solo caja propia)"'''
new = '''OWN_CASH_ONLY = " (caja propia)"'''
tests = ["tests/test_pluxee_note.py"]
note = "the own-cash suffix changes its words"

[[mutation]]
task = "p8-16"
file = "src/valor/report.py"
old = '''"de `valor own-cash`, juicio J)")'''
new = '''"de `valor own-cash`)")'''
tests = ["tests/test_pluxee_note.py"]
note = "the source line of the own cash forgets that it is a judgement"

[[mutation]]
task = "p8-16"
file = "src/valor/keyfigures.py"
old = '''        plan = [*plan[:3], twin_adjusted, plan[3], twin_conservative, plan[4], twin_debt, *plan[5:]]'''
new = '''        plan = [*plan[:3], plan[3], twin_adjusted, twin_conservative, plan[4], twin_debt, *plan[5:]]'''
tests = ["tests/test_pluxee_note.py"]
note = "the twins are not right below their rows"

[[mutation]]
task = "p8-16"
file = "src/valor/keyfigures.py"
old = '''note=FEWER_YEARS_NOTE if n != 10 else None'''
new = '''note=FEWER_YEARS_NOTE if n != 5 else None'''
tests = ["tests/test_sec_note_figures.py"]
note = "the growth over five years does not say it is not ten"

[[mutation]]
task = "p8-16"
file = "src/valor/reasons.py"
old = '''    family = _family(code)'''
new = '''    family = None'''
tests = ["tests/test_no_raw_codes.py"]
note = "a code with no family reaches the footnotes of the frozen companies"
```
Las nueve filas se escribieron contra los bloques de código de las tareas 1, 2, 5 y 10 de este plan (cada `old` aparece una vez en su fichero); si `mutate.py` dice que un `old` no aparece o aparece dos veces, el implementador lo ajusta al texto real y lo cuenta en su informe.

```bash
.venv/bin/python tools/mutate.py --task p8-16
```
Esperado: `→ 9 KILLED`. Una mutación que sobrevive es un hueco de la prueba: se endurece la prueba, no se quita la fila.

- [ ] **Step 6: Commit**

```bash
git add tests/note_support.py tests/test_pluxee_note.py tests/test_sec_note_figures.py tests/test_no_raw_codes.py tests/golden/esef/SOURCES.md tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test(golden): the readable summary pinned on Pluxee and the four SEC companies, and no raw code in any frozen table" -m "$TRAILERS"
```

---

### Task 17: [controlador] La medida de aceptación, antes y después, sobre copias

Aquí se mide, con la regla fija de `tools/count_note.py` (Task 15), lo que la spec promete (criterios 1 a 3 de «Acceptance»). **Solo la hace el controlador**: lee la carpeta de datos real y la entrega congelada, que ningún implementador puede leer. Nada de esta tarea escribe en la carpeta real, en la entrega congelada ni en el árbol principal: todo ocurre sobre copias dentro de `/home/josemi/valor-plan8-medida/` (carpeta nueva, que no es ninguna de las vedadas).

**Condición de entrada.** Las Tasks 1 a 16 hechas, cada una con su informe y su revisión (`revisor-codigo`), y la suite entera en verde en la punta de `feat/plan8-note`.

**Decisiones de la tarea.**
1. **Primero se une `main` a la rama, en local.** `main` lleva dos commits que la rama no tiene (`3df189e`, que da a cada recuento de acciones su empresa y hace que `report-tables` liste también los de los competidores, y `1cfcf43`, su prueba de guarda; tocan `cli.py`, `sharecount.py`, `references/interrogation.md` y `tools/mutations.toml`). Medir con un «antes» que no los tenga mezclaría dos cambios; por eso el «antes» es `main` tal como está y el «después» es la rama con `main` dentro. Los conflictos previsibles: `tools/mutations.toml` (las dos puntas añaden filas al final: se conservan las dos, las de `main` primero), `references/interrogation.md` (la Task 11 y la 14 escriben junto a la frase de los recuentos: se conserva la de `main` entera y se añade la de la caja propia detrás) y `cli.py` en `cmd_report_tables`, donde `counts` ahora suma los recuentos de los competidores: **la caja propia de la ejecución sigue siendo solo la de la empresa principal** (decisión de la Task 11), así que se conserva `counts` de `main` y las líneas de la caja propia se dejan como están.
2. **El «antes» es el motor de `main` y el «después» es esta rama**, los dos corridos con el mismo intérprete (`.venv/bin/python` de este worktree) y `PYTHONPATH` apuntando a su `src`. **No** se usa el `valor` instalado (el modo editable del `.venv` apunta al árbol principal, ver Prerrequisitos 1). El contador corre siempre con el `src` de la rama (necesita `valor.reasons`, que `main` no tiene).
3. **Todo en modo sin red** (`VALOR_OFFLINE=1`): `report-tables` solo lee lo guardado.
4. **Los parámetros de cada medida son los de la entrega congelada** (`params` de su ejecución: años, pares, ventana, categoría de Lynch, ingresos mínimos), para que el antes y el después sean la misma pregunta.
5. **La vara de medir es el contador de la Task 15, para el «antes» y para el «después»** (la misma regla en los dos lados). Los 109, 83, 21 y 156 de la spec se contaron a mano: el contador se pasa sobre la ejecución congelada y, si su «antes» no coincide, **los números del contador son los que van a la decisión 0014, con la diferencia con la spec dicha**. La regla del contador (líneas de nota al pie, código crudo e id de línea crudo son clases disjuntas) **no se toca** para que coincida: lo que cuenta es la diferencia entre el antes y el después con la misma regla.
6. **El estado de la shell no pasa de una llamada a otra** (el `Bash` del controlador no conserva variables ni funciones). Todo lo que las órdenes siguientes necesitan (`W`, `MAIN`, `M`, `val`, `args`, las rutas de las ejecuciones congeladas y, en la Task 18, `STAMP`) se escribe una vez en `$M/vars.sh` y **cada llamada empieza con `. /home/josemi/valor-plan8-medida/vars.sh`**. Todas las variables de ruta van entre comillas, porque la ejecución de Golar tiene espacios en la ruta.
7. **La caja propia de Pluxee se registra solo en la copia del «después»**, con la cifra y la página del informe anual que ya cita el recuento de acciones de la copia. Si el informe no da una cifra de caja propia con sus palabras, **no se inventa**: se mide sin ella, se dice y el criterio 1 se cumple solo en su mitad (la de las filas vacías).

- [ ] **Step 1: Unir `main` a la rama, en local**

```bash
W=/home/josemi/Software/Repos/value-analyst/.worktrees/plan8
MAIN=/home/josemi/Software/Repos/value-analyst
cd $W && git status --porcelain            # vacío
git merge main -m "Merge main into feat/plan8-note" -m "$TRAILERS"
```
(Con `git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez` delante, como en todos los commits.) Si hay conflictos, se resuelven como dice la decisión 1 y se termina con `git add` y `git -c … commit --no-edit`. Después, **la suite entera con las tres puertas y `ruff`** (los comandos de siempre): `tests/test_peer_share_count.py` es de `main` y debe seguir verde con las tareas 11 y 14.

- [ ] **Step 2: Preparar el «antes», las copias y las funciones**

```bash
MAIN=/home/josemi/Software/Repos/value-analyst
M=/home/josemi/valor-plan8-medida
mkdir -p "$M/antes" && git -C "$MAIN" archive main src | tar -x -C "$M/antes"     # el motor de main, solo su src
test -f "$M/antes/src/valor/__init__.py" || { echo "el «antes» no tiene src: PARAR"; exit 1; }  # sin él, la instalación editable importaría el src de main en silencio
cat > "$M/vars.sh" <<'SH'
W=/home/josemi/Software/Repos/value-analyst/.worktrees/plan8
MAIN=/home/josemi/Software/Repos/value-analyst
M=/home/josemi/valor-plan8-medida
TRAILERS='Co-Authored-By: Claude <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_018sEc4ryqriprzoMZEF8pvu'
val() {   # val <src del motor> <carpeta de datos> <argumentos de valor...>
  PYTHONPATH="$1/src" VALOR_OFFLINE=1 VALOR_DATA_DIR="$2" "$W/.venv/bin/python" \
    -c 'import sys; from valor.cli import main; sys.exit(main())' "${@:3}"
}
args() {   # args <ejecución congelada>  ->  la línea de opciones de report-tables (sin comillas a propósito)
  python3 "$M/args.py" "$1"
}
SH
. "$M/vars.sh"
pgrep -af 'bin/[v]alor|valor[.]mcpserver' || echo "ningún proceso de valor"  # [v]: the pattern does not match this shell's own line
cp -a /home/josemi/valor-entregas/datos "$M/origen-sesion"      # solo se lee: se copia FUERA de valor-entregas
cp -a "$HOME/.local/share/valor" "$M/origen-usuario"
for D in "$M/origen-sesion" "$M/origen-usuario"; do
  val "$M/antes" "$D" status | python3 -c \
    'import json,sys; print([c["ticker"] for c in json.load(sys.stdin)["companies"]])'
done
```
Se copian las dos carpetas reales una sola vez (`origen-sesion`, la de la sesión de pago, y `origen-usuario`, la del usuario) y `status` se corre sobre las copias: así ni siquiera una lectura toca el almacén real. El almacén de la entrega congelada (`valor-entregas/datos`) **nunca lo abre el motor nuevo**: aquí solo se abre su copia en `$M`, con el motor de `main` (que lo deja como está: es V6). Dice en qué carpeta vive cada empresa (Pluxee, `PLX`, probablemente en la de la sesión de pago; Golar, `GLNG`, probablemente en la del usuario; **se mira, no se supone**). Después, una copia para el «antes» y otra para el «después» de cada empresa, partiendo de esas copias (`origen-*`):

```bash
. /home/josemi/valor-plan8-medida/vars.sh
PLX_SRC="$M/<origen-sesion u origen-usuario, donde está PLX>"
GLNG_SRC="$M/<origen-sesion u origen-usuario, donde está GLNG>"
cp -a "$PLX_SRC"  "$M/datos-antes-PLX"  ; cp -a "$PLX_SRC"  "$M/datos-despues-PLX"
cp -a "$GLNG_SRC" "$M/datos-antes-GLNG" ; cp -a "$GLNG_SRC" "$M/datos-despues-GLNG"
cmp "$M/datos-antes-PLX/valor.sqlite" "$M/datos-despues-PLX/valor.sqlite" && cmp "$M/datos-antes-GLNG/valor.sqlite" "$M/datos-despues-GLNG/valor.sqlite" && echo "copias idénticas"
```
Esperado: `copias idénticas`.

- [ ] **Step 3: Migrar la copia del «después» y comprobar que el motor antiguo la rechaza**

```bash
. /home/josemi/valor-plan8-medida/vars.sh
val "$W" "$M/datos-despues-PLX" status > /dev/null                  # el primer mando de la rama migra la copia
val "$W" "$M/datos-despues-GLNG" status > /dev/null
python3 - <<'PY'
import sqlite3
for name in ("PLX", "GLNG"):
    c = sqlite3.connect(f"file:/home/josemi/valor-plan8-medida/datos-despues-{name}/valor.sqlite?mode=ro", uri=True)
    print(name, "user_version", c.execute("PRAGMA user_version").fetchone()[0],
          "own_cash rows", c.execute("SELECT count(*) FROM own_cash").fetchone()[0])
PY
val "$M/antes" "$M/datos-despues-PLX" status; echo "exit=$?"
```
Esperado: `user_version 7` y `own_cash rows 0` en las dos; y la última orden sale con código 1 y `schema version 7 … written by a newer valor` (el motor antiguo se niega: Deployment). Si el motor antiguo abre la copia migrada, es un fallo grave de la Task 7 y se para aquí.

- [ ] **Step 4: Los parámetros de cada entrega congelada**

```bash
. /home/josemi/valor-plan8-medida/vars.sh
ls /home/josemi/valor-entregas/Pluxee/                # el stem de la nota y su ejecución <stem>.json
ls "$HOME/.local/share/valor/runs/GLNG 2026-11-06/"   # la ejecución congelada de Golar (la ruta lleva espacios)
cat > "$M/args.py" <<'PY'
import json, sys
p = json.load(open(sys.argv[1], encoding="utf-8"))["params"]
out = ["--years", str(p["years"]), "--min-revenue-eur", p["min_revenue_eur"]]
if p["peers"]:
    out += ["--peers", *p["peers"]]
if p.get("fcf_window"):
    out += ["--fcf-window", str(p["fcf_window"]), "--lynch", p["lynch"]]
print(" ".join(out))
PY
cat >> "$M/vars.sh" <<'SH'
FROZEN_PLX="/home/josemi/valor-entregas/Pluxee/<stem>.json"
FROZEN_GLNG="$HOME/.local/share/valor/runs/GLNG 2026-11-06/Golar LNG (GLNG) 2026-11-06.json"
SH
```
(Solo lee las entregas congeladas. `args` imprime las opciones sin espacios dentro de un valor, así que se usa **sin** comillas en `report-tables`; la ruta que se le pasa, **con** comillas: `args "$F"`. Se sustituye `<stem>` en `vars.sh` por el nombre real.)

- [ ] **Step 5: El «antes» y el «después» de Golar y de Pluxee (sin caja propia todavía)**

```bash
. /home/josemi/valor-plan8-medida/vars.sh
for E in PLX GLNG; do
  if [ "$E" = PLX ]; then F="$FROZEN_PLX"; else F="$FROZEN_GLNG"; fi
  val "$M/antes" "$M/datos-antes-$E"    report-tables "$E" $(args "$F") --run "$M/antes-$E.json"   > "$M/antes-$E.out.json"
  val "$W"       "$M/datos-despues-$E"  report-tables "$E" $(args "$F") --run "$M/despues-$E.json" > "$M/despues-$E.out.json"
done
while IFS='|' read -r label path; do      # el separador es `|`: ninguna ruta lo lleva y las de Golar llevan espacios
  printf '%s ' "$label"
  PYTHONPATH="$W/src" "$W/.venv/bin/python" "$W/tools/count_note.py" "$path" | python3 -c \
    'import json,sys; d=json.load(sys.stdin); print({k: d[k] for k in ("rows","empty_rows","empty_cells","footnote_lines","raw_code_lines","raw_id_lines","tables")}, "summary:", d["by_table"].get("summary_figures"))'
done > "$M/medida-sin-caja-propia.txt" <<EOF
congelada-PLX|$FROZEN_PLX
congelada-GLNG|$FROZEN_GLNG
antes-PLX|$M/antes-PLX.json
despues-PLX|$M/despues-PLX.json
antes-GLNG|$M/antes-GLNG.json
despues-GLNG|$M/despues-GLNG.json
EOF
cat "$M/medida-sin-caja-propia.txt"
```
Esperado, por criterios:
- **Pluxee, el antes** (Plan 7 con el almacén de hoy): `summary_figures` con 6 filas vacías de 8; el contador sobre la ejecución congelada da las cifras de la spec **o se dice cuáles son** (decisión 5).
- **Pluxee, el después sin caja propia**: `raw_code_lines == 0` y `raw_id_lines == 0`; las filas vacías de `summary_figures` ya no son 6.
- **Golar, el después**: `summary_figures` con 4 de 8 vacías como mucho (no se espera ganancia; sí que no empeore) y cero códigos crudos.
Si un código crudo sobrevive, se imprime la línea (`grep -n '^- ' <ejecución>`) y se abre un arreglo en el registro de la Task 2; no se cambia el contador.

- [ ] **Step 6: La caja propia de Pluxee, solo en su copia del «después»**

```bash
. /home/josemi/valor-plan8-medida/vars.sh
val "$W" "$M/datos-despues-PLX" gaps PLX | python3 -c \
  'import json,sys; [print(c["id"], c["pdf_path"], c["pdf_page"], c["pdf_sha256"]) for c in json.load(sys.stdin)["share_counts"]]'
pdftotext -layout "<pdf_path del recuento>" - | grep -n -i "own cash\|restricted cash\|excluding" | head -20
```
`pdf_path` es la ruta absoluta de cuando se registró el recuento (la sesión de pago), no una ruta dentro del almacén: puede no existir ya. En ese caso el PDF se saca de `documents/` de la copia (`$M/datos-despues-PLX/documents/`) por su `pdf_sha256` (`sha256sum` de cada fichero hasta dar con el hash). Abrir ese PDF es leer una carpeta real (la entrega congelada), cosa que solo hace el controlador. El informe anual que cita el recuento es el de Pluxee. Se busca **la frase con la que la empresa separa su caja propia de la de sus clientes** y su cifra; se abre la página y se confirma a ojo (la cifra impresa, la unidad, el ejercicio). Con la frase y la página, la orden:

```bash
val "$W" "$M/datos-despues-PLX" own-cash PLX --fiscal-year 2026 --amount <cifra impresa> --scale millions \
  --pdf "<pdf_path>" --page <página del PDF> --quote "<frase tal como está en la página>" \
  --reason "<la razón en una frase: la empresa declara su caja propia aparte de la de sus clientes>"
```
Debe salir con código 0 y el id 1. Si la orden la rechaza (`own_cash_amount_not_quoted`, `own_cash_quote_not_on_page`…), se lee el mensaje: es lo que ve el analista y se anota en la decisión 0014 si es confuso. Después:

```bash
val "$W" "$M/datos-despues-PLX" report-tables PLX $(args "$FROZEN_PLX") --run "$M/despues-PLX-caja.json" > "$M/despues-PLX-caja.out.json"
PYTHONPATH="$W/src" "$W/.venv/bin/python" "$W/tools/count_note.py" "$M/despues-PLX-caja.json" | tee "$M/medida-PLX-caja.txt"
python3 - "$M/despues-PLX-caja.json" <<'PY'
import json, re, sys
tables = json.load(open(sys.argv[1], encoding="utf-8"))["tables"]
print(tables["summary_figures"])
for name in ("summary_figures", "market"):
    for line in tables[name].splitlines():
        label = line.split("|")[1].strip() if line.startswith("|") else ""
        if re.search(r"(?i)neta|\bVE\b|rentabilidad|ROIC|deuda", label) \
                and "(toda la caja)" not in label and "(solo caja propia)" not in label:
            print("SIN BASE DICHA:", name, "|", label)
PY
```
Esperado (criterio 1): `summary_figures` con **a lo sumo 3 filas vacías de 8** (de 6); cada «—» que queda lleva su nota en castellano (se leen las notas debajo de la tabla impresa); ninguna etiqueta de las que el script lista como `SIN BASE DICHA` es de una cifra calculada con la caja o con un VE (el ROCE, las ventas, el BPA y la cobertura de intereses no llevan base y pueden salir en la lista: se leen una a una); ninguna celda de respaldo lleva la marca C; la deuda y las dos rentabilidades salen **en las dos bases** (filas gemelas). La salida del script se pega en la decisión 0014.

- [ ] **Step 7: `check-delivery` de las dos entregas congeladas con el motor nuevo (solo lectura)**

```bash
. /home/josemi/valor-plan8-medida/vars.sh
for E in PLX GLNG; do
  FOLDER="<carpeta de la entrega congelada de $E>"; STEM="<su stem>"
  val "$W" "$M/datos-despues-$E" check-delivery "$FOLDER/$STEM.md" "$FOLDER/$STEM.json" | python3 -c \
    'import json,sys; d=json.load(sys.stdin); print(d.get("ok"), d.get("notes"))'
done
```
Esperado: `True` en las dos (sus ejecuciones no traen `template_version`, así que son v1). Un `not_deliverable` es un fallo de la Task 12 o 13 y se para. Estas órdenes **no escriben** (`check-delivery` abre ningún almacén: lee la nota y su ejecución; `VALOR_DATA_DIR` apunta a la copia de `$M` por costumbre, no porque la use).

- [ ] **Step 8: Guardar lo medido**

Se deja en `$M/medida.md` (a mano, 20 líneas): las seis líneas de `medida-sin-caja-propia.txt`, la de `medida-PLX-caja.txt`, la tabla `summary_figures` impresa de Pluxee antes y después (con y sin caja propia), la salida de `SIN BASE DICHA`, el resultado del Step 7 y las dudas (las cifras de la spec que no salieron). La Task 20 lo copia a la decisión 0014. **No se hace commit**: lo medido vive en `$M` hasta la Task 20. Se conserva `$M` hasta que la Task 20 termine.

---

### Task 18: [controlador] Copia de seguridad, fusión local, migración del almacén real y reinicio del servidor MCP

**No necesita un «adelante» aparte**: las fusiones locales están preautorizadas y el paso es reversible (copia fechada primero, vuelta atrás escrita en la decisión 6). Condición: Task 17 hecha y una revisión final de la rama por `revisor-codigo` (y por `expert-witness` si Josemi lo pide). Es el despliegue de «Deployment»: el almacén que escribe el motor nuevo no lo abre el antiguo, así que **ningún comando de la rama toca el almacén real antes de este paso**, y se hace una copia fechada antes de nada.

**Decisiones de la tarea.**
1. **La copia y la migración son solo de la carpeta del usuario** (`~/.local/share/valor`). El almacén de la entrega congelada de Pluxee (`/home/josemi/valor-entregas/datos`) **no se copia dentro de `valor-entregas`, ni lo abre el motor nuevo, ni se migra**: cambiaría el esquema con el que se hizo la entrega congelada. La Task 19 trabaja sobre una copia suya (`datos-2`) y migra esa copia. La copia se hace con ningún `valor` en marcha, con `cp -a` (arrastra el `-wal` si lo hubiera) y se verifica con `cmp`.
2. **La fusión es local** (`git merge --ff-only`): la rama ya lleva `main` (Task 17, paso 1), así que no hay commit de fusión nuevo. Sin `push`, sin PR.
3. **La migración la hace el primer comando que escribe** (`valor status` abre el almacén con escritura y aplica `MIGRATIONS[6]`, que solo crea la tabla `own_cash`). La migración no toca una fila: se comprueba tabla a tabla contra la copia.
4. **El servidor MCP** es de solo lectura, no migra y rechaza un almacén de versión anterior («run any valor command from the command line once to migrate it»): por eso se reinicia **después** de migrar. El README dice que no está desplegado; si no hay ningún proceso `valor-mcp`, no hay nada que reiniciar y se anota. **Este plan nunca mata un proceso** (regla fija de Josemi): si hay uno en marcha, el controlador se detiene antes de migrar y se lo cuenta a Josemi; el reinicio espera a que él lo cierre.
5. **La skill** (el plugin) corre el mismo motor y debe moverse con él: se actualiza la instalación del plugin y se reinicia la sesión de Claude Code que la use. El comando de actualización no se ha comprobado en este plan: se mira con `claude plugin --help`.
6. **Vuelta atrás**: si algo falla tras migrar, se restaura la copia fechada (`rm -r` de la carpeta migrada y `cp -a` de la copia; `STAMP` está en `$M/vars.sh`) y se deshace la fusión con `git -C "$MAIN" reset --hard "$(cat "$M/main-antes.txt")"` (el hash se anota antes de fusionar). Una copia restaurada es la V6 de antes, que el motor antiguo abre.

- [ ] **Step 1: Puerta previa**

```bash
. /home/josemi/valor-plan8-medida/vars.sh
cd "$W" && git status --porcelain                     # vacío
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q 2>&1 | tail -4
.venv/bin/ruff check .
git -C "$MAIN" status --porcelain                     # vacío: nada sin confirmar en main
git -C "$MAIN" rev-parse main > "$M/main-antes.txt"   # para la vuelta atrás
pgrep -af 'bin/[v]alor|valor[.]mcpserver' || echo "ningún proceso de valor"  # [v]: the pattern does not match this shell's own line
```
Esperado: todo en verde y limpio. **Si `pgrep` lista un proceso de `valor` (un `valor-mcp` de un cliente, por ejemplo), el controlador se detiene aquí y se lo dice a Josemi**: no se cierra nada.

- [ ] **Step 2: Copia de seguridad fechada y verificada**

```bash
. /home/josemi/valor-plan8-medida/vars.sh
echo "STAMP=$(date +%Y-%m-%d-%H%M)" >> "$M/vars.sh"; . "$M/vars.sh"        # STAMP vive en el fichero: las llamadas siguientes lo ven
cp -a "$HOME/.local/share/valor" "$HOME/.local/share/valor.copia-$STAMP"
cmp "$HOME/.local/share/valor/valor.sqlite" "$HOME/.local/share/valor.copia-$STAMP/valor.sqlite" && echo "copia ok"
val "$MAIN" "$HOME/.local/share/valor" status > "$M/status-antes.json"      # el motor de main; no escribe
```
(En esta línea `$MAIN` hace de `<src del motor>`: `val` añade `/src`.) Esperado: `copia ok`.

- [ ] **Step 3: Fusionar en local**

```bash
. /home/josemi/valor-plan8-medida/vars.sh
git -C "$MAIN" merge --ff-only feat/plan8-note
git -C "$MAIN" log --oneline -3
```
Esperado: avance rápido, sin conflicto. Si `main` se movió entre la Task 17 y ahora, se repite el paso 1 de la Task 17 y se vuelve aquí.

- [ ] **Step 4: Migrar el almacén real y comprobarlo contra la copia**

```bash
. /home/josemi/valor-plan8-medida/vars.sh
VALOR_OFFLINE=1 "$MAIN/.venv/bin/valor" status > "$M/status-despues.json"     # con el valor de main, ya con Plan 8
cmp <(python3 -m json.tool "$M/status-antes.json") <(python3 -m json.tool "$M/status-despues.json") && echo "mismas empresas"
python3 - "$HOME/.local/share/valor" "$HOME/.local/share/valor.copia-$STAMP" <<'PY'
import sqlite3, sys
def tables(path):
    c = sqlite3.connect(f"file:{path}/valor.sqlite?mode=ro", uri=True)
    names = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY 1")]
    return {n: c.execute(f'SELECT count(*) FROM "{n}"').fetchone()[0] for n in names}, c.execute("PRAGMA user_version").fetchone()[0]
live, v_live = tables(sys.argv[1]); old, v_old = tables(sys.argv[2])
print("versión", v_old, "->", v_live)
print("tablas nuevas:", sorted(set(live) - set(old)))
print("filas distintas:", {n: (old[n], live[n]) for n in old if old[n] != live.get(n)})
PY
```
(Si `valor` no está en el `PATH` del `.venv` del árbol principal, se usa `$W/.venv/bin/python -c 'import sys; from valor.cli import main; sys.exit(main())' status`: tras la fusión, `$W` y `$MAIN` ejecutan el mismo `src`, el del árbol principal.) Esperado: «mismas empresas», `versión 6 -> 7`, `tablas nuevas: ['own_cash']` y `filas distintas: {}`. **No hay una segunda comprobación para `valor-entregas/datos`**: no se migra (decisión 1).

- [ ] **Step 5: Reiniciar el servidor MCP y la skill**

```bash
pgrep -af 'bin/[v]alor-mcp|valor[.]mcpserver' || echo "ningún servidor MCP en marcha (el README dice que no está desplegado)"
```
Si hay un proceso, **no se cierra** (decisión 4): se le dice a Josemi que ya se puede reiniciar y el reinicio lo hace él o el cliente que lo lanzó; después se comprueba con una llamada a la herramienta `status` que responde con las mismas empresas. Un servidor que se lanzara **antes** de migrar daría el error de versión: por eso este paso va después del 4. Para la skill: `claude plugin --help` y el subcomando de actualizar; después se reinicia la sesión de Claude Code y se mira que la instalación lleva la sección «Own cash» y el contrato nuevo (la Task 14 mete la sección en `references/esef.md`; no hay un `own-cash.md`): `grep -c "Own cash" <carpeta del plugin>/skills/value-analyst/references/esef.md` da 1 o más, y `grep '^version' <carpeta del plugin>/skills/value-analyst/contract.toml` da `"2026.7"`.

- [ ] **Step 6: Anotar**

En `$M/medida.md`: los hashes (`main` antes y después), el nombre de la copia, el resultado de los pasos 4 y 5. No hay commit en esta tarea.

---

### Task 19: [Josemi] y [controlador] La nota nueva de pago de Pluxee y la prueba de lectura

Criterios 4 y 5 de «Acceptance». **Gasta dinero** (tope 40 USD dentro del límite de 250 USD de la sesión). Josemi ya lo sabe (se lo anunció el 2026-12-05 y no lo paró): no pide un «adelante» nuevo, pero **el controlador le manda antes de lanzarla una línea de aviso** («lanzo ahora la sesión de pago de la nota nueva de Pluxee, tope 40 USD») y espera si él contesta que no.

**Decisiones de la tarea.**
1. **Entrega en una carpeta propia**: la carpeta `evidence/` de una entrega no lleva el stem de la nota, así que dos entregas en una carpeta se pisarían. La nota nueva va a `/home/josemi/valor-entregas/Pluxee-2/`; la ejecución, a `Pluxee-run-2/`; el almacén, a `datos-2/` (copia del almacén de la sesión de antes, que se migra aquí: la Task 18 no lo toca) y las copias de los auditores a `copias-2/`. **Nada de la carpeta `Pluxee/` ni de `datos/` se toca.**
2. **Las barreras de la sesión son las de la anterior** (decisión 0013, «The barriers»), con solo los tres nombres de carpeta cambiados. El controlador las deriva de las de la primera sesión, vuelve a pasar la sonda de la decisión 0013 (puntos 1 a 7 y 22 a 28) **antes de pagar**, y después de la sesión corre `vigilar.py` sobre su registro. Este plan no lee esos ficheros.
3. **El encargo** es el de la primera sesión más tres cosas: que la plantilla es la v2 (trece secciones), que, si el informe anual da la cifra de caja propia con sus palabras, la registre con `valor own-cash` (la skill de la Task 14 explica cómo) y que la entrega va a `Pluxee-2/`. El encargo nuevo lo escribe el controlador a partir del anterior.
4. **Si el tope se alcanza** sin que `check-delivery` diga `ok`, **la nota no se termina y se informa**: no se sube el tope ni se entrega a medias.
5. **La prueba de lectura** (criterio 5) usa **dos modelos nuevos sin contexto**, con **las dos primeras páginas** de cada nota y las **cuatro preguntas fijas** de más abajo. El controlador contrasta las respuestas con el cuerpo de cada nota y las guarda en la decisión 0014. La comparación es entre la nota nueva y la congelada; ninguna de las dos es el análisis de Josemi (que no se pasa).

- [ ] **Step 1: El aviso a Josemi y la preparación (controlador)**

Se manda la línea de aviso de más arriba (tope 40 USD). Entonces:

```bash
. /home/josemi/valor-plan8-medida/vars.sh
V=/home/josemi/valor-entregas
mkdir -p "$V/Pluxee-run-2" "$V/copias-2"
cp -a "$V/datos" "$V/datos-2"                   # la copia: el original (V6, el de la entrega congelada) no se abre con el motor nuevo
VALOR_DATA_DIR="$V/datos-2" "$W/.venv/bin/valor" status > /dev/null      # migra la copia a V7
python3 -c 'import sqlite3,sys; print(sqlite3.connect("file:" + sys.argv[1] + "/valor.sqlite?mode=ro", uri=True).execute("PRAGMA user_version").fetchone()[0])' "$V/datos-2"   # 7
```
Esperado: `7`. Y las barreras y el encargo nuevos (decisiones 2 y 3), y la sonda.

- [ ] **Step 2: La sesión (controlador)**

La orden es la de la decisión 0013, sección «The run» (cópiala de allí, entera), con estos cambios y ninguno más: `cd` y `VALOR_DATA_DIR`/`TMPDIR` a `datos-2` y `copias-2`; las barreras y el encargo nuevos; `--max-budget-usd 40`; la salida en `sesion-2-1.jsonl`. Una reanudación usa `claude -p --resume <session_id> …` con el tope en lo que quede de los 40.

- [ ] **Step 3: Qué debe cumplirse al terminar**

```bash
. /home/josemi/valor-plan8-medida/vars.sh; V=/home/josemi/valor-entregas
cd "$V" && VALOR_DATA_DIR="$V/datos-2" PATH="$W/.venv/bin:$PATH" valor check-delivery "Pluxee-2/<stem>.md" "Pluxee-2/<stem>.json"
VALOR_DATA_DIR="$V/datos-2" PATH="$W/.venv/bin:$PATH" valor check-delivery "Pluxee/<stem-congelado>.md" "Pluxee/<stem-congelado>.json"
```
Esperado: `ok: true` en las dos (la segunda, **después** de la primera: criterio 4: la entrega congelada sigue pasando). Más: el coste final de la sesión (el contador es acumulado en una reanudación), el resultado de `vigilar.py` (cero llamadas a carpetas vedadas), la medida del contador sobre la ejecución nueva (`tools/count_note.py "Pluxee-2/<stem>.json"`: cero códigos crudos y las filas vacías de `summary_figures` a lo sumo 3), y que la leyenda de su PDF es la de v2 (`valor check-pdf` ya lo exige).

- [ ] **Step 4: La prueba de lectura (controlador)**

Las dos primeras páginas de cada PDF, como texto:

```bash
. /home/josemi/valor-plan8-medida/vars.sh; V=/home/josemi/valor-entregas
pdftotext -f 1 -l 2 -layout "$V/Pluxee-2/<stem>.pdf" "$M/paginas-nueva.txt"
pdftotext -f 1 -l 2 -layout "$V/Pluxee/<stem-congelado>.pdf" "$M/paginas-congelada.txt"
```
La lectura **no** se hace con un `Agent` de tipo `general-purpose` (trae las herramientas normales y hereda el `CLAUDE.md` y la memoria del usuario, que nombran el proyecto: el modelo podría abrir el cuerpo de la nota o la bóveda y la medida dejaría de valer). Se hace con **dos llamadas `claude -p` sin herramientas**, cada una desde una carpeta temporal vacía y con **las dos páginas dentro del encargo**. Antes se mira `claude --help` para confirmar el nombre de la opción que quita todas las herramientas (se espera `--tools ""`) `--bare` **no** se usa: no lee la sesión OAuth ni el llavero, y con la suscripción la autenticación falla. Desde una carpeta vacía no se carga la memoria de ningún proyecto, y el `CLAUDE.md` global solo lleva preferencias de idioma y de modelos, sin el nombre del proyecto: se acepta así y se anota en la decisión 0014. El encargo va a `$M/encargo-lectura.txt` con este texto exacto:

> Tienes delante las dos primeras páginas de una nota de análisis de una empresa cotizada, y nada más. No abras ficheros ni busques en internet. Responde solo con lo que está en esas páginas y, si una respuesta no está, di «no consta». Las cuatro preguntas: (1) ¿A qué se dedica la empresa? (2) ¿Tiene caja neta o deuda neta, y sobre qué base de caja (toda la caja o solo la propia)? (3) ¿Qué cifras clave no están disponibles y por qué? (4) ¿Cuál es la tesis contraria más fuerte y qué la resolvería?

```bash
. /home/josemi/valor-plan8-medida/vars.sh
claude --help | grep -i -E "tools|bare|setting"          # confirma las opciones antes de usarlas
EMPTY=$(mktemp -d)
for who in nueva congelada; do
  ( cd "$EMPTY" && claude -p --model sonnet --tools "" "$(cat "$M/encargo-lectura.txt"; printf '\n\n'; cat "$M/paginas-$who.txt")" ) > "$M/lectura-$who.txt"
done
```
El controlador anota en la decisión 0014 **cómo se garantizó** que el modelo solo tuvo esas dos páginas (carpeta vacía, sin herramientas, texto dentro del encargo, la opción que quitó el `CLAUDE.md` si la había). El controlador compara cada respuesta con el cuerpo de la nota correspondiente (la pregunta 2 contra la tabla de deuda neta de las secciones de detalle y el anexo; la 3 contra los «—» y sus notas; la 4 contra «Dos lecturas» o, en la congelada, contra la sección del interrogatorio) y escribe en la decisión 0014 una tabla de cuatro filas por nota: la pregunta, lo que contestó, si es verdad según el cuerpo y si el modelo dio con ello solo con las dos páginas. Un fallo de lectura (el modelo no sabe si hay caja o deuda neta, o contesta con la base equivocada) se anota como hallazgo: **no se arregla en esta tarea**.

- [ ] **Step 5: Anotar**

Coste, hashes sha256 de la nota y del PDF nuevos, la carpeta de entrega, los resultados anteriores y la tabla de lectura, en `$M/medida.md`. No hay commit en esta tarea: la Task 20 los recoge.

---

### Task 20: [controlador] La decisión 0014, `docs/PENDIENTES.md` y el README

Cierra el plan con lo medido. Es documentación en el árbol principal (`main`, ya con la rama dentro tras la Task 18): sin `push`.

**Decisiones de la tarea.**
1. **La decisión 0014 es de «lo medido»**, con el formato de las anteriores (`# 0014 — …`, `Date:` y una línea de qué contiene; luego una sección por pregunta con la evidencia, el comando que la produjo y la fecha). No lleva copiada la nota de nadie: cifras, recuentos y las frases de las preguntas, no el texto de las notas.
2. **Las dudas de la medida se dicen**: las cifras de la spec (109, 83, 21, 156) que el contador no reproduce, y cualquier criterio incumplido, con su cifra. Un criterio incumplido no se maquilla ni se reescribe la regla del contador.
3. **`docs/PENDIENTES.md`**: la sección 5 (Plan 8) pasa a «primer tramo hecho (fecha)» con sus tres puntos hechos (1, 2 y 3, más la parte de «Dos lecturas» del 6), y quedan **como segundo tramo** los puntos 4 a 9; se añaden los dos aplazamientos que la spec nombra («no excluye un año carve-out de una media» y «no da base de caja propia al ROIC»), las dudas de Josemi abiertas (la base de caja propia como cifra titular; la línea de Lynch, Graham y foso en el Resumen; los múltiplos sobre previsiones) y los límites nuevos que dejaron las tareas (los de «Lo que este plan deja fuera»). Se anotan además **dos aplazamientos de la revisión del plan**: (a) `metrics_returns` («ROIC», «ROIC con arrendamientos») y «ROCE» no llevan sufijo de base, porque la spec solo nombra `summary_figures`, `metrics_solidity`, `market` y `latest`, mientras que «ROIC medio (toda la caja)» sí lo lleva: un lector puede preguntarse con qué caja se calculó el ROIC anual; (b) el mismo fallo de escritura a medias que la Task 7 arregla en `add_own_cash` (los documentos se escriben antes de comprobar que el recuento no está ya vigente) existe, anterior al Plan 8, en `sharecount.add`.
4. **README**: la línea «Plan 7 is done… Next is plan 8, the improvements of the note» pasa a decir que el primer tramo del Plan 8 está hecho y qué contiene; se añade el comando `valor own-cash` donde el README lista las órdenes de escritura y el aviso de que un almacén V7 no lo abre un motor anterior; se cambian los «Known limits of plan 7» que el plan arregla (la «caja neta» de una empresa con fondos de clientes y el «—» sin respaldo) y se deja el resto.

**Files**
- Create: `docs/decisions/0014-readable-note.md`
- Modify: `docs/PENDIENTES.md`, `README.md`

- [ ] **Step 1: La decisión 0014**

Se escribe a partir de `$M/medida.md`, con estas secciones (una frase de cabecera con las fechas, como la 0013):
1. «The counting rule» (la de `tools/count_note.py`, la de la Task 15, copiada tal cual).
2. «Before and after» (una tabla: Pluxee y Golar, antes / después / después con caja propia, las seis cifras del contador y las filas vacías de `summary_figures`; más la fila de la nota congelada con la spec al lado, y **la diferencia dicha** donde los números del contador no son los 109, 83, 21 y 156 contados a mano: la vara es la del contador).
3. «The criteria» (cada uno de los cinco de «Acceptance»: cumplido o no, con la cifra o el hallazgo).
4. «Deployment» (la copia fechada de la carpeta del usuario, la migración y su comprobación tabla a tabla, el motor antiguo que se niega, el servidor MCP y la skill; y que el almacén de la entrega congelada no se migró).
5. «The paid note» (coste, carpeta, `check-delivery` de las dos entregas).
6. «The reading test» (las cuatro preguntas, la tabla de respuestas y **el método**: `claude -p` sin herramientas, carpeta temporal vacía, las dos páginas dentro del encargo, la opción de `claude --help` que se usó).
7. «Doubts» (las del paso 2 de las decisiones).
8. «What it changes in later plans» (el segundo tramo, apuntando a `docs/PENDIENTES.md`).

- [ ] **Step 2: `docs/PENDIENTES.md` y `README.md`**

Se editan como dice la decisión 3 y la 4 (con `Edit`: cada texto antiguo aparece una vez).

- [ ] **Step 3: Comprobar y commit**

```bash
. /home/josemi/valor-plan8-medida/vars.sh
cd "$MAIN" && git status --short               # solo los tres ficheros
.venv/bin/ruff check .                          # nada que ver con Python, pero la puerta es la de siempre
git add docs/decisions/0014-readable-note.md docs/PENDIENTES.md README.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "docs(decision): 0014, the readable note; the pending list after the first tranche of Plan 8" -m "$TRAILERS" -m "$TRAILERS"
```
Después, el controlador limpia lo que creó fuera del repositorio: `git -C "$MAIN" worktree list` (el del Plan 8 se retira solo cuando Josemi lo diga), `$M` (la carpeta de medida) se conserva hasta que Josemi lo diga, y las copias fechadas de la Task 18 **no se borran sin su orden**.

---

## Lo que este plan deja fuera, y quién lo recoge

- **Segundo tramo** (`docs/PENDIENTES.md`, sección 5, puntos 4 a 9): «explicado fácil», tabla de medidas de la empresa, auditores en castellano, perfil del negocio, pares con precio; la Task 20 los deja anotados.
- **Los múltiplos sobre previsiones de la empresa** (rozan «sin precio objetivo»): decisión de Josemi.
- **Base de caja propia para el ROIC**, **excluir un año carve-out de una media**, **la incoherencia del sufijo de base entre «ROIC»/«ROCE» y «ROIC medio (toda la caja)»** y **el mismo fallo de escritura a medias en `sharecount.add`**: nombrados en `docs/PENDIENTES.md` por la Task 20.
- **La corrección de las dos entregas congeladas**: no se hace; una nota nueva es una entrega nueva (la de Pluxee es la Task 19; la de Golar, cuando Josemi la pida).
- **Las tres empresas ESEF de `tests/golden/esef/` (Diageo, Inditex, Unilever)** quedan fuera de la prueba de códigos crudos de la Task 16 (la orden `valor fetch` necesita un ISIN que ningún fichero del repo trae): quien añada ese ISIN a las pruebas amplía `test_no_raw_codes.py`.
- **El servidor MCP en producción** y la fase 2 (Hermes): fuera.

## Autorrevisión

**Cobertura de la spec.**

| Spec | Tarea(s) |
|---|---|
| Parte A (cascada, medidas nuevas, textos fijos de respaldo, dónde salen) | 1, 5, 6 |
| Parte B (`own-cash`: esquema V7, orden, segunda base, etiquetas, filas gemelas, juicio, interrogatorio, copia de auditoría) | 7, 8, 9, 10, 11 |
| C1 (registro de motivos, sin códigos crudos, cierre) | 2, 3 |
| C2 (una nota al pie por causa) | 3 |
| C3 (filas de historia corta fuera) | 4 |
| C4 (el resumen corto, la línea del precio) | 6 |
| C5 (la leyenda de las marcas usadas) | 13 |
| Parte D (versión de plantilla, anexo técnico, skill, plantilla, contrato) | 12, 14 |
| «Changes to the parent spec» | 5, 6, 12, 13, 14 |
| «Errors» | 7, 8, 12 |
| «Testing» (unitarias, registro, `own-cash`, datos congelados, códigos crudos, versiones, mutaciones) | cada tarea; 15 y 16 |
| «Deployment» (copia fechada, fusión, migración, servidor MCP) | 18 |
| «Acceptance» 1 a 3 (medida antes y después) | 15, 17 |
| «Acceptance» 4 y 5 (nota nueva y prueba de lectura) | 19 |
| Decisión 0014 y `docs/PENDIENTES.md` | 20 |

**Nombres coherentes.** `template_version` y `template_version_unknown` (Task 12) los usan las 13 y 14 y las 17 y 19 (v1 de las entregas congeladas); `summary_figures` es la tabla de las cifras clave en todas las tareas y en el contador (`by_table["summary_figures"]`); `WHOLE_CASH` y `OWN_CASH_ONLY` son los sufijos de la 10 que el script de la Task 17 busca como «(toda la caja)» y «(solo caja propia)»; la tabla `own_cash` es la de la Task 7 y la que lee el script de la Task 18; `tools/count_note.py` y sus seis claves son las de la Task 15; `$W`, `$MAIN`, `$M`, `val` y `args` (más `STAMP`, `FROZEN_PLX` y `FROZEN_GLNG`) se escriben en `$M/vars.sh` (Task 17, pasos 2 y 4; la Task 18 añade `STAMP`) y cada llamada de las Tasks 17 a 19 empieza con `. /home/josemi/valor-plan8-medida/vars.sh`: el `Bash` del controlador no conserva nada entre llamadas. `$V` se define al principio de cada bloque de la Task 19.

**Marcadores de relleno.** En las Tasks 1 a 16 no hay ninguno: el código es completo. Las Tasks 17 a 20 llevan `<…>` en las rutas que solo el controlador puede conocer (la carpeta de cada empresa, el stem de cada entrega congelada, la página y la frase del informe anual de Pluxee): son datos que el plan **no puede leer** (están en las carpetas vedadas) y cada uno dice cómo averiguarlo en el paso anterior.

**Comprobaciones mecánicas (2026-12-06).** 20 encabezados `### Task`; 426 vallas de código, número par (ninguna sin cerrar); 89 líneas de los bloques `python` de las Tasks 1 a 16 pasan de 110 columnas: las manda `ruff` (Global Constraints), el implementador las parte al escribirlas y no cambia ni el sentido ni la prueba.

**Lo que no se ha podido comprobar.** (1) Que `main` entra en la rama sin conflictos que cambien una decisión de las tareas 11 y 14 (se ha leído su diff, no se ha probado el merge); (2) que la orden de actualizar el plugin existe con ese nombre; (3) que el script de «SIN BASE DICHA» detecta justo las etiquetas que importan (es una lista para leer, no una puerta); (4) que las cifras de la spec para la nota congelada se reproducen con la regla del contador; (5) que Golar vive en la carpeta del usuario y Pluxee en la de la sesión de pago; (6) el tiempo de la suite entera con los ficheros nuevos.
