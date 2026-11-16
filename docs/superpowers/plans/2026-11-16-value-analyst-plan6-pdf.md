# value-analyst — Plan 6: importación de PDF

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que el motor lea cuentas de un informe anual, un folleto o un informe intermedio en PDF con las comprobaciones de la spec (consolidado, búsqueda en la capa de texto, identidades, columna comparativa, solapamiento con ESEF, continuidad de escala y moneda), las guarde con su estado (`pdf_checked`, `pdf_checked_partial`, `pdf_single`) o las deje en cuarentena, y las ponga en el análisis donde la spec lo permite: los años anteriores a ESEF, las empresas suizas sin 20-F, los años escindidos (`carve_out`), los informes intermedios de la UE y las líneas `note_only` de los años ESEF.

**Architecture:** Un subpaquete nuevo, `valor.pdf` (`printed.py` el número tal como se imprime, `candidates.py` el fichero de candidatos, `text.py` la capa de texto, `labels.py` la tabla de etiquetas, `checks.py` las comprobaciones 0b, 0, 2 y 4, `identities.py` la 1, `assemble.py` la 3 y los estados, `merge.py` la unión con la fuente primaria). Las candidatas se **guardan** y las cifras se **recalculan** de ellas en cada importación: las comprobaciones 2 y 3 cruzan informes, y un estado calculado de forma incremental se quedaría viejo. La skill lee solo PNG de las páginas (decisión 0003); el motor busca en la capa de texto, que es su lectura independiente. Tres órdenes nuevas (`pdf-import`, `pdf-locate`, `pdf-rasterise`) y `pdf-recheck`; `gaps` y la Ficha enseñan la cuarentena y los años por fuente.

**Tech Stack:** el de los Planes 1 a 5 (Python >= 3.11, SQLite, PyMuPDF, `pytest`, `ruff`; `reportlab` y `pillow` ya están en `dev` y fabrican los PDF de prueba). Ninguna dependencia nueva; **`poppler-utils` deja de ser prerrequisito** (decisión 3 abajo).

**Spec:** `docs/superpowers/specs/2026-10-21-value-analyst-design.md`: «PDF import and the checks» (comprobaciones 0b, 0, 1, 2, 3, 4, estados, años cortos y `carve_out`), «Provenance, status and flags», «Store» (cuarentena), «Normaliser» (la tabla de etiquetas de filas), «Latest period» (informes intermedios en PDF), «Accounting-basis events» (actividades interrumpidas), «Marks», «Interfaces» (`pdf-import`), «Testing» (los fallos sembrados de PDF) y «Open points» (dónde está el archivo de PDF de cada empresa de prueba; si la lectura de Claude comparte la capa de texto). **Base:** `main` en `18c8e34` (Planes 1 a 5 y la Task 18 del Plan 4 fusionados): **5663 pruebas** recogidas (`.venv/bin/python -m pytest -q -p no:cacheprovider --collect-only`).

**Lo que este plan no hace.** No hace el servidor MCP ni la prueba final de Pluxee (Plan 7; el servidor no expone `pdf-import`: «Hermes never imports PDFs»). **No lee ni busca ningún análisis de Pluxee escrito por Josemi, ni nadie que ejecute este plan puede hacerlo**; el caso `carve_out` usa solo el folleto público y los informes anuales públicos de Pluxee, y su prueba de punta a punta es del Plan 7. No hace OCR: una página sin capa de texto no pasa la comprobación 0 (la spec lo dice). No cambia la base de los márgenes (Diageo: ver «Para Josemi»). «Lo que este plan deja fuera, y quién lo recoge» está al final.

**Pasos que necesitan red o la máquina de Josemi.** Solo la Task 1 y el paso final de la Task 15 (**[red]**): descargar los PDF públicos, congelar sus extractos y comprobar a mano sus cifras. Las Tasks 2 a 14 no usan ningún PDF real: corren con los PDF que fabrica `tests/pdf_support.py` y se pueden hacer antes de que la Task 1 termine.

## Prerrequisitos (los pone una persona, no el plan)

1. Planes 1 a 5 fusionados (`main` en `18c8e34`) y el paquete instalado: `.venv/bin/pip install -q -e ".[dev]"`. Ninguna tarea cambia `pyproject.toml`: los ficheros de datos nuevos (`data/labels_pdf.toml`, `data/pdf_checks.toml`, `data/pdf_markers.toml`) los cubre `data/*.toml` de `package-data`, y `valor.pdf` lo encuentra `packages.find`.
2. **Solo Task 1 y paso final de la Task 15, con red** (la máquina de Josemi o la del controlador): acceso a las páginas de relaciones con inversores de Inditex, Diageo, Unilever, Nestlé y Pluxee; leer ese día los términos de uso de cada web y copiarlos en `--terms`. Unilever rechaza las descargas automáticas con un 403 (decisión 0010): ese PDF lo baja Josemi a mano con su navegador y lo deja en la carpeta que dice la Task 1; **no se esquiva el 403**.
3. **Ninguna tarea de la 2 a la 14 abre `~/.config/valor/config.toml` ni usa la red.** Las pruebas siguen bajo el bloqueo de `tests/conftest.py`.

## Global Constraints

Todas las tareas las cumplen implícitamente; las de los Planes 1 a 5 siguen vigentes (procedencia en cada cifra, `Decimal` siempre, **nada rellena un hueco con una estimación** y nada se deriva de otras líneas salvo una identidad contable registrada, modo `offline`, pruebas sin red, JSON por stdout con códigos de salida 0, 1, 2 y 3, una `override` visible y sin aprobación previa, el contacto de la SEC no sale en ningún mensaje, el informe no da precio objetivo ni veredicto, commits con la dirección noreply de GitHub y los trailers del encargo, nunca `git push` ni abrir PR). Los `git commit` de las tareas llevan `-m "$TRAILERS"`: cada sesión define antes `TRAILERS` con las dos líneas de su encargo. Este plan añade, con las palabras de la spec:

- **«I don't know» antes que una cifra inventada, también en PDF.** Una cifra que no pasa una comprobación va a la cuarentena y su año sale `unverified` con `pdf_check_failed:<cuál>`; ninguna ruta de código la usa en una métrica. Una etiqueta que la tabla no conoce da `unverified:label_not_mapped`.
- **Solo las cuentas consolidadas** (comprobación 0b): marcador de consolidado por idioma en el encabezado, y ninguno de matriz sola; si no, `pdf_check_failed:not_consolidated`.
- **La búsqueda en la capa de texto es de la fila y de la columna citadas** (comprobación 0): un valor que está en la página pero en otra fila u otra columna es `pdf_check_failed:text_lookup`; una página sin capa de texto no puede pasarla.
- **Identidades con tolerancia de una unidad del último dígito impreso por línea sumada** (comprobación 1); un subtotal que solo cuadra porque una línea se derivó no cuenta; **una línea sin identidad ni comprobación cruzada no puede ser `pdf_checked`**.
- **Año N en el informe N y como comparativo en el N+1** (comprobación 2): una discrepancia es una reexpresión **solo si** la candidata cita la página del informe N+1 que la declara y el estado reexpresado entero cuadra; si no, `pdf_check_failed:comparative`.
- **Estados** (`Status`): `pdf_checked` pasa 0b, 0, 1, 2, 3 y 4; `pdf_checked_partial` (empresa suiza) pasa 0b, 0, 1, 2 y 4; `pdf_single` (sin informe N+1 todavía) pasa 0b, 0, 1 y 4 y sube cuando llega el N+1 y la 2 pasa. El PDF nunca importa cifras desde una conversación de Hermes.
- **Años cortos**: el informe dice cuántos años hay y no rellena; un año anterior a la cotización solo viene del folleto, con `carve_out`, con su marca, y su comprobación 2 es el comparativo del primer informe independiente.
- **Intermedios**: `interim`, nunca en la serie de 10 años ni en sus medias, nunca anualizados; su comprobación 2 es el informe del mismo periodo del año anterior (`pdf_single` hasta que existe).
- **Etiqueta → línea por tabla, no por Claude**: tabla de filas (empresa, etiqueta impresa, idioma, línea, periodos) sembrada de las empresas de prueba y ampliada por la misma vía que las overrides (las aplica la skill, con J, y cada una es una pregunta obligatoria del interrogatorio).
- **La skill lee solo PNG** (decisión 0003) y los comandos que ejecuta pasan `Bash(valor:*)` en una sesión sin cabeza (decisión 0009): sin heredoc, sin `VAR=` delante, cada orden de menos de 4.000 caracteres; el fichero de candidatas lo escribe con la herramienta de escritura, no con `echo`.
- **Las comprobaciones de los Planes 3 a 5 no se debilitan** (`check-note`, `check-pdf`, `check-delivery`, el interrogatorio, `official_inconsistent`, `note_only`, la precedencia entre fuentes). Una cifra XBRL nunca se sustituye por una de PDF, con una sola excepción: el hueco `note_only` (decisión 2).
- **Pluxee**: solo documentos públicos (folleto, informes anuales); nada de sus análisis de Josemi.

## Decisiones fuera de la spec (o que la precisan)

Cada tarea detalla las suyas; estas son las que cambian algo que el lector podría dar por hecho.

1. **Las candidatas se guardan; las cifras se recalculan** (Tasks 2 y 9). `pdf_candidate` es la entrada (un informe sustituye por entero las suyas al reimportarse), `fact` con fuente `pdf` y `pdf_quarantine` son derivados que `assemble` sustituye en cada `pdf-import`, `pdf-recheck` y `fetch` ESEF. Sin esto, un `fetch` ESEF nuevo (que cambia el comparativo de la comprobación 3) o la llegada del informe N+1 dejarían estados viejos.
2. **El PDF es una fuente más de la misma empresa**, no una empresa enlazada (contra la decisión 4 del Plan 5, que ligó dos empresas porque cada fuente tiene su `fetch` y sus overrides; el PDF no tiene `fetch`, y sus overrides son de etiqueta). Una empresa ESEF o de la SEC con años en PDF guarda las cifras con `source = pdf` bajo su mismo `company_id`; una empresa solo en PDF (suiza sin 20-F) es `pdf:<ISIN>` con `detail.source = "pdf"`. **El PDF solo aporta**: (a) los años que la fuente primaria no informa, de un año entero y nunca línea a línea, en la misma moneda (en otra se dejan fuera y se dice, nunca se convierte); (b) **el hueco `note_only`** de un año que la fuente primaria sí informa, siempre que la cifra pase sus comprobaciones. (b) es la **ruling de Josemi por omisión** («las líneas `note_only` entran en el Plan 6; Josemi puede decir que no»): una constante, `NOTE_ONLY_FROM_PDF = True` en `valor/pdf/merge.py`, con su prueba; ponerla a `False` la apaga entera.
3. **La comprobación 0 lee la capa de texto con PyMuPDF** (palabras con coordenadas), no con `pdftotext -layout`: la columna se localiza por la posición x del encabezado, que `-layout` solo da en caracteres; el motor ya depende de PyMuPDF. La independencia que importa (la lectura del motor no es la de Claude, que ve el PNG) no cambia. La Task 4 lo escribe en la decisión 0011.
4. **El número se imprime en un formato que declara el informe** (`decimal`, `thousands`, `negative`), nunca se adivina (`1.234` es 1234 en español y 1,234 en inglés). **Una raya o un guion en una fila no es una cifra** (`printed_dash`): jamás un cero (la lección del capex cero de la decisión 0009).
5. **Una tabla de la página es una identidad más** (Task 7): la skill agrupa las filas de una sección con su subtotal (`table`, `role = part | total`, `in_total = +1 | -1`) y el motor suma. Es la forma de dar identidad al EBIT, al subtotal del activo corriente o al total de una nota (D&A, PP&E bruto); las identidades del plan de cuentas (`integrity.identities`) corren además sobre las líneas leídas. Nunca se deriva una fila «otros» para que cuadre: una candidata `derived: true` se rechaza.
6. **Tolerancias de las comprobaciones cruzadas, elegidas aquí** (la spec dice «dentro de una tolerancia fijada»): BPA ≈ beneficio atribuible / acciones medias, 1 %; dividendos pagados ≈ DPS × acciones, 5 % (el recuento de acciones es de otra fecha). Viven en `data/pdf_checks.toml` con su razón; Josemi puede cambiarlas.
7. **Disposición de las comprobaciones 2 y 3** (la spec deja la mecánica al plan): (2) cada lectura de un año se empareja con la del mismo año en el informe siguiente, por línea; una línea que el informe N+1 no repite no tiene comprobación 2 y queda `pdf_single` con el motivo en el detalle. (3) compara, línea a línea, el último año anterior a ESEF leído en PDF con el comparativo que el primer informe ESEF etiqueta para ese año; un fallo deja `unverified` los años en PDF que **imprimen esa línea con la misma etiqueta normalizada en la misma sección** (el «diseño» de la spec); si el diseño no se puede distinguir (la etiqueta no está), todos. Una pasada avala directamente un solo año, y la Ficha lo dice.
8. **Una empresa de la UE sin ningún informe ESEF guardado no tiene comprobación 3 que pasar**: sus años quedan `pdf_checked_partial`, con `detail.esef_overlap = "no_esef_report"`. La spec lo dice de las suizas; extenderlo es lo conservador.
9. **Intermedios**: un informe `kind = interim` trae su columna actual (trimestre o acumulado) y su comparativa (el mismo periodo del año anterior); sus cifras se guardan con `flags = (interim,)` y `detail = {months, filed, form: "pdf-interim", fiscal_year}`, que es lo que `latest` lee de un 10-Q. Solo 3, 6, 9 o 12 meses.
10. **Marcas** (Task 10): `P` (`pdf_checked`), `P½` (`pdf_checked_partial`), `P¹` (`pdf_single`) tras `Q`, y `C` (`carve_out`) tras `M`; la spec nombra las tres primeras y pide «su propia nota de marca» para el `carve_out`, la letra es de este plan.
11. **Actividades interrumpidas: un aviso, no un suceso de base** (Task 11). Los sucesos de base (`basis_events`) son cambios permanentes con un primer año; unas actividades interrumpidas afectan a un año. El motor avisa de cada año con `discontinued_ops` distinto de cero y sin valor perdido: «ingresos, EBIT y capex son de actividades continuadas; el beneficio neto y la caja pueden incluir las interrumpidas».
12. **Las empresas de prueba** (Task 1): Inditex (años anteriores a ESEF y `note_only`), Diageo (`note_only` y la pregunta de las ventas netas), Unilever (`note_only` y actividades interrumpidas; el PDF lo baja Josemi), Nestlé (suiza, `pdf_checked_partial`) y, solo para el mecanismo `carve_out`, las páginas de cuentas combinadas del folleto público de Pluxee y su primer informe anual. Cada PDF se **recorta** a las páginas que se prueban (más la tabla de contenidos y dos páginas con el número impreso) y se guarda con su `sha256` original; un informe entero no entra en el repositorio.

## Para Josemi (abierto; este plan no lo decide)

- **Diageo, márgenes sobre ventas brutas o netas.** Hoy los márgenes salen sobre las ventas con impuestos especiales (EBIT ~15,5 %) y las ventas netas solo son una extensión (EBIT ~21 %). Este plan **no cambia la base de ningún margen**. Si dices «sobre netas», es una override semántica de `revenue` (concepto `deo:NetSales`) que ya cabe en el motor, o una línea nueva del plan de cuentas; es otra decisión.
- **Las líneas `note_only` desde PDF** entran por omisión (decisión 2). Di «no» y se pone `NOTE_ONLY_FROM_PDF = False`.
- **Las tolerancias** del BPA y los dividendos (decisión 6) y **la letra `C`** (decisión 10).
- **Una empresa de la UE sin ESEF guardado** queda `pdf_checked_partial` (decisión 8).

## Review Focus

Siete entradas que la spec implica, que ninguna tarea de «camino feliz» ejercita y que es más probable que le estallen a Josemi; cada una tiene su prueba en la tarea que posee el código.

1. **Una raya no es un cero.** Una fila de capex con «—» leída como 0 daría un FCF falso, el fallo de la decisión 0009 (Task 3: `test_a_dash_is_no_figure_never_a_zero`; Task 7: `test_a_zero_tied_to_no_identity_cannot_be_pdf_checked`).
2. **Las cuentas de la matriz en el mismo informe.** Una candidata de una nota profunda hereda el encabezado de su estado; si ese estado es de la matriz, `not_consolidated` (Task 6: `test_a_page_of_the_parent_statements_is_not_consolidated`, `test_a_deep_notes_page_inherits_the_heading_of_its_statement`).
3. **Página impresa frente a página del PDF.** El índice dice 87 y la página 87 del fichero es otra (Task 4: `test_a_printed_page_is_found_after_the_front_matter_offset`; Task 12: `test_pdf_import_refuses_a_candidate_whose_printed_page_is_not_on_its_pdf_page`).
4. **Un escaneo no pasa por la lectura de Claude.** Sin capa de texto, `pdf_check_failed:text_lookup` con `no_text_layer`; nunca `pdf_checked` (Task 6: `test_a_scanned_page_cannot_pass_the_text_lookup`; Task 14, el escaneo de punta a punta).
5. **Un `fetch` ESEF nuevo o el informe N+1 cambian estados.** Los estados se recalculan, no se arrastran (Task 9: `test_a_report_n_plus_1_upgrades_pdf_single_to_pdf_checked`; Task 12: `test_a_fetch_of_the_esef_company_rechecks_its_pdf_years`).
6. **El hueco `note_only` se rellena solo donde la fuente primaria no tiene cifra.** Una cifra ESEF oficial nunca se sustituye por una de PDF (Task 10: `test_a_pdf_figure_never_replaces_an_official_esef_one`).
7. **Un año que mezcla continuadas e interrumpidas avisa**, también en una empresa de la SEC (Task 11: `test_a_year_with_discontinued_operations_warns_and_a_year_without_does_not`).

## Estado tras el Plan 5

Lo que los planes anteriores dejaron a este, con su tarea:

- **Spec y decisión 0003**: las comprobaciones 0 a 4 y los estados (Tasks 6 a 9); el `rasterise` y los seis PDF trampa (`spikes/make_trap_pdfs.py`, ya con prueba) entran como orden `pdf-rasterise` y como fallos sembrados (Tasks 4 y 14).
- **Plan 1**: `Source.PDF`, los tres `Status.PDF_*`, `Flag.CARVE_OUT` y `Flag.INTERIM` ya existen en `model.py`, `calc.STRENGTH` ya los ordena; `overrides.key_kind = "label"` existe y hoy es `inactive` (`override_effects`): la Task 5 lo activa. `Store.facts(interim=True)` y la forma de los hechos intermedios que lee `latest` (`detail.months`, `detail.filed`, `detail.form`) son el molde de la decisión 9.
- **Plan 3**: `marks.py` dice «PDF marks come later»: Task 10. `LEGEND` y `LEGEND_ES` deben tener las mismas claves en el mismo orden (`tests/test_labels.py`).
- **Decisión 0010**: la comprobación 3 contra el comparativo del primer informe ESEF, los años anteriores a ESEF de una empresa sin 20-F y las líneas `note_only` (Tasks 9 y 10); las actividades interrumpidas de Unilever (Task 11); la pregunta de Diageo (arriba).
- **Decisión 0009**: las reglas de permisos de una sesión sin cabeza vinculan a la skill nueva (Task 13).
- **Plan 5, «Lo que este plan deja fuera»**: Plan 6 recoge «una empresa suiza sin 20-F» y «la comprobación 3 contra los años en PDF» (Task 9).

## File Structure

| Fichero | Responsabilidad | Tarea |
|---|---|---|
| `tools/fetch_pdfs.py`, `tests/golden/pdf/SOURCES.toml`, `tests/golden/pdf/<NAME>/*.pdf` | **[red]** localizar, recortar y congelar los PDF públicos | 1 |
| `store.py` (`SCHEMA_V5`, `PdfReport`, métodos `pdf_*`), `tests/test_store_pdf.py` | candidatas, informes y cuarentena | 2 |
| `pdf/__init__.py`, `pdf/printed.py`, `pdf/candidates.py`, `tests/test_pdf_printed.py`, `tests/test_pdf_candidates.py` | el número impreso y el fichero de candidatas | 3 |
| `pdf/text.py`, `tests/pdf_support.py`, `tests/test_pdf_text.py` | la capa de texto, la página impresa, el PNG | 4 |
| `data/labels_pdf.toml`, `pdf/labels.py`, `overrides.py` (`override_effects`), `tests/test_pdf_labels.py`, `tests/test_overrides.py` | la tabla de etiquetas y las overrides de etiqueta | 5 |
| `data/pdf_markers.toml`, `pdf/checks.py` (0b, 0), `tests/test_pdf_check0.py` | consolidado y búsqueda en el texto | 6 |
| `data/pdf_checks.toml`, `pdf/identities.py`, `tests/test_pdf_identities.py` | comprobación 1 | 7 |
| `pdf/checks.py` (2 y 4), `tests/test_pdf_check24.py` | comparativo, escala y moneda | 8 |
| `pdf/assemble.py`, `tests/test_pdf_assemble.py` | comprobación 3, estados, `carve_out`, intermedios, cuarentena | 9 |
| `pdf/merge.py`, `marks.py`, `integrity.py` (`_usable`), `cli.py` (`_facts`), `report.py` (`identity_tables`, `SOURCE_NAME`), `tests/test_pdf_merge.py`, `tests/test_marks.py`, `tests/test_labels.py` | el PDF dentro del análisis | 10 |
| `discontinued.py`, `analysis.py`, `report.py`, `tests/test_discontinued.py` | aviso de actividades interrumpidas | 11 |
| `cli.py` (`pdf-import`, `pdf-locate`, `pdf-rasterise`, `pdf-recheck`, `gaps`, `fetch`), `tests/test_pdf_cli.py` | la línea de órdenes | 12 |
| `SKILL.md`, `contract.toml`, `references/pdf.md`, `tests/test_skill_contract.py`, `tests/test_skill_pdf.py` | la skill | 13 |
| `tests/test_pdf_seeded.py` | los fallos sembrados de la spec, de punta a punta | 14 |
| `tests/test_pdf_import_golden.py` (nuevo; `tests/test_pdf_golden.py` ya existe y es del informe de salida), `docs/decisions/0011-pdf-import.md`, `README.md`, `docs/PENDIENTES.md` | pruebas doradas, documentación | 15 |
| `tools/mutations.toml` | filas `p6-1` a `p6-15`, solo se añade | todas |

**Orden y paralelismo** (comprobado contra los ficheros que toca cada tarea). `tools/mutations.toml` lo tocan todas (se une a mano, solo se añade). `cli.py`: 10 y 12; `report.py`: 10 y 11; `marks.py`: solo 10. Cadenas: **2 → 9**; **3 → 4 → 6**; **3 → 7**; **3 → 8**; **5 → 6**; **6, 7, 8 y 2 → 9 → 10 → 12 → 13 → 14**; 11 solo necesita `analysis.py` (puede ir en cualquier momento); **1 → 15** y **14 → 15**. La Task 1 va primera por pedido pero nada de 2 a 14 la espera.

---

### Task 1: [red] Localizar y congelar los PDF públicos

La spec deja abierto «dónde está el archivo de PDF de cada empresa de prueba y hasta dónde llega, y si esos PDF tienen capa de texto» y la hoja de ruta lo pone como prerrequisito del Plan 6. Como en el Plan 5 (Task 21), **la corre una persona con red**. Esta tarea no escribe motor: escribe una herramienta que descarga, recorta y mide, y el resultado se confirma en el repositorio.

**Qué se congela** (decisión 12): por empresa, solo los informes que las pruebas necesitan, recortados a las páginas de estados y notas que se leen más la tabla de contenidos y dos páginas con el número impreso al pie (para probar el desfase):

| Empresa | Informes | Para qué |
|---|---|---|
| Inditex | informes anuales de los ejercicios 2018 y 2019 (pre-ESEF) y 2024 y 2025 (ESEF) | años anteriores a ESEF, comprobación 2 en pareja, comprobación 3 contra el comparativo del primer informe ESEF, `note_only` de 2024 y 2025 |
| Diageo | informes anuales 2025 y 2026 | `note_only` (arrendamientos, depreciación) y la pregunta de las ventas netas |
| Unilever | informe anual 2025 (lo baja Josemi) | `note_only` y actividades interrumpidas |
| Nestlé | «Consolidated Financial Statements» 2022, 2023 y 2024 (nestle.com, `.../2025-02/2024-financial-statements-en.pdf` fue la dirección del de 2024 en la nota de prensa: **comprobar**) | empresa suiza: `pdf_checked_partial`, `pdf_single` del último año |
| Pluxee | las páginas de cuentas combinadas del folleto público (ejercicios cerrados el 31 de agosto de 2021, 2022 y 2023) y el primer informe anual independiente (ejercicio 2024) | solo el mecanismo `carve_out` y su comprobación 2 con el comparativo del primer informe independiente |

**Ni Pluxee ni Sodexo se usan para nada más** y nadie lee análisis de Josemi sobre ellas.

Decisiones fuera de la spec:

1. **Un fichero por informe** en `tests/golden/pdf/<NAME>/<año>-<tipo>.pdf` con las páginas elegidas (PyMuPDF `insert_pdf`), y `tests/golden/pdf/SOURCES.toml` con, por informe: `url`, `sha256` del original completo, `bytes` del original, `pages_kept` (número del PDF original y número impreso de cada una), `text_layer` (para cada página guardada, cuántas palabras tiene su capa de texto) y la fecha de captura. La herramienta **rechaza** un extracto de más de 600 KB y un `--terms` vacío o con el ejemplo sin sustituir.
2. **La capa de texto se mide, no se supone**: una página con menos de 20 palabras es «sin capa». Si un PDF real no tiene capa de texto, no entra como informe de prueba de las comprobaciones; entra, si hace falta, como el caso de «escaneo» y la Task 14 lo usa. Se escribe en la decisión 0011 qué empresas tienen capa y hasta qué año llega cada archivo (cierra el punto abierto de la spec).
3. **Si los términos de la web no permiten guardar extractos en un repositorio privado, se para aquí y se le dice a Josemi.** No se esquiva un 403.

**Files:**
- Create: `tools/fetch_pdfs.py`, `tests/golden/pdf/SOURCES.toml`, `tests/golden/pdf/<NAME>/*.pdf`, `tests/test_fetch_pdfs.py`
- Modify: `tools/mutations.toml` (solo la fila de la herramienta)

**Interfaces:**
- Consumes: `valor.http` (descarga con tope y `User-Agent` propio), PyMuPDF.
- Produces: `tools/fetch_pdfs.py` con `trim(pdf_bytes: bytes, pages: Sequence[int]) -> bytes`, `measure(pdf_bytes: bytes) -> list[dict]` (por página: `pdf_page`, `printed_page | None`, `words`), `entry(...) -> dict` y la orden `python tools/fetch_pdfs.py NAME --url URL --year 2025 --kind annual --pages 3,58-64 --terms "…"`; los extractos y `SOURCES.toml`. Las Tasks 14 y 15 leen `SOURCES.toml`.

- [ ] **Step 1: Escribir la prueba de la herramienta, que falla** (`tests/test_fetch_pdfs.py`, sin red: un PDF de `tests/pdf_support.py` si ya existe; si no, uno de tres páginas hecho con `reportlab` dentro de la prueba)

```python
def test_trim_keeps_only_the_pages_asked_and_their_text_layer(): ...      # 3 pages in, pages (1, 3) out: 2 pages, the words of page 3 still extractable
def test_measure_says_how_many_words_each_page_has_and_its_printed_number(): ...
def test_a_page_with_fewer_than_20_words_is_reported_without_a_text_layer(): ...
def test_a_trimmed_file_over_the_budget_is_refused(): ...                  # --max-kb 1 → exit 2, nothing written
def test_empty_or_placeholder_terms_are_refused(): ...                     # "" and "<what the terms say>"
def test_the_entry_keeps_the_sha256_of_the_whole_original_not_of_the_extract(): ...
```

- [ ] **Step 2: Verlas fallar.** `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_fetch_pdfs.py` → `ModuleNotFoundError` o `FAILED`.

- [ ] **Step 3: Implementar `tools/fetch_pdfs.py`** con las firmas de «Interfaces». `measure` busca el número impreso como un entero solo en una de las dos últimas o primeras líneas de texto de la página (la misma regla que la Task 4, sin importarla: la herramienta no depende de `valor.pdf`). Escribe el extracto y `SOURCES.toml` de forma atómica (a un fichero temporal vecino y `os.replace`).

- [ ] **Step 4: Verlas pasar**; `ruff check -q --extend-exclude .handoff .` sin salida.

- [ ] **Step 5: [red] Localizar y capturar.** Para cada fila de la tabla: encontrar la URL del informe (la página de inversores de la empresa o, para Nestlé, la de la nota de prensa de resultados), abrir el índice, **anotar la página impresa y la del PDF de cada estado consolidado y de las notas de depreciación, arrendamientos y D&A**, y correr

```bash
.venv/bin/python tools/fetch_pdfs.py INDITEX --url "<url>" --year 2019 --kind annual --pages "<lista>" --terms "<lo que dicen los términos de la web, hoy>"
```

(desde la raíz; `--terms` se sustituye entero). Unilever: Josemi lo baja con el navegador y la herramienta lo lee con `--file ruta` en lugar de `--url`; la `SOURCES.toml` anota «descarga manual: 403 a clientes automáticos». Esperado: un `captured <NAME> <año>: <n> KB, <k> pages, text layer on <j> of <k>` por informe, ninguno por encima de 600 KB.

- [ ] **Step 6: Escribir los hallazgos** en `docs/decisions/0011-pdf-import.md` (se crea aquí con la sección «Where the archives are»: qué empresa, qué años, URL, si hay capa de texto; y qué se tomó **de qué**): que Nestlé / Inditex / Diageo tengan capa y Unilever o un año viejo no, es un dato, no un fallo. Si un informe necesario no tiene capa de texto, se anota y la prueba que lo necesitaba usa el PDF fabricado.

- [ ] **Step 7: La fila de mutación y commit** (`p6-1`: «un extracto que supera el presupuesto se escribe igual»; `old` copiado del código, exactamente una vez; `tests = ["tests/test_fetch_pdfs.py"]`). `tools/mutate.py --task p6-1` → 1 `KILLED`.

```bash
git add tools/fetch_pdfs.py tests/test_fetch_pdfs.py tests/golden/pdf docs/decisions/0011-pdf-import.md tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test(golden): frozen extracts of the public annual reports the PDF import is tested on" -m "$TRAILERS"
```

---

### Task 2: El almacén: informes, candidatas y cuarentena (migración 5)

Spec, «Store»: «Rejected PDF candidates are kept in a separate quarantine table with the failing check, so they can be re-audited; they are never used by a metric». Esta tarea añade las tres tablas y sus métodos; nada las usa todavía.

Decisiones fuera de la spec:

1. **`pdf_report` clave (`company_id`, `report_id`)**, con `report_id` el `sha256` del fichero: el mismo PDF importado dos veces es el mismo informe, y un PDF corregido de la misma empresa y el mismo año es otro (el viejo se quita con `remove_pdf_report`).
2. **`pdf_candidate` guarda el cuerpo de la candidata tal como llegó** (JSON), con su `cid`; no se parsea al guardar. La cuarentena es **derivada**: `replace_pdf_quarantine(company_id, rows)` borra y escribe por empresa, igual que `replace_facts`.
3. **Ningún método de lectura de cifras mira la cuarentena**: `Store.facts` no la devuelve (otra tabla), y una prueba lo fija.

**Files:**
- Modify: `src/valor/store.py` (`SCHEMA_V5`, `MIGRATIONS`, `PdfReport`, métodos), `tests/test_store.py` (el número de versión si lo fija)
- Create: `tests/test_store_pdf.py`

**Interfaces:**
- Consumes: `Store.transaction()`, `Company` (Plan 1).
- Produces:
  - `PdfReport(company_id, report_id, kind, fiscal_year, period_end, months, language, carve_out, url, file_name, published, header: dict, imported_at)` (dataclass congelada).
  - `Store.put_pdf_report(report: PdfReport, candidates: Sequence[tuple[str, dict]]) -> None` (sustituye las candidatas de ese informe, una transacción).
  - `Store.pdf_reports(company_id) -> list[PdfReport]` (por `period_end`, `kind`).
  - `Store.pdf_candidates(company_id, report_id=None) -> list[tuple[str, str, dict]]` (`report_id`, `cid`, cuerpo).
  - `Store.remove_pdf_report(company_id, report_id) -> bool`.
  - `Store.replace_pdf_quarantine(company_id, rows: Iterable[dict]) -> int` y `Store.pdf_quarantine(company_id) -> list[dict]` (`report_id`, `cid`, `line_item | None`, `check_failed`, `why`, `body`).

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_store_pdf.py`)

```python
def test_a_new_database_has_the_pdf_tables_at_schema_5(): ...                    # store.schema_version == 5
def test_a_database_at_schema_4_is_migrated_without_losing_a_fact(): ...         # build v4 by hand, open, facts intact
def test_a_report_with_its_candidates_round_trips(): ...                         # header dict and candidate bodies unchanged
def test_putting_a_report_again_replaces_its_candidates_and_only_its_own(): ...
def test_removing_a_report_removes_its_candidates(): ...
def test_the_quarantine_is_replaced_whole_per_company(): ...                     # two companies, one replaced, the other untouched
def test_the_quarantine_is_never_among_the_facts_a_metric_reads(): ...           # Store.facts() after a quarantine row: empty
def test_a_report_of_an_unknown_company_is_refused(): ...                        # StoreError, foreign key
```

- [ ] **Step 2: Verlas fallar**: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_store_pdf.py`.

- [ ] **Step 3: Implementar** `SCHEMA_V5` con `pdf_report` (clave `company_id, report_id`), `pdf_candidate` (clave `company_id, report_id, cid`, `body TEXT`) y `pdf_quarantine` (clave `company_id, report_id, cid`); añadirla al final de `MIGRATIONS` (nunca editar una anterior). Las claves ajenas apuntan a `company`. `body` y `header` van como JSON con `sort_keys`.

- [ ] **Step 4: Verlas pasar**, la suite entera (`-p no:cacheprovider`, ningún `failed`; si una prueba vieja fija `schema_version == 4`, se actualiza a 5 en esta tarea) y `ruff`.

- [ ] **Step 5: Mutación `p6-2`**: «una candidata de otro informe se borra al reponer un informe» (la cláusula `WHERE report_id = ?` de `put_pdf_report`) y «la cuarentena de una empresa borra la de otra». `mutate.py --task p6-2` → 2 `KILLED`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/store.py tests/test_store_pdf.py tests/test_store.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(store): schema 5, the PDF reports, their candidates and the quarantine" -m "$TRAILERS"
```

---

### Task 3: El número impreso y el fichero de candidatas

Spec: cada candidata trae «value as printed, printed row label, page, column (current or comparative), year, scale (units, thousands, millions), currency and sign convention as stated on the page». Esta tarea lee eso con rigor: ni un separador adivinado ni una raya como cero.

Decisiones fuera de la spec (decisión 4 del plan): el formato lo declara el informe; la raya no es cifra; una candidata `derived: true` se rechaza (decisión 5).

**Formato `valor-pdf-candidates/1`** (JSON, un fichero por informe):

```json
{"format": "valor-pdf-candidates/1",
 "company": {"name": "Nestlé", "isin": "CH0038863350", "standard": "ifrs-full", "currency": "CHF",
             "country": "CH", "ticker": "NESN"},
 "report": {"file": "<ruta>", "url": "<url|null>", "kind": "annual|interim|prospectus",
            "fiscal_year": 2024, "period_end": "2024-12-31", "months": 12, "language": "en",
            "decimal": ".", "thousands": " ", "negative": "parentheses|minus",
            "carve_out": false, "published": "2025-02-13",
            "statements": {"income": {"printed_page": 58, "pdf_page": 60}, "balance": {...},
                           "cash_flow": {...}, "notes": {...}},
            "scale_note_page": null, "currency_change_page": null},
 "candidates": [{"id": "c1", "statement": "income", "label": "Sales", "printed": "91 354",
                 "column": "current|comparative", "year": 2024, "page": 60, "scale": "millions",
                 "currency": "CHF", "table": "income", "role": "part|total", "in_total": 1,
                 "restatement_page": null, "derived": false}]}
```

`company` solo se usa para crear la empresa la primera vez (Task 12). `page` es la página **del PDF** (1-based); la candidata no trae la impresa: el informe da `printed_page` de cada estado, y la Task 4 comprueba que coinciden. Los `statement` son `income`, `balance`, `cash_flow` y `notes`.

**Files:**
- Create: `src/valor/pdf/__init__.py`, `src/valor/pdf/printed.py`, `src/valor/pdf/candidates.py`, `tests/test_pdf_printed.py`, `tests/test_pdf_candidates.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: nada del motor salvo `Decimal`.
- Produces:
  - `printed.SCALES = {"units": 1, "thousands": 10**3, "millions": 10**6, "billions": 10**9}`;
  - `printed.parse(text: str, *, decimal: str, thousands: str, negative: str) -> Decimal`, que devuelve el valor con el signo impreso (paréntesis → negativo; `minus` → el signo menos; también `−` U+2212), y lanza `PrintedError(code, text)` con `code` en `printed_dash` (`—`, `–`, `-`, `n/a`, vacío), `printed_unparseable`, `printed_separator` (un separador que el informe no declara, o un grupo de miles que no son tres dígitos);
  - `printed.absolute(value: Decimal, scale: str) -> Decimal` (`Decimal` exacto, sin `float`);
  - `candidates.Candidate`, `candidates.ReportHeader`, `candidates.CandidateFile` (congeladas) y `candidates.load(path: Path) -> CandidateFile`, que lanza `CandidateError(code, message)` con `candidates_format`, `candidates_shape`, `candidates_duplicate_id`, `candidates_derived`, `candidates_months` (un intermedio de meses distintos de 3, 6, 9 o 12), `candidates_year` (una candidata `current` cuyo año no es el del informe, o una `comparative` que no es el anterior).

- [ ] **Step 1: Escribir las pruebas, que fallan**

`tests/test_pdf_printed.py`:

```python
import pytest
from decimal import Decimal
from valor.pdf.printed import PrintedError, absolute, parse

@pytest.mark.parametrize("text, decimal, thousands, expected", [
    ("1.234", ",", ".", Decimal("1234")),          # español: punto de miles
    ("1,234", ".", ",", Decimal("1234")),          # inglés: coma de miles
    ("1.234,5", ",", ".", Decimal("1234.5")),
    ("91 354", ".", " ", Decimal("91354")),        # espacio de miles (Nestlé), también el fino U+202F
    ("(210)", ".", ",", Decimal("-210")),
    ("-1,100.25", ".", ",", Decimal("-1100.25")),
    ("−5", ".", ",", Decimal("-5")),
])
def test_a_printed_number_is_read_with_the_format_the_report_declares(...): ...

def test_the_same_text_reads_differently_under_the_two_formats(): ...   # "1.234" es 1234 y 1.234; nunca se adivina
@pytest.mark.parametrize("text", ["—", "–", "-", "n/a", "", "  "])
def test_a_dash_is_no_figure_never_a_zero(text): ...                      # PrintedError code printed_dash
def test_a_separator_the_report_does_not_declare_is_refused(): ...        # "1;234" → printed_separator
def test_a_thousands_group_that_is_not_three_digits_is_refused(): ...     # "12,34" con miles "," → printed_separator
def test_scales_are_exact(): ...                                          # absolute(Decimal("39.864"), "millions") == Decimal("39864000")
```

`tests/test_pdf_candidates.py`:

```python
def test_a_well_formed_file_loads_with_its_report_and_candidates(): ...
def test_a_wrong_format_marker_is_refused(): ...                         # candidates_format
def test_a_missing_field_names_the_candidate_and_the_field(): ...        # candidates_shape, message has "c3" and "printed"
def test_a_duplicate_candidate_id_is_refused(): ...
def test_a_derived_candidate_is_refused(): ...                           # candidates_derived: «derived: true»
def test_an_interim_report_must_say_3_6_9_or_12_months(): ...            # candidates_months
def test_a_current_column_must_be_the_reports_year_and_a_comparative_the_one_before(): ...
def test_in_total_is_plus_or_minus_one_and_defaults_to_plus_one(): ...
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `printed.parse` y `candidates.load` con las firmas de arriba. `parse` quita el separador de miles declarado, exige que los grupos sean de tres dígitos (salvo el primero), cambia el decimal declarado por `.` y construye el `Decimal` del texto (nunca `float`); trata cualquier otro símbolo como `printed_unparseable`. `load` valida con mensajes que nombran la candidata (`id`) y el campo.

- [ ] **Step 4: Verlas pasar**, `ruff`.

- [ ] **Step 5: Mutación `p6-3`**: «una raya se lee como cero» y «un separador no declarado se acepta». → 2 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): printed numbers and the candidates file`.

---

### Task 4: La capa de texto, la página impresa y el PNG

Spec: la comprobación 0 mira la capa de texto, «the same text row as the printed row label and in the cited column (located from the column header: current or comparative year)»; la skill localiza los estados por el índice y «printed page numbers are mapped to PDF page numbers by checking the printed number on the target page»; la decisión 0003 pide `rasterise(pdf, page) -> png`. Esta tarea es la lectura del PDF, sin ninguna regla de qué es correcto (como `pdfmap.py` para el PDF de salida).

También construye **`tests/pdf_support.py`**, el fabricante de PDF de todas las tareas siguientes.

Decisiones fuera de la spec:

1. **PyMuPDF, no `pdftotext`** (decisión 3 del plan); se escribe en la decisión 0011.
2. **Filas por la coordenada y**: dos palabras están en la misma fila si sus centros verticales difieren menos de la mitad de la altura de la más baja; una fila se lee de izquierda a derecha.
3. **El número impreso de una página** es un entero que es el único texto de una de las 3 primeras o de las 3 últimas filas de la página, o que va con una palabra de página («Page», «Página», «Seite», «S.») y solo con ella. Dos números posibles → `None` (ambiguo, no se adivina).
4. **«Sin capa de texto»**: menos de 20 palabras en la página.

**Files:**
- Create: `src/valor/pdf/text.py`, `tests/pdf_support.py`, `tests/test_pdf_text.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: PyMuPDF.
- Produces:
  - `text.Word(text, x0, x1, y0, y1)`, `text.Row(y0, y1, words: tuple[Word, ...])` con la propiedad `text`;
  - `text.page_count(pdf: Path) -> int`; `text.has_text_layer(pdf: Path, page: int) -> bool` (`page` 1-based; fuera de rango → `TextError("page_out_of_range")`);
  - `text.rows(pdf: Path, page: int) -> list[Row]`;
  - `text.printed_page(pdf: Path, page: int) -> int | None`;
  - `text.locate(pdf: Path, printed: int) -> list[int]` (páginas del PDF cuyo número impreso es ese; vacío si ninguna; varias si hay colisión: el que llama decide);
  - `text.rasterise(pdf: Path, page: int, dpi: int = 110) -> bytes` (PNG; el mismo DPI que `pdfpages.PAGE_DPI`, importado de ahí);
  - en `tests/pdf_support.py`: `Page(title, rows, footer=None, text_layer=True)`, `make_pdf(path, pages) -> Path` (reportlab; cifras alineadas a la derecha en dos columnas con el año en el encabezado; `text_layer=False` dibuja la página como imagen con `pillow` y **sin texto**), y `acme_statements(year) -> dict` con los tres estados de una empresa inventada, **con identidades que cuadran** (activo = pasivo + patrimonio, EBIT por un `table`, flujos que suman) y sus candidatas `acme_candidates(report_path, year, **overrides) -> dict` en el formato de la Task 3.

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_pdf_text.py`)

```python
def test_rows_group_the_words_of_a_line_left_to_right(): ...
def test_a_right_aligned_column_keeps_each_number_in_its_row(): ...
def test_has_text_layer_is_false_for_an_image_only_page(): ...                 # make_pdf(..., text_layer=False)
def test_the_printed_page_is_read_from_the_footer(): ...
def test_a_printed_page_is_found_after_the_front_matter_offset(): ...          # 4 portada/índice + página impresa 1 = pdf 5
def test_two_candidate_numbers_in_the_footer_make_the_page_number_unknown(): ...
def test_locate_returns_every_page_that_claims_the_number(): ...
def test_rasterise_gives_a_png_of_the_requested_page(): ...                    # b"\x89PNG", ancho > 0
def test_a_page_out_of_range_is_an_error_not_an_empty_answer(): ...
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar `src/valor/pdf/text.py`** con las firmas de arriba y **`tests/pdf_support.py`**. `acme_statements` es una función pura de `year` para que las tareas 6 a 9 compongan informes N y N+1 con comparativos coherentes (el comparativo del informe N+1 es la columna actual del N salvo que la prueba lo cambie).

- [ ] **Step 4: Verlas pasar**, `ruff`. Escribir en `docs/decisions/0011-pdf-import.md` la sección «The text layer» (por qué PyMuPDF; que la lectura de Claude es el PNG).

- [ ] **Step 5: Mutación `p6-4`**: «la fila se agrupa por el borde superior en lugar del centro» (dos filas contiguas se mezclan) y «un pie con dos números da el primero». → 2 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): the text layer, the printed page and the PNG of a page`.

---

### Task 5: La tabla de etiquetas y las overrides de etiqueta

Spec, «Normaliser»: «PDF row labels map to chart lines through a separate label table (company, printed label, language, chart line, periods), seeded in the plan from the test companies and extended through the same override path (applied by the skill, marked J, interrogated). An unknown label gives `unverified:label_not_mapped`». Hoy `override_effects` dice `inactive` de una override de etiqueta («plan 6»): esta tarea la activa.

Decisiones fuera de la spec:

1. **`data/labels_pdf.toml`** (versión propia, `2026.1`): entradas `{ label, language, line, sign, company = "", from = "", to = "" }`; `company` vacío vale para cualquier empresa. `sign` es `1` o `-1` y dice cómo se guarda la línea respecto de lo impreso (`-1`: la fila se imprime positiva y es una salida que el plan guarda negativa, o un coste que el plan guarda positivo y se imprime entre paréntesis).
2. **La siembra** trae las filas genéricas de las caras de los estados IFRS en inglés, español, francés y alemán (las líneas del plan que tienen candidato IFRS en `mapping_ifrs.toml`) más las etiquetas propias de Inditex, Diageo, Unilever y Nestlé **que se leen en los extractos de la Task 1**. Esa parte se escribe al final (Task 15, paso de siembra) con las etiquetas reales; esta tarea siembra las genéricas y las de los PDF fabricados.
3. **Las etiquetas se comparan normalizadas** (`documents.normalise_for_match`: tipografía plegada, minúsculas, espacios colapsados) y sin los signos finales `:` y `.`. Una etiqueta es de **una** línea: dos entradas con la misma etiqueta normalizada, idioma y empresa para dos líneas distintas es un error de carga (`label_table_duplicate`).
4. **Precedencia**: override activa (por empresa, etiqueta y rango de periodos) > entrada de la empresa > entrada genérica. Una cifra leída por una override lleva `Flag.JUDGEMENT` y `detail.override_id`, y `override_effects` la cuenta; una override de etiqueta sin ninguna cifra dice `no_effect` con el motivo de siempre en vez de `inactive`.

**Files:**
- Create: `src/valor/data/labels_pdf.toml`, `src/valor/pdf/labels.py`, `tests/test_pdf_labels.py`
- Modify: `src/valor/overrides.py` (`override_effects`), `tests/test_overrides.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `chart.Chart` (`chart.ids()`), `overrides.Override` y `overrides_for` (Plan 1), `documents.normalise_for_match`.
- Produces:
  - `labels.LabelTable.load(chart: Chart) -> LabelTable` (valida que cada `line` está en el plan; `LabelError("label_table_duplicate" | "label_table_line")`) con `.version`;
  - `labels.normalise(label: str) -> str`;
  - `labels.Mapped(line: str, sign: int, source: "override"|"company"|"generic", override_id: int | None)`;
  - `LabelTable.lookup(label: str, *, language: str, company_id: str, period_end: date, overrides: Sequence[Override]) -> Mapped | None`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

```python
def test_a_generic_label_maps_in_its_language(): ...                      # "Revenue"/en, "Ingresos de explotación"/es → revenue
def test_the_same_text_in_another_language_does_not_map(): ...
def test_labels_are_compared_normalised(): ...                            # mayúsculas, doble espacio, "Net profit:" 
def test_a_company_entry_outranks_a_generic_one(): ...
def test_an_active_override_outranks_both_and_carries_its_id(): ...       # source == "override", override_id
def test_a_removed_override_no_longer_maps(): ...
def test_an_override_only_covers_its_periods(): ...                       # period_end fuera del rango → tabla
def test_an_unknown_label_is_none(): ...
def test_two_entries_for_one_label_and_two_lines_are_a_load_error(): ...
def test_every_line_the_table_names_is_in_the_chart(): ...                # LabelTable.load(chart) sobre el fichero real
def test_the_sign_of_an_entry_is_one_or_minus_one(): ...
```

y en `tests/test_overrides.py`:

```python
def test_a_label_override_that_a_pdf_figure_uses_is_applied_not_inactive(): ...
def test_a_label_override_no_figure_uses_says_no_effect_with_the_reason(): ...
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `labels.py` y la siembra genérica; cambiar la rama `key_kind == "label"` de `override_effects`: ya no es `inactive` de oficio, sigue la regla de `concept` (cifras que llevan `override_id` → `applied`; si no, `no_effect`, con el texto «ninguna cifra de PDF usa esta etiqueta: compruebe su ortografía, el idioma y el rango --from/--to, o que el informe se haya importado»). Actualizar `EFFECT_TEXT` de `report.py` solo si hay una prueba que lo pida (`inactive` sigue existiendo en el vocabulario).

- [ ] **Step 4: Verlas pasar**; la suite entera (la prueba vieja que fija el texto `inactive` de una override de etiqueta cambia aquí) y `ruff`.

- [ ] **Step 5: Mutación `p6-5`**: «una override retirada sigue mapeando» y «la tabla de otra empresa se aplica a esta». → 2 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): the label table, and the label overrides come alive`.

---

### Task 6: Comprobaciones 0b y 0: consolidado y búsqueda en el texto

Spec, comprobaciones 0b y 0. Funciones puras sobre `text.py`: no tocan el almacén.

Decisiones fuera de la spec:

1. **`data/pdf_markers.toml`**: marcadores de consolidado y de matriz sola por idioma (`en`, `es`, `fr`, `de`, `it`), tal como los nombra la spec (consolidated, consolidado, consolidé, Konzern, consolidato, group / individual, société mère, Einzelabschluss, statutory, holding company…). Un marcador se busca como palabra, sin distinguir mayúsculas ni acentos.
2. **El encabezado de una página** son sus 12 primeras filas de texto. Una página de notas profunda que no tiene marcador **hereda** el de la página donde empieza su estado (`statements.<x>.pdf_page` del informe) si todas las páginas entre las dos están sin marcador de matriz sola; si el estado de partida no lleva marcador, falla. Un marcador de matriz sola en cualquiera de ellas falla (`not_consolidated`).
3. **Búsqueda (comprobación 0)**: la **fila** es la que contiene la etiqueta citada normalizada; si la etiqueta se parte en dos filas, la segunda lleva las cifras y se junta con la anterior cuando la anterior no tiene ninguna cifra. La **columna** se localiza por el encabezado: la fila de encima (hasta 25 filas) que lleva el año del informe y el anterior (`2024`, `2023`; para un intermedio, los dos periodos tal como los imprime); la cifra buscada debe estar en la fila **y** dentro de `COLUMN_TOLERANCE_PT = 24` puntos del borde derecho de su encabezado. Las razones: `no_text_layer`, `label_not_on_page`, `value_not_in_row`, `value_in_other_column`, `column_unknown`.
4. **El valor se compara como texto impreso** (no como `Decimal`): la cifra impresa de la candidata, normalizada solo en espacios, debe ser una palabra de esa fila en esa columna. Así «1,234» y «1.234» no se confunden.

**Files:**
- Create: `src/valor/data/pdf_markers.toml`, `src/valor/pdf/checks.py`, `tests/test_pdf_check0.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `pdf.text` (Task 4), `pdf.candidates.Candidate`, `ReportHeader` (Task 3).
- Produces:
  - `checks.Verdict(ok: bool, check: str, why: str | None, detail: dict)` (congelada);
  - `checks.consolidated(pdf: Path, header: ReportHeader, candidate: Candidate) -> Verdict` (`check="0b"`, `why="not_consolidated"` al fallar);
  - `checks.text_lookup(pdf: Path, header: ReportHeader, candidate: Candidate) -> Verdict` (`check="0"`, `why="text_lookup:<razón>"` al fallar);
  - `checks.COLUMN_TOLERANCE_PT = 24`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_pdf_check0.py`, con `pdf_support.acme_*`)

```python
def test_a_page_titled_consolidated_passes_0b(): ...
def test_a_page_of_the_parent_statements_is_not_consolidated(): ...              # «Statutory / parent company balance sheet»
def test_a_deep_notes_page_inherits_the_heading_of_its_statement(): ...
def test_a_statement_with_no_marker_at_all_fails_0b(): ...
def test_a_parent_marker_between_the_statement_and_the_cited_page_fails(): ...
def test_each_language_has_its_marker(): ...                                      # es «consolidado», fr «consolidé», de «Konzern»
def test_the_value_on_the_row_and_in_the_column_passes(): ...
def test_a_value_on_the_page_but_in_another_row_fails_text_lookup(): ...          # intercambio de dos filas
def test_a_value_in_the_comparative_column_cited_as_current_fails(): ...         # value_in_other_column
def test_two_lines_swapped_within_one_subtotal_are_caught_by_the_row_rule(): ...  # la spec: también si se repite en N+1
def test_a_wrapped_label_takes_its_figures_from_the_second_row(): ...
def test_a_scanned_page_cannot_pass_the_text_lookup(): ...                        # no_text_layer
def test_a_label_not_on_the_page_fails_with_its_reason(): ...
def test_1234_and_1_234_are_not_the_same_printed_value(): ...
def test_a_header_without_the_years_leaves_the_column_unknown(): ...
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `consolidated` y `text_lookup` en `checks.py` con los marcadores en `pdf_markers.toml` y las reglas de arriba; `Verdict.detail` lleva la fila y la columna que se miraron (para la cuarentena: «dónde se buscó»).

- [ ] **Step 4: Verlas pasar**, `ruff`.

- [ ] **Step 5: Mutación `p6-6`**: «la columna no se comprueba» (`text_lookup` acepta cualquier columna), «la fila no se comprueba», «la herencia del encabezado salta un marcador de matriz» y «una página sin capa pasa». → 4 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): checks 0b and 0, consolidated statements and the text lookup`.

---

### Task 7: Comprobación 1: identidades, tablas que suman y comprobaciones cruzadas

Spec, comprobación 1: balance, subtotales, caja; tolerancia de una unidad del último dígito por línea sumada; un subtotal derivado no cuenta; las líneas sin identidad (BPA, acciones, DPS, notas) necesitan una comprobación cruzada; «a line with neither an identity nor a cross-check cannot be `pdf_checked`».

Decisiones fuera de la spec (5 y 6 del plan): tres mecanismos, y una línea queda **cubierta** si participa en al menos una identidad o suma **que pasa**:

1. **Las identidades del plan de cuentas** (`integrity.identities(mapping)`) sobre las líneas leídas de un informe y año. `check_integrity` solo mira hechos `official`: esta tarea no lo cambia; construye hechos temporales con `status = OFFICIAL` solo para correrlo, y descarta el resultado salvo el veredicto. Corren **sin `derive`**: ninguna línea se calcula.
2. **Tablas que suman**: las candidatas con la misma `table` suman `in_total × valor impreso con su signo` de las `part` y deben igualar el valor impreso de la `total` (tolerancia: la suma de `unit_of` de las líneas, `numbers.unit_of`). Una tabla sin `total`, o con dos, es un error de la candidata (`table_shape`), no un pase.
3. **Comprobaciones cruzadas** en `data/pdf_checks.toml`: BPA básico ≈ `net_profit_attrib / shares_basic` (1 %), BPA diluido con `shares_diluted`, dividendos pagados ≈ DPS × acciones (5 %), cada una con su `reason`. Una tabla de nota puede además declarar `ties_to` (una línea del plan: el total de D&A con `da_total` de la cara, el PP&E bruto menos la amortización con `ppe_net`), comparado con la cifra **leída en el mismo informe o, si es un año ESEF, la oficial ESEF del mismo año**; el valor oficial entra como parámetro, nunca se lee del almacén desde aquí.

**Files:**
- Create: `src/valor/data/pdf_checks.toml`, `src/valor/pdf/identities.py`, `tests/test_pdf_identities.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `integrity.check_integrity`, `integrity.identities`, `numbers.unit_of`, `numbers.same_value` (Plan 1), `Candidate` (Task 3), `model.Fact`.
- Produces:
  - `identities.Reading(candidate: Candidate, line_item: str, value: Decimal, fiscal_year: int, period_end: date)` (el valor ya en cifras absolutas y con el signo que guarda el plan);
  - `identities.covering(readings: Sequence[Reading], chart: Chart, mapping: Mapping, *, official: Mapping[str, Decimal] = {}) -> Coverage`, con `Coverage.covered: dict[str, list[str]]` (línea → identidades o sumas que la cubren y pasan), `Coverage.failed: list[Failure(check_id, lines, why)]`, `Coverage.not_checked: list[str]`;
  - `identities.verdicts(readings, coverage) -> dict[str, Verdict]` por `cid`: pasa si su línea está cubierta y ninguna identidad que la nombra falla; **falla** con `why = "identity"` si una identidad que la nombra falla y con `why = "no_check"` si no está cubierta; reutiliza `checks.Verdict` (`check="1"`).

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_pdf_identities.py`)

```python
def test_a_balanced_statement_covers_its_lines(): ...                              # acme_statements(2024)
def test_an_unbalanced_balance_sheet_fails_every_line_that_names_it(): ...         # un activo +1.000
def test_the_tolerance_is_one_unit_of_the_last_printed_digit_per_summed_line(): ... # 3 líneas, 1 + 1 + 1 pasa; 4 no
def test_thousands_vs_millions_in_one_line_breaks_the_identity(): ...              # el error de escala de la lista de la spec
def test_a_table_that_sums_to_its_printed_total_covers_its_parts(): ...            # EBIT por una tabla `income`
def test_a_table_that_does_not_sum_fails_its_parts(): ...
def test_in_total_minus_one_subtracts_a_part(): ...
def test_a_table_without_a_total_or_with_two_is_a_candidate_error(): ...           # table_shape
def test_a_line_in_no_identity_nor_table_cannot_be_covered(): ...                  # why == "no_check"
def test_a_zero_tied_to_no_identity_cannot_be_pdf_checked(): ...                   # capex 0 impreso como «0», sin identidad: no_check
def test_a_derived_other_line_cannot_make_a_subtotal_close(): ...                  # la spec: «a derived 'other' line»
def test_eps_is_cross_checked_against_profit_and_weighted_shares(): ...            # 1 %: pasa 1,00, falla 1,05
def test_dividends_paid_are_cross_checked_against_dps_times_shares(): ...          # 5 %
def test_a_note_table_ties_to_the_official_esef_total_when_given(): ...            # da_total oficial: pasa y falla
def test_a_swapped_pair_inside_a_subtotal_still_sums_and_is_left_to_check_0(): ... # documenta el límite: la suma no lo ve; lo ve la 0
def test_the_identities_never_call_derive(): ...                                   # monkeypatch de derive.* que lanza
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `identities.py` y `pdf_checks.toml`. Dentro de `covering`, una identidad con alguna entrada ausente es `not_checked` (como en `integrity`): nunca cubre.

- [ ] **Step 4: Verlas pasar**, `ruff`.

- [ ] **Step 5: Mutación `p6-7`**: «la tolerancia es de dos unidades por línea», «una identidad `not_checked` cubre» y «una tabla sin total pasa». → 3 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): check 1, identities, tables that sum and the cross-checks`.

---

### Task 8: Comprobaciones 2 y 4: el comparativo y la continuidad de escala y moneda

Spec, comprobaciones 2 y 4. Funciones puras sobre lecturas ya hechas.

Decisiones fuera de la spec (7 del plan): una **lectura** es (línea, año, valor absoluto con signo del plan, informe, columna, página, candidata); se empareja la lectura `current` del informe de fin `E` con la lectura `comparative` del informe de fin `E + 12 meses` (para un intermedio: del informe del mismo periodo del año siguiente) **por línea**.

- Los dos valores iguales (`numbers.same_value`): la comprobación 2 pasa para la línea.
- Distintos con `restatement_page` en la candidata comparativa y el estado reexpresado entero cuadrando (la Task 7 sobre las lecturas comparativas de ese informe): **reexpresión**; se usa el valor del N+1, se guarda el original en `detail.original` con su informe, y la cifra lleva `Flag.RESTATED`.
- Distintos sin cita, o con cita pero el estado reexpresado no cuadra: `pdf_check_failed:comparative` en las dos lecturas.
- Una línea que el N+1 no repite: sin comprobación 2 (`line_not_in_next_report`), la línea queda `pdf_single`.
- **Comprobación 4**: por línea, años consecutivos con valores no nulos: si `|a/b|` está dentro de ±40 % de 10^k con k ∈ {3, 6, −3, −6}, falla (`scale`) salvo que el informe del año posterior traiga `scale_note_page`; si la moneda cambia, falla (`currency`) salvo que traiga `currency_change_page`. La moneda no se convierte nunca.

**Files:**
- Modify: `src/valor/pdf/checks.py`
- Create: `tests/test_pdf_check24.py`, `tools/mutations.toml` (filas)

**Interfaces:**
- Consumes: `identities.covering` (Task 7), `numbers.same_value`.
- Produces:
  - `checks.Reading` (el de la Task 7, reexportado) y `checks.Pair(line_item, year, first, second | None)`;
  - `checks.comparative(readings: Sequence[Reading], reports: Sequence[ReportHeader], chart, mapping) -> dict[tuple[str, int], Verdict]` (`check="2"`; `Verdict.detail` lleva `restated: bool`, `original: Decimal | None`, `used: "second"|"first"`, o `line_not_in_next_report`);
  - `checks.continuity(readings: Sequence[Reading], reports: Sequence[ReportHeader]) -> dict[tuple[str, int], Verdict]` (`check="4"`, `why` `scale` o `currency`).

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_pdf_check24.py`)

```python
def test_year_n_in_report_n_and_as_comparative_in_n_plus_1_passes_check_2(): ...
def test_a_mismatch_without_a_cited_page_fails_comparative(): ...                     # pdf_check_failed:comparative, ambas lecturas
def test_a_mismatch_with_a_cited_page_and_a_balanced_restated_statement_is_restated(): ... # valor del N+1, original guardado, Flag.RESTATED
def test_a_mismatch_with_a_cited_page_but_an_unbalanced_restated_statement_fails(): ...
def test_a_line_the_next_report_does_not_repeat_has_no_check_2(): ...                  # line_not_in_next_report
def test_the_last_year_without_report_n_plus_1_has_no_check_2(): ...
def test_interim_reports_pair_with_the_same_period_of_the_next_year(): ...
def test_a_sudden_x1000_between_consecutive_years_fails_check_4(): ...
def test_x1000_explained_by_the_scale_note_page_passes(): ...
def test_a_currency_change_without_a_cited_page_fails_and_is_never_converted(): ...
def test_a_currency_change_with_the_cited_page_passes(): ...
def test_ordinary_growth_never_trips_check_4(): ...                                   # +80 % no es ×1000
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `comparative` y `continuity`.

- [ ] **Step 4: Verlas pasar**, `ruff`.

- [ ] **Step 5: Mutación `p6-8`**: «una discrepancia con cita pasa sin que el estado reexpresado cuadre», «la reexpresión usa el valor del informe N» y «el cambio de moneda sin cita pasa». → 3 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): checks 2 and 4, the comparative column and scale and currency continuity`.

---

### Task 9: El ensamblado: comprobación 3, estados, `carve_out`, intermedios y cuarentena

La spec: comprobación 3, el reparto de estados, los años cortos con `carve_out`, los intermedios, la cuarentena. Esta tarea es la función que, dadas las candidatas guardadas de una empresa, devuelve sus hechos y su cuarentena. **Pura**: no toca el almacén ni la red.

Decisiones fuera de la spec (1, 7, 8, 9 del plan):

- **Comprobación 3** compara el último año anterior a ESEF **que hay en PDF** con el comparativo que el primer informe ESEF etiqueta para ese año, línea a línea (los hechos ESEF del mismo `period_end`, con valor, en la misma moneda). Un fallo deja `unverified` con `pdf_check_failed:esef_overlap` los años en PDF que imprimen **esa línea con la misma etiqueta normalizada en la misma sección** (el diseño); si la etiqueta de ese año no se puede distinguir, todos los años en PDF de la empresa. Una línea del solapamiento que el ESEF no tiene (`note_only`, no etiquetada) no se compara y no falla.
- **Estados**: la línea de un año con candidata leída, identificada y que pasa 0b, 0, 1 y 4 es:
  - `pdf_checked` si pasa 2 y (3 pasó, o la empresa es de la UE y el año se solapa con ESEF por el diseño);
  - `pdf_checked_partial` si pasa 2 y no hay comprobación 3 que pasar (`country == "CH"`, o la empresa no tiene informe ESEF guardado: `detail.esef_overlap = "no_esef_report"`);
  - `pdf_single` si no tiene comprobación 2 (no hay informe N+1, o la línea no se repite);
  - un año con comprobación 3 aprobada sobre un solo año avala directamente solo ese año: los demás de su diseño pasan **por el diseño**, y el detalle de cada cifra dice `esef_overlap: {"year": Y, "direct": bool}`.
- **`carve_out`**: el informe `prospectus` con `carve_out: true` marca sus años con `Flag.CARVE_OUT`; la comprobación 2 de su último año es el comparativo del primer informe `annual` posterior; sin él, `pdf_single`.
- **Intermedios**: `kind = interim` → `Flag.INTERIM`, `detail = {months, filed (= published), form: "pdf-interim", fiscal_year, report}`; la comprobación 2 empareja con el informe del mismo periodo del año anterior; no tienen comprobación 3.
- **Un año en dos informes**: se usa el del informe más reciente que lo presenta (la regla de siempre), con el otro en `detail.also_read`.
- **Cuarentena**: toda candidata que falla 0b, 0, 1 o 4, o cuyo año falla 2 o 3, va a `QuarantineRow(report_id, cid, line_item, check_failed, why, body)`; y su cifra es un `Fact(status=UNVERIFIED, value=None, reason="pdf_check_failed:<cuál>")` con `page` y `label`. Una etiqueta sin línea: `Fact(UNVERIFIED, reason="label_not_mapped")` con la etiqueta en `label`.

**Files:**
- Create: `src/valor/pdf/assemble.py`, `tests/test_pdf_assemble.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `store.PdfReport` (Task 2), `Candidate`/`ReportHeader` (Task 3), `labels.LabelTable` (Task 5), `checks.*` (Tasks 6 y 8), `identities.*` (Task 7), `model.Fact`.
- Produces:
  - `assemble.QuarantineRow` (congelada);
  - `assemble.Assembled(facts: list[Fact], quarantine: list[QuarantineRow], summary: dict)` (`summary` lleva por año: informes, estado de cada línea contado, `esef_overlap`, `carve_out`);
  - `assemble.assemble(company: Company, reports: Sequence[tuple[PdfReport, Sequence[tuple[str, dict]]]], pdf_dir: Path, *, labels: LabelTable, chart: Chart, mapping: Mapping, overrides: Sequence[Override], esef_facts: Sequence[Fact] = ()) -> Assembled`. `pdf_dir` es donde está la copia de cada PDF (`<report_id>.pdf`).

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_pdf_assemble.py`, con `acme_*`: informes de 2022, 2023 y 2024)

```python
def test_three_consecutive_reports_give_checked_years_and_a_single_last_year(): ...   # 2022, 2023 pdf_checked_partial (sin ESEF), 2024 pdf_single
def test_a_report_n_plus_1_upgrades_pdf_single_to_pdf_checked(): ...                  # Review Focus 5
def test_a_swiss_company_never_gets_pdf_checked(): ...                                  # country CH → partial, detail.esef_overlap not_applicable
def test_an_eu_company_without_an_esef_report_is_partial_with_the_reason(): ...        # decisión 8
def test_check_3_passes_when_the_last_pre_esef_year_matches_the_first_esef_comparative(): ...
def test_check_3_failing_leaves_the_years_that_share_the_layout_unverified(): ...
def test_check_3_failing_with_an_indistinguishable_layout_leaves_every_pdf_year_unverified(): ...
def test_a_year_with_a_different_printed_label_does_not_share_the_failing_layout(): ...
def test_an_esef_line_that_is_note_only_is_not_compared_by_check_3(): ...
def test_a_pass_of_check_3_says_which_year_it_vouches_for_directly(): ...
def test_a_candidate_that_fails_check_0_is_quarantined_and_its_year_line_unverified(): ...
def test_the_quarantined_candidate_keeps_its_body_and_the_failing_check(): ...
def test_an_unmapped_label_is_unverified_label_not_mapped(): ...
def test_a_label_override_maps_the_row_marks_it_j_and_names_the_override(): ...
def test_a_prospectus_with_carve_out_marks_its_years_and_its_check_2_is_the_first_standalone_comparative(): ...
def test_a_carve_out_year_without_the_first_standalone_report_is_pdf_single(): ...
def test_an_interim_report_is_flagged_interim_and_carries_months_filed_and_form(): ...
def test_an_interim_check_2_pairs_with_the_same_period_of_the_previous_year(): ...
def test_a_year_in_two_reports_takes_the_most_recent_and_keeps_the_other_as_also_read(): ...
def test_the_same_inputs_give_the_same_output(): ...                                    # determinista: dos corridas, hechos idénticos
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `assemble.py`: lee el PDF de cada informe de `pdf_dir`, convierte candidatas en `Reading`s con `printed.parse` y `printed.absolute` (cualquier `PrintedError` es una candidata en cuarentena con `check_failed = "printed"`), lleva el valor al signo que guarda el plan con `Mapped.sign`, corre 0b, 0, 1, 4, luego 2 por parejas y 3, y escribe los `Fact` (`Source.PDF`, `document = report_id`, `page`, `label`, `detail = {report, column, printed, scale, checks: {...}}`). La cifra de una override de etiqueta lleva `Flag.JUDGEMENT` y `detail.override_id`.

- [ ] **Step 4: Verlas pasar**, `ruff`.

- [ ] **Step 5: Mutación `p6-9`**: «`pdf_single` sin informe N+1 se promociona a `pdf_checked`», «una suiza obtiene `pdf_checked`», «el fallo de la comprobación 3 deja los años en PDF sin tocar», «el año de un carve-out pierde su `Flag.CARVE_OUT`» y «una candidata en cuarentena sigue dando valor». → 5 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): assembly, check 3, the statuses, carve-out, interim and the quarantine`.

---

### Task 10: El PDF dentro del análisis: unión con la fuente primaria, marcas y Ficha

Hasta aquí las cifras de PDF son una fuente que nadie lee. Esta tarea las pone donde la decisión 2 del plan dice y les da sus marcas.

Decisiones fuera de la spec (2, 8 y 10 del plan):

- **`merge_pdf(primary, pdf, own_currency)`**: (a) un año de la fuente PDF que la primaria no informa (`precedence._reported`) se toma entero, línea por línea del propio PDF, solo en la misma moneda (en otra, se dice y se deja fuera); (b) donde la primaria informa un año pero su cifra de una línea `note_only` tiene `reason == NOTE_ONLY`, se toma la cifra del PDF **si** `NOTE_ONLY_FROM_PDF` y la cifra tiene valor, con `detail.filled_from = "pdf"`; (c) en todo lo demás, la cifra de la primaria. Una cifra oficial jamás se sustituye.
- **`cli._facts`** compone: las propias → el contraste de la SEC si lo hay (`precedence.merge`) → `merge_pdf`. Los intermedios: las cifras de PDF intermedias se añaden a las propias intermedias (una empresa ESEF no tiene ninguna otra).
- **Una empresa solo en PDF** (`detail.source == "pdf"`) lee sus cifras de `Source.PDF` sin unión.
- **`integrity._usable`** acepta también los tres estados de PDF (sin tocar la marca `official_inconsistent`: una cifra de PDF que falló una identidad no llega al almacén), para que `latest` compruebe las identidades de un intermedio en PDF.
- **Marcas**: `P`, `P½`, `P¹` en `mark_of` y en `legend()`, y `C` para `Flag.CARVE_OUT`; `LEGEND` y `LEGEND_ES` con las mismas claves en el mismo orden (`✓, ✓!, Q, P, P½, P¹, E, J, R, G, S, N, M, C, —`).
- **La Ficha** (`identity_tables`): `SOURCE_NAME["pdf"]`, una fila «Años en PDF por estado» (`pdf_checked` / `parcial` / `única`) y la frase de la comprobación 3 («una pasada del solapamiento con ESEF avala directamente un solo año; los demás años de su diseño lo heredan») cuando `identity["pdf"]["esef_overlap"]` existe; los años `carve_out` con su nota.

**Files:**
- Create: `src/valor/pdf/merge.py`, `tests/test_pdf_merge.py`
- Modify: `src/valor/marks.py`, `src/valor/integrity.py` (`_usable`), `src/valor/cli.py` (`_facts`, `_identity`, `_own_facts`), `src/valor/report.py` (`SOURCE_NAME`, `identity_tables`), `tests/test_marks.py`, `tests/test_labels.py`, `tests/test_report_cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `precedence._reported` (privada hoy; esta tarea la hace pública como `reported_years`, sin cambiar su comportamiento), `model.NOTE_ONLY`, `Fact`.
- Produces:
  - `merge.NOTE_ONLY_FROM_PDF: bool = True`;
  - `merge.merge_pdf(primary: list[Fact], pdf: list[Fact]) -> tuple[list[Fact], dict[str, Any]]` (resumen: `pdf_years`, `note_only_filled: [{line_item, fiscal_year}]`, `left_out: [{fiscal_year, why}]`);
  - `marks.mark_of(...)` con las marcas nuevas; `marks.PDF_MARK = {Status.PDF_CHECKED: "P", Status.PDF_CHECKED_PARTIAL: "P½", Status.PDF_SINGLE: "P¹"}`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

`tests/test_pdf_merge.py`:

```python
def test_a_year_the_primary_does_not_report_is_taken_whole_from_the_pdf(): ...
def test_a_pdf_year_in_another_currency_is_left_out_and_said_never_converted(): ...
def test_a_pdf_figure_never_replaces_an_official_esef_one(): ...                      # Review Focus 6
def test_a_note_only_gap_is_filled_by_a_checked_pdf_figure_and_says_so(): ...
def test_a_note_only_gap_stays_a_gap_when_the_pdf_figure_is_unverified(): ...
def test_turning_the_ruling_off_leaves_every_note_only_gap_alone(): ...              # monkeypatch NOTE_ONLY_FROM_PDF = False
def test_a_year_is_never_half_from_each_source(): ...
def test_a_company_only_in_pdf_reads_its_pdf_figures_without_a_merge(): ...
def test_the_interim_pdf_figures_reach_latest(): ...                                 # latest(...)["available"] True, report.document == informe
def test_the_metrics_of_a_pdf_year_carry_the_weakest_status(): ...                   # P½ en un ratio de años ✓ y P½
```

`tests/test_marks.py` / `tests/test_labels.py`:

```python
def test_the_pdf_statuses_have_their_marks(): ...                    # P, P½, P¹; con E o J: «PJ»
def test_a_carve_out_figure_has_the_mark_C(): ...
def test_legend_and_legend_es_keep_the_same_keys_in_the_same_order_with_the_new_marks(): ...
def test_legend_explains_only_the_pdf_marks_that_appear(): ...
```

`tests/test_report_cli.py` (la Ficha):

```python
def test_the_identity_table_says_the_years_by_pdf_status_and_the_overlap_caveat(): ...
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `merge.py`; editar `marks.mark_of` y `legend()` (hoy `legend()` toma la primera letra para decidir `Q`/`✓`: con `P½` y `P¹` de dos caracteres hay que partir la base por la tabla de marcas y no por posición), `_SUFFIX` (añadir `(Flag.CARVE_OUT, "C")` tras `M`), `LEGEND` y `LEGEND_ES`, `integrity._usable`, `cli._facts` y `report.identity_tables`. Se mantiene `report-tables` (sin cambio de forma de la salida salvo las filas nuevas).

- [ ] **Step 4: Verlas pasar**; la suite entera (ningún `failed`: las pruebas que cuentan las claves de `LEGEND` se actualizan en esta tarea, y los datos dorados de Apple no cambian de marca) y `ruff`.

- [ ] **Step 5: Mutación `p6-10`**: «una cifra de PDF sustituye a una oficial de ESEF», «`NOTE_ONLY_FROM_PDF` no se mira», «un año de otra moneda se convierte», «`P½` se pinta como `P`» y «el intermedio de PDF no llega a `latest`». → 5 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): the PDF years and note-only figures in the analysis, their marks and the Ficha`.

---

### Task 11: Aviso de actividades interrumpidas (Unilever 2025)

PENDIENTES §3 y decisión 0010: «Unilever 2025 mezcla ventas y capex sin los helados con beneficio y caja operativa que los incluyen». La spec lista las actividades interrumpidas entre los sucesos de base y pide marcar toda razón o media que las cruce. **Decisión 11 del plan**: no es un suceso de base (esos son cambios permanentes con un primer año); es un aviso de año. No toca ninguna cifra ni ningún ratio.

Decisiones fuera de la spec:

1. **Detección**: un año cuya línea `discontinued_ops` tiene valor y es distinto de cero. Un año sin valor (`not_tagged`, `note_only`, hueco) **no avisa**: no se afirma lo que no se ve (queda dicho en el texto de la Ficha: «el motor solo ve las actividades interrumpidas que la empresa etiqueta en su cuenta de resultados»).
2. **Qué dice el aviso**: el año, el importe y una frase fija: «los ingresos, el EBIT y el capex de este año pueden ser solo de las actividades continuadas y el beneficio neto y la caja operativa pueden incluir las interrumpidas: no mezclar en un mismo ratio sin leer la nota».
3. **Dónde sale**: en `warnings` de `metrics` (donde hoy sale `xbrl_lag_warnings`), en `latest` no, y en la Ficha (`identity` table) como una fila «Años con actividades interrumpidas» con las cifras que el motor da. Aplica a cualquier fuente.

**Files:**
- Create: `src/valor/discontinued.py`, `tests/test_discontinued.py`
- Modify: `src/valor/analysis.py` (`warnings`), `src/valor/report.py` (`identity_tables`), `src/valor/cli.py` (`_identity` pasa los años), `tests/test_report_cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `model.Fact`.
- Produces: `discontinued.years(facts: Iterable[Fact]) -> dict[int, Decimal]` y `discontinued.warnings(facts: Iterable[Fact]) -> list[str]` (una frase por año, en el orden de los años).

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_discontinued.py`)

```python
def test_a_year_with_discontinued_operations_warns_and_a_year_without_does_not(): ...   # Review Focus 7
def test_a_zero_discontinued_line_does_not_warn(): ...
def test_an_untagged_or_note_only_line_does_not_warn_and_does_not_claim_there_are_none(): ...
def test_the_warning_names_the_year_the_amount_and_the_reason_in_a_fixed_sentence(): ...
def test_metrics_carries_the_warning_in_its_warnings_list(): ...                        # un hecho sembrado, analysis.metrics
def test_the_identity_table_lists_the_years_with_discontinued_operations(): ...
def test_the_warning_changes_no_figure(): ...                                           # las series de metrics, iguales con y sin la línea
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `discontinued.py` y los tres puntos de enganche.

- [ ] **Step 4: Verlas pasar**; la suite entera (las salidas doradas de `metrics` de Apple, Coca-Cola y Walmart no deben cambiar si esas empresas no tienen la línea; si alguna la tiene, es un hallazgo que se anota y se actualiza con su prueba) y `ruff`.

- [ ] **Step 5: Mutación `p6-11`**: «un cero avisa» y «un año sin valor afirma que no hay». → 2 `KILLED`.

- [ ] **Step 6: Commit** `feat: warn about a year that mixes continuing and discontinued operations`.

---

### Task 12: La línea de órdenes: `pdf-import`, `pdf-locate`, `pdf-rasterise`, `pdf-recheck`

Spec, «Interfaces»: `valor pdf-import <company> <candidates.json>`. Esta tarea pone las cuatro órdenes y engancha `gaps` y `fetch`.

Decisiones fuera de la spec:

1. **`valor pdf-import <company> <candidates.json>`**: lee el fichero (Task 3), comprueba que el PDF existe y que su `sha256` es el `report_id`, **comprueba que la página impresa de cada estado del informe es la del PDF** (`text.printed_page`; si no, `pdf_page_mismatch` para esa candidata, que va a la cuarentena con `check_failed = "page"`), copia el PDF a `<docs_dir>/pdf/<report_id>.pdf` y escribe su capa de texto con saltos de página `\f` como un `Document(kind="pdf")` (para que una cita de página la lea `citations._pages`), guarda informe y candidatas (Task 2), llama a `assemble` con los hechos ESEF de la empresa, y escribe las cifras (`replace_facts(..., Source.PDF, ...)`) y la cuarentena. **Crea la empresa** si no existe y el fichero trae `company` (id `pdf:<ISIN>`, `detail.source = "pdf"`, `chart_version`, `mapping_version`, `country`); si la empresa existe, `company` se ignora. Responde: `company_id`, `report` (`report_id`, `kind`, `fiscal_year`, `candidates`), `read`, `quarantined`, `unverified`, `years` (por año, el conteo de estados), `upgraded` (las cifras que cambiaron de estado por este informe), `quarantine` (`cid`, `check`, `why`) y `notes`.
2. **`valor pdf-locate <pdf> <printed-page>`** responde `{pdf_pages: [...], text_layer: bool}` para la skill (el índice dice «87»); **`valor pdf-rasterise <pdf> --pages 5-7 <carpeta>`** escribe `page-005.png`… (y se niega con `pages_not_empty` si la carpeta tiene algo, como `pdf-pages`), con el mismo `PAGE_DPI`.
3. **`valor pdf-recheck <company>`** vuelve a ensamblar con lo guardado (útil tras un `override` de etiqueta o un `fetch` ESEF); **`fetch` de una empresa ESEF lo hace al terminar** si la empresa tiene informes en PDF, y dice cuántas cifras cambiaron de estado.
4. **`gaps`** gana `pdf`: `{quarantine, unverified, single_year, label_not_mapped, source_counts}`; `accounts` lee por `_facts` y no cambia.
5. **Códigos de error** (los que `contract.toml` listará): `pdf_unreadable` (el PDF no abre), `pdf_hash_differs` (el `sha256` del fichero no es el `report_id`), `candidates_format`, `candidates_shape`, `candidates_duplicate_id`, `candidates_derived`, `candidates_months` y `candidates_year` (los de la Task 3, ahora códigos de la orden). Los de `printed` (`printed_dash`, `printed_unparseable`, `printed_separator`) y `pdf_page_mismatch` son de **candidata**: van a la cuarentena y no salen como error de la orden. Un escaneo tampoco es un error de la orden: se importa y todas sus candidatas van a la cuarentena con `text_lookup:no_text_layer`.

**Files:**
- Modify: `src/valor/cli.py` (`cmd_pdf_import`, `cmd_pdf_locate`, `cmd_pdf_rasterise`, `cmd_pdf_recheck`, `build_parser`, `cmd_gaps`, `_fetch_esef`), `src/valor/pipeline.py` si hace falta el directorio de documentos
- Create: `tests/test_pdf_cli.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `candidates.load`, `assemble.assemble`, `Store.*pdf*`, `text.locate`, `text.rasterise`, `labels.LabelTable`, `overrides_for`.
- Produces: las cuatro órdenes y la clave `pdf` de `gaps`; `cli.ERROR_CODES` ampliado.

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_pdf_cli.py`, por `main([...])` con un `VALOR_DATA_DIR` temporal y `acme_*`)

```python
def test_pdf_import_creates_a_pdf_only_company_from_the_header_and_reads_its_years(): ...   # id pdf:<ISIN>
def test_pdf_import_of_an_existing_company_ignores_the_company_header(): ...
def test_pdf_import_answers_what_was_read_quarantined_and_upgraded(): ...
def test_importing_report_n_plus_1_upgrades_the_figures_of_report_n_and_says_so(): ...      # `upgraded`
def test_importing_the_same_report_again_replaces_its_candidates(): ...
def test_pdf_import_refuses_a_pdf_whose_hash_is_not_the_file(): ...                          # pdf_hash_differs
def test_pdf_import_refuses_a_candidate_whose_printed_page_is_not_on_its_pdf_page(): ...      # Review Focus 3: a la cuarentena con check "page"
def test_pdf_import_stores_the_text_layer_with_page_breaks_so_a_citation_can_read_it(): ...
def test_a_scanned_report_imports_but_every_candidate_is_quarantined_no_text_layer(): ...
def test_pdf_locate_answers_the_pdf_pages_of_a_printed_page(): ...
def test_pdf_rasterise_writes_one_png_per_page_and_refuses_a_folder_with_files(): ...
def test_pdf_recheck_after_a_label_override_picks_the_override_up(): ...
def test_a_fetch_of_the_esef_company_rechecks_its_pdf_years(): ...                           # Review Focus 5
def test_gaps_lists_the_quarantine_the_unverified_years_and_the_single_years(): ...
def test_pdf_import_needs_no_network_and_no_sec_contact(): ...
def test_every_error_code_of_the_new_commands_is_in_the_error_vocabulary(): ...
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** las cuatro órdenes, el parser y `gaps` con las firmas de las Tasks anteriores. `pdf-import` y `pdf-recheck` usan `ctx.store.atomic()` para que un fallo a medias no deje cifras de PDF sin su cuarentena; para el hash usa `runfile.sha256_file`.

- [ ] **Step 4: Verlas pasar**, la suite entera, `ruff`.

- [ ] **Step 5: Mutación `p6-12`**: «un informe nuevo no vuelve a ensamblar los antiguos», «`fetch` ESEF no vuelve a comprobar el PDF», «un hash distinto se acepta» y «una página impresa distinta pasa». → 4 `KILLED`.

- [ ] **Step 6: Commit** `feat(cli): pdf-import, pdf-locate, pdf-rasterise and pdf-recheck`.

---

### Task 13: La skill aprende a importar un PDF

`SKILL.md` dice hoy «a company that is neither an SEC registrant nor an ESEF filer can only come in by PDF import, a later plan». La skill ahora sabe leer un informe, preparar las candidatas y reaccionar a la cuarentena. Todo lo que dice debe estar en el contrato y ser ejecutable en una sesión sin cabeza.

Decisiones fuera de la spec:

1. **Un nuevo `references/pdf.md`** con el procedimiento (índice → `pdf-locate` → `pdf-rasterise` → leer **solo los PNG** → escribir el fichero de candidatas con la herramienta de escritura → `pdf-import` → leer `quarantine` y `upgraded` → proponer overrides de etiqueta). `SKILL.md` lo enlaza desde el paso 1 y desde el 3.
2. **Qué importa y en qué orden** (reglas para la skill): primero el informe más reciente, después los anteriores hasta la historia que hay (un informe por año); los informes intermedios solo el último y el mismo periodo del año anterior; el folleto de un `carve_out` solo para los años que no están en un informe anual. Nunca se importa un PDF de una empresa que ya está completa por XBRL salvo para los huecos `note_only` y los años anteriores.
3. **Una candidata nunca trae `derived`** ni una fila «otros» calculada, y una raya no se manda como cero (se omite la candidata).
4. **La skill pregunta antes de nada a Josemi** si no encuentra el PDF en la web de relaciones con inversores (no hay otra fuente).
5. **Las reglas de permisos de la decisión 0009** aplican: sin heredoc, sin `VAR=` delante, una orden de menos de 4.000 caracteres. El fichero de candidatas lo escribe la herramienta `Write`; si el informe es muy largo, **un fichero por estado**, importando cada uno con `pdf-import` (la orden junta informe y candidatas por `report_id`).

**Files:**
- Create: `plugin/skills/value-analyst/references/pdf.md`, `tests/test_skill_pdf.py`
- Modify: `plugin/skills/value-analyst/SKILL.md`, `plugin/skills/value-analyst/contract.toml`, `tests/test_skill_contract.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: las órdenes y los códigos de la Task 12.
- Produces: `[commands.pdf-import]`, `[commands.pdf-locate]`, `[commands.pdf-rasterise]`, `[commands.pdf-recheck]` y `[commands.gaps].reads += ["pdf", "pdf.quarantine", ...]` en `contract.toml` (versión `2026.6`); `[findings.pdf-import]` (códigos de la cuarentena: `not_consolidated`, `text_lookup`, `identity`, `no_check`, `comparative`, `esef_overlap`, `scale`, `currency`, `page`, `label_not_mapped`, `printed`).

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_skill_pdf.py` y las ya existentes del contrato, que se ejecutan solas sobre las entradas nuevas)

```python
def test_every_pdf_command_of_the_skill_files_is_in_the_contract_and_in_the_parser(): ...
def test_no_command_of_the_pdf_guide_has_a_heredoc_an_assignment_in_front_or_4000_characters(): ...  # decisión 0009
def test_the_guide_tells_claude_to_read_only_the_page_images(): ...                                  # «pdf-rasterise»
def test_the_guide_names_every_quarantine_code_the_engine_can_give(): ...
def test_the_guide_never_asks_for_a_derived_row_or_a_dash_as_zero(): ...
def test_the_old_sentence_that_pdf_import_is_a_later_plan_is_gone(): ...
def test_skill_md_links_the_guide_from_step_1_and_step_3(): ...
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Escribir `references/pdf.md`, editar `SKILL.md` (pasos 1 y 3) y `contract.toml`.** Las reglas de la skill se derivan de las decisiones de este plan; no se repiten aquí.

- [ ] **Step 4: Verlas pasar**, `tests/test_skill_contract.py` entero, la suite entera y `ruff`.

- [ ] **Step 5: Mutación `p6-13`**: «la guía manda leer el PDF y no el PNG» y «un comando de la guía lleva `VALOR_DATA_DIR=` delante». → 2 `KILLED`.

- [ ] **Step 6: Commit** `feat(skill): importing a report from a PDF, with its guide and its contract`.

---

### Task 14: Los fallos sembrados de la spec, de punta a punta

Spec, «Testing»: «Seeded failures, each of which must be seen to reject». Cada prueba de las Tasks 6 a 9 prueba una pieza; esta lista las cruza **por la línea de órdenes** con PDF fabricados, y confirma que lo bueno pasa. Una puerta no vale hasta verla matar algo.

**Files:**
- Create: `tests/test_pdf_seeded.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `tests/pdf_support.py`, las órdenes de la Task 12, `spikes/make_trap_pdfs.py` (los seis PDF trampa de la decisión 0003).

- [ ] **Step 1: Escribir las pruebas, que ya deberían pasar** (cada una importa con `pdf-import`, lee `quarantine` y los estados con `accounts`/`gaps`, y hay su pareja buena)

```python
def test_an_unbalanced_statement_is_quarantined_and_the_fixed_one_passes(): ...
def test_a_comparative_mismatch_without_a_restatement_note_fails_comparative(): ...
def test_a_comparative_mismatch_with_a_cited_note_passes_as_restated(): ...              # R, original guardado
def test_an_esef_overlap_mismatch_leaves_the_pdf_years_unverified(): ...
def test_thousands_for_millions_is_caught_by_the_identity_and_by_check_4(): ...
def test_two_lines_swapped_in_a_subtotal_are_caught_even_when_repeated_in_report_n_plus_1(): ...
def test_a_value_not_on_the_cited_page_fails_the_text_lookup(): ...
def test_a_derived_other_line_is_refused(): ...
def test_an_unmapped_label_is_unverified_label_not_mapped(): ...
def test_a_latest_year_without_report_n_plus_1_is_pdf_single_and_the_ficha_lists_it(): ...
def test_a_candidate_from_the_parent_statements_of_a_report_that_has_both_is_not_consolidated(): ...
def test_a_toc_page_number_with_a_front_matter_offset_maps_to_the_right_pdf_page(): ...
def test_a_label_override_is_a_mandatory_question_of_the_interrogation(): ...               # la spec: «each override appears as an interrogation question»; interrogation.mandatory_items
def test_a_removed_label_override_puts_its_figures_back_to_label_not_mapped(): ...
def test_every_figure_using_a_label_override_carries_the_mark_J(): ...
@pytest.mark.parametrize("trap", ["digits", "sign", "columns", "scale", "missing_line"])
def test_the_five_trap_pdfs_of_decision_0003_are_rejected_by_the_text_lookup_or_the_identity(trap): ...
def test_the_control_trap_pdf_passes(): ...
def test_a_scanned_report_is_never_pdf_checked_whatever_claude_read(): ...                   # Review Focus 4
```

- [ ] **Step 2: Correrlas.** Las que fallen señalan un hueco de las Tasks 6 a 12: se corrige allí, con su prueba, y se anota en la decisión 0011.

- [ ] **Step 3: Mutación `p6-14`**: una por cada fallo sembrado cuyo detector no tenga ya su fila (se escribe una fila por detector y se comprueba con `mutate.py` que **la prueba de esta tarea la mata**: `tests = ["tests/test_pdf_seeded.py"]`); al menos «el desfase del índice no se aplica», «la cuarentena no mira `restatement_page`» y «la comprobación 3 no se corre». → todas `KILLED`.

- [ ] **Step 4: Commit** `test(pdf): the seeded failures of the spec, end to end`.

---

### Task 15: Las pruebas doradas, la decisión 0011 y la documentación

**Necesita la Task 1 (los extractos congelados).** El paso 1 (siembra de etiquetas) y el 3 (cifras comprobadas a mano) los hace una persona con los PDF delante.

Decisiones fuera de la spec:

1. **Puerta propia**: `VALOR_REQUIRE_PDF_GOLDEN=1`; sin ella las pruebas se saltan si falta un extracto, y con ella un extracto que falta falla.
2. **Ninguna cifra escrita de memoria**: cada fila de `tests/golden/pdf/SOURCES.md` (empresa, línea, año, valor, informe, página impresa, fila impresa) la comprueba una persona; un desacuerdo con el motor es un hallazgo, nunca se cambia la fila (como en `tests/golden/esef/SOURCES.md`).
3. **Pluxee**: solo el mecanismo `carve_out` (flag, mark, comprobación 2 con el comparativo del primer informe independiente); la cuenta completa y la comparación con el análisis de Josemi son del Plan 7, y esta tarea **no abre ningún análisis de Josemi**.

**Files:**
- Create: `tests/test_pdf_import_golden.py`, `tests/golden/pdf/SOURCES.md`
- Modify: `src/valor/data/labels_pdf.toml` (la siembra con las etiquetas reales), `docs/decisions/0011-pdf-import.md`, `README.md` («Known limits of plan 6»), `docs/PENDIENTES.md`, `tools/mutations.toml`

**Interfaces:**
- Consumes: los extractos y `SOURCES.toml` de la Task 1; `pdf-import`, `fetch`/`accounts` sobre las cachés doradas ESEF de Inditex, Diageo y Unilever (`tests/golden/esef/*`).

- [ ] **Step 1: [red] Sembrar la tabla de etiquetas con las etiquetas reales.** Para cada extracto, leer en las páginas de estados cada etiqueta de fila (inglés, español de Inditex, Nestlé) y añadir a `labels_pdf.toml` la entrada propia de la empresa que la genérica no cubre (con `sign`). Esperado: `valor pdf-import` de cada extracto deja **ninguna** etiqueta sin mapear en las líneas que se comprueban a mano; las que quedan se listan en la decisión 0011.

- [ ] **Step 2: Escribir `tests/test_pdf_import_golden.py`** (se salta sin extractos; con la puerta, falla):

```python
def test_inditex_pre_esef_years_read_from_the_pdf_and_overlap_the_first_esef_comparative(): ...  # check 3 pasa o es un hallazgo
def test_inditex_note_only_lines_are_filled_from_the_pdf_with_their_checks(): ...                 # dep_ppe, lease_interest de 2024 y 2025
def test_diageo_note_only_lines_are_filled_and_its_margins_basis_is_unchanged(): ...              # ebit_margin 2025 igual que antes: la pregunta de Josemi sigue abierta
def test_unilever_2025_warns_about_discontinued_operations(): ...                                 # Task 11 sobre datos reales
def test_nestle_years_are_pdf_checked_partial_and_the_latest_is_pdf_single(): ...
def test_the_pluxee_prospectus_years_are_carve_out_and_check_2_uses_the_first_standalone_comparative(): ...
def test_the_metrics_the_note_only_lines_left_unknown_are_measured_again(): ...                   # imprime la tabla de la decisión 0010, ahora con PDF
def test_the_hand_checked_figures_are_the_engines(): ...                                          # SOURCES.md, al menos 8 filas por empresa
```

- [ ] **Step 3: [red] Comprobar a mano**: por empresa, las líneas de la tabla de la decisión 0010 (`revenue`, `ebit`, `net_profit_attrib`, `total_assets`, `total_equity`, `cfo`, `capex_ppe` y cada línea `note_only` que el PDF aporta) contra el PDF **original** completo, con su página impresa y su fila; escribir las filas de `SOURCES.md`.

- [ ] **Step 4: Documentar.** `docs/decisions/0011-pdf-import.md` (creada en la Task 1): «Question», «Decision» (las 12 decisiones del plan), «Where the archives are», «The text layer», «Measured»: la tabla de métricas desconocidas por `note_only` de la decisión 0010, con la columna nueva «ahora» (valor o por qué sigue sin valor), y los hallazgos con su prueba. `README.md`: «Known limits of plan 6» (sin OCR; una página sin capa no pasa; el límite de la comprobación 3 «por diseño»; Diageo abierto) y quitar «las líneas `note_only`» de los límites del Plan 5 si ya entran. `docs/PENDIENTES.md`: marcar el Plan 6 como hecho con su fecha y dejar la pregunta de Diageo para Josemi.

- [ ] **Step 5: La suite entera con las tres puertas y `ruff`**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Esperado: ningún `failed`; `ruff` sin salida.

- [ ] **Step 6: Todas las filas de mutación del plan**

```bash
VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p6-1
```

(y `p6-2` a `p6-15`, una a una; `p6-15` son las filas de los datos reales: «la tabla de etiquetas de una empresa se aplica a otra» y «el desfase de página no se aplica», con `tests = ["tests/test_pdf_import_golden.py"]`). Esperado: todas `KILLED`; ninguna `SURVIVED` ni `BROKEN`.

- [ ] **Step 7: Commit**

```bash
git add tests/test_pdf_import_golden.py tests/golden/pdf/SOURCES.md src/valor/data/labels_pdf.toml docs/decisions/0011-pdf-import.md README.md docs/PENDIENTES.md tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test(golden): PDF import on the frozen extracts, hand-checked, and decision 0011" -m "$TRAILERS"
```

---

## Lo que este plan deja fuera, y quién lo recoge

| Pendiente | Quién lo recoge |
|---|---|
| Pluxee de punta a punta (sus fondos de clientes, el cierre en agosto, la capitalización y el recuento de acciones que ESEF no da) y la comparación a ciegas con el análisis de Josemi. | Plan 7 |
| El servidor MCP de solo lectura (sin `pdf-import`). | Plan 7 |
| OCR de un escaneo. Una página sin capa de texto no pasa la comprobación 0 por diseño de la spec. | Nadie por ahora (Josemi decide si la capa de texto de un archivo viejo merece un OCR propio) |
| Las ventas netas frente a brutas de Diageo y todo margen sobre otra base. | Josemi (pregunta abierta arriba) |
| Un PDF con la cuenta de resultados en dos tablas distintas por columna (un informe de dos columnas por página). | El primero que aparezca; hoy da `column_unknown` y cuarentena, nunca una cifra |
| Informes intermedios de los emisores de la SEC de 20-F (los 6-K). | Un plan de la SEC; el PDF de este plan los lee (`kind = interim`) pero `fetch` no los descubre |
| Descubrimiento automático del PDF de una empresa en su web de relaciones con inversores. | Nadie: lo hace la skill con búsqueda web y Josemi si no se encuentra |
| Financieras (bancos suizos en PDF). | La skill, al leer el negocio (paso 1), y la fase 3 |
| Cambiar de moneda dentro de una serie (conversión). | Nadie: nunca se convierte |

## Autorrevisión

**1. Cobertura de la spec.**

| Spec | Tarea |
|---|---|
| Comprobación 0b (consolidado, marcadores por idioma, matriz sola) | 6 |
| Comprobación 0 (fila y columna en la capa de texto; un escaneo no pasa) | 4, 6 |
| El índice y el desfase entre página impresa y del PDF | 4, 12, 13 |
| Comprobación 1 (identidades, tolerancia, subtotal derivado, líneas sin identidad con comprobación cruzada) | 7 |
| Comprobación 2 (comparativo, reexpresión citada, estado reexpresado que cuadra) | 8 |
| Comprobación 3 (solapamiento con ESEF, el diseño, «avala un solo año») | 9, 10 |
| Comprobación 4 (escala y moneda) | 8 |
| `pdf_checked`, `pdf_checked_partial`, `pdf_single` y su subida con el informe N+1 | 9 |
| Cuarentena y `unverified:pdf_check_failed:<cuál>` | 2, 9, 12 |
| Tabla de etiquetas de filas, `label_not_mapped`, overrides de etiqueta con J e interrogadas | 5, 9, 14 |
| Años cortos, `carve_out` con su marca, su comprobación 2 con el primer informe independiente | 9, 10, 15 |
| Informes intermedios en PDF (`interim`, nunca anualizados, comprobación 2 del año anterior, `pdf_single`) | 9, 10 |
| Marcas P, P½, P¹ y la leyenda | 10 |
| Actividades interrumpidas (suceso de base) | 11 (como aviso: decisión 11) |
| Estados nulos con motivo; nada rellena un hueco | 3, 7, 9 |
| `valor pdf-import <company> <candidates.json>` | 12 |
| `note_only` desde las notas (decisión 0010, ruling de Josemi) | 7, 10, 15 |
| Fallos sembrados de PDF de la spec (todos los de la lista) | 6 a 9, 14 |
| `rasterise` y los seis PDF trampa (decisión 0003) | 4, 12, 14 |
| Dónde está el archivo de PDF de cada empresa y si tiene capa de texto | 1 |
| La skill y su contrato; permisos de sesión sin cabeza (decisión 0009) | 13 |

Los puntos de la spec sin tarea propia están en «Lo que este plan deja fuera»: la prueba final de Pluxee, el servidor MCP y la comparación a ciegas son del Plan 7; «Expected effort» (cuántos informes hay que leer) no es código.

**2. Nombres entre tareas.** `Verdict`, `Reading`, `checks.*` (6 y 8) → 9; `identities.covering` y `Coverage` (7) → 8 y 9; `LabelTable.lookup` y `Mapped` (5) → 9; `PdfReport` y los métodos `pdf_*` (2) → 9 y 12; `ReportHeader`, `Candidate`, `load` (3) → 6 a 9 y 12; `assemble.assemble` y `Assembled` (9) → 12; `merge.merge_pdf` y `NOTE_ONLY_FROM_PDF` (10) → 12 y 15; `discontinued.years` (11) → 15; `text.locate`, `text.printed_page`, `text.rasterise` (4) → 12; `pdf_support.acme_statements` y `acme_candidates` (4) → 6 a 9, 12 y 14. Los códigos de error de la Task 12 son los de `contract.toml` de la Task 13.

**3. Paso a paso.** Ningún paso dice «escribe las pruebas» sin sus nombres y sus aserciones, ni deja un nombre sin definir; los pasos de código llevan su firma y su archivo, y el cuerpo solo donde la firma y las pruebas no lo determinan. Las filas de mutación `p6-N` se escriben **con el código ya escrito** (su `old` es un texto copiado del código, exactamente una vez) y se corren con `tools/mutate.py`; este plan nombra qué error siembra cada una.

**4. Review Focus.** Las siete entradas tienen su prueba con nombre exacto en la tarea que posee el código, y cada una una fila de mutación.

**5. Proporción.** Quince tareas para una spec que pide seis comprobaciones, una tabla, tres estados, tres variantes de informe (anual, folleto, intermedio) y una unión con las fuentes XBRL; el plan va más corto que el Plan 5 porque da firmas, nombres de prueba y aserciones, no el código de los cuerpos.
