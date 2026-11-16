# value-analyst — Plan 6: importación de PDF

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que el motor lea cuentas de un informe anual, un folleto o un informe intermedio en PDF con las comprobaciones de la spec (consolidado, búsqueda en la capa de texto, identidades, columna comparativa, solapamiento con ESEF, continuidad de escala y moneda), las guarde con su estado (`pdf_checked`, `pdf_checked_partial`, `pdf_single`) o las deje en cuarentena, y las ponga en el análisis donde la spec lo permite: los años anteriores a ESEF, las empresas suizas sin 20-F, los años escindidos (`carve_out`), los informes intermedios de la UE y las líneas `note_only` de los años ESEF.

**Architecture:** Un subpaquete nuevo, `valor.pdf` (`printed.py` el número tal como se imprime, `candidates.py` el fichero de candidatos, `text.py` la capa de texto, `labels.py` la tabla de etiquetas, `checks.py` las comprobaciones 0b, 0, 2 y 4, `identities.py` la 1, `assemble.py` la 3 y los estados, `merge.py` la unión con la fuente primaria). Las candidatas se **guardan** y las cifras se **recalculan** de ellas en cada importación: las comprobaciones 2 y 3 cruzan informes, y un estado calculado de forma incremental se quedaría viejo. La skill lee solo PNG de las páginas (decisión 0003); el motor busca en la capa de texto, que es su lectura independiente. Cinco órdenes nuevas (`pdf-fetch`, `pdf-locate`, `pdf-rasterise`, `pdf-import`, `pdf-recheck`); `gaps` y la Ficha enseñan la cuarentena y los años por fuente.

**Tech Stack:** el de los Planes 1 a 5 (Python >= 3.11, SQLite, PyMuPDF, `pytest`, `ruff`; `reportlab` y `pillow` ya están en `dev` y fabrican los PDF de prueba). Ninguna dependencia nueva; **`poppler-utils` deja de ser prerrequisito** (decisión 3 abajo).

**Spec:** `docs/superpowers/specs/2026-10-21-value-analyst-design.md`: «PDF import and the checks» (comprobaciones 0b, 0, 1, 2, 3, 4, estados, años cortos y `carve_out`), «Provenance, status and flags», «Store» (cuarentena), «Normaliser» (la tabla de etiquetas de filas), «Latest period» (informes intermedios en PDF), «Accounting-basis events» (actividades interrumpidas), «Marks», «Interfaces» (`pdf-import`), «Testing» (los fallos sembrados de PDF) y «Open points» (dónde está el archivo de PDF de cada empresa de prueba; si la lectura de Claude comparte la capa de texto). **Base:** `main` en `18c8e34` (Planes 1 a 5 y la Task 18 del Plan 4 fusionados): **5663 pruebas** recogidas (`.venv/bin/python -m pytest -q -p no:cacheprovider --collect-only`).

**Lo que este plan no hace.** No hace el servidor MCP ni la prueba final de Pluxee (Plan 7; el servidor no expone `pdf-import`: «Hermes never imports PDFs»). **No lee ni busca ningún análisis de Pluxee escrito por Josemi, ni nadie que ejecute este plan puede hacerlo**; el caso `carve_out` usa solo el folleto público y los informes anuales públicos de Pluxee, y su prueba de punta a punta es del Plan 7. No hace OCR: una página sin capa de texto no pasa la comprobación 0 (la spec lo dice). No cambia la base de los márgenes (Diageo: ver «Para Josemi»). «Lo que este plan deja fuera, y quién lo recoge» está al final.

**Pasos que necesitan red o la máquina de Josemi.** Solo la Task 2 y el paso final de la Task 18 (**[red]**): descargar los PDF públicos, congelar sus extractos y comprobar a mano sus cifras. Las demás tareas (la 1, la 3 a la 17) no usan ningún PDF real ni la red: corren con los PDF que fabrica `tests/pdf_support.py` y un transporte falso, y se pueden hacer antes de que la Task 2 termine.

## Prerrequisitos (los pone una persona, no el plan)

1. Planes 1 a 5 fusionados (`main` en `18c8e34`) y el paquete instalado: `.venv/bin/pip install -q -e ".[dev]"`. Ninguna tarea cambia `pyproject.toml`: los ficheros de datos nuevos (`data/labels_pdf.toml`, `data/pdf_checks.toml`, `data/pdf_markers.toml`) los cubre `data/*.toml` de `package-data`, y `valor.pdf` lo encuentra `packages.find`.
2. **Solo la Task 2 y el paso final de la Task 18, con red** (la máquina de Josemi o la del controlador): acceso a las páginas de relaciones con inversores de Inditex, Diageo, Unilever, Nestlé y Pluxee; leer ese día los términos de uso de cada web y copiarlos en `--terms`. Unilever rechaza las descargas automáticas con un 403 (decisión 0010): ese PDF lo baja Josemi a mano con su navegador y lo deja en la carpeta que dice la Task 2; **no se esquiva el 403**.
3. **Ninguna tarea salvo la 2 (y el paso final de la 18) abre `~/.config/valor/config.toml` ni usa la red.** Las pruebas siguen bajo el bloqueo de `tests/conftest.py`.

## Global Constraints

Todas las tareas las cumplen implícitamente; las de los Planes 1 a 5 siguen vigentes (procedencia en cada cifra, `Decimal` siempre, **nada rellena un hueco con una estimación** y nada se deriva de otras líneas salvo una identidad contable registrada, modo `offline`, pruebas sin red, JSON por stdout con códigos de salida 0, 1, 2 y 3, una `override` visible y sin aprobación previa, el contacto de la SEC no sale en ningún mensaje, el informe no da precio objetivo ni veredicto, commits con la dirección noreply de GitHub y los trailers del encargo, nunca `git push` ni abrir PR). Los `git commit` de las tareas llevan `-m "$TRAILERS"`: cada sesión define antes `TRAILERS` con las dos líneas de su encargo. Este plan añade, con las palabras de la spec:

- **«I don't know» antes que una cifra inventada, también en PDF.** Una cifra que no pasa una comprobación va a la cuarentena y su año sale `unverified` con `pdf_check_failed:<cuál>`; ninguna ruta de código la usa en una métrica. Una etiqueta que la tabla no conoce da `unverified:label_not_mapped`: una fila de la cuarentena (no hay línea que ponerle) y una entrada de `gaps`, nunca un hecho con una línea inventada.
- **Solo las cuentas consolidadas** (comprobación 0b): marcador de consolidado por idioma en el encabezado, y ninguno de matriz sola; si no, `pdf_check_failed:not_consolidated`.
- **La búsqueda en la capa de texto es de la fila y de la columna citadas** (comprobación 0): un valor que está en la página pero en otra fila u otra columna es `pdf_check_failed:text_lookup`; una página sin capa de texto no puede pasarla.
- **Identidades con tolerancia de una unidad del último dígito impreso por línea sumada** (comprobación 1; la unidad sale de los decimales impresos y la escala que declara el informe, nunca de `numbers.unit_of`, que la adivina por los ceros finales); un subtotal que solo cuadra porque una línea se derivó no cuenta; **una línea sin identidad ni comprobación cruzada no puede ser `pdf_checked`**.
- **Año N en el informe N y como comparativo en el N+1** (comprobación 2): una discrepancia es una reexpresión **solo si** la candidata cita la página del informe N+1 que la declara y el estado reexpresado entero cuadra; si no, `pdf_check_failed:comparative`.
- **Estados** (`Status`): `pdf_checked` pasa 0b, 0, 1, 2, 3 y 4; `pdf_checked_partial` (empresa suiza) pasa 0b, 0, 1, 2 y 4; `pdf_single` (sin informe N+1 todavía) pasa 0b, 0, 1 y 4 y sube cuando llega el N+1 y la 2 pasa. **Una cifra a la que la comprobación 3 no pudo mirar** (una línea que el ESEF no etiqueta, un año de otro diseño, un año que el ESEF informa por su cuenta) **no es `pdf_checked`**: es `pdf_checked_partial` con `detail.esef_overlap` diciendo por qué. El PDF nunca importa cifras desde una conversación de Hermes.
- **Años cortos**: el informe dice cuántos años hay y no rellena; un año anterior a la cotización solo viene del folleto, con `carve_out`, con su marca, y su comprobación 2 es el comparativo del primer informe independiente.
- **Intermedios**: `interim`, nunca en la serie de 10 años ni en sus medias, nunca anualizados; su comprobación 2 es el informe del mismo periodo del año anterior (`pdf_single` hasta que existe); un intermedio que pasa la 2 es `pdf_checked_partial` y no pasa de ahí (no tiene comprobación 3: **un intermedio solo se avala por su comparativo del año anterior**, y la Ficha lo dice); sus flujos llevan `period_start`, que es lo que `latest` y la identidad de caja necesitan.
- **Etiqueta → línea por tabla, no por Claude**: tabla de filas (empresa, etiqueta impresa, idioma, línea, periodos) sembrada de las empresas de prueba y ampliada por la misma vía que las overrides (las aplica la skill, con J, y cada una es una pregunta obligatoria del interrogatorio).
- **La skill lee solo PNG** (decisión 0003) y los comandos que ejecuta pasan `Bash(valor:*)` en una sesión sin cabeza (decisión 0009): sin heredoc, sin `VAR=` delante, cada orden de menos de 4.000 caracteres; el fichero de candidatas (uno por informe) lo escribe con la herramienta de escritura, no con `echo`; el PDF llega al disco con `valor pdf-fetch`, o lo deja Josemi.
- **Las comprobaciones de los Planes 3 a 5 no se debilitan** (`check-note`, `check-pdf`, `check-delivery`, el interrogatorio, `official_inconsistent`, `note_only`, la precedencia entre fuentes). Una cifra XBRL con valor nunca se sustituye por una de PDF: el PDF solo da los años que la primaria no tiene y rellena huecos (el `note_only` y las líneas que un año de solo comparativo no etiqueta; decisión 2).
- **Pluxee**: solo documentos públicos (folleto, informes anuales); nada de sus análisis de Josemi.

## Decisiones fuera de la spec (o que la precisan)

Cada tarea detalla las suyas; estas son las que cambian algo que el lector podría dar por hecho.

1. **Las candidatas se guardan; las cifras se recalculan** (Tasks 3 y 11). `pdf_candidate` es la entrada (un informe sustituye por entero las suyas al reimportarse), `fact` con fuente `pdf` y `pdf_quarantine` son derivados que `assemble` sustituye en cada `pdf-import`, `pdf-recheck` y `fetch` ESEF. Sin esto, un `fetch` ESEF nuevo (que cambia el comparativo de la comprobación 3) o la llegada del informe N+1 dejarían estados viejos.
2. **El PDF es una fuente más de la misma empresa**, no una empresa enlazada (contra la decisión 4 del Plan 5, que ligó dos empresas porque cada fuente tiene su `fetch` y sus overrides; el PDF no tiene `fetch`, y sus overrides son de etiqueta). Una empresa ESEF o de la SEC con años en PDF guarda las cifras con `source = pdf` bajo su mismo `company_id`; una empresa solo en PDF (suiza sin 20-F) es `pdf:<ISIN>` con `detail.source = "pdf"`. **El PDF solo aporta**: (a) los años que la fuente primaria no informa, de un año entero y nunca línea a línea, en la misma moneda (en otra se dejan fuera y se dice, nunca se convierte); (b) **el hueco `note_only`** de un año que la fuente primaria sí informa, siempre que la cifra pase sus comprobaciones. (b) es la **ruling de Josemi por omisión** («las líneas `note_only` entran en el Plan 6; Josemi puede decir que no»): una constante, `NOTE_ONLY_FROM_PDF = True` en `valor/pdf/merge.py`, con su prueba; ponerla a `False` la apaga entera. Un año que la primaria tiene solo como comparativo de un informe posterior (el primer ESEF de Inditex es el FY2020, así que su 2019) **no es suyo** (`own_years`, como en `precedence.merge`) y **conserva sus cifras ESEF**: la regla de arriba manda, una cifra XBRL con valor no se sustituye ni aunque la comprobación 3 falle en esa línea (la cifra de PDF queda `unverified` y el ESEF se queda). El PDF solo rellena, línea a línea, las que ese año **no tiene** (las que su comparativo no etiqueta, `no_filing_for_year`: un comparativo etiqueta menos que un informe propio) y sirve a la comprobación 3. Es una decisión de este plan: la spec no distingue.
3. **La comprobación 0 lee la capa de texto con PyMuPDF** (palabras con coordenadas), no con `pdftotext -layout`: la columna se localiza por la posición x del encabezado, que `-layout` solo da en caracteres; el motor ya depende de PyMuPDF. La independencia que importa (la lectura del motor no es la de Claude, que ve el PNG) no cambia. La Task 5 lo escribe en la decisión 0011. Una cifra que el informe imprime con espacio de miles (Nestlé, los informes franceses) sale de PyMuPDF como varias palabras (`91` y `354`): `text.figures` las junta (Task 5).
4. **El número se imprime en un formato que declara el informe** (`decimal`, `thousands`, `negative`), nunca se adivina (`1.234` es 1234 en español y 1,234 en inglés). **Una raya o un guion en una fila no es una cifra** (`printed_dash`): jamás un cero (la lección del capex cero de la decisión 0009). Como separador de miles, `" "` vale para el espacio, el duro U+00A0, el fino U+2009 y el estrecho U+202F, y `'` y `’` (Suiza) son uno.
5. **Una tabla de la página es una identidad más** (Task 8): la skill agrupa las filas de una sección con su subtotal (`table`, `role = part | total`, `in_total = +1 | -1`) y el motor suma. Es la forma de dar identidad al EBIT, al subtotal del activo corriente o al total de una nota (D&A, PP&E bruto); las identidades del plan de cuentas corren además sobre las líneas leídas, con un **evaluador propio y estricto** sobre los datos de `integrity.identities`: `check_integrity` no se usa, porque trae las holguras del XBRL (`bridgeable`, `additive_parts`, `alternative_parts`, `assumed_zero`, las combinaciones de otros valores) y calcula la tolerancia con `unit_of`. Corren también sobre la columna comparativa del mismo informe (la caja inicial). Nunca se deriva una fila «otros» para que cuadre: una candidata `derived: true` se rechaza.
6. **Comprobaciones cruzadas y su tolerancia, elegidas aquí** (la spec dice «dentro de una tolerancia fijada»): BPA ≈ beneficio atribuible / acciones medias, con la mayor de dos holguras, el 1 % o media unidad del último dígito impreso del BPA; dividendos pagados del año N ≈ (DPS declarado por N−1, más el dividendo a cuenta de N si el informe lo da) × acciones medias de N, 5 %. **Este segundo cruce solo avisa**: un fallo se anota en `detail.cross_check_flag` y nunca manda una línea a la cuarentena ni quita la cobertura que le da otra identidad (el DPS «de N» es el declarado por N y la caja de N paga sobre todo el de N−1: comparar el mismo año daría falsas cuarentenas). Si pasa, cubre `dps` y `dividends_paid`; si no, `dps` queda sin cobertura (`no_check`: la spec lo exige) y `dividends_paid` sigue cubierta por la tabla de la financiación. Viven en `data/pdf_checks.toml` con su razón; Josemi puede cambiarlas.
7. **Disposición de las comprobaciones 2 y 3** (la spec deja la mecánica al plan): (2) cada lectura de un año se empareja con la del mismo año en el informe siguiente, por línea; una línea que el informe N+1 no repite no tiene comprobación 2 y queda `pdf_single` con el motivo en el detalle. (3) compara, línea a línea, el último año anterior a ESEF leído en PDF con el comparativo que el primer informe ESEF etiqueta para ese año; un fallo deja `unverified` los años en PDF que **imprimen esa línea con la misma etiqueta normalizada en la misma sección** (el «diseño» de la spec); si el diseño no se puede distinguir (la etiqueta no está), todos. Una pasada avala directamente un solo año, y la Ficha lo dice.
8. **Una empresa de la UE sin ningún informe ESEF guardado no tiene comprobación 3 que pasar**: sus años quedan `pdf_checked_partial`, con `detail.esef_overlap = "no_esef_report"`. La spec lo dice de las suizas; extenderlo es lo conservador.
9. **Intermedios**: un informe `kind = interim` trae su columna actual (trimestre o acumulado) y su comparativa (el mismo periodo del año anterior); sus cifras se guardan con `flags = (interim,)` y `detail = {months, filed (= published), form: "pdf-interim", fiscal_year}`, que es lo que `latest` lee de un 10-Q. Los flujos llevan `period_start` (impreso en el informe, no calculado: hay años de 52 o 53 semanas) y los saldos `None`, como en un 10-Q: sin `period_start`, `latest` no ve el flujo y la identidad de caja no empareja el periodo anterior. La comprobación 2 sigue la spec: la columna comparativa del informe contra la actual del informe del mismo periodo del año anterior (una pareja que cuadra da la 2 a las lecturas actuales de **los dos** informes); sin ese informe, `pdf_single`. Un intermedio que pasa la 2 es `pdf_checked_partial` (`detail.esef_overlap = "not_applicable_interim"`: un intermedio no tiene comprobación 3). **Es el tope literal de la spec y lo mantiene este plan**: un intermedio solo se avala por su comparativo del año anterior (comprobación 2), nunca por el solapamiento con ESEF, así que ninguna cifra intermedia llega a `pdf_checked`, ni con los dos informes a la vista; la Ficha lo dice (Task 12). Las claves de veredicto son `(línea, period_end, months)`, y el hecho se distingue del anual por su `period_start`. Solo 3, 6, 9 o 12 meses.
10. **Marcas** (Task 12): `P` (`pdf_checked`), `P½` (`pdf_checked_partial`), `P¹` (`pdf_single`) tras `Q`, y `C` (`carve_out`) tras `M`; la spec nombra las tres primeras y pide «su propia nota de marca» para el `carve_out`, la letra es de este plan.
11. **Actividades interrumpidas: un aviso, no un suceso de base** (Task 13). Los sucesos de base (`basis_events`) son cambios permanentes con un primer año; unas actividades interrumpidas afectan a un año. El motor avisa de cada año con `discontinued_ops` distinto de cero y sin valor perdido: «ingresos, EBIT y capex son de actividades continuadas; el beneficio neto y la caja pueden incluir las interrumpidas».
12. **Las empresas de prueba** (Task 2): Inditex (años anteriores a ESEF y `note_only`), Diageo (`note_only` y la pregunta de las ventas netas), Unilever (`note_only` y actividades interrumpidas; el PDF lo baja Josemi), Nestlé (suiza, `pdf_checked_partial`) y, solo para el mecanismo `carve_out`, las páginas de cuentas combinadas del folleto público de Pluxee y su primer informe anual. Cada PDF se **recorta** a las páginas que se prueban (más la tabla de contenidos y dos páginas con el número impreso) y se guarda con su `sha256` original; un informe entero no entra en el repositorio.
13. **Lo que la comprobación 3 no pudo mirar no es `pdf_checked`** (Task 11). La spec dice que `pdf_checked` pasa de la 0 a la 4. Una cifra a la que la 3 no miró (línea que el ESEF no etiqueta en el comparativo, año cuyo diseño no es el de una pasada, año que el ESEF informa por su cuenta: el relleno `note_only`) queda `pdf_checked_partial` con `detail.esef_overlap` en `not_compared`, `other_layout` o `esef_year`, y la Ficha lo cuenta aparte. Solo un `ties_to` contra la cifra oficial ESEF del mismo año que cuadra hace de comprobación 3 (`tied_to_official`).
14. **Una etiqueta sin mapear no es un hecho** (Task 11): no hay `line_item` que ponerle y `fact_key` chocaría con la siguiente; va a `pdf_quarantine` (`line_item` nulo, `check_failed = "label_not_mapped"`) y a `gaps.pdf.label_not_mapped`, donde la skill la ve y propone la override. **Lo que se repite dentro de un informe** (el beneficio del año en la cuenta de resultados y en el estado de flujos; la D&A en el estado y en su nota) se agrupa por (línea, periodo, informe): si coincide, es una cifra con la otra en `detail.also_read` y cuenta como comprobación cruzada; si discrepa, `unverified:pdf_check_failed:duplicate_disagrees`.
15. **El fichero de candidatas es un informe entero, con su `sha256` y las fechas de sus columnas** (Task 4). `report.sha256` lo copia la skill de la respuesta de `pdf-fetch` o `pdf-rasterise` y `pdf-import` lo compara con el fichero (la versión corregida que sustituye a la rasterizada no pasa); `period_start` y `comparative` los imprime el informe. Se escribe con `Write` (el límite de 4.000 caracteres es de las órdenes de Bash, no de `Write`); reimportar un informe sustituye sus candidatas y nunca las de otro.
16. **El PDF llega al disco con una orden del motor** (Tasks 1 y 14): `valor pdf-fetch <url>` lo guarda en el almacén con su `sha256`, con el `User-Agent` web de `valor snapshot` (nunca el contacto de la SEC) y un tope de tamaño; si la web lo rechaza (403), la skill se detiene y pide el fichero a Josemi. No se esquiva un 403.
17. **Versiones de lo derivado** (Task 15): las cifras de PDF se derivan del plan de cuentas, del mapeo **y de la tabla de etiquetas**. `pdf-recheck` anota las tres versiones en `detail.pdf` de la empresa; `_analysable` dice `stale_data: run valor pdf-recheck` cuando cambian; las overrides de etiqueta mandan a `pdf-recheck`, no a `fetch`. Los efectos de una override de etiqueta se cuentan también sobre las cifras de PDF en `gaps` y en el informe del `fetch` ESEF.
18. **`pdf-rasterise` usa su propio DPI, 200** (`pdf-pages` usa 110, pensado para revisar cuarenta páginas): una cifra de 7 u 8 puntos se lee con él. La Task 18 lo comprueba contra los PDF reales.
19. **Las líneas derivadas también en los años de PDF** (Tasks 10 y 11). La spec no las excluye y el motor ya las sabe hacer: `derive` corre sobre las cifras de PDF con las mismas reglas que sobre las de ESEF y la SEC, las de los arreglos 6840d26 y cd31e86 incluidas (la derivada sustituye el marcador sin periodo de su cierre y deja **una** fila por línea y periodo; un hueco que no es «no etiquetada» no se rellena a solas). `derive.USABLE` admite los tres estados de PDF con valor y la derivada toma el **más débil** de sus entradas (`calc.STRENGTH`) con la nota «derivada»: una entrada `pdf_checked_partial` o `pdf_single` la hace igual de débil, y una entrada en cuarentena rechaza la derivación en lugar de contar cero. Corre después de la comprobación 1 y no es una lectura, así que nunca avala una identidad.
20. **La identidad de caja sigue la forma que declara el informe** (Tasks 4, 8, 11, 12 y 16). Los mapeos IFRS y de la SEC guardan `net_change_cash` **después** del efecto del tipo de cambio (`net_change_cash_includes_fx = true` en los dos), pero el estado de flujos IFRS suele imprimir el aumento neto **antes** del efecto y después el efectivo final, que es la forma de la spec («opening cash + net change + FX effect = closing cash»). La cabecera del informe lleva `net_change_includes_fx` (`false` por defecto: la forma de la spec) y el evaluador de la Task 8 aplica **solo** esa, nunca prueba las dos: una declaración equivocada falla las identidades de caja y la cuarentena lo dice. **La cifra se guarda en la forma del mapeo (después del efecto del cambio), no como se imprime**: si el informe declara `false` y el mapeo dice `true`, `assemble` guarda `net_change_cash` impreso + `fx_effect` del mismo informe y año, con `detail.as_printed` (lo impreso) y `detail.net_change_includes_fx`. Así la comprobación 3 es una comparación directa con el ESEF, `latest.check_period` (que llama a `check_integrity` con el mapeo de la empresa y exige `cambio neto = CFO + CFI + CFF + FX`) no da un `cf_net_change: fail` falso a un semestre que cuadra, y la fila «Variación neta de la caja» de la tabla de cuentas tiene una sola definición en todos los años. Si no hay `fx_effect` leído y con valor, la cifra no se convierte: se guarda con `detail.not_converted = "no_fx_effect"`, `latest.check_period` la deja fuera y la tabla de cuentas la anota «antes del efecto del cambio»; la comprobación 3 no la compara (`not_compared`). Ninguna métrica lee `net_change_cash` (comprobado: solo el plan de cuentas, los mapeos, las etiquetas y la tabla de cuentas). **La guía declara `true` cuando el informe no tiene fila de efecto del cambio** (las dos formas coinciden y con `false` el arrastre de caja exigiría un `fx_effect` que no existe).

## Para Josemi (abierto; este plan no lo decide)

- **Diageo, márgenes sobre ventas brutas o netas.** Hoy los márgenes salen sobre las ventas con impuestos especiales (EBIT ~15,5 %) y las ventas netas solo son una extensión (EBIT ~21 %). Este plan **no cambia la base de ningún margen**. Si dices «sobre netas», es una override semántica de `revenue` (concepto `deo:NetSales`) que ya cabe en el motor, o una línea nueva del plan de cuentas; es otra decisión.
- **Las líneas `note_only` desde PDF** entran por omisión (decisión 2). Di «no» y se pone `NOTE_ONLY_FROM_PDF = False`.
- **Las tolerancias** del BPA y los dividendos (decisión 6) y **la letra `C`** (decisión 10).
- **Una empresa de la UE sin ESEF guardado** queda `pdf_checked_partial` (decisión 8).

## Review Focus

Diez entradas que la spec implica, que ninguna tarea de «camino feliz» ejercita y que es más probable que le estallen a Josemi; cada una tiene su prueba en la tarea que posee el código.

1. **Una raya no es un cero.** Una fila de capex con «—» leída como 0 daría un FCF falso, el fallo de la decisión 0009 (Task 4: `test_a_dash_is_no_figure_never_a_zero`; Task 8: `test_a_zero_tied_to_no_identity_cannot_be_pdf_checked`).
2. **Las cuentas de la matriz en el mismo informe.** Una candidata de una nota profunda hereda el encabezado de su estado; si ese estado es de la matriz, `not_consolidated` (Task 7: `test_a_page_of_the_parent_statements_is_not_consolidated`, `test_a_deep_notes_page_inherits_the_heading_of_its_statement`).
3. **Página impresa frente a página del PDF.** El índice dice 87 y la página 87 del fichero es otra (Task 5: `test_a_printed_page_is_found_after_the_front_matter_offset`; Task 15: `test_pdf_import_refuses_a_candidate_whose_printed_page_is_not_on_its_pdf_page`).
4. **Un escaneo no pasa por la lectura de Claude.** Sin capa de texto, `pdf_check_failed:text_lookup` con `no_text_layer`; nunca `pdf_checked` (Task 7: `test_a_scanned_page_cannot_pass_the_text_lookup`; Task 17, el escaneo de punta a punta).
5. **Un `fetch` ESEF nuevo o el informe N+1 cambian estados.** Los estados se recalculan, no se arrastran (Task 11: `test_a_report_n_plus_1_upgrades_pdf_single_to_pdf_checked`; Task 15: `test_a_fetch_of_the_esef_company_rechecks_its_pdf_years`).
6. **El hueco `note_only` se rellena solo donde la fuente primaria no tiene cifra.** Una cifra ESEF oficial nunca se sustituye por una de PDF, tampoco en un año que el ESEF tiene solo como comparativo (2019 de Inditex) y aunque la comprobación 3 falle en esa línea (Task 12: `test_a_pdf_figure_never_replaces_an_official_esef_one`, `test_a_comparative_only_esef_year_keeps_its_esef_figures_even_when_check_3_failed_on_that_line`).
7. **Un año que mezcla continuadas e interrumpidas avisa**, también en una empresa de la SEC (Task 13: `test_a_year_with_discontinued_operations_warns_and_a_year_without_does_not`).
8. **Una cifra a la que la comprobación 3 no miró no es `P`.** Líneas `note_only` del comparativo ESEF, años de otro diseño y años que el ESEF informa por su cuenta (Task 11: `test_a_line_the_esef_comparative_does_not_tag_is_partial_not_checked`, `test_a_year_with_another_layout_is_partial_not_checked`, `test_a_note_only_year_filled_from_the_pdf_is_partial_with_esef_year`).
9. **Una cifra repetida dentro de un informe** (el beneficio del año en dos estados, la D&A en su nota): coincidir es una comprobación más y discrepar, `duplicate_disagrees`; nunca un choque de `fact_key` ni «gana la última» (Task 11: `test_the_same_figure_twice_in_a_report_is_one_figure_with_its_twin_in_also_read`, `test_two_readings_that_disagree_quarantine_both`).
10. **Una línea derivada no sube de estado.** Una derivada de una entrada `P½` es `P½`, nunca `P`, y una entrada en cuarentena rechaza la derivación en lugar de contar cero (Task 10: `test_a_line_derived_with_one_pdf_checked_partial_input_is_partial`, `test_a_quarantined_pdf_input_refuses_the_derivation_instead_of_counting_as_zero`; Task 11: `test_a_line_derived_from_a_partial_input_is_partial_and_names_why_in_esef_overlap`).

## Estado tras el Plan 5

Lo que los planes anteriores dejaron a este, con su tarea:

- **Spec y decisión 0003**: las comprobaciones 0 a 4 y los estados (Tasks 7 a 9 y 11); el `rasterise` y los seis PDF trampa (`spikes/make_trap_pdfs.py`, ya con prueba) entran como orden `pdf-rasterise` y como fallos sembrados (Tasks 5 y 17).
- **Plan 1**: `Source.PDF`, los tres `Status.PDF_*`, `Flag.CARVE_OUT` y `Flag.INTERIM` ya existen en `model.py`, `calc.STRENGTH` ya los ordena; `overrides.key_kind = "label"` existe y hoy es `inactive` (`override_effects`): la Task 6 lo activa. `Store.facts(interim=True)` y la forma de los hechos intermedios que lee `latest` (`detail.months`, `detail.filed`, `detail.form`) son el molde de la decisión 9.
- **Plan 3**: `marks.py` dice «PDF marks come later»: Task 12. `LEGEND` y `LEGEND_ES` deben tener las mismas claves en el mismo orden (`tests/test_labels.py`).
- **Decisión 0010**: la comprobación 3 contra el comparativo del primer informe ESEF, los años anteriores a ESEF de una empresa sin 20-F y las líneas `note_only` (Tasks 11 y 12); las actividades interrumpidas de Unilever (Task 13); la pregunta de Diageo (arriba).
- **Decisión 0009**: las reglas de permisos de una sesión sin cabeza vinculan a la skill nueva (Task 16).
- **Plan 5, «Lo que este plan deja fuera»**: Plan 6 recoge «una empresa suiza sin 20-F» y «la comprobación 3 contra los años en PDF» (Task 11).

## File Structure

| Fichero | Responsabilidad | Tarea |
|---|---|---|
| `pdf/__init__.py`, `pdf/fetch.py`, `tests/test_pdf_fetch.py` | la descarga acotada de un PDF, sin red | 1 |
| `tools/fetch_pdfs.py`, `tests/test_fetch_pdfs.py`, `tests/golden/pdf/SOURCES.toml`, `tests/golden/pdf/<NAME>/*.pdf`, `docs/decisions/0011-pdf-import.md` | **[red]** localizar, recortar y congelar los PDF públicos | 2 |
| `store.py` (`SCHEMA_V5`, `PdfReport`, métodos `pdf_*`), `tests/test_store_pdf.py` | candidatas, informes y cuarentena | 3 |
| `pdf/printed.py`, `pdf/candidates.py`, `tests/test_pdf_printed.py`, `tests/test_pdf_candidates.py` | el número impreso y el fichero de candidatas | 4 |
| `pdf/text.py`, `tests/pdf_support.py`, `tests/test_pdf_text.py` | la capa de texto, las cifras con espacio de miles, la página impresa, el PNG, los PDF trampa | 5 |
| `data/labels_pdf.toml`, `pdf/labels.py`, `overrides.py` (`override_effects`), `cli.py` (`next` de `override`), `tests/test_pdf_labels.py`, `tests/test_overrides.py`, `tests/test_pipeline_cli.py` | la tabla de etiquetas y las overrides de etiqueta | 6 |
| `data/pdf_markers.toml`, `pdf/checks.py` (0b, 0), `tests/test_pdf_check0.py` | consolidado y búsqueda en el texto | 7 |
| `data/pdf_checks.toml`, `pdf/identities.py`, `tests/test_pdf_identities.py` | comprobación 1 | 8 |
| `pdf/checks.py` (2 y 4), `tests/test_pdf_check24.py` | comparativo, escala y moneda | 9 |
| `derive.py`, `tests/test_derive.py` | `derive` sobre cifras de PDF, con el estado más débil de sus entradas | 10 |
| `pdf/assemble.py`, `tests/test_pdf_assemble.py` | comprobación 3, estados, `carve_out`, intermedios, líneas derivadas, cuarentena | 11 |
| `pdf/merge.py`, `marks.py`, `integrity.py` (`_usable`), `latest.py` (`_basis_difference`: el LTM con piezas de PDF), `cli.py` (`_facts`), `report.py` (`identity_tables`, `SOURCE_NAME`, `SOURCE_KIND`, `GAP_TEXT`), `tests/test_pdf_merge.py`, `tests/test_marks.py`, `tests/test_labels.py`, `tests/test_latest.py` | el PDF dentro del análisis | 12 |
| `discontinued.py`, `analysis.py`, `report.py`, `tests/test_discontinued.py` | aviso de actividades interrumpidas | 13 |
| `cli.py` (`pdf-fetch`, `pdf-locate`, `pdf-rasterise`), `tests/test_pdf_cli_pages.py` | las órdenes que ponen el PDF en el disco y sus páginas en PNG (y su registro en el almacén) | 14 |
| `pdf/importer.py`, `cli.py` (`pdf-import`, `pdf-recheck`, `gaps`, `fetch`, `_analysable`, `override`), `esef/pipeline.py`, `tests/test_pdf_cli.py` | importar, recomprobar y los enganches | 15 |
| `SKILL.md`, `contract.toml`, `references/pdf.md`, `tests/test_skill_contract.py`, `tests/test_skill_pdf.py` | la skill | 16 |
| `tests/test_pdf_seeded.py` | los fallos sembrados de la spec, de punta a punta | 17 |
| `tests/test_pdf_import_golden.py` (nuevo; `tests/test_pdf_golden.py` ya existe y es del informe de salida), `docs/decisions/0011-pdf-import.md`, `README.md`, `docs/PENDIENTES.md` | pruebas doradas, documentación | 18 |
| `tools/mutations.toml` | filas `p6-1` a `p6-18`, solo se añade | todas |

**Orden y paralelismo** (comprobado contra los ficheros que toca cada tarea). `tools/mutations.toml` lo tocan todas (se une a mano, solo se añade). `cli.py`: 6 (solo la `next` de `override`), 12, 14 y 15; `report.py`: 12 y 13; `marks.py` y `latest.py`: solo 12; `pdf/checks.py`: 7 y 9; `valor/pdf/` y `text.MIN_WORDS`: 1 y 5; `derive.py`: solo 10; `tests/test_pdf_cli*.py`: 14 (`_pages`) y 15, ficheros distintos. Cadenas: **3 → 11**; **1 y 4 → 5 → 7**; **4 → 8**; **6 → 7**; **4, 7 y 8 → 9** (la 9 edita el `pdf/checks.py` que crea la 7 y consume `Reading` y `covering` de la 8: nunca en paralelo con ellas); **7, 8, 9, 10 y 3 → 11 → 12 → 14 → 15 → 16 → 17**; 10 solo necesita `model.py` y `calc.py` (puede ir en cualquier momento antes de la 11); 13 solo necesita `analysis.py` (puede ir en cualquier momento); **1 → 2** (la herramienta de congelado usa `pdf/fetch.py`), **1 → 14** (la orden `pdf-fetch` usa el mismo módulo), **2 → 18** y **17 → 18**. La Task 1 va primera por pedido: no necesita red ni ningún PDF real y crea `valor/pdf/` (el `__init__.py` vacío lo crea quien llegue primero, la Task 1 o la 4). Solo la Task 2 y el paso final de la 18 necesitan red o a una persona.

---

### Task 1: La descarga acotada de un PDF

`valor pdf-fetch` (Task 14) y la herramienta que congela los extractos (Task 2) bajan un PDF por la misma vía, y `valor.http` no tiene tope de tamaño ni sabe de PDF. Esta tarea escribe esa vía **sin red** (con un transporte falso) y es la primera del plan: crea el paquete `valor.pdf`. Se puede hacer y revisar sin ningún PDF real y sin salir de la máquina.

Decisiones fuera de la spec (16 del plan):

1. **Un tope de tamaño**: `MAX_PDF_BYTES = 60_000_000`; el cuerpo se lee a trozos con `httpx.Client(transport=transport).stream(...)` (`httpx.stream` no admite `transport`) y se corta al pasar el tope, antes de escribir nada (`pdf_too_large`).
2. **El `User-Agent` es el web de `valor snapshot`** (`snapshots.WEB_USER_AGENT`), nunca `require_user_agent(config)`, que lleva el contacto de la SEC.
3. **Un 403 o un 429 no se esquiva ni se reintenta** (`pdf_refused`): una sola llamada. Lo que hace la skill con él es de la Task 16: parar y pedirle el fichero a Josemi.
4. **Se comprueba que es un PDF** (empieza por `%PDF-` y PyMuPDF lo abre; si no, `pdf_not_a_pdf`) y se guarda como `<carpeta>/<sha256>.pdf`: los mismos bytes son el mismo fichero.
5. **Las mismas comprobaciones de dirección que `valor snapshot`**: `check_url` antes de pedir y `refuse_excluded` en cada salto de redirección. El `SnapshotError` que lanzan (`usage`, `snapshot_url`, `snapshot_excluded`) se traduce a `PdfFetchError("pdf_refused", ...)` con su código en el mensaje: ningún código de `snapshots` sale por esta orden.
6. **`offline` nunca toca la red** (`pdf_offline`) y el transporte se inyecta (`transport=None` usa el real): las pruebas no abren ninguna conexión y siguen bajo el bloqueo de `tests/conftest.py`.
7. **La regla de «sin capa de texto»** (menos de 20 palabras en la página) vive aquí como `MIN_WORDS = 20` porque `FetchedPdf` cuenta las páginas con capa; la Task 5 define la suya y una prueba comprueba que las dos valen lo mismo.

**Files:**
- Create: `src/valor/pdf/__init__.py` (vacío), `src/valor/pdf/fetch.py`, `tests/test_pdf_fetch.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `valor.snapshots` (`WEB_USER_AGENT`, `check_url`, `refuse_excluded`), `httpx` (ya es dependencia), PyMuPDF.
- Produces: `valor.pdf.fetch` con `MAX_PDF_BYTES = 60_000_000`, `MIN_WORDS = 20`, `PdfFetchError(code, message)` (`pdf_refused`, `pdf_too_large`, `pdf_not_a_pdf`, `pdf_offline`), `FetchedPdf(path, sha256, bytes, url, pages, text_layer_pages)` y `fetch_pdf(url: str, folder: Path, *, offline: bool = False, transport: httpx.BaseTransport | None = None) -> FetchedPdf`.

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_pdf_fetch.py`, sin red: transporte falso; los PDF de prueba los hace `reportlab` dentro de la prueba, o `tests/pdf_support.py` si ya existe)

```python
def test_a_download_over_the_cap_is_refused_before_it_is_kept(): ...        # MAX_PDF_BYTES parcheado a 1000: pdf_too_large, nada en disco
def test_a_body_without_the_pdf_magic_is_refused(): ...                       # pdf_not_a_pdf
def test_a_403_is_refused_and_never_retried(): ...                            # pdf_refused, una sola llamada; igual con un 429
def test_the_request_carries_the_web_user_agent_and_never_the_sec_contact(): ...
def test_a_redirect_to_an_excluded_host_is_refused(): ...                     # pdf_refused
def test_a_url_with_credentials_or_an_excluded_host_is_refused_before_any_request(): ...  # pdf_refused; el transporte falso cuenta cero llamadas
def test_the_file_is_named_by_its_sha256_and_the_same_bytes_are_the_same_file(): ...
def test_the_answer_counts_the_pages_and_the_pages_with_a_text_layer(): ...   # una página de imagen cuenta como sin capa
def test_offline_never_touches_the_network(): ...                             # pdf_offline
```

- [ ] **Step 2: Verlas fallar.** `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pdf_fetch.py` → `ModuleNotFoundError`.

- [ ] **Step 3: Implementar `src/valor/pdf/fetch.py`** con las firmas de «Interfaces». Escribe a un fichero temporal vecino y `os.replace` al nombre del `sha256`: un corte a medias no deja un PDF a medias con nombre válido.

- [ ] **Step 4: Verlas pasar**; `.venv/bin/ruff check -q --extend-exclude .handoff .` sin salida.

- [ ] **Step 5: Mutación `p6-1`**: «el tope de descarga no se aplica» (se quita la comparación con `MAX_PDF_BYTES`), «un cuerpo sin la firma `%PDF-` se acepta» y «un 403 se reintenta» y, además, «`check_url` no se llama antes de pedir». `old` copiado del código, exactamente una vez; `tests = ["tests/test_pdf_fetch.py"]`. `tools/mutate.py --task p6-1` → 4 `KILLED`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/pdf tests/test_pdf_fetch.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(pdf): a capped, honest download of a public PDF" -m "$TRAILERS"
```

---

### Task 2: [red] Localizar y congelar los PDF públicos

La spec deja abierto «dónde está el archivo de PDF de cada empresa de prueba y hasta dónde llega, y si esos PDF tienen capa de texto» y la hoja de ruta lo pone como prerrequisito del Plan 6. Como en el Plan 5 (Task 21), **la corre una persona con red**. Esta tarea escribe una herramienta que descarga (con `valor.pdf.fetch` de la Task 1), recorta y mide; el resultado se confirma en el repositorio. Solo las Tasks 17 y 18 leen sus extractos: ninguna otra la espera.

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
2. **La capa de texto se mide, no se supone**: una página con menos de 20 palabras es «sin capa». Si un PDF real no tiene capa de texto, no entra como informe de prueba de las comprobaciones; entra, si hace falta, como el caso de «escaneo» y la Task 17 lo usa. Se escribe en la decisión 0011 qué empresas tienen capa y hasta qué año llega cada archivo (cierra el punto abierto de la spec).
3. **Si los términos de la web no permiten guardar extractos en un repositorio privado, se para aquí y se le dice a Josemi.** No se esquiva un 403.

**Files:**
- Create: `tools/fetch_pdfs.py`, `tests/test_fetch_pdfs.py`, `tests/golden/pdf/SOURCES.toml`, `tests/golden/pdf/<NAME>/*.pdf`, `docs/decisions/0011-pdf-import.md`
- Modify: `tools/mutations.toml` (solo la fila de la herramienta)

**Interfaces:**
- Consumes: `valor.pdf.fetch.fetch_pdf`, `FetchedPdf`, `PdfFetchError` (Task 1), PyMuPDF.
- Produces: `tools/fetch_pdfs.py` con `trim(pdf_bytes: bytes, pages: Sequence[int]) -> bytes`, `measure(pdf_bytes: bytes) -> list[dict]` (por página: `pdf_page`, `printed_page | None`, `words`), `entry(...) -> dict` y la orden `python tools/fetch_pdfs.py NAME --url URL --year 2025 --kind annual --pages 3,58-64 --terms "…"` (o `--file ruta` en lugar de `--url`); los extractos y `SOURCES.toml`. Las Tasks 17 y 18 leen `SOURCES.toml`.

- [ ] **Step 1: Escribir la prueba de la herramienta, que falla** (`tests/test_fetch_pdfs.py`, sin red: un PDF de `tests/pdf_support.py` si ya existe; si no, uno de tres páginas hecho con `reportlab` dentro de la prueba)

```python
def test_trim_keeps_only_the_pages_asked_and_their_text_layer(): ...      # 3 pages in, pages (1, 3) out: 2 pages, the words of page 3 still extractable
def test_measure_says_how_many_words_each_page_has_and_its_printed_number(): ...
def test_a_page_with_fewer_than_20_words_is_reported_without_a_text_layer(): ...
def test_a_trimmed_file_over_the_budget_is_refused(): ...                  # --max-kb 1 → exit 2, nothing written
def test_empty_or_placeholder_terms_are_refused(): ...                     # "" and "<what the terms say>"
def test_the_entry_keeps_the_sha256_of_the_whole_original_not_of_the_extract(): ...
def test_a_file_given_by_hand_is_read_instead_of_downloaded_and_the_source_says_so(): ...   # --file; «descarga manual: 403 a clientes automáticos»
```

- [ ] **Step 2: Verlas fallar.** `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_fetch_pdfs.py` → `ModuleNotFoundError` o `FAILED`.

- [ ] **Step 3: Implementar `tools/fetch_pdfs.py`** con las firmas de «Interfaces» (con `--url` baja con `fetch_pdf`; con `--file`, lee el PDF que dejó Josemi). `measure` busca el número impreso como un entero solo en una de las dos últimas o primeras líneas de texto de la página (la misma regla que la Task 5, sin importarla: la herramienta no depende de `valor.pdf.text`). Escribe el extracto y `SOURCES.toml` de forma atómica (a un fichero temporal vecino y `os.replace`).

- [ ] **Step 4: Verlas pasar**; `ruff check -q --extend-exclude .handoff .` sin salida.

- [ ] **Step 5: [red] Localizar y capturar.** Para cada fila de la tabla: encontrar la URL del informe (la página de inversores de la empresa o, para Nestlé, la de la nota de prensa de resultados), abrir el índice, **anotar la página impresa y la del PDF de cada estado consolidado y de las notas de depreciación, arrendamientos y D&A**, y correr

```bash
.venv/bin/python tools/fetch_pdfs.py INDITEX --url "<url>" --year 2019 --kind annual --pages "<lista>" --terms "<lo que dicen los términos de la web, hoy>"
```

(desde la raíz; `--terms` se sustituye entero). Unilever: Josemi lo baja con el navegador y la herramienta lo lee con `--file ruta` en lugar de `--url`; la `SOURCES.toml` anota «descarga manual: 403 a clientes automáticos». Esperado: un `captured <NAME> <año>: <n> KB, <k> pages, text layer on <j> of <k>` por informe, ninguno por encima de 600 KB.

- [ ] **Step 6: Escribir los hallazgos** en `docs/decisions/0011-pdf-import.md` (se crea aquí con la sección «Where the archives are»: qué empresa, qué años, URL, si hay capa de texto; y qué se tomó **de qué**): que Nestlé / Inditex / Diageo tengan capa y Unilever o un año viejo no, es un dato, no un fallo. Si un informe necesario no tiene capa, se anota y la prueba que lo necesitaba usa el PDF fabricado.

- [ ] **Step 7: La fila de mutación y commit.** `p6-2`: «un extracto que supera el presupuesto se escribe igual» y «un `--terms` con el ejemplo sin sustituir se acepta»; `old` copiado del código, exactamente una vez; `tests = ["tests/test_fetch_pdfs.py"]`. `tools/mutate.py --task p6-2` → 2 `KILLED`.

```bash
git add tools/fetch_pdfs.py tests/test_fetch_pdfs.py tests/golden/pdf docs/decisions/0011-pdf-import.md tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test(golden): frozen extracts of the public annual reports the PDF import is tested on" -m "$TRAILERS"
```

---

### Task 3: El almacén: informes, candidatas y cuarentena (migración 5)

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

- [ ] **Step 4: Verlas pasar**, la suite entera (`-p no:cacheprovider`, ningún `failed`; las pruebas de `tests/test_store.py` que fijan la versión se actualizan aquí: la de la línea 82 (`== len(MIGRATIONS) == 4` pasa a 5) y las tres que simulan una migración posterior, líneas 94, 99 y 183 (`== 5` pasa a 6)) y `ruff`.

- [ ] **Step 5: Mutación `p6-3`**: «una candidata de otro informe se borra al reponer un informe» (la cláusula `WHERE report_id = ?` de `put_pdf_report`) y «la cuarentena de una empresa borra la de otra». `mutate.py --task p6-3` → 2 `KILLED`.

- [ ] **Step 6: Commit**

```bash
git add src/valor/store.py tests/test_store_pdf.py tests/test_store.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(store): schema 5, the PDF reports, their candidates and the quarantine" -m "$TRAILERS"
```

---

### Task 4: El número impreso y el fichero de candidatas

Spec: cada candidata trae «value as printed, printed row label, page, column (current or comparative), year, scale (units, thousands, millions), currency and sign convention as stated on the page». Esta tarea lee eso con rigor: ni un separador adivinado ni una raya como cero.

Decisiones fuera de la spec (decisión 4 del plan): el formato lo declara el informe; la raya no es cifra; una candidata `derived: true` se rechaza (decisión 5).

**Formato `valor-pdf-candidates/1`** (JSON, un fichero por informe):

```json
{"format": "valor-pdf-candidates/1",
 "company": {"name": "Nestlé", "isin": "CH0038863350", "standard": "ifrs-full", "currency": "CHF",
             "country": "CH", "ticker": "NESN"},
 "report": {"file": "<ruta>", "sha256": "<hex del fichero>", "url": "<url|null>",
            "kind": "annual|interim|prospectus", "fiscal_year": 2024,
            "period_start": "2024-01-01", "period_end": "2024-12-31", "months": 12,
            "comparative": {"period_start": "2023-01-01", "period_end": "2023-12-31"},
            "balance_comparative_end": null, "net_change_includes_fx": false, "language": "en",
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

`company` solo se usa para crear la empresa la primera vez (Task 15). `period_start` y `comparative` los imprime el informe (un año de 52 o 53 semanas no se calcula). `balance_comparative_end` va solo cuando el balance comparativo no es el de la columna comparativa de los flujos (un intermedio compara el balance con el cierre del año anterior). `net_change_includes_fx` (booleano, `false` si no se dice) declara la forma del estado de flujos: `true` si el aumento neto impreso ya incluye el efecto del tipo de cambio, `false` si va antes y el efecto aparece aparte (la forma de la spec; decisión 20 del plan); la skill lo lee de la página. `sha256` lo copia la skill de la respuesta de `pdf-fetch` o `pdf-rasterise`. `page` es la página **del PDF** (1-based); la candidata no trae la impresa: el informe da `printed_page` de cada estado, y la Task 5 comprueba que coinciden. Los `statement` son `income`, `balance`, `cash_flow` y `notes`.

**Files:**
- Create: `src/valor/pdf/printed.py`, `src/valor/pdf/candidates.py` (y `src/valor/pdf/__init__.py`, vacío, solo si la Task 1 aún no lo ha creado), `tests/test_pdf_printed.py`, `tests/test_pdf_candidates.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: nada del motor salvo `Decimal`.
- Produces:
  - `printed.SCALES = {"units": 1, "thousands": 10**3, "millions": 10**6, "billions": 10**9}`;
  - `printed.parse(text: str, *, decimal: str, thousands: str, negative: str) -> Decimal`, que devuelve el valor con el signo impreso (paréntesis → negativo; `minus` → el signo menos; también `−` U+2212), y lanza `PrintedError(code, text)` con `code` en `printed_dash` (`—`, `–`, `-`, `n/a`, vacío), `printed_unparseable`, `printed_separator` (un separador que el informe no declara, o un grupo de miles que no son tres dígitos). Con `thousands=" "` valen el espacio, el duro U+00A0, el fino U+2009 y el estrecho U+202F; con `thousands="'"`, el `'` y el `’`;
  - `printed.absolute(value: Decimal, scale: str) -> Decimal` (`Decimal` exacto, sin `float`);
  - `printed.normalise(text: str, *, thousands: str) -> str`: el texto impreso en forma canónica (todo espacio de miles, duro o fino, es un espacio; `’` es `'`), que es con lo que la comprobación 0 compara;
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
def test_every_space_variant_is_the_same_thousands_separator(): ...        # " ", U+00A0, U+2009, U+202F: "91 354" lee 91354
def test_the_swiss_apostrophe_in_both_forms_is_one_thousands_separator(): ... # "1'234" y "1’234"
def test_normalise_gives_one_canonical_text_for_one_printed_number(): ...     # "(1\u00a0234)" y "(1 234)" normalizan igual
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
def test_the_report_must_carry_the_sha256_of_its_pdf(): ...                  # candidates_shape, mensaje con "sha256"
def test_the_report_must_carry_period_start_and_the_dates_of_its_comparative(): ...  # candidates_shape
def test_balance_comparative_end_is_optional_and_a_date_when_given(): ...
def test_net_change_includes_fx_is_a_boolean_that_defaults_to_the_form_of_the_spec(): ...  # ausente → False; un texto → candidates_shape
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `printed.parse` y `candidates.load` con las firmas de arriba. `parse` quita el separador de miles declarado, exige que los grupos sean de tres dígitos (salvo el primero), cambia el decimal declarado por `.` y construye el `Decimal` del texto (nunca `float`); trata cualquier otro símbolo como `printed_unparseable`. `load` valida con mensajes que nombran la candidata (`id`) y el campo.

- [ ] **Step 4: Verlas pasar**, `ruff`.

- [ ] **Step 5: Mutación `p6-4`**: «una raya se lee como cero», «un separador no declarado se acepta» y «el espacio duro no se toma por el de miles», y «`net_change_includes_fx` vale `true` si no se dice». → 4 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): printed numbers and the candidates file`.

---

### Task 5: La capa de texto, la página impresa y el PNG

Spec: la comprobación 0 mira la capa de texto, «the same text row as the printed row label and in the cited column (located from the column header: current or comparative year)»; la skill localiza los estados por el índice y «printed page numbers are mapped to PDF page numbers by checking the printed number on the target page»; la decisión 0003 pide `rasterise(pdf, page) -> png`. Esta tarea es la lectura del PDF, sin ninguna regla de qué es correcto (como `pdfmap.py` para el PDF de salida).

También construye **`tests/pdf_support.py`**, el fabricante de PDF de todas las tareas siguientes.

Decisiones fuera de la spec:

1. **PyMuPDF, no `pdftotext`** (decisión 3 del plan); se escribe en la decisión 0011.
2. **Filas por la coordenada y**: dos palabras están en la misma fila si sus centros verticales difieren menos de la mitad de la altura de la más baja; una fila se lee de izquierda a derecha.
3. **El número impreso de una página** es un entero que es el único texto de una de las 3 primeras o de las 3 últimas filas de la página, o que va con una palabra de página («Page», «Página», «Seite», «S.») y solo con ella. Dos números posibles → `None` (ambiguo, no se adivina).
4. **«Sin capa de texto»**: menos de 20 palabras en la página.
5. **Cifras con espacio de miles.** PyMuPDF parte `91 354` en `91` y `354`, y `(1\u00a0234)` en `(1` y `234)`; solo el fino U+202F queda entero. `text.figures` junta palabras contiguas de una fila cuando el hueco entre ellas es menor que `JOIN_GAP_EM = 0,45` veces la altura de la fila (un espacio mide ~0,25 a 0,3 em; el hueco entre columnas, mucho más) **y** lo unido se lee con `printed.parse` según el formato declarado del informe; el hueco decide y la lectura confirma, así que un año de encabezado y la cifra de la columna de al lado no se juntan.
6. **PDF trampa propios.** Los de `spikes/make_trap_pdfs.py` (unas 13 palabras, sin encabezado de años ni total) no pueden ejercitar la comprobación 0: con menos de 20 palabras son «sin capa» y sin encabezado de años dan `column_unknown`, así que «se rechazan» por una razón que no es la que la trampa siembra y el control no podría pasar. `pdf_support.trap_pdf` rehace los mismos seis tipos de la decisión 0003 (`control`, `digits`, `sign`, `columns`, `missing_line`, `scale`), con las parejas imagen-capa de la 0003, un encabezado de años, más de 20 palabras y una tabla que cuadra. Los de `spikes/` se quedan como evidencia de la 0003.

**Files:**
- Create: `src/valor/pdf/text.py`, `tests/pdf_support.py`, `tests/test_pdf_text.py`
- Modify: `docs/decisions/0011-pdf-import.md` (la sección «The text layer»), `tools/mutations.toml`

**Interfaces:**
- Consumes: PyMuPDF y, solo en una prueba, `pdf.fetch.MIN_WORDS` (Task 1).
- Produces:
  - `text.Word(text, x0, x1, y0, y1)`, `text.Row(y0, y1, words: tuple[Word, ...])` con las propiedades `text` y `height`;
  - `text.JOIN_GAP_EM = 0.45`, `text.Figure(text: str, x0: float, x1: float)` y `text.figures(row: Row, *, decimal: str, thousands: str) -> list[Figure]` (decisión 5; solo devuelve lo que se lee como número);
  - `text.page_count(pdf: Path) -> int`; `text.has_text_layer(pdf: Path, page: int) -> bool` (`page` 1-based; fuera de rango → `TextError("page_out_of_range")`);
  - `text.MIN_WORDS = 20` (decisión 4; la prueba que lo compara con `fetch.MIN_WORDS` necesita la Task 1);
  - `text.rows(pdf: Path, page: int) -> list[Row]`;
  - `text.printed_page(pdf: Path, page: int) -> int | None`;
  - `text.locate(pdf: Path, printed: int) -> list[int]` (páginas del PDF cuyo número impreso es ese; vacío si ninguna; varias si hay colisión: el que llama decide);
  - `text.RASTER_DPI = 200` y `text.rasterise(pdf: Path, page: int, dpi: int = RASTER_DPI) -> bytes` (PNG; no el `pdfpages.PAGE_DPI` de 110, pensado para revisar cuarenta páginas: decisión 18 del plan);
  - en `tests/pdf_support.py`: `Page(title, rows, footer=None, text_layer=True)`, `make_pdf(path, pages) -> Path` (reportlab; cifras alineadas a la derecha en dos columnas con el año en el encabezado; `text_layer=False` dibuja la página como imagen con `pillow` y **sin texto**), y `acme_statements(year) -> dict` con los tres estados de una empresa inventada, **con identidades que cuadran** (activo = pasivo + patrimonio, EBIT por un `table`, flujos que suman) y sus candidatas `acme_candidates(report_path, year, **overrides) -> dict` en el formato de la Task 4.
  - además en `tests/pdf_support.py`: `NumberFormat(decimal, thousands, negative)` (parámetro `fmt` de `make_pdf` y de `acme_*`: `","/"."`, `"."/" "`, `"."/"\u00a0"`, con paréntesis o signo menos); `Trap(pdf, header, candidates, expected_why)` y `trap_pdf(path, kind, fmt=...) -> Trap` (decisión 6: la imagen enseña `candidates`, la capa dice otra cosa exactamente donde manda `kind`, y `expected_why` es la razón de la comprobación 0: `None` para `control`, `value_not_in_row` para `digits`, `sign` y `scale`, `value_in_other_column` para `columns`, `label_not_on_page` para `missing_line`);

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
def test_rasterise_uses_200_dpi_by_default(): ...                              # ancho de la A4 a 200 dpi
def test_a_number_split_by_a_space_of_thousands_is_one_figure(): ...            # "91 354" (Nestlé)
def test_a_number_split_by_a_non_breaking_space_in_parentheses_is_one_figure(): ... # "(1\u00a0234)"
def test_two_columns_close_together_are_two_figures_not_one(): ...             # hueco por encima de JOIN_GAP_EM
def test_a_year_header_and_the_figure_beside_it_are_not_joined(): ...
def test_a_label_in_8pt_and_a_figure_in_10pt_on_one_line_are_one_row(): ...     # la regla del centro, no la del borde superior
def test_a_trap_pdf_has_a_year_header_over_20_words_and_a_table_that_balances(): ...
def test_the_text_layer_threshold_is_the_one_of_the_download(): ...             # text.MIN_WORDS == fetch.MIN_WORDS (decisión 7 de la Task 1)
def test_the_trap_image_and_layer_differ_exactly_where_the_kind_says(): ...     # los seis tipos
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar `src/valor/pdf/text.py`** con las firmas de arriba y **`tests/pdf_support.py`**. `acme_statements` es una función pura de `year` para que las tareas 7 a 9 y 11 compongan informes N y N+1 con comparativos coherentes (el comparativo del informe N+1 es la columna actual del N salvo que la prueba lo cambie).

- [ ] **Step 4: Verlas pasar**, `ruff`. Escribir en `docs/decisions/0011-pdf-import.md` la sección «The text layer» (si la Task 2 aún no ha creado el fichero, se crea aquí con solo ese apartado; por qué PyMuPDF; que la lectura de Claude es el PNG).

- [ ] **Step 5: Mutación `p6-5`**: «la fila se agrupa por el borde superior en lugar del centro» (la prueba de 8 pt y 10 pt en una línea), «un pie con dos números da el primero» y «`JOIN_GAP_EM` vale 0» (la cifra con espacio de miles). → 3 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): the text layer, the printed page and the PNG of a page`.

---

### Task 6: La tabla de etiquetas y las overrides de etiqueta

Spec, «Normaliser»: «PDF row labels map to chart lines through a separate label table (company, printed label, language, chart line, periods), seeded in the plan from the test companies and extended through the same override path (applied by the skill, marked J, interrogated). An unknown label gives `unverified:label_not_mapped`». Hoy `override_effects` dice `inactive` de una override de etiqueta («plan 6»): esta tarea la activa.

Decisiones fuera de la spec:

1. **`data/labels_pdf.toml`** (versión propia, `2026.1`): entradas `{ label, language, line, sign, company = "", from = "", to = "" }`; `company` vacío vale para cualquier empresa. `sign` es `1` o `-1` y dice cómo se guarda la línea respecto de lo impreso (`-1`: la fila se imprime positiva y es una salida que el plan guarda negativa, o un coste que el plan guarda positivo y se imprime entre paréntesis).
2. **La siembra** trae las filas genéricas de las caras de los estados IFRS en inglés, español, francés y alemán (las líneas del plan que tienen candidato IFRS en `mapping_ifrs.toml`) más las etiquetas propias de Inditex, Diageo, Unilever y Nestlé **que se leen en los extractos de la Task 2**. Esa parte se escribe al final (Task 18, paso de siembra) con las etiquetas reales; esta tarea siembra las genéricas y las de los PDF fabricados.
3. **Las etiquetas se comparan normalizadas** (`documents.normalise_for_match`: tipografía plegada, minúsculas, espacios colapsados) y sin los signos finales `:` y `.`. Una etiqueta es de **una** línea: dos entradas con la misma etiqueta normalizada, idioma y empresa para dos líneas distintas es un error de carga (`label_table_duplicate`).
4. **Precedencia**: override activa (por empresa, etiqueta y rango de periodos) > entrada de la empresa > entrada genérica. Una cifra leída por una override lleva `Flag.JUDGEMENT` y `detail.override_id`, y `override_effects` la cuenta; una override de etiqueta sin ninguna cifra dice `no_effect` con el motivo de siempre en vez de `inactive`.

**Files:**
- Create: `src/valor/data/labels_pdf.toml`, `src/valor/pdf/labels.py`, `tests/test_pdf_labels.py`
- Modify: `src/valor/overrides.py` (`override_effects`), `src/valor/cli.py` (la `next` de `override`), `tests/test_overrides.py`, `tests/test_pipeline_cli.py` (`test_a_label_key_override_is_stored_but_says_it_is_inactive`), `tools/mutations.toml`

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
def test_an_entry_of_another_company_with_the_same_label_does_not_apply(): ...  # la tabla de otra empresa, mismo texto, otra línea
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

- [ ] **Step 3: Implementar** `labels.py` y la siembra genérica; cambiar la rama `key_kind == "label"` de `override_effects`: ya no es `inactive` de oficio, sigue la regla de `concept` (cifras que llevan `override_id` → `applied`; si no, `no_effect`, con el texto «ninguna cifra de PDF usa esta etiqueta: compruebe su ortografía, el idioma y el rango --from/--to, o que el informe se haya importado»). Actualizar `EFFECT_TEXT` de `report.py` solo si hay una prueba que lo pida (`inactive` sigue existiendo en el vocabulario). La `next` de `valor override` para una clave de etiqueta (`cli.py`, rama `key_kind == "label"`) deja de decir «it changes nothing» y dice «run `valor pdf-recheck <empresa>`»; `test_a_label_key_override_is_stored_but_says_it_is_inactive` se reescribe como `test_a_label_key_override_says_to_run_pdf_recheck` (sin cifras de PDF sigue siendo `no_effect`, no `inactive`).

- [ ] **Step 4: Verlas pasar**; la suite entera (la prueba vieja que fija el texto `inactive` de una override de etiqueta cambia aquí) y `ruff`.

- [ ] **Step 5: Mutación `p6-6`**: «una override retirada sigue mapeando» y «la tabla de otra empresa se aplica a esta». → 2 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): the label table, and the label overrides come alive`.

---

### Task 7: Comprobaciones 0b y 0: consolidado y búsqueda en el texto

Spec, comprobaciones 0b y 0. Funciones puras sobre `text.py`: no tocan el almacén.

Decisiones fuera de la spec:

1. **`data/pdf_markers.toml`**: marcadores de consolidado y de matriz sola por idioma (`en`, `es`, `fr`, `de`, `it`), tal como los nombra la spec (consolidated, consolidado, consolidé, Konzern, consolidato, group / individual, société mère, Einzelabschluss, statutory, holding company…). Un marcador se busca como palabra, sin distinguir mayúsculas ni acentos.
2. **El encabezado de una página** son sus 12 primeras filas de texto. Una página de notas profunda que no tiene marcador **hereda** el de la página donde empieza su estado (`statements.<x>.pdf_page` del informe) si todas las páginas entre las dos están sin marcador de matriz sola; si el estado de partida no lleva marcador, falla. Un marcador de matriz sola en cualquiera de ellas falla (`not_consolidated`).
3. **Búsqueda (comprobación 0)**: la **fila** es la que contiene la etiqueta citada normalizada; si la etiqueta se parte en dos filas, la segunda lleva las cifras y se junta con la anterior cuando la anterior no tiene ninguna cifra. La **columna** se localiza por el encabezado: la fila de encima (hasta 25 filas) que lleva los dos años del informe o sus fechas de cierre. Se aceptan los años de `fiscal_year` y `fiscal_year − 1` **y** los de `period_end` y `period_end − 12 meses`: Inditex cierra el 31 de enero y etiqueta el ejercicio por el año en que empieza, así que un encabezado «31/01/2025», «31/01/2024» sobre un `fiscal_year` 2024 es el suyo. Para un intermedio, los dos periodos tal como los imprime. La cifra buscada debe estar en la fila **y** dentro de `COLUMN_TOLERANCE_PT = 24` puntos del borde derecho de su encabezado. Las razones: `no_text_layer`, `label_not_on_page`, `value_not_in_row`, `value_in_other_column`, `column_unknown`.
4. **El valor se compara como texto impreso**, no como `Decimal`, pero tras juntar las palabras: la fila se pasa por `text.figures` con el formato declarado del informe y se compara `printed.normalise(candidata)` con `printed.normalise(cifra)`. Así `91 354` (dos palabras en PyMuPDF, o con espacio duro) se encuentra, y `1,234` y `1.234` no se confunden. Una cifra que no cae en la columna citada pero sí en otra de la fila es `value_in_other_column`.

**Files:**
- Create: `src/valor/data/pdf_markers.toml`, `src/valor/pdf/checks.py`, `tests/test_pdf_check0.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `pdf.text` (Task 5), `pdf.candidates.Candidate`, `ReportHeader` (Task 4).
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
def test_a_figure_printed_with_a_space_of_thousands_is_found(): ...            # Nestlé: "91 354", thousands=" "
def test_a_figure_printed_with_a_non_breaking_space_in_parentheses_is_found(): ...
def test_a_figure_of_the_next_column_is_not_taken_for_one_split_by_a_space(): ...
def test_a_january_close_with_dated_column_headings_is_located(): ...          # «31/01/2025», «31/01/2024» sobre fiscal_year 2024
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `consolidated` y `text_lookup` en `checks.py` con los marcadores en `pdf_markers.toml` y las reglas de arriba; `Verdict.detail` lleva la fila y la columna que se miraron (para la cuarentena: «dónde se buscó»).

- [ ] **Step 4: Verlas pasar**, `ruff`.

- [ ] **Step 5: Mutación `p6-7`**: «la columna no se comprueba» (`text_lookup` acepta cualquier columna), «la fila no se comprueba», «la herencia del encabezado salta un marcador de matriz» y «una página sin capa pasa» y «las palabras partidas por un espacio de miles no se juntan». Las pruebas fijan la `why` exacta (`value_in_other_column`, `value_not_in_row`, `no_text_layer`): sin eso, la mutación de la página sin capa cae en `label_not_on_page` y sobrevive. → 5 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): checks 0b and 0, consolidated statements and the text lookup`.

---

### Task 8: Comprobación 1: identidades, tablas que suman y comprobaciones cruzadas

Spec, comprobación 1: balance, subtotales, caja; tolerancia de una unidad del último dígito por línea sumada; un subtotal derivado no cuenta; las líneas sin identidad (BPA, acciones, DPS, notas) necesitan una comprobación cruzada; «a line with neither an identity nor a cross-check cannot be `pdf_checked`».

Decisiones fuera de la spec (5 y 6 del plan): cuatro mecanismos, y una línea queda **cubierta** si participa en al menos una identidad, suma o cruce que **pasa**:

1. **Las identidades del plan de cuentas, con evaluador propio.** `integrity.check_integrity` no se usa. `pdf/identities.py` lee los datos de `integrity.identities(mapping)` (`terms`, `optional`, `skip_if_untagged`, `only_if_untagged`, `fallback_for` y `fallback_terms`, `anchor`) y los evalúa estrictos: todos los términos presentes (una línea `optional` ausente cuenta como cero y el resultado lo dice en `detail.assumed_absent`), sin `derive`, y sin `bridgeable`, `additive_parts`, `alternative_parts`, `assumed_zero` ni combinaciones de otros valores. Los términos con desplazamiento −1 salen de la **columna comparativa del mismo informe** (la caja inicial es el saldo comparativo) y se emparejan por fecha como `integrity._carried`, con `integrity.CARRY_MARGIN`; por eso el informe trae `period_start` y las fechas de su comparativa (Task 4). Sin eso, la identidad de caja de la spec («opening cash + net change + FX effect = closing cash») no cubriría nunca `cash_cf`, `cash_disposal_group` ni `fx_effect`. **La forma de esa identidad la declara el informe** (`net_change_includes_fx`, Task 4; decisión 20 del plan): el evaluador llama a `integrity.identities` con un sustituto del mapeo que solo lleva esa opción (nunca la `net_change_cash_includes_fx` del mapeo) y aplica **solo** la forma declarada, jamás las dos. `false` (la de la spec): `apertura + cambio neto + efecto del cambio = cierre` y `cambio neto = CFO + CFI + CFF`; `true`: `apertura + cambio neto = cierre` y `cambio neto = CFO + CFI + CFF + efecto del cambio`.
2. **Tolerancia**: la suma, por línea sumada, de `Reading.unit = 10^(−decimales impresos) × SCALES[scale]`, la unidad del último dígito impreso, que el PDF conoce exactamente (`12` en millones es 10^6, `1,000` en miles es 10^3, `6.16` en unidades es 0,01). Nunca `numbers.unit_of`, que la adivina por los ceros finales y se equivoca en las dos direcciones.
3. **Tablas que suman**: las candidatas con la misma `table` suman `in_total × valor impreso con su signo` de las `part` y deben igualar el valor impreso de la `total` (tolerancia: la suma de las `unit`). Una tabla sin `total`, o con dos, es un error de la candidata, no un pase: va a `Coverage.failed` con `check_id = "table_shape"` y sus candidatas, a la cuarentena con `check_failed = "table_shape"`. **Una candidata sin mapear (`label_not_mapped`) no cuenta en ninguna suma**: la tabla que la contiene queda `not_checked` y no cubre nada (si no, una fila de deuda sin mapear dejaría la tabla bien y la `st_debt` derivada sin esa fila, con la marca `P` limpia).
4. **Comprobaciones cruzadas** en `data/pdf_checks.toml` (decisión 6 del plan): BPA básico ≈ `net_profit_attrib / shares_basic` y diluido con `shares_diluted`, con la mayor de las holguras del 1 % o media unidad del último dígito del BPA; dividendos pagados de N ≈ (`dps` de N−1, más el a cuenta de N si lo da) × `shares_basic` de N al 5 %, que **solo avisa**. Una tabla de nota puede además declarar `ties_to` (una línea del plan: el total de D&A con `da_total` de la cara, el PP&E bruto menos la amortización con `ppe_net`), comparado con la cifra **leída en el mismo informe** o, si es un año ESEF, la oficial ESEF del mismo año; la oficial entra como parámetro (`official`), nunca se lee del almacén desde aquí.

**Files:**
- Create: `src/valor/data/pdf_checks.toml`, `src/valor/pdf/identities.py`, `tests/test_pdf_identities.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `integrity.identities`, `integrity.Identity`, `integrity.CARRY_MARGIN` (Plan 1; solo sus datos), `printed.SCALES` (Task 4), `Candidate` (Task 4), `checks.Verdict` (Task 7).
- Produces:
  - `identities.Reading(candidate: Candidate, line_item: str, value: Decimal, unit: Decimal, fiscal_year: int, period_start: date | None, period_end: date, column: str, report_id: str)` (cifras absolutas y con el signo que guarda el plan; `column` es `current` o `comparative`);
  - `identities.covering(readings: Sequence[Reading], chart: Chart, mapping: Mapping, *, layouts: Mapping[str, bool] = {}, unmapped_tables: Collection[tuple[str, str]] = (), official: Mapping[tuple[str, date], Decimal] = {}) -> Coverage` (`layouts`: `report_id` → `net_change_includes_fx`, `False` si falta; `unmapped_tables`: los `(report_id, table)` que contienen una candidata sin mapear), con `Coverage.covered: dict[str, list[str]]` (línea → identidades, sumas o cruces que la cubren y pasan), `Coverage.failed: list[Failure(check_id, lines, why)]`, `Coverage.not_checked: list[str]` y `Coverage.flags: list[CrossFlag(check_id, lines, why)]` (los avisos de la decisión 4: nunca quitan cobertura);
  - `identities.verdicts(readings, coverage) -> dict[str, Verdict]` por `cid`: pasa si su línea está cubierta y ninguna identidad o suma que la nombra falla; **falla** con `why = "identity"` si una que la nombra falla, con `why = "table_shape"` si la nombra una tabla sin total o con dos, y con `why = "no_check"` si no está cubierta; reutiliza `checks.Verdict` (`check="1"`).

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_pdf_identities.py`)

```python
def test_a_balanced_statement_covers_its_lines(): ...                              # acme_statements(2024)
def test_an_unbalanced_balance_sheet_fails_every_line_that_names_it(): ...         # un activo +1.000
def test_the_tolerance_is_one_unit_of_the_last_printed_digit_per_summed_line(): ... # 3 líneas, 1 + 1 + 1 pasa; 4 no
def test_the_tolerance_comes_from_the_declared_scale_and_the_printed_decimals_not_from_trailing_zeros(): ...  # «12» en millones y «1,000» en miles
def test_thousands_vs_millions_in_one_line_breaks_the_identity(): ...              # el error de escala de la lista de la spec
def test_a_table_that_sums_to_its_printed_total_covers_its_parts(): ...            # EBIT por una tabla `income`
def test_a_table_that_does_not_sum_fails_its_parts(): ...
def test_in_total_minus_one_subtracts_a_part(): ...
def test_a_table_without_a_total_or_with_two_is_a_candidate_error(): ...           # `Coverage.failed` con `table_shape`, y `verdicts` da `why = "table_shape"`, no `no_check`
def test_a_table_with_an_unmapped_row_is_not_checked_and_covers_nothing(): ...        # unmapped_tables: la fila de deuda sin mapear no deja pasar la suma
def test_a_line_in_no_identity_nor_table_cannot_be_covered(): ...                  # why == "no_check"
def test_a_zero_tied_to_no_identity_cannot_be_pdf_checked(): ...                   # capex 0 impreso como «0», sin identidad: no_check
def test_a_derived_other_line_cannot_make_a_subtotal_close(): ...                  # la spec: «a derived 'other' line»
def test_an_identity_with_a_missing_entry_is_not_checked_and_covers_nothing(): ... # falta un término: not_checked
def test_the_evaluator_has_none_of_the_xbrl_leniencies(): ...                      # un hueco igual a otro hecho (bridgeable) no pasa; partes alternativas no excusan
def test_the_cash_identity_closes_with_the_comparative_balance_as_opening_cash(): ...  # forma de la spec (false), con efecto del cambio distinto de cero: cash_cf, net_change_cash, fx_effect cubiertas
def test_a_report_that_declares_the_net_change_after_fx_closes_without_adding_fx(): ...  # net_change_includes_fx true, efecto del cambio distinto de cero
def test_a_wrong_declaration_of_the_cash_layout_fails_the_cash_identities_and_never_tries_the_other(): ...  # el estado cuadra en una forma y se declara la otra: falla y va a la cuarentena (identity); en las dos direcciones
def test_the_cash_identity_pairs_a_52_week_year_by_date_not_by_twelve_months(): ...
def test_a_report_without_an_fx_row_covers_cash_cf_through_the_cash_roll(): ...         # empresa sin efecto del cambio, declarada `true`: CFO 50, CFI −20, CFF −10, neto 20, caja 100 → 120; cash_cf cubierta
def test_the_same_report_declared_false_leaves_cash_cf_without_a_check(): ...             # documenta por qué la guía declara `true`: no_check
def test_eps_is_cross_checked_against_profit_and_weighted_shares(): ...            # pasa 1,00, falla 1,05
def test_eps_tolerance_is_the_larger_of_one_percent_and_half_the_last_printed_digit(): ...  # BPA 0,25 con dos decimales
def test_dividends_paid_compare_with_the_dps_of_the_previous_year_and_a_failure_only_flags(): ...
def test_a_failing_dividend_cross_check_does_not_quarantine_a_line_the_financing_table_covers(): ...
def test_a_passing_dividend_cross_check_covers_dps_and_a_failing_one_leaves_dps_uncovered(): ...
def test_a_note_table_ties_to_the_official_esef_total_when_given(): ...            # da_total oficial: pasa y falla
def test_a_swapped_pair_inside_a_subtotal_still_sums_and_is_left_to_check_0(): ... # documenta el límite: la suma no lo ve; lo ve la 0
def test_the_identities_never_call_derive(): ...                                   # monkeypatch de derive.* que lanza
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `identities.py` y `pdf_checks.toml`. Dentro de `covering`, una identidad con algún término ausente (y no `optional`) es `not_checked`: nunca cubre. Las identidades se evalúan por informe con la forma de su `layouts[report_id]`.

- [ ] **Step 4: Verlas pasar**, `ruff`.

- [ ] **Step 5: Mutación `p6-8`**: «la tolerancia es de dos unidades por línea», «la tolerancia sale de `unit_of`», «una identidad `not_checked` cubre» (la prueba del término ausente), «una tabla sin total pasa», «el cruce de dividendos que falla quita la cobertura a `dividends_paid`», «la identidad de caja ignora la declaración y usa siempre la forma de la spec», «la identidad de caja pasa si cuadra cualquiera de las dos formas» y «una tabla con una fila sin mapear cuenta». → 8 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): check 1, identities, tables that sum and the cross-checks`.

---

### Task 9: Comprobaciones 2 y 4: el comparativo y la continuidad de escala y moneda

Spec, comprobaciones 2 y 4. Funciones puras sobre lecturas ya hechas.

Decisiones fuera de la spec (7 y 9 del plan): una **lectura** es (línea, periodo, valor absoluto con signo del plan, informe, columna, página, candidata). Las claves de veredicto son `(línea, period_end, months)`: el semestre y el año del mismo cierre no comparten veredicto.

- **Anual y folleto**: la lectura `current` del informe de fin `E` se empareja, por línea, con la `comparative` del informe cuyo fin es `E + 12 meses`.
- **Intermedio** (la spec: «the prior year's same-period report as check 2»): la columna `comparative` del informe se empareja con la `current` del informe del mismo periodo del año anterior; una pareja que cuadra da la 2 a las lecturas actuales de **los dos** informes. Sin ese informe, la línea queda sin comprobación 2 (`pdf_single`).
- Los dos valores iguales (`numbers.same_value`): la comprobación 2 pasa para la línea.
- Distintos con `restatement_page` en la candidata comparativa y el estado reexpresado entero cuadrando (la Task 8 sobre las lecturas comparativas de ese informe): **reexpresión**; se usa el valor del informe nuevo, se guarda el original en `detail.original` con su informe, y la cifra lleva `Flag.RESTATED`.
- Distintos sin cita, o con cita pero el estado reexpresado no cuadra: `pdf_check_failed:comparative` en las dos lecturas.
- Una línea que el informe siguiente no repite: sin comprobación 2 (`line_not_in_next_report`), la línea queda `pdf_single`.
- **Comprobación 4**: por línea, años consecutivos con valores no nulos: si `|a/b|` está dentro de ±40 % de 10^k con k ∈ {3, 6, −3, −6}, falla (`scale`) salvo que el informe del año posterior traiga `scale_note_page`; si la moneda cambia, falla (`currency`) salvo que traiga `currency_change_page`. La moneda no se convierte nunca. Solo compara periodos de la misma longitud.

**Files:**
- Modify: `src/valor/pdf/checks.py`
- Create: `tests/test_pdf_check24.py`; `tools/mutations.toml` (filas)

**Interfaces:**
- Consumes: `identities.Reading`, `identities.covering` (Task 8), `numbers.same_value`.
- Produces:
  - `checks.Pair(line_item, period_end, months, first, second | None)`;
  - `checks.comparative(readings: Sequence[Reading], reports: Sequence[ReportHeader], chart, mapping) -> dict[tuple[str, date, int], Verdict]` (`check="2"`; `Verdict.detail` lleva `restated: bool`, `original: Decimal | None`, `used: "second"|"first"`, o `line_not_in_next_report`);
  - `checks.continuity(readings: Sequence[Reading], reports: Sequence[ReportHeader]) -> dict[tuple[str, date, int], Verdict]` (`check="4"`, `why` `scale` o `currency`).

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_pdf_check24.py`)

```python
def test_year_n_in_report_n_and_as_comparative_in_n_plus_1_passes_check_2(): ...
def test_a_mismatch_without_a_cited_page_fails_comparative(): ...                     # pdf_check_failed:comparative, ambas lecturas
def test_a_mismatch_with_a_cited_page_and_a_balanced_restated_statement_is_restated(): ... # valor del N+1, original guardado, Flag.RESTATED
def test_a_mismatch_with_a_cited_page_but_an_unbalanced_restated_statement_fails(): ...
def test_a_line_the_next_report_does_not_repeat_has_no_check_2(): ...                  # line_not_in_next_report
def test_the_last_year_without_report_n_plus_1_has_no_check_2(): ...
def test_an_interim_report_pairs_its_comparative_with_the_same_period_of_the_previous_year(): ...  # H1 2025 contra H1 2024
def test_an_interim_with_no_report_of_the_previous_year_has_no_check_2(): ...         # pdf_single hasta que existe
def test_an_interim_and_the_annual_of_the_same_close_do_not_share_a_verdict(): ...    # claves (línea, period_end, months)
def test_a_sudden_x1000_between_consecutive_years_fails_check_4(): ...
def test_x1000_explained_by_the_scale_note_page_passes(): ...
def test_a_currency_change_without_a_cited_page_fails_and_is_never_converted(): ...
def test_a_currency_change_with_the_cited_page_passes(): ...
def test_ordinary_growth_never_trips_check_4(): ...                                   # +80 % no es ×1000
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `comparative` y `continuity`.

- [ ] **Step 4: Verlas pasar**, `ruff`.

- [ ] **Step 5: Mutación `p6-9`**: «una discrepancia con cita pasa sin que el estado reexpresado cuadre», «la reexpresión usa el valor del informe viejo», «el cambio de moneda sin cita pasa» y «el semestre y el año comparten clave». → 4 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): checks 2 and 4, the comparative column and scale and currency continuity`.

---

### Task 10: `derive` también sobre las cifras de PDF

Ruling: los años en PDF **no pierden las líneas derivadas** (`total_liabilities`, `gross_profit`, `net_profit`, la deuda a corto). `derive` ya sabe hacerlas con las reglas de su docstring y de los arreglos 6840d26 (una derivada sustituye el marcador sin periodo del mismo cierre, también el de «sin informe del año») y cd31e86 (un hueco que no es «no etiquetada» —sin mapeo, conflicto— no se rellena a solas y el año deja **una** fila por línea y periodo; Grid se negaba a las dos). Esta tarea las abre a los tres estados de PDF; assemble (Task 11) la llama.

Decisiones fuera de la spec (19 del plan):

1. **`derive.USABLE`** pasa a `(OFFICIAL, OFFICIAL_INCONSISTENT, PDF_CHECKED, PDF_CHECKED_PARTIAL, PDF_SINGLE)`. Los hechos de ESEF y de la SEC no tienen los tres nuevos: su salida no cambia (las pruebas que ya hay lo dicen). Una cifra de PDF en cuarentena (`unverified`, sin valor) sigue siendo «existe pero no es usable»: la derivación se rechaza con `component_unusable:<línea>`, **nunca** la cuenta como cero; y una línea en cuarentena no se rellena (`_needs` es falso: no es `not_tagged`).
2. **El estado de una derivada es el más débil de sus entradas** (`calc.weakest`, el orden de `calc.STRENGTH`: oficial, `pdf_checked`, `pdf_checked_partial`, `pdf_single`, `official_inconsistent`): una entrada `pdf_checked_partial` o `pdf_single` la hace igual de débil. Hoy `_build` solo distingue oficial de inconsistente; para los hechos oficiales el resultado es idéntico.
3. **La marca de «derivada» se conserva**: `detail.derived` y `detail.components` quedan como están, y `calc.from_fact` los convierte en la nota `derived:identity` o `derived:sum`; la marca de su estado (`P`, `P½`, `P¹`) la da `marks.mark_of`. Una línea derivada de una cifra `P½` sale `P½` con la nota «derivada». Hereda también las banderas de sus entradas (`carve_out`, `interim`, `judgement`) y, un intermedio, `months`, `filed` y `form`, que `latest` lee.
4. **Ningún ciclo de importación**: `derive` importa `calc.weakest`; `calc` no importa `derive` (hoy lo importan `pipeline.py`, `esef/pipeline.py` y `capexzero.py`). Si al implementar hubiera un ciclo, `STRENGTH` y `weakest` pasan a `model.py` y `calc` las reexporta (`tests/test_calc*.py` no cambian).

**Files:**
- Modify: `src/valor/derive.py` (`USABLE`, `_build`, el docstring del módulo), `tests/test_derive.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `calc.weakest` (o `model.weakest` si hubo ciclo), `model.Status`.
- Produces: `derive.USABLE` ampliada y `_build` con el estado más débil; la firma de `derive(facts, elsewhere=())` no cambia.

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_derive.py`; un ayudante `pdf(fact, status)` rehace un hecho de los de la prueba con `dataclasses.replace(fact, source=Source.PDF, status=status)`)

```python
def test_gross_profit_derived_from_two_pdf_checked_inputs_is_pdf_checked(): ...        # source pdf, detail.derived y detail.components
def test_a_line_derived_with_one_pdf_checked_partial_input_is_partial(): ...            # revenue pdf_checked + cost_of_sales pdf_checked_partial → pdf_checked_partial
def test_a_line_derived_with_one_pdf_single_input_is_single(): ...
def test_the_weakest_status_wins_whatever_the_order_of_the_inputs(): ...                # parametrizado: las dos órdenes de las entradas
def test_a_derived_pdf_figure_keeps_the_carve_out_interim_and_judgement_flags(): ...
def test_a_derived_pdf_interim_flow_keeps_its_months_filed_and_form(): ...
def test_a_quarantined_pdf_input_refuses_the_derivation_instead_of_counting_as_zero(): ...   # UNVERIFIED sin valor → component_unusable:cost_of_sales
def test_a_quarantined_pdf_line_is_never_filled_by_a_derivation(): ...                  # gross_profit unverified con revenue y coste buenos: se queda como está (cd31e86)
def test_a_pdf_line_never_read_is_derived_and_leaves_one_row_for_the_period(): ...       # 6840d26 y cd31e86: una fila por línea y periodo, y Grid(out) no lanza
def test_a_derived_pdf_figure_reads_in_calc_with_its_pdf_status_and_the_derived_note(): ...  # Grid.v(...).status == pdf_checked_partial, notes == (DERIVED_IDENTITY,)
def test_the_derived_status_of_official_facts_is_unchanged(): ...                       # official_inconsistent sigue siendo el más débil; oficial sigue siendo oficial
```

- [ ] **Step 2: Verlas fallar.** `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_derive.py` → `FAILED` (el estado sale `official`, y una entrada de PDF se rechaza por no usable).

- [ ] **Step 3: Implementar.** En `derive.py`: `USABLE` con los tres estados de PDF; en `_build`, el bloque `weakest = (...)` pasa a `status = weakest(f.status for _, f in parts)` y `status=status` en el `Fact`; el docstring del módulo dice que las mismas reglas valen para PDF y que el estado de la derivada es el más débil. Comprobar `.venv/bin/python -c "import valor.derive, valor.calc"` (decisión 4). Si `Grid` exige algo más de una cifra de PDF, se anota en el informe de la tarea.

- [ ] **Step 4: Verlas pasar**; la suite entera (`-p no:cacheprovider`, ningún `failed`: las pruebas de ESEF y de la SEC no deben cambiar) y `ruff`.

- [ ] **Step 5: Mutación `p6-10`**: «el estado derivado es siempre `official`» (la línea `status=status` vuelve a `Status.OFFICIAL`), «los estados de PDF no son usables» (`USABLE` sin ellos) y «el estado derivado es el de la primera entrada». → 3 `KILLED`.

- [ ] **Step 6: Commit** `feat(derive): derive lines on PDF figures, with the weakest status of their inputs`.

---

### Task 11: El ensamblado: comprobación 3, estados, `carve_out`, intermedios y cuarentena

La spec: comprobación 3, el reparto de estados, los años cortos con `carve_out`, los intermedios, la cuarentena. Esta tarea es la función que, dadas las candidatas guardadas de una empresa, devuelve sus hechos y su cuarentena. **Pura**: no toca el almacén ni la red.

Decisiones fuera de la spec (1, 7, 8, 9, 13, 14 y 19 del plan):

- **Agrupar antes de comprobar.** Las lecturas se agrupan por (línea, `period_start`, `period_end`, informe). Si dos o más coinciden (`same_value`), es una cifra y las demás van a `detail.also_read`; cuenta como comprobación cruzada que pasa. Si discrepan, la línea queda `Fact(UNVERIFIED, reason="pdf_check_failed:duplicate_disagrees")` y todas las lecturas van a la cuarentena. Así `fact_key` nunca choca ni gana «la última».
- **Comprobación 3** compara el último año anterior a ESEF **que hay en PDF** con el comparativo que el primer informe ESEF etiqueta para ese año, línea a línea (los hechos ESEF del mismo `period_end`, con valor, en la misma moneda). Un fallo deja `unverified` con `pdf_check_failed:esef_overlap` los años en PDF que imprimen **esa línea con la misma etiqueta normalizada en la misma sección** (el diseño); si la etiqueta de ese año no se puede distinguir, todos los años en PDF de la empresa. Una línea del solapamiento que el ESEF no tiene (`note_only`, no etiquetada) no se compara y no falla, **pero tampoco queda `pdf_checked`** (tabla siguiente). `net_change_cash` de un informe con `net_change_includes_fx = false` ya está guardado en la forma del mapeo (impreso + `fx_effect` del mismo informe y año, con `detail.as_printed`: decisión 20) y se compara tal cual con el ESEF; una cifra sin conversión (`detail.not_converted`) queda `not_compared`. **El primer informe ESEF es el informe N+1 del último año anterior a ESEF**: su comparativo hace de comprobación 2 y de 3 a la vez (es la misma comparación), así que ese año puede ser `direct` sin que exista un segundo PDF. **Una discrepancia en ese caso se registra como `pdf_check_failed:esef_overlap`** (extiende el `unverified` por diseño), nunca como `restated` ni `comparative`: no hay candidata de N+1 que cite una reexpresión. La Ficha dice, para ese año, que la comprobación 2 y la 3 fueron la misma comparación.
- **Estados** de una línea de un año con candidata leída, identificada y que pasa 0b, 0, 1 y 4:

| Caso | Estado | `detail.esef_overlap` |
|---|---|---|
| sin comprobación 2 (no hay informe siguiente, o no repite la línea) | `pdf_single` | motivo en `detail.check2` |
| el último año anterior a ESEF, y el comparativo del primer ESEF no etiqueta la línea (no hay PDF de N+1) | `pdf_single` | `detail.check2 = "esef_comparative_untagged"`; sube si se importa el PDF de N+1 |
| pasa 2 (el último año anterior a ESEF: pasa la 3, que hace de 2 con el comparativo del primer ESEF); es el año que la 3 comparó y pasó, para esa línea | `pdf_checked` | `direct` |
| pasa 2; otro año pre-ESEF con el mismo diseño que una 3 que pasó | `pdf_checked` | `design` |
| pasa 2; la línea no está etiquetada en el comparativo ESEF | `pdf_checked_partial` | `not_compared` |
| pasa 2; año con otra etiqueta que la de la pasada | `pdf_checked_partial` | `other_layout` |
| pasa 2; año que el ESEF informa por su cuenta (relleno `note_only`) | `pdf_checked_partial` | `esef_year`; `pdf_checked` solo si su `ties_to` contra la cifra oficial cuadra: `tied_to_official` |
| pasa 2; ningún año en PDF cae en el comparativo del primer ESEF | `pdf_checked_partial` | `no_overlap_year` |
| pasa 2; empresa suiza (`country == "CH"`) | `pdf_checked_partial` | `not_applicable` |
| pasa 2; empresa de la UE sin informe ESEF guardado | `pdf_checked_partial` | `no_esef_report` |
| intermedio que pasa 2 | `pdf_checked_partial` | `not_applicable_interim` |

  Cada cifra lleva en `detail.esef_overlap` esa clave y, para `direct` y `design`, el año que la pasada avaló directamente (`{"year": Y, "direct": bool}`).
- **`carve_out`**: el informe `prospectus` con `carve_out: true` marca sus años con `Flag.CARVE_OUT`; la comprobación 2 de su último año es el comparativo del primer informe `annual` posterior; sin él, `pdf_single`.
- **Intermedios**: `kind = interim` → `Flag.INTERIM`, `detail = {months, filed (= published), form: "pdf-interim", fiscal_year, report}`; flujos con `period_start`, saldos con `None`; su comprobación 2 es la de la Task 9; no tienen comprobación 3. **Tope**: un intermedio solo se avala por su comparativo del año anterior (la spec, literal), así que ninguna de sus cifras pasa de `pdf_checked_partial`, ni con los dos informes a la vista.
- **Un año en dos informes**: se usa el del informe más reciente que lo presenta (la regla de siempre), con el otro en `detail.also_read`.
- **Cuarentena**: toda candidata que falla 0b, 0, 1 o 4, o cuyo año falla 2 o 3, va a `QuarantineRow(report_id, cid, line_item, check_failed, why, body)`; y su cifra es un `Fact(status=UNVERIFIED, value=None, reason="pdf_check_failed:<cuál>")` con `page` y `label`. **Una etiqueta sin línea no es un hecho**: no hay `line_item` que ponerle y `fact_key` chocaría con la siguiente; va solo a la cuarentena (`line_item=None`, `check_failed="label_not_mapped"`) y a `Assembled.summary["label_not_mapped"]`, de donde `gaps` la lista.
- **Las líneas derivadas** (decisión 19 del plan): al final, tras dar su estado a cada cifra, `derive(anual, elsewhere=intermedio)` y `derive(intermedio, elsewhere=anual)` sobre los hechos de PDF de la empresa (la forma de `pipeline.py`; Task 10). `total_liabilities`, `gross_profit`, `net_profit` y la deuda a corto salen en los años de PDF **por las reglas de siempre** de `derive`, incluidas las de 6840d26 y cd31e86 (una fila por línea y periodo; ningún hueco rellenado a solas). El estado de la derivada es el **más débil de sus entradas** y lleva `detail.derived`, así que sale con la nota «derivada» y la marca de su estado; hereda las banderas (`carve_out`, `interim`, `judgement`) y el periodo de sus entradas. Corre **después** de la comprobación 1 y la derivada no es una `Reading`: no cubre ninguna identidad ni ningún cruce. Una entrada en cuarentena (`unverified`, sin valor) hace que `derive` rechace la derivación con `component_unusable:<línea>`: nunca la cuenta como cero. Su `detail.esef_overlap` es el de la entrada que le da el estado (la primera de sus componentes si empatan). `derive` arma el `detail` de la derivada de cero (`_build`) y la Task 10 no lo toca, así que **`assemble` lo copia después de llamarla**: a cada hecho con `detail.derived` le pone `esef_overlap` y `report` del componente que le da el estado, buscado por `detail.components`.

**Files:**
- Create: `src/valor/pdf/assemble.py`, `tests/test_pdf_assemble.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `store.PdfReport` (Task 3), `Candidate`/`ReportHeader` (Task 4), `labels.LabelTable` (Task 6), `checks.*` (Tasks 7 y 9), `identities.*` (Task 8), `derive.derive` (Task 10), `model.Fact`.
- Produces:
  - `assemble.QuarantineRow` (congelada);
  - `assemble.Assembled(facts: list[Fact], quarantine: list[QuarantineRow], summary: dict)` (`summary` lleva por año: informes, estado de cada línea contado, `esef_overlap`, `carve_out`; y `label_not_mapped: [{report_id, cid, label}]`);
  - `assemble.assemble(company: Company, reports: Sequence[tuple[PdfReport, Sequence[tuple[str, dict]]]], pdf_dir: Path, *, labels: LabelTable, chart: Chart, mapping: Mapping, overrides: Sequence[Override], esef_facts: Sequence[Fact] = ()) -> Assembled`. `pdf_dir` es donde está la copia de cada PDF (`<report_id>.pdf`).

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_pdf_assemble.py`, con `acme_*`: informes de 2022, 2023 y 2024)

```python
def test_three_consecutive_reports_give_checked_years_and_a_single_last_year(): ...   # 2022, 2023 pdf_checked_partial (sin ESEF), 2024 pdf_single
def test_a_report_n_plus_1_upgrades_pdf_single_to_pdf_checked(): ...                  # Review Focus 5
def test_a_swiss_company_never_gets_pdf_checked(): ...                                  # country CH → partial, esef_overlap not_applicable
def test_an_eu_company_without_an_esef_report_is_partial_with_the_reason(): ...        # decisión 8, no_esef_report
def test_check_3_passes_when_the_last_pre_esef_year_matches_the_first_esef_comparative(): ...  # direct
def test_a_year_that_shares_the_layout_of_a_passing_check_3_is_checked_by_design(): ...        # design, con el año avalado
def test_check_3_failing_leaves_the_years_that_share_the_layout_unverified(): ...
def test_check_3_failing_with_an_indistinguishable_layout_leaves_every_pdf_year_unverified(): ...
def test_a_year_with_another_layout_is_partial_not_checked(): ...                       # other_layout; Review Focus 8
def test_a_line_the_esef_comparative_does_not_tag_is_partial_not_checked(): ...         # not_compared: un año con PDF de N+1 que pasa 2 (p. ej. 2018 con el PDF 2019); Review Focus 8
def test_the_last_pre_esef_year_line_the_esef_comparative_does_not_tag_is_single_with_its_reason(): ...  # dep_ppe de Inditex 2019: pdf_single, detail.check2 = esef_comparative_untagged
def test_a_mismatch_against_the_first_esef_comparative_is_esef_overlap_never_restated(): ...              # unverified:pdf_check_failed:esef_overlap
def test_a_note_only_year_filled_from_the_pdf_is_partial_with_esef_year(): ...          # Review Focus 8
def test_a_note_table_that_ties_to_the_official_figure_counts_as_check_3(): ...         # tied_to_official
def test_no_pre_esef_year_in_the_pdfs_gives_partial_no_overlap_year(): ...
def test_a_pass_of_check_3_says_which_year_it_vouches_for_directly(): ...
def test_the_last_pre_esef_year_is_checked_directly_by_the_first_esef_comparative_without_a_second_pdf_report(): ...  # Inditex 2019: pdf_checked, direct, sin el PDF del FY2020
def test_a_net_change_declared_before_fx_is_stored_after_fx_with_the_printed_value_in_as_printed(): ...  # impreso + fx_effect; detail.as_printed y detail.net_change_includes_fx
def test_check_3_compares_the_converted_net_change_directly_with_the_esef_one(): ...                       # después del efecto del cambio en los dos lados
def test_a_net_change_before_fx_without_a_read_fx_effect_is_not_converted_and_is_not_compared(): ...      # detail.not_converted = no_fx_effect; not_compared
def test_the_same_figure_twice_in_a_report_is_one_figure_with_its_twin_in_also_read(): ...  # beneficio en la cuenta de resultados y en el estado de flujos; Review Focus 9
def test_two_readings_that_disagree_quarantine_both(): ...                              # duplicate_disagrees; Review Focus 9
def test_gross_profit_is_derived_in_a_pdf_year_from_two_checked_figures_and_is_checked(): ...        # Task 10 sobre hechos reales de assemble: detail.derived y componentes
def test_a_line_derived_from_a_partial_input_is_partial_and_names_why_in_esef_overlap(): ...         # Review Focus 10
def test_a_derived_line_is_not_a_reading_so_it_covers_no_identity_and_no_cross_check(): ...
def test_a_quarantined_input_leaves_the_line_without_a_derived_figure_and_says_why(): ...            # component_unusable, nunca un cero
def test_the_derived_figure_of_a_carve_out_or_interim_year_keeps_the_flags_and_the_period(): ...
def test_an_interim_never_reaches_pdf_checked_even_when_both_reports_are_present(): ...              # el tope literal de la spec
def test_a_candidate_that_fails_check_0_is_quarantined_and_its_year_line_unverified(): ...
def test_the_quarantined_candidate_keeps_its_body_and_the_failing_check(): ...
def test_an_unmapped_label_goes_to_the_quarantine_and_the_summary_and_is_no_fact(): ...  # line_item None; ningún Fact
def test_two_unmapped_labels_in_one_report_do_not_collide(): ...                         # fact_key nunca se toca
def test_a_label_override_maps_the_row_marks_it_j_and_names_the_override(): ...
def test_a_prospectus_with_carve_out_marks_its_years_and_its_check_2_is_the_first_standalone_comparative(): ...
def test_a_carve_out_year_without_the_first_standalone_report_is_pdf_single(): ...
def test_an_interim_report_is_flagged_interim_and_carries_months_filed_form_and_period_start(): ...
def test_an_interim_that_passes_check_2_is_partial_and_one_without_the_previous_year_is_single(): ...
def test_an_interim_and_the_annual_of_the_same_close_are_two_facts_not_a_collision(): ...  # period_start distinto
def test_a_year_in_two_reports_takes_the_most_recent_and_keeps_the_other_as_also_read(): ...
def test_the_same_inputs_give_the_same_output(): ...                                    # determinista: dos corridas, hechos idénticos
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `assemble.py`: lee el PDF de cada informe de `pdf_dir`, convierte candidatas en `Reading`s con `printed.parse` y `printed.absolute` (cualquier `PrintedError` es una candidata en cuarentena con `check_failed = "printed"`), lleva el valor al signo que guarda el plan con `Mapped.sign`, agrupa los duplicados, corre 0b, 0, 1, 4, luego 2 por parejas y 3, aplica la tabla de estados y escribe los `Fact` (`Source.PDF`, `document = report_id`, `page`, `label`, `detail = {report, column, printed, scale, checks: {...}, esef_overlap}`). La cifra de una override de etiqueta lleva `Flag.JUDGEMENT` y `detail.override_id`. Llama a `identities.covering` con `layouts={report_id: header.net_change_includes_fx}` y con `unmapped_tables` (las `(report_id, table)` con una candidata sin línea). Al terminar, tras `derive`, copia `esef_overlap` y `report` a cada hecho derivado (la decisión de arriba).

- [ ] **Step 4: Verlas pasar**, `ruff`.

- [ ] **Step 5: Mutación `p6-11`**: «`pdf_single` sin informe N+1 se promociona a `pdf_checked`», «una suiza obtiene `pdf_checked`», «una línea que la 3 no comparó sale `pdf_checked`», «el fallo de la comprobación 3 deja los años en PDF sin tocar», «el año de un carve-out pierde su `Flag.CARVE_OUT`», «una candidata en cuarentena sigue dando valor», «gana la última de dos lecturas que discrepan», «una etiqueta sin mapear se guarda como hecho», «`assemble` no deriva en los años de PDF», «la cifra derivada de una `pdf_checked_partial` sale `pdf_checked`», «el último año anterior a ESEF sin PDF N+1 queda `pdf_single`» y «`assemble` guarda el cambio neto antes del efecto del cambio sin convertirlo» y «una discrepancia con el comparativo del primer ESEF se anota como `restated`». → 13 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): assembly, check 3, the statuses, carve-out, interim and the quarantine`.

---

### Task 12: El PDF dentro del análisis: unión con la fuente primaria, marcas y Ficha

Hasta aquí las cifras de PDF son una fuente que nadie lee. Esta tarea las pone donde la decisión 2 del plan dice y les da sus marcas.

Decisiones fuera de la spec (2, 8, 9, 10, 13, 19 y 20 del plan):

- **`merge_pdf(primary, pdf, own_years, own_currency)`**: (a) un año que la primaria **no tiene** (ni informe propio ni comparativo: el relleno `no_filing_for_year`) y que el PDF informa con al menos una cifra con valor se toma **entero** del PDF, nunca línea a línea, solo en la misma moneda (en otra, se dice y se deja fuera); un año sin ninguna cifra con valor en el PDF se queda como está y `left_out` lo dice. (b) Un año que la primaria informa: donde su cifra de una línea `note_only` tiene `reason == NOTE_ONLY`, se toma la cifra del PDF **si** `NOTE_ONLY_FROM_PDF` y la cifra tiene valor, con `detail.filled_from = "pdf"`. (c) Un año que la primaria tiene **solo como comparativo** de un informe posterior (no está en `own_years`: el 2019 de Inditex, cuyo primer ESEF es el FY2020, aunque `precedence._reported` lo cuente como «informado») **conserva sus cifras ESEF**: una cifra XBRL con valor no se sustituye, ni aunque la comprobación 3 falle en esa línea (la cifra de PDF queda `unverified` y el ESEF se queda; el PDF sigue sirviendo a la comprobación 3, que ya corrió en `assemble`). El PDF rellena **solo las líneas que ese año no tiene**: fila ausente o `MISSING` con `reason == NO_FILING_FOR_YEAR` (la razón que `normalise` da a lo que un comparativo no etiqueta: `NOT_TAGGED` y `NOTE_ONLY` solo salen en un año propio, `own = end in labels.own`; nunca se rellena un `conflict`, un `no_mapping` ni ninguna otra razón), cada una con su estado y su `esef_overlap` (normalmente `not_compared`), y **sustituye la fila sin valor** para que `Grid` no vea dos cifras de una línea y un año. Un hueco `not_tagged` de un año **propio** no se rellena, y el `note_only` de un año propio es el caso (b). Aquí el relleno es línea a línea por decisión de este plan (la spec no distingue), y cada línea lleva su fuente. (d) En todo lo demás, la cifra de la primaria. Una cifra oficial jamás se sustituye.
- **`cli._facts`** compone: las propias → el contraste de la SEC si lo hay (`precedence.merge`) → `merge_pdf`, con `own_years` de `detail.esef.reports` como hace `cli._merged` (para una empresa de la SEC, `None`: todo año con una cifra). Los intermedios: las cifras de PDF intermedias se añaden a las propias intermedias. **`latest.py` aprende a armar el LTM con ellas**: `_basis_difference` compara el `concept` y los `component_concepts` solo cuando **ninguna** de las dos piezas es `Source.PDF` (un hecho de PDF no tiene concepto, y la línea es la misma por construcción), y compara siempre la unidad (la moneda) y los `basis_events`; si las piezas vienen de fuentes distintas, el LTM lleva la nota `ltm:mixed_sources` y `detail.mixed_sources` con las fuentes, y su estado es el de la pieza más débil (`calc`). La Ficha dice que un LTM con piezas de ESEF y de PDF mezcla fuentes. **`latest.check_period` deja fuera las cifras con `detail.not_converted`** (un cambio neto antes del efecto del cambio sin `fx_effect` leído) y `report.accounts_tables` anota esa fila «antes del efecto del cambio» (decisión 20).
- **Una empresa solo en PDF** (`detail.source == "pdf"`) lee sus cifras de `Source.PDF` sin unión.
- **`integrity._usable`** acepta también los tres estados de PDF (sin tocar la marca `official_inconsistent`: una cifra de PDF que falló una identidad no llega al almacén), para que `latest` compruebe las identidades de un intermedio en PDF.
- **Marcas**: `P`, `P½`, `P¹` en `mark_of` y en `legend()`, y `C` para `Flag.CARVE_OUT`; `LEGEND` y `LEGEND_ES` con las mismas claves en el mismo orden (`✓, ✓!, Q, P, P½, P¹, E, J, R, G, S, N, M, C, —`). **`Q` no tapa el estado del PDF**: un ratio de mercado sobre un balance en PDF lleva `Q` y detrás la marca del PDF (`QP½`). `legend()` deja de partir la marca por posición (con `P½` de dos caracteres no vale) y la separa con `marks.split_mark(mark) -> list[str]` (regex `Q!?|✓!?|P[½¹]?|—|[EJRGSNMC]`).
- **La Ficha** (`identity_tables`): `SOURCE_NAME["pdf"]`; una fila «Años en PDF por estado» (`pdf_checked` / `parcial` / `única`); la frase de la comprobación 3 («una pasada del solapamiento con ESEF avala directamente un solo año; los demás años de su diseño lo heredan») cuando `identity["pdf"]["esef_overlap"]` existe; otra fila con las cifras que la 3 no miró y su motivo (`not_compared`, `other_layout`, `esef_year`); los años `carve_out` con su nota; una nota de que **las líneas derivadas** (`total_liabilities`, `gross_profit`, `net_profit`, deuda a corto) salen también en los años de PDF, con el estado de su entrada más débil y la nota «derivada»; y, cuando hay un intermedio en PDF, la frase «un informe intermedio se avala solo por su comparativo del año anterior: no pasa de `P½`».
- **`report.py`**: `SOURCE_KIND["pdf_report"] = "informe PDF"` (el `kind` del `Document` de la Task 15) y entradas de `GAP_TEXT` para `pdf_check_failed:` (con el código de la comprobación que falló) y `label_not_mapped`, que si no saldrían con el texto genérico.

**Files:**
- Create: `src/valor/pdf/merge.py`, `tests/test_pdf_merge.py`
- Modify: `src/valor/marks.py`, `src/valor/integrity.py` (`_usable`), `src/valor/latest.py` (`_basis_difference`, `ltm_line`, `check_period`), `src/valor/precedence.py` (`_reported` pasa a `reported_years`, sin cambiar su comportamiento), `src/valor/cli.py` (`_facts`, `_identity`, `_own_facts`), `src/valor/report.py` (`SOURCE_NAME`, `SOURCE_KIND`, `GAP_TEXT`, `identity_tables`), `tests/test_marks.py`, `tests/test_labels.py`, `tests/test_report_cli.py`, `tests/test_latest.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `precedence.reported_years`, `model.NOTE_ONLY`, `Fact`.
- Produces:
  - `merge.NOTE_ONLY_FROM_PDF: bool = True`;
  - `merge.merge_pdf(primary: list[Fact], pdf: list[Fact], own_years: Iterable[int] | None, own_currency: str | None) -> tuple[list[Fact], dict[str, Any]]` (resumen: `pdf_years`, `note_only_filled: [{line_item, fiscal_year}]`, `left_out: [{fiscal_year, why}]`);
  - `marks.mark_of(...)` con las marcas nuevas; `marks.PDF_MARK = {Status.PDF_CHECKED: "P", Status.PDF_CHECKED_PARTIAL: "P½", Status.PDF_SINGLE: "P¹"}`; `marks.split_mark(mark: str) -> list[str]`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

`tests/test_pdf_merge.py`:

```python
def test_a_year_the_primary_does_not_have_is_taken_whole_from_the_pdf(): ...
def test_a_comparative_only_esef_year_keeps_its_esef_figures_even_when_check_3_failed_on_that_line(): ...  # 2019 de Inditex (no está en own_years, aunque `_reported` lo cuente): el revenue ESEF se queda
def test_a_comparative_only_esef_year_takes_from_the_pdf_only_the_lines_it_lacks(): ...              # las líneas `no_filing_for_year` del comparativo, con la fila 2019 construida **con `normalise`** sobre un ESEF cuyo comparativo no etiqueta la línea (no a mano); cada una con su estado, y la fila sin valor desaparece (Grid ve una cifra por línea)
def test_an_own_year_does_not_get_its_not_tagged_gaps_filled_from_the_pdf(): ...                       # `not_tagged` de un año propio se queda; solo la `note_only` entra, por (b)
def test_a_comparative_only_year_line_the_pdf_has_unverified_stays_a_gap(): ...
def test_a_pdf_year_in_another_currency_is_left_out_and_said_never_converted(): ...
def test_a_pdf_figure_never_replaces_an_official_esef_one(): ...                      # Review Focus 6
def test_a_note_only_gap_is_filled_by_a_checked_pdf_figure_and_says_so(): ...
def test_a_note_only_gap_stays_a_gap_when_the_pdf_figure_is_unverified(): ...
def test_turning_the_ruling_off_leaves_every_note_only_gap_alone(): ...              # monkeypatch NOTE_ONLY_FROM_PDF = False
def test_a_year_the_primary_does_not_have_is_never_half_from_each_source(): ...                      # el relleno línea a línea solo existe para los huecos de un año que la primaria sí informa (b y c)
def test_a_company_only_in_pdf_reads_its_pdf_figures_without_a_merge(): ...
def test_the_interim_pdf_figures_reach_latest(): ...                                 # latest(...)["available"] True, report.document == informe, los flujos llevan period_start y **el valor del LTM** (fy + ytd - prior_ytd), no solo `available`
def test_an_ltm_of_an_esef_annual_and_two_pdf_half_years_has_its_value_and_says_it_mixes_sources(): ...  # tests/test_latest.py: 1000 + 500 - 450 = 1050, estado `pdf_checked_partial`, nota `ltm:mixed_sources`
def test_an_ltm_still_refuses_a_pdf_piece_of_another_currency(): ...                    # ltm_basis_differs:unit, y el concepto distinto entre piezas ESEF sigue rechazándose
def test_an_ltm_of_three_pdf_pieces_has_its_value_and_no_mixed_sources_note(): ...      # empresa solo en PDF
def test_a_pdf_interim_printed_before_fx_passes_its_cash_identity_in_latest(): ...       # tests/test_latest.py: CFO+CFI+CFF=100, efecto −5, impreso 100, guardado 95: cf_net_change pass
def test_a_not_converted_net_change_is_left_out_of_the_interim_identities(): ...         # tests/test_latest.py: detail.not_converted
def test_the_metrics_of_a_pdf_year_carry_the_weakest_status(): ...                   # P½ en un ratio de años ✓ y P½
def test_a_year_taken_from_the_pdf_brings_its_derived_lines_and_none_of_the_primarys_placeholders(): ...  # 6840d26: Grid no ve dos cifras de una línea
def test_a_ratio_on_a_derived_pdf_line_carries_the_derived_note_and_the_pdf_mark(): ...
```

`tests/test_marks.py` / `tests/test_labels.py`:

```python
def test_the_pdf_statuses_have_their_marks(): ...                    # P, P½, P¹; con E o J: «PJ»
def test_a_market_figure_on_a_pdf_balance_keeps_the_pdf_state_after_Q(): ...         # «QP½»
def test_a_carve_out_figure_has_the_mark_C(): ...
def test_legend_and_legend_es_keep_the_same_keys_in_the_same_order_with_the_new_marks(): ...
def test_legend_explains_only_the_pdf_marks_that_appear(): ...       # también para «QP½» y «P½JR»
def test_split_mark_separates_two_character_marks(): ...
```

`tests/test_report_cli.py` (la Ficha y «Lo que no sé»):

```python
def test_the_identity_table_says_the_years_by_pdf_status_and_the_overlap_caveat(): ...
def test_the_identity_table_lists_the_figures_check_3_did_not_look_at_with_their_reason(): ...
def test_the_identity_table_says_derived_pdf_lines_take_the_weakest_status_of_their_inputs(): ...
def test_the_identity_table_says_the_last_pre_esef_year_had_check_2_and_3_as_one_comparison(): ...
def test_the_identity_table_says_an_interim_is_vouched_only_through_its_prior_year_comparative(): ...   # y que no pasa de P½
def test_the_net_change_row_is_after_fx_in_every_year_of_the_accounts_table(): ...      # un año ESEF y un año PDF declarado antes del efecto; la no convertida lleva su nota
def test_a_pdf_check_failed_gap_and_a_label_not_mapped_gap_have_their_own_text(): ...     # GAP_TEXT
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `merge.py`; editar `marks.mark_of` y `legend()` con `split_mark`, `_SUFFIX` (añadir `(Flag.CARVE_OUT, "C")` tras `M`), `LEGEND` y `LEGEND_ES`, `integrity._usable`, `latest._basis_difference` (y la nota `ltm:mixed_sources`), `cli._facts` y `report.identity_tables`/`GAP_TEXT`/`SOURCE_KIND`. Se mantiene `report-tables` (sin cambio de forma de la salida salvo las filas nuevas).

- [ ] **Step 4: Verlas pasar**; la suite entera (ningún `failed`: las pruebas que cuentan las claves de `LEGEND` se actualizan en esta tarea, y los datos dorados de Apple no cambian de marca) y `ruff`.

- [ ] **Step 5: Mutación `p6-12`**: «una cifra de PDF sustituye a una oficial de ESEF», «`NOTE_ONLY_FROM_PDF` no se mira», «un año de solo comparativo ESEF pierde sus cifras ESEF frente al PDF (se toma entero)», «un hueco no etiquetado de un año propio se rellena del PDF», «un año de otra moneda se convierte», «`P½` se pinta como `P`», «`Q` pierde la marca del PDF», «el intermedio de PDF no llega a `latest`», «el LTM compara el concepto con una pieza de PDF» (la fila de `latest.py`, con `tests/test_latest.py`), «`latest.check_period` incluye una cifra de cambio neto no convertida», «un año de solo comparativo no rellena sus líneas sin etiquetar» y «el hueco de la primaria se queda junto a la derivada del PDF». → 12 `KILLED`.

- [ ] **Step 6: Commit** `feat(pdf): the PDF years and note-only figures in the analysis, their marks and the Ficha`.

---

### Task 13: Aviso de actividades interrumpidas (Unilever 2025)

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

- [ ] **Step 5: Mutación `p6-13`**: «un cero avisa» y «un año sin valor afirma que no hay». → 2 `KILLED`.

- [ ] **Step 6: Commit** `feat: warn about a year that mixes continuing and discontinued operations`.

---

### Task 14: La línea de órdenes (1): `pdf-fetch`, `pdf-locate` y `pdf-rasterise`

Spec, «Interfaces» y decisión 0003. Tres órdenes que ponen un PDF en el disco y sus páginas en PNG, sin tocar el almacén. `cli.py` solo parsea y emite: el trabajo está en `valor.pdf.fetch` (Task 1) y `valor.pdf.text` (Task 5).

Decisiones fuera de la spec:

1. **`valor pdf-fetch <url>`** (decisión 16 del plan): baja el PDF con `valor.pdf.fetch.fetch_pdf` (Task 1) a `<docs_dir>/pdf/<sha256>.pdf` y responde `{path, sha256, bytes, pages, text_layer_pages, url}`. Es la única forma de poner un PDF en disco bajo `Bash(valor:*)`. Códigos: `pdf_refused` (403 o 429: el mensaje dice que la skill para y pide el fichero a Josemi), `pdf_too_large`, `pdf_not_a_pdf`, `pdf_offline`.
2. **`valor pdf-locate <pdf> <printed-page>`** responde `{pdf_pages: [...], text_layer: bool, pdf_sha256}`; **`valor pdf-rasterise <pdf> --pages 5-7 <carpeta>`** escribe `page-005.png`… a `RASTER_DPI` (decisión 18; se niega con `pages_not_empty` si la carpeta tiene algo, como `pdf-pages`), responde `pdf_sha256` (lo que la skill copia en `report.sha256`) y deja `rasterised.json` en la carpeta (para quien mire) **y** el registro que usa el motor, `<docs_dir>/pdf/<sha256>.rasterised.json`, con `{"pdf_sha256": …, "pages": […], "dpi": 200}`: cada llamada **añade** sus páginas a las que ya había (la skill rasteriza por tandas) y `pdf-import` lo encuentra por `report.sha256`, sin que nadie le diga la carpeta de salida (Task 15).
3. **Códigos de error nuevos de estas órdenes** (los que `contract.toml` listará): `pdf_unreadable` (el PDF no abre; la Task 15 lo reutiliza), `pages_not_empty` y los cuatro de `pdf-fetch`. Todos entran en `cli.ERROR_CODES`.

**Files:**
- Create: `tests/test_pdf_cli_pages.py`
- Modify: `src/valor/cli.py` (`cmd_pdf_fetch`, `cmd_pdf_locate`, `cmd_pdf_rasterise`, `build_parser`, `ERROR_CODES`), `tools/mutations.toml`

**Interfaces:**
- Consumes: `fetch.fetch_pdf`, `PdfFetchError` (Task 1), `text.locate`, `text.rasterise`, `text.page_count`, `text.has_text_layer`, `text.RASTER_DPI` (Task 5), `runfile.sha256_file`.
- Produces: las tres órdenes; `rasterised.json` (en la carpeta de salida y, como registro, en el almacén); `cli.ERROR_CODES` ampliado.

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_pdf_cli_pages.py`, por `main([...])` con un `VALOR_DATA_DIR` temporal; la descarga con un transporte falso)

```python
def test_pdf_fetch_stores_the_pdf_under_its_sha256_and_answers_path_pages_and_text_layer(): ...
def test_pdf_fetch_refuses_a_403_and_says_to_ask_for_the_file(): ...                          # pdf_refused; el mensaje manda pedir el fichero a Josemi
def test_pdf_fetch_needs_no_sec_contact_and_sends_the_web_user_agent(): ...
def test_pdf_locate_answers_the_pdf_pages_of_a_printed_page_and_the_sha256(): ...
def test_pdf_locate_of_a_scanned_pdf_says_there_is_no_text_layer(): ...
def test_pdf_rasterise_writes_one_png_per_page_at_200_dpi_and_a_record_and_refuses_a_folder_with_files(): ...
def test_pdf_rasterise_answers_the_pdf_sha256_the_skill_copies_into_the_report(): ...
def test_pdf_rasterise_records_its_pages_in_the_store_and_a_second_call_adds_to_them(): ...    # <docs_dir>/pdf/<sha256>.rasterised.json: la unión, no la última tanda
def test_a_pdf_that_does_not_open_is_pdf_unreadable(): ...
def test_every_error_code_of_these_commands_is_in_the_error_vocabulary(): ...
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** las tres órdenes, el parser y los códigos. `pdf-rasterise` escribe `rasterised.json` al final (un corte a medias no deja un registro de páginas que no están).

- [ ] **Step 4: Verlas pasar**, la suite entera y `ruff`.

- [ ] **Step 5: Mutación `p6-14`**: «`pdf-fetch` da `pdf_refused` sin la instrucción de pedir el fichero a Josemi», «`pdf-rasterise` usa el DPI de `pdf-pages` (110)», «`pdf-rasterise` escribe en una carpeta con ficheros», «`rasterised.json` pierde el `sha256`» y «el registro del almacén sustituye las páginas en lugar de añadirlas». → 5 `KILLED`.

- [ ] **Step 6: Commit** `feat(cli): pdf-fetch, pdf-locate and pdf-rasterise`.

---

### Task 15: La línea de órdenes (2): `pdf-import`, `pdf-recheck` y su enganche con `gaps`, `fetch` y las overrides

Spec, «Interfaces»: `valor pdf-import <company> <candidates.json>`. Esta tarea pone las dos órdenes que guardan y recalculan, y engancha `gaps`, `fetch`, `_analysable` y `override`. El grueso va en `src/valor/pdf/importer.py` (`import_report`, `recheck`), que llaman la CLI y el `fetch` ESEF; `cli.py` solo parsea y emite.

Decisiones fuera de la spec:

1. **`valor pdf-import <company> <candidates.json>`**: lee el fichero (Task 4); comprueba que `report.file` existe y que **su `sha256` es el de `report.sha256`** (`pdf_hash_differs`: la skill rasterizó y leyó una versión, y ese fichero ya es otra); **comprueba que la página impresa de cada estado del informe es la del PDF** (`text.printed_page`; si no, esa candidata va a la cuarentena con `check_failed = "page"`); copia el PDF a `<docs_dir>/pdf/<sha256>.pdf` (ya está si vino de `pdf-fetch`) y escribe su capa de texto con saltos de página `\f` como un `Document` para que una cita de página lo lea; guarda informe y candidatas (Task 3, un informe entero: reimportarlo sustituye sus candidatas, nunca las de otro); llama a `assemble` (Task 11, que ya deriva las líneas derivadas) con los hechos ESEF de la empresa; escribe las cifras (`replace_facts(..., Source.PDF, ...)`) y la cuarentena. El `Document` tiene `kind = "pdf_report"`, `accession = report_id` y `url = report.url` o, si no hay (se bajó a mano), `pdf:<report_id>`: `Document.url` es la clave primaria y `runfile.document_id` revienta con un `url` nulo. **Empresa**: si `Store.company(isin)` ya existe (cualquier fuente), el informe va a esa empresa y `company` se ignora; si no, se crea `pdf:<ISIN>` (`detail.source = "pdf"`, versiones, `country`), **salvo** que el país sea de la UE, Islandia, Liechtenstein o Noruega (el régimen ESEF) y no se haya dicho `--no-esef`: `esef_not_fetched`, «corre `valor fetch <isin>` antes, para que los años en PDF cuelguen de la empresa ESEF» (si no, el `fetch` ESEF posterior crearía una segunda empresa con el mismo ISIN). **Rasterizado**: `pdf-import` anota en `notes` cada candidata de una página que no figura en el registro `<docs_dir>/pdf/<sha256>.rasterised.json` que escribe `pdf-rasterise` (Task 14; sin ese fichero, ninguna página consta como rasterizada; `page_not_rasterised`); no bloquea, lo hace visible. Responde: `company_id`, `report` (`report_id`, `kind`, `fiscal_year`, `candidates`), `read`, `quarantined`, `unverified`, `years` (por año, el conteo de estados), `upgraded` (las cifras que cambiaron de estado por este informe), `quarantine` (`cid`, `check`, `why`), `label_not_mapped` y `notes`.
2. **`valor pdf-recheck <company>`** vuelve a ensamblar con lo guardado (tras una override de etiqueta, un cambio de la tabla o un `fetch` ESEF) y **anota `chart_version`, `mapping_version` y `labels_version` en `detail.pdf` de la empresa** (decisión 17). `_analysable` compara también esa terna cuando la empresa tiene informes en PDF y, si no coincide, dice `stale_data: run valor pdf-recheck <ref>`; para una empresa solo en PDF, también cuando cambian el plan de cuentas o el mapeo (su `detail.chart_version` no es de un `fetch`). **`fetch` de una empresa ESEF lo hace al terminar** si tiene informes en PDF, y dice cuántas cifras cambiaron de estado. La `next` de `valor override` para una clave de etiqueta, y `RETIRED_WHY` de su retirada, mandan a `valor pdf-recheck`, no a `valor fetch`.
3. **`gaps`** gana `pdf`: `{quarantine, unverified, single_year, label_not_mapped, source_counts}`; `accounts` lee por `_facts` y no cambia. **`override_effects` recibe también las cifras `Source.PDF` de la empresa** en `cmd_gaps` y al final del `fetch` ESEF (hoy solo ve las propias: una override de etiqueta aplicada saldría `no_effect` con el texto «compruebe su ortografía» y la skill podría retirarla).
4. **Códigos de error** (los que `contract.toml` listará, además de los de la Task 14): `pdf_hash_differs`, `esef_not_fetched` y los de la Task 4 (`candidates_format`, `candidates_shape`, `candidates_duplicate_id`, `candidates_derived`, `candidates_months`, `candidates_year`). Los de `printed` (`printed_dash`, `printed_unparseable`, `printed_separator`) y `pdf_page_mismatch` son de **candidata**: van a la cuarentena y no salen como error de la orden. Un escaneo tampoco es un error de la orden: se importa y todas sus candidatas van a la cuarentena con `text_lookup:no_text_layer`.

**Files:**
- Create: `src/valor/pdf/importer.py`, `tests/test_pdf_cli.py`
- Modify: `src/valor/cli.py` (`cmd_pdf_import`, `cmd_pdf_recheck`, `build_parser`, `cmd_gaps`, `_fetch_esef`, `_analysable`, `cmd_override`, `RETIRED_WHY`), `src/valor/esef/pipeline.py` (los efectos de override del informe del `fetch`), `tools/mutations.toml`

**Interfaces:**
- Consumes: `candidates.load` (Task 4), `assemble.assemble` (Task 11), `Store.*pdf*` (Task 3), `text.locate` (Task 5), `labels.LabelTable` (Task 6), `overrides_for`, el registro `<sha256>.rasterised.json` y `pdf_unreadable` (Task 14).
- Produces: `pdf-import`, `pdf-recheck` y la clave `pdf` de `gaps`; `importer.import_report(ctx, company_ref, cand: CandidateFile, *, no_esef: bool) -> dict`, `importer.recheck(ctx, company) -> dict`; `cli.ERROR_CODES` ampliado.

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_pdf_cli.py`, por `main([...])` con un `VALOR_DATA_DIR` temporal y `acme_*`)

```python
def test_pdf_import_creates_a_pdf_only_company_from_the_header_and_reads_its_years(): ...      # id pdf:<ISIN>
def test_pdf_import_of_an_existing_company_ignores_the_company_header(): ...
def test_pdf_import_goes_to_the_stored_company_whose_isin_it_is(): ...                         # una `esef:<LEI>` con ese ISIN
def test_pdf_import_of_an_eu_issuer_not_fetched_yet_is_refused_unless_no_esef_is_said(): ...   # esef_not_fetched
def test_pdf_import_answers_what_was_read_quarantined_and_upgraded(): ...
def test_pdf_import_stores_the_derived_lines_of_a_pdf_year_with_the_weakest_status_of_their_inputs(): ...  # gross_profit en un informe que no lo imprime
def test_importing_report_n_plus_1_upgrades_the_figures_of_report_n_and_says_so(): ...      # `upgraded`
def test_importing_the_same_report_again_replaces_its_candidates_and_only_its_own(): ...
def test_pdf_import_refuses_a_pdf_that_is_not_the_one_the_sha256_of_the_header_names(): ...  # pdf_hash_differs: el fichero se sustituyó tras rasterizar
def test_pdf_import_refuses_a_candidate_whose_printed_page_is_not_on_its_pdf_page(): ...      # Review Focus 3: a la cuarentena con check "page"
def test_pdf_import_stores_the_text_layer_with_page_breaks_so_a_citation_can_read_it(): ...
def test_a_report_with_no_url_gets_a_document_url_of_its_own_and_does_not_crash_the_run_file(): ...  # pdf:<report_id>; runfile.document_id
def test_a_scanned_report_imports_but_every_candidate_is_quarantined_no_text_layer(): ...
def test_a_candidate_from_a_page_never_rasterised_is_noted_but_not_blocked(): ...            # page_not_rasterised
def test_pdf_recheck_after_a_label_override_picks_the_override_up(): ...
def test_a_fetch_of_the_esef_company_rechecks_its_pdf_years(): ...                           # Review Focus 5
def test_pdf_recheck_records_the_three_versions_in_detail_pdf(): ...
def test_a_pdf_only_company_with_an_older_chart_says_pdf_recheck_not_fetch(): ...
def test_a_labels_version_older_than_the_running_table_makes_the_pdf_figures_stale(): ...
def test_creating_and_retiring_a_label_override_say_to_run_pdf_recheck(): ...
def test_an_applied_label_override_of_an_esef_company_is_applied_in_gaps_and_in_the_fetch_report(): ...
def test_gaps_lists_the_quarantine_the_unverified_years_the_single_years_and_the_unmapped_labels(): ...
def test_pdf_import_needs_no_network_and_no_sec_contact(): ...
def test_every_error_code_of_import_and_recheck_is_in_the_error_vocabulary(): ...
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Implementar** `importer.py`, las dos órdenes, `gaps`, `_analysable`, `override` y el enganche del `fetch`. `pdf-import` y `pdf-recheck` usan `ctx.store.atomic()` para que un fallo a medias no deje cifras de PDF sin su cuarentena; para el hash usa `runfile.sha256_file`.

- [ ] **Step 4: Verlas pasar**, la suite entera (`tests/test_pipeline_cli.py` ya se actualizó en la Task 6), `ruff`.

- [ ] **Step 5: Mutación `p6-15`**: «un informe nuevo no vuelve a ensamblar los antiguos», «`fetch` ESEF no vuelve a comprobar el PDF», «un `sha256` distinto se acepta», «una página impresa distinta pasa», «`override_effects` no mira las cifras de PDF» y «`_analysable` no compara `labels_version`». → 6 `KILLED`.

- [ ] **Step 6: Commit** `feat(cli): pdf-import and pdf-recheck, hooked into gaps, fetch and the label overrides`.

---

### Task 16: La skill aprende a importar un PDF

`SKILL.md` dice hoy «a company that is neither an SEC registrant nor an ESEF filer can only come in by PDF import, a later plan». La skill ahora sabe leer un informe, preparar las candidatas y reaccionar a la cuarentena. Todo lo que dice debe estar en el contrato y ser ejecutable en una sesión sin cabeza.

Decisiones fuera de la spec:

1. **Un nuevo `references/pdf.md`** con el procedimiento: `valor pdf-fetch <url>` (o, si la web lo rechaza con `pdf_refused`, **la skill se detiene y le pide el fichero a Josemi**) → índice → `valor pdf-locate` → `valor pdf-rasterise` (que da el `pdf_sha256`) → leer **solo los PNG** → escribir **un fichero de candidatas por informe** con la herramienta de escritura, con el `sha256` en `report.sha256` → `valor pdf-import` → leer `quarantine`, `label_not_mapped` y `upgraded` → proponer overrides de etiqueta y correr `valor pdf-recheck`. `SKILL.md` lo enlaza desde el paso 1 y desde el 3.
2. **Qué importa y en qué orden**: primero el informe más reciente, después los anteriores hasta la historia que hay (un informe por año); los informes intermedios solo el último y el mismo periodo del año anterior; el folleto de un `carve_out` solo para los años que no están en un informe anual. Nunca se importa un PDF de una empresa que ya está completa por XBRL salvo para los huecos `note_only` y los años anteriores. Una empresa de la UE se `fetch`ea antes (`esef_not_fetched`).
3. **Una candidata nunca trae `derived`** ni una fila «otros» calculada, y una raya no se manda como cero (se omite la candidata).
4. **La skill pregunta a Josemi** si no encuentra el PDF en la web de relaciones con inversores (no hay otra fuente).
5. **Las reglas de permisos de la decisión 0009** aplican: sin heredoc, sin `VAR=` delante, una orden de menos de 4.000 caracteres. El fichero de candidatas lo escribe la herramienta `Write`, que no tiene ese límite: **un fichero por informe**, nunca partido por estado (reimportar un informe sustituye sus candidatas, y partirlo borraría las del fichero anterior).
6. **Contrato de los hallazgos**: `tests/test_skill_contract.py` exige que los códigos de `[findings.pdf-import]` aparezcan en los `modules` por los patrones `FINDING` y `OTHER_FORMS`, y `RAISED` no conoce las clases nuevas. Esta tarea añade `CandidateError`, `PrintedError`, `TextError`, `LabelError` y `PdfFetchError` a `RAISED` y una entrada de `OTHER_FORMS` para `pdf-import` que lee los códigos de cuarentena de sus cuatro módulos: `modules = ["pdf/assemble.py", "pdf/checks.py", "pdf/identities.py", "pdf/importer.py"]` (la prueba busca cada código entre comillas en `cli.py` más esos módulos: `identity`, `no_check` y `table_shape` los escribe `identities.py`, `page` el `importer.py` y el resto `assemble.py` o `checks.py`). **Cada código se escribe literal entre comillas donde se asigna** (`check_failed = "text_lookup"`; la razón completa `text_lookup:<razón>` se compone después): un `f"text_lookup:{...}"` no casaría. `table_shape` (una tabla sin total o con dos) es un código de cuarentena más.
7. **La guía dice cómo declarar la forma de la caja** (decisión 20 del plan): la skill mira el estado de flujos y pone `report.net_change_includes_fx` a `true` si el aumento neto impreso ya incluye el efecto del tipo de cambio y a `false` si va antes y el efecto aparece en su propia fila; **si no hay ninguna fila de efecto del cambio, lo declara `true`** (las dos formas coinciden y con `false` el arrastre de caja exigiría un `fx_effect` que no existe: `cash_cf` iría a la cuarentena); un efecto del cambio que la skill no leyó lo descubre el arrastre, que falla por ese importe.

**Files:**
- Create: `plugin/skills/value-analyst/references/pdf.md`, `tests/test_skill_pdf.py`
- Modify: `plugin/skills/value-analyst/SKILL.md`, `plugin/skills/value-analyst/contract.toml`, `tests/test_skill_contract.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: las órdenes y los códigos de las Tasks 14 y 15.
- Produces: `[commands.pdf-fetch]`, `[commands.pdf-import]`, `[commands.pdf-locate]`, `[commands.pdf-rasterise]`, `[commands.pdf-recheck]` y `[commands.gaps].reads += ["pdf", "pdf.quarantine", ...]` en `contract.toml` (versión `2026.6`); `[findings.pdf-import]` (códigos de la cuarentena: `not_consolidated`, `text_lookup`, `identity`, `no_check`, `comparative`, `esef_overlap`, `scale`, `currency`, `page`, `label_not_mapped`, `printed`, `duplicate_disagrees`, `table_shape`; `modules` de esa entrada, los cuatro de la decisión 6).

- [ ] **Step 1: Escribir las pruebas, que fallan** (`tests/test_skill_pdf.py` y las ya existentes del contrato, que se ejecutan solas sobre las entradas nuevas)

```python
def test_every_pdf_command_of_the_skill_files_is_in_the_contract_and_in_the_parser(): ...
def test_no_command_of_the_pdf_guide_has_a_heredoc_an_assignment_in_front_or_4000_characters(): ...  # decisión 0009
def test_the_guide_tells_claude_to_read_only_the_page_images_never_the_pdf_itself(): ...             # pdf-rasterise; y la guía no contiene «Read the PDF» ni «leer el PDF»
def test_the_guide_gets_the_pdf_with_pdf_fetch_and_stops_to_ask_josemi_on_pdf_refused(): ...
def test_the_guide_asks_for_one_candidates_file_per_report_and_never_one_per_statement(): ...
def test_the_guide_tells_claude_to_declare_net_change_includes_fx_from_the_cash_flow_page(): ...  # y a `true` cuando no hay fila de efecto del cambio
def test_the_guide_names_every_quarantine_code_the_engine_can_give(): ...
def test_the_guide_never_asks_for_a_derived_row_or_a_dash_as_zero(): ...
def test_the_old_sentence_that_pdf_import_is_a_later_plan_is_gone(): ...
def test_skill_md_links_the_guide_from_step_1_and_step_3(): ...
```

- [ ] **Step 2: Verlas fallar.**

- [ ] **Step 3: Escribir `references/pdf.md`, editar `SKILL.md` (pasos 1 y 3), `contract.toml` y `tests/test_skill_contract.py`** (decisión 6). Las reglas de la skill se derivan de las decisiones de este plan; no se repiten aquí.

- [ ] **Step 4: Verlas pasar**, `tests/test_skill_contract.py` entero, la suite entera y `ruff`.

- [ ] **Step 5: Mutación `p6-16`**: «la guía manda leer el PDF y no el PNG» (la prueba busca «Read the PDF» en la guía, no solo «pdf-rasterise»), «un comando de la guía lleva `VALOR_DATA_DIR=` delante» y «la guía parte el informe en un fichero por estado» y «la guía no dice cómo declarar `net_change_includes_fx`» (ni que sin fila de efecto del cambio va `true`). → 4 `KILLED`.

- [ ] **Step 6: Commit** `feat(skill): importing a report from a PDF, with its guide and its contract`.

---

### Task 17: Los fallos sembrados de la spec, de punta a punta

Spec, «Testing»: «Seeded failures, each of which must be seen to reject». Cada prueba de las Tasks 7 a 9 y 11 prueba una pieza; esta lista las cruza **por la línea de órdenes** con PDF fabricados, y confirma que lo bueno pasa. Una puerta no vale hasta verla matar algo.

**Files:**
- Create: `tests/test_pdf_seeded.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `tests/pdf_support.py` (con `trap_pdf`, decisión 6 de la Task 5) y las órdenes de las Tasks 14 y 15. Los PDF de `spikes/make_trap_pdfs.py` no se usan aquí: con unas 13 palabras y sin encabezado de años no pueden ejercitar la comprobación 0 (Task 5); se quedan como evidencia de la decisión 0003.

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
def test_an_unmapped_label_is_unverified_label_not_mapped_in_the_quarantine_and_in_gaps(): ...   # ningún hecho con línea inventada
def test_a_latest_year_without_report_n_plus_1_is_pdf_single_and_the_ficha_lists_it(): ...
def test_a_candidate_from_the_parent_statements_of_a_report_that_has_both_is_not_consolidated(): ...
def test_a_toc_page_number_with_a_front_matter_offset_maps_to_the_right_pdf_page(): ...
def test_a_label_override_is_a_mandatory_question_of_the_interrogation(): ...               # la spec: «each override appears as an interrogation question»; interrogation.mandatory_items
def test_a_removed_label_override_puts_its_figures_back_to_label_not_mapped(): ...
def test_every_figure_using_a_label_override_carries_the_mark_J(): ...
@pytest.mark.parametrize("kind, why", [("digits", "value_not_in_row"), ("sign", "value_not_in_row"),
                                         ("columns", "value_in_other_column"), ("missing_line", "label_not_on_page"),
                                         ("scale", "value_not_in_row")])
def test_each_trap_pdf_is_rejected_by_the_check_that_seeds_it_with_its_exact_reason(kind, why): ...  # cuarentena, check "0", esa `why`; nunca no_text_layer ni column_unknown
def test_the_control_trap_pdf_passes_every_check(): ...                                              # sin aflojar ninguna
def test_the_scale_trap_is_also_caught_by_check_4_against_a_second_report_that_prints_the_visible_scale(): ...
def test_a_nestle_style_report_with_a_space_of_thousands_passes_end_to_end(): ...                    # "91 354", thousands=" "
def test_a_candidates_file_written_for_one_version_of_the_pdf_is_refused_when_the_file_is_replaced(): ...  # pdf_hash_differs
def test_a_scanned_report_is_never_pdf_checked_whatever_claude_read(): ...                   # Review Focus 4
```

- [ ] **Step 2: Correrlas.** Las que fallen señalan un hueco de las Tasks 7 a 15: se corrige allí, con su prueba, y se anota en la decisión 0011. **Nunca se afloja una comprobación (ni la regla de las 20 palabras de la capa de texto) para que pase una trampa**: si el control no pasa, el defecto está en `trap_pdf` o en la tarea que posee la comprobación.

- [ ] **Step 3: Mutación `p6-17`**: una por cada fallo sembrado cuyo detector no tenga ya su fila (se escribe una fila por detector y se comprueba con `mutate.py` que **la prueba de esta tarea la mata**: `tests = ["tests/test_pdf_seeded.py"]`); al menos «el desfase del índice no se aplica», «la cuarentena no mira `restatement_page`» y «la comprobación 3 no se corre». → todas `KILLED`.

- [ ] **Step 4: Commit** `test(pdf): the seeded failures of the spec, end to end`.

---

### Task 18: Las pruebas doradas, la decisión 0011 y la documentación

**Necesita la Task 2 (los extractos congelados).** El paso 1 (siembra de etiquetas) y el 3 (cifras comprobadas a mano) los hace una persona con los PDF delante.

Decisiones fuera de la spec:

1. **Puerta propia**: `VALOR_REQUIRE_PDF_GOLDEN=1`; sin ella las pruebas se saltan si falta un extracto, y con ella un extracto que falta falla.
2. **Ninguna cifra escrita de memoria**: cada fila de `tests/golden/pdf/SOURCES.md` (empresa, línea, año, valor, informe, página impresa, fila impresa) la comprueba una persona; un desacuerdo con el motor es un hallazgo, nunca se cambia la fila (como en `tests/golden/esef/SOURCES.md`).
3. **Pluxee**: solo el mecanismo `carve_out` (flag, mark, comprobación 2 con el comparativo del primer informe independiente); la cuenta completa y la comparación con el análisis de Josemi son del Plan 7, y esta tarea **no abre ningún análisis de Josemi**.

**Files:**
- Create: `tests/test_pdf_import_golden.py`, `tests/golden/pdf/SOURCES.md`
- Modify: `src/valor/data/labels_pdf.toml` (la siembra con las etiquetas reales), `docs/decisions/0011-pdf-import.md`, `README.md` («Known limits of plan 6»), `docs/PENDIENTES.md`, `tools/mutations.toml`

**Interfaces:**
- Consumes: los extractos y `SOURCES.toml` de la Task 2; `pdf-import`, `fetch`/`accounts` sobre las cachés doradas ESEF de Inditex, Diageo y Unilever (`tests/golden/esef/*`).

- [ ] **Step 1: [red] Sembrar la tabla de etiquetas con las etiquetas reales.** Para cada extracto, leer en las páginas de estados cada etiqueta de fila (inglés, español de Inditex, Nestlé) y añadir a `labels_pdf.toml` la entrada propia de la empresa que la genérica no cubre (con `sign`). Esperado: `valor pdf-import` de cada extracto deja **ninguna** etiqueta sin mapear en las líneas que se comprueban a mano; las que quedan se listan en la decisión 0011.

- [ ] **Step 2: Escribir `tests/test_pdf_import_golden.py`** (se salta sin extractos; con la puerta, falla):

```python
def test_inditex_pre_esef_years_read_from_the_pdf_and_overlap_the_first_esef_comparative(): ...  # check 3 pasa o es un hallazgo
def test_inditex_note_only_lines_are_filled_from_the_pdf_with_their_checks(): ...                 # dep_ppe, lease_interest de 2024 y 2025
def test_inditex_2019_dep_ppe_is_filled_from_the_pdf_in_a_year_the_esef_has_only_as_comparative(): ...  # el revenue 2019 ESEF no cambia; dep_ppe 2019 sale del PDF, `not_compared`
def test_diageo_note_only_lines_are_filled_and_its_margins_basis_is_unchanged(): ...              # ebit_margin 2025 igual que antes: la pregunta de Josemi sigue abierta
def test_unilever_2025_warns_about_discontinued_operations(): ...                                 # Task 13 sobre datos reales
def test_nestle_years_are_pdf_checked_partial_and_the_latest_is_pdf_single(): ...
def test_the_pluxee_prospectus_years_are_carve_out_and_check_2_uses_the_first_standalone_comparative(): ...
def test_the_metrics_the_note_only_lines_left_unknown_are_measured_again(): ...                   # imprime la tabla de la decisión 0010, ahora con PDF
def test_the_hand_checked_figures_are_the_engines(): ...                                          # SOURCES.md, al menos 8 filas por empresa
```

- [ ] **Step 3: [red] Comprobar a mano**: por empresa, las líneas de la tabla de la decisión 0010 (`revenue`, `ebit`, `net_profit_attrib`, `total_assets`, `total_equity`, `cfo`, `capex_ppe` y cada línea `note_only` que el PDF aporta) contra el PDF **original** completo, con su página impresa y su fila; escribir las filas de `SOURCES.md`. **Las cifras de 7 u 8 puntos se leen con el PNG de `pdf-rasterise` (200 dpi, decisión 18)**: si alguna no se lee con claridad, se sube `RASTER_DPI` y se anota en la decisión 0011.

- [ ] **Step 4: Documentar.** `docs/decisions/0011-pdf-import.md` (creada en la Task 2): «Question», «Decision» (las 20 decisiones del plan), «Where the archives are», «The text layer», «Measured»: la tabla de métricas desconocidas por `note_only` de la decisión 0010, con la columna nueva «ahora» (valor o por qué sigue sin valor), y los hallazgos con su prueba. `README.md`: «Known limits of plan 6» (sin OCR; una página sin capa no pasa; el límite de la comprobación 3 «por diseño»; Diageo abierto) y quitar «las líneas `note_only`» de los límites del Plan 5 si ya entran. `docs/PENDIENTES.md`: marcar el Plan 6 como hecho con su fecha y dejar la pregunta de Diageo para Josemi.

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

(y `p6-2` a `p6-18`, una a una; `p6-18` son las filas de los datos reales: «el desfase de página no se aplica» y «la tabla de etiquetas de una empresa se aplica a otra», esta última solo si en los extractos hay una etiqueta que dos empresas imprimen igual para líneas distintas; si no la hay, la fila se retira y se dice, y la mata `test_an_entry_of_another_company_with_the_same_label_does_not_apply` de la Task 6; con `tests = ["tests/test_pdf_import_golden.py"]`). Esperado: todas `KILLED`; ninguna `SURVIVED` ni `BROKEN`.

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
| La capitalización de Nestlé: el recuento de acciones por PDF (`shares_issued`, `treasury_shares`) no tiene comprobación cruzada en este plan y `market._shares` solo lee el recuento de la portada. | Plan 7 (capitalización por ESEF y por PDF) |
| Un trimestre que solo da ingresos (T1 o T3): los ingresos sin identidad son `no_check` y van a la cuarentena. | Un plan posterior, si Josemi lo quiere: pediría una excepción a «una línea sin comprobación no es `pdf_checked`» |

## Autorrevisión

**1. Cobertura de la spec.**

| Spec | Tarea |
|---|---|
| Comprobación 0b (consolidado, marcadores por idioma, matriz sola) | 7 |
| Comprobación 0 (fila y columna en la capa de texto; un escaneo no pasa) | 5, 7 |
| El índice y el desfase entre página impresa y del PDF | 5, 15, 16 |
| Comprobación 1 (identidades, tolerancia, subtotal derivado, líneas sin identidad con comprobación cruzada) | 8 |
| Comprobación 2 (comparativo, reexpresión citada, estado reexpresado que cuadra) | 9 |
| Comprobación 3 (solapamiento con ESEF, el diseño, «avala un solo año») | 11, 12 |
| Comprobación 4 (escala y moneda) | 9 |
| `pdf_checked`, `pdf_checked_partial`, `pdf_single` y su subida con el informe N+1 | 11 |
| Cuarentena y `unverified:pdf_check_failed:<cuál>` | 3, 11, 15 |
| Tabla de etiquetas de filas, `label_not_mapped`, overrides de etiqueta con J e interrogadas | 6, 11, 17 |
| Años cortos, `carve_out` con su marca, su comprobación 2 con el primer informe independiente | 11, 12, 18 |
| Informes intermedios en PDF (`interim`, nunca anualizados, comprobación 2 del año anterior, `pdf_single`, tope `pdf_checked_partial`) | 11, 12 |
| Marcas P, P½, P¹ y la leyenda | 12 |
| Actividades interrumpidas (suceso de base) | 13 (como aviso: decisión 11) |
| Estados nulos con motivo; nada rellena un hueco | 4, 8, 11 |
| Nada se deriva salvo una identidad registrada, también en los años de PDF (ruling: la derivada toma el estado más débil de sus entradas) | 10, 11, 12 |
| `valor pdf-import <company> <candidates.json>` | 15 |
| `note_only` desde las notas (decisión 0010, ruling de Josemi) | 8, 12, 18 |
| Fallos sembrados de PDF de la spec (todos los de la lista) | 7 a 9, 11, 17 |
| `rasterise` y los seis PDF trampa (decisión 0003) | 5, 14, 17 |
| Dónde está el archivo de PDF de cada empresa y si tiene capa de texto | 2 |
| La skill y su contrato; permisos de sesión sin cabeza (decisión 0009) | 16 |
| El PDF llega al disco en una sesión sin cabeza | 1, 14, 16 (`pdf-fetch`) |
| «Lo que la comprobación 3 no miró no es `pdf_checked`» | 11 (tabla de estados), 12 (Ficha) |

Los puntos de la spec sin tarea propia están en «Lo que este plan deja fuera»: la prueba final de Pluxee, el servidor MCP y la comparación a ciegas son del Plan 7; «Expected effort» (cuántos informes hay que leer) no es código.

**2. Nombres entre tareas.** `fetch.fetch_pdf`, `FetchedPdf` y `PdfFetchError` (1) → 2 y 14; `Verdict` (7), `identities.Reading` con `unit`, `period_start` y `column` (8), `checks.comparative`/`continuity` con clave `(línea, period_end, months)` (9) → 11; `identities.covering`, `Coverage` y `CrossFlag` (8) → 9 y 11; `LabelTable.lookup` y `Mapped` (6) → 11; `PdfReport` y los métodos `pdf_*` (3) → 11 y 15; `ReportHeader` (con `sha256`, `period_start`, `comparative`), `Candidate` y `load` (4) → 7 a 9, 11 y 15; `text.figures`, `text.Figure` y `text.RASTER_DPI` (5) → 7 y 14; `pdf_support.trap_pdf` y `Trap` (5) → 17; `derive.derive` con `USABLE` ampliada y `calc.weakest` (10) → 11; `assemble.assemble` y `Assembled` (11) → 15; `importer.import_report` y `importer.recheck` (15) → `fetch` ESEF; `merge.merge_pdf(primary, pdf, own_years, own_currency)` y `NOTE_ONLY_FROM_PDF` (12) → 15 y 18; `marks.split_mark` (12); `<sha256>.rasterised.json` del almacén (14) → 15; `ReportHeader.net_change_includes_fx` (4) → 8, 11, 12 y 16 (`covering(layouts=...)`; la conversión en `assemble`, el filtro en `latest.check_period`); `latest._basis_difference` con piezas de PDF (12); `discontinued.years` (13) → 18. Los códigos de error de las Tasks 14 y 15 son los de `contract.toml` de la Task 16.

**3. Paso a paso.** Ningún paso dice «escribe las pruebas» sin sus nombres y sus aserciones, ni deja un nombre sin definir; los pasos de código llevan su firma y su archivo, y el cuerpo solo donde la firma y las pruebas no lo determinan. Las filas de mutación `p6-N` se escriben **con el código ya escrito** (su `old` es un texto copiado del código, exactamente una vez) y se corren con `tools/mutate.py`; este plan nombra qué error siembra cada una.

**4. Review Focus.** Las diez entradas tienen su prueba con nombre exacto en la tarea que posee el código, y cada una una fila de mutación.

**5. Proporción.** Dieciocho tareas (la descarga, la derivación y las órdenes van cada una en la suya para que quepan en una sesión y en una revisión) para una spec que pide seis comprobaciones, una tabla, tres estados, tres variantes de informe (anual, folleto, intermedio) y una unión con las fuentes XBRL; el plan va más corto que el Plan 5 porque da firmas, nombres de prueba y aserciones, no el código de los cuerpos.
